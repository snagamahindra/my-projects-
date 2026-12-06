"""Procedural 3D geometry: mesh builder, primitives, bird models, props.

Every model in the slice is generated in code (no external assets), so the
project runs from a clean checkout. The BirdModel API is what an artist-made
Blender/glTF model would also need to implement later."""
import math
import random

from panda3d.core import (Geom, GeomNode, GeomPoints, GeomTriangles, GeomVertexData,
                          GeomVertexFormat, GeomVertexWriter, NodePath, Vec3)


def lerp(a, b, t):
    return a + (b - a) * t


def flap_wave(phase):
    """Wing stroke in -1..1 for a flap phase in radians. Asymmetric like a real wingbeat: the downstroke (power
    stroke) is faster than the recovery upstroke."""
    return math.sin(phase - 0.4 * math.sin(phase))


def spring_step(x, v, target, k, c, dt):
    """One semi-implicit step of an under-damped spring (k stiffness, c damping): lively secondary motion."""
    v += (k * (target - x) - c * v) * dt
    return x + v * dt, v


def smooth_damp(x, target, v, omega, dt):
    """Critically damped smoothing (no overshoot): returns (new_x, new_velocity)."""
    f = omega * dt
    e = 1.0 / (1.0 + f + 0.48 * f * f + 0.235 * f * f * f)
    change = x - target
    temp = (v + omega * change) * dt
    v = (v - omega * temp) * e
    return target + (change + temp) * e, v


class AnimState:
    """What a bird is doing, as numbers: the animator turns this into joint angles."""
    __slots__ = ("flap", "turn", "climb", "dive", "landed", "leg_down", "flare", "boost", "crouch", "roll", "pitch")

    def __init__(self, flap=0.0, turn=0.0, climb=0.0, dive=0.0, landed=0.0, leg_down=0.0, flare=0.0, boost=0.0,
                 crouch=0.0, roll=0.0, pitch=0.0):
        self.flap, self.turn, self.climb, self.dive, self.landed = flap, turn, climb, dive, landed
        self.leg_down, self.flare, self.boost, self.crouch, self.roll, self.pitch = leg_down, flare, boost, crouch, roll, pitch


