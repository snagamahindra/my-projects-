"""Peaceful Exploration content: spirit wisps, perches and rewards. Pure Python."""
import math
import random

from . import regions as R

WISPS_PER_REGION = 8
WISP_COINS = 5
WISP_SET_BONUS = 50
PERCH_COINS = 40
WISP_PICKUP_RADIUS = 9.0
PERCH_RADIUS = 14.0


def wisp_sites():
    """Deterministic wisp positions: eight per kingdom, scattered around its heart. Altitude is above ground."""
    sites = []
    for rid in R.REGION_ORDER:
        rng = random.Random(sum(map(ord, rid)) * 977)
        cx, cy = R.REGIONS[rid].center
        for k in range(WISPS_PER_REGION):
            a = rng.uniform(0, 2 * math.pi)
            d = rng.uniform(50, 270)
            x = max(-760.0, min(760.0, cx + math.cos(a) * d))
            y = max(-760.0, min(760.0, cy + math.sin(a) * d))
            sites.append({"id": f"{rid}:{k}", "region": rid, "x": x, "y": y, "alt": rng.uniform(30, 90)})
    return sites


def _highest(grid, cx, cy, radius, step=20):
    best = (-1e9, cx, cy)
    x = cx - radius
    while x <= cx + radius:
        y = cy - radius
        while y <= cy + radius:
            if math.hypot(x - cx, y - cy) <= radius and abs(x) < 760 and abs(y) < 760:
                h = grid.height(x, y)
                if h > best[0]:
                    best = (h, x, y)
            y += step
        x += step
    return best


def build_perches(grid):
    """Scenic landing spots, found from the terrain: [(name, x, y)]."""
    out = []
    _, x, y = _highest(grid, 0, 0, 330)
    out.append(("Skyroost Peak", x, y))
    out.append(("Caldera Floor", 470.0, 430.0))
    _, x, y = _highest(grid, *R.REGIONS["ice"].center, 260)
    out.append(("Glacier Summit", x, y))
    _, x, y = _highest(grid, *R.REGIONS["grove"].center, 260)
    out.append(("Canopy Crown", x, y))
    ix, iy, _, _ = R.ISLANDS[4]
    out.append(("Cloud Crown", float(ix), float(iy)))
    ix, iy, _, _ = R.ISLANDS[1]
    out.append(("Gale Terrace", float(ix), float(iy)))
    return out


def region_wisps(rid):
    return {s["id"] for s in wisp_sites() if s["region"] == rid}


def completed_sets(collected):
    """Region ids whose wisps are all collected."""
    got = set(collected)
    return [rid for rid in R.REGION_ORDER if region_wisps(rid) <= got]
