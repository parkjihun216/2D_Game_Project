from importlib.resources import files
from math import ceil, sin, tau
from time import monotonic
from play_records import RunResult, score_text
from stage_result import StageResult

from pico2d import (
    TTF_CloseFont, draw_rectangle, get_canvas_height, get_canvas_width, load_font, load_image,
)


class PlayerHUD:
    WIDTH = 500
    MARGIN = 20
    ROUND_SECONDS = 180
    TOTAL_STAGES = 3
    # 원본 PNG에서 실제 색이 채워지는 가로 구간입니다.
    HP_TRACK = (420, 1967)
    L_TRACK = (426, 1954)

    def __init__(self):
        self.frame = load_image('assets/hud/frame.png')
        self.hp = load_image('assets/hud/hp_fill.png')
        self.trigger = load_image('assets/hud/devil_trigger_fill.png')
        font_path = files('pico2d').joinpath('data', 'ConsolaMalgun.ttf')
        self.timer_font = load_font(str(font_path), 42)
        self.stage_font = load_font(str(font_path), 22)
        self.game_over_font = load_font(str(font_path), 100)
        self.combo_ranks = load_image('assets/hud/combo_ranks.png')
        self.start_stage(1)

    def start_stage(self, stage):
        self.stage = stage
        self.deadline = monotonic() + self.ROUND_SECONDS

    def pause_timer(self):
        self.paused_at = monotonic()

    def resume_timer(self):
        self.deadline += monotonic() - self.paused_at

    def remaining_seconds(self):
        return max(0.0, self.deadline - monotonic())

    def close(self):
        TTF_CloseFont(self.timer_font.font)
        TTF_CloseFont(self.stage_font.font)
        TTF_CloseFont(self.game_over_font.font)

    def draw_game_over(self, elapsed, selected, stage):
        width, height = get_canvas_width(), get_canvas_height()
        cx, cy = width / 2, height / 2
        draw_rectangle(0, 0, width, height, 0, 0, 0, filled=True)
        fade = min(1, max(0, elapsed / .45))
        color = tuple(round(c * fade) for c in (222, 57, 65))
        self.game_over_font.draw(cx - 270, cy + 130, 'GAME OVER', color)
        if elapsed < .6:
            return
        self.stage_font.draw(cx - 165, cy + 57, f'STAGE {stage}  ·  다시 도전하시겠습니까?', (164, 159, 166))
        for index, label in enumerate(('재도전', '캐릭터 선택')):
            x = cx - 230 + index * 460
            active = index == selected
            draw_rectangle(x - 205, cy - 95, x + 205, cy - 5,
                           *( (44, 13, 19) if active else (12, 12, 16)), filled=True)
            draw_rectangle(x - 205, cy - 95, x + 205, cy - 5,
                           *( (222, 57, 65) if active else (55, 49, 58)))
            self.timer_font.draw(x - len(label) * 21, cy - 50, label,
                                 (255, 228, 218) if active else (147, 143, 152))
        description = '현재 스테이지를 체력과 점수부터 새로 시작합니다' if selected == 0 else '캐릭터를 다시 골라 1스테이지부터 시작합니다'
        self.stage_font.draw(cx - len(description) * 11, cy - 143, description, (165, 154, 155))
        self.stage_font.draw(cx - 250, cy - 215, '좌우 / A·D  선택    Enter / Space  확인    Esc  종료', (119, 115, 124))

    def _draw_combo(self, player):
        count, remaining, age = player.combo.snapshot()
        if count == 0 or player.health <= 0:
            return
        index = player.combo.rank_index(count)
        row, column = divmod(index, 3)
        sheet = self.combo_ranks
        left, right = round(column * sheet.w / 3), round((column + 1) * sheet.w / 3)
        top, bottom = round(row * sheet.h / 3), round((row + 1) * sheet.h / 3)
        crop = (left, sheet.h - bottom, right - left, bottom - top)
        pulse = max(0.0, 1 - age / .26)
        fade = min(1.0, remaining / .16)
        size = 216 * (1 + .16 * pulse)
        x = get_canvas_width() - 148 - 5 * pulse
        y = get_canvas_height() * .65 + 7 * sin(pulse * tau / 2)
        tilt = -.045 * sin(pulse * tau)
        try:
            # 적중 직후 커지는 금속 잔상. 패널이나 보조 텍스트 없이 문자만 표시합니다.
            if pulse > 0:
                sheet.opacify(.24 * pulse * fade)
                ghost_size = size * (1 + .22 * (1 - pulse))
                sheet.clip_composite_draw(*crop, tilt, '', x - 12 * (1 - pulse), y,
                                          ghost_size, ghost_size)
            sheet.opacify(fade)
            sheet.clip_composite_draw(*crop, tilt, '', x, y, size, size)
        finally:
            sheet.opacify(1.0)

    def _draw_round_status(self):
        remaining = ceil(self.remaining_seconds())
        minutes, seconds = divmod(remaining, 60)
        right = get_canvas_width() - self.MARGIN
        top = get_canvas_height() - self.MARGIN
        left, bottom = right - 132, top - 60
        draw_rectangle(left, bottom - 33, right, top, 28, 23, 26, filled=True)
        draw_rectangle(left, bottom - 33, right, top, 157, 145, 132)
        draw_rectangle(left + 7, bottom, right - 7, bottom, 102, 81, 76, filled=True)
        self.timer_font.draw(left + 20, (top + bottom) / 2,
                             f'{minutes}:{seconds:02d}', (249, 235, 215))
        self.stage_font.draw(left + 14, bottom - 16, f'단계 {self.stage}/{self.TOTAL_STAGES}',
                             (232, 212, 186))

    def _draw_score(self, player):
        total, award, age = player.combo.score_snapshot()
        text = f'{total:,}'
        right = get_canvas_width() - 36
        width = max(250, len(text) * 26 + 40)
        left, bottom = right - width, 30
        pulse = max(0.0, 1 - age / .4) if award else 0.0
        draw_rectangle(left, bottom, right, bottom + 102, 17, 18, 27, filled=True)
        draw_rectangle(left, bottom + 100, right, bottom + 102,
                       210, int(165 + 60 * pulse), 105, filled=True)
        self.stage_font.draw(left + 18, bottom + 80, 'SCORE', (194, 174, 143))
        x = right - 18 - len(text) * 25.2
        y = bottom + 37 + 4 * sin(pulse * tau / 2)
        self.timer_font.draw(x + 2, y - 2, text, (4, 5, 10))
        self.timer_font.draw(x, y, text, (255, int(231 + 24 * pulse), 194))
        if award:
            bonus = f'+{award:,}'
            fade = min(1.0, (player.combo.AWARD_DISPLAY_TIME - age) / .35)
            color = tuple(int(channel * fade) for channel in (255, 217, 139))
            self.stage_font.draw(right - 18 - len(bonus) * 13.2,
                                 bottom + 124 + 22 * age, bonus, color)

    def draw_result(self, result, elapsed):
        if isinstance(result, RunResult):
            self._draw_run_result(result, elapsed)
            return
        cx, cy = get_canvas_width() / 2, get_canvas_height() / 2
        left, right, bottom, top = cx - 490, cx + 490, cy - 335, cy + 335
        gold = (231, 196, 132)
        draw_rectangle(left + 9, bottom - 9, right + 9, top - 9, 7, 8, 14, filled=True)
        draw_rectangle(left, bottom, right, top, 20, 20, 31, filled=True)
        draw_rectangle(left, bottom, right, top, *gold)
        draw_rectangle(left + 24, top - 6, right - 24, top - 3, *gold, filled=True)
        self.timer_font.draw(cx - 164, top - 65, f'STAGE {result.stage} CLEAR', (255, 243, 214))
        self.stage_font.draw(cx - 79, top - 111, '3분 생존 성공', gold)
        self.stage_font.draw(left + 62, cy + 135, 'STAGE SCORE', gold)
        score = f'{result.score:,}'
        self.timer_font.draw(left + 62, cy + 77, score, (255, 247, 228))
        self.stage_font.draw(left + 62, cy + 25, '이번 스테이지의 마지막 콤보까지 합산', (173, 174, 193))
        self.stage_font.draw(right - 254, cy + 167, 'FINAL RANK', gold)
        row, col = divmod(result.rank_index, 3)
        sheet = self.combo_ranks
        x0, x1 = round(col * sheet.w / 3), round((col + 1) * sheet.w / 3)
        y0, y1 = round(row * sheet.h / 3), round((row + 1) * sheet.h / 3)
        size = 270 + 35 * max(0, 1 - elapsed / .4)
        sheet.clip_composite_draw(x0, sheet.h - y1, x1 - x0, y1 - y0, 0, '',
                                  right - 185, cy + 62, size, size)
        draw_rectangle(left + 40, cy - 73, right - 40, cy - 72, 83, 72, 63, filled=True)
        self.stage_font.draw(left + 62, cy - 106, '등급 기준 · 총점', gold)
        for index, (minimum, rank) in enumerate(result.RANKS):
            grid_row, grid_col = divmod(index, 3)
            x, y = left + 62 + grid_col * 290, cy - 149 - grid_row * 41
            color = (255, 224, 157) if index == result.rank_index else (155, 158, 175)
            self.stage_font.draw(x, y, f'{rank:3}  {minimum:>6,}+', color)
        if elapsed >= .5:
            label = 'Space  포털 이동' if result.stage < self.TOTAL_STAGES else 'Space  캐릭터 선택'
            self.stage_font.draw(cx - 190, bottom + 43, label + '    Esc  종료', (229, 218, 199))

    def _draw_run_result(self, result, elapsed):
        cx, cy = get_canvas_width() / 2, get_canvas_height() / 2
        left, right, bottom, top = cx - 610, cx + 610, cy - 370, cy + 370
        gold = (231, 196, 132)
        draw_rectangle(left, bottom, right, top, 17, 19, 29, filled=True)
        draw_rectangle(left, bottom, right, top, *gold)
        draw_rectangle(left + 24, top - 6, right - 24, top - 3, *gold, filled=True)
        self.timer_font.draw(cx - 175, top - 58, 'ALL STAGES CLEAR', (255, 239, 203))
        message = ('최고 플레이 점수 갱신!' if result.new_best else '3스테이지 플레이 완료')
        if not result.saved:
            message = '기록 파일을 저장하지 못했습니다'
        self.stage_font.draw(cx - len(message) * 11, top - 103, message, gold)
        self.stage_font.draw(left + 55, cy + 179, '스테이지별 점수', gold)
        for index, score in enumerate(result.record.stage_scores):
            y = cy + 121 - index * 63
            name = f'STAGE {index + 1}' + ('  BOSS' if index == 2 else '')
            self.stage_font.draw(left + 55, y, name, (178, 183, 201))
            self.stage_font.draw(left + 245, y, score_text(score), (255, 239, 215))
        self.stage_font.draw(cx - 90, cy + 179, '최종 평균 점수', gold)
        self.timer_font.draw(cx - 90, cy + 110, score_text(result.score), (255, 245, 224))
        self.stage_font.draw(cx - 90, cy + 54, '(1 + 2 + 3스테이지 점수) / 3', (160, 166, 187))
        self.stage_font.draw(right - 240, cy + 179, 'FINAL RANK', gold)
        row, col = divmod(result.rank_index, 3)
        sheet = self.combo_ranks
        x0, x1 = round(col * sheet.w / 3), round((col + 1) * sheet.w / 3)
        y0, y1 = round(row * sheet.h / 3), round((row + 1) * sheet.h / 3)
        size = 220 + 25 * max(0, 1 - elapsed / .4)
        sheet.clip_composite_draw(x0, sheet.h - y1, x1 - x0, y1 - y0, 0, '',
                                  right - 170, cy + 55, size, size)
        draw_rectangle(left + 40, cy - 94, right - 40, cy - 93, 83, 72, 63, filled=True)
        self.stage_font.draw(left + 55, cy - 126, '등급 기준 · 3스테이지 평균', gold)
        for index, (minimum, rank) in enumerate(StageResult.RANKS):
            row, col = divmod(index, 3)
            color = (255, 224, 157) if index == result.rank_index else (155, 158, 175)
            self.stage_font.draw(left + 55 + col * 380, cy - 170 - row * 39,
                                 f'{rank:3}  {minimum:>6,}+', color)
        if elapsed >= .5:
            self.stage_font.draw(cx - 206, bottom + 43, 'Space  캐릭터 선택으로    Esc  종료', (229, 218, 199))

    def draw(self, player):
        scale = self.WIDTH / self.frame.w
        height = self.frame.h * scale
        y = get_canvas_height() - self.MARGIN - height / 2
        self.frame.draw(self.MARGIN + self.WIDTH / 2, y, self.WIDTH, height)
        for image, (left, right), fraction in (
                (self.hp, self.HP_TRACK, player.health / player.MAX_HEALTH),
                (self.trigger, self.L_TRACK, player.demon_remaining / player.DEMON_TIME)):
            width = round((right - left) * max(0.0, min(1.0, fraction)))
            if width:
                x = self.MARGIN + (left + width / 2) * scale
                image.clip_draw(left, 0, width, image.h, x, y, width * scale, height)
        self._draw_round_status()
        self._draw_combo(player)
        self._draw_score(player)
        if getattr(type(player), 'CRIMSON_ENABLED', False):
            self._draw_crimson_status(player, y - height / 2 - 21)
        skills = getattr(type(player), 'SKILL_HUD', (
            ('O', '월식 사냥', 'eclipse_cooldown'), ('K', '흑월 붕괴', 'black_moon_cooldown')))
        for row, (key, name, attribute) in enumerate(skills):
            cooldown = getattr(player, attribute, None)
            if cooldown is not None:
                status = f'{cooldown:.1f}s' if cooldown > .05 else '준비'
                if attribute == 'apocalypse_cooldown':
                    if player.apocalypse is not None:
                        status = '시전 중'
                    elif player.demon_remaining > player.DEMON_TIME:
                        status = '각성 중'
                    elif player.demon_remaining <= 0:
                        status = '악마화 후 사용'
                self.stage_font.draw(self.MARGIN + 16, y - height / 2 - 21 - row * 28,
                                     f'{key}  {name}  {status}',
                                     (174, 139, 202) if cooldown > .05 else (238, 204, 255))
        apocalypse = getattr(player, 'apocalypse', None)
        if apocalypse is not None:
            cx, top = get_canvas_width() / 2, get_canvas_height() - 105
            self.timer_font.draw(cx - 184, top - 2, '심연의 묵시록', (5, 29, 25))
            self.timer_font.draw(cx - 186, top, '심연의 묵시록', (209, 255, 227))
            self.stage_font.draw(cx - len(apocalypse.phase) * 11, top - 38,
                                 apocalypse.phase, (181, 224, 172))

    def _draw_crimson_status(self, player, y):
        skill = player.crimson
        if skill is not None:
            label, color = 'L  진홍의 심판  ·  시전 중', (255, 207, 174)
        elif player.demon_remaining > player.DEMON_TIME:
            label, color = 'L  악마 각성 중', (194, 141, 132)
        elif player.demon_remaining <= 0:
            label, color = 'L  악마 변신', (194, 174, 164)
        elif player.crimson_cooldown > .05:
            label = f'L  진홍의 심판  {player.crimson_cooldown:.1f}s'
            color = (190, 129, 123)
        else:
            label, color = 'L  진홍의 심판  ·  준비', (255, 179, 142)
        self.stage_font.draw(self.MARGIN + 16, y, label, color)
        if skill is not None:
            phase = ('각성' if skill.age < skill.CHARGE else
                     '섬광 돌진' if skill.age < skill.RISE_END else
                     '공중 단죄' if skill.age < skill.DIVE else '지옥 낙하')
            cx, top = get_canvas_width() / 2, get_canvas_height() - 105
            self.timer_font.draw(cx - 139, top - 2, '진홍의 심판', (46, 8, 15))
            self.timer_font.draw(cx - 141, top, '진홍의 심판', (255, 208, 177))
            self.stage_font.draw(cx - len(phase) * 11, top - 38, phase, (245, 126, 100))
