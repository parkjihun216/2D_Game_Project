import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from character import Character, SDLK_l, SDLK_u, SDLK_RIGHT, SDL_KEYDOWN, SDL_KEYUP
from crimson_judgment import CrimsonJudgment
from monsters import Monster
from vesper import Vesper
from nox import Nox


class CrimsonJudgmentTests(unittest.TestCase):
    def setUp(self):
        Character.images = None
        self.enterContext(patch('character.load_image', return_value=Mock(w=1254, h=1254)))
        self.player = Character(canvas_width=3840, ground_y=200, enemies=[])
        self.player.x = 600
        self.player.demon_remaining = 30
        self.addCleanup(setattr, Character, 'images', None)

    def key(self, key=SDLK_l, down=True, repeat=False):
        self.player.handle_event(SimpleNamespace(type=SDL_KEYDOWN if down else SDL_KEYUP,
                                                key=key, repeat=repeat))

    def enemy(self, x=900):
        enemy = Monster(Mock(), x, 270, self.player)
        enemy.health = 1000
        self.player.enemies.append(enemy)
        return enemy

    def test_l_requires_completed_transformation_and_fresh_press(self):
        p = self.player
        p.demon_remaining = 0
        self.key()
        self.assertIsNotNone(p.shockwave)
        self.assertIsNone(p.crimson)
        self.key(down=False)
        self.key()
        self.assertIsNone(p.crimson)
        p.update(.4)
        self.key(repeat=True)
        self.assertIsNone(p.crimson)
        self.key(down=False)
        self.key()
        self.assertIsInstance(p.crimson, CrimsonJudgment)

    def test_cooldown_does_not_refresh_demon_or_restart_active_skill(self):
        self.key()
        skill = self.player.crimson
        self.player.update(.5)
        self.key(down=False)
        self.key()
        self.assertIs(self.player.crimson, skill)
        self.player.update(2.1)
        self.assertIsNone(self.player.crimson)
        self.key(down=False)
        remaining = self.player.demon_remaining
        self.key()
        self.assertIsNone(self.player.crimson)
        self.assertEqual(self.player.demon_remaining, remaining)
        self.player.update(7)
        self.key(down=False)
        self.key()
        self.assertIsNotNone(self.player.crimson)

    def test_six_hits_have_same_damage_at_different_frame_rates(self):
        for dt in (1 / 120, 1 / 30, .1, 2.6):
            with self.subTest(dt=dt):
                self.player = Character(canvas_width=3840, ground_y=200, enemies=[])
                self.player.x, self.player.demon_remaining = 600, 30
                enemy = self.enemy()
                self.key()
                elapsed = 0
                while elapsed < 2.6 - 1e-9:
                    step = min(dt, 2.6 - elapsed)
                    self.player.update(step)
                    elapsed += step
                self.assertEqual(enemy.health, 858)
                self.assertEqual(self.player.combo.snapshot()[0], 6)
                self.assertEqual((self.player.y, enemy.y), (200, 270))
                self.assertFalse(enemy.judgment_suspended)

    def test_lift_stops_enemy_ai_and_cancellation_restores_it(self):
        enemy = self.enemy()
        self.key()
        self.player.update(1)
        self.assertGreater(enemy.y, 270)
        before = enemy.x, enemy.y, enemy.timer
        enemy.update(.1)
        self.assertEqual((enemy.x, enemy.y, enemy.timer), before)
        self.player.clear_stage_attacks()
        self.assertEqual(enemy.y, 270)
        self.assertFalse(enemy.judgment_suspended)
        self.assertIsNone(self.player.crimson)
        self.assertEqual(self.player.state, 'JUMP')

    def test_boss_takes_damage_without_forced_lift(self):
        enemy = self.enemy()
        enemy.form = 'human'
        self.key()
        self.player.update(1)
        self.assertLess(enemy.health, 1000)
        self.assertEqual(enemy.y, 270)
        self.assertFalse(getattr(enemy, 'judgment_suspended', False))

    def test_death_and_stage_cleanup_release_all_captured_enemies(self):
        enemy = self.enemy()
        self.key()
        self.player.update(1)
        self.player.take_environment_damage(100)
        self.assertIsNone(self.player.crimson)
        self.assertFalse(enemy.judgment_suspended)
        self.assertEqual(enemy.y, 270)
        self.key(down=False)
        self.key()
        self.assertIsNone(self.player.crimson)

    def test_attack_invulnerability_still_allows_lava_damage(self):
        self.key()
        self.player.take_damage(50)
        self.assertEqual(self.player.health, 100)
        self.player.take_environment_damage(3)
        self.assertEqual(self.player.health, 97)

    def test_finishes_even_when_demon_timer_expires(self):
        self.player.demon_remaining = .02
        self.key()
        self.player.update(1)
        self.assertGreater(self.player.demon_remaining, 0)
        self.assertIsNotNone(self.player.crimson)
        self.player.update(1.6)
        self.assertIsNone(self.player.crimson)
        self.player.update(.1)
        self.assertEqual(self.player.demon_remaining, 0)

    def test_movement_keys_release_during_skill_and_attacks_cannot_interrupt(self):
        self.key()
        self.key(SDLK_RIGHT)
        self.key(SDLK_u)
        self.assertEqual(self.player.state, 'IDLE')
        self.key(SDLK_RIGHT, down=False)
        self.player.update(2.6)
        self.assertEqual(self.player.state, 'IDLE')
        self.assertEqual(self.player.dir, 0)

    def test_both_map_edges_and_airborne_cast_finish_safely(self):
        for x, facing in ((104, -1), (3736, 1)):
            self.player.x, self.player.y, self.player.face_dir = x, 700, facing
            self.player.crimson_cooldown = 0
            self.key(down=False)
            self.key()
            for _ in range(160):
                self.player.update(1 / 60)
                self.assertGreaterEqual(self.player.x, 104)
                self.assertLessEqual(self.player.x, 3736)
                self.assertGreaterEqual(self.player.y, 200)
                self.assertLessEqual(self.player.y, 735)
            self.assertEqual(self.player.y, 200)

    def test_other_characters_do_not_gain_dante_skill(self):
        self.assertFalse(Vesper.CRIMSON_ENABLED)
        self.assertFalse(Nox.CRIMSON_ENABLED)

    def test_targets_in_front_and_leaves_distant_enemies_untouched(self):
        self.enemy(900)
        behind = self.enemy(100)
        far = self.enemy(2300)
        self.key()
        self.assertEqual(self.player.crimson.end_x, 1000)
        self.player.update(2.6)
        self.assertEqual((behind.health, far.health), (1000, 1000))
