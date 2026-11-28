from time import monotonic


class ComboTracker:
    WINDOW = 1.0
    POINTS_PER_RANK = 100
    AWARD_DISPLAY_TIME = 1.2
    RANKS = ((1, 'F'), (3, 'E'), (5, 'D'), (8, 'C'), (12, 'B'),
             (18, 'A'), (25, 'S'), (35, 'SS'), (50, 'SSS'))

    @classmethod
    def rank_index(cls, count):
        return max(0, sum(count >= threshold for threshold, _ in cls.RANKS) - 1)

    def __init__(self, clock=None):
        self.clock = clock or monotonic
        self.total_score = 0
        self.last_award = 0
        self.awarded_at = None
        self.reset()

    def reset(self):
        self._count = 0
        self.last_hit = None

    def reset_stage(self):
        self.reset()
        self.total_score = 0
        self.last_award = 0
        self.awarded_at = None

    def snapshot(self):
        """Return count, remaining seconds and hit age using real elapsed time."""
        now = self.clock()
        self._expire(now)
        if self.last_hit is None:
            return 0, 0.0, 0.0
        age = max(0.0, now - self.last_hit)
        remaining = max(0.0, self.WINDOW - age)
        return (self._count if remaining > 0 else 0), remaining, age

    def register_hit(self):
        now = self.clock()
        self._expire(now)
        self._count += 1
        self.last_hit = now

    def _bank(self, now):
        if self._count:
            self.last_award = self._count * (self.rank_index(self._count) + 1) * self.POINTS_PER_RANK
            self.total_score += self.last_award
            self.awarded_at = now
            self.reset()

    def _expire(self, now):
        if self.last_hit is not None and now - self.last_hit >= self.WINDOW:
            self._bank(now)

    def update(self):
        self._expire(self.clock())

    def finish(self):
        """Bank an active combo when death or a stage change hides its rank."""
        self._bank(self.clock())

    def score_snapshot(self):
        now = self.clock()
        self._expire(now)
        age = max(0.0, now - self.awarded_at) if self.awarded_at is not None else 0.0
        award = self.last_award if age < self.AWARD_DISPLAY_TIME else 0
        return self.total_score, award, age
