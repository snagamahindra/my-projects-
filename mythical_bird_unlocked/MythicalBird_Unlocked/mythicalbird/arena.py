"""Duel arenas and one-versus-one rules. Pure Python (no engine imports) so it is unit-testable
and a future server can run the same rules."""
import math
from dataclasses import dataclass

from .birds import DIFFICULTY
from .terrain import HALF

ARENAS = [
    {"id": "meadow", "name": "Meadow Ring", "color": (0.9, 0.85, 0.4, 1), "blurb": "The flattest, calmest ground."},
    {"id": "crown", "name": "Alpine Crown", "color": (0.7, 0.9, 1.0, 1), "blurb": "Fight above the highest peak."},
    {"id": "basin", "name": "Lake Basin", "color": (0.4, 0.9, 0.85, 1), "blurb": "A low bowl around the water."},
]
ARENA_NAMES = {a["id"]: a["name"] for a in ARENAS}


@dataclass
class Arena:
    id: str
    name: str
    cx: float
    cy: float
    radius: float
    fly_z: float          # altitude where fighters start
    ceiling: float
    color: tuple

    def contain(self, pos):
        """Keep `pos` (mutated in place) inside the arena cylinder. Returns True if it was pushed."""
        pushed = False
        dx, dy = pos.x - self.cx, pos.y - self.cy
        d = math.hypot(dx, dy)
        if d > self.radius:
            k = self.radius / d
            pos.x, pos.y = self.cx + dx * k, self.cy + dy * k
            pushed = True
        if pos.z > self.ceiling:
            pos.z = self.ceiling
            pushed = True
        return pushed

    def heading_to_center(self, pos):
        return math.degrees(math.atan2(-(self.cx - pos.x), self.cy - pos.y))

    def start_positions(self):
        """(player_xy, player_heading, enemy_xy, enemy_heading): opposite edges, facing each other."""
        r = self.radius * 0.6
        return ((self.cx - r, self.cy), -90.0, (self.cx + r, self.cy), 90.0)


def _ring_samples(grid, cx, cy, radius, n=12):
    pts = [grid.floor(cx, cy)]
    for k in range(n):
        a = 2 * math.pi * k / n
        pts.append(grid.floor(cx + math.cos(a) * radius, cy + math.sin(a) * radius))
    return pts


def build_arenas(grid, radius=170.0, step=60.0):
    """Choose three distinct arena sites from the terrain: flattest, highest, lowest."""
    limit = HALF - radius - 120
    best = {"meadow": (1e18, None), "crown": (-1e18, None), "basin": (1e18, None)}
    x = -limit
    while x <= limit:
        y = -limit
        while y <= limit:
            pts = _ring_samples(grid, x, y, radius * 0.9)
            mean = sum(pts) / len(pts)
            var = sum((p - mean) ** 2 for p in pts) / len(pts)
            if var < best["meadow"][0] and mean > 8:
                best["meadow"] = (var, (x, y))
            if mean > best["crown"][0]:
                best["crown"] = (mean, (x, y))
            if mean < best["basin"][0]:
                best["basin"] = (mean, (x, y))
            y += step
        x += step
    arenas = {}
    for meta in ARENAS:
        cx, cy = best[meta["id"]][1]
        top = max(_ring_samples(grid, cx, cy, radius, 16))
        fly = top + 55.0
        arenas[meta["id"]] = Arena(meta["id"], meta["name"], cx, cy, radius, fly, fly + 110.0, meta["color"])
    return arenas


class Duel:
    """First to `to_win` rounds takes the match."""

    def __init__(self, difficulty="Normal", to_win=2):
        self.difficulty = difficulty
        self.to_win = to_win
        self.round = 1
        self.wins = {"player": 0, "enemy": 0}
        self.winner = None

    def round_over(self, loser):
        """Record a defeat. Returns "next" (another round) or "match" (decided)."""
        if self.winner is not None:
            return "match"
        victor = "enemy" if loser == "player" else "player"
        self.wins[victor] += 1
        if self.wins[victor] >= self.to_win:
            self.winner = victor
            return "match"
        self.round += 1
        return "next"

    def reward(self):
        """Coins for the match. Only a win pays; harder opponents pay more."""
        if self.winner != "player":
            return 0
        return int(round(100 * DIFFICULTY[self.difficulty]["reward"]))

    def scoreboard(self):
        return f"ROUND {self.round}     You {self.wins['player']} - {self.wins['enemy']} Foe"
