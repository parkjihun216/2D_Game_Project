import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pico2d import SDL_KEYDOWN, SDL_KEYUP, SDLK_LEFT, SDLK_RIGHT, SDLK_a, SDLK_d, SDLK_j

from nox import Nox
from background import Platform
import character_select_mode as selection


class NoxTests(unittest.TestCase):
    def setUp(self):
        with patch('nox.load_image', return_value=Mock(w=1024, h=1024)):
            self.player = Nox(ground_y=200)

    def event(self, key, kind=SDL_KEYDOWN):
        self.player.handle_event(SimpleNamespace(type=kind, key=key))

    def tap(self, key):
        self.event(key)
        self.event(key, SDL_KEYUP)

    def test_movement_arrows_and_wasd_resume_idle_and_clamp_edges(self):
        p = self.player
        for key, direction in ((SDLK_RIGHT, 1), (SDLK_a, -1), (SDLK_d, 1), (SDLK_LEFT, -1)):
            p.x = 960
            self.event(key)
            p.update(.25)
            self.assertEqual((p.state, p.face_dir), ('RUN', direction))
            self.assertAlmostEqual(p.x, 960 + direction * 75)
            p.update(10)
            self.assertGreaterEqual(p.x, 104)
            self.assertLessEqual(p.x, 1816)
            self.event(key, SDL_KEYUP)
            self.assertEqual(p.state, 'IDLE')

    def test_animation_uses_nox_sheet_and_left_flip(self):
        p = self.player
        self.event(SDLK_LEFT)
        p.update(.21)
        p.draw()
        args = p.images['human'].clip_composite_draw.call_args.args
        self.assertEqual(args[:6], (512, 512, 256, 256, 0, 'h'))
        self.assertEqual(p.y, 200)

    def test_third_slot_is_selectable_with_enter(self):
        events = [SimpleNamespace(type=SDL_KEYDOWN, key=k)
                  for k in (selection.SDLK_RIGHT, selection.SDLK_RIGHT, selection.SDLK_RETURN)]
        with patch.object(selection, 'load_image'), patch.object(selection, 'load_font'), \
                patch.object(selection, 'TTF_CloseFont'), patch.object(selection, 'draw'), \
                patch.object(selection, 'SDL_PumpEvents'), \
                patch.object(selection, 'SDL_HasEvent', return_value=False), \
                patch.object(selection, 'get_events', return_value=events):
            self.assertIs(selection.run(), Nox)

    def test_jump_moves_in_air_without_double_jump_and_lands(self):
        p = self.player
        self.event(SDLK_RIGHT)
        self.tap(SDLK_j)
        p.update(.25)
        self.assertGreater(p.y, 200)
        velocity = p.velocity_y
        self.tap(SDLK_j)
        self.assertEqual(p.velocity_y, velocity)
        p.update(.15)
        self.assertGreater(p.x, 960)
        self.event(SDLK_RIGHT, SDL_KEYUP)
        p.update(1)
        self.assertEqual((p.y, p.state), (200, 'IDLE'))
        self.assertIsNone(p.jump_ring)

    def test_jump_lands_on_platform_and_falls_off_edge(self):
        p = self.player
        p.platforms = [Platform(960, 285, 200)]
        self.tap(SDLK_j)
        p.update(1)
        self.assertEqual(p.y, 285)
        self.event(SDLK_LEFT)
        p.update(.6)
        self.assertLess(p.y, 285)
        p.update(.8)
        self.assertEqual(p.y, 200)
        self.assertEqual(p.state, 'RUN')

    def test_jump_pose_clips_fit_actual_sheet_dimensions(self):
        p = self.player
        p.images['human'].w = p.images['human'].h = 1254
        self.tap(SDLK_j)
        for _ in range(120):
            p.update(1 / 120)
            p._draw_body()
            x, y, w, h = p.images['human'].clip_composite_draw.call_args.args[:4]
            self.assertGreaterEqual(min(x, y), 0)
            self.assertLessEqual(x + w, 1254)
            self.assertLessEqual(y + h, 1254)


if __name__ == '__main__':
    unittest.main()
