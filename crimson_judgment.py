"""진홍의 심판: 악마 변신 중 L로 사용하는 돌진, 공중 참격, 낙하 피니시."""
from ctypes import byref, c_int
from math import cos, pi, sin, tau

import pico2d.pico2d as canvas
from eclipse_hunt import arc, stroke, faded


def ease(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


class CrimsonJudgment:
    COOLDOWN = 9.0
    CHARGE = .32
    DASH_END = .58
    RISE_END = .80
    CUTS = (.88, 1.06, 1.24, 1.42)
    DIVE = 1.52
    IMPACT = 1.82
    DURATION = 2.48
    DASH_DAMAGE = 14
    CUT_DAMAGE = 14
    FINISH_DAMAGE = 72
    RADIUS = 430
    SPRITE_SIZE = 440
    FOOT_ANCHORS = (.815, .765, .745, .745)

    def __init__(self, player):
        self.age = 0.0
        self.start_x, self.start_y = player.x, player.y
        self.facing = player.face_dir
        targets = [e for e in player.enemies if e.health > 0
                   and 0 <= (e.x - player.x) * self.facing <= 650
                   and abs(e.y - player.y) < 300]
        target = min(targets, key=lambda e: abs(e.x - player.x), default=None)
        distance = min(560, max(220, (target.x - player.x) * self.facing + 100)) if target else 440
        margin = 130 * player.DRAW_SCALE
        self.end_x = max(margin, min(player.canvas_width - margin,
                                     player.x + self.facing * distance))
        self.ground = player.ground_y
        self.apex = min(720, max(self.start_y, self.ground + 150) + 170)
        self.dash_hits = set()
        self.lifted = {}
        self.cut_index = 0
        self.impacted = False
        self.released = False
        self.trails = []
        self.trail_clock = 0.0

    @property
    def controlling(self):
        return self.age < self.DURATION

    @property
    def pose(self):
        t = self.age
        if t < self.CHARGE:
            return min(3, int(t / self.CHARGE * 4))
        if t < self.RISE_END:
            return 4 + min(3, int((t - self.CHARGE) / (self.RISE_END - self.CHARGE) * 4))
        if t < self.DIVE:
            return 8 + min(3, int((t - self.RISE_END) / (self.DIVE - self.RISE_END) * 4))
        if t < self.IMPACT:
            return 12 + int(t >= self.DIVE + .12)
        return 14 if t < self.IMPACT + .40 else 15

    def _capture(self, enemy):
        # 보스는 위치를 강제로 바꾸지 않고 동일한 공격 판정만 받습니다.
        if (enemy.health > 0 and not hasattr(enemy, 'form') and enemy not in self.lifted):
            self.lifted[enemy] = enemy.y
            enemy.judgment_suspended = True

    def _release(self):
        for enemy, original_y in self.lifted.items():
            enemy.y = original_y
            enemy.judgment_suspended = False
        self.lifted.clear()
        self.released = True

    def cancel(self, player):
        self._release()
        self.trails.clear()
        player.velocity_y = 0
        player.machine.set_state('IDLE')
        player.reset_animation()
        if player.is_airborne():
            player.fall()
            player._set_frame(2)
        else:
            player._sync_movement()

    def _area_hit(self, player, damage, final=False):
        hit = False
        for enemy in player.enemies:
            if enemy.health <= 0 or getattr(enemy, 'form', '') == 'transforming':
                continue
            radius = self.RADIUS if final else 330
            if (abs(enemy.x - self.end_x) <= radius + enemy.HIT_RADIUS
                    and (enemy in self.lifted or abs(enemy.y - (self.ground + 180)) < 420)):
                enemy.take_damage(damage)
                if not final:
                    self._capture(enemy)
                hit = True
        if hit:
            player.hitstop_remaining = max(player.hitstop_remaining, .085 if final else .025)
        player.shake_remaining = max(player.shake_remaining, .34 if final else .10)

    def update(self, dt, player):
        previous = self.age
        self.age = min(self.DURATION, self.age + max(0, dt))
        t = self.age
        old_x = player.x
        if t <= self.CHARGE:
            player.x, player.y = self.start_x, self.start_y
        elif t <= self.DASH_END:
            progress = ease((t - self.CHARGE) / (self.DASH_END - self.CHARGE))
            player.x = self.start_x + (self.end_x - self.start_x) * progress
            player.y = self.start_y
        elif t <= self.RISE_END:
            player.x = self.end_x
            player.y = self.start_y + (self.apex - self.start_y) * ease(
                (t - self.DASH_END) / (self.RISE_END - self.DASH_END))
        elif t < self.DIVE:
            phase = (t - self.RISE_END) / (self.DIVE - self.RISE_END)
            margin = 130 * player.DRAW_SCALE
            player.x = max(margin, min(player.canvas_width - margin,
                                      self.end_x + self.facing * 65 * sin(phase * tau * 2)))
            player.y = self.apex + 15 * sin(phase * tau)
        elif t < self.IMPACT:
            progress = ((t - self.DIVE) / (self.IMPACT - self.DIVE)) ** 2
            player.x = self.end_x
            player.y = self.apex + (self.ground - self.apex) * progress
        else:
            player.x, player.y = self.end_x, self.ground
        player.face_dir = self.facing
        player.velocity_y = 0
        if t > self.CHARGE and previous < self.DASH_END:
            for enemy in player.enemies:
                if (enemy.health > 0 and enemy not in self.dash_hits
                        and getattr(enemy, 'form', '') != 'transforming'
                        and min(old_x, player.x) - 90 <= enemy.x <= max(old_x, player.x) + 90
                        and abs(enemy.y - (player.y + 100)) < 150 + enemy.HIT_RADIUS):
                    enemy.take_damage(self.DASH_DAMAGE)
                    self.dash_hits.add(enemy)
                    self._capture(enemy)
                    player.hitstop_remaining = max(player.hitstop_remaining, .025)
        while self.cut_index < len(self.CUTS) and t >= self.CUTS[self.cut_index]:
            self._area_hit(player, self.CUT_DAMAGE)
            self.cut_index += 1
        if not self.impacted and t >= self.IMPACT:
            self.impacted = True
            self._release()
            self._area_hit(player, self.FINISH_DAMAGE, final=True)
        if not self.released:
            lift = max(0, player.y - self.start_y) * .75
            for enemy, original_y in self.lifted.items():
                enemy.y = original_y + lift
        self.trails = [trail for trail in self.trails if t - trail[0] < .22]
        if self.CHARGE < t < self.IMPACT:
            self.trail_clock += t - previous
            if self.trail_clock >= .035:
                self.trail_clock %= .035
                self.trails.append((t, player.x, player.y, self.pose))
        if t >= self.DURATION:
            self.cancel(player)
            return True
        return False

    def _sprite(self, sheet, pose, x, y, opacity=1):
        row, col = divmod(pose, 4)
        left, right = round(col * sheet.w / 4), round((col + 1) * sheet.w / 4)
        top, bottom = round(row * sheet.h / 4), round((row + 1) * sheet.h / 4)
        size = self.SPRITE_SIZE
        sheet.opacify(opacity)
        sheet.clip_composite_draw(left, sheet.h - bottom, right - left, bottom - top,
                                  0, 'h' if self.facing < 0 else '', x,
                                  y + (self.FOOT_ANCHORS[row] - .5) * size, size, size)

    def _effect(self, sheet, index, x, y, width, height, alpha=1, angle=0):
        row, col = divmod(index, 2)
        left, right = round(col * sheet.w / 2), round((col + 1) * sheet.w / 2)
        top, bottom = round(row * sheet.h / 2), round((row + 1) * sheet.h / 2)
        sheet.opacify(max(0, min(1, alpha)))
        sheet.clip_composite_draw(left, sheet.h - bottom, right - left, bottom - top,
                                  angle, 'h' if self.facing < 0 else '', x, y, width, height)

    def draw(self, player):
        t = self.age
        sprite, fx = player.images['crimson'], player.images['crimson_fx']
        blend = c_int()
        canvas.SDL_GetTextureBlendMode(fx.texture, byref(blend))
        canvas.SDL_SetTextureBlendMode(fx.texture, canvas.SDL_BLENDMODE_ADD)
        try:
            fade = min(1, t / .15, (self.DURATION - t) / .22)
            if t < self.DASH_END:
                pulse = min(1, t / self.CHARGE)
                self._effect(fx, 1, self.start_x, self.start_y + 8,
                             160 + 230 * pulse, 110, fade * .85)
                for radius in (62, 95):
                    arc(self.start_x, self.start_y + 8, radius, (236, 63, 66),
                        phase=t * 2, squash=.22, width=2)
                for index in range(12):
                    angle = tau * index / 12 + t * 3
                    radius = 130 * (1 - pulse) + 35
                    x = self.start_x + cos(angle) * radius
                    y = self.start_y + 110 + sin(angle) * radius
                    stroke(x, y, x + self.facing * 10, y + 6, (255, 163, 112), 2)
            for born, x, y, pose in self.trails:
                self._sprite(sprite, pose, x, y, .30 * (1 - (t - born) / .22))
            if self.CHARGE <= t < self.RISE_END:
                for index in range(5):
                    height = 65 + index * 18
                    stroke(player.x - self.facing * (250 + index * 23), player.y + height,
                           player.x + self.facing * 150, player.y + height + 3,
                           (255, 75 + index * 24, 84 + index * 20), 2)
                self._effect(fx, 0, player.x + self.facing * 55, player.y + 145,
                             400, 300, .75, -.35 * self.facing)
            for index, moment in enumerate(self.CUTS):
                age = t - moment
                if 0 <= age < .30:
                    alpha = (1 - age / .30) ** .65
                    angle = (.65 if index % 2 == 0 else -.65) * self.facing
                    self._effect(fx, 0, self.end_x, self.apex + 85,
                                 600 + 100 * age, 420, alpha, angle)
                    self._effect(fx, 0, self.end_x, self.apex + 85,
                                 500, 350, alpha * .35, angle + pi)
            if self.DIVE <= t < self.IMPACT:
                self._effect(fx, 0, player.x, player.y + 180, 320, 430, .8, -pi / 2)
                stroke(player.x, player.y + 35, player.x, self.apex + 160, (255, 221, 188), 3)
            if t >= self.IMPACT:
                impact_age = t - self.IMPACT
                progress = min(1, impact_age / (self.DURATION - self.IMPACT))
                strength = (1 - progress) ** .7
                self._effect(fx, 3, self.end_x, self.ground + 75,
                             440 + 700 * progress, 370 + 230 * progress, strength * .85)
                self._effect(fx, 1, self.end_x, self.ground + 12,
                             300 + 1300 * progress, 220 + 180 * progress, strength)
                for index, offset in enumerate((-360, -235, -115, 115, 235, 360)):
                    rise = ease((impact_age - abs(offset) / 2500) / .12)
                    height = (270 + 65 * (index % 3)) * rise
                    if height > 1:
                        self._effect(fx, 2, self.end_x + offset, self.ground + height * .47,
                                     180, height, strength)
                for index in range(28):
                    angle = pi * ((index * .618) % 1)
                    distance = 80 + (180 + (index % 7) * 40) * progress
                    x = self.end_x + cos(angle) * distance
                    y = self.ground + sin(angle) * distance * .8 - 90 * progress ** 2
                    stroke(x, y, x - cos(angle) * 14 * strength,
                           y - sin(angle) * 23 * strength, faded((255, 172, 90), strength), 2)
            self._sprite(sprite, self.pose, player.x, player.y)
        finally:
            sprite.opacify(1)
            fx.opacify(1)
            canvas.SDL_SetTextureBlendMode(fx.texture, blend.value)
