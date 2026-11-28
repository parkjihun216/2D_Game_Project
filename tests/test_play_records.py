from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from play_records import best_record, load_records, save_completed_run, score_text


class PlayRecordTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / 'save' / 'records.json'

    def test_average_persists_and_lower_or_equal_score_does_not_replace_best(self):
        result = save_completed_run('Character', (1000, 2000, 4000), self.path)
        self.assertTrue(result.new_best)
        self.assertTrue(result.saved)
        self.assertAlmostEqual(result.score, 7000 / 3)
        self.assertEqual(score_text(result.score), '2,333.3')
        before = self.path.read_bytes()
        for scores in ((1000, 1000, 1000), (7000, 0, 0)):
            result = save_completed_run('Character', scores, self.path)
            self.assertFalse(result.new_best)
            self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(load_records(self.path)['Character'].stage_scores, (1000, 2000, 4000))

    def test_per_character_and_overall_best_are_kept_separately(self):
        save_completed_run('Character', (20000, 20000, 20000), self.path)
        result = save_completed_run('Nox', (1000, 2000, 3000), self.path)
        self.assertFalse(result.new_best)
        self.assertEqual(best_record(load_records(self.path)).character, 'Character')
        result = save_completed_run('Nox', (30000, 40000, 50000), self.path)
        self.assertTrue(result.new_best)
        records = load_records(self.path)
        self.assertEqual(records['Character'].average, 20000)
        self.assertEqual(best_record(records).average, 40000)

    def test_missing_corrupt_and_invalid_records_are_ignored(self):
        self.assertEqual(load_records(self.path), {})
        self.path.parent.mkdir()
        for text in ('{broken', '[]', '{"version":1,"best_runs":[]}',
                     '{"version":1,"best_runs":{"Character":{"stage_scores":[1,true,3]}}}'):
            self.path.write_text(text)
            self.assertEqual(load_records(self.path), {})
        self.assertTrue(save_completed_run('Vesper', (0, 0, 0), self.path).saved)
        self.assertEqual(load_records(self.path)['Vesper'].average, 0)

    def test_incomplete_or_invalid_runs_are_not_saved(self):
        for scores in ((100, 200), (1, 2, -3), (1, True, 3), (1, 2, 3.5)):
            with self.assertRaises(ValueError):
                save_completed_run('Character', scores, self.path)
        self.assertFalse(self.path.exists())

    def test_failed_atomic_replace_preserves_previous_record(self):
        save_completed_run('Character', (100, 100, 100), self.path)
        with patch('play_records.Path.replace', side_effect=OSError('disk failure')):
            result = save_completed_run('Character', (1000, 1000, 1000), self.path)
        self.assertFalse(result.saved)
        self.assertEqual(load_records(self.path)['Character'].average, 100)
        self.assertEqual(list(self.path.parent.glob('*.tmp')), [])
