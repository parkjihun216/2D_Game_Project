"""녹스 — 금서의 계약자."""
from pico2d import (
    SDL_KEYDOWN, SDL_KEYUP, SDLK_u, SDLK_i, SDLK_o, SDLK_k, SDLK_j, SDLK_l, load_image,
)

from character import Character
from eclipse_hunt import arc, faded


class Nox(Character):
    HUMAN_SHEET = 'assets/nox/human.png'
    SPRITE_SIZE = 256
    FOOT_ANCHORS = ((.98, .98, .98, .98), (.916, .913, .916, .913),
                    (.98, .977, .974, .974), (.96, .90, .835, .96))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.jump_ring = None
        self.jump_ring_age = 0.0

    def _load_images(self):
        self.images = {'human': load_image(self.HUMAN_SHEET)}

    def handle_event(self, event):
        # 각 전투 동작은 녹스 전용 구현을 연결할 때 활성화합니다.
        if event.type in (SDL_KEYDOWN, SDL_KEYUP) and event.key in (
                SDLK_u, SDLK_i, SDLK_o, SDLK_k, SDLK_l):
            return
        if event.type == SDL_KEYDOWN and event.key == SDLK_j and self.health <= 0:
            return
        super().handle_event(event)

    def start_jump_fx(self):
        super().start_jump_fx()
        self.jump_ring = self.x, self.y
        self.jump_ring_age = 0.0

    def clear_stage_attacks(self):
        super().clear_stage_attacks()
        self.jump_ring = None

    def _update_step(self, dt):
        super()._update_step(dt)
        if self.jump_ring:
            self.jump_ring_age += dt
            if self.jump_ring_age >= .38:
                self.jump_ring = None

    def _draw_body(self):
        sheet = self.images['human']
        row = {'IDLE': 0, 'RUN': 1, 'JUMP': 3}[self.state]
        left, right = (round(i * sheet.w / 4) for i in (self.frame, self.frame + 1))
        top, bottom = (round(i * sheet.h / 4) for i in (row, row + 1))
        size = self.SPRITE_SIZE
        sheet.opacify(1)
        sheet.clip_composite_draw(left, sheet.h - bottom, right - left, bottom - top,
                                  0, 'h' if self.face_dir < 0 else '', self.x,
                                  self.y + (self.FOOT_ANCHORS[row][self.frame] - .5) * size, size, size)

    def draw(self):
        if self.jump_ring:
            x, y = self.jump_ring
            t = self.jump_ring_age / .38
            arc(x, y + 4, 22 + 65 * t, faded((138, 255, 221), 1 - t), squash=.28, width=2)
            arc(x, y + 6, 16 + 48 * t, faded((69, 194, 176), 1 - t), squash=.28)
        self._draw_body()
