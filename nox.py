"""녹스 — 금서의 계약자."""
from pico2d import (
    SDL_KEYDOWN, SDL_KEYUP, SDLK_u, SDLK_i, SDLK_o, SDLK_k, SDLK_j, SDLK_l, load_image,
)

from character import Character


class Nox(Character):
    HUMAN_SHEET = 'assets/nox/human.png'
    SPRITE_SIZE = 256
    FOOT_ANCHORS = ((.98, .98, .98, .98), (.916, .913, .916, .913),
                    (.98, .977, .974, .974), (.96, .90, .835, .96))

    def _load_images(self):
        self.images = {'human': load_image(self.HUMAN_SHEET)}

    def handle_event(self, event):
        # 각 전투 동작은 녹스 전용 구현을 연결할 때 활성화합니다.
        if event.type in (SDL_KEYDOWN, SDL_KEYUP) and event.key in (
                SDLK_u, SDLK_i, SDLK_o, SDLK_k, SDLK_j, SDLK_l):
            return
        super().handle_event(event)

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
        self._draw_body()