def mix(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(lerp(c1[i], c2[i], t) for i in range(4))


def shade(c, f):
    return (min(1, c[0] * f), min(1, c[1] * f), min(1, c[2] * f), c[3])


class MeshBuilder:
    """Indexed triangle mesh with per-vertex normal + colour."""

    def __init__(self):
        self.p, self.n, self.c, self.t = [], [], [], []
        self.head_ranges = []          # (first, last) triangle ranges that belong to the head
        self._hs = None

    def begin_head(self):
        """Everything added until end_head() becomes the head (a separate, animatable piece)."""
        if self._hs is None:
            self._hs = len(self.t)

    def end_head(self):
        if self._hs is not None:
            self.head_ranges.append((self._hs, len(self.t)))
            self._hs = None

    def v(self, pos, nrm, col):
        self.p.append(pos)
        self.n.append(nrm)
        self.c.append(col)
        return len(self.p) - 1

    def tri_idx(self, a, b, c):
        self.t.append((a, b, c))

    def tri(self, a, b, c, col):
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        ln = math.sqrt(nx * nx + ny * ny + nz * nz)
        if ln < 1e-9:
            return
        nrm = (nx / ln, ny / ln, nz / ln)
        self.tri_idx(self.v(a, nrm, col), self.v(b, nrm, col), self.v(c, nrm, col))

    def quad(self, a, b, c, d, col):
        self.tri(a, b, c, col)
        self.tri(a, c, d, col)

    def ellipsoid(self, center, radii, col, belly=None, seg=12, rings=8):
        cx, cy, cz = center
        rx, ry, rz = radii
        grid = []
        for i in range(rings + 1):
            phi = math.pi * i / rings            # 0 top .. pi bottom
            row = []
            for j in range(seg):
                th = 2 * math.pi * j / seg
                nx = math.sin(phi) * math.cos(th)
                ny = math.sin(phi) * math.sin(th)
                nz = math.cos(phi)
                colr = col if belly is None else mix(col, belly, (-nz) * 1.6 + 0.15)
                nrm = (nx / rx, ny / ry, nz / rz)
                ln = math.sqrt(sum(q * q for q in nrm)) or 1.0
                row.append(self.v((cx + nx * rx, cy + ny * ry, cz + nz * rz),
                                  (nrm[0] / ln, nrm[1] / ln, nrm[2] / ln), colr))
            grid.append(row)
        for i in range(rings):
            for j in range(seg):
                j2 = (j + 1) % seg
                a, b = grid[i][j], grid[i][j2]
                c, d = grid[i + 1][j2], grid[i + 1][j]
                self.tri_idx(a, d, c)
                self.tri_idx(a, c, b)

    @staticmethod
    def _basis(axis):
        ax = Vec3(*axis)
        ax.normalize()
        ref = Vec3(0, 0, 1) if abs(ax.z) < 0.9 else Vec3(1, 0, 0)
        u = ax.cross(ref)
        u.normalize()
        w = ax.cross(u)
        return ax, u, w

    def frustum(self, p0, p1, r0, r1, col, seg=8, col1=None):
        axis = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        ax, u, w = self._basis(axis)
        col1 = col1 or col
        ring0, ring1 = [], []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            d = u * math.cos(a) + w * math.sin(a)
            nrm = (d.x, d.y, d.z)
            ring0.append(self.v((p0[0] + d.x * r0, p0[1] + d.y * r0, p0[2] + d.z * r0), nrm, col))
            ring1.append(self.v((p1[0] + d.x * r1, p1[1] + d.y * r1, p1[2] + d.z * r1), nrm, col1))
        for j in range(seg):
            j2 = (j + 1) % seg
            self.tri_idx(ring0[j], ring1[j], ring1[j2])
            self.tri_idx(ring0[j], ring1[j2], ring0[j2])

    def cone(self, base, tip, radius, col, seg=8, col_tip=None):
        self.frustum(base, tip, radius, 0.001, col, seg, col_tip)

    def _build_from(self, tris, name):
        """Build a node from a subset of triangles, compacting the vertices they use."""
        remap, P, N, C = {}, [], [], []
        out = []
        for tri in tris:
            row = []
            for i in tri:
                if i not in remap:
                    remap[i] = len(P)
                    P.append(self.p[i]); N.append(self.n[i]); C.append(self.c[i])
                row.append(remap[i])
            out.append(tuple(row))
        vdata = GeomVertexData(name, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
        vdata.setNumRows(len(P))
        vw = GeomVertexWriter(vdata, "vertex")
        nw = GeomVertexWriter(vdata, "normal")
        cw = GeomVertexWriter(vdata, "color")
        for p, n, c in zip(P, N, C):
            vw.addData3(p[0], p[1], p[2])
            nw.addData3(n[0], n[1], n[2])
            cw.addData4(c[0], c[1], c[2], c[3])
        prim = GeomTriangles(Geom.UHStatic)
        for a, b, c in out:
            prim.addVertices(a, b, c)
        prim.closePrimitive()
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        node = GeomNode(name)
        node.addGeom(geom)
        np_ = NodePath(node)
        np_.setTwoSided(True)
        return np_

    def build(self, name="mesh"):
        return self._build_from(self.t, name)

    def build_split(self, name="body"):
        """(body, head) nodes. The head holds the triangles tagged with begin_head()/end_head()."""
        head = set()
        for a, b in self.head_ranges:
            head.update(range(a, b))
        body_t = [t for i, t in enumerate(self.t) if i not in head]
        head_t = [t for i, t in enumerate(self.t) if i in head]
        return self._build_from(body_t, name), self._build_from(head_t, name + "_head")


def _wing_inner(mb, pal, span, chord):
    """Arm section: shoulder at origin, extends +X (right-wing convention)."""
    edge, wing = pal["wing_edge"], pal["wing"]
    n = 4
    for i in range(n):
        x0, x1 = span * i / n, span * (i + 1) / n
        c0 = chord * (1.0 - 0.18 * i / n)
        c1 = chord * (1.0 - 0.18 * (i + 1) / n)
        lead0, lead1 = 0.12 - 0.02 * i, 0.12 - 0.02 * (i + 1)
        col = mix(wing, edge, 0.25 + 0.15 * (i % 2))
        mb.quad((x0, lead0, 0), (x1, lead1, 0), (x1, lead1 - c1, -0.02), (x0, lead0 - c0, -0.02), col)
    # leading-edge band
    mb.quad((0, 0.14, 0.02), (span, 0.10, 0.02), (span, 0.02, 0.0), (0, 0.04, 0.0), shade(wing, 1.25))


def _wing_outer(mb, pal, span, chord, fingers=6):
    """Hand section: wrist at origin, primary feathers fan outward."""
    wing, tip, edge = pal["wing"], pal["wingtip"], pal["wing_edge"]
    for i in range(fingers):
        t = i / (fingers - 1)
        ang = math.radians(lerp(-8, -62, t))             # fan toward trailing edge
        ln = span * lerp(1.0, 0.62, t * t)
        dx, dy = math.cos(ang), math.sin(ang)
        w = chord * 0.17
        base_l = (0.0, 0.10 - 0.05 * t, 0.0)
        base_t = (0.0 + 0.06, base_l[1] - w * 1.9, -0.01)
        tip_p = (dx * ln, dy * ln + 0.05, -0.02 - 0.03 * t)
        col = mix(wing, tip, 0.35 + 0.65 * t)
        if i % 2:
            col = mix(col, edge, 0.2)
        mb.tri(base_l, tip_p, base_t, col)
        mb.tri(base_l, (dx * ln * 0.55, dy * ln * 0.55 + 0.11, 0.0), tip_p, shade(col, 1.1))



def _wing_fingers(pal, span, chord, fingers=6):
    """Hand section as separate primary feathers: (builder, pivot_position, t) per finger."""
    wing, tip, edge = pal["wing"], pal["wingtip"], pal["wing_edge"]
    out = []
    for i in range(fingers):
        t = i / (fingers - 1) if fingers > 1 else 0.0
        mb = MeshBuilder()
        ang = math.radians(lerp(-8, -62, t))
        ln = span * lerp(1.0, 0.62, t * t)
        dx, dy = math.cos(ang), math.sin(ang)
        w = chord * 0.17
        base_l = (0.0, 0.10 - 0.05 * t, 0.0)
        base_t = (0.06, base_l[1] - w * 1.9, -0.01)
        tip_p = (dx * ln, dy * ln + 0.05, -0.02 - 0.03 * t)
        col = mix(wing, tip, 0.35 + 0.65 * t)
        if i % 2:
            col = mix(col, edge, 0.2)
        mb.tri(base_l, tip_p, base_t, col)
        mb.tri(base_l, (dx * ln * 0.55, dy * ln * 0.55 + 0.11, 0.0), tip_p, shade(col, 1.1))
        out.append((mb, base_l, t))
    return out


# -- Data-driven species silhouettes -----------------------------------------------------------------
# body (rx, ry, rz), head (rx, ry, rz), head_y/head_z, beak (length, radius, hooked), neck (length, thickness),
# crest [(sideways, length, lean)], tail (kind, feathers, length, spread degrees, half width),
# wing (chord, fingers), legs (length scale), low (faceted low-poly look), extras (named decorations).
STYLE_SPECS = {
    "falcon": dict(body=(0.19, 0.82, 0.18), head=(0.13, 0.17, 0.13), head_y=0.88, head_z=0.07, beak=(0.15, 0.05, True),
                   tail=("fork", 5, 0.8, 9, 0.055), wing=(0.40, 7), legs=0.9),
    "sleek": dict(body=(0.2, 0.9, 0.19), head=(0.12, 0.2, 0.12), head_y=0.95, head_z=0.07, beak=(0.2, 0.045, True),
                  tail=("fork", 5, 0.95, 8, 0.055), wing=(0.46, 7), legs=0.9),
    "raven": dict(body=(0.3, 0.8, 0.28), head=(0.2, 0.24, 0.19), head_y=0.88, head_z=0.1, beak=(0.28, 0.09, False),
                  tail=("wedge", 7, 0.95, 7, 0.075), wing=(0.62, 8), legs=1.0, eye=0.035),
    "dove": dict(body=(0.31, 0.7, 0.3), head=(0.14, 0.16, 0.14), head_y=0.75, head_z=0.15, beak=(0.08, 0.03, False),
                 tail=("fan", 7, 0.8, 8, 0.08), wing=(0.8, 6), legs=0.8, neck=(0.2, 0.12)),
    "celestial": dict(body=(0.26, 0.82, 0.25), head=(0.15, 0.19, 0.15), head_y=0.86, head_z=0.12, beak=(0.14, 0.05, False),
                      tail=("streamer", 7, 1.1, 9, 0.06), wing=(0.7, 8), legs=0.8, neck=(0.22, 0.11),
                      extras=("halo",), crest=((0.0, 0.3, 0.2),)),
    "crane": dict(body=(0.2, 0.75, 0.2), head=(0.1, 0.16, 0.1), head_y=1.35, head_z=0.28, beak=(0.34, 0.04, False),
                  tail=("fan", 5, 0.6, 8, 0.06), wing=(0.7, 7), legs=2.6, neck=(0.62, 0.075)),
    "peacock": dict(body=(0.24, 0.7, 0.23), head=(0.1, 0.13, 0.1), head_y=0.88, head_z=0.18, beak=(0.1, 0.04, False),
                    tail=("peacock", 11, 2.3, 7, 0.13), wing=(0.7, 7), legs=1.3, neck=(0.3, 0.09),
                    crest=((-0.06, 0.28, 0.1), (0.0, 0.34, 0.1), (0.06, 0.28, 0.1))),
    "parrot": dict(body=(0.26, 0.68, 0.25), head=(0.19, 0.2, 0.19), head_y=0.74, head_z=0.12, beak=(0.16, 0.085, True),
                   tail=("wedge", 3, 1.5, 6, 0.1), wing=(0.6, 6), legs=0.8, eye=0.045),
    "hummingbird": dict(body=(0.14, 0.45, 0.14), head=(0.1, 0.11, 0.1), head_y=0.5, head_z=0.06, beak=(0.62, 0.018, False),
                        tail=("fork", 3, 0.38, 14, 0.05), wing=(0.3, 5), legs=0.4, eye=0.03),
    "kingfisher": dict(body=(0.22, 0.6, 0.22), head=(0.2, 0.22, 0.19), head_y=0.66, head_z=0.1, beak=(0.46, 0.065, False),
                       tail=("fan", 5, 0.4, 7, 0.07), wing=(0.55, 6), legs=0.5, crest=((0.0, 0.2, 0.3),)),
    "garuda": dict(body=(0.34, 0.95, 0.31), head=(0.2, 0.24, 0.2), head_y=1.0, head_z=0.14, beak=(0.26, 0.085, True),
                   tail=("streamer", 9, 1.4, 8, 0.1), wing=(0.74, 9), legs=1.3, neck=(0.2, 0.15), extras=("halo",),
                   crest=((-0.08, 0.34, 0.2), (0.0, 0.46, 0.2), (0.08, 0.34, 0.2))),
    "spiral": dict(body=(0.24, 0.78, 0.24), head=(0.15, 0.18, 0.15), head_y=0.84, head_z=0.1, beak=(0.15, 0.05, True),
                   tail=("spiral", 6, 1.0, 12, 0.07), wing=(0.5, 8), legs=0.9, extras=("ring",)),
    "stone": dict(body=(0.42, 0.9, 0.38), head=(0.26, 0.28, 0.24), head_y=0.95, head_z=0.12, beak=(0.26, 0.11, True),
                  tail=("wedge", 5, 0.8, 9, 0.12), wing=(0.8, 6), legs=1.2, low=True, eye=0.05),
    "crystal": dict(body=(0.25, 0.8, 0.24), head=(0.16, 0.2, 0.15), head_y=0.86, head_z=0.1, beak=(0.2, 0.06, True),
                    tail=("fork", 5, 0.9, 11, 0.07), wing=(0.52, 8), legs=1.0, extras=("spikes",),
                    crest=((-0.06, 0.3, 0.1), (0.0, 0.4, 0.1), (0.06, 0.3, 0.1))),
    "songbird": dict(body=(0.27, 0.6, 0.27), head=(0.17, 0.18, 0.17), head_y=0.62, head_z=0.12, beak=(0.12, 0.05, False),
                     tail=("wedge", 5, 0.7, 8, 0.07), wing=(0.6, 6), legs=0.7, crest=((0.0, 0.22, 0.15),), eye=0.045),
    "comet": dict(body=(0.18, 0.78, 0.17), head=(0.12, 0.16, 0.12), head_y=0.84, head_z=0.07, beak=(0.16, 0.045, True),
                  tail=("streamer", 7, 1.8, 6, 0.05), wing=(0.38, 8), legs=0.7),
    "chrono": dict(body=(0.26, 0.76, 0.25), head=(0.15, 0.17, 0.15), head_y=0.8, head_z=0.14, beak=(0.12, 0.045, False),
                   tail=("fan", 7, 0.9, 9, 0.07), wing=(0.65, 7), legs=0.8, neck=(0.18, 0.11), extras=("clock",)),
    "cosmic": dict(body=(0.3, 0.95, 0.28), head=(0.18, 0.22, 0.18), head_y=1.0, head_z=0.12, beak=(0.2, 0.07, True),
                   tail=("streamer", 9, 1.7, 9, 0.09), wing=(0.75, 10), legs=1.0, extras=("halo", "spikes"),
                   crest=((-0.08, 0.36, 0.2), (0.0, 0.5, 0.2), (0.08, 0.36, 0.2))),
    "barn": dict(body=(0.28, 0.66, 0.28), head=(0.25, 0.2, 0.24), head_y=0.68, head_z=0.12, beak=(0.07, 0.035, True),
                 tail=("fan", 5, 0.5, 8, 0.09), wing=(0.8, 6), legs=1.5, extras=("heart_face",), eye=0.06),
}


def _halo(mb, pal, st):
    """A glowing ring floating above the head."""
    cz = st["head_z"] + st["head"][2] + 0.24
    for k in range(12):
        a = 2 * math.pi * k / 12
        mb.ellipsoid((math.cos(a) * 0.3, st["head_y"] - 0.12 + math.sin(a) * 0.08, cz + math.sin(a) * 0.05),
                     (0.04, 0.04, 0.04), mix(pal["wing_edge"], (1, 1, 1, 1), 0.4), seg=5, rings=3)


def _ring(mb, pal, st):
    """Spiral-feathered body: a helix of swept feather blades around the torso."""
    rx, ry, rz = st["body"]
    for t in range(16):
        ang = t * 0.85
        y = -0.65 + t * 0.085
        base = (math.cos(ang) * rx * 0.85, y, math.sin(ang) * rz * 0.85)
        tip = (math.cos(ang + 0.55) * rx * 1.9, y - 0.16, math.sin(ang + 0.55) * rz * 1.9)
        mb.cone(base, tip, 0.045, mix(pal["wing"], pal["wing_edge"], t / 15.0), 4)


def _spikes(mb, pal, st):
    rx, ry, rz = st["body"]
    for k in range(6):
        y = -0.55 + 0.22 * k
        mb.cone((0, y, rz * 0.7), (0, y - 0.12, rz + 0.28 - 0.02 * k), 0.06, pal["wingtip"], 4)
    for sx in (-1, 1):
        mb.cone((sx * rx * 0.8, 0.3, rz * 0.4), (sx * (rx + 0.22), 0.15, rz * 0.9), 0.05, pal["wing_edge"], 4)


def _clock(mb, pal, st):
    """Two concentric rings of beads behind the body, like a clock face."""
    for r, y, n in ((0.95, -0.2, 18), (0.62, -0.28, 12)):
        for k in range(n):
            a = 2 * math.pi * k / n
            mb.ellipsoid((math.cos(a) * r, y, 0.15 + math.sin(a) * r), (0.035, 0.035, 0.035),
                         mix(pal["wing_edge"], (1, 1, 1, 1), 0.3), seg=4, rings=3)
    mb.cone((0, -0.28, 0.15), (0.0, -0.28, 0.7), 0.025, pal["wingtip"], 4)      # clock hands
    mb.cone((0, -0.28, 0.15), (0.38, -0.28, 0.15), 0.025, pal["wingtip"], 4)


def _heart_face(mb, pal, st):
    """Barn-owl heart-shaped facial disc: two flattened lobes."""
    hy, hz = st["head_y"], st["head_z"]
    for sx in (-1, 1):
        mb.ellipsoid((sx * 0.09, hy + 0.15, hz + 0.02), (0.12, 0.06, 0.19), pal["belly"], seg=8, rings=4)


_EXTRAS = {"halo": _halo, "ring": _ring, "spikes": _spikes, "clock": _clock, "heart_face": _heart_face}


def _generic_body(mb, pal, st):
    rx, ry, rz = st["body"]
    low = st.get("low", False)
    seg, rings = (6, 3) if low else (12, 8)
    mb.ellipsoid((0, 0, 0), (rx, ry, rz), pal["body"], belly=pal["belly"], seg=seg, rings=rings)
    hy, hz = st["head_y"], st["head_z"]
    hrx, hry, hrz = st["head"]
    if st.get("neck"):
        ln, th = st["neck"]
        mb.ellipsoid((0, ry * 0.75 + ln * 0.35, hz * 0.5), (th, ln * 0.6, th), pal["body"], seg=8, rings=4)
    mb.begin_head()
    mb.ellipsoid((0, hy, hz), (hrx, hry, hrz), pal["head"], seg=6 if low else 10, rings=3 if low else 6)
    bl, br, hook = st["beak"]
    by = hy + hry * 0.8
    mb.cone((0, by, hz - 0.01), (0, by + bl, hz - 0.05), br, pal["beak"], 6)
    if hook:
        mb.cone((0, by + bl * 0.8, hz - 0.04), (0, by + bl * 1.05, hz - 0.12), br * 0.6, shade(pal["beak"], 0.8), 5)
    es = st.get("eye", 0.04)
    for sx in (-1, 1):
        mb.ellipsoid((sx * hrx * 0.8, hy + hry * 0.35, hz + hrz * 0.35), (es, es * 1.1, es), pal["eye"], seg=6, rings=4)
    for dx, ln, lean in st.get("crest", ()):
        base = (dx * 0.3, hy - hry * 0.2, hz + hrz * 0.8)
        tip = (dx, hy - hry * 0.2 - lean * ln, hz + hrz * 0.8 + ln)
        mb.cone(base, tip, 0.035, mix(pal["head"], pal["wing_edge"], 0.5), 5)
    for name in st.get("extras", ()):
        if name in ("halo", "heart_face"):                  # these ride on the head
            _EXTRAS[name](mb, pal, st)
    mb.end_head()
    for name in st.get("extras", ()):
        if name not in ("halo", "heart_face"):              # these stay on the body
            _EXTRAS[name](mb, pal, st)


def _generic_tail(tb, pal, spec):
    kind, n, L, spread, hw = spec
    c = (n - 1) / 2.0
    for i in range(n):
        a = math.radians((i - c) * spread)
        k = abs(i - c) / max(c, 1.0)
        if kind == "wedge":
            Li = L * (1 - 0.25 * k)
        elif kind == "fork":
            Li = L * (0.65 + 0.35 * k)
        elif kind == "streamer":
            Li = L * (0.42 + (1.0 if i in (0, n - 1) else 0.0) + (0.3 if i in (1, n - 2) else 0.0))
        elif kind == "peacock":
            Li = L * (1 - 0.18 * k)
        else:
            Li = L * (1 - 0.1 * k)
        z = 0.12 * math.sin(i * 1.3) if kind == "spiral" else 0.0
        ex, ey = math.sin(a) * Li, -math.cos(a) * Li
        col = shade(pal["tail"], 1.0 - 0.06 * k)
        tb.quad((0, 0, 0), (ex - hw, ey, z), (ex + hw, ey, z), (0.0, -0.05, 0), col)
        tb.tri((ex - hw, ey, z), (ex, ey - hw * 3.0, z), (ex + hw, ey, z), mix(col, pal["wingtip"], 0.55))
        if kind == "peacock":                                   # eye-spot at the tip of each feather
            tb.ellipsoid((ex, ey - 0.04, z + 0.015), (0.11, 0.15, 0.04), pal["wing_edge"], seg=8, rings=4)
            tb.ellipsoid((ex, ey - 0.04, z + 0.03), (0.06, 0.085, 0.04), pal["wingtip"], seg=6, rings=3)


class BirdModel:
    """Articulated bird: body, head, beak, tail, legs, two 2-segment wings.

    Facing +Y, up +Z, right +X. animate() drives the skeleton from a flap
    phase, so any bird (eagle, hawk, sparrow, later a phoenix) shares code."""

    def __init__(self, pal, wingspan=1.0, size=1.0, wing_chord=None, fingers=None, style="eagle", simple=False):
        self.pal = pal
        self.simple = simple
        self.base_size = size
        self.style = style
        # each style has its own proportions, so species are not recolours of one model
        spec = STYLE_SPECS.get(style)
        if wing_chord is None:
            wing_chord = spec["wing"][0] if spec else {"owl": 0.92, "phoenix": 0.55}.get(style, 0.62)
        if fingers is None:
            fingers = spec["wing"][1] if spec else {"owl": 5, "phoenix": 8}.get(style, 6)
        self.root = NodePath("bird")
        self.model = self.root.attachNewNode("model")
        self.model.setScale(size)
        body_mb = MeshBuilder()
        if style == "owl":
            self._owl_body(body_mb, pal)
        elif style == "phoenix":
            self._phoenix_body(body_mb, pal)
        elif spec:
            _generic_body(body_mb, pal, spec)
        else:
            body_mb.ellipsoid((0, 0, 0), (0.28, 0.78, 0.26), pal["body"], belly=pal["belly"])
            body_mb.begin_head()
            body_mb.ellipsoid((0, 0.80, 0.11), (0.17, 0.2, 0.17), pal["head"], seg=10, rings=6)
            # beak (hooked: upper cone + small curved tip)
            body_mb.cone((0, 0.93, 0.09), (0, 1.17, 0.03), 0.075, pal["beak"], 6)
            body_mb.cone((0, 1.12, 0.045), (0, 1.22, -0.03), 0.04, shade(pal["beak"], 0.8), 5)
            for sx in (-1, 1):
                body_mb.ellipsoid((sx * 0.115, 0.89, 0.17), (0.04, 0.045, 0.04), pal["eye"], seg=6, rings=4)
                body_mb.ellipsoid((sx * 0.13, 0.905, 0.185), (0.012, 0.012, 0.012), (1, 1, 1, 1), seg=4, rings=3)
            body_mb.end_head()
        # the head is its own joint (look-around, horizon stabilisation); simple birds keep one mesh
        if simple or not body_mb.head_ranges:
            self.body = body_mb.build("body")
            self.body.reparentTo(self.model)
            self.head_pivot = None
        else:
            body_np, head_np = body_mb.build_split("body")
            body_np.reparentTo(self.model)
            self.body = body_np
            hp = self._head_pivot_pos(style, spec)
            self.head_pivot = self.model.attachNewNode("head_pivot")
            self.head_pivot.setPos(*hp)
            head_np.reparentTo(self.head_pivot)
            head_np.setPos(-hp[0], -hp[1], -hp[2])

        # tail
        tail_mb = MeshBuilder()
        if style == "phoenix":
            # long flowing plume: seven feathers, each fading from body colour to bright tip
            for i in range(7):
                a = math.radians((i - 3) * 8)
                L = 1.9 - abs(i - 3) * 0.22
                sway = (i - 3) * 0.05
                mid = (math.sin(a) * L * 0.5 + sway, -math.cos(a) * L * 0.5, 0.0)
                end = (math.sin(a) * L + sway * 2, -math.cos(a) * L, -0.05 * abs(i - 3))
                c0, c1 = mix(pal["tail"], pal["body"], 0.3), mix(pal["tail"], pal["wingtip"], 0.9)
                tail_mb.quad((-0.07, 0, 0), (mid[0] - 0.09, mid[1], 0), (mid[0] + 0.09, mid[1], 0), (0.07, 0, 0), c0)
                tail_mb.tri((mid[0] - 0.09, mid[1], 0), end, (mid[0] + 0.09, mid[1], 0), c1)
        elif spec:
            _generic_tail(tail_mb, pal, spec["tail"])
        elif style == "owl":
            for i in range(5):
                a = math.radians((i - 2) * 9)
                L = 0.55 - abs(i - 2) * 0.04
                tail_mb.quad((0, 0, 0), (math.sin(a) * L - 0.09, -math.cos(a) * L, 0),
                             (math.sin(a) * L + 0.09, -math.cos(a) * L, 0), (0.0, -0.05, 0),
                             shade(pal["tail"], 1.0 - 0.07 * abs(i - 2)))
        else:
            for i in range(5):
                a = math.radians((i - 2) * 11)
                L = 0.78 - abs(i - 2) * 0.05
                tail_mb.quad((0, 0, 0), (math.sin(a) * L - 0.07, -math.cos(a) * L, 0),
                             (math.sin(a) * L + 0.07, -math.cos(a) * L, 0), (0.0, -0.05, 0),
                             shade(pal["tail"], 1.0 - 0.06 * abs(i - 2)))
        self.tail = tail_mb.build("tail")
        self.tail.reparentTo(self.model)
        self.tail.setPos(0, -(spec["body"][1] * 0.9 if spec else 0.7), 0.0)

        # legs (tucked in flight, dangling when landing)
        leg_mb = MeshBuilder()
        leg_mb.frustum((0, 0, 0), (0, 0, -0.3), 0.035, 0.025, pal["leg"], 5)
        leg_mb.cone((0, 0.0, -0.3), (0, 0.12, -0.38), 0.03, pal["leg"], 4)
        leg_mb.cone((0, 0.0, -0.3), (0.05, 0.1, -0.37), 0.025, pal["leg"], 4)
        leg_mb.cone((0, 0.0, -0.3), (-0.05, 0.1, -0.37), 0.025, pal["leg"], 4)
        self.legs = []
        for sx in (-1, 1):
            n = self.model.attachNewNode("leg")
            n.setPos(sx * 0.11, 0.15, -0.2)
            leg_mb_np = leg_mb.build("leg")
            leg_mb_np.reparentTo(n)
            if spec:
                n.setSz(spec.get("legs", 1.0))
                n.setX(sx * spec["body"][0] * 0.5)
            self.legs.append(n)

        # wings
        span1 = 1.05 * wingspan
        span2 = 1.0 * wingspan
        self.span1 = span1
        self.pivots, self.elbows, self.finger_joints = [], [], []
        self.span_out = span2                # outer-wing length: where the wingtip is (for ribbons)
        for sx in (1, -1):
            pivot = self.model.attachNewNode("pivot")
            pivot.setPos(sx * (spec["body"][0] * 0.7 if spec else 0.2), 0.25, 0.1)
            mirror = pivot.attachNewNode("mirror")
            mirror.setSx(sx)
            inner = MeshBuilder()
            _wing_inner(inner, pal, span1, wing_chord)
            inner.build("inner").reparentTo(mirror)
            elbow = mirror.attachNewNode("elbow")
            elbow.setPos(span1, 0.06, 0)
            row = []
            if simple:
                outer = MeshBuilder()
                _wing_outer(outer, pal, span2, wing_chord, fingers)
                outer.build("outer").reparentTo(elbow)
            else:                                   # every primary feather is its own joint
                for fb, pivot_pos, t in _wing_fingers(pal, span2, wing_chord, fingers):
                    fp = elbow.attachNewNode("finger")
                    fp.setPos(*pivot_pos)
                    g = fb.build("finger")
                    g.reparentTo(fp)
                    g.setPos(-pivot_pos[0], -pivot_pos[1], -pivot_pos[2])
                    row.append((fp, t))
            self.pivots.append(pivot)
            self.elbows.append(elbow)
            self.finger_joints.append(row)
        self.phase = 0.0
        self._init_anim()

    @staticmethod
    def _owl_body(mb, pal):
        """Round, compact body; big flat-faced head with forward eyes and ear tufts."""
        mb.ellipsoid((0, 0, 0), (0.31, 0.64, 0.31), pal["body"], belly=pal["belly"])
        mb.begin_head()
        mb.ellipsoid((0, 0.66, 0.14), (0.27, 0.23, 0.25), pal["head"], seg=12, rings=7)
        mb.ellipsoid((0, 0.80, 0.14), (0.22, 0.10, 0.20), shade(pal["belly"], 1.0), seg=10, rings=5)   # facial disc
        mb.cone((0, 0.88, 0.11), (0, 0.99, 0.065), 0.04, pal["beak"], 5)
        for sx in (-1, 1):
            mb.ellipsoid((sx * 0.105, 0.86, 0.17), (0.07, 0.04, 0.07), pal["eye"], seg=8, rings=5)
            mb.ellipsoid((sx * 0.105, 0.895, 0.17), (0.035, 0.015, 0.035), (0.02, 0.03, 0.05, 1), seg=6, rings=4)
            mb.cone((sx * 0.14, 0.62, 0.32), (sx * 0.19, 0.58, 0.56), 0.05, shade(pal["wing"], 0.9), 5)   # ear tuft
        mb.end_head()

    @staticmethod
    def _phoenix_body(mb, pal):
        """Slim, long-necked body with a swept crest."""
        mb.ellipsoid((0, 0, 0), (0.22, 0.82, 0.22), pal["body"], belly=pal["belly"])
        mb.ellipsoid((0, 0.62, 0.08), (0.13, 0.30, 0.13), pal["body"], seg=8, rings=5)                # neck
        mb.begin_head()
        mb.ellipsoid((0, 0.88, 0.14), (0.15, 0.20, 0.15), pal["head"], seg=10, rings=6)
        mb.cone((0, 1.0, 0.12), (0, 1.22, 0.05), 0.065, pal["beak"], 6)
        for sx in (-1, 1):
            mb.ellipsoid((sx * 0.10, 0.96, 0.19), (0.035, 0.04, 0.035), pal["eye"], seg=6, rings=4)
        for k, (dx, ln) in enumerate(((0.0, 0.62), (-0.05, 0.46), (0.05, 0.46))):          # crest plumes
            c = mix(pal["head"], pal["wingtip"], 0.3 + 0.3 * k)
            mb.cone((dx * 0.4, 0.84, 0.26), (dx, 0.84 - ln * 0.75, 0.26 + ln * 0.55), 0.045, c, 5)
        mb.end_head()

    # -- animation ----------------------------------------------------------------------------------
    @staticmethod
    def _head_pivot_pos(style, spec):
        """Where the neck joint is (model space)."""
        if spec:
            by, hy, hz, hry = spec["body"][1], spec["head_y"], spec["head_z"], spec["head"][1]
            return (0.0, by * 0.8 if spec.get("neck") else hy - hry * 1.2, hz * 0.5)
        return {"owl": (0.0, 0.46, 0.08), "phoenix": (0.0, 0.68, 0.08)}.get(style, (0.0, 0.62, 0.06))

    def _init_anim(self):
        self._rng = random.Random(id(self) % 100003)
        keys = ("amp", "bank", "spread", "tail_p", "tail_h", "tail_r", "head_h", "head_p", "head_r", "crouch")
        self.a = {}
        for k in keys:
            self.a[k], self.a[k + "_v"] = 0.0, 0.0
        self.a["amp"] = 6.0
        self.a["spread"] = 1.0
        self.idle_t = self._rng.uniform(0, 10)
        self.look_t, self.look_h, self.look_p = 0.0, 0.0, 0.0
        self.glide_bias = 8.0

    def _sp(self, key, target, k, c, dt):
        A = self.a
        A[key], A[key + "_v"] = spring_step(A[key], A[key + "_v"], target, k, c, dt)
        return A[key]

    def update_anim(self, dt, phase, st, glide_bias=None):
        """Drive every joint from the flap phase and an AnimState. Smooths transitions between glide, flap, dive,
        flare and perch, banks the wings into turns, ripples the feathers, and moves tail and head with spring
        dynamics so the bird never looks rigid."""
        dt = max(0.001, min(dt, 0.1))
        gb = self.glide_bias if glide_bias is None else glide_bias
        A = self.a
        self.idle_t += dt
        flap = max(0.0, min(1.4, st.flap))
        landed, tuck, flare, boost = st.landed, st.dive, st.flare, st.boost
        amp_t = 6.0 + 48.0 * min(1.0, flap) * (1.0 - landed)
        A["amp"], A["amp_v"] = smooth_damp(A["amp"], amp_t, A["amp_v"], 9.0, dt)
        amp = A["amp"]
        A["bank"], A["bank_v"] = smooth_damp(A["bank"], st.turn, A["bank_v"], 7.0, dt)
        bk = A["bank"]
        A["crouch"], A["crouch_v"] = smooth_damp(A["crouch"], st.crouch, A["crouch_v"], 14.0, dt)
        stroke = flap_wave(phase)
        up = amp * stroke + gb * (1 - landed) * (1 - tuck) - 55 * tuck + 16 * flare * (1 - landed)
        up = lerp(up, -48, landed)                       # perched: wings drooped to the sides
        up += 38 * A["crouch"]                           # crouching to jump: wings swept up
        lag = amp * 0.55 * flap_wave(phase - 0.9) * (1 - tuck)
        fold = lerp(0, 105, max(landed, tuck * 0.75))
        sweep = lerp(0, 12, min(1.0, tuck + landed)) + 18 * boost
        spread_t = 1.0 - 0.85 * tuck - 0.75 * boost - 0.35 * landed + 0.45 * flare
        A["spread"], A["spread_v"] = smooth_damp(A["spread"], spread_t, A["spread_v"], 8.0, dt)
        spread = A["spread"]
        for k, (pv, el) in enumerate(zip(self.pivots, self.elbows)):
            right = (k == 0)
            side = (-14.0 * bk if right else 10.0 * bk) * (1 - landed)       # inner wing drops, outer wing lifts
            up_k = up + side
            pv.setR(-up_k if right else up_k)
            pv.setH((-1 if right else 1) * sweep)
            el.setR(-(lag + gb * 0.5 * (1 - tuck) * (1 - landed) - 10 * tuck + side * 0.3))
            el.setH(-fold)
            for fp, t in self.finger_joints[k]:          # primary feathers: fan open or bunch, ripple, flutter
                h = -spread * 15.0 * t + 6.0 * max(0.0, 1.0 - spread) * t
                h += 2.5 * math.sin(self.idle_t * 2.1 + t * 5.0 + k)
                flut = amp * 0.28 * flap_wave(phase - 0.9 - 0.45 * t) * (1 - tuck) * (0.35 + 0.65 * t)
                fp.setH(h)
                fp.setR(-(flut + 3.0 * math.sin(self.idle_t * 3.3 + t * 6.0 + k * 1.3) * (1 - landed)))
        for lg in self.legs:
            lg.setP(lerp(-72, 8, st.leg_down) + 14 * flare + 28 * A["crouch"])
        # tail: airbrake on landing, rudder in turns, flick with the wingbeat (spring-driven)
        tail_p = (-4 * math.sin(phase - 1.4) * min(1.0, flap) * (1 - landed) + 12 * tuck - 10 * st.climb
                  + 22 * flare * (1 - landed) + 2 * landed)
        self._sp("tail_p", tail_p, 90.0, 8.5, dt)
        self._sp("tail_h", -16.0 * bk, 70.0, 7.5, dt)
        self._sp("tail_r", 12.0 * bk, 70.0, 7.5, dt)
        self.tail.setHpr(A["tail_h"], A["tail_p"], A["tail_r"])
        # head: look into turns, stay level with the horizon, look around while perched
        if self.head_pivot is not None:
            if landed > 0.5:
                self.look_t -= dt
                if self.look_t <= 0:
                    self.look_h = self._rng.uniform(-38, 38)
                    self.look_p = self._rng.uniform(-10, 8)
                    self.look_t = self._rng.uniform(1.2, 3.5)
                look_h, look_p = self.look_h, self.look_p
            else:
                look_h, look_p = -bk * 22.0, 0.0
            self._sp("head_h", look_h, 90.0, 12.0, dt)
            self._sp("head_p", look_p - st.pitch * 0.5 - 3.0 * stroke * min(1.0, flap), 90.0, 12.0, dt)
            self._sp("head_r", -st.roll * 0.6, 90.0, 12.0, dt)
            self.head_pivot.setHpr(A["head_h"], A["head_p"], A["head_r"])
        # body: reaction to the wingbeat, crouch, breathing while perched
        a_flap = min(1.0, flap) * (1 - landed)
        breath = 0.012 * math.sin(self.idle_t * 2.4) * landed
        s = self.base_size
        self.model.setZ(-0.04 * a_flap * stroke * s - 0.10 * A["crouch"] * s)
        self.model.setP(2.2 * a_flap * math.cos(phase - 0.3) + 10 * A["crouch"])
        self.model.setScale(s * (1 + breath * 0.6), s * (1 + breath * 0.3), s * (1 + breath))

    def animate(self, phase, amp, glide_bias=8.0, tuck=0.0, landed=0.0, leg_down=0.0):
        """Compatibility entry point (flocks, previews, AI racers): phase and flap amplitude in degrees."""
        st = AnimState(flap=max(0.0, (amp - 6.0) / 48.0), dive=tuck, landed=landed, leg_down=leg_down)
        self.update_anim(1.0 / 60.0, phase, st, glide_bias)

    def tint(self, r, g, b, a=1.0):
        self.model.setColorScale(r, g, b, a)


def make_feather(color=(1.0, 0.85, 0.45, 1.0), length=1.7, width=0.28):
    """Projectile mesh: a glowing diamond feather pointing +Y."""
    mb = MeshBuilder()
    hw = width / 2
    spine = [(0, -length * 0.5, 0), (hw, -length * 0.1, 0.0), (0, length * 0.5, 0), (-hw, -length * 0.1, 0.0)]
    top, bot = (0, -length * 0.1, 0.07), (0, -length * 0.1, -0.07)
    for i in range(4):
        a, b = spine[i], spine[(i + 1) % 4]
        mb.tri(a, b, top, color)
        mb.tri(b, a, bot, shade(color, 0.8))
    np_ = mb.build("feather")
    np_.setLightOff()
    return np_


def make_spark():
    mb = MeshBuilder()
    s = 0.25
    mb.tri((-s, 0, 0), (s, 0, 0), (0, 0, s * 1.6), (1, 1, 1, 1))
    mb.tri((0, -s, 0), (0, s, 0), (0, 0, s * 1.6), (1, 1, 1, 1))
    np_ = mb.build("spark")
    np_.setLightOff()
    return np_


def make_pine(rng, height=1.0, tint=1.0):
    mb = MeshBuilder()
    trunk = (0.32, 0.22, 0.14, 1)
    mb.frustum((0, 0, 0), (0, 0, 4.2 * height), 0.45, 0.25, trunk, 6)
    g = (0.10 * tint, 0.34 * tint, 0.16 * tint, 1)
    layers = 4
    for i in range(layers):
        z0 = (2.0 + i * 2.2) * height
        r = (3.8 - i * 0.8) * (0.9 + 0.2 * rng.random())
        mb.cone((0, 0, z0), (0, 0, z0 + 3.4 * height), r, shade(g, 0.85 + 0.1 * i), 9)
    return mb.build("pine")


def make_round_tree(rng, tint=1.0):
    mb = MeshBuilder()
    mb.frustum((0, 0, 0), (0, 0, 5.0), 0.5, 0.3, (0.38, 0.27, 0.17, 1), 6)
    g = (0.22 * tint, 0.5 * tint, 0.18 * tint, 1)
    mb.ellipsoid((0, 0, 7.0), (4.0, 4.0, 3.6), g, belly=shade(g, 0.65), seg=9, rings=6)
    mb.ellipsoid((1.8, 1.0, 6.0), (2.6, 2.6, 2.4), shade(g, 1.1), seg=8, rings=5)
    return mb.build("round")


def make_cloud(rng):
    mb = MeshBuilder()
    for _ in range(rng.randint(4, 7)):
        r = rng.uniform(14, 30)
        mb.ellipsoid((rng.uniform(-35, 35), rng.uniform(-18, 18), rng.uniform(-3, 5)),
                     (r * 1.4, r, r * 0.45), (1, 1, 1, 0.92), belly=(0.82, 0.86, 0.93, 0.92),
                     seg=9, rings=5)
    np_ = mb.build("cloud")
    np_.setTransparency(1)
    return np_


def make_sky_dome():
    mb = MeshBuilder()
    top, mid, low = (0.20, 0.45, 0.88, 1), (0.62, 0.80, 0.97, 1), (0.80, 0.86, 0.90, 1)
    rings, seg = 14, 24
    grid = []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        z = math.cos(phi)
        row = []
        for j in range(seg):
            th = 2 * math.pi * j / seg
            col = mix(mid, top, (z - 0.0) / 0.9) if z >= 0 else mix(mid, low, -z * 3)
            row.append(mb.v((math.sin(phi) * math.cos(th) * 100, math.sin(phi) * math.sin(th) * 100, z * 100),
                            (0, 0, 1), col))
        grid.append(row)
    for i in range(rings):
        for j in range(seg):
            j2 = (j + 1) % seg
            mb.tri_idx(grid[i][j], grid[i + 1][j], grid[i + 1][j2])
            mb.tri_idx(grid[i][j], grid[i + 1][j2], grid[i][j2])
    np_ = mb.build("sky")
    np_.setLightOff()
    np_.setFogOff()
    np_.setBin("background", 0)
    np_.setDepthWrite(False)
    np_.setDepthTest(False)
    return np_


def make_stars(count=420, radius=96.0, seed=11):
    """A scatter of points on the upper sky dome (faded in at night)."""
    rnd = random.Random(seed)
    vdata = GeomVertexData("stars", GeomVertexFormat.getV3c4(), Geom.UHStatic)
    vdata.setNumRows(count)
    vw = GeomVertexWriter(vdata, "vertex")
    cw = GeomVertexWriter(vdata, "color")
    n = 0
    while n < count:
        x, y, z = rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.05, 1)
        L = math.sqrt(x * x + y * y + z * z)
        if L < 0.2 or L > 1.0:
            continue
        vw.addData3(x / L * radius, y / L * radius, z / L * radius)
        b = rnd.uniform(0.55, 1.0)
        cw.addData4(b, b, min(1.0, b + 0.1), 1)
        n += 1
    prim = GeomPoints(Geom.UHStatic)
    prim.addConsecutiveVertices(0, count)
    prim.closePrimitive()
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    node = GeomNode("stars")
    node.addGeom(geom)
    np_ = NodePath(node)
    np_.setRenderModeThickness(2)
    np_.setLightOff()
    np_.setFogOff()
    np_.setTransparency(1)
    np_.setBin("background", 0)
    np_.setDepthWrite(False)
    np_.setDepthTest(False)
    return np_


def make_sun():
    mb = MeshBuilder()
    mb.ellipsoid((0, 0, 0), (1, 1, 1), (1.0, 0.97, 0.78, 1), seg=14, rings=8)
    np_ = mb.build("sun")
    np_.setLightOff()
    np_.setFogOff()
    np_.setBin("background", 1)
    np_.setDepthWrite(False)
    np_.setDepthTest(False)
    return np_


def make_orb(color=(1.0, 0.5, 0.15, 1.0), radius=0.6):
    """Fireball-style projectile: bright core with a larger translucent halo."""
    mb = MeshBuilder()
    mb.ellipsoid((0, 0, 0), (radius, radius * 1.5, radius), shade(color, 1.1), seg=9, rings=6)
    mb.ellipsoid((0, -0.5, 0), (radius * 0.6, radius * 1.4, radius * 0.6), (1.0, 0.95, 0.6, 1), seg=7, rings=4)
    np_ = mb.build("orb")
    np_.setLightOff()
    return np_


def make_shard(color=(0.6, 0.9, 1.0, 1.0), length=1.5, width=0.5):
    """Ice projectile: a faceted crystal pointing +Y."""
    mb = MeshBuilder()
    hw = width / 2
    ring = [(hw, 0, 0), (0, 0, hw), (-hw, 0, 0), (0, 0, -hw)]
    tip, tail = (0, length * 0.6, 0), (0, -length * 0.4, 0)
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        shade_k = 1.0 if i % 2 == 0 else 0.78
        mb.tri(a, b, tip, shade(color, shade_k))
        mb.tri(b, a, tail, shade(color, shade_k * 0.85))
    np_ = mb.build("shard")
    np_.setLightOff()
    return np_


def make_telegraph(color=(1.0, 0.5, 0.1, 1.0)):
    """Unit sphere used as a warning bubble for area attacks; scale it to the blast radius."""
    mb = MeshBuilder()
    c = (color[0], color[1], color[2], 0.22)
    mb.ellipsoid((0, 0, 0), (1, 1, 1), c, seg=16, rings=10)
    np_ = mb.build("telegraph")
    np_.setLightOff()
    np_.setTransparency(1)
    np_.setTwoSided(True)
    np_.setDepthWrite(False)
    return np_


def make_arena_ring(radius, height, color):
    """Translucent cylindrical wall marking a duel arena, brighter at the rim. Centred on the origin."""
    mb = MeshBuilder()
    n = 72
    lo, hi = -height * 0.45, height * 0.55
    bright = (color[0], color[1], color[2], 0.45)
    faint = (color[0], color[1], color[2], 0.06)
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0, p1 = (math.cos(a0) * radius, math.sin(a0) * radius), (math.cos(a1) * radius, math.sin(a1) * radius)
        mid = (lo + hi) / 2
        for z0, z1, c0 in ((lo, mid, bright), (mid, hi, faint)):
            col = c0 if (i % 2 == 0 or c0 is faint) else shade(c0, 0.85)
            mb.quad((p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1), col)
        # glowing posts every 6th segment
        if i % 6 == 0:
            mb.quad((p0[0] - 0.8, p0[1], lo), (p0[0] + 0.8, p0[1], lo), (p0[0] + 0.8, p0[1], hi), (p0[0] - 0.8, p0[1], hi),
                    (color[0], color[1], color[2], 0.7))
    np_ = mb.build("arena_ring")
    np_.setLightOff()
    np_.setTransparency(1)
    np_.setTwoSided(True)
    np_.setDepthWrite(False)
    return np_


def make_gate(radius=25.0, color=(0.5, 0.9, 1.0, 1.0), thick=2.2):
    """Race checkpoint: a flat glowing ring in the XZ plane (fly through it along +Y)."""
    mb = MeshBuilder()
    n = 28
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for y, k in ((-0.7, 1.0), (0.7, 0.8)):
            c = (color[0] * k, color[1] * k, color[2] * k, 1.0)
            ro, ri = radius + thick, radius - thick
            mb.quad((math.cos(a0) * ri, y, math.sin(a0) * ri), (math.cos(a0) * ro, y, math.sin(a0) * ro),
                    (math.cos(a1) * ro, y, math.sin(a1) * ro), (math.cos(a1) * ri, y, math.sin(a1) * ri), c)
    np_ = mb.build("gate")
    np_.setLightOff()
    np_.setTwoSided(True)
    return np_
