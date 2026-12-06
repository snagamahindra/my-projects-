"""Input polling (rebindable), mouse capture and the third-person chase camera."""
import math

from .models import smooth_damp

from panda3d.core import ButtonRegistry, Vec3, WindowProperties

from .combat import angle_diff, forward_vec
from .flight import InputState


class InputManager:
    def __init__(self, app):
        self.app = app
        self.prev = {f: False for f in InputState.FIELDS}
        self.captured = False
        self._skip = True
        self._handles = {}

    def _handle(self, name):
        h = self._handles.get(name)
        if h is None:
            h = ButtonRegistry.ptr().findButton(name)
            self._handles[name] = h
        return h

    def poll(self, settings, enabled=True):
        st = InputState()
        mw = self.app.mouseWatcherNode
        for f in InputState.FIELDS:
            down = False
            if enabled and mw.hasMouse() is not None:
                try:
                    down = mw.isButtonDown(self._handle(settings.keys[f]))
                except Exception:
                    down = False
            st.down[f] = down
            st.pressed[f] = down and not self.prev.get(f, False)
        self.prev = dict(st.down)
        return st

    def capture(self, on):
        self.captured = on
        props = WindowProperties()
        props.setCursorHidden(on)
        self.app.win.requestProperties(props)
        self._skip = True

    def mouse_delta(self):
        win = self.app.win
        if not self.captured or win is None:
            return 0.0, 0.0
        cx, cy = win.getXSize() // 2, win.getYSize() // 2
        ptr = win.getPointer(0)
        dx, dy = ptr.getX() - cx, ptr.getY() - cy
        win.movePointer(0, cx, cy)
        if self._skip:
            self._skip = False
            return 0.0, 0.0
        return max(-200, min(200, dx)), max(-200, min(200, dy))


class CameraRig:
    def __init__(self, app):
        self.app = app
        self.cam_heading = 0.0
        self.yaw_off = 0.0
        self.pitch_off = 0.0
        self.idle = 0.0
        self.pos = Vec3(0, -20, 50)
        self.t = 0.0
        self.roll, self.roll_v = 0.0, 0.0
        self.fov, self.fov_v = 68.0, 0.0

    def snap(self, player):
        self.cam_heading = player.heading
        self.yaw_off = self.pitch_off = 0.0
        self.pos = player.pos - forward_vec(player.heading, -10) * 12 + Vec3(0, 0, 4)

    def update(self, dt, player, mouse, settings, menu=False):
        self.t += dt
        dx, dy = mouse
        sens = settings["cam_sens"] * 0.12
        if dx or dy:
            self.yaw_off -= dx * sens
            self.pitch_off += (dy if settings["invert_cam"] else -dy) * sens
            self.pitch_off = max(-45.0, min(55.0, self.pitch_off))
            self.yaw_off = max(-170.0, min(170.0, self.yaw_off))
            self.idle = 0.0
        else:
            self.idle += dt
            if self.idle > 1.5 and not menu:
                k = math.exp(-2.2 * dt)
                self.yaw_off *= k
                self.pitch_off *= k
        if menu:
            self.yaw_off = 55.0 * math.sin(self.t * 0.25) + 20.0
            self.pitch_off = 6.0 + 4.0 * math.sin(self.t * 0.4)

        self.cam_heading += angle_diff(self.cam_heading, player.heading) * (1 - math.exp(-3.2 * dt))
        yaw = self.cam_heading + self.yaw_off
        pitch = -13.0 - player.pitch * 0.25 + self.pitch_off
        dist = (10.5 if not menu else 13.0) * player.d.size + min(player.speed, 80) * 0.07
        look = forward_vec(yaw, pitch)
        target = player.pos + Vec3(0, 0, 1.3)
        want = target - look * dist
        floor = self.app.world.floor(want.x, want.y) + 2.5
        if want.z < floor:
            want.z = floor
        self.pos += (want - self.pos) * (1 - math.exp(-9.0 * dt))
        cam = self.app.camera
        # gentle sway when gliding, a little shake when hit
        sway = Vec3(0.10 * math.sin(self.t * 0.8), 0.0, 0.14 * math.sin(self.t * 1.15 + 1.0)) if not menu else Vec3(0, 0, 0)
        shake = getattr(player, "hit_kick", 0.0) * 0.45
        if shake > 0.01:
            sway += Vec3(math.sin(self.t * 71.0) * shake, 0.0, math.cos(self.t * 59.0) * shake)
        cam.setPos(self.pos + sway)
        cam.lookAt(target + forward_vec(yaw, 0) * 6.0 + Vec3(0, 0, 0.5))
        # the horizon tilts with the bird's bank; the view widens with speed and kicks out on boost / dives
        roll_t = 0.0 if menu else max(-14.0, min(14.0, player.roll * 0.3))
        self.roll, self.roll_v = smooth_damp(self.roll, roll_t, self.roll_v, 6.0, dt)
        cam.setR(self.roll)
        fov_t = 68.0 + min(player.speed, 90.0) * 0.14 + 7.0 * getattr(player, "boost_a", 0.0) \
            + 4.0 * max(0.0, min(1.0, (-player.pitch - 15.0) / 35.0))
        self.fov, self.fov_v = smooth_damp(self.fov, fov_t, self.fov_v, 5.0, dt)
        self.app.camLens.setFov(self.fov)
