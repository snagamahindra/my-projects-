"""Engine-independent terrain: deterministic noise height field + sampled grid.

Kept free of Panda3D imports so it can be unit-tested and, later, shared with a
dedicated multiplayer server for authoritative collision."""
import math

from . import regions as R

WORLD_SIZE = 1600.0          # square world centred on the origin
CELLS = 160                  # quads per side
CELL = WORLD_SIZE / CELLS
HALF = WORLD_SIZE / 2.0
WATER_LEVEL = 0.0
SEED = 7


def _hash(ix, iy, seed):
    h = (ix * 374761393 + iy * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def _smooth(t):
    return t * t * (3 - 2 * t)


def noise2(x, y, seed=SEED):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = _smooth(x - ix), _smooth(y - iy)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * fx) + ((c + (d - c) * fx) - (a + (b - a) * fx)) * fy


def fbm(x, y, octaves=4, seed=SEED):
    total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
    for i in range(octaves):
        total += noise2(x * freq, y * freq, seed + i * 17) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return total / norm


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def height_at(x, y):
    n = fbm(x * 0.0025, y * 0.0025, 5)
    r = fbm(x * 0.006 + 31.0, y * 0.006 + 7.0, 4, SEED + 3)
    ridge = (1.0 - abs(2.0 * r - 1.0)) ** 2
    h = (n - 0.38) * 90.0 + ridge * 150.0 * smoothstep(0.35, 0.65, n)
    d = math.hypot(x, y)
    valley = smoothstep(60.0, 380.0, d)           # gentle meadow around the start
    meadow = 7.0 + n * 10.0
    h = meadow + (h - meadow) * valley
    # regional character (blended smoothly across borders). Each style returns a new height.
    w = R.weights(x, y)
    base = h
    if w["grove"] > 0.01:                            # lush rolling hills: damp the extremes
        h += w["grove"] * ((base * 0.55 + 10.0) - base)
    if w["fire"] > 0.01:
        h += w["fire"] * (_fire(base, x, y) - base)
    if w["ice"] > 0.01:
        h += w["ice"] * (_ice(base, x, y) - base)
    if w["wind"] > 0.01:
        h += w["wind"] * (_wind(base, x, y) - base)
    edge = max(abs(x), abs(y)) / HALF
    h += smoothstep(0.78, 1.0, edge) * 260.0      # mountain wall keeps players in bounds
    return h


def _fire(h, x, y):
    out = h * 0.45 + 10.0
    for vx, vy, vr, vh in R.VOLCANOES:                # cones with a sunken crater
        dd = math.hypot(x - vx, y - vy)
        if dd < vr:
            k = 1.0 - dd / vr
            out += vh * k ** 1.2 * (0.6 + 0.4 * smoothstep(0.0, 0.2, dd / vr))
    n = fbm(x * 0.012 + 5.0, y * 0.012 - 9.0, 3, SEED + 5)
    lake = smoothstep(0.50, 0.40, n)                  # lava lakes
    return out + (-9.0 - out) * lake


def _ice(h, x, y):
    r = fbm(x * 0.006 + 80.0, y * 0.006 + 20.0, 4, SEED + 9)
    out = h * 0.5 + 14.0 + 70.0 * (1.0 - abs(2.0 * r - 1.0)) ** 2.5
    n = fbm(x * 0.011 - 14.0, y * 0.011 + 33.0, 3, SEED + 6)
    lake = smoothstep(0.48, 0.38, n)                  # frozen lakes
    return out + (-7.0 - out) * lake


def _wind(h, x, y):
    p = smoothstep(0.52, 0.60, fbm(x * 0.007 + 60.0, y * 0.007 + 15.0, 3, SEED + 8))
    return h * 0.4 + 12.0 + 95.0 * p                  # flat-topped mesas


class TerrainGrid:
    """Heights sampled on the render grid; collision uses the same triangles."""

    def __init__(self):
        n = CELLS + 1
        self.n = n
        self.h = [[height_at(-HALF + i * CELL, -HALF + j * CELL) for j in range(n)]
                  for i in range(n)]

    def height(self, x, y):
        fx = (x + HALF) / CELL
        fy = (y + HALF) / CELL
        fx = max(0.0, min(CELLS - 1e-6, fx))
        fy = max(0.0, min(CELLS - 1e-6, fy))
        i, j = int(fx), int(fy)
        u, v = fx - i, fy - j
        h = self.h
        h00, h10, h01, h11 = h[i][j], h[i + 1][j], h[i][j + 1], h[i + 1][j + 1]
        # same diagonal split as the mesh (00-10-11 / 00-11-01)
        if u >= v:
            return h00 + (h10 - h00) * u + (h11 - h10) * v
        return h00 + (h11 - h01) * u + (h01 - h00) * v

    def floor(self, x, y):
        """Lowest flyable surface (water counts as ground for flight)."""
        return max(self.height(x, y), WATER_LEVEL)

    def normal(self, i, j):
        n = self.n
        i0, i1 = max(i - 1, 0), min(i + 1, n - 1)
        j0, j1 = max(j - 1, 0), min(j + 1, n - 1)
        dx = (self.h[i1][j] - self.h[i0][j]) / ((i1 - i0) * CELL)
        dy = (self.h[i][j1] - self.h[i][j0]) / ((j1 - j0) * CELL)
        inv = 1.0 / math.sqrt(dx * dx + dy * dy + 1.0)
        return (-dx * inv, -dy * inv, inv)


def ambient_occlusion(h, i, j, n):
    """Baked ambient-occlusion brightness for grid vertex (i, j): hollows get darker, crests slightly lighter.
    `h` is the height grid, `n` its last index."""
    c = h[i][j]
    total, cnt = 0.0, 0
    for di in (-3, 0, 3):
        for dj in (-3, 0, 3):
            if di or dj:
                total += h[min(max(i + di, 0), n)][min(max(j + dj, 0), n)]
                cnt += 1
    conc = total / cnt - c                       # > 0 in a hollow, < 0 on a crest
    if conc >= 0:
        return max(0.62, 1.0 - 0.014 * conc)
    return min(1.07, 1.0 - 0.0035 * conc)
