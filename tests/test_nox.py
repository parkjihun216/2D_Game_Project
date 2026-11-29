import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pico2d import (SDL_KEYDOWN, SDL_KEYUP, SDLK_LEFT, SDLK_RIGHT, SDLK_a, SDLK_d, SDLK_j,
                    SDLK_u, SDLK_i, SDLK_o, SDLK_k, SDLK_l)

from nox import Nox
from background import Platform
from monsters import Monster
from nox_magic import RuneJudgment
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

    def test_bolt_hits_only_nearest_and_lance_pierces_both_directions(self):
        p = self.player
        for direction in (-1, 1):
            for key, damage, far_health in ((SDLK_u, 28, 100), (SDLK_i, 62, 38)):
                with self.subTest(direction=direction, key=key):
                    p.clear_stage_attacks()
                    p.face_dir = direction
                    near, far = [Monster(None, p.x + direction * x, p.y + 123) for x in (270, 480)]
                    p.enemies = [far, near]
                    self.tap(key)
                    p.update(.1)
                    self.assertFalse(p.bolts)
                    p.update(1.4)
                    self.assertEqual(near.health, 100 - damage)
                    self.assertEqual(far.health, far_health)
                    self.assertFalse(p.bolts)

    def test_spell_does_not_leak_sword_attack_and_ignores_repeats(self):
        p = self.player
        enemy = Monster(None, p.x - 40, p.y + 80)
        p.enemies = [enemy]
        self.event(SDLK_i)
        original = p.cast
        self.tap(SDLK_k)
        self.event(SDLK_i)
        self.assertIs(p.cast, original)
        p.update(.8)
        self.assertEqual(enemy.health, 100)
        self.assertNotIn(p.state, ('ATTACK', 'THRUST', 'UPPERCUT', 'SLAM'))
        self.event(SDLK_i, SDL_KEYUP)
        self.tap(SDLK_i)
        self.assertIsNone(p.cast)
        p.update(1.1)
        self.tap(SDLK_i)
        self.assertIsNotNone(p.cast)

    def test_bolt_fires_while_moving_and_airborne(self):
        p = self.player
        self.event(SDLK_RIGHT)
        self.tap(SDLK_j)
        p.update(.2)
        x, y = p.x, p.y
        self.tap(SDLK_u)
        p.update(.2)
        self.assertGreater(p.x, x)
        self.assertGreater(p.y, y)
        self.assertEqual(len(p.bolts), 1)

    def test_blink_bounds_and_short_evasion(self):
        p = self.player
        for x, direction, expected in ((960, 1, 1190), (960, -1, 730), (1800, 1, 1816), (120, -1, 104)):
            p.clear_stage_attacks()
            p.x, p.face_dir = x, direction
            self.tap(SDLK_o)
            p.take_damage(20)
            self.assertEqual(p.health, 100)
            p.update(.1)
            self.assertEqual(p.x, expected)
            p.update(.2)
        p.take_damage(20)
        self.assertEqual(p.health, 80)

    def test_airborne_blink_preserves_gravity_and_lands(self):
        p = self.player
        self.tap(SDLK_j)
        p.update(.3)
        old_velocity = p.velocity_y
        self.tap(SDLK_o)
        p.update(.1)
        self.assertLess(p.velocity_y, old_velocity)
        self.assertGreater(p.y, 200)
        p.update(1)
        self.assertEqual(p.y, 200)

    def test_judgment_warns_and_hits_once_on_moving_platform(self):
        p = self.player
        platform = Platform(1260, 450, 300)
        p.platforms = [platform]
        enemy = Monster(None, 1260, 470)
        outside = Monster(None, 1600, 250)
        p.enemies = [enemy, outside]
        seal = RuneJudgment(p, 1, 65)
        self.assertIs(seal.platform, platform)
        seal.update(.54, p)
        self.assertEqual(enemy.health, 100)
        platform.x += 30
        seal.update(.02, p)
        self.assertEqual(seal.x, 1290)
        self.assertEqual(enemy.health, 35)
        seal.update(.4, p)
        self.assertEqual(enemy.health, 35)
        self.assertEqual(outside.health, 100)

    def test_cleanup_and_death_cancel_all_pending_spells(self):
        p = self.player
        enemy = Monster(None, 1260, 250)
        p.enemies = [enemy]
        self.tap(SDLK_k)
        p.update(.4)
        self.assertTrue(p.judgments)
        p.clear_stage_attacks()
        p.update(1)
        self.assertEqual(enemy.health, 100)
        self.assertFalse(p.judgments)
        self.tap(SDLK_i)
        p.take_damage(1000)
        p.update(.5)
        self.assertIsNone(p.cast)
        self.assertFalse(p.bolts)
        for key in (SDLK_u, SDLK_i, SDLK_o, SDLK_k, SDLK_j):
            self.tap(key)
        self.assertIsNone(p.cast)
        self.assertEqual(p.state, 'IDLE')

    def test_transform_shockwave_hits_once_and_form_expires(self):
        p = self.player
        near, far = Monster(None, p.x + 120, p.y + 90), Monster(None, p.x + 450, p.y + 90)
        p.enemies = [near, far]
        self.tap(SDLK_l)
        self.assertGreater(p.demon_remaining, 30)
        p.update(.35)
        self.assertEqual((near.health, far.health), (60, 100))
        p.update(1)
        self.assertEqual(near.health, 60)
        self.assertIsNone(p.shockwave)
        p.update(30)
        self.assertEqual(p.demon_remaining, 0)

    def test_transform_then_new_l_ultimate_and_death_guard(self):
        p = self.player
        self.event(SDLK_l)
        first = p.shockwave
        p.update(.2)
        self.event(SDLK_l)
        self.assertIs(p.shockwave, first)
        self.event(SDLK_l, SDL_KEYUP)
        self.tap(SDLK_l)
        self.assertIs(p.shockwave, first)
        p.update(.81)
        remaining = p.demon_remaining
        with patch('nox.load_image'):
            self.tap(SDLK_l)
        self.assertIsNotNone(p.apocalypse)
        self.assertIsNone(p.shockwave)
        self.assertEqual(p.demon_remaining, remaining)
        p.clear_stage_attacks()
        p.demon_remaining = 0
        p.take_damage(1000)
        self.tap(SDLK_l)
        self.assertEqual(p.demon_remaining, 0)

    def test_all_empowered_spells_keep_form_at_cast_start(self):
        p = self.player
        for key in (SDLK_u, SDLK_i, SDLK_k, SDLK_o):
            with self.subTest(key=key):
                p.clear_stage_attacks()
                p.x = 960
                p.demon_remaining = .05
                self.tap(key)
                p.update(.31)
                self.assertEqual(p.demon_remaining, 0)
                if key == SDLK_u:
                    self.assertEqual(len(p.bolts), 3)
                    self.assertEqual({b.damage for b in p.bolts}, {20})
                    self.assertEqual(len({b.dy for b in p.bolts}), 3)
                elif key == SDLK_i:
                    self.assertEqual(len(p.bolts), 1)
                    self.assertEqual(p.bolts[0].damage, 90)
                elif key == SDLK_k:
                    self.assertEqual(p.judgments[0].damage, 95)
                else:
                    self.assertEqual(p.x, 1260)

    def test_demon_atlas_handles_run_jump_cast_and_reverts_to_human(self):
        p = self.player
        p.images['demon'] = Mock(w=1254, h=1254)
        p.demon_remaining = 5
        self.event(SDLK_LEFT)
        p.update(.15)
        p._draw_body()
        args = p.images['demon'].clip_composite_draw.call_args.args
        self.assertEqual(args[5], 'h')
        self.assertEqual(args[-2:], (288, 288))
        self.tap(SDLK_j)
        p.update(.2)
        self.tap(SDLK_i)
        for _ in range(100):
            p.update(1 / 120)
            p._draw_body()
            x, y, w, h = p.images['demon'].clip_composite_draw.call_args.args[:4]
            self.assertGreaterEqual(min(x, y), 0)
            self.assertLessEqual(x + w, 1254)
            self.assertLessEqual(y + h, 1254)
        p.update(6)
        p.images['human'].reset_mock()
        p._draw_body()
        p.images['human'].clip_composite_draw.assert_called_once()

    def test_stage_cleanup_preserves_form_but_removes_magic_and_feedback(self):
        p = self.player
        self.tap(SDLK_l)
        self.tap(SDLK_k)
        p.update(.3)
        remaining = p.demon_remaining
        p.hitstop_remaining, p.shake_remaining = .05, .2
        p.clear_stage_attacks()
        self.assertEqual(p.demon_remaining, remaining)
        self.assertIsNone(p.shockwave)
        self.assertFalse(p.judgments)
        self.assertIsNone(p.cast)
        self.assertEqual((p.hitstop_remaining, p.shake_remaining), (0, 0))


if __name__ == '__main__':
    unittest.main()
