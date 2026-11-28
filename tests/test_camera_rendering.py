"""실제 SDL 렌더러에서 카메라 이동 후의 픽셀과 렌더 상태를 확인합니다."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


def render_probe():
    from ctypes import byref, c_float, create_string_buffer
    import pico2d.pico2d as canvas
    from camera import WorldCamera

    assert canvas.SDL_Init(canvas.SDL_INIT_VIDEO) == 0
    canvas.canvas_width, canvas.canvas_height = 1920, 1080
    canvas.window = canvas.SDL_CreateWindow(
        b'Camera rendering test', 0, 0, 960, 540, canvas.SDL_WINDOW_HIDDEN)
    assert canvas.window, canvas.SDL_GetError()
    checked = []
    try:
        for flags in (canvas.SDL_RENDERER_ACCELERATED, canvas.SDL_RENDERER_SOFTWARE):
            canvas.renderer = canvas.SDL_CreateRenderer(canvas.window, -1, flags)
            if not canvas.renderer:
                continue
            camera = WorldCamera(3840)
            info = canvas.SDL_RendererInfo()
            canvas.SDL_GetRendererInfo(canvas.renderer, byref(info))
            checked.append(info.name.decode())
            colors = ((220, 60, 30), (30, 200, 60), (30, 60, 220))

            def draw_world():
                for index, color in enumerate(colors):
                    canvas.SDL_SetRenderDrawColor(canvas.renderer, *color, 255)
                    rect = canvas.SDL_Rect(index * 1280, 0, 1280, 1080)
                    canvas.SDL_RenderFillRect(canvas.renderer, byref(rect))

            def state():
                viewport = canvas.SDL_Rect()
                sx, sy = c_float(), c_float()
                canvas.SDL_RenderGetViewport(canvas.renderer, byref(viewport))
                canvas.SDL_RenderGetScale(canvas.renderer, byref(sx), byref(sy))
                return (viewport.x, viewport.y, viewport.w, viewport.h, sx.value, sy.value)

            try:
                canvas.SDL_RenderSetLogicalSize(canvas.renderer, 1920, 1080)
                for width, height in ((1920, 1080), (960, 540), (1627, 915)):
                    canvas.SDL_SetWindowSize(canvas.window, width, height)
                    canvas.SDL_PumpEvents()
                    for x in (0, 1, 960, 1920):
                        camera.x = x
                        for shake in (0, -7, 7):
                            previous = state()
                            camera.render(draw_world, shake)
                            assert state() == previous
                            assert not canvas.SDL_GetRenderTarget(canvas.renderer)
                            sample = canvas.SDL_Rect(width // 2, height // 2, 1, 1)
                            pixel = create_string_buffer(4)
                            assert canvas.SDL_RenderReadPixels(
                                canvas.renderer, byref(sample), canvas.SDL_PIXELFORMAT_ABGR8888,
                                pixel, 4) == 0
                            actual = tuple(pixel.raw[:3])
                            expected = colors[(x + 960) // 1280]
                            assert actual == expected, (info.name, width, x, shake, actual, expected)
                previous = state()
                def fail():
                    raise ValueError('expected draw failure')
                try:
                    camera.render(fail)
                except ValueError:
                    pass
                else:
                    raise AssertionError('Draw failure was swallowed')
                assert state() == previous
                assert not canvas.SDL_GetRenderTarget(canvas.renderer)
            finally:
                camera.close()
                canvas.SDL_DestroyRenderer(canvas.renderer)
        assert checked, 'No SDL renderer was available'
        print('Verified renderers:', ', '.join(checked))
    finally:
        canvas.SDL_DestroyWindow(canvas.window)
        canvas.SDL_Quit()


class NativeCameraRenderingTests(unittest.TestCase):
    def test_scrolling_pixels_and_render_state_on_native_renderers(self):
        root = Path(__file__).resolve().parents[1]
        environment = os.environ.copy()
        environment['PYTHONPATH'] = str(root)
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--render-probe'],
                                cwd=root, env=environment, capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    if '--render-probe' in sys.argv:
        render_probe()
    else:
        unittest.main()
