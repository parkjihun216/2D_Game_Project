"""월식 사냥: 공중제비, 마력 조준, 관통 사격과 지연 균열."""
from dataclasses import dataclass, field
from math import atan2, cos, hypot, sin, tau

from pico2d import draw_line


def stroke(x1, y1, x2, y2, color, width=1):
    length = hypot(x2 - x1, y2 - y1) or 1
    nx, ny = -(y2 - y1) / length, (x2 - x1) / length
    for i in range(width):
        offset = i - (width - 1) / 2
        draw_line(x1 + nx * offset, y1 + ny * offset,
                  x2 + nx * offset, y2 + ny * offset, *color)


def arc(x, y, radius, color, phase=0, sweep=tau, squash=1, width=1):
    steps = max(8, int(48 * sweep / tau))
    for i in range(steps):
        a, b = phase + sweep * i / steps, phase + sweep * (i + 1) / steps
        stroke(x + cos(a) * radius, y + sin(a) * radius * squash,
               x + cos(b) * radius, y + sin(b) * radius * squash, color, width)


def faded(color, alpha):
    return tuple(int(c * max(0, min(1, alpha))) for c in color)


@dataclass
class MoonRift:
    x: float
    y: float
    dx: float
    dy: float
    damage: int
    hit: set
    age: float = 0
    erupted: bool = False
    DELAY = .15
    LIFE = .43
    RADIUS = 54

    def update(self, dt, player):
        self.age += dt
        if not self.erupted and self.age >= self.DELAY:
            self.erupted = True
            for enemy in player.enemies:
                if (enemy.health > 0 and enemy not in self.hit
                        and hypot(enemy.x - self.x, enemy.y - self.y) <= self.RADIUS + enemy.HIT_RADIUS):
                    enemy.take_damage(self.damage)
                    self.hit.add(enemy)
        return self.age < self.LIFE

    def draw(self):
        if self.age < self.DELAY:
            length = 20 + 26 * self.age / self.DELAY
            stroke(self.x - self.dx * length, self.y - self.dy * length,
                   self.x + self.dx * length, self.y + self.dy * length, (185, 93, 245), 2)
            return
        t = (self.age - self.DELAY) / (self.LIFE - self.DELAY)
        color = faded((226, 157, 255), 1 - t)
        arc(self.x, self.y, 12 + 65 * t, color, squash=.7, width=2)
        for i in range(6):
            angle = i * tau / 6 + atan2(self.dy, self.dx)
            dx, dy = cos(angle), sin(angle)
            radius = 10 + 70 * t
            px, py = self.x + dx * radius, self.y + dy * radius
            size = 21 * (1 - t)
            stroke(px - dx * size, py - dy * size, px + dx * size, py + dy * size, color, 2)
            stroke(px - dy * size * .3, py + dx * size * .3,
                   px + dx * size, py + dy * size, color)
        if t < .3:
            stroke(self.x, self.y - 44 * (1 - t), self.x, self.y + 44 * (1 - t), (255, 236, 255), 3)


