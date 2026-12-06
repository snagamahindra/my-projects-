"""Bird Racing rules: tracks, checkpoints, lap counting, standings, AI racers, medals and rewards.

Pure Python (no engine imports) so it is unit-testable and server-friendly."""
import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .birds import DIFFICULTY

CHECKPOINT_RADIUS = 30.0
BOOST_RADIUS = 16.0
COUNTDOWN = 3.0
FINISH_GRACE = 10.0              # seconds the AI get to finish after the player does
MEDALS = ["", "bronze", "silver", "gold"]
MEDAL_COINS = {"": 0, "bronze": 15, "silver": 30, "gold": 60}
PLACE_COINS = {1: 120, 2: 70, 3: 40}


@dataclass(frozen=True)
class Track:
    id: str
    name: str
    region: str
    laps: int
    points: Tuple                 # (x, y, altitude, absolute)  absolute=False: altitude above the surface
    boosts: Tuple                 # same format; optional speed rings
    blurb: str = ""


def _circle(cx, cy, r, n, alt, start_deg=-90.0):
    out = []
    for i in range(n):
        a = math.radians(start_deg + 360.0 * i / n)
        out.append((cx + r * math.cos(a), cy + r * math.sin(a), alt, False))
    return tuple(out)


def _mid(points, i, j, k):
    """Boost ring halfway between two checkpoints."""
    a, b = points[i], points[j]
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, k, False)


_circuit = _circle(0, 0, 240, 8, 55)
_ember = ((400, 300, 65, False), (560, 330, 70, False), (670, 450, 85, False), (700, 600, 80, False),
          (560, 710, 70, False), (400, 700, 70, False), (320, 580, 75, False), (330, 430, 65, False))
_island = ((-430, -380, 212, True), (-470, -420, 292, True), (-520, -470, 334, True), (-600, -560, 256, True),
           (-380, -640, 194, True), (-300, -520, 240, True), (-340, -330, 70, False))

TRACKS = {
    "circuit": Track("circuit", "Skyroost Circuit", "hub", 2, _circuit,
                     tuple(_mid(_circuit, i, (i + 1) % 8, 50) for i in range(0, 8, 2)),
                     "Two laps around the hub meadow. Easy and fast."),
    "islands": Track("islands", "Island Run", "wind", 1, _island,
                     ((-450, -400, 250, True), (-495, -445, 312, True)),
                     "Weave between floating islands and ride the updrafts."),
    "ember": Track("ember", "Ember Ridge", "fire", 2, _ember,
                   tuple(_mid(_ember, i, i + 1, 80) for i in range(0, 7, 3)),
                   "Slalom the volcanoes of the Fire Kingdom."),
}
TRACK_ORDER = ["circuit", "islands", "ember"]


def resolve(points, floor_fn):
    """Turn (x, y, alt, absolute) tuples into (x, y, z) using the terrain."""
    out = []
    for x, y, alt, absolute in points:
        z = alt if absolute else floor_fn(x, y) + alt
        out.append((x, y, max(z, floor_fn(x, y) + 20.0)))
    return out


def start_slots(pts, n):
    """Grid positions behind the first checkpoint, side by side, plus the heading towards it."""
    last, first = pts[-1], pts[0]
    dx, dy = first[0] - last[0], first[1] - last[1]
    d = math.hypot(dx, dy) or 1.0
    ux, uy = dx / d, dy / d
    base = (last[0] + dx * 0.6, last[1] + dy * 0.6, first[2])
    heading = math.degrees(math.atan2(-ux, uy))
    slots = []
    for i in range(n):
        off = (i - (n - 1) / 2) * 16.0
        slots.append((base[0] - uy * off, base[1] + ux * off, base[2]))      # perpendicular spread
    return slots, heading


def track_length(pts, laps):
    n = len(pts)
    loop = sum(math.dist(pts[i], pts[(i + 1) % n]) for i in range(n))
    return loop * laps


def par_times(pts, laps):
    """(gold, silver, bronze) seconds from track length and typical flying speeds."""
    length = track_length(pts, laps)
    return length / 58.0, length / 49.0, length / 41.0


def medal_for(time, pars):
    gold, silver, bronze = pars
    return "gold" if time <= gold else "silver" if time <= silver else "bronze" if time <= bronze else ""


def medal_reward(previous, new):
    """Coins for upgrading a medal: only the difference is paid, so retries cannot be farmed."""
    return max(0, MEDAL_COINS[new] - MEDAL_COINS[previous]) if MEDALS.index(new) > MEDALS.index(previous) else 0


def place_reward(place, difficulty):
    return int(round(PLACE_COINS.get(place, 15) * DIFFICULTY[difficulty]["reward"]))


def format_time(t):
    m, s = divmod(max(0.0, t), 60.0)
    return f"{int(m):d}:{s:04.1f}"


class Racer:
    def __init__(self, name, is_player=False):
        self.name, self.is_player = name, is_player
        self.idx = 0              # next checkpoint within the lap
        self.lap = 0
        self.finished = None      # finish time in seconds
        self.taken = set()        # boost rings used this lap


