"""Optional post-processing (bloom glow, ambient occlusion) using Panda3D's free built-in CommonFilters.
Everything is guarded: if the GPU or driver cannot do it, the game falls back to 'Off' instead of failing."""
LEVELS = ["Off", "Bloom", "Bloom + AO"]


class PostFx:
    def __init__(self, app, log=print):
        self.app, self.log = app, log
        self.filters = None
        self.level = "Off"
        self.last_error = ""

    def _teardown(self):
        if self.filters is not None:
            try:
                self.filters.cleanup()
            except Exception as exc:                       # noqa: BLE001
                self.log(f"[postfx] cleanup problem: {exc!r}")
            self.filters = None

    def set_level(self, level):
        """Switch effect level. Returns True if the requested level is active, False if it fell back to Off."""
        if level not in LEVELS:
            level = "Off"
        if level == self.level and (self.filters is not None or level == "Off"):
            return True
        self._teardown()
        self.level = "Off"
        if level == "Off":
            return True
        try:
            from direct.filter.CommonFilters import CommonFilters
            f = CommonFilters(self.app.win, self.app.cam)
            ok = f.setBloom(blend=(0.3, 0.4, 0.3, 0.0), mintrigger=0.55, maxtrigger=1.0, desat=0.5,
                            intensity=0.9, size="medium")
            if ok is False:
                raise RuntimeError("bloom is not supported by this graphics driver")
            if level == "Bloom + AO":
                ok = f.setAmbientOcclusion(numsamples=16, radius=0.06, amount=1.6, strength=0.012, falloff=0.0002)
                if ok is False:
                    raise RuntimeError("ambient occlusion is not supported by this graphics driver")
            self.filters = f
            self.level = level
            self.last_error = ""
            return True
        except Exception as exc:                           # noqa: BLE001 - driver problems must not stop the game
            self.last_error = repr(exc)
            self.log(f"[postfx] unavailable, using Off: {exc!r}")
            self._teardown()
            return False

    def toggle(self, preferred):
        """F4: switch between Off and the preferred level. Returns the resulting level."""
        self.set_level("Off" if self.level != "Off" else (preferred if preferred != "Off" else "Bloom"))
        return self.level