@dataclass
class EclipseBolt:
    x: float
    y: float
    dx: float
    dy: float
    damage: int
    burst_damage: int
    hit: set = field(default_factory=set)
    burst_hit: set = field(default_factory=set)
    travelled: float = 0
    next_rift: float = 48
    age: float = 0
    SPEED = 2350
    RANGE = 1500

    def update(self, dt, player, rifts):
        self.age += dt
        length = min(self.SPEED * dt, self.RANGE - self.travelled)
        for enemy in player.enemies:
            if enemy.health <= 0 or enemy in self.hit:
                continue
            ex, ey = enemy.x - self.x, enemy.y - self.y
            along = max(0, min(length, ex * self.dx + ey * self.dy))
            if hypot(ex - along * self.dx, ey - along * self.dy) <= enemy.HIT_RADIUS + 14:
                enemy.take_damage(self.damage)
                self.hit.add(enemy)
                player.eclipse_impact()
        end = self.travelled + length
        while self.next_rift <= end:
            offset = self.next_rift - self.travelled
            rifts.append(MoonRift(self.x + self.dx * offset, self.y + self.dy * offset,
                                  self.dx, self.dy, self.burst_damage, self.burst_hit))
            self.next_rift += 76
        self.x += self.dx * length
        self.y += self.dy * length
        self.travelled = end
        return self.travelled < self.RANGE

    def draw(self, image):
        length = min(270, self.travelled + 70)
        for width, color in ((15, (64, 24, 103)), (8, (145, 59, 227)), (3, (255, 237, 255))):
            stroke(self.x - self.dx * length, self.y - self.dy * length, self.x, self.y, color, width)
        for side in (-1, 1):
            last_x, last_y = self.x, self.y
            for i in range(1, 19):
                distance = i * length / 18
                wave = side * sin(i * .65 - self.age * 30) * 17
                px = self.x - self.dx * distance - self.dy * wave
                py = self.y - self.dy * distance + self.dx * wave
                stroke(last_x, last_y, px, py, (189, 108, 255), 2)
                last_x, last_y = px, py
            stroke(self.x, self.y, self.x - self.dx * 39 - self.dy * side * 18,
                   self.y - self.dy * 39 + self.dx * side * 18, (255, 231, 255), 3)
        image.opacify(1)
        image.composite_draw(atan2(self.dx, -self.dy), '',
                             self.x - self.dx * 110, self.y - self.dy * 110, 56, 250)


