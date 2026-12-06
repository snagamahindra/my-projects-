"""World: terrain mesh, forest, water, clouds, sky, lighting and collision queries."""
import math
import random

from panda3d.core import (AmbientLight, CardMaker, DirectionalLight, Fog, NodePath,
                          TransparencyAttrib, Vec3)

from . import regions as R
from . import terrain as T
from .birds import ELEMENT_COLORS
from .models import (MeshBuilder, make_arena_ring, make_cloud, make_pine, make_round_tree,
                     make_sky_dome, make_stars, make_sun, mix, shade)

CHUNK = 20                               # quads per terrain chunk side
FOG_COLOR = (0.72, 0.82, 0.92, 1)
SUN_DIR = Vec3(-0.45, -0.55, 0.70)       # towards the sun


def _terrain_color(h, nz, rng_val):
    grass = mix((0.20, 0.45, 0.14, 1), (0.30, 0.55, 0.18, 1), rng_val)
    dark = (0.12, 0.30, 0.12, 1)
    rock = (0.42, 0.40, 0.38, 1)
    sand = (0.78, 0.72, 0.52, 1)
    snow = (0.95, 0.96, 0.98, 1)
    if h < 1.6:
        c = sand if h > -3 else (0.45, 0.42, 0.34, 1)
    elif h < 8:
        c = mix(sand, grass, (h - 1.6) / 4.0)
    elif h < 75:
        c = mix(grass, dark, (h - 8) / 70.0)
    elif h < 125:
        c = mix(dark, rock, (h - 75) / 40.0)
    else:
        c = mix(rock, snow, (h - 125) / 30.0)
    steep = max(0.0, min(1.0, (0.86 - nz) * 6.0))
    c = mix(c, rock, steep)
    return c


PALETTES = {
    "fire": dict(shore=(0.16, 0.10, 0.08), low=(0.12, 0.10, 0.10), mid=(0.24, 0.15, 0.10), high=(0.34, 0.26, 0.20),
                 rock=(0.14, 0.13, 0.15), peak=(0.22, 0.20, 0.22), glow=(0.60, 0.13, 0.03)),
    "ice": dict(shore=(0.70, 0.82, 0.94), low=(0.86, 0.92, 0.98), mid=(0.93, 0.96, 1.0), high=(0.97, 0.98, 1.0),
                rock=(0.52, 0.60, 0.72), peak=(1.0, 1.0, 1.0)),
    "wind": dict(shore=(0.78, 0.72, 0.55), low=(0.46, 0.62, 0.30), mid=(0.62, 0.68, 0.44), high=(0.78, 0.72, 0.58),
                 rock=(0.62, 0.52, 0.42), peak=(0.90, 0.88, 0.82)),
    "grove": dict(shore=(0.55, 0.50, 0.35), low=(0.10, 0.42, 0.12), mid=(0.10, 0.32, 0.10), high=(0.20, 0.30, 0.14),
                  rock=(0.35, 0.32, 0.28), peak=(0.50, 0.50, 0.45)),
}


def _generic_color(p, h, nz, rv):
    def col(k):
        return (*p[k], 1.0)
    if h < 1.6:
        c = col("shore")
    elif h < 10:
        c = mix(col("shore"), col("low"), (h - 1.6) / 8.4)
    elif h < 70:
        c = mix(col("low"), col("mid"), (h - 10) / 60.0)
    elif h < 130:
        c = mix(col("mid"), col("high"), (h - 70) / 60.0)
    else:
        c = mix(col("high"), col("peak"), (h - 130) / 60.0)
    if "glow" in p and h < 7:                                  # scorched ground near lava
        c = mix((*p["glow"], 1.0), c, max(0.0, h) / 7.0)
    steep = max(0.0, min(1.0, (0.86 - nz) * 6.0))
    c = mix(c, col("rock"), steep)
    k = 0.92 + 0.16 * rv
    return (c[0] * k, c[1] * k, c[2] * k, 1.0)


