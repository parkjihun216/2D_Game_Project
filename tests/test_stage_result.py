import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch

import play_mode
from stage_result import StageResult


class StageResultTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        stack = self.enterContext(ExitStack())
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

    def test_every_grade_boundary(self):
        for index, (minimum, rank) in enumerate(StageResult.RANKS):
            self.assertEqual(StageResult(1, minimum).rank, rank)
            if index:
                self.assertEqual(StageResult(1, minimum - 1).rank, StageResult.RANKS[index - 1][1])
        self.assertEqual(StageResult(3, 9999999).rank, 'SSS')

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

    def test_result_blocks_attacks_and_space_advances_with_score_preserved(self):
        play_mode.character.combo.total_score = 10000
        self.expire()
        key = lambda key: SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=key)
        with patch.object(play_mode, 'get_events', return_value=[key(ord('u')), key(play_mode.SDLK_p), key(play_mode.SDLK_SPACE)]), \
                patch.object(play_mode.character, 'handle_event') as handle:
            play_mode.handle_events()
            handle.assert_not_called()
            self.assertEqual(play_mode.hud.stage, 1)
            play_mode.update(.6)
            play_mode.handle_events()
        self.assertIsNone(play_mode.stage_result)
        self.assertEqual(play_mode.hud.stage, 2)
        self.assertEqual(play_mode.character.combo.total_score, 10000)
        self.assertEqual(play_mode.hud.remaining_seconds(), 180)

    def test_second_stage_result_leads_to_boss_intro_and_final_result_exits(self):
        play_mode._load_stage(2)
        play_mode.hud.start_stage(2)
        self.expire()
        play_mode.update(.6)
        event = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=play_mode.SDLK_SPACE)
        with patch.object(play_mode, 'get_events', return_value=[event]):
            play_mode.handle_events()
            self.assertIsNotNone(play_mode.intro)
            self.assertIsNone(play_mode.stage_result)
            play_mode.update(3)
            self.assertEqual(play_mode.hud.stage, 3)
            self.expire()
            play_mode.update(.6)
            play_mode.handle_events()
            self.assertFalse(play_mode.running)

    def test_starting_new_game_resets_result_and_score(self):
        self.expire()
        play_mode.init()
        self.assertIsNone(play_mode.stage_result)
        self.assertEqual(play_mode.character.combo.total_score, 0)


if __name__ == '__main__':
    unittest.main()
