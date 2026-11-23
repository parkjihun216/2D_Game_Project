"""녹스의 청록색 룬 마법과 금서 이펙트."""
from dataclasses import dataclass, field
from math import cos, hypot, sin, tau

from pico2d import draw_circle

from eclipse_hunt import arc, faded, stroke
from trigger_shockwave import TriggerShockwave


def rune_circle(x, y, radius, age, alpha=1, squash=1):
    arc(x, y, radius, faded((92, 224, 198), alpha), phase=age * 2,
        sweep=tau * .92, squash=squash, width=2)
    arc(x, y, radius * .78, faded((191, 255, 226), alpha), phase=-age * 3,
        sweep=tau * .87, squash=squash)
    for i in range(8):
        a = i * tau / 8 + age * 2
        px, py = x + cos(a) * radius, y + sin(a) * radius * squash
        stroke(px - 4, py - 5, px + 4, py + 5, faded((178, 255, 230), alpha))


def page(x, y, size, angle, alpha=1):
    dx, dy = cos(angle), sin(angle)
    nx, ny = -dy, dx
    points = [(x + dx * u * size + nx * v * size, y + dy * u * size + ny * v * size)
              for u, v in ((-.5, -.8), (.5, -.8), (.5, .8), (-.5, .8))]
    for a, b in zip(points, points[1:] + points[:1]):
        stroke(*a, *b, faded((131, 235, 207), alpha))
    for v in (-.3, 0, .3):
        stroke(x - dx * size * .3 + nx * v * size, y - dy * size * .3 + ny * v * size,
               x + dx * size * .3 + nx * v * size, y + dy * size * .3 + ny * v * size,
               faded((203, 255, 235), alpha))


class PactAwakening(TriggerShockwave):
    FADE_TIME = .48

    def draw(self):
        fade = max(0, 1 - max(0, self.elapsed - self.EXPAND_TIME) / self.FADE_TIME)
        radius = max(1, self.radius)
        rune_circle(self.x, self.y, radius, self.elapsed * 3, fade, squash=.72)
        rune_circle(self.x, self.y, radius * .63, -self.elapsed * 2, fade)
        for i in range(12):
            a = i * tau / 12 + self.elapsed * 1.3
            page(self.x + cos(a) * radius * .82, self.y + sin(a) * radius * .65,
                 23 * fade, a + self.elapsed, fade)
        if self.elapsed < .18:
            flash = 1 - self.elapsed / .18
            stroke(self.x, self.y - 70, self.x, self.y + 190 * flash, (192, 255, 233), 4)


@dataclass
class SpellImpact:
    x: float
    y: float
    age: float = 0

    def update(self, dt):
        self.age += dt
        return self.age < .28

    def draw(self):
        t = self.age / .28
        arc(self.x, self.y, 8 + 42 * t, faded((169, 255, 228), 1 - t), width=2)
        for i in range(7):
            a = i * tau / 7
            r = 12 + t * 65
            stroke(self.x + cos(a) * r, self.y + sin(a) * r,
                   self.x + cos(a) * (r + 13), self.y + sin(a) * (r + 13),
                   faded((103, 244, 213), 1 - t), 2)


@dataclass
class RuneBolt:
    x: float
    y: float
    dx: float
    dy: float
    damage: int
    lance: bool = False
    remaining: float = 1200
    hit: set = field(default_factory=set)
    age: float = 0

    def update(self, dt, player):
        self.age += dt
        length = min((2000 if self.lance else 1000) * dt, self.remaining)
        contacts = []
        for enemy in player.enemies:
            if enemy.health <= 0 or enemy in self.hit:
                continue
            ex, ey = enemy.x - self.x, enemy.y - self.y
            along, across = ex * self.dx + ey * self.dy, ex * self.dy - ey * self.dx
            radius = enemy.HIT_RADIUS + (17 if self.lance else 10)
            if abs(across) <= radius:
                half = (radius * radius - across * across) ** .5
                entry = max(0, along - half)
                if along + half >= 0 and entry <= length:
                    contacts.append((entry, enemy))
        contacts.sort(key=lambda item: item[0])
        for entry, enemy in contacts:
            enemy.take_damage(self.damage)
            self.hit.add(enemy)
            player.impacts.append(SpellImpact(self.x + self.dx * entry, self.y + self.dy * entry))
            if self.lance and len(self.hit) == 1:
                player.hitstop_remaining = max(player.hitstop_remaining, .035)
                player.shake_remaining = max(player.shake_remaining, .14)
            if not self.lance:
                return False
        self.x += self.dx * length
        self.y += self.dy * length
        self.remaining -= length
        return self.remaining > 0

    def draw(self):
        length = 215 if self.lance else 62
        for width, color in ((15 if self.lance else 9, (24, 88, 84)),
                             (7 if self.lance else 4, (62, 205, 181)), (2, (212, 255, 238))):
            stroke(self.x - self.dx * length, self.y - self.dy * length,
                   self.x, self.y, color, width)
        if self.lance:
            for side in (-1, 1):
                stroke(self.x, self.y, self.x - self.dx * 43 - self.dy * side * 17,
                       self.y - self.dy * 43 + self.dx * side * 17, (193, 255, 236), 3)
            for i in range(3):
                x, y = self.x - self.dx * (38 + i * 52), self.y - self.dy * (38 + i * 52)
                rune_circle(x, y, 21, self.age + i, .8)
        else:
            draw_circle(self.x, self.y, 12, 42, 162, 144, filled=True)
            draw_circle(self.x, self.y, 6, 213, 255, 236, filled=True)
            rune_circle(self.x, self.y, 19, self.age * 3)


