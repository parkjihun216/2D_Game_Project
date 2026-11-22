"""흑월 붕괴: 봉인 화살, 흡인 결계, 자수정 파열과 악마의 잔불."""
from math import atan2, cos, hypot, sin, tau

from pico2d import draw_circle, draw_line

from eclipse_hunt import arc, faded, stroke


def crystal(x, y, width, height, lean=0, brightness=1):
    """두 면의 색을 나눠 채운 수정 가시. 아래쪽이 지면에 고정됩니다."""
    if height < 1 or width < 1:
        return
    for row in range(int(height) + 1):
        t = row / height
        center = x + lean * t
        half = width * (1 - t) / 2
        draw_line(center - half, y + row, center, y + row, *faded((117, 48, 199), brightness))
        draw_line(center, y + row, center + half, y + row, *faded((200, 137, 255), brightness))
    stroke(x, y, x + lean, y + height, faded((250, 225, 255), brightness), 2)
    stroke(x - width / 2, y, x + lean, y + height, faded((181, 102, 248), brightness))


def magic_bow(x, y, angle, radius, brightness=1):
    arc(x, y, radius, faded((227, 167, 255), brightness),
        phase=angle - tau / 4, sweep=tau / 2, width=3)
    nx, ny = -sin(angle), cos(angle)
    grip_x, grip_y = x - cos(angle) * radius * .48, y - sin(angle) * radius * .48
    for side in (-1, 1):
        stroke(x + nx * radius * side, y + ny * radius * side,
               grip_x, grip_y, faded((210, 145, 255), brightness), 2)


