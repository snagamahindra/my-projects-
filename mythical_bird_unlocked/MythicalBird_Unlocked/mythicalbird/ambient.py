"""Ordinary birds: small flocks circling the meadow, scattering when the player is near."""
import math
import random

from panda3d.core import Vec3

from .birds import SPARROW_PALETTE
from .models import BirdModel


class Flock:
    def __init__(self, app, centre, count, seed, palette=None):
        self.app = app
        rng = random.Random(seed)
        self.centre = Vec3(centre[0], centre[1], 0)
        self.birds = []
        for _ in range(count):
            m = BirdModel(palette or SPARROW_PALETTE, 0.8, 0.28, wing_chord=0.7, fingers=4, simple=True)
            m.root.reparentTo(app.render)
            self.birds.append({
                "m": m, "ang": rng.uniform(0, 360), "r": rng.uniform(30, 60),
                "omega": rng.uniform(28, 38), "alt": rng.uniform(18, 34),
                "ph": rng.uniform(0, 6.28), "bob": rng.uniform(0, 6.28),
            })
        self.scatter = 0.0
        self.visible = True

    def set_visible(self, on):
        """Flocks far from the player are hidden and not simulated (cheap culling for a bigger world)."""
        if on != self.visible:
            self.visible = on
            for b in self.birds:
                (b["m"].root.show if on else b["m"].root.hide)()

    def update(self, dt, player_pos):
        far = (player_pos - self.centre).length() > 520
        self.set_visible(not far)
        if far:
            return
        if (player_pos - self.centre).length() < 70:
            self.scatter = 3.0
        self.scatter = max(0.0, self.scatter - dt)
        boost = 1.8 if self.scatter > 0 else 1.0
        for b in self.birds:
            b["ang"] = (b["ang"] + b["omega"] * boost * dt) % 360
            b["ph"] += dt * 22 * boost
            a = math.radians(b["ang"])
            x = self.centre.x + math.cos(a) * b["r"] * (1 + 0.6 * (boost - 1))
            y = self.centre.y + math.sin(a) * b["r"] * (1 + 0.6 * (boost - 1))
            z = self.app.world.floor(x, y) + b["alt"] + 3 * math.sin(b["bob"] + a * 3) + (10 if self.scatter > 0 else 0)
            m = b["m"]
            m.root.setPos(x, y, z)
            m.root.setHpr(b["ang"], 4 * math.sin(a * 3), -18)
            m.animate(b["ph"], 42, glide_bias=6)

    def destroy(self):
        for b in self.birds:
            b["m"].root.removeNode()