class RuneJudgment:
    CHARGE = .55
    LIFE = 1.05

    def __init__(self, player, facing, damage):
        targets = [e for e in player.enemies if e.health > 0
                   and 40 < (e.x - player.x) * facing <= 650 and abs(e.y - player.y) < 400]
        target = min(targets, key=lambda e: abs(e.x - player.x), default=None)
        self.x = max(30, min(player.canvas_width - 30, target.x if target else player.x + facing * 300))
        ceiling = target.y - target.FOOT_OFFSET + 8 if target else player.y
        self.platform = max((p for p in player.platforms if p.supports(self.x) and p.top <= ceiling),
                            key=lambda p: p.top, default=None)
        self.offset_x = self.x - (self.platform.x if self.platform else 0)
        self.y = self.platform.top if self.platform else player.ground_y
        self.age, self.damage, self.erupted = 0, damage, False

    def update(self, dt, player):
        self.age += dt
        if self.platform:
            self.x, self.y = self.platform.x + self.offset_x, self.platform.top
        if self.age >= self.CHARGE and not self.erupted:
            self.erupted = True
            for enemy in player.enemies:
                if (enemy.health > 0 and abs(enemy.x - self.x) <= 155 + enemy.HIT_RADIUS
                        and self.y - enemy.HIT_RADIUS <= enemy.y <= self.y + 320 + enemy.HIT_RADIUS):
                    enemy.take_damage(self.damage)
            player.hitstop_remaining = max(player.hitstop_remaining, .05)
            player.shake_remaining = max(player.shake_remaining, .22)
        return self.age < self.LIFE

    def draw(self):
        fade = min(1, (self.LIFE - self.age) / .25)
        rune_circle(self.x, self.y + 5, 155, self.age, fade, squash=.26)
        if not self.erupted:
            charge = self.age / self.CHARGE
            for i in range(8):
                a = i * tau / 8 + self.age * 3
                page(self.x + cos(a) * 120, self.y + 30 + charge * 105 + sin(a) * 24, 17, a)
            rune_circle(self.x, self.y + 310, 65 * charge, self.age, .8, squash=.35)
        else:
            t = (self.age - self.CHARGE) / (self.LIFE - self.CHARGE)
            height = 320 * min(1, t * 10)
            for offset in (-95, 0, 95):
                x = self.x + offset
                for width, color in ((32, (21, 83, 78)), (15, (43, 192, 165)), (4, (214, 255, 236))):
                    stroke(x, self.y + 6, x, self.y + height, faded(color, fade), width)
                rune_circle(x, self.y + height, 35, self.age, fade, squash=.35)
            arc(self.x, self.y + 20, 50 + 210 * t, faded((162, 255, 223), fade), squash=.35, width=3)


@dataclass
class RiftEcho:
    x: float
    y: float
    age: float = 0

    def update(self, dt):
        self.age += dt
        return self.age < .38

    def draw(self):
        fade = 1 - self.age / .38
        rune_circle(self.x, self.y + 100, 87, self.age * 3, fade, squash=1.15)
        for i in range(7):
            page(self.x + sin(i * 2.4) * (28 + self.age * 110),
                 self.y + 20 + i * 24 + self.age * 65, 16 * fade, self.age * 4 + i, fade)
