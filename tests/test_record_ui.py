from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import character_select_mode as selection
import main
import play_mode
from hud import PlayerHUD
from play_records import PlayRecord, RunResult


class RecordUITests(unittest.TestCase):
    def test_selection_displays_overall_and_character_best_and_empty_slots(self):
        record = PlayRecord('Vesper', (12000, 24000, 30000))
        images = {slot.idle_sheet: Mock(w=1254, h=1254) for slot in selection.ROSTER}
        portraits = {slot.portrait: Mock(w=1024, h=1024) for slot in selection.ROSTER}
        heading, label, small = Mock(), Mock(), Mock()
        with patch.object(selection, 'clear_canvas'), patch.object(selection, 'update_canvas'), \
                patch.object(selection, 'draw_rectangle'), patch.object(selection, 'get_time', return_value=0):
            selection.draw(0, Mock(), images, portraits, heading, label, small, {'Vesper': record})
        labels = [call.args[2] for call in small.draw.call_args_list]
        self.assertIn('최고 플레이 점수', labels)
        self.assertIn('최고 평균  22,000  ·  A', labels)
        self.assertEqual(labels.count('완주 기록 없음'), 2)
        self.assertIn('베스퍼  ·  3스테이지 평균 점수', labels)
        self.assertIn('22,000', [call.args[2] for call in label.draw.call_args_list])

    def test_final_screen_shows_average_and_each_stage(self):
        status = PlayerHUD.__new__(PlayerHUD)
        status.stage_font, status.timer_font = Mock(), Mock()
        status.combo_ranks = Mock(w=1254, h=1254)
        result = RunResult(PlayRecord('Character', (12000, 24000, 30000)), new_best=True)
        with patch('hud.draw_rectangle'), patch('hud.get_canvas_width', return_value=1920), \
                patch('hud.get_canvas_height', return_value=1080):
            status.draw_result(result, 1)
        text = [call.args[2] for call in status.stage_font.draw.call_args_list]
        self.assertTrue({'12,000', '24,000', '30,000', '최종 평균 점수', '최고 플레이 점수 갱신!'}.issubset(text))
        self.assertIn('22,000', [call.args[2] for call in status.timer_font.draw.call_args_list])

    def test_selection_reloads_saved_records_when_reentered(self):
        records = {'Nox': PlayRecord('Nox', (1000, 1000, 1000))}
        event = SimpleNamespace(type=selection.SDL_KEYDOWN, key=selection.SDLK_RETURN)
        with ExitStack() as stack:
            for name in ('load_image', 'load_font', 'TTF_CloseFont', 'SDL_PumpEvents'):
                stack.enter_context(patch.object(selection, name))
            stack.enter_context(patch.object(selection, 'SDL_HasEvent', return_value=False))
            stack.enter_context(patch.object(selection, 'get_events', return_value=[event]))
            read = stack.enter_context(patch.object(selection, 'load_records', return_value=records))
            draw = stack.enter_context(patch.object(selection, 'draw'))
            self.assertIs(selection.run(), selection.ROSTER[0].player_type)
            self.assertIs(selection.run(), selection.ROSTER[0].player_type)
            self.assertEqual(read.call_count, 2)
            self.assertIs(draw.call_args.args[-1], records)

    def test_completed_game_returns_to_selection_without_reopening_title(self):
        def init(_):
            play_mode.running = True
            play_mode.return_to_selection = False
        def complete():
            play_mode.running = False
            play_mode.return_to_selection = True
        with ExitStack() as stack:
            for name in ('open_canvas', 'close_canvas', 'fit_game_window'):
                stack.enter_context(patch.object(main, name))
            title = stack.enter_context(patch.object(main.title_mode, 'run', return_value=True))
            choose = stack.enter_context(patch.object(selection, 'run', side_effect=[play_mode.Character, selection.Navigation.QUIT]))
            stack.enter_context(patch.object(play_mode, 'init', side_effect=init))
            stack.enter_context(patch.object(play_mode, 'handle_events', side_effect=complete))
            stack.enter_context(patch.object(main, 'get_time', side_effect=[1, 1.1]))
            cleanup = stack.enter_context(patch.object(play_mode, 'finish'))
            main.main()
            self.assertEqual(choose.call_count, 2)
            title.assert_called_once()
            self.assertEqual(cleanup.call_count, 2)
        play_mode.return_to_selection = False
