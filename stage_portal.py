from math import cos, sin, sqrt, tau

from pico2d import draw_line, draw_rectangle, get_canvas_height, get_canvas_width
from eclipse_hunt import arc, stroke


class StagePortal:
    OPEN_TIME = .65

    def __init__(self, x, ground_y, final=False):
        self.x, self.ground_y = x, ground_y
        self.final = final
        self.age = 0.0

    def update(self, dt):
        self.age += max(0, dt)

    def can_enter(self, player):
        return (self.age >= self.OPEN_TIME and player.health > 0
                and abs(player.x - self.x) <= 90
                and abs(player.y - self.ground_y) <= 65)

    def draw(self):
        opening = min(1, self.age / self.OPEN_TIME)
        scale = 1 - (1 - opening) ** 3
        x, y = self.x, self.ground_y + 125
        for offset in range(-110, 111):
            half = 66 * sqrt(max(0, 1 - (offset / 111) ** 2)) * scale
            draw_line(x - half, y + offset * scale, x + half, y + offset * scale, 9, 19, 31)
        for radius, color, phase, width in (
                (78, (42, 95, 148), self.age, 5),
                (74, (102, 245, 230), -self.age * 1.8, 3),
                (64, (177, 140, 255), self.age * 2.3, 2)):
            arc(x, y, radius * scale, color, phase=phase, sweep=tau * .94, squash=1.55, width=width)
        arc(x, self.ground_y + 4, 103 * scale, (104, 211, 221), squash=.2, width=2)
        for index in range(14):
            angle = index * tau / 14 + self.age * .9
            px = x + cos(angle) * 85 * scale
            py = y + sin(angle) * 126 * scale
            stroke(px - 3, py - 5, px + 3, py + 5, (198, 242, 255), 2)
        for index in range(8):
            t = (self.age * .45 + index / 8) % 1
            px = x + sin(t * tau + index) * 37 * (1 - t) * scale
            py = self.ground_y + 28 + t * 188
            stroke(px, py, px + 3, py + 8, (127, 157, 232), 2)

    def draw_prompt(self, font, player):
        near = self.can_enter(player)
        text = ('W  최종 결과 확인' if self.final else 'W  다음 스테이지') if near else '중앙 포털에서 W'
        font.draw(self.x - 100, self.ground_y + 280, text,
                  (225, 255, 243) if near else (161, 212, 228))


class StageTransition:
    CLOSE_TIME = .45
    HOLD_TIME = .12
    OPEN_TIME = .55

    def __init__(self, target_stage):
        self.target_stage = target_stage
        self.elapsed = 0.0
        self.loaded = False

    def update(self, dt):
        self.elapsed += max(0, dt)

    @property
    def covered(self):
        return self.elapsed >= self.CLOSE_TIME

    @property
    def done(self):
        return self.elapsed >= self.CLOSE_TIME + self.HOLD_TIME + (self.OPEN_TIME if self.target_stage else 0)

    @property
    def coverage(self):
        if self.elapsed < self.CLOSE_TIME:
            t = self.elapsed / self.CLOSE_TIME
        elif self.elapsed <= self.CLOSE_TIME + self.HOLD_TIME or self.target_stage is None:
            t = 1.0
        else:
            t = max(0, 1 - (self.elapsed - self.CLOSE_TIME - self.HOLD_TIME) / self.OPEN_TIME)
        return t * t * (3 - 2 * t)

    def draw(self):
        width, height = get_canvas_width(), get_canvas_height()
        edge = (width / 2 + 2) * self.coverage
        if edge <= 0:
            return
        draw_rectangle(0, 0, edge, height, 5, 8, 17, filled=True)
        draw_rectangle(width - edge, 0, width, height, 5, 8, 17, filled=True)
        if self.coverage < 1:
            for x in (edge, width - edge):
                draw_rectangle(x - 2, 0, x + 2, height, 119, 223, 234, filled=True)
