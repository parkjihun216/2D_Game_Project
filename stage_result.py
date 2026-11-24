from dataclasses import dataclass


@dataclass(frozen=True)
class StageResult:
    stage: int
    score: int

    RANKS = ((0, 'F'), (1000, 'E'), (3000, 'D'), (6000, 'C'),
             (10000, 'B'), (20000, 'A'), (35000, 'S'), (50000, 'SS'), (75000, 'SSS'))

    @property
    def rank_index(self):
        return max(0, sum(self.score >= minimum for minimum, _ in self.RANKS) - 1)

    @property
    def rank(self):
        return self.RANKS[self.rank_index][1]
