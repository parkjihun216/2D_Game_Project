import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import SDL_KEYDOWN, SDL_KEYUP, SDLK_o, SDLK_u, SDLK_i, SDLK_j, SDLK_l, SDLK_RIGHT

from background import Platform
from eclipse_hunt import EclipseBolt, EclipseHunt, MoonRift
from monsters import Monster
from vesper import Vesper
import play_mode


class EclipseHuntTests(unittest.TestCase):
    def setUp(self):
        with patch('vesper.load_image'):
            self.player = Vesper(ground_y=200)

    def event(self, key, kind=SDL_KEYDOWN):
        self.player.handle_event(SimpleNamespace(key=key, type=kind))

    def tap(self, key):
        self.event(key)
        self.event(key, SDL_KEYUP)

    def test_flip_hover_fire_and_land_in_both_directions_and_forms(self):
        p = self.player
        for direction in (-1, 1):
            for demon in (False, True):
                with self.subTest(direction=direction, demon=demon):
                    p.x, p.y, p.face_dir = 960, 200, direction
                    p.demon_remaining = 10 if demon else 0
                    self.tap(SDLK_o)
                    cast = p.eclipse
                    p.update(.34)
                    self.assertAlmostEqual(p.x, 960 - direction * 145)
                    self.assertAlmostEqual(p.y, 360)
                    self.assertFalse(cast.fired)
                    p.update(.2)
                    self.assertAlmostEqual(p.y, 360)
                    p.update(.12)
                    self.assertEqual(len(cast.bolts), 3 if demon else 1)
                    self.assertTrue(all(b.dx * direction > 0 for b in cast.bolts))
                    p.update(2.5)
                    self.assertEqual((p.state, p.y), ('IDLE', 200))
                    self.assertIsNone(p.eclipse)
                    self.assertEqual(p.eclipse_cooldown, 0)

    def test_air_cast_and_platform_landing_with_large_frame(self):
        p = self.player
        self.tap(SDLK_j)
        p.update(.25)
        start_y = p.y
        p.platforms = [Platform(p.x - 145, start_y + 60, 220)]
        self.tap(SDLK_o)
        p.update(.55)
        self.assertAlmostEqual(p.y, start_y + 160)
        p.update(2)
        self.assertAlmostEqual(p.y, p.platforms[0].top)
        self.assertEqual(p.state, 'IDLE')

    def test_repeat_cooldown_and_conflicting_actions(self):
        p = self.player
        self.event(SDLK_o)
        cast = p.eclipse
        p.update(.1)
        self.event(SDLK_o)
        for key in (SDLK_u, SDLK_i, SDLK_j, SDLK_l):
            self.tap(key)
        self.assertIs(p.eclipse, cast)
        self.assertIsNone(p.shot_time)
        self.assertEqual(p.demon_remaining, 0)
        p.update(3)
        self.event(SDLK_o)
        self.assertIsNone(p.eclipse)
        self.event(SDLK_o, SDL_KEYUP)
        self.tap(SDLK_o)
        self.assertIsNotNone(p.eclipse)
        p.update(1.8)
        self.assertIsNone(p.eclipse)
        self.tap(SDLK_o)
        self.assertIsNone(p.eclipse)

    def test_movement_keys_are_released_while_casting(self):
        p = self.player
        self.event(SDLK_RIGHT)
        self.tap(SDLK_o)
        self.event(SDLK_RIGHT, SDL_KEYUP)
        p.update(2)
        self.assertEqual(p.dir, 0)
        self.assertEqual(p.state, 'IDLE')

    def test_rain_blocks_cast_and_death_and_stage_change_clear_it(self):
        p = self.player
        self.tap(SDLK_l)
        self.tap(SDLK_l)
        self.tap(SDLK_o)
        self.assertIsNone(p.eclipse)
        p.clear_stage_attacks()
        self.tap(SDLK_o)
        p.update(.66)
        self.assertTrue(p.eclipse.bolts)
        p.clear_stage_attacks()
        p.update(1)
        self.assertIsNone(p.eclipse)
        self.assertEqual(p.eclipse_cooldown, 0)
        self.tap(SDLK_o)
        p.update(.4)
        p.take_damage(1000)
        self.assertIsNone(p.eclipse)
        self.tap(SDLK_o)
        self.assertIsNone(p.eclipse)

    def test_evasion_is_only_active_during_middle_of_flip(self):
        p = self.player
        self.tap(SDLK_o)
        p.update(.1)
        p.take_damage(20)
        self.assertEqual(p.health, 100)
        p.update(.3)
        p.take_damage(20)
        self.assertEqual(p.health, 80)

    def test_cast_retreat_stays_inside_arena(self):
        p = self.player
        for x, facing in ((104, 1), (1816, -1)):
            p.clear_stage_attacks()
            p.x, p.face_dir = x, facing
            self.tap(SDLK_o)
            p.update(.4)
            self.assertEqual(p.x, x)

    def test_swept_arrow_pierces_multiple_targets_once_and_rifts_wait(self):
        p = self.player
        p.enemies = [Monster(None, x, 300) for x in (300, 460, 620)]
        bolt = EclipseBolt(100, 300, 1, 0, 45, 20)
        rifts = []
        bolt.update(.3, p, rifts)
        self.assertEqual([e.health for e in p.enemies], [55] * 3)
        for rift in rifts:
            rift.update(.14, p)
        self.assertEqual([e.health for e in p.enemies], [55] * 3)
        for rift in rifts:
            rift.update(.02, p)
        self.assertEqual([e.health for e in p.enemies], [35] * 3)
        bolt.update(.1, p, rifts)
        for rift in rifts:
            rift.update(.2, p)
        self.assertEqual([e.health for e in p.enemies], [35] * 3)

    def test_demon_aim_converges_and_captures_form_at_start(self):
        p = self.player
        p.demon_remaining = .1
        target = Monster(None, 1400, 260)
        target.health = 1000
        p.enemies = [target]
        self.tap(SDLK_o)
        p.update(1.8)
        self.assertEqual(target.health, 1000 - 3 * (32 + 12))
        self.assertEqual(p.demon_remaining, 0)

    def test_hitstop_only_fires_once_and_world_resumes(self):
        p = self.player
        self.tap(SDLK_o)
        p.eclipse_impact()
        self.assertAlmostEqual(p.advance_feedback(.02), 0)
        p.eclipse_impact()
        self.assertAlmostEqual(p.hitstop_remaining, .025)
        with patch.object(play_mode, 'character', p), patch.object(play_mode, 'intro', None), \
                patch.object(play_mode, 'hud', SimpleNamespace(stage=1, remaining_seconds=lambda: 180)), \
                patch.object(play_mode.game_world, 'update') as update:
            play_mode.update(.01)
            update.assert_not_called()
            play_mode.update(.03)
            self.assertAlmostEqual(update.call_args.args[0], .015)
        p.clear_stage_attacks()
        self.assertEqual((p.hitstop_remaining, p.shake_remaining), (0, 0))


if __name__ == '__main__':
    unittest.main()
