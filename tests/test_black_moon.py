import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import SDL_KEYDOWN, SDL_KEYUP, SDLK_k, SDLK_o, SDLK_u, SDLK_i, SDLK_j, SDLK_l, SDLK_RIGHT

from background import Platform, MovingPlatform
from black_moon import BlackMoon
from boss_stage import DemonVergil
from jungle_monsters import BriarJaguar, SporeToad
from monsters import Monster
from vesper import Vesper


class BlackMoonTests(unittest.TestCase):
    def setUp(self):
        with patch('vesper.load_image'):
            self.player = Vesper(ground_y=200)

    def event(self, key, kind=SDL_KEYDOWN):
        self.player.handle_event(SimpleNamespace(key=key, type=kind))

    def tap(self, key):
        self.event(key)
        self.event(key, SDL_KEYUP)

    def test_cast_tracks_facing_aims_forward_and_expires_in_both_forms(self):
        p = self.player
        for facing in (-1, 1):
            for demon in (False, True):
                with self.subTest(facing=facing, demon=demon):
                    p.clear_stage_attacks()
                    p.x, p.y, p.face_dir = 960, 200, facing
                    p.demon_remaining = 10 if demon else 0
                    self.tap(SDLK_k)
                    cast = p.black_moon
                    p.face_dir = -facing
                    p.update(.19)
                    self.assertFalse(cast.launched)
                    p.update(.03)
                    self.assertTrue(cast.launched)
                    self.assertEqual(cast.facing, facing)
                    self.assertAlmostEqual(cast.x, 960 + facing * 280)
                    self.assertEqual(cast.y, p.ground_y)
                    p.update(3)
                    self.assertIsNone(p.black_moon)
                    self.assertEqual((p.state, p.y), ('IDLE', 200))

    def test_pull_starts_on_impact_and_blast_damages_once(self):
        p = self.player
        p.enemies = [Monster(None, x, 252) for x in (1240, 1400)]
        outside = Monster(None, 1800, 252)
        p.enemies.append(outside)
        self.tap(SDLK_k)
        p.update(.34)
        self.assertEqual(p.enemies[1].x, 1400)
        p.update(.40)
        self.assertLess(p.enemies[1].x, 1400)
        self.assertTrue(all(e.health == 100 for e in p.enemies))
        p.update(.4)
        self.assertEqual([e.health for e in p.enemies], [35, 35, 100])
        p.update(.4)
        self.assertEqual([e.health for e in p.enemies], [35, 35, 100])
        self.assertEqual([e.y for e in p.enemies], [252] * 3)
        self.assertEqual(outside.x, 1800)

    def test_demon_snapshot_burn_ticks_and_effect_cleanup(self):
        p = self.player
        p.demon_remaining = .05
        enemy = Monster(None, 1240, 252)
        enemy.health = 1000
        p.enemies = [enemy]
        self.tap(SDLK_k)
        p.update(1.12)
        self.assertEqual(enemy.health, 915)
        self.assertTrue(p.black_moon.empowered)
        p.update(.28)
        self.assertEqual(enemy.health, 915)
        p.update(.02)
        self.assertEqual(enemy.health, 909)
        p.update(1.2)
        self.assertEqual(enemy.health, 1000 - 85 - 4 * 6)
        self.assertIsNone(p.black_moon)

    def test_first_platform_on_ray_catches_arrow_and_moves_seal(self):
        p = self.player
        p.x, p.y = 500, 600
        upper = MovingPlatform(620, 700, 550, 160, 3)
        p.platforms = [Platform(750, 400, 200), upper]
        cast = BlackMoon(p)
        cast.launch(p)
        self.assertIs(cast.platform, upper)
        self.assertEqual(cast.y, 550)
        x = cast.x
        upper.x += 30
        self.assertAlmostEqual(cast.x, x + 30)

    def test_ground_target_is_not_replaced_by_overhead_platform(self):
        p = self.player
        p.x = 800
        p.enemies = [Monster(None, 1130, 252)]
        p.platforms = [Platform(1190, 285, 250)]
        self.tap(SDLK_k)
        p.update(.22)
        self.assertEqual(p.black_moon.x, 1130)
        self.assertEqual(p.black_moon.y, 200)
        self.assertIsNone(p.black_moon.platform)

    def test_airborne_cast_keeps_gravity_and_lands(self):
        p = self.player
        self.tap(SDLK_j)
        p.update(.25)
        start_y = p.y
        self.tap(SDLK_k)
        self.assertTrue(p.black_moon.airborne)
        p.update(.1)
        self.assertGreater(p.y, start_y)
        p.update(2)
        self.assertEqual(p.y, p.ground_y)
        self.assertEqual(p.state, 'IDLE')

    def test_k_then_o_can_combo_while_seal_pulls(self):
        p = self.player
        p.enemies = [Monster(None, 1240, 250), Monster(None, 1440, 250)]
        for enemy in p.enemies:
            enemy.health = 1000
        self.tap(SDLK_k)
        self.tap(SDLK_o)
        self.assertIsNone(p.eclipse)
        p.update(.44)
        moon = p.black_moon
        self.tap(SDLK_o)
        self.assertIsNotNone(p.eclipse)
        p.update(.5)
        self.assertIs(p.black_moon, moon)
        self.assertLess(p.enemies[1].x, 1400)
        p.update(1)
        self.assertTrue(all(e.health <= 1000 - 65 - 45 for e in p.enemies))

    def test_cast_lock_release_keys_and_repeat_cooldown(self):
        p = self.player
        self.event(SDLK_RIGHT)
        self.event(SDLK_k)
        original = p.black_moon
        self.event(SDLK_RIGHT, SDL_KEYUP)
        for key in (SDLK_i, SDLK_u, SDLK_j, SDLK_l):
            self.tap(key)
        self.assertIsNone(p.shot_time)
        self.assertEqual(p.demon_remaining, 0)
        self.assertEqual(p.dir, 0)
        self.assertEqual(p.state, 'IDLE')
        p.update(.5)
        self.tap(SDLK_u)
        self.assertIsNotNone(p.shot_time)
        self.event(SDLK_k)
        self.assertIs(p.black_moon, original)
        p.update(3.6)
        self.event(SDLK_k)
        self.assertIsNone(p.black_moon)
        self.event(SDLK_k, SDL_KEYUP)
        self.tap(SDLK_k)
        self.assertIsNotNone(p.black_moon)
        p.update(2)
        self.tap(SDLK_k)
        self.assertIsNone(p.black_moon)

    def test_other_casts_block_k_and_cleanup_cancels_delayed_damage(self):
        p = self.player
        self.tap(SDLK_o)
        self.tap(SDLK_k)
        self.assertIsNone(p.black_moon)
        p.clear_stage_attacks()
        self.tap(SDLK_l)
        self.tap(SDLK_l)
        self.tap(SDLK_k)
        self.assertIsNone(p.black_moon)
        p.clear_stage_attacks()
        enemy = Monster(None, p.x + 280, 252)
        p.enemies = [enemy]
        self.tap(SDLK_k)
        p.update(.5)
        p.clear_stage_attacks()
        p.update(2)
        self.assertEqual(enemy.health, 100)
        self.assertEqual(p.black_moon_cooldown, 0)
        self.tap(SDLK_k)
        p.take_damage(1000)
        self.assertIsNone(p.black_moon)
        self.tap(SDLK_k)
        self.assertIsNone(p.black_moon)

    def test_cast_bounds_and_nearest_front_target(self):
        p = self.player
        for x, facing in ((104, -1), (1816, 1)):
            p.x, p.face_dir = x, facing
            cast = BlackMoon(p)
            cast.launch(p)
            self.assertGreaterEqual(cast.x, 24)
            self.assertLessEqual(cast.x, p.canvas_width - 24)
        p.x, p.face_dir = 960, -1
        p.enemies = [Monster(None, x, 252) for x in (400, 700, 1100)]
        cast = BlackMoon(p)
        cast.launch(p)
        self.assertEqual(cast.x, 700)

    def test_pull_moves_leap_anchor_and_respects_platform_patrol(self):
        p = self.player
        jaguar = BriarJaguar(None, 800, 234, p)
        jaguar.target = (1000, 234)
        jaguar.strike()
        jaguar.timer = jaguar.LEAP_TIME / 2
        jaguar.advance_attack(0)
        jaguar.pull_toward(600, 30, p)
        self.assertEqual(jaguar.x, 870)
        self.assertEqual(jaguar.start_x, 770)
        jaguar.advance_attack(0)
        self.assertEqual(jaguar.x, 870)
        p.platforms = [Platform(1210, 450, 370)]
        toad = SporeToad(None, 1210, 484, p)
        for _ in range(120):
            toad.update(1 / 120)
            toad.pull_toward(1800, 8, p)
            self.assertTrue(p.platforms[0].supports(toad.x))
        self.assertLessEqual(toad.home[0] + toad.HOP_DISTANCE, 1210 + 370 * .46 + 1e-8)

    def test_boss_resists_pull_and_transform_is_not_displaced(self):
        p = self.player
        with patch('boss_stage.load_image'):
            boss = DemonVergil(None, 1400, 324, p)
        boss.pull_toward(1000, 100, p)
        self.assertEqual(boss.x, 1380)
        boss.form = 'transforming'
        boss.pull_toward(1000, 100, p)
        self.assertEqual(boss.x, 1380)


if __name__ == '__main__':
    unittest.main()
