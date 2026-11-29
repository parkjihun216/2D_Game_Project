from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import play_mode
from hud import PlayerHUD


class GameOverTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        stack = self.enterContext(ExitStack())
        for name in ('character.load_image', 'nox.load_image', 'vesper.load_image',
                     'background.load_image', 'boss_stage.load_image', 'play_mode.load_image',
                     'hud.load_image', 'hud.load_font', 'hud.TTF_CloseFont', 'play_mode.LavaTorrent',
                     'play_mode.SDL_PumpEvents'):
            stack.enter_context(patch(name, return_value=Mock(w=1254, h=1254)))
        stack.enter_context(patch('hud.monotonic', side_effect=lambda: self.now))
        stack.enter_context(patch('play_mode.SDL_HasEvent', return_value=False))
        self.save = stack.enter_context(patch('play_mode.save_completed_run'))
        play_mode.init()
        self.addCleanup(play_mode.finish)

    def key(self, key, repeat=False):
        event = SimpleNamespace(type=play_mode.SDL_KEYDOWN, key=key, repeat=repeat)
        with patch.object(play_mode, 'get_events', return_value=[event]):
            play_mode.handle_events()

    def die(self):
        play_mode.character.take_environment_damage(1000)
        play_mode.update(.016)

    def test_death_freezes_combat_and_does_not_award_a_clear_or_high_score(self):
        player = play_mode.character
        player.combo.register_hit()
        player.health = 0
        with patch.object(play_mode.game_world, 'update') as world, \
                patch.object(play_mode.spawner, 'update') as spawn, \
                patch.object(player, 'clear_stage_attacks', wraps=player.clear_stage_attacks) as clear:
            self.now = play_mode.hud.deadline + 1
            play_mode.update(.1)
            play_mode.update(1)
            self.assertTrue(play_mode.game_over)
            world.assert_not_called()
            spawn.assert_not_called()
            clear.assert_called_once()
        self.assertEqual(player.combo.total_score, 100)
        self.assertIsNone(play_mode.portal)
        self.assertIsNone(play_mode.stage_result)
        self.save.assert_not_called()

    def test_death_during_world_update_stops_spawning_in_same_frame(self):
        def lethal(_):
            play_mode.character.take_environment_damage(1000)
        with patch.object(play_mode.game_world, 'update', side_effect=lethal), \
                patch.object(play_mode.spawner, 'update') as spawn:
            play_mode.update(.016)
            spawn.assert_not_called()
        self.assertTrue(play_mode.game_over)

    def test_retry_resets_current_stage_and_preserves_previous_stage_results(self):
        for kind in (play_mode.Character, play_mode.Vesper, play_mode.Nox):
            with self.subTest(character=kind.__name__):
                play_mode.init(kind)
                play_mode._load_stage(2)
                play_mode.hud.start_stage(2)
                play_mode.stage_scores[1] = 12000
                previous = play_mode.character
                previous.combo.total_score = 9000
                previous.demon_remaining = 20
                self.die()
                play_mode.update(.6)
                self.now += 100
                self.key(play_mode.SDLK_RETURN)
                player = play_mode.character
                self.assertIsInstance(player, kind)
                self.assertIsNot(player, previous)
                self.assertEqual(player.health, player.MAX_HEALTH)
                self.assertEqual((player.combo.total_score, player.demon_remaining), (0, 0))
                self.assertEqual(player.pressed_keys, [])
                self.assertEqual(play_mode.hud.stage, 2)
                self.assertEqual(play_mode.hud.remaining_seconds(), 180)
                self.assertEqual(play_mode.stage_scores, {1: 12000})
                self.assertFalse(play_mode.game_over)
                self.assertTrue(play_mode.running)

    def test_select_character_option_uses_existing_return_flow(self):
        self.die()
        play_mode.update(.6)
        self.key(play_mode.SDLK_RIGHT)
        self.assertEqual(play_mode.game_over_choice, 1)
        self.key(play_mode.SDLK_SPACE)
        self.assertTrue(play_mode.return_to_selection)
        self.assertFalse(play_mode.running)
        self.save.assert_not_called()

    def test_input_guard_repeats_and_combat_keys_do_not_restart_or_attack(self):
        self.die()
        player = play_mode.character
        with patch.object(player, 'handle_event') as handle:
            for key in (ord('u'), play_mode.SDLK_p, play_mode.SDLK_w, play_mode.SDLK_RETURN):
                self.key(key)
            play_mode.update(.6)
            self.key(play_mode.SDLK_RETURN, repeat=True)
            handle.assert_not_called()
        self.assertIs(play_mode.character, player)
        self.assertTrue(play_mode.game_over)
        self.key(play_mode.SDLK_ESCAPE)
        self.assertFalse(play_mode.running)

    def test_boss_retry_replays_intro_and_new_run_clears_game_over(self):
        play_mode._load_stage(3)
        play_mode.hud.start_stage(3)
        self.die()
        play_mode.update(.6)
        self.key(play_mode.SDLK_RETURN)
        self.assertIsNotNone(play_mode.intro)
        self.assertEqual(play_mode.character.enemies[0].health, play_mode.DemonVergil.MAX_HEALTH)
        self.assertEqual(play_mode.character.x, 480)
        self.die()
        self.assertIsNone(play_mode.intro)
        play_mode.init()
        self.assertFalse(play_mode.game_over)
        self.assertEqual(play_mode.game_over_elapsed, 0)

    def test_game_over_draw_hides_world_hud_and_cutscenes(self):
        self.die()
        with patch.object(play_mode, 'clear_canvas'), patch.object(play_mode, 'update_canvas') as present, \
                patch.object(play_mode, '_render_world') as world, \
                patch.object(play_mode.hud, 'draw') as hud, \
                patch.object(play_mode.hud, 'draw_game_over') as screen:
            play_mode.draw()
            world.assert_not_called()
            hud.assert_not_called()
            screen.assert_called_once_with(play_mode.game_over_elapsed, 0, 1)
            present.assert_called_once()

    def test_black_background_and_both_menu_labels_are_rendered(self):
        status = PlayerHUD.__new__(PlayerHUD)
        status.game_over_font, status.stage_font, status.timer_font = Mock(), Mock(), Mock()
        with patch('hud.get_canvas_width', return_value=1920), \
                patch('hud.get_canvas_height', return_value=1080), patch('hud.draw_rectangle') as rectangle:
            status.draw_game_over(1, 0, 2)
        self.assertEqual(rectangle.call_args_list[0].args, (0, 0, 1920, 1080, 0, 0, 0))
        self.assertEqual(status.game_over_font.draw.call_args.args[2], 'GAME OVER')
        self.assertEqual([c.args[2] for c in status.timer_font.draw.call_args_list], ['재도전', '캐릭터 선택'])
