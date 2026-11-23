from time import monotonic


class ComboTracker:
    WINDOW = 1.0
    RANKS = ((1, 'F'), (3, 'E'), (5, 'D'), (8, 'C'), (12, 'B'),
             (18, 'A'), (25, 'S'), (35, 'SS'), (50, 'SSS'))

    @classmethod
    def rank_index(cls, count):
        return max(0, sum(count >= threshold for threshold, _ in cls.RANKS) - 1)

    def __init__(self, clock=None):
        self.clock = clock or monotonic
        self.reset()

    def reset(self):
        self._count = 0
        self.last_hit = None

    def snapshot(self):
        """Return count, remaining seconds and hit age using real elapsed time."""
        if self.last_hit is None:
            return 0, 0.0, 0.0
        age = max(0.0, self.clock() - self.last_hit)
        remaining = max(0.0, self.WINDOW - age)
        return (self._count if remaining > 0 else 0), remaining, age

    def register_hit(self):
        count, _, _ = self.snapshot()
        self._count = count + 1
        self.last_hit = self.clock()
