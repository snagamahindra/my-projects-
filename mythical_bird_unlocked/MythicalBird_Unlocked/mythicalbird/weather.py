"""Regional weather: ash and embers, snowfall, wind gusts and drifting spores.

A fixed pool of small particles lives in a box around the camera. Particles keep their world
position (so they parallax naturally) and are recycled when they leave the box."""
import math
import random

from panda3d.core import Vec3

from . import regions as R
from .models import make_spark

POOL = 130
BOX_XY, BOX_Z = 70.0, (-25.0, 45.0)

# type -> (colours, size, velocity(x, y, z), sway)
STYLES = {
    "ash": ([(0.18, 0.17, 0.17, 1), (0.25, 0.23, 0.22, 1), (1.0, 0.5, 0.12, 1)], 0.55, (3.0, 1.0, -2.5), 1.5),
    "snow": ([(1.0, 1.0, 1.0, 1), (0.9, 0.95, 1.0, 1)], 0.5, (1.5, 0.6, -5.5), 1.2),
    "gust": ([(0.95, 1.0, 1.0, 1), (0.8, 0.95, 1.0, 1)], 0.35, (34.0, 7.0, 0.5), 0.3),
    "spores": ([(0.8, 1.0, 0.4, 1), (1.0, 0.95, 0.5, 1), (0.6, 1.0, 0.7, 1)], 0.4, (0.8, 0.4, 1.4), 2.0),
}


class Weather:
    def __init__(self, app, seed=5):
        self.app = app
        self.rng = random.Random(seed)
        self.kind = "none"
        self.intensity = 0.0
        self.density = 1.0            # effects quality scale
        self.root = app.render.attachNewNode("weather")
        proto = make_spark()
        self.p = []
        for _ in range(POOL):
            n = proto.copyTo(self.root)
            n.hide()
            self.p.append({"n": n, "pos": Vec3(0, 0, 0), "ph": self.rng.uniform(0, 6.28), "col": 0})

    def _respawn(self, q, cam, anywhere=True):
        r = self.rng
        z = r.uniform(*BOX_Z) if anywhere else BOX_Z[1]
        q["pos"] = Vec3(cam.x + r.uniform(-BOX_XY, BOX_XY), cam.y + r.uniform(-BOX_XY, BOX_XY), cam.z + z)
        cols = STYLES[self.kind][0]
        q["col"] = r.randrange(len(cols))

    def set_weights(self, wts):
        kind, inten = R.weather_for(wts)
        if kind != self.kind:
            self.kind = kind
            if kind != "none":
                cols, size, _, _ = STYLES[kind]
                for q in self.p:
                    q["n"].setScale(size * self.rng.uniform(0.7, 1.4) * (3.0 if kind == "gust" else 1.0), size
                                    * (0.25 if kind == "gust" else 1.0), size)
                    q["col"] = self.rng.randrange(len(cols))
        self.intensity = inten

    def update(self, dt, cam):
        if self.kind == "none" or self.intensity <= 0.0:
            for q in self.p:
                q["n"].hide()
            return
        cols, size, vel, sway = STYLES[self.kind]
        active = int(POOL * self.intensity * self.density)
        v = Vec3(*vel)
        for i, q in enumerate(self.p):
            if i >= active:
                q["n"].hide()
                continue
            q["ph"] += dt * 1.7
            pos = q["pos"]
            if q["n"].isHidden() or abs(pos.x - cam.x) > BOX_XY or abs(pos.y - cam.y) > BOX_XY \
                    or pos.z < cam.z + BOX_Z[0] or pos.z > cam.z + BOX_Z[1] + 5:
                self._respawn(q, cam, anywhere=q["n"].isHidden())
                pos = q["pos"]
            pos += v * dt
            pos.x += math.sin(q["ph"]) * sway * dt
            pos.y += math.cos(q["ph"] * 0.8) * sway * dt
            n = q["n"]
            n.setPos(pos)
            n.setColor(*cols[q["col"] % len(cols)])
            n.show()

    def destroy(self):
        self.root.removeNode()