class BlackMoon:
    WINDUP = .20
    FLIGHT = .15
    RELEASE = .43
    GATHER = .60
    COLLAPSE = .16
    BLAST_LIFE = .48
    FIRE_LIFE = 1.20
    COOLDOWN = 4.0
    PULL_RADIUS = 300
    BLAST_RADIUS = 235
    PULL_SPEED = 430
    FIRE_INTERVAL = .30
    FIRE_DAMAGE = 6

    def __init__(self, player):
        self.facing = player.face_dir
        self.empowered = player.demon_remaining > 0
        self.airborne = player.is_airborne()
        self.age = 0.0
        self.launched = self.detonated = False
        self.origin = None
        self.platform = None
        self.offset_x = self.base_y = 0.0
        self.next_burn = 0.0

    @property
    def controlling(self):
        return self.age < self.RELEASE

    @property
    def impact_time(self):
        return self.WINDUP + self.FLIGHT

    @property
    def burst_time(self):
        return self.impact_time + self.GATHER + self.COLLAPSE

    @property
    def x(self):
        return self.offset_x + (self.platform.x if self.platform else 0)

    @property
    def y(self):
        return self.platform.top if self.platform else self.base_y

    def launch(self, player):
        self.launched = True
        ox, oy = player.x + self.facing * 42, player.y + 116
        self.origin = ox, oy
        # 수직 조준은 착탄할 지형이 결정합니다. 좌우는 시전 시작 방향으로 고정합니다.
        targets = [e for e in player.enemies if e.health > 0
                   and 70 <= (e.x - player.x) * self.facing <= 640
                   and player.ground_y <= e.y <= oy + 80]
        nearest = min(targets, key=lambda e: abs(e.x - player.x), default=None)
        tx = nearest.x if nearest else player.x + self.facing * 280
        tx = max(24, min(player.canvas_width - 24, tx))
        ty = player.ground_y
        # 목표의 발 높이 아래 지형을 겨냥합니다. 머리 위 선반을 목표 바닥으로 고르지 않습니다.
        ceiling = min(player.y, nearest.y - nearest.FOOT_OFFSET + 8) if nearest else player.y
        for platform in player.platforms:
            if ty < platform.top <= ceiling and platform.supports(tx):
                ty = platform.top
        best = 1.0
        for platform in player.platforms:
            if not ty <= platform.top < oy - 1:
                continue
            t = (oy - platform.top) / (oy - ty)
            cross_x = ox + (tx - ox) * t
            if t <= best and platform.supports(cross_x):
                best, self.platform = t, platform
        self.offset_x = ox + (tx - ox) * best - (self.platform.x if self.platform else 0)
        self.base_y = oy + (ty - oy) * best

    def _nearby(self, player, radius, height):
        return (e for e in player.enemies if e.health > 0
                and abs(e.x - self.x) <= radius + e.HIT_RADIUS
                and self.y - e.HIT_RADIUS <= e.y <= self.y + height + e.HIT_RADIUS)

    def update(self, dt, player):
        previous = self.age
        self.age += dt
        if not self.launched and self.age >= self.WINDUP:
            self.launch(player)
        if not self.launched:
            return False
        # 흡인은 폭발 전까지 지속되며 O 시전 중에도 결계는 독립적으로 동작합니다.
        pull_dt = max(0, min(self.age, self.burst_time) - max(previous, self.impact_time))
        if pull_dt:
            for enemy in self._nearby(player, self.PULL_RADIUS, 185):
                enemy.pull_toward(self.x, self.PULL_SPEED * pull_dt, player)
        if not self.detonated and self.age >= self.burst_time:
            self.detonated = True
            for enemy in self._nearby(player, self.BLAST_RADIUS, 220):
                enemy.take_damage(85 if self.empowered else 65)
            player.hitstop_remaining = max(player.hitstop_remaining, .065)
            player.shake_remaining = max(player.shake_remaining, .28)
            self.next_burn = self.burst_time + self.FIRE_INTERVAL
        if self.empowered and self.detonated:
            while self.next_burn <= min(self.age, self.burst_time + self.FIRE_LIFE) + 1e-10:
                for enemy in self._nearby(player, self.BLAST_RADIUS * .82, 70):
                    enemy.take_damage(self.FIRE_DAMAGE)
                self.next_burn += self.FIRE_INTERVAL
        life = self.FIRE_LIFE + .20 if self.empowered else self.BLAST_LIFE
        return self.age >= self.burst_time + life

    def draw_archer(self, player):
        p = min(1, self.age / self.WINDUP)
        # 몸은 낮게 숙이고 활 앞의 마력 활이 회전한 뒤 아래로 조준합니다.
        sheet = player.images['demon' if self.empowered else 'human']
        cell, size = player.CELL, player.CELL * player.DRAW_SCALE
        angle = -self.facing * (.28 if self.airborne else .10) * sin(p * tau / 4)
        frame = min(3, int(self.age / self.RELEASE * 4))
        crouch = 0 if self.airborne else 14 * sin(p * tau / 4)
        for back, alpha in ((2, .13), (1, .25), (0, 1)):
            sheet.opacify(alpha)
            sheet.clip_composite_draw(frame * cell, cell, cell, cell, angle + back * .05 * self.facing,
                                      'h' if self.facing < 0 else '',
                                      player.x - self.facing * back * 13,
                                      player.y + 112 - crouch + back * 3, size, size)
        sheet.opacify(1)
        if self.age < self.WINDUP:
            x, y = player.x + self.facing * 39, player.y + 112
            for trail in range(3):
                arc(x, y, 46 + trail * 7, faded((208, 142, 255), 1 - trail * .22),
                    phase=self.facing * (p * tau - trail * .3), sweep=tau * .7, squash=.85, width=2)
                magic_bow(x, y, self.facing * (p * tau - trail * .22), 51, 1 - trail * .3)

    def draw_ground(self):
        if not self.launched:
            return
        if self.age < self.impact_time:
            arc(self.x, self.y + 3, 28, (220, 158, 255), squash=.3, width=2)
            return
        since = self.age - self.impact_time
        fade = max(0, 1 - max(0, self.age - self.burst_time) / (
            self.FIRE_LIFE + .20 if self.empowered else self.BLAST_LIFE))
        radius = self.BLAST_RADIUS * min(1, .25 + since * 6)
        for size, phase, color in ((radius, self.age * 2, (153, 72, 238)),
                                    (radius * .83, -self.age * 3, (239, 183, 255))):
            arc(self.x, self.y + 5, size, faded(color, fade), phase=phase,
                sweep=tau * .93, squash=.26, width=2)
            for i in range(12):
                a = i * tau / 12 + phase
                x, y = self.x + cos(a) * size, self.y + 5 + sin(a) * size * .26
                stroke(x - 5, y - 5, x + 5, y + 5, faded(color, fade))
                stroke(x - 5, y + 5, x + 5, y - 5, faded(color, fade))
        if since < .18:
            arc(self.x, self.y + 12, 26 + since * 180, (249, 217, 255),
                phase=.3, sweep=tau * .8, squash=.7, width=3)

    def _draw_moon(self):
        t = self.age - self.impact_time
        gather = min(1, t / self.GATHER)
        collapse = max(0, (t - self.GATHER) / self.COLLAPSE)
        radius = (22 + 57 * gather) * (1 - .78 * collapse)
        x, y = self.x, self.y + 100 + 22 * gather
        # 여러 겹의 코로나 안쪽을 검게 채워 배경과 구분되는 검은 달을 만듭니다.
        for extra, color in ((13, (42, 17, 65)), (8, (87, 33, 139)), (3, (178, 90, 245)), (0, (14, 7, 26))):
            draw_circle(x, y, max(1, int(radius + extra)), *color, filled=True)
        arc(x, y, radius + 2, (240, 196, 255), phase=self.age * 4, sweep=tau * .75, width=2)
        for orbit in range(3):
            arc(x, y, radius + 22 + orbit * 13, (149, 68, 215),
                phase=self.age * (3 + orbit) + orbit, sweep=tau * .63, squash=.35 + orbit * .23)
        for i in range(28):
            phase = (i / 28 + t * 1.6) % 1
            a = i * 2.4 + phase * 2.8
            r = radius + (1 - phase) * 180
            px, py = x + cos(a) * r, y + sin(a) * r * .65
            stroke(px, py, px - cos(a + .6) * 14, py - sin(a + .6) * 10,
                   (204, 137, 251), 2)
        for i in range(6):
            a = i * tau / 6 - self.age * 2
            crystal(x + cos(a) * (radius + 22), y + sin(a) * (radius + 22), 9, 20, cos(a) * 8)
        if self.empowered:
            for i in range(4):
                a = i * tau / 4 + tau / 8
                bx, by = x + cos(a) * 155, y + sin(a) * 126
                toward = atan2(y - by, x - bx)
                magic_bow(bx, by, toward, 33)
                if collapse > 0:
                    end_x, end_y = bx + (x - bx) * collapse, by + (y - by) * collapse
                    stroke(bx, by, end_x, end_y, (246, 218, 255), 3)

    def _draw_blast(self):
        t = (self.age - self.burst_time) / self.BLAST_LIFE
        if not 0 <= t < 1:
            return
        fade = min(1, (1 - t) * 2)
        growth = min(1, t * 7)
        x, y = self.x, self.y
        for i in range(-4, 5):
            height = (190 - abs(i) * 23 + (i % 2) * 37) * growth
            crystal(x + i * 40, y + 3, 36 + 12 * (1 - abs(i) / 5), height,
                    i * 16, fade)
        for index in range(3):
            radius = 30 + (self.BLAST_RADIUS + index * 38) * min(1, t * 2)
            arc(x, y + 13 + index * 13, radius, faded((231, 165, 255), fade), squash=.3, width=3 - index)
        for i in range(20):
            a = (i + .5) * tau / 40
            distance = 40 + 260 * t
            px, py = x + cos(a) * distance, y + 20 + sin(a) * distance - 95 * t * t
            crystal(px, py, 8 * fade, (14 + i % 4 * 4) * fade, cos(a) * 13, fade)
        if t < .25:
            flash = 1 - t / .25
            draw_circle(x, y + 110, max(1, int(78 * flash)), 255, 236, 255, filled=True)
            stroke(x, y + 10, x, y + 300 * flash, (255, 237, 255), 5)
            stroke(x - 170 * flash, y + 110, x + 170 * flash, y + 110, (255, 237, 255), 4)

    def draw_effects(self, player):
        if not self.launched:
            return
        if self.age < self.impact_time:
            t = max(0, (self.age - self.WINDUP) / self.FLIGHT)
            ox, oy = self.origin
            dx, dy = self.x - ox, self.y - oy
            length = hypot(dx, dy) or 1
            x, y = ox + dx * t, oy + dy * t
            image = player.images['rain_arrow']
            image.opacify(1)
            image.composite_draw(atan2(dx, -dy), '', x - dx / length * 65,
                                 y - dy / length * 65, 42, 170)
            stroke(ox, oy, x, y, (215, 154, 255), 2)
        elif not self.detonated:
            self._draw_moon()
        else:
            self._draw_blast()
            fire_age = self.age - self.burst_time
            if self.empowered and fire_age < self.FIRE_LIFE + .2:
                image = player.images['witchfire']
                width = image.w // 4
                fade = min(1, (self.FIRE_LIFE + .2 - fire_age) / .35)
                image.opacify(fade)
                for i in range(-3, 4):
                    height = 90 + 18 * sin(fire_age * 15 + i)
                    frame = (int(fire_age * 12) + i) % 4
                    image.clip_draw(frame * width, 0, width, image.h,
                                    self.x + i * 52, self.y + height * .44, 97, height)
                image.opacify(1)