class EclipseHunt:
    FLIP_TIME = .34
    FIRE_TIME = .64
    RELEASE_TIME = .82
    COOLDOWN = 2.8
    RETREAT = 145
    RISE = 160

    def __init__(self, player):
        self.facing = player.face_dir
        self.empowered = player.demon_remaining > 0
        self.start_x, self.start_y = player.x, player.y
        self.age = 0
        self.fired = False
        self.released = False
        self.bolts, self.rifts, self.trails = [], [], []
        self.next_trail = 0
        self.impact_played = False
        self.angle = -.3

    @property
    def controlling(self):
        return not self.released

    @property
    def evading(self):
        return .04 <= self.age < .29

    def origins(self, player):
        origins = [(player.x + self.facing * 43, player.y + 124)]
        if self.empowered:
            origins.extend((player.x - self.facing * 30, player.y + y) for y in (57, 207))
        return origins

    def fire(self, player):
        self.fired = True
        x, y = self.origins(player)[0]
        targets = [e for e in player.enemies if e.health > 0
                   and 50 < (e.x - x) * self.facing < EclipseBolt.RANGE
                   and abs(e.y - y) < 650]
        target = min(targets, key=lambda e: hypot(e.x - x, e.y - y), default=None)
        target_x = target.x if target else x + self.facing * 900
        target_y = target.y if target else y - 280
        self.angle = atan2(target_y - y, abs(target_x - x))
        for ox, oy in self.origins(player):
            dx, dy = target_x - ox, target_y - oy
            length = hypot(dx, dy)
            self.bolts.append(EclipseBolt(ox, oy, dx / length, dy / length,
                                          32 if self.empowered else 45,
                                          12 if self.empowered else 20))

    def update(self, dt, player):
        self.age += dt
        self.trails = [pose for pose in self.trails if self.age - pose[0] < .23]
        # 기존 균열부터 갱신해 새 균열은 생성 후 정확히 0.15초를 기다립니다.
        self.rifts = [rift for rift in self.rifts if rift.update(dt, player)]
        self.bolts = [bolt for bolt in self.bolts if bolt.update(dt, player, self.rifts)]
        if self.controlling:
            p = min(1, self.age / self.FLIP_TIME)
            ease = 1 - (1 - p) ** 2
            margin = 130 * player.DRAW_SCALE
            player.x = max(margin, min(player.canvas_width - margin,
                                       self.start_x - self.facing * self.RETREAT * ease))
            player.y = self.start_y + self.RISE * ease
            player.velocity_y = 0
            if self.age < self.FLIP_TIME and self.age >= self.next_trail:
                self.trails.append((self.age, player.x, player.y, self.facing * tau * p))
                self.next_trail += .045
            if not self.fired and self.age >= self.FIRE_TIME:
                self.fire(player)
            if self.age >= self.RELEASE_TIME:
                self.released = True
                player.velocity_y = -100
                player._set_frame(2)
        return self.released and not self.bolts and not self.rifts

    def draw_body(self, player, x, y, angle, row, frame, opacity=1):
        sheet = player.images['demon' if self.empowered else 'human']
        cell, size = player.CELL, player.CELL * player.DRAW_SCALE
        sheet.opacify(opacity)
        sheet.clip_composite_draw(frame * cell, (3 - row) * cell, cell, cell,
                                  angle, 'h' if self.facing < 0 else '',
                                  x, y + 140 * player.DRAW_SCALE, size, size)
        sheet.opacify(1)

    def draw_archer(self, player):
        for age, x, y, angle in self.trails:
            self.draw_body(player, x, y, angle, 3, 1, .32 * (1 - (self.age - age) / .23))
        if self.age < self.FLIP_TIME:
            p = self.age / self.FLIP_TIME
            self.draw_body(player, player.x, player.y, self.facing * tau * p, 3, 1)
        else:
            if self.empowered:
                wings = player.images['wings']
                wings.opacify(.72)
                wings.draw(player.x, player.y + 146, 365, 235)
                wings.opacify(1)
            self.draw_body(player, player.x, player.y, 0, 2, 3 if self.fired else 1)

    def draw_effects(self, player):
        if self.age < self.FLIP_TIME:
            t = self.age / self.FLIP_TIME
            arc(self.start_x, self.start_y + 12, 34 + t * 100,
                faded((221, 153, 255), 1 - t), phase=.2, sweep=tau * .8, squash=.3, width=3)
        if self.controlling and self.age >= self.FLIP_TIME:
            charge = min(1, (self.age - self.FLIP_TIME) / (self.FIRE_TIME - self.FLIP_TIME))
            for index, (x, y) in enumerate(self.origins(player)):
                radius = (36 + 23 * charge) * (1 if index == 0 else .7)
                arc(x, y, radius, (151, 65, 232), phase=self.age * 3, squash=.85, width=3)
                arc(x, y, radius + 8, (232, 179, 255), phase=-self.age * 4, sweep=tau * .76, squash=.85)
                for i in range(8):
                    angle = i * tau / 8 + self.age * 3
                    px, py = x + cos(angle) * radius, y + sin(angle) * radius * .85
                    stroke(px, py, px + cos(angle) * 9, py + sin(angle) * 9, (234, 189, 255), 2)
                if index:
                    # 유령 활: 삼중 사격의 위아래 발사 지점을 활 형태로 표시합니다.
                    arc(x - self.facing * 20, y, 48, (217, 154, 255),
                        phase=-tau / 4 if self.facing > 0 else tau / 4, sweep=tau / 2, squash=1.2, width=3)
                    stroke(x - self.facing * 20, y - 57, x - self.facing * 42, y, (196, 128, 244))
                    stroke(x - self.facing * 42, y, x - self.facing * 20, y + 57, (196, 128, 244))
                if not self.fired:
                    for i in range(9):
                        a = i * tau / 9 + self.age * 7
                        r = 14 + 88 * ((1 - charge + i / 9) % 1)
                        px, py = x + cos(a) * r, y + sin(a) * r
                        stroke(px, py, px - cos(a) * 11, py - sin(a) * 11, (213, 151, 255), 2)
                    stroke(x - self.facing * (40 + charge * 70), y, x + self.facing * 20, y,
                           (248, 223, 255), 2 + int(charge * 3))
            if self.fired:
                x, y = self.origins(player)[0]
                flash = max(0, 1 - (self.age - self.FIRE_TIME) / .18)
                arc(x, y, 65 + (1 - flash) * 65, faded((235, 188, 255), flash), width=3)
                stroke(x - 100 * flash, y, x + 100 * flash, y, faded((255, 240, 255), flash), 4)
        for rift in self.rifts:
            rift.draw()
        for bolt in self.bolts:
            bolt.draw(player.images['rain_arrow'])