def region_color(wts, h, nz, rv):
    """Terrain colour at a vertex: palettes of the nearby regions blended by weight."""
    out = [0.0, 0.0, 0.0]
    for rid, wt in wts.items():
        if wt < 0.02:
            continue
        c = _terrain_color(h, nz, rv) if rid == "hub" else _generic_color(PALETTES[rid], h, nz, rv)
        out[0] += wt * c[0]
        out[1] += wt * c[1]
        out[2] += wt * c[2]
    tot = sum(wt for wt in wts.values() if wt >= 0.02)
    return (out[0] / tot, out[1] / tot, out[2] / tot, 1.0)


# forest character per region: attempt threshold, max altitude, tree colour scale, size multiplier
FOREST = {
    "hub": (0.46, 78, (1, 1, 1, 1), 1.0), "fire": (0.68, 60, (0.30, 0.26, 0.24, 1), 0.9),
    "ice": (0.50, 110, (1.45, 1.55, 1.75, 1), 1.0), "wind": (0.74, 70, (1.1, 1.1, 0.95, 1), 0.9),
    "grove": (0.34, 130, (0.75, 1.25, 0.70, 1), 1.55),
}


class World:
    def __init__(self, app):
        self.app = app
        self.grid = T.TerrainGrid()
        self.root = app.render.attachNewNode("world")
        self.trees = {}                    # spatial hash for collision
        self._lights()
        self._terrain()
        self._water()
        self._forest()
        self._islands()
        self._updrafts()
        self._beacons()
        self._clouds()
        self._sky()
        fog = Fog("fog")
        fog.setColor(*FOG_COLOR[:3])              # Fog colours are RGB (no alpha)
        fog.setExpDensity(0.0007)
        app.render.setFog(fog)
        self.fog = fog
        self.fog_base = 0.0007
        self.t = 0.0
        self.shadow_level = "Off"
        self._focus = Vec3(0, 0, 0)
        app.setBackgroundColor(*FOG_COLOR)

    # -- lighting ---------------------------------------------------------
    def _lights(self):
        amb = AmbientLight("amb")
        amb.setColor((0.50, 0.55, 0.66, 1))
        self.amb = amb
        self.app.render.setLight(self.app.render.attachNewNode(amb))
        sun = DirectionalLight("sun")
        self.sun_light = sun
        sun.setColor((1.0, 0.93, 0.80, 1))
        sn = self.app.render.attachNewNode(sun)
        self.sun_np = sn
        sn.lookAt(-SUN_DIR)                     # light travels away from the sun
        self.app.render.setLight(sn)

    # -- terrain ----------------------------------------------------------
    def _terrain(self):
        g = self.grid
        rnd = random.Random(3)
        node = self.root.attachNewNode("terrain")
        n_chunks = T.CELLS // CHUNK
        for ci in range(n_chunks):
            for cj in range(n_chunks):
                mb = MeshBuilder()
                idx = {}
                for i in range(ci * CHUNK, (ci + 1) * CHUNK + 1):
                    for j in range(cj * CHUNK, (cj + 1) * CHUNK + 1):
                        x, y, h = -T.HALF + i * T.CELL, -T.HALF + j * T.CELL, g.h[i][j]
                        nrm = g.normal(i, j)
                        col = region_color(R.weights(x, y), h, nrm[2], rnd.random())
                        ao = T.ambient_occlusion(g.h, i, j, T.CELLS)            # baked shading in hollows and on crests
                        col = (col[0] * ao, col[1] * ao, col[2] * ao, col[3])
                        idx[(i, j)] = mb.v((x, y, h), nrm, col)
                for i in range(ci * CHUNK, (ci + 1) * CHUNK):
                    for j in range(cj * CHUNK, (cj + 1) * CHUNK):
                        a, b = idx[(i, j)], idx[(i + 1, j)]
                        c, d = idx[(i + 1, j + 1)], idx[(i, j + 1)]
                        mb.tri_idx(a, b, c)
                        mb.tri_idx(a, c, d)
                np_ = mb.build(f"chunk_{ci}_{cj}")
                np_.setTwoSided(False)
                np_.reparentTo(node)

    def _water(self):
        cm = CardMaker("water")
        s = T.HALF * 1.6
        cm.setFrame(-s, s, -s, s)
        w = self.root.attachNewNode(cm.generate())
        w.setP(-90)
        w.setZ(T.WATER_LEVEL)
        w.setColor(0.10, 0.36, 0.55, 0.78)
        w.setTransparency(TransparencyAttrib.MAlpha)
        w.setTwoSided(True)
        self.water_plane = w
        for name, rect, z, color in (("lava", R.LAVA_RECT, 0.7, (1.0, 0.36, 0.06, 1)),
                                     ("ice", R.ICE_RECT, 0.4, (0.80, 0.93, 1.0, 1))):
            c = CardMaker(name)
            c.setFrame(rect[0], rect[2], rect[1], rect[3])
            n = self.root.attachNewNode(c.generate())
            n.setP(-90)
            n.setZ(z)
            n.setColor(*color)
            n.setLightOff()
            n.setTwoSided(True)
            setattr(self, name + "_plane", n)

    # -- forest -----------------------------------------------------------
    def _forest(self):
        rng = random.Random(11)
        protos = [make_pine(rng, 1.0, 1.0), make_pine(rng, 1.35, 0.9), make_pine(rng, 0.8, 1.15),
                  make_round_tree(rng, 1.0), make_round_tree(rng, 1.2)]
        chunks = {}
        placed = 0
        for _ in range(16000):
            x = rng.uniform(-T.HALF * 0.95, T.HALF * 0.95)
            y = rng.uniform(-T.HALF * 0.95, T.HALF * 0.95)
            h = self.grid.height(x, y)
            rid = R.region_at(x, y)
            thr, hmax, tint, size = FOREST[rid]
            if not (2.5 < h < hmax):
                continue
            if T.fbm(x * 0.006 + 90, y * 0.006 - 40, 3) < thr:
                continue
            slope = abs(self.grid.height(x + 6, y) - h) + abs(self.grid.height(x, y + 6) - h)
            if slope > 7.5:
                continue
            if math.hypot(x, y) < 40:                    # keep the spawn meadow open
                continue
            kind = rng.randrange(len(protos)) if h < 45 else rng.randrange(3)
            sc = rng.uniform(0.8, 1.7) * size
            key = (int((x + T.HALF) // 160), int((y + T.HALF) // 160))
            parent = chunks.get(key)
            if parent is None:
                parent = self.root.attachNewNode(f"trees_{key}")
                chunks[key] = parent
            t = protos[kind].copyTo(parent)
            t.setPos(x, y, h - 0.3)
            t.setScale(sc)
            if tint != (1, 1, 1, 1):
                t.setColorScale(*tint)
            t.setH(rng.uniform(0, 360))
            cell = (int(x // 30), int(y // 30))
            self.trees.setdefault(cell, []).append((x, y, h, 2.3 * sc, 12.0 * sc))
            placed += 1
        for p in chunks.values():
            p.flattenStrong()
        self.tree_count = placed

    def resolve_tree_collision(self, pos, radius):
        """Push `pos` out of any tree it overlaps. Returns True on contact."""
        hit = False
        cx, cy = int(pos.x // 30), int(pos.y // 30)
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                for (tx, ty, tz, tr, th) in self.trees.get((cx + ox, cy + oy), ()):
                    if pos.z > tz + th + radius or pos.z < tz - radius:
                        continue
                    dx, dy = pos.x - tx, pos.y - ty
                    d = math.hypot(dx, dy)
                    lim = tr + radius
                    if d < lim:
                        if d < 1e-4:
                            dx, dy, d = 1.0, 0.0, 1.0
                        pos.x = tx + dx / d * lim
                        pos.y = ty + dy / d * lim
                        hit = True
        if R.island_push(pos, radius):
            hit = True
        return hit

    # -- Wind Kingdom: floating islands and air currents ---------------------
    def _islands(self):
        rng = random.Random(33)
        node = self.root.attachNewNode("islands")
        tree = make_round_tree(rng, 1.0)
        for ix, iy, top, r in R.ISLANDS:
            mb = MeshBuilder()
            grass = (0.30, 0.58, 0.24, 1)
            mb.ellipsoid((0, 0, 0), (r * 0.97, r * 0.97, 3.0), grass, belly=shade(grass, 0.7), seg=18, rings=5)
            mb.cone((0, 0, -1.0), (0, 0, -(R.ISLAND_THICKNESS - 3.0)), r * 0.93, (0.46, 0.40, 0.34, 1), 16)
            isl = mb.build("island")
            isl.reparentTo(node)
            isl.setPos(ix, iy, top - 3.0)
            for _ in range(max(2, int(r / 14))):
                a, d = rng.uniform(0, 6.28), rng.uniform(0.15, 0.7) * r
                t = tree.copyTo(node)
                t.setPos(ix + math.cos(a) * d, iy + math.sin(a) * d, top - 0.5)
                t.setScale(rng.uniform(0.7, 1.2))
                t.setColorScale(0.8, 1.2, 0.75, 1)

    def _updrafts(self):
        node = self.root.attachNewNode("updrafts")
        self.updraft_nodes = []
        for ux, uy in R.UPDRAFTS:
            col = make_arena_ring(R.UPDRAFT_RADIUS * 0.85, 300, (0.85, 0.95, 1.0, 1))
            col.reparentTo(node)
            col.setPos(ux, uy, self.floor(ux, uy) + 0.45 * 300)
            self.updraft_nodes.append(col)

    def _beacons(self):
        """Tall coloured light columns mark each kingdom's heart, visible from the hub."""
        node = self.root.attachNewNode("beacons")
        for rid in R.REGION_ORDER:
            reg = R.REGIONS[rid]
            c = ELEMENT_COLORS.get(reg.element, (1, 0.9, 0.5, 1)) if rid != "hub" else (1.0, 0.9, 0.5, 1)
            b = make_arena_ring(5.0, 650, c)
            b.reparentTo(node)
            b.setPos(reg.center[0], reg.center[1], self.floor(*reg.center) + 0.45 * 650)

    # -- sky --------------------------------------------------------------
    def _clouds(self):
        rng = random.Random(21)
        node = self.root.attachNewNode("clouds")
        for _ in range(38):
            c = make_cloud(rng)
            c.reparentTo(node)
            c.setPos(rng.uniform(-900, 900), rng.uniform(-900, 900), rng.uniform(230, 340))
            c.setH(rng.uniform(0, 360))
        node.setLightOff()
        node.setColorScale(1, 1, 1, 1)
        node.flattenStrong()

    def _sky(self):
        self.sky = make_sky_dome()
        self.sky.reparentTo(self.app.render)
        self.sun = make_sun()
        self.sun.reparentTo(self.sky)
        self.stars = make_stars()
        self.stars.reparentTo(self.sky)
        self.stars.hide()
        d = Vec3(SUN_DIR)
        d.normalize()
        self.sun.setPos(d * 90)
        self.sun.setScale(5)
        self.sky.setCompass()

    def update(self, cam_pos, dt=0.016):
        self.sky.setPos(cam_pos)
        self._focus = Vec3(cam_pos)
        self.t += dt
        k = 0.92 + 0.08 * math.sin(self.t * 2.3)                  # lava shimmer
        self.lava_plane.setColor(1.0 * k, 0.36 * k, 0.06, 1)
        s = 0.5 + 0.5 * math.sin(self.t * 0.8)                    # slow water shimmer
        self.water_plane.setColor(0.10 + 0.03 * s, 0.32 + 0.04 * s, 0.50 + 0.05 * s, 0.78)

    def set_render_distance(self, dist):
        self.app.camLens.setNearFar(0.8, float(dist))
        self.fog_base = 2.4 / float(dist)
        self.fog.setExpDensity(self.fog_base)

    SHADOWS = {"Low": (1024, 260.0), "High": (2048, 380.0)}

    def set_shadows(self, level):
        """Sun shadows: Off | Low | High. The shadow box follows the camera. Uses Panda's automatic shader
        generator while on (so it costs more GPU time)."""
        self.shadow_level = level
        try:
            if level == "Off":
                self.sun_light.setShadowCaster(False)
                if getattr(self, "_auto_shader", False):
                    self.app.render.clearShader()
                    self._auto_shader = False
                return True
            size, film = self.SHADOWS[level]
            self.sun_light.setShadowCaster(True, size, size)
            lens = self.sun_light.getLens()
            lens.setFilmSize(film, film)
            lens.setNearFar(20.0, 600.0)
            if not getattr(self, "_auto_shader", False):
                self.app.render.setShaderAuto()
                self._auto_shader = True
            return True
        except Exception as exc:                  # never let a graphics option stop the game
            print("[shadows] unavailable:", exc)
            self.shadow_level = "Off"
            return False

    def update_atmosphere(self, wts, tod=None):
        """Blend fog, light and sky tint across region borders and the time of day.
        Called every frame with the player's region weights; tod is a time of day in [0, 1)."""
        t = R.time_of_day(R.DEFAULT_TIME if tod is None else tod)
        day, warm = t["day"], t["warm"]

        def lit(night, dayc):
            return [n + (d - n) * day for n, d in zip(night, dayc)]

        fog = lit((0.03, 0.05, 0.11), R.blend(wts, "fog"))
        amb = lit((0.09, 0.12, 0.24), R.blend(wts, "ambient"))
        sun = lit((0.22, 0.28, 0.48), R.blend(wts, "sun"))
        tint = lit((0.10, 0.12, 0.28), R.blend(wts, "sky_tint"))
        if warm > 0.02:                                   # orange glow at dawn and dusk
            sun = [sun[0] * (1 + 0.35 * warm), sun[1] * (1 - 0.12 * warm), sun[2] * (1 - 0.35 * warm)]
            fog = [fog[0] * (1 + 0.25 * warm), fog[1] * (1 - 0.05 * warm), fog[2] * (1 - 0.2 * warm)]
            tint = [tint[0] * (1 + 0.2 * warm), tint[1], tint[2] * (1 - 0.15 * warm)]
        self.fog.setColor(*fog)                   # RGB only
        self.fog.setExpDensity(self.fog_base * R.blend_scalar(wts, "fog_k"))
        self.app.setBackgroundColor(*fog, 1)
        self.amb.setColor((*amb, 1))
        self.sun_light.setColor((*sun, 1))
        self.sky.setColorScale(*tint, 1)
        night = 1.0 - day
        star_a = max(0.0, min(1.0, night * 1.5 - 0.2))
        if star_a > 0.02:                                   # stars fade in after dusk
            self.stars.setColorScale(2.6, 2.6, 3.0, star_a)
            self.stars.show()
        else:
            self.stars.hide()
        if night > 0.5:                                     # the sun disc becomes the moon
            self.sun.setColor(0.85, 0.9, 1.0, 1)
            self.sun.setColorScale(2.6, 2.6, 2.8, 1)
            self.sun.setScale(3.4)
        else:
            self.sun.clearColor()
            self.sun.clearColorScale()
            self.sun.setScale(5)
        d = Vec3(*t["sun_dir"])
        self.sun_np.setPos(self._focus + d * 250)       # a directional light's position only matters for shadows
        self.sun_np.lookAt(self._focus)
        self.sun.setPos(d * 90)

    # -- queries ----------------------------------------------------------
    def ground(self, x, y):
        return self.grid.height(x, y)

    def floor(self, x, y):
        return self.grid.floor(x, y)

    def surface(self, x, y, z):
        """Highest surface a body at height z can stand on: terrain/water or a floating island top."""
        top = R.island_surface(x, y, z)
        f = self.grid.floor(x, y)
        return f if top is None else max(f, top)

    def air_current(self, x, y, z):
        return R.air_current(x, y, z, self.grid.floor(x, y))
