"""Engine-free region data and world-feature logic (regions, islands, updrafts, weather choice).

Kept free of Panda3D imports so it is unit-testable and can be shared with a future server."""
import math
import random
from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class Region:
    id: str
    name: str
    element: str
    center: Tuple[float, float]
    scale: float                      # distance multiplier: <1 makes the region claim more land
    entry: Tuple[float, float]        # where fast travel drops you
    lair: Tuple[float, float]         # territory home of enemies and the Warden boss
    fog: Tuple[float, float, float]
    fog_k: float                      # fog density multiplier
    ambient: Tuple[float, float, float]
    sun: Tuple[float, float, float]
    sky_tint: Tuple[float, float, float]
    weather: str                      # none | ash | snow | gust | spores
    enemy_pool: Tuple[str, ...]
    boss: str                         # bird id of the Warden ("" = none)
    music: str                        # audio track key
    blurb: str = ""


REGIONS = {
    "hub": Region("hub", "Whispering Pines", "Normal", (0, 0), 0.7, (0, -150), (260, 240),
                  (0.72, 0.82, 0.92), 1.0, (0.50, 0.55, 0.66), (1.0, 0.93, 0.80), (1.0, 1.0, 1.0),
                  "none", ("storm_hawk",), "", "music", "Skyroost Hub: the crossroads of every kingdom."),
    "fire": Region("fire", "Fire Kingdom", "Fire", (520, 520), 1.0, (330, 330), (470, 470),
                   (0.46, 0.27, 0.20), 1.45, (0.55, 0.38, 0.34), (1.0, 0.70, 0.45), (1.25, 0.72, 0.58),
                   "ash", ("ember_hawk", "ember_hawk", "storm_hawk"), "inferno_warden", "music_fire",
                   "Volcanoes, lava lakes and drifting ash."),
    "ice": Region("ice", "Ice Kingdom", "Ice", (-520, 520), 1.0, (-330, 330), (-470, 470),
                  (0.80, 0.88, 0.96), 1.25, (0.58, 0.64, 0.78), (0.85, 0.92, 1.0), (0.85, 0.95, 1.22),
                  "snow", ("gale_hawk", "gale_hawk", "storm_hawk"), "frost_warden", "music_ice",
                  "Frozen lakes, glacier peaks and falling snow."),
    "wind": Region("wind", "Wind Kingdom", "Wind", (-520, -520), 1.0, (-330, -330), (-470, -470),
                   (0.74, 0.86, 0.95), 0.8, (0.56, 0.62, 0.74), (1.0, 0.97, 0.88), (0.95, 1.0, 1.1),
                   "gust", ("gale_hawk", "storm_hawk"), "gale_warden", "music_wind",
                   "Mesas, floating islands and rising air currents."),
    "grove": Region("grove", "Nature Kingdom", "Nature", (520, -520), 1.0, (330, -330), (470, -470),
                    (0.62, 0.80, 0.66), 1.15, (0.46, 0.60, 0.50), (1.0, 0.95, 0.75), (0.88, 1.08, 0.9),
                    "spores", ("grove_hawk", "grove_hawk", "storm_hawk"), "grove_warden", "music_grove",
                    "Dense jungle, giant trees and drifting spores."),
}
REGION_ORDER = ["hub", "fire", "ice", "wind", "grove"]
BLEND_SHARPNESS = 90.0


def _eff_dist(r, x, y):
    return math.hypot(x - r.center[0], y - r.center[1]) * r.scale


def weights(x, y):
    """Smooth region mix at a point: dict id -> weight, summing to 1."""
    d = {rid: _eff_dist(REGIONS[rid], x, y) for rid in REGION_ORDER}
    dmin = min(d.values())
    w = {rid: math.exp(-(dist - dmin) / BLEND_SHARPNESS) for rid, dist in d.items()}
    total = sum(w.values())
    return {rid: v / total for rid, v in w.items()}


def region_at(x, y):
    return min(REGION_ORDER, key=lambda rid: _eff_dist(REGIONS[rid], x, y))


def blend(w, attr):
    """Weighted average of a tuple attribute (fog colour, sun colour...) over region weights."""
    n = len(getattr(REGIONS["hub"], attr))
    return tuple(sum(w[rid] * getattr(REGIONS[rid], attr)[k] for rid in REGION_ORDER) for k in range(n))


def blend_scalar(w, attr):
    return sum(w[rid] * getattr(REGIONS[rid], attr) for rid in REGION_ORDER)


def weather_for(w):
    """(type, intensity 0..1) for the dominant region's weather."""
    best = max(REGION_ORDER, key=lambda rid: w[rid])
    kind = REGIONS[best].weather
    if kind == "none" or w[best] < 0.4:
        return "none", 0.0
    return kind, min(1.0, (w[best] - 0.4) / 0.3)


def pick_enemy(region_id, rng=None):
    rng = rng or random
    return rng.choice(REGIONS[region_id].enemy_pool)


