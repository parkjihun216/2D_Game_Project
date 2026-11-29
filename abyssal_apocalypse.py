"""녹스의 악마화 전용 궁극기: 구속, 여섯 광선, 금서 폐쇄와 공간 붕괴."""
from ctypes import byref, c_int
from math import atan2, cos, pi, sin, tau

import pico2d.pico2d as canvas

from eclipse_hunt import arc, faded, stroke
from nox_magic import page, rune_circle


def smooth(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


class AbyssalApocalypse:
    COOLDOWN = 12.0
    BIND = .42
    GATE = .95
    PULSES = (1.12, 1.30, 1.48, 1.66, 1.84, 2.02)
    COLLAPSE = 2.25
    DURATION = 3.0
    RADIUS = 330
    BIND_DAMAGE = 12
    PULSE_DAMAGE = 12
    FINAL_DAMAGE = 90
    MAX_BOUND = 6
    SPRITE_SIZE = 330

    def __init__(self, player):
        self.age = 0.0
        self.x, self.y = player.x, player.y
        self.facing = player.face_dir
        self.floor = player._surface_below()
        self.hover_y = max(self.y, min(680, self.y + 115))
        ahead = [e for e in player.enemies if e.health > 0
                 and 0 <= (e.x - self.x) * self.facing <= 760
                 and abs(e.y - (self.y + 90)) <= 360]
        target = min(ahead, key=lambda e: abs(e.x - self.x), default=None)
        self.center_x = max(140, min(player.canvas_width - 140,
                                     target.x if target else self.x + self.facing * 420))
        self.center_y = min(760, max(self.floor + 220, target.y if target else self.y + 180))
        self.gate_x = max(310, min(player.canvas_width - 310, self.x - self.facing * 95))
        self.gate_y = min(710, self.y + 385)
        self.bound = []
        self.lifted = {}
        self.binding_done = False
        self.pulse_index = 0
        self.collapsed = False

    @property
    def controlling(self):
        return self.age < self.DURATION

    @property
    def phase(self):
        return ('봉인 해제' if self.age < self.BIND else '영혼 구속' if self.age < self.GATE
                else '심연 개방' if self.age < self.COLLAPSE else '종언 선고')

    @property
    def pose(self):
        t = self.age
        if t < .14:
            return 0
        if t < .28:
            return 1
        if t < self.BIND:
            return 2
        if t < self.GATE:
            return 3
        if t < self.COLLAPSE - .16:
            return 4
        if t < self.COLLAPSE:
            return 5
        return 6 if t < self.COLLAPSE + .42 else 7

    def _in_area(self, enemy):
        return (abs(enemy.x - self.center_x) <= self.RADIUS + enemy.HIT_RADIUS
                and abs(enemy.y - self.center_y) <= 360 + enemy.HIT_RADIUS)

    def _damage(self, enemies, damage, player):
        hit = False
        for enemy in enemies:
            if enemy.health > 0 and getattr(enemy, 'form', '') != 'transforming':
                before = enemy.health
                enemy.take_damage(damage)
                hit |= enemy.health < before
        if hit:
            player.hitstop_remaining = max(player.hitstop_remaining,
                                          .095 if damage == self.FINAL_DAMAGE else .018)
            player.shake_remaining = max(player.shake_remaining,
                                        .38 if damage == self.FINAL_DAMAGE else .08)

    def _release(self):
        for enemy, y in self.lifted.items():
            enemy.y = y
            enemy.judgment_suspended = False
        self.lifted.clear()

    def cancel(self, player):
        self._release()
        self.bound.clear()
        player.x, player.y = self.x, self.y
        player.velocity_y = 0
        player.machine.set_state('IDLE')
        player.reset_animation()
        if player.is_airborne():
            player.fall()
            player._set_frame(2)
        else:
            player._sync_movement()

    def update(self, dt, player):
        self.age = min(self.DURATION, self.age + max(0, dt))
        t = self.age
        rise = smooth(t / self.BIND)
        descent = smooth((t - self.COLLAPSE) / (self.DURATION - self.COLLAPSE))
        player.x = self.x
        player.y = self.y + (self.hover_y - self.y) * rise * (1 - descent)
        player.velocity_y = 0
        player.face_dir = self.facing
        if not self.binding_done and t >= self.BIND:
            self.binding_done = True
            candidates = [e for e in player.enemies if e.health > 0 and self._in_area(e)
                          and getattr(e, 'form', '') != 'transforming']
            self.bound = sorted(candidates, key=lambda e: abs(e.x - self.center_x))[:self.MAX_BOUND]
            self._damage(self.bound, self.BIND_DAMAGE, player)
            for enemy in self.bound:
                # 보스는 구속 피해만 받으며 이동·변신을 강제로 막지 않습니다.
                if enemy.health > 0 and not hasattr(enemy, 'form'):
                    self.lifted[enemy] = enemy.y
                    enemy.judgment_suspended = True
        if not self.collapsed:
            lift = 150 * smooth((t - self.BIND) / (self.GATE - self.BIND))
            for enemy, y in self.lifted.items():
                enemy.y = y + lift
        while self.pulse_index < len(self.PULSES) and t >= self.PULSES[self.pulse_index]:
            self._damage([e for e in self.bound if self._in_area(e)], self.PULSE_DAMAGE, player)
            self.pulse_index += 1
        if not self.collapsed and t >= self.COLLAPSE:
            self.collapsed = True
            self._damage([e for e in player.enemies if self._in_area(e)], self.FINAL_DAMAGE, player)
            self._release()
            player.shake_remaining = max(player.shake_remaining, .38)
        if t >= self.DURATION:
            self.cancel(player)
            return True
        return False

    def _effect(self, sheet, index, x, y, width, height, opacity=1, angle=0):
        row, col = divmod(index, 2)
        x0, x1 = round(col * sheet.w / 2), round((col + 1) * sheet.w / 2)
        y0, y1 = round(row * sheet.h / 2), round((row + 1) * sheet.h / 2)
        sheet.opacify(max(0, min(1, opacity)))
        sheet.clip_composite_draw(x0, sheet.h - y1, x1 - x0, y1 - y0, angle, '',
                                  x, y, max(1, width), max(1, height))

    def _chain(self, x0, y0, x1, y1, age, alpha):
        growth = smooth(age / .28)
        x1, y1 = x0 + (x1 - x0) * growth, y0 + (y1 - y0) * growth
        # 각각의 사슬 고리를 곡선 위에 배치해 구속 방향이 명확하게 보이게 합니다.
        canvas.SDL_SetRenderDrawColor(canvas.renderer, *faded((134, 243, 199), alpha), 255)
        for index in range(13):
            u = index / 12
            x = x0 + (x1 - x0) * u + sin(u * pi) * 22
            y = y0 + (y1 - y0) * u
            angle = atan2(y1 - y0, x1 - x0 + 22 * cos(u * pi))
            dx, dy = cos(angle), sin(angle)
            points = [(x + dx * cos(a) * 10 - dy * sin(a) * 5,
                       y + dy * cos(a) * 10 + dx * sin(a) * 5) for a in (i * tau / 8 for i in range(9))]
            # 선분마다 SDL을 호출하지 않고 고리 전체를 한 번에 보냅니다.
            for offset in (0, 1):
                vertices = (canvas.SDL_Point * len(points))(*(
                    canvas.SDL_Point(round(px) + offset, round(canvas.get_canvas_height() - py))
                    for px, py in points))
                canvas.SDL_RenderDrawLines(canvas.renderer, vertices, len(points))

    def _body(self, player, image):
        row, col = divmod(self.pose, 4)
        x0, x1 = round(col * image.w / 4), round((col + 1) * image.w / 4)
        y0, y1 = round(row * image.h / 2), round((row + 1) * image.h / 2)
        image.opacify(1)
        image.clip_composite_draw(x0, image.h - y1, x1 - x0, y1 - y0,
                                  0, 'h' if self.facing < 0 else '', player.x,
                                  player.y + (.935 - .5) * self.SPRITE_SIZE,
                                  self.SPRITE_SIZE, self.SPRITE_SIZE)

    def draw(self, player):
        sheet, body = player.images['apocalypse_fx'], player.images['apocalypse']
        t = self.age
        end = max(0, min(1, (self.DURATION - t) / .35))
        opening = smooth((t - .62) / .46)
        close = 1 - smooth((t - self.COLLAPSE) / .24)
        blend = c_int()
        canvas.SDL_GetRenderDrawBlendMode(canvas.renderer, byref(blend))
        canvas.SDL_SetRenderDrawBlendMode(canvas.renderer, canvas.SDL_BLENDMODE_ADD)
        try:
            # 문 중심의 불투명한 검은 심연을 유지하기 위해 일반 알파 합성을 사용합니다.
            if opening * close > 0:
                size = (610 + 12 * sin(t * 7)) * opening * close
                self._effect(sheet, 0, self.gate_x, self.gate_y, size, size, opening * close)
            self._effect(sheet, 1, self.x, self.floor + 8, 320 + 70 * sin(t * 2), 90, .8 * end)
            if t < self.BIND:
                self._effect(sheet, 1, player.x, player.y + 130, 320, 320,
                             .6 * smooth(t / .2), t * .6)
                self._effect(sheet, 3, player.x + self.facing * 80, player.y + 125,
                             140, 140, smooth(t / .2))
            if self.BIND <= t < self.COLLAPSE + .16:
                alpha = min(1, (self.COLLAPSE + .16 - t) / .16)
                anchors = self.bound or [None] * 3
                for index, enemy in enumerate(anchors):
                    if enemy is not None and enemy.health <= 0:
                        continue
                    x = enemy.x if enemy else self.center_x + (index - 1) * 100
                    y = enemy.y if enemy else self.center_y
                    self._effect(sheet, 1, x, self.floor + 8, 130, 45, alpha)
                    for side in (-1, 1):
                        self._chain(x + side * 60, self.floor + 12,
                                    x + side * 28, y + 38, t - self.BIND, alpha)
                    rune_circle(x, y + 16, 43, t, alpha, squash=.38)
            for index, moment in enumerate(self.PULSES):
                age = t - moment
                if 0 <= age < .24:
                    strength = 1 - age / .24
                    angle = tau * index / 6
                    x0 = self.gate_x + cos(angle) * 222
                    y0 = self.gate_y + sin(angle) * 222
                    targets = [e for e in self.bound if e.health > 0 and self._in_area(e)]
                    for enemy in targets or [None]:
                        x1 = enemy.x if enemy else self.center_x
                        y1 = enemy.y + 20 if enemy else self.center_y
                        stroke(x0, y0, x1, y1, faded((24, 123, 105), strength), 12)
                        stroke(x0, y0, x1, y1, faded((99, 238, 193), strength), 6)
                        stroke(x0, y0, x1, y1, faded((228, 255, 222), strength), 2)
                    rune_circle(x0, y0, 32 + 18 * age, t, strength)
            if t >= self.COLLAPSE:
                elapsed = t - self.COLLAPSE
                progress = elapsed / (self.DURATION - self.COLLAPSE)
                # 책을 닫은 직후 수축한 핵이 파편과 함께 크게 터집니다.
                burst = smooth((elapsed - .07) / .32)
                size = 120 + 610 * burst
                self._effect(sheet, 2, self.center_x, self.center_y, size, size, end)
                for radius, alpha in ((130 + 640 * progress, .8), (70 + 480 * progress, .5)):
                    arc(self.center_x, self.center_y, radius, faded((166, 255, 219), end * alpha),
                        phase=t, width=2)
                for index in range(22):
                    angle = index * 2.4
                    radius = 110 + progress * (280 + index % 5 * 35)
                    x = self.center_x + cos(angle) * radius
                    y = self.center_y + sin(angle) * radius * .67
                    page(x, y, (12 + index % 4 * 4) * end, angle + t, end)
            for index in range(9):
                angle = t * 2.5 + index * tau / 9
                page(player.x + cos(angle) * 120, player.y + 135 + sin(angle) * 95,
                     14 + index % 3 * 3, -angle * .4, end * .8)
            self._body(player, body)
        finally:
            body.opacify(1)
            sheet.opacify(1)
            canvas.SDL_SetRenderDrawBlendMode(canvas.renderer, blend.value)