class Race:
    def __init__(self, track, pts, boosts, names, time_trial=False):
        self.track, self.pts, self.boost_pts = track, pts, boosts
        self.n = len(pts)
        self.time_trial = time_trial
        self.racers: Dict[str, Racer] = {nm: Racer(nm, nm == names[0]) for nm in names}
        self.player = names[0]
        self.state = "countdown"
        self.count = COUNTDOWN
        self.time = 0.0
        self.player_done_at = None
        self.events: List[Tuple] = []

    # -- progress ----------------------------------------------------------------
    def next_point(self, name):
        return self.pts[self.racers[name].idx]

    def progress(self, name, pos):
        r = self.racers[name]
        if r.finished is not None:
            return self.track.laps * self.n + 1000.0 - r.finished * 1e-3
        prev = self.pts[(r.idx - 1) % self.n]
        nxt = self.pts[r.idx]
        seg = max(math.dist(prev, nxt), 1.0)
        frac = 1.0 - min(1.0, math.dist(pos, nxt) / seg)
        return r.lap * self.n + r.idx + frac

    def standings(self, positions):
        return sorted(self.racers, key=lambda nm: -self.progress(nm, positions[nm]))

    def place(self, name, positions):
        return self.standings(positions).index(name) + 1

    # -- simulation --------------------------------------------------------------------
    def update(self, dt, positions):
        """positions: name -> (x, y, z). Fills self.events with ("checkpoint"|"lap"|"finish"|"go", name, ...)."""
        self.events = []
        if self.state == "finished":
            return
        if self.state == "countdown":
            self.count -= dt
            if self.count <= 0:
                self.state = "running"
                self.events.append(("go", self.player))
            return
        self.time += dt
        for nm, r in self.racers.items():
            if r.finished is not None:
                continue
            if math.dist(positions[nm], self.pts[r.idx]) <= CHECKPOINT_RADIUS:
                self.events.append(("checkpoint", nm, r.idx))
                r.idx += 1
                if r.idx >= self.n:
                    r.idx = 0
                    r.lap += 1
                    r.taken.clear()
                    if r.lap >= self.track.laps:
                        r.finished = self.time
                        self.events.append(("finish", nm, self.time))
                    else:
                        self.events.append(("lap", nm, r.lap))
        p = self.racers[self.player]
        if p.finished is not None and self.player_done_at is None:
            self.player_done_at = self.time
        if self.player_done_at is not None:
            all_done = all(r.finished is not None for r in self.racers.values())
            if self.time_trial or all_done or self.time - self.player_done_at >= FINISH_GRACE:
                self.state = "finished"

    def check_boost(self, name, pos):
        """True the first time per lap that `pos` passes through a boost ring."""
        r = self.racers[name]
        for i, b in enumerate(self.boost_pts):
            if i not in r.taken and math.dist(pos, b) <= BOOST_RADIUS:
                r.taken.add(i)
                return True
        return False


class RacerAI:
    """Simple waypoint pilot with the speed and agility of a real bird species."""

    def __init__(self, name, bird, skill, pos, heading, rng):
        self.name, self.bird, self.skill, self.rng = name, bird, skill, rng
        self.x, self.y, self.z = pos
        self.heading, self.pitch = heading, 0.0
        self.speed = 0.0
        self.boost_t = 0.0
        self.boost_wait = rng.uniform(4, 9)

    @property
    def pos(self):
        return (self.x, self.y, self.z)

    def update(self, dt, target, floor_fn, rubber=1.0):
        b = self.bird
        dx, dy, dz = target[0] - self.x, target[1] - self.y, target[2] - self.z
        dist = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        want_h = math.degrees(math.atan2(-dx, dy))
        dh = (want_h - self.heading + 180.0) % 360.0 - 180.0
        rate = b.turn_rate * 0.85
        self.heading = (self.heading + max(-rate * dt, min(rate * dt, dh))) % 360.0
        want_p = math.degrees(math.asin(max(-1.0, min(1.0, dz / dist))))
        want_p = max(-35.0, min(35.0, want_p))
        self.pitch += max(-50 * dt, min(50 * dt, want_p - self.pitch))
        self.boost_wait -= dt
        if self.boost_wait <= 0 and self.boost_t <= 0:
            self.boost_t, self.boost_wait = 1.4, self.rng.uniform(7, 12)
        self.boost_t = max(0.0, self.boost_t - dt)
        top = b.max_speed * self.skill * rubber * (1.22 if self.boost_t > 0 else 0.93)
        top *= 1.0 - 0.35 * min(1.0, abs(dh) / 90.0)                      # slow for sharp turns
        self.speed += (top - self.speed) * min(1.0, 1.6 * dt)
        hr, pr = math.radians(self.heading), math.radians(self.pitch)
        self.x += -math.sin(hr) * math.cos(pr) * self.speed * dt
        self.y += math.cos(hr) * math.cos(pr) * self.speed * dt
        self.z += math.sin(pr) * self.speed * dt
        self.z = max(self.z, floor_fn(self.x, self.y) + 6.0)             # AI never crashes


SKILL = {"Easy": 0.80, "Normal": 0.90, "Hard": 0.97, "Legendary": 1.04}


def rubber_band(ai_progress, player_progress):
    """Mild catch-up: AI ease off when far ahead and push when behind (max +-5%)."""
    gap = max(-1.5, min(1.5, player_progress - ai_progress))
    return 1.0 + 0.033 * gap
