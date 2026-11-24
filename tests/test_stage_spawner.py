import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import game_world
import play_mode
from stage_spawner import StageSpawner


class StageSpawnerTests(unittest.TestCase):
    def setUp(self):
        game_world.clear()
        self.addCleanup(game_world.clear)
        self.player = SimpleNamespace(x=960, health=100, enemies=[])
        points = [(None, '', x, 300) for x in (100, 300, 500, 1400, 1700)]
        self.spawn = StageSpawner(self.player, points, self.create_enemy)

    def create_enemy(self, point):
        return SimpleNamespace(x=point[2], y=point[3], health=100)

    def test_replenishes_throughout_three_minutes_and_stops_at_zero(self):
        for elapsed in range(180):
            for enemy in self.player.enemies:
                enemy.health = 0
            self.spawn.update(180 - elapsed)
            self.assertEqual(len(self.player.enemies), 2 if elapsed and elapsed % 3 == 0 else 0)
            self.assertEqual(game_world.world[1], self.player.enemies)
        self.spawn.update(0)
        self.spawn.update(-3)
        self.assertEqual(self.player.enemies, [])

    def test_population_cap_and_no_catchup_burst(self):
        self.player.enemies[:] = [SimpleNamespace(x=800, y=800, health=100) for _ in range(9)]
        self.spawn.update(177)
        self.assertEqual(len(self.player.enemies), 10)
        self.spawn.update(100)
        self.assertEqual(len(self.player.enemies), 10)
        self.player.enemies.clear()
        self.spawn.update(50)
        self.assertEqual(len(self.player.enemies), 2)

    def test_skips_player_and_occupied_spawn_points(self):
        self.player.x = 100
        occupied = self.create_enemy((None, '', 300, 300))
        self.player.enemies.append(occupied)
        self.spawn.update(177)
        self.assertEqual([enemy.x for enemy in self.player.enemies], [300, 500, 1400])

    def test_dead_player_stops_spawning(self):
        self.player.health = 0
        self.spawn.update(177)
        self.assertEqual(self.player.enemies, [])

    def test_both_stage_rosters_timer_and_boss_exclusion(self):
        now = [100.0]
        with patch('background.load_image', return_value=Mock(w=200, h=100)), \
                patch('character.load_image'), patch('boss_stage.load_image'), \
                patch('play_mode.load_image') as load_image, patch('play_mode.LavaTorrent'), \
                patch('hud.load_image'), patch('hud.load_font'), patch('hud.TTF_CloseFont'), \
                patch('hud.monotonic', side_effect=lambda: now[0]), \
                patch.object(game_world, 'update'):
            try:
                play_mode.init()
                for stage in (1, 2):
                    if stage == 2:
                        play_mode._load_stage(2)
                        play_mode.hud.start_stage(2)
                    allowed = {type(enemy) for enemy in play_mode.character.enemies}
                    loaded = load_image.call_count
                    for enemy in play_mode.character.enemies:
                        enemy.health = 0
                    now[0] += 3
                    play_mode.update(.016)
                    self.assertEqual(len(play_mode.character.enemies), 2)
                    self.assertTrue(all(type(enemy) in allowed for enemy in play_mode.character.enemies))
                    self.assertEqual(load_image.call_count, loaded)
                    self.assertTrue(all(enemy in game_world.world[1] for enemy in play_mode.character.enemies))
                    now[0] = play_mode.hud.deadline
                    for enemy in play_mode.character.enemies:
                        enemy.health = 0
                    play_mode.update(.016)
                    self.assertTrue(all(enemy.health == 0 for enemy in play_mode.character.enemies))
                    self.assertEqual(play_mode.completed_result.stage, stage)
                play_mode._load_stage(3)
                play_mode.hud.start_stage(3)
                self.assertIsNone(play_mode.spawner)
                now[0] += 30
                play_mode.update(.016)
                self.assertEqual(len(play_mode.character.enemies), 1)
                self.assertIsInstance(play_mode.character.enemies[0], play_mode.DemonVergil)
            finally:
                play_mode.finish()
        self.assertIsNone(play_mode.spawner)


if __name__ == '__main__':
    unittest.main()
