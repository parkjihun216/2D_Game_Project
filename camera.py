from ctypes import byref, c_float

import pico2d.pico2d as canvas


class WorldCamera:
    """수평으로 플레이어를 따라가며 맵 바깥이 보이지 않도록 제한합니다."""

    def __init__(self, world_width, view_width=1920):
        self.world_width = world_width
        self.view_width = view_width
        self.x = 0
        self.texture = None

    def follow(self, player_x):
        self.x = round(max(0, min(self.world_width - self.view_width,
                                  player_x - self.view_width / 2)))

    def render(self, draw_world, shake=0):
        height = canvas.get_canvas_height()
        if self.texture is None:
            self.texture = canvas.SDL_CreateTexture(
                canvas.renderer, canvas.SDL_PIXELFORMAT_RGBA8888,
                canvas.SDL_TEXTUREACCESS_TARGET, self.view_width, height)
            if not self.texture:
                self.texture = None
                raise RuntimeError('Could not create camera render target')
        viewport = canvas.SDL_Rect()
        scale_x, scale_y = c_float(), c_float()
        canvas.SDL_RenderGetViewport(canvas.renderer, byref(viewport))
        canvas.SDL_RenderGetScale(canvas.renderer, byref(scale_x), byref(scale_y))
        previous_target = canvas.SDL_GetRenderTarget(canvas.renderer)
        if canvas.SDL_SetRenderTarget(canvas.renderer, self.texture) != 0:
            raise RuntimeError('Could not activate camera render target')
        try:
            # 창 크기에 따른 축소는 마지막에 한 번만 적용합니다. SDL의 축소된
            # 음수 뷰포트에서 반전 스프라이트 일부가 잘리는 문제도 방지합니다.
            canvas.SDL_RenderSetScale(canvas.renderer, 1, 1)
            shifted = canvas.SDL_Rect(-self.x + shake, -shake // 2,
                                      self.world_width, height)
            canvas.SDL_RenderSetViewport(canvas.renderer, byref(shifted))
            canvas.SDL_SetRenderDrawColor(canvas.renderer, 5, 8, 17, 255)
            canvas.SDL_RenderClear(canvas.renderer)
            draw_world()
        finally:
            canvas.SDL_SetRenderTarget(canvas.renderer, previous_target)
            canvas.SDL_RenderSetScale(canvas.renderer, scale_x.value, scale_y.value)
            canvas.SDL_RenderSetViewport(canvas.renderer, byref(viewport))
        destination = canvas.SDL_Rect(0, 0, self.view_width, height)
        canvas.SDL_RenderCopy(canvas.renderer, self.texture, None, byref(destination))

    def close(self):
        if self.texture is not None:
            canvas.SDL_DestroyTexture(self.texture)
            self.texture = None
