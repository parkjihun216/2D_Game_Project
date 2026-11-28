"""세 스테이지를 완료한 플레이의 평균 점수와 영구 최고 기록."""
from dataclasses import dataclass
import json
from pathlib import Path
import tempfile

from stage_result import StageResult


RECORD_PATH = Path(__file__).resolve().parent / 'save_data' / 'play_records.json'
CHARACTER_NAMES = {'Character': '단테', 'Vesper': '베스퍼', 'Nox': '녹스'}


def score_text(score):
    return f'{score:,.0f}' if score == int(score) else f'{score:,.1f}'


@dataclass(frozen=True)
class PlayRecord:
    character: str
    stage_scores: tuple[int, int, int]

    @property
    def total(self):
        return sum(self.stage_scores)

    @property
    def average(self):
        return self.total / 3

    @property
    def rank(self):
        return StageResult(3, self.average).rank


@dataclass(frozen=True)
class RunResult:
    record: PlayRecord
    new_best: bool = False
    saved: bool = True
    stage: int = 3

    @property
    def score(self):
        return self.record.average

    @property
    def rank_index(self):
        return StageResult(3, self.score).rank_index

    @property
    def rank(self):
        return self.record.rank


def load_records(path=None):
    path = Path(path) if path is not None else RECORD_PATH
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get('version') != 1:
        return {}
    runs = data.get('best_runs')
    if not isinstance(runs, dict):
        return {}
    records = {}
    for character, raw in runs.items():
        scores = raw.get('stage_scores') if isinstance(raw, dict) else None
        if (character in CHARACTER_NAMES and isinstance(scores, list) and len(scores) == 3
                and all(type(score) is int and score >= 0 for score in scores)):
            records[character] = PlayRecord(character, tuple(scores))
    return records


def best_record(records):
    return max(records.values(), key=lambda record: record.total, default=None)


def save_completed_run(character, scores, path=None):
    if character not in CHARACTER_NAMES or len(scores) != 3 or any(type(s) is not int or s < 0 for s in scores):
        raise ValueError('A record requires a known character and three completed stage scores')
    path = Path(path) if path is not None else RECORD_PATH
    record = PlayRecord(character, tuple(scores))
    records = load_records(path)
    best = best_record(records)
    new_best = best is None or record.total > best.total
    previous = records.get(character)
    if previous is not None and previous.total >= record.total:
        return RunResult(record, new_best=False)
    records[character] = record
    payload = {'version': 1, 'best_runs': {key: {'stage_scores': list(value.stage_scores)}
                                        for key, value in records.items()}}
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='play-record-', suffix='.tmp', delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
        temporary.replace(path)
    except OSError:
        return RunResult(record, new_best=False, saved=False)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
    return RunResult(record, new_best=new_best)
