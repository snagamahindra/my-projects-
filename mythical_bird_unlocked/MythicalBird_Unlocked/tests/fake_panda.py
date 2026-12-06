"""Minimal stand-in for panda3d/direct so gameplay *logic* can be unit-tested
on machines without Panda3D (CI, containers). Rendering calls become no-ops."""
import math
import sys
import types
from unittest.mock import MagicMock as _RecordingMock


class MagicMock(_RecordingMock):
    """Engine stand-in that does not remember its calls: a long simulation makes millions of them and would
    exhaust memory. (Mocks that tests create themselves, to assert on, still record normally.)"""
    def _increment_mock_call(self, /, *args, **kwargs):
        self.called = True


class Vec3:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        if isinstance(x, Vec3):
            x, y, z = x.x, x.y, x.z
        self.x, self.y, self.z = float(x), float(y), float(z)
    def __add__(s, o): return Vec3(s.x + o.x, s.y + o.y, s.z + o.z)
    def __sub__(s, o): return Vec3(s.x - o.x, s.y - o.y, s.z - o.z)
    def __mul__(s, k): return Vec3(s.x * k, s.y * k, s.z * k)
    __rmul__ = __mul__
    def __truediv__(s, k): return Vec3(s.x / k, s.y / k, s.z / k)
    def __neg__(s): return Vec3(-s.x, -s.y, -s.z)
    def lengthSquared(s): return s.x * s.x + s.y * s.y + s.z * s.z
    def length(s): return math.sqrt(s.lengthSquared())
    def normalize(s):
        l = s.length() or 1.0
        s.x, s.y, s.z = s.x / l, s.y / l, s.z / l
        return True
    def dot(s, o): return s.x * o.x + s.y * o.y + s.z * o.z
    def cross(s, o): return Vec3(s.y * o.z - s.z * o.y, s.z * o.x - s.x * o.z, s.x * o.y - s.y * o.x)
    def __repr__(s): return f"Vec3({s.x:.2f},{s.y:.2f},{s.z:.2f})"


def install():
    core = types.ModuleType("panda3d.core")
    core.Vec3 = Vec3
    core.__getattr__ = lambda name: MagicMock(name=name)
    pkg = types.ModuleType("panda3d")
    pkg.core = core
    sys.modules["panda3d"], sys.modules["panda3d.core"] = pkg, core
    for name in ("direct", "direct.gui", "direct.gui.DirectGuiGlobals", "direct.gui.DirectGui",
                 "direct.gui.OnscreenText", "direct.showbase", "direct.showbase.ShowBase"):
        sys.modules[name] = MagicMock(name=name)
    sys.modules["direct.showbase.ShowBase"].ShowBase = type("ShowBase", (), {})
