from importlib.resources import files
from math import ceil, sin, tau
from time import monotonic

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
        self.combo_ranks = load_image('assets/hud/combo_ranks.png')
        self.start_stage(1)

    def start_stage(self, stage):
        self.stage = stage
        self.deadline = monotonic() + self.ROUND_SECONDS

    def pause_timer(self):
        self.paused_at = monotonic()

    def resume_timer(self):
        self.deadline += monotonic() - self.paused_at

    def close(self):
        TTF_CloseFont(self.timer_font.font)
        TTF_CloseFont(self.stage_font.font)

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
        remaining = max(0, ceil(self.deadline - monotonic()))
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
        skills = getattr(type(player), 'SKILL_HUD', (
            ('O', '월식 사냥', 'eclipse_cooldown'), ('K', '흑월 붕괴', 'black_moon_cooldown')))
        for row, (key, name, attribute) in enumerate(skills):
            cooldown = getattr(player, attribute, None)
            if cooldown is not None:
                status = f'{cooldown:.1f}s' if cooldown > .05 else '준비'
                self.stage_font.draw(self.MARGIN + 16, y - height / 2 - 21 - row * 28,
                                     f'{key}  {name}  {status}',
                                     (174, 139, 202) if cooldown > .05 else (238, 204, 255))
