"""Fluid visual effects: soft ground shadows, wingtip ribbons and speed lines (no shaders needed)."""
import math
import random

from panda3d.core import (Geom, GeomNode, GeomTristrips, GeomVertexData, GeomVertexFormat, GeomVertexWriter,
                          NodePath, OmniBoundingVolume, Point3, Vec3)

from .models import MeshBuilder


def shadow_params(altitude, radius):
    """(scale, alpha) of a ground blob shadow for a bird `altitude` above the ground; (0, 0) = hidden.
    The shadow grows and fades as the bird climbs, which is the strongest depth cue in flight."""
    if altitude < -2.0 or altitude > 260.0:
        return 0.0, 0.0
    a = max(0.0, altitude)
    return radius * (1.0 + a * 0.012), max(0.08, 0.55 - a * 0.0021)


def ribbon_intensity(speed, glide, vmax, boosting):
    """0..1 strength of the wingtip ribbons: appear above cruise speed, strongest when boosting."""
    base = max(0.0, min(1.0, (speed - glide * 1.15) / max(1.0, vmax - glide * 1.15)))
    return min(1.0, base + (0.35 if boosting else 0.0))


def streak_strength(speed, vmax, boosting):
    """0..1 strength of the speed lines past the camera."""
    s = max(0.0, min(1.0, (speed / max(vmax, 1.0) - 0.8) / 0.5))
    return min(1.0, s + (0.3 if boosting else 0.0))


class BlobShadow:
    def __init__(self, app, radius=2.4):
        self.app, self.radius = app, radius
        mb = MeshBuilder()
        mb.ellipsoid((0, 0, 0), (1, 1, 0.05), (0, 0, 0, 1), seg=18, rings=3)
        self.node = mb.build("blob_shadow")
        self.node.reparentTo(app.render)
        self.node.setLightOff()
        self.node.setTransparency(1)
        self.node.setDepthWrite(False)
        self.node.setDepthOffset(2)
        self.node.hide()

    def update(self, pos, world, radius=None):
        f = world.surface(pos.x, pos.y, pos.z)
        scale, alpha = shadow_params(pos.z - f, radius or self.radius)
        if alpha <= 0.0:
            self.node.hide()
            return
        dzdx = (world.floor(pos.x + 3, pos.y) - world.floor(pos.x - 3, pos.y)) / 6.0
        dzdy = (world.floor(pos.x, pos.y + 3) - world.floor(pos.x, pos.y - 3)) / 6.0
        self.node.setPos(pos.x, pos.y, f + 0.25)
        self.node.setHpr(0, math.degrees(math.atan(dzdy)), -math.degrees(math.atan(dzdx)))
        self.node.setScale(scale, scale, 1.0)
        self.node.setColorScale(0, 0, 0, alpha)
        self.node.show()

    def destroy(self):
        self.node.removeNode()


class Ribbon:
    """A camera-facing trail that follows a point (a wingtip). Rebuilt every frame as a triangle strip, with the
    older part of the trail fading out."""
    N = 26

    def __init__(self, app, width=0.45):
        self.app, self.width = app, width
        vdata = GeomVertexData("ribbon", GeomVertexFormat.getV3c4(), Geom.UHDynamic)
        vdata.setNumRows(2 * self.N)
        prim = GeomTristrips(Geom.UHDynamic)
        prim.addConsecutiveVertices(0, 2 * self.N)
        prim.closePrimitive()
        self.geom = Geom(vdata)
        self.geom.addPrimitive(prim)
        node = GeomNode("ribbon")
        node.addGeom(self.geom)
        node.setBounds(OmniBoundingVolume())        # the vertices move every frame: never cull on a stale bound
        node.setFinal(True)
        self.node = NodePath(node)
        self.node.reparentTo(app.render)
        self.node.setLightOff()
        self.node.setTransparency(1)
        self.node.setTwoSided(True)
        self.node.setDepthWrite(False)
        self.node.setFogOff()
        self.node.hide()
        self.pts = []

    def update(self, point, intensity, color, cam_pos):
        if intensity < 0.03:
            if self.pts:
                self.pts = self.pts[:-3]            # let the trail drain away
            if len(self.pts) < 2:
                self.pts = []
                self.node.hide()
                return
        else:
            self.pts.insert(0, Vec3(point))
            del self.pts[self.N:]
        pts = self.pts
        if len(pts) < 2:
            self.node.hide()
            return
        vdata = self.geom.modifyVertexData()
        vw = GeomVertexWriter(vdata, "vertex")
        cw = GeomVertexWriter(vdata, "color")
        w = self.width * (0.5 + 0.5 * min(1.0, intensity))
        for i in range(self.N):
            p = pts[min(i, len(pts) - 1)]
            q = pts[min(i + 1, len(pts) - 1)] if i + 1 < len(pts) else pts[max(0, len(pts) - 2)]
            seg = p - q
            to_cam = cam_pos - p
            side = seg.cross(to_cam)
            if side.lengthSquared() < 1e-8:
                side = Vec3(0, 0, 1)
            side.normalize()
            fade = (1.0 - i / float(self.N)) ** 1.6 if i < len(pts) else 0.0
            taper = w * (1.0 - 0.8 * i / float(self.N))
            a = 0.55 * min(1.0, intensity + 0.15) * fade
            vw.addData3(p + side * taper)
            vw.addData3(p - side * taper)
            cw.addData4(color[0], color[1], color[2], a)
            cw.addData4(color[0], color[1], color[2], a)
        self.node.show()

    def destroy(self):
        self.node.removeNode()


