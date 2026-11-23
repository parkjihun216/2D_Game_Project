import unittest
from unittest.mock import Mock, patch

from character import Character
from lava_torrent import LavaTorrent
from nox import Nox
from vesper import Vesper


class LavaTorrentTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, Character, 'images', None)
        with patch('character.load_image'):
            self.player = Character(ground_y=200)
        with patch('lava_torrent.load_image', return_value=Mock(w=1200)):
            self.lava = LavaTorrent(self.player)
        self.lava.x = self.player.x
        self.height = patch('lava_torrent.get_canvas_height', return_value=1080)
        self.height.start()
        self.addCleanup(self.height.stop)

    def advance(self, duration, dt=1 / 60):
        for _ in range(round(duration / dt)):
            self.player.update(dt)
            self.lava.update(dt)

    def test_safe_and_warning_phases_do_not_hurt(self):
        self.advance(3.2)
        self.assertEqual(self.player.health, 100)

    def test_standing_in_flow_takes_one_damage_every_ten_milliseconds(self):
        self.lava.time = self.lava.FLOW_START
        self.advance(.5)
        self.assertEqual(self.player.health, 50)

    def test_leaving_stops_damage_and_reentry_starts_it_again(self):
        self.lava.time = self.lava.FLOW_START
        self.advance(.1)
        self.assertEqual(self.player.health, 90)
        self.player.x += 200
        self.advance(.7)
        self.assertEqual(self.player.health, 90)
        self.player.x = self.lava.x
        self.advance(.1)
        self.assertEqual(self.player.health, 80)

    def test_flow_end_and_next_warning_do_not_keep_burning(self):
        self.lava.time = self.lava.PERIOD - .2
        self.advance(.1)
        self.assertEqual(self.player.health, 90)
        self.advance(.3)
        self.player.x = self.lava.x
        self.advance(2.8)
        self.assertEqual(self.player.health, 80)

    def test_falling_column_hits_airborne_player_but_not_above_screen(self):
        p = self.player
        p.y = 600
        self.lava.time = self.lava.FLOW_START
        self.lava.update(.01)
        self.assertEqual(p.health, 99)
        p.hurt_remaining = 0
        p.y = 1100
        self.lava.update(.8)
        self.assertEqual(p.health, 99)

    def test_edge_of_visible_core_and_outside(self):
        p = self.player
        self.lava.time = self.lava.FLOW_START
        reach = self.lava.CORE_HALF_WIDTH + self.lava.PLAYER_HALF_WIDTH
        p.x = self.lava.x + reach + 1
        self.lava.update(.01)
        self.assertEqual(p.health, 100)
        p.x -= 1
        self.lava.update(.01)
        self.assertEqual(p.health, 99)

    def test_damage_is_consistent_at_supported_frame_rates(self):
        for dt in (1 / 120, 1 / 60, 1 / 30, .1):
            with self.subTest(dt=dt):
                self.player.health, self.player.hurt_remaining = 100, 0
                self.lava.time, self.lava.damage_elapsed = self.lava.FLOW_START, 0
                self.advance(.5, dt)
                self.assertEqual(self.player.health, 50)

    def test_lava_clears_attacks_once_on_death(self):
        for player_type, module in ((Character, 'character'), (Vesper, 'vesper'), (Nox, 'nox')):
            with self.subTest(player_type=player_type), patch(module + '.load_image'):
                player = player_type(ground_y=200)
                player.health = 2
                self.lava.player = player
                self.lava.x = player.x
                self.lava.time, self.lava.damage_elapsed = self.lava.FLOW_START, 0
                with patch.object(player, 'clear_stage_attacks') as clear:
                    self.lava.update(.03)
                    self.assertEqual(player.health, 0)
                    clear.assert_called_once()
                    self.lava.update(.8)
                    self.assertEqual(player.health, 0)
                    clear.assert_called_once()

    def test_partial_ticks_accumulate_and_reset_when_leaving(self):
        self.lava.time = self.lava.FLOW_START
        self.lava.update(.006)
        self.assertEqual(self.player.health, 100)
        self.lava.update(.004)
        self.assertEqual(self.player.health, 99)
        self.lava.update(.006)
        self.player.x += 200
        self.lava.update(.01)
        self.player.x = self.lava.x
        self.lava.update(.004)
        self.assertEqual(self.player.health, 99)
        self.lava.update(.006)
        self.assertEqual(self.player.health, 98)

    def test_only_active_part_of_boundary_frames_deals_damage(self):
        self.lava.time = self.lava.FLOW_START - .05
        self.lava.update(.1)
        self.assertEqual(self.player.health, 95)
        self.lava.time = self.lava.PERIOD - .03
        self.lava.update(.1)
        self.assertEqual(self.player.health, 92)
        self.assertEqual(self.lava.damage_elapsed, 0)
        self.assertAlmostEqual(self.lava.time, .07)

    def test_lava_bypasses_hurt_invulnerability_without_changing_it(self):
        self.player.take_damage(1)
        self.lava.time = self.lava.FLOW_START
        self.lava.update(.1)
        self.assertEqual(self.player.health, 89)
        self.assertEqual(self.player.hurt_remaining, .65)

    def test_lava_bypasses_skill_evasion(self):
        for player_type, module in ((Vesper, 'vesper'), (Nox, 'nox')):
            with self.subTest(player_type=player_type), patch(module + '.load_image'):
                player = player_type(ground_y=200)
                player.eclipse = Mock(controlling=True, evading=True)
                player.cast = Mock(kind='blink', age=0)
                self.lava.player = player
                self.lava.x = player.x
                self.lava.time, self.lava.damage_elapsed = self.lava.FLOW_START, 0
                self.lava.update(.1)
                self.assertEqual(player.health, 90)


if __name__ == '__main__':
    unittest.main()