def travel_destination(region_id):
    """(x, y, heading) for fast travel: the region entry, facing the region's centre."""
    r = REGIONS[region_id]
    x, y = r.entry
    dx, dy = r.center[0] - x, r.center[1] - y
    if abs(dx) + abs(dy) < 1e-6:
        return x, y, 0.0
    return x, y, math.degrees(math.atan2(-dx, dy))


# -- Wind Kingdom features ------------------------------------------------------------
# (x, y, top altitude, radius): floating islands you can fly around, under and land on
ISLANDS = [
    (-430, -380, 190, 46), (-600, -560, 235, 60), (-380, -640, 172, 38),
    (-650, -380, 262, 50), (-520, -470, 312, 34), (-300, -520, 218, 42),
]
ISLAND_THICKNESS = 24.0
# (x, y, radius) of rising air columns
UPDRAFTS = [(-470, -420), (-560, -520), (-400, -560), (-620, -380), (-300, -420)]
UPDRAFT_RADIUS = 40.0
UPDRAFT_TOP = 380.0
UPDRAFT_PEAK = 17.0


def air_current(x, y, z, floor_z=0.0):
    """Upward air speed (units/s) at a point; 0 outside every updraft column."""
    best = 0.0
    for ux, uy in UPDRAFTS:
        d = math.hypot(x - ux, y - uy)
        if d < UPDRAFT_RADIUS:
            fade_top = max(0.0, min(1.0, (UPDRAFT_TOP - z) / 80.0))
            fade_bot = max(0.0, min(1.0, (z - floor_z) / 6.0))
            best = max(best, UPDRAFT_PEAK * math.sqrt(1.0 - d / UPDRAFT_RADIUS) * fade_top * fade_bot)
    return best


def island_surface(x, y, z):
    """Top of an island if (x, y) is over it and z is at or above its top; else None."""
    for ix, iy, top, r in ISLANDS:
        if math.hypot(x - ix, y - iy) < r * 0.95 and z >= top - 2.5:
            return float(top)
    return None


def island_push(pos, radius):
    """Push `pos` (mutated) sideways out of any island body it is inside. True on contact."""
    hit = False
    for ix, iy, top, r in ISLANDS:
        bottom = top - ISLAND_THICKNESS
        if pos.z >= top - 0.8 or pos.z < bottom - radius:
            continue
        dx, dy = pos.x - ix, pos.y - iy
        d = math.hypot(dx, dy)
        lim = r * 0.95 + radius
        if d < lim:
            if d < 1e-4:
                dx, dy, d = 1.0, 0.0, 1.0
            pos.x, pos.y = ix + dx / d * lim, iy + dy / d * lim
            hit = True
    return hit


# -- Fire / Ice terrain features (data for terrain.py and world.py) --------------------
VOLCANOES = [(470, 430, 150, 230), (640, 600, 100, 170), (380, 640, 80, 120)]   # x, y, radius, height
LAVA_RECT = (250, 250, 800, 800)           # xmin, ymin, xmax, ymax of the lava surface plane
ICE_RECT = (-800, 250, -250, 800)          # frozen-lake surface plane

# Extra exploration rewards per region: (name, (x, y), coins)
REGION_LANDMARKS = [
    ("Magma Heart", (560, 480), 60), ("Ash Spire", (380, 620), 50),
    ("Frozen Cascade", (-560, 470), 60), ("Glacier Eye", (-420, 650), 50),
    ("Sky Bridge", (-500, -470), 60), ("Storm Perch", (-640, -600), 50),
    ("Great Canopy", (540, -480), 60), ("Heartwood Spring", (400, -640), 50),
]


# -- Day / night -----------------------------------------------------------------------
DAY_LENGTH = 480.0          # seconds for a full day in Peaceful Exploration
DEFAULT_TIME = 0.58         # late-afternoon golden light for every other mode


def _smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def time_of_day(t):
    """Lighting state for a time of day t in [0, 1): 0 = midnight, 0.25 = sunrise, 0.5 = noon, 0.75 = sunset.
    Returns {sun_dir (unit vector towards the light), day (0 night .. 1 day), warm (dawn/dusk glow 0..1)}.
    At night the 'sun' direction is used as moonlight, so terrain never goes fully black."""
    t %= 1.0
    a = 2 * math.pi * (t - 0.25)
    elev = math.sin(a)
    day = _smooth(-0.20, 0.20, elev)
    warm = math.exp(-(elev / 0.22) ** 2)
    d = [-math.cos(a) * 0.8, -0.35, abs(elev) * 0.85 + 0.12]
    n = math.sqrt(sum(c * c for c in d))
    return {"sun_dir": tuple(c / n for c in d), "day": day, "warm": warm}


def clock_string(t):
    hours = (t % 1.0) * 24.0
    h = int(hours)
    m = int((hours - h) * 60)
    name = "Night"
    if 5 <= h < 8:
        name = "Dawn"
    elif 8 <= h < 17:
        name = "Day"
    elif 17 <= h < 20:
        name = "Dusk"
    return f"{name} {h:02d}:{m:02d}"
