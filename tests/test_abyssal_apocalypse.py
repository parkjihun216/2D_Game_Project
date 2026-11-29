from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from pico2d import SDL_KEYDOWN, SDL_KEYUP, SDLK_l, SDLK_u, SDLK_RIGHT
from nox import Nox
from monsters import Monster
from boss_stage import DemonVergil
from abyssal_apocalypse import AbyssalApocalypse


class ApocalypseTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch('nox.load_image', return_value=Mock(w=1254, h=1254)))
        self.player = Nox(canvas_width=3840, ground_y=200, enemies=[])
        self.player.x, self.player.demon_remaining = 900, 30

    def key(self, key=SDLK_l, down=True, repeat=False):
        self.player.handle_event(SimpleNamespace(type=SDL_KEYDOWN if down else SDL_KEYUP,
                                                key=key, repeat=repeat))

    def enemy(self, x=1300, y=280):
        enemy = Monster(None, x, y, self.player)
        enemy.health = 1000
        self.player.enemies.append(enemy)
        return enemy

    def test_l_requires_finished_morph_and_new_press(self):
        p = self.player
        p.demon_remaining = 0
        self.key()
        self.assertIsNotNone(p.shockwave)
        self.key(down=False)
        self.key()
        self.assertIsNone(p.apocalypse)
        p.update(.4)
        self.key(repeat=True)
        self.assertIsNone(p.apocalypse)
        self.key(down=False)
        self.key()
        self.assertIsInstance(p.apocalypse, AbyssalApocalypse)

    def test_repeat_without_initial_key_does_not_trigger(self):
        self.key(repeat=True)
        self.assertIsNone(self.player.apocalypse)

    def test_damage_and_combo_are_frame_rate_independent(self):
        for dt in (1/120, 1/30, .1, 3.2):
            with self.subTest(dt=dt):
                self.player = Nox(canvas_width=3840, ground_y=200, enemies=[])
                self.player.x, self.player.demon_remaining = 900, 30
                enemy = self.enemy()
                self.key()
                elapsed = 0
                while elapsed < 3.2 - 1e-9:
                    step = min(dt, 3.2 - elapsed)
                    self.player.update(step)
                    elapsed += step
                self.assertEqual(enemy.health, 826)  # 12 + 6*12 + 90
                self.assertEqual(self.player.combo.snapshot()[0], 8)
                self.assertEqual(enemy.y, 280)
                self.assertFalse(enemy.judgment_suspended)
                self.assertEqual((self.player.x, self.player.y), (900, 200))

    def test_capture_pauses_ai_and_stage_cleanup_restores_every_enemy(self):
        enemies = [self.enemy(1200 + i*40) for i in range(8)]
        self.key()
        self.player.update(1)
        self.assertEqual(len(self.player.apocalypse.lifted), 6)
        captured = list(self.player.apocalypse.lifted)
        for enemy in captured:
            self.assertGreater(enemy.y, 280)
            before = enemy.x, enemy.y, enemy.timer
            enemy.update(.5)
            self.assertEqual((enemy.x, enemy.y, enemy.timer), before)
        self.player.clear_stage_attacks()
        self.assertIsNone(self.player.apocalypse)
        for enemy in enemies:
            self.assertEqual(enemy.y, 280)
            self.assertFalse(getattr(enemy, 'judgment_suspended', False))

    def test_cooldown_and_active_skill_do_not_refresh_transformation(self):
        self.key()
        first = self.player.apocalypse
        self.player.update(.2)
        self.key(down=False)
        self.key()
        self.assertIs(self.player.apocalypse, first)
        self.player.update(3)
        self.key(down=False)
        remaining = self.player.demon_remaining
        self.key()
        self.assertIsNone(self.player.apocalypse)
        self.assertEqual(self.player.demon_remaining, remaining)
        self.player.update(9)
        self.key(down=False)
        self.key()
        self.assertIsNotNone(self.player.apocalypse)

    def test_empty_cast_and_both_facing_directions_stay_inside_map(self):
        for x, facing in ((104, -1), (3736, 1), (2000, -1)):
            self.player.x, self.player.face_dir = x, facing
            self.player.apocalypse_cooldown = 0
            self.key(down=False)
            self.key()
            self.assertEqual(self.player.apocalypse.facing, facing)
            self.player.update(3.2)
            self.assertIsNone(self.player.apocalypse)
            self.assertEqual(self.player.x, x)

    def test_expires_form_only_after_finishing(self):
        self.player.demon_remaining = .02
        self.key()
        self.player.update(1)
        self.assertGreater(self.player.demon_remaining, 0)
        self.player.update(2.2)
        self.assertIsNone(self.player.apocalypse)
        self.player.update(.1)
        self.assertEqual(self.player.demon_remaining, 0)

    def test_lava_death_releases_targets_and_prevents_recast(self):
        enemy = self.enemy()
        self.key()
        self.player.update(1)
        self.player.take_damage(50)
        self.assertEqual(self.player.health, 100)
        self.player.take_environment_damage(100)
        self.assertFalse(enemy.judgment_suspended)
        self.assertEqual(enemy.y, 280)
        self.assertIsNone(self.player.apocalypse)
        self.key(down=False)
        self.key()
        self.assertIsNone(self.player.apocalypse)

    def test_boss_can_transform_and_is_never_forced_airborne(self):
        with patch('boss_stage.load_image'):
            boss = DemonVergil(None, 1300, 324, self.player)
        boss.health = 310
        self.player.enemies = [boss]
        self.key()
        self.player.update(.5)
        self.assertEqual(boss.form, 'transforming')
        health = boss.health
        self.player.update(.8)
        self.assertEqual(boss.health, health)
        self.assertEqual(boss.y, 324)
        self.assertFalse(getattr(boss, 'judgment_suspended', False))
        boss.finish_transformation()
        self.player.update(2)
        self.assertLess(boss.health, health)
        self.assertEqual(boss.y, 324)

    def test_regular_spells_are_canceled_and_inputs_do_not_interrupt(self):
        self.key(SDLK_u)
        self.assertIsNotNone(self.player.cast)
        self.key()
        self.assertIsNone(self.player.cast)
        self.key(SDLK_RIGHT)
        self.key(SDLK_u, down=False)
        self.key(SDLK_u)
        self.assertIsNone(self.player.cast)
        self.key(SDLK_RIGHT, down=False)
        self.player.update(3.2)
        self.assertEqual(self.player.state, 'IDLE')
        self.assertEqual(self.player.dir, 0)

    def test_distant_enemies_are_not_hit_and_air_cast_resumes_falling(self):
        self.enemy()
        far = self.enemy(2800)
        self.player.y = 500
        self.key()
        self.player.update(3.2)
        self.assertEqual(far.health, 1000)
        self.assertEqual(self.player.state, 'JUMP')
        self.player.update(2)
        self.assertEqual(self.player.y, 200)
