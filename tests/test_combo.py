import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from combo import ComboTracker
from character import Character
from vesper import Vesper, SpiritArrow
from nox import Nox
from nox_magic import RuneBolt
from monsters import Monster
from boss_stage import DemonVergil
from hud import PlayerHUD


class ComboTests(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.combo = ComboTracker(lambda: self.now)
        self.player = SimpleNamespace(combo=self.combo, health=100)

    def test_hits_refresh_the_one_second_window_and_timeout_restarts_at_one(self):
        self.assertEqual(self.combo.snapshot()[0], 0)
        self.combo.register_hit()
        self.assertEqual(self.combo.snapshot()[0], 1)
        self.now += .9
        self.combo.register_hit()
        self.now += .9
        self.assertEqual(self.combo.snapshot()[0], 2)
        self.now = self.combo.last_hit + 1
        self.assertEqual(self.combo.snapshot()[:2], (0, 0))
        self.combo.register_hit()
        self.assertEqual(self.combo.snapshot()[0], 1)

    def test_only_damage_to_living_enemies_counts_including_the_killing_blow(self):
        enemy = Monster(None, 0, 0, self.player)
        enemy.take_damage(0)
        enemy.take_damage(-1)
        self.assertEqual(self.combo.snapshot()[0], 0)
        enemy.take_damage(1)
        enemy.take_damage(200)
        enemy.take_damage(1)
        self.assertEqual(self.combo.snapshot()[0], 2)
        self.player.health = 0
        Monster(None, 0, 0, self.player).take_damage(1)
        self.assertEqual(self.combo.snapshot()[0], 2)

    def test_boss_transformation_invulnerability_does_not_count(self):
        with patch('boss_stage.load_image'):
            boss = DemonVergil(None, 0, 0, self.player)
        boss.take_damage(300)
        boss.take_damage(10)
        self.assertEqual(self.combo.snapshot()[0], 1)
        boss.finish_transformation()
        boss.take_damage(10)
        self.assertEqual(self.combo.snapshot()[0], 2)

    def test_all_characters_count_real_attacks_once_per_contact(self):
        self.addCleanup(setattr, Character, 'images', None)
        for kind, module in ((Character, 'character'), (Vesper, 'vesper'), (Nox, 'nox')):
            with self.subTest(kind=kind), patch(module + '.load_image'):
                player = kind(ground_y=200)
                player.combo = self.combo
                self.combo.reset()
                enemy = Monster(None, player.x + 60, player.y + 60, player)
                player.enemies = [enemy]
                if kind is Character:
                    hit = set()
                    for _ in range(2):
                        player._hit_nearby(enemy.x, enemy.y, 30, 30, 10, hit)
                elif kind is Vesper:
                    SpiritArrow(player.x, enemy.y, 1000, 0, 10).advance(.1, [enemy])
                else:
                    bolt = RuneBolt(player.x, enemy.y, 1, 0, 10, lance=True)
                    bolt.update(.1, player)
                    bolt.update(.1, player)
                self.assertEqual(self.combo.snapshot()[0], 1)
                self.assertEqual(enemy.health, 90)

    def test_reset_and_enemies_without_player_do_not_leave_a_combo(self):
        self.combo.register_hit()
        self.combo.reset()
        enemy = Monster(None, 0, 0)
        enemy.take_damage(10)
        self.assertEqual(enemy.health, 90)
        self.assertEqual(self.combo.snapshot()[0], 0)

    def make_hud(self):
        with patch('hud.load_image', side_effect=lambda *args: Mock(w=1254, h=1254)), \
                patch('hud.load_font', side_effect=lambda *args: Mock()):
            status = PlayerHUD()
        return status

    def test_score_banks_once_at_timeout_using_final_rank(self):
        for hits, expected in ((1, 100), (3, 600), (5, 1500), (8, 3200),
                               (12, 6000), (18, 10800), (25, 17500),
                               (35, 28000), (50, 45000)):
            with self.subTest(hits=hits):
                combo = ComboTracker(lambda: self.now)
                for _ in range(hits):
                    combo.register_hit()
                self.now += .99
                combo.update()
                self.assertEqual(combo.total_score, 0)
                self.now = combo.last_hit + 1
                combo.update()
                self.assertEqual(combo.snapshot()[0], 0)
                self.assertEqual(combo.total_score, expected)
                combo.update()
                combo.snapshot()
                combo.finish()
                self.assertEqual(combo.score_snapshot()[0], expected)

    def test_new_hit_after_timeout_banks_old_combo_even_without_update(self):
        for _ in range(5):
            self.combo.register_hit()
        self.now += 1.1
        self.combo.register_hit()
        self.assertEqual(self.combo.total_score, 1500)
        self.assertEqual(self.combo.snapshot()[0], 1)
        self.now += 1
        self.combo.update()
        self.assertEqual(self.combo.total_score, 1600)

    def test_forced_end_preserves_score_and_new_game_starts_at_zero(self):
        self.combo.register_hit()
        self.combo.finish()
        self.combo.finish()
        self.assertEqual(self.combo.total_score, 100)
        self.combo.register_hit()
        self.assertEqual(self.combo.snapshot()[0], 1)
        self.combo.finish()
        self.assertEqual(self.combo.total_score, 200)
        self.assertEqual(ComboTracker().total_score, 0)

    def test_stage_reset_clears_score_active_combo_and_award_popup(self):
        self.combo.register_hit()
        self.combo.finish()
        self.combo.register_hit()
        self.combo.reset_stage()
        self.now += 2
        self.assertEqual(self.combo.snapshot()[0], 0)
        self.assertEqual(self.combo.score_snapshot(), (0, 0, 0))
        self.combo.register_hit()
        self.combo.finish()
        self.assertEqual(self.combo.total_score, 100)

    def test_score_ui_shows_total_and_temporary_award_after_rank_disappears(self):
        status = self.make_hud()
        with patch('hud.draw_rectangle'), patch('hud.get_canvas_width', return_value=1920):
            status._draw_score(self.player)
            self.assertEqual(status.timer_font.draw.call_args.args[2], '0')
            for _ in range(5):
                self.combo.register_hit()
            self.now += 1
            status._draw_score(self.player)
            self.assertEqual(self.combo.snapshot()[0], 0)
            self.assertEqual(status.timer_font.draw.call_args.args[2], '1,500')
            self.assertEqual(status.stage_font.draw.call_args.args[2], '+1,500')
            self.now += 1.3
            status.stage_font.reset_mock()
            status._draw_score(self.player)
            self.assertEqual(status.timer_font.draw.call_args.args[2], '1,500')
            self.assertEqual([call.args[2] for call in status.stage_font.draw.call_args_list], ['SCORE'])

    def test_ui_is_hidden_until_hit_and_disappears_on_timeout_or_death(self):
        status = self.make_hud()
        sprite = status.combo_ranks.clip_composite_draw
        with patch('hud.get_canvas_width', return_value=1920), \
                patch('hud.get_canvas_height', return_value=1080):
            status._draw_combo(self.player)
            sprite.assert_not_called()
            self.combo.register_hit()
            status._draw_combo(self.player)
            self.assertTrue(sprite.called)
            sprite.reset_mock()
            self.now += 1
            status._draw_combo(self.player)
            sprite.assert_not_called()
            self.combo.register_hit()
            self.player.health = 0
            status._draw_combo(self.player)
            sprite.assert_not_called()

    def test_rank_thresholds_in_order_and_high_scores_stay_sss(self):
        for count, rank in ((1, 'F'), (2, 'F'), (3, 'E'), (4, 'E'), (5, 'D'),
                            (7, 'D'), (8, 'C'), (11, 'C'), (12, 'B'), (17, 'B'),
                            (18, 'A'), (24, 'A'), (25, 'S'), (34, 'S'),
                            (35, 'SS'), (49, 'SS'), (50, 'SSS'), (1000, 'SSS')):
            with self.subTest(count=count):
                self.assertEqual(ComboTracker.RANKS[ComboTracker.rank_index(count)][1], rank)

    def test_ui_draws_only_the_rank_sprite_and_restores_opacity(self):
        status = self.make_hud()
        with patch('hud.draw_rectangle') as rectangle, \
                patch('hud.get_canvas_width', return_value=1920), \
                patch('hud.get_canvas_height', return_value=1080):
            for index, hits in enumerate((1, 3, 5, 8, 12, 18, 25, 35, 50)):
                self.combo.reset()
                for _ in range(hits):
                    self.combo.register_hit()
                row, column = divmod(index, 3)
                for age in (0, .12, .3, .95):
                    self.now = self.combo.last_hit + age
                    status.combo_ranks.reset_mock()
                    status._draw_combo(self.player)
                    calls = status.combo_ranks.clip_composite_draw.call_args_list
                    self.assertEqual(len(calls), 2 if age < .26 else 1)
                    self.assertEqual(calls[-1].args[:4], (column * 418, (2 - row) * 418, 418, 418))
                    status.combo_ranks.opacify.assert_called_with(1.0)
            rectangle.assert_not_called()
            status.stage_font.draw.assert_not_called()
            status.timer_font.draw.assert_not_called()


if __name__ == '__main__':
    unittest.main()