class SpeedLines:
    """Thin streaks flying past the camera when moving fast. They live in camera space (+Y = forward)."""
    N = 28

    def __init__(self, app, seed=3):
        self.app = app
        self.rng = random.Random(seed)
        mb = MeshBuilder()
        mb.quad((-0.03, 0, 0), (0.03, 0, 0), (0.03, 1, 0), (-0.03, 1, 0), (1, 1, 1, 1))
        proto = mb.build("streak")
        proto.setLightOff()
        proto.setTransparency(1)
        proto.setFogOff()
        proto.setDepthWrite(False)
        self.root = app.camera.attachNewNode("speedlines")
        self.lines = []
        for _ in range(self.N):
            n = proto.copyTo(self.root)
            n.hide()
            self.lines.append({"n": n, "y": self.rng.uniform(5, 70), "r": self.rng.uniform(4, 11),
                               "a": self.rng.uniform(0, 6.283)})

    def update(self, dt, strength, speed):
        active = int(self.N * strength)
        for i, L in enumerate(self.lines):
            if i >= active:
                L["n"].hide()
                continue
            L["y"] -= (60.0 + speed * 1.6) * dt
            if L["y"] < -8:
                L["y"] = self.rng.uniform(60, 95)
                L["r"] = self.rng.uniform(4, 11)
                L["a"] = self.rng.uniform(0, 6.283)
            n = L["n"]
            n.setPos(math.cos(L["a"]) * L["r"], L["y"], math.sin(L["a"]) * L["r"] * 0.7)
            n.setScale(1.0, 4.0 + speed * 0.12, 1.0)
            n.setColorScale(1, 1, 1, 0.28 * strength)
            n.show()

    def destroy(self):
        self.root.removeNode()


class Vfx:
    """Owns and updates all of the above for the game."""

    def __init__(self, app):
        self.app = app
        self.player_shadow = BlobShadow(app, 2.6)
        self.shadows = {}                           # key -> BlobShadow (enemies, race AI)
        self.ribbons = [Ribbon(app), Ribbon(app)]
        self.lines = SpeedLines(app)
        self.enabled = True
        self.errors = 0

    def _shadow_for(self, key, radius):
        sh = self.shadows.get(key)
        if sh is None:
            sh = self.shadows[key] = BlobShadow(self.app, radius)
        return sh

    def update(self, dt, player, entities, show_player=True):
        """entities: list of (key, position, radius) for everything else that should cast a shadow."""
        if not self.enabled:
            return
        try:
            self._update(dt, player, entities, show_player)
        except Exception as exc:                    # visuals must never take the game down
            self.errors += 1
            print("[vfx] disabled after error:", exc)
            self.hide()
            self.enabled = False

    def _update(self, dt, player, entities, show_player):
        world, cam = self.app.world, self.app.camera.getPos(self.app.render)
        if show_player and not player.dead:
            self.player_shadow.update(player.pos, world, 2.4 * player.d.size)
        else:
            self.player_shadow.node.hide()
        live = set()
        for key, pos, radius in entities:
            live.add(key)
            self._shadow_for(key, radius).update(pos, world, radius)
        for key in list(self.shadows):
            if key not in live:
                self.shadows.pop(key).destroy()
        d = player.d
        boosting = player.boost_a > 0.5
        col = (self.app.trail_colour(d) if hasattr(self.app, "trail_colour") else d.trail) or (0.85, 0.95, 1.0, 1.0)
        inten = ribbon_intensity(player.speed, d.glide_speed, d.max_speed, boosting)
        if player.mode in ("landed", "landing") or player.dead or not show_player:
            inten = 0.0
        for k, rb in enumerate(self.ribbons):
            tip = self.app.render.getRelativePoint(player.model.elbows[k], Point3(player.model.span_out, 0, 0))
            rb.update(tip, inten, col, cam)
        self.lines.update(dt, 0.0 if (player.dead or not show_player) else streak_strength(player.speed, d.max_speed, boosting),
                          player.speed)

    def hide(self):
        self.player_shadow.node.hide()
        for sh in self.shadows.values():
            sh.node.hide()
        for rb in self.ribbons:
            rb.node.hide()
            rb.pts = []
        self.lines.update(0.0, 0.0, 0.0)

    def clear(self):
        for sh in self.shadows.values():
            sh.destroy()
        self.shadows = {}
        self.hide()
