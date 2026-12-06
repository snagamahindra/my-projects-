"""Frame-time monitoring and automatic quality adjustment. Pure Python (no engine imports)."""
from collections import deque

LEVELS = ["Low", "Medium", "High"]
EFFECT_SCALE = {"Low": 0.3, "Medium": 0.65, "High": 1.0}     # particles, weather, sparks
VIEW_SCALE = {"Low": 0.55, "Medium": 0.8, "High": 1.0}       # multiplier on the render distance


def fit_scale(half_width, aspect, margin=0.97):
    """Scale (<= 1) that makes a centred panel of the given half-width fit a screen of this aspect ratio."""
    if half_width <= 0:
        return 1.0
    return min(1.0, aspect * margin / half_width)


class PerfMonitor:
    """Keeps a rolling window of frame times and advises raising or lowering quality.

    Hitches (> 0.5 s: loading, pausing, window drags) are ignored. After any change the history is cleared so
    the new setting is judged on its own frames, and a cooldown prevents oscillation."""

    def __init__(self, window=4.0, lower_cooldown=6.0, raise_after=25.0, history=10.0):
        self.window, self.lower_cooldown, self.raise_after, self.history = window, lower_cooldown, raise_after, history
        self.samples = deque()
        self.span = 0.0
        self.t = 0.0
        self.last_change = -1e9
        self.good_since = None

    def add(self, dt):
        if dt <= 0 or dt > 0.5:
            return
        self.t += dt
        self.samples.append(dt)
        self.span += dt
        while self.span > self.history and len(self.samples) > 1:
            self.span -= self.samples.popleft()

    def avg_fps(self):
        return len(self.samples) / self.span if self.span > 0 else 0.0

    def low_fps(self):
        """The 1%-low frame rate (what the worst frames feel like)."""
        if not self.samples:
            return 0.0
        s = sorted(self.samples)
        return 1.0 / s[min(len(s) - 1, int(len(s) * 0.99))]

    def frame_ms(self):
        return 1000.0 * self.span / len(self.samples) if self.samples else 0.0

    def _recent_fps(self):
        total, n = 0.0, 0
        for dt in reversed(self.samples):
            total += dt
            n += 1
            if total >= self.window:
                return n / total
        return None                      # not enough data yet

    def reset(self):
        """Forget all history (used when quality changes, so the new setting is judged on its own frames)."""
        self.samples.clear()
        self.span = 0.0
        self.good_since = None

    def _changed(self):
        self.last_change = self.t
        self.reset()

    def advise(self, target_fps, level, max_level):
        """New quality level index (0 = Low) given the target frame rate."""
        fps = self._recent_fps()
        if fps is None:
            return level
        if fps < target_fps * 0.8:
            self.good_since = None
            if level > 0 and self.t - self.last_change >= self.lower_cooldown:
                self._changed()
                return level - 1
            return level
        if fps > target_fps * 1.15 and level < max_level:
            if self.good_since is None:
                self.good_since = self.t
            elif self.t - self.good_since >= self.raise_after:
                self._changed()
                return level + 1
        else:
            self.good_since = None
        return level
