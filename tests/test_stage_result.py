import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch
from pathlib import Path
from tempfile import TemporaryDirectory

import play_mode
from stage_result import StageResult
from stage_portal import StagePortal, StageTransition
from play_records import RunResult, load_records


class StageResultTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        stack = self.enterContext(ExitStack())
        self.record_path = Path(stack.enter_context(TemporaryDirectory())) / 'records.json'
        stack.enter_context(patch('play_records.RECORD_PATH', self.record_path))
        for name in ('character.load_image', 'boss_stage.load_image', 'play_mode.load_image',
                     'play_mode.LavaTorrent', 'hud.load_image', 'hud.load_font', 'hud.TTF_CloseFont',
                     'play_mode.SDL_PumpEvents'):
            stack.enter_context(patch(name))
        stack.enter_context(patch('background.load_image', return_value=Mock(w=200, h=100)))
        stack.enter_context(patch('hud.monotonic', side_effect=lambda: self.now))
        stack.enter_context(patch('play_mode.SDL_HasEvent', return_value=False))
        play_mode.init()
        self.addCleanup(play_mode.finish)

    def expire(self):
        self.now = play_mode.hud.deadline
        play_mode.update(.016)

    def enter_portal(self):
        portal = play_mode.portal
        play_mode.character.x, play_mode.character.y = portal.x, portal.ground_y
        portal.update(portal.OPEN_TIME)
        event = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=play_mode.SDLK_w)
        with patch.object(play_mode, 'get_events', return_value=[event]):
            play_mode.handle_events()

    def finish_transition(self):
        play_mode.update(StageTransition.CLOSE_TIME)
        self.assertEqual(play_mode.transition.coverage, 1)
        play_mode.update(StageTransition.HOLD_TIME + StageTransition.OPEN_TIME + .01)

    def test_every_grade_boundary(self):
        for index, (minimum, rank) in enumerate(StageResult.RANKS):
            self.assertEqual(StageResult(1, minimum).rank, rank)
            if index:
                self.assertEqual(StageResult(1, minimum - 1).rank, StageResult.RANKS[index - 1][1])
        self.assertEqual(StageResult(3, 9999999).rank, 'SSS')

    def test_expanded_stages_have_eastern_spawns_and_central_portals(self):
        for stage in (1, 2, 3):
            play_mode._load_stage(stage)
            play_mode.hud.start_stage(stage)
            player = play_mode.character
            self.assertEqual(player.canvas_width, 3840)
            if stage < 3:
                self.assertTrue(any(enemy.x > 1920 for enemy in player.enemies))
                self.assertTrue(any(platform.x > 1920 for platform in player.platforms))
                player.x = 3700
                player._move_x(1000)
                self.assertLess(player.x, 3840)
                self.assertGreater(player.x, 3700)
            self.expire()
            self.assertEqual(play_mode.portal.x, player.canvas_width / 2)

    def test_p_expires_current_stage_and_opens_portal_without_advancing(self):
        for stage in (1, 2, 3):
            with self.subTest(stage=stage):
                play_mode._load_stage(stage)
                play_mode.hud.start_stage(stage)
                player = play_mode.character
                health = player.health
                player.combo.register_hit()
                score = player.combo.total_score
                event = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=play_mode.SDLK_p, repeat=False)
                with patch.object(play_mode, 'get_events', return_value=[event, event]):
                    play_mode.handle_events()
                self.assertEqual(play_mode.hud.remaining_seconds(), 0)
                play_mode.update(.016)
                self.assertEqual(play_mode.hud.stage, stage)
                self.assertEqual(player.enemies, [])
                self.assertEqual(player.health, health)
                self.assertIsNotNone(play_mode.portal)
                self.assertIsNone(play_mode.stage_result)
                self.assertEqual(play_mode.completed_result.score, score + 100)
                self.enter_portal()
                self.assertEqual(play_mode.stage_result.stage, stage)

    def test_p_does_not_skip_when_dead_during_intro_or_on_auto_repeat(self):
        event = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=play_mode.SDLK_p, repeat=False)
        deadline = play_mode.hud.deadline
        with patch.object(play_mode, 'get_events', return_value=[event]):
            play_mode.character.health = 0
            play_mode.handle_events()
            self.assertEqual(play_mode.hud.deadline, deadline)
            play_mode.character.health = 100
            play_mode.p_held = False
            with patch.object(play_mode, 'intro', Mock()):
                play_mode.handle_events()
            self.assertEqual(play_mode.hud.deadline, deadline)
            play_mode.p_held = False
            event.repeat = True
            play_mode.handle_events()
            self.assertEqual(play_mode.hud.deadline, deadline)

    def test_survival_banks_final_combo_once_and_freezes_world_at_deadline(self):
        player = play_mode.character
        player.combo.total_score = 49000
        for _ in range(5):
            player.combo.register_hit()
        player.pressed_keys.append(ord('d'))
        with patch.object(play_mode.game_world, 'update') as world, \
                patch.object(play_mode.spawner, 'update') as spawn:
            self.now = play_mode.hud.deadline - .01
            play_mode.update(.016)
            self.assertIsNone(play_mode.stage_result)
            world.reset_mock()
            spawn.reset_mock()
            self.expire()
            self.assertIsNone(play_mode.stage_result)
            self.assertEqual(player.enemies, [])
            self.assertEqual(play_mode.game_world.world[1], [play_mode.portal, player])
            self.assertIsNone(play_mode.spawner)
            world.assert_not_called()
            self.enter_portal()
            self.assertEqual(play_mode.stage_result.score, 50500)
            self.assertEqual(play_mode.stage_result.rank, 'SS')
            self.assertEqual(player.pressed_keys, [])
            for _ in range(5):
                play_mode.update(1)
            world.assert_not_called()
            spawn.assert_not_called()
            self.assertEqual(player.combo.total_score, 50500)

    def test_dead_player_does_not_receive_survival_result(self):
        play_mode.character.health = 0
        with patch.object(play_mode.game_world, 'update'):
            self.expire()
        self.assertIsNone(play_mode.stage_result)

    def test_result_blocks_attacks_and_next_stage_resets_score_but_keeps_result(self):
        play_mode.character.combo.total_score = 10000
        self.expire()
        self.enter_portal()
        key = lambda key: SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=key)
        with patch.object(play_mode, 'get_events', return_value=[key(ord('u')), key(play_mode.SDLK_p), key(play_mode.SDLK_SPACE)]), \
                patch.object(play_mode.character, 'handle_event') as handle:
            play_mode.handle_events()
            handle.assert_not_called()
            self.assertEqual(play_mode.hud.stage, 1)
            play_mode.update(.6)
            play_mode.handle_events()
        self.assertIsNotNone(play_mode.transition)
        self.assertEqual(play_mode.hud.stage, 1)
        with patch.object(play_mode.game_world, 'update') as world:
            self.finish_transition()
            world.assert_not_called()
        self.assertIsNone(play_mode.stage_result)
        self.assertEqual(play_mode.hud.stage, 2)
        self.assertEqual(play_mode.character.combo.total_score, 0)
        self.assertEqual(play_mode.stage_scores, {1: 10000})
        self.assertEqual(play_mode.character.combo.score_snapshot()[:2], (0, 0))
        self.assertEqual(play_mode.hud.remaining_seconds(), 180)

    def test_second_stage_result_leads_to_boss_intro_and_final_result_exits(self):
        play_mode._load_stage(2)
        play_mode.hud.start_stage(2)
        self.expire()
        self.enter_portal()
        play_mode.update(.6)
        event = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=play_mode.SDLK_SPACE)
        with patch.object(play_mode, 'get_events', return_value=[event]):
            play_mode.handle_events()
            self.finish_transition()
            self.assertIsNotNone(play_mode.intro)
            self.assertIsNone(play_mode.stage_result)
            play_mode.update(3)
            self.assertEqual(play_mode.hud.stage, 3)
            self.expire()
            self.enter_portal()
            play_mode.update(.6)
            play_mode.handle_events()
            self.finish_transition()
            self.assertFalse(play_mode.running)
            self.assertTrue(play_mode.return_to_selection)

    def test_portal_requires_nearby_ground_position_and_fresh_w_press(self):
        self.expire()
        portal = play_mode.portal
        event = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=play_mode.SDLK_w, repeat=False)
        with patch.object(play_mode, 'get_events', return_value=[event]):
            play_mode.handle_events()
            self.assertIsNone(play_mode.stage_result)  # still opening
            portal.update(1)
            play_mode.character.x = portal.x + 200
            play_mode.handle_events()
            self.assertIsNone(play_mode.stage_result)
            play_mode.character.x = portal.x
            play_mode.character.y = portal.ground_y + 150
            play_mode.handle_events()
            self.assertIsNone(play_mode.stage_result)
            play_mode.character.y = portal.ground_y
            event.repeat = True
            play_mode.handle_events()
            self.assertIsNone(play_mode.stage_result)
            event.repeat = False
            play_mode.handle_events()
            self.assertIsNotNone(play_mode.stage_result)

    def test_player_can_walk_to_portal_without_damage_or_new_enemies(self):
        self.expire()
        player = play_mode.character
        player.x = play_mode.portal.x - 220
        before, health = player.x, player.health
        event = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=ord('d'))
        with patch.object(play_mode, 'get_events', return_value=[event]):
            play_mode.handle_events()
        play_mode.update(.5)
        self.assertGreater(player.x, before)
        self.assertEqual(player.health, health)
        self.assertEqual(player.enemies, [])
        self.assertIsNone(play_mode.stage_result)

    def test_transition_loads_map_once_and_ignores_attack_and_repeated_space(self):
        self.expire()
        self.enter_portal()
        play_mode.update(.6)
        space = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=play_mode.SDLK_SPACE)
        with patch.object(play_mode, 'get_events', return_value=[space]):
            play_mode.handle_events()
            first = play_mode.transition
            play_mode.handle_events()
            self.assertIs(play_mode.transition, first)
        with patch.object(play_mode, '_advance_stage', wraps=play_mode._advance_stage) as advance:
            play_mode.update(.2)
            advance.assert_not_called()
            play_mode.update(.3)
            advance.assert_called_once()
            play_mode.update(.2)
            advance.assert_called_once()
            play_mode.update(.6)
            advance.assert_called_once()
        self.assertIsNone(play_mode.transition)
        self.assertEqual(play_mode.hud.remaining_seconds(), 180)

    def test_starting_new_game_resets_result_and_score(self):
        self.expire()
        play_mode.init()
        self.assertIsNone(play_mode.stage_result)
        self.assertEqual(play_mode.character.combo.total_score, 0)

    def test_three_completed_stages_use_independent_scores_and_save_average_once(self):
        for stage, score in enumerate((12000, 24000, 30000), 1):
            play_mode._load_stage(stage)
            play_mode.hud.start_stage(stage)
            self.assertEqual(play_mode.character.combo.total_score, 0)
            play_mode.character.combo.total_score = score
            if stage == 3:
                play_mode.character.enemies[0].health = 0
                play_mode.update(.016)
                self.assertGreater(play_mode.hud.remaining_seconds(), 0)
            else:
                self.expire()
            self.enter_portal()
        result = play_mode.stage_result
        self.assertIsInstance(result, RunResult)
        self.assertEqual(result.record.stage_scores, (12000, 24000, 30000))
        self.assertEqual(result.score, 22000)
        self.assertEqual(result.rank, 'A')
        self.assertEqual(load_records(self.record_path)['Character'].average, 22000)
        with patch('play_mode.save_completed_run') as save:
            play_mode.update(1)
            play_mode.update(1)
            save.assert_not_called()
        play_mode.init()
        self.assertEqual(play_mode.stage_scores, {})
        self.assertIsNone(play_mode.run_result)
        self.assertEqual(load_records(self.record_path)['Character'].average, 22000)

    def test_partial_play_does_not_write_high_score(self):
        play_mode.character.combo.total_score = 999999
        self.expire()
        self.assertFalse(self.record_path.exists())

    def test_nox_ultimate_is_canceled_and_captives_released_when_stage_ends(self):
        with patch('nox.load_image'):
            play_mode.init(play_mode.Nox)
            player = play_mode.character
            enemy = player.enemies[0]
            enemy.x, enemy.y, enemy.health = player.x + 300, 280, 1000
            player.demon_remaining = 30
            player.start_apocalypse()
            player.update(1)
            self.assertTrue(enemy.judgment_suspended)
            self.expire()
            self.assertIsNone(player.apocalypse)
            self.assertFalse(enemy.judgment_suspended)
            self.assertEqual(enemy.y, 280)
            self.assertIsNotNone(play_mode.portal)

    def test_boss_transformation_cutscene_pauses_and_resumes_nox_ultimate(self):
        with patch('nox.load_image'):
            play_mode.init(play_mode.Nox)
            play_mode._load_stage(3)
            play_mode.hud.start_stage(3)
            player = play_mode.character
            boss = player.enemies[0]
            boss.x, boss.health = player.x + 300, 310
            player.demon_remaining = 30
            player.start_apocalypse()
            player.update(.5)
            self.assertEqual(boss.form, 'transforming')
            play_mode.update(.016)
            self.assertTrue(play_mode.intro.transformation)
            age = player.apocalypse.age
            play_mode.update(1)
            self.assertEqual(player.apocalypse.age, age)
            play_mode.update(4)
            self.assertIsNone(play_mode.intro)
            self.assertEqual(boss.form, 'demon')
            for _ in range(40):
                play_mode.update(.1)
            self.assertIsNone(player.apocalypse)
            self.assertLess(boss.health, 298)


if __name__ == '__main__':
    unittest.main()
