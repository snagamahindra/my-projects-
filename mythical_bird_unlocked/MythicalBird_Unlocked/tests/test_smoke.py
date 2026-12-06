"""Integration smoke test: drives the REAL game wiring (menus, HUD, every mode's start-up and per-frame update,
shop, slots...) against a stub engine. It cannot judge looks or feel, but any Python error in the wiring
(typos, wrong arguments, missing attributes) fails here instead of on a player's machine.

Run:  python -m tests.test_smoke      (no Panda3D needed)"""
import os
import sys
import tempfile
import types
from unittest.mock import MagicMock

os.environ["MYTHICALBIRD_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests import fake_panda
fake_panda.install()


class MagicMock(MagicMock):
    """MagicMock that does not remember its calls (a full world build makes millions of them)."""
    def _increment_mock_call(self, /, *args, **kwargs):
        self.called = True


core = sys.modules["panda3d.core"]
core.__getattr__ = lambda name: MagicMock(name=name)
for _n in ("direct", "direct.gui", "direct.gui.DirectGuiGlobals", "direct.gui.DirectGui", "direct.gui.OnscreenText",
           "direct.showbase", "direct.showbase.ShowBase"):
    sys.modules[_n] = MagicMock(name=_n)
Vec3 = core.Vec3


class Clock:
    dt = 1 / 60
    def getDt(self): return self.dt
    def setMode(self, m): pass
    def setFrameRate(self, f): pass
CLOCK = Clock()
core.ClockObject = types.SimpleNamespace(getGlobalClock=lambda: CLOCK, MNormal=0, MLimited=1)
core.Point2 = lambda *a: types.SimpleNamespace(x=0.1, y=0.1)
core.ButtonRegistry = types.SimpleNamespace(ptr=lambda: types.SimpleNamespace(findButton=lambda name: name))


class Keys:
    """Controllable keyboard: the game polls isButtonDown(name)."""
    def __init__(self): self.down = set()
    def hasMouse(self): return True
    def isButtonDown(self, name): return name in self.down


class Win:
    def getXSize(self): return 1280
    def getYSize(self): return 720
    def getPointer(self, i): return types.SimpleNamespace(getX=lambda: 640, getY=lambda: 360)
    def movePointer(self, *a): pass
    def requestProperties(self, p): pass
    def getProperties(self): return types.SimpleNamespace(getForeground=lambda: True)
    def getFbProperties(self): return MagicMock()


class CamNode(MagicMock):
    _pos = Vec3(0, 0, 100)
    def getPos(self, *a): return Vec3(self._pos)
    def setPos(self, *a):
        self._pos = Vec3(*a) if len(a) == 3 else Vec3(a[0]) if a else self._pos


ENGINE_NAMES = {"render", "render2d", "aspect2d", "cam", "camLens", "loader", "taskMgr", "graphicsEngine", "buttonThrowers",
                "a2dTopLeft", "a2dTopRight", "a2dTopCenter", "a2dBottomLeft", "a2dBottomRight", "a2dBottomCenter",
                "a2dLeftCenter", "a2dRightCenter", "a2dTopLeft", "sfxManagerList", "musicManager", "pipe", "mouseWatcher"}
ENGINE_METHODS = {"disableMouse", "setFrameRateMeter", "setBackgroundColor", "accept", "ignore", "ignoreAll",
                  "userExit", "openMainWindow", "doMethodLater", "setSleep"}


class StubShowBase:
    """Provides only genuine Panda3D names; any other missing attribute raises, so typos in OUR code still fail."""
    def __init__(self):
        self._eng = {n: MagicMock(name=n) for n in ENGINE_NAMES}
        self._eng["buttonThrowers"] = [MagicMock()]
        self._eng["cam"].getRelativePoint = lambda ref, pt: Vec3(5, 50, 0)       # a point in front of the camera
        self._eng["camLens"].project = lambda rel, p2: True
        self.keys = Keys()
        self.win = Win()
        self.camera = CamNode()
        self.mouseWatcherNode = self.keys

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        eng = self.__dict__.get("_eng", {})
        if name in eng:
            return eng[name]
        if name in ENGINE_METHODS:
            return MagicMock(name=name)
        raise AttributeError(f"app has no attribute {name!r} (typo, or a Panda3D name missing from the stub)")

    aspect = 16 / 9

    def getAspectRatio(self): return self.aspect


sys.modules["direct.showbase.ShowBase"].ShowBase = StubShowBase

from mythicalbird import achievements as AC  # noqa: E402
from mythicalbird import cosmetics as CO  # noqa: E402
from mythicalbird import race as RC  # noqa: E402
from mythicalbird.birds import BIRDS  # noqa: E402
from mythicalbird.config import Settings  # noqa: E402
from mythicalbird.game import MythicalBirdApp  # noqa: E402
from mythicalbird.perf import EFFECT_SCALE  # noqa: E402

TASK = types.SimpleNamespace(cont="cont", done="done")


def frames(app, n, keys=()):
    app.keys.down = set(app.settings.keys[k] for k in keys)
    for _ in range(n):
        assert app.update(TASK) == "cont"


def press(app, action, n=3):
    frames(app, 1, [action])
    frames(app, n - 1, [])


def check(msg):
    print(" ok:", msg)


def main():
    app = MythicalBirdApp(Settings())
    check("app starts")
    from mythicalbird import config
    if config.unlocked():
        from mythicalbird.birds import playable_ids as _ids
        d = app.save.data
        assert d["coins"] >= 100_000_000 and set(d["unlocked_birds"]) == set(_ids()) and set(d["visited_regions"]) == {
            "hub", "fire", "ice", "wind", "grove"}, "unlocked edition starts with everything open"
        check("UNLOCKED edition: 100,000,000 coins, every bird, skin, trail and kingdom open")

    # -- every menu screen builds -----------------------------------------------------------
    m = app.menus
    screens = [("main", ()), ("modes", ()), ("credits", ()), ("confirm_new", ()), ("duel_setup", ()),
               ("race_setup", ()), ("survival_setup", ()), ("travel", ()), ("pause", ()),
               ("collection", (None, m.main)), ("achievements", (m.main,)), ("slots", (m.main,)),
               ("slots", (m.main, 1)), ("wardrobe", ())]
    for name, args in screens:
        getattr(m, name)(*args)
    for kind in CO.CATALOG:
        for sel in (None, CO.CATALOG[kind][1]["id"]):
            m.wardrobe(kind, "eagle", sel, back=m.main)
    for bid in BIRDS:
        m.collection(bid, m.main)
    m.mode_result("TEST", ["a", "b"], lambda: None, lambda: None)
    m.duel_result(True, ["x"])
    m.settings(m.main)
    check("all menu screens build")

    # -- hunt mode: fly, fight, pause, travel ------------------------------------------------
    app.start_game(new=True, hunt=True)
    assert app.state == "playing"
    frames(app, 30)
    frames(app, 60, ["forward", "ascend", "boost", "right"])
    for act in ("attack1", "attack2", "attack3", "defend", "special", "maneuver", "takeoff_land", "quick_menu", "lockon"):
        press(app, act)
    frames(app, 120, ["forward", "attack1"])
    check("hunt mode runs, all inputs handled")
    press(app, "pause", 4)
    assert app.state == "paused", app.state
    frames(app, 10)
    press(app, "pause", 4)
    assert app.state == "playing", app.state
    app.save.data["visited_regions"] = ["hub", "fire", "ice", "wind", "grove"]
    for rid in ("fire", "ice", "wind", "grove", "hub"):
        assert app.travel_to(rid) is True
        frames(app, 40, ["forward"])
        assert app.state == "playing"
    check("pause/resume and fast travel to every kingdom")

    # force boss + territory spawns by standing in each kingdom
    for rid in ("fire", "ice", "wind", "grove"):
        app.travel_to(rid)
        frames(app, 200, ["forward", "attack1", "attack2"])
    check("territories and bosses spawn and update")

    # player death and respawn
    app.player.hp = 0.5
    app.player.receive_damage(50, "Normal", app.combat.fx, app)
    frames(app, 300)
    assert app.state == "playing" and not app.player.dead
    check("death and respawn")

    # -- peaceful ------------------------------------------------------------------------------
    app.to_main_menu()
    assert app.state == "menu"
    frames(app, 20)
    app.start_game(new=False, hunt=False)
    assert app.peaceful
    t0 = app.tod
    frames(app, 300, ["forward"])
    assert app.tod > t0
    check("peaceful exploration + day/night")

    # -- duel ---------------------------------------------------------------------------------------
    app.to_main_menu()
    for foe in ("ember_hawk", "ice", "grove_warden"):
        app.duel_cfg.update(enemy=foe, player="eagle", arena="crown")
        app.start_duel()
        frames(app, 240, ["forward", "attack1"])
        assert app.duel is not None
        app.to_main_menu()
    app.start_duel()
    frames(app, 200)
    for e in list(app.enemies):                         # win a round, then lose a round
        e.receive_damage(9999, "Normal", app.combat.fx, app)
    frames(app, 400)
    check("duel rounds start, end and restart")
    app.to_main_menu()

    # -- racing: every track in both modes -----------------------------------------------------------
    for tid in RC.TRACK_ORDER:
        for mode in ("race", "trial"):
            app.race_cfg.update(track=tid, mode=mode, bird="eagle")
            app.start_race()
            frames(app, 260, ["forward", "boost"])
            assert app.race is not None
            app.to_main_menu()
    app.race_cfg.update(track="circuit", mode="trial")
    app.start_race()
    frames(app, 200)
    race = app.race
    for i, pt in enumerate(race.pts * race.track.laps):          # fly through every checkpoint
        app.player.pos = Vec3(*pt)
        frames(app, 2)
        if app.state == "result":
            break
    frames(app, 10)
    assert app.state == "result", app.state
    assert app.save.data["race_records"]["circuit"]["best"] is not None
    check("racing on all tracks; finishing records a time")
    app.to_main_menu()

    # -- survival ---------------------------------------------------------------------------------------
    app.survival_cfg.update(bird="eagle", arena="meadow")
    app.start_survival()
    frames(app, 400, ["forward", "attack1"])
    assert app.survival is not None
    for e in list(app.enemies):
        e.receive_damage(9999, "Normal", app.combat.fx, app)
    frames(app, 600)
    app.player.receive_damage(9999, "Normal", app.combat.fx, app)
    frames(app, 300)
    assert app.state == "result", app.state
    check("survival waves, clear and game over")
    app.to_main_menu()

    # -- progression -----------------------------------------------------------------------------------------
    app.save.data["coins"] = 5000
    assert app.unlock_bird("fire")[0] if isinstance(app.unlock_bird("fire"), tuple) else True
    for kind, items in CO.CATALOG.items():
        for it in items:
            ok, msg = app.buy_item(kind, it["id"])
            app.equip_item(kind, it["id"], "eagle")
    app.choose_bird("fire")
    frames(app, 5)
    app.start_game(new=False, hunt=True)
    frames(app, 120, ["forward", "attack1", "attack2", "attack3"])
    app.choose_bird("ice")
    frames(app, 60, ["forward"])
    check("bird swap, shop and cosmetics in play")
    app.save.data.update(enemies_defeated=100)
    app.check_achievements()
    frames(app, 200)
    app.switch_slot(2)
    app.start_game(new=True, hunt=True)
    frames(app, 30)
    app.to_main_menu()
    app.switch_slot(1)
    app.delete_slot(2)
    check("achievements and save slots")
    # -- the full roster inside the real game: every bird as the player, and as the opponent -----------------------------
    from mythicalbird.birds import playable_ids
    ids = playable_ids()
    app.save.data["unlocked_birds"] = list(ids)
    app.save.data["coins"] = 10 ** 9
    for bid in ids:
        m.collection(bid, m.main)
        m.wardrobe("skins", bid, None, back=m.main)
    for i, bid in enumerate(ids):
        foe = ids[(i + 7) % len(ids)]
        app.duel_cfg.update(player=bid, enemy=foe, arena=("meadow", "crown", "basin")[i % 3])
        app.start_duel()
        assert app.player.d.id == bid and app.enemies[0].d.id == foe
        frames(app, 100)                                          # countdown
        for act in ("attack1", "attack2", "attack3", "special", "defend", "attack3", "attack1"):
            press(app, act, 4)
            frames(app, 25, ["forward"])
        frames(app, 60, ["forward", "attack1", "ascend"])
        assert app.state == "playing" and app.duel is not None
        app.to_main_menu()
    check(f"all {len(ids)} birds fly and fight as player and opponent in the real game loop")
    app.start_game(new=False, hunt=True)
    for bid in ids:
        app.choose_bird(bid)
        frames(app, 12, ["forward"])
        assert app.player.d.id == bid
    app.to_main_menu()
    check("hot-swapping through the whole roster")

    # -- polish: settings tabs, debug overlay, shadows, effects quality, auto quality -----------------------------------
    for tab in ("Graphics", "Audio", "Gameplay", "Controls"):
        m.settings(m.main, tab)
    check("every settings tab builds")
    for aspect in (1.25, 4 / 3, 16 / 10, 21 / 9, 32 / 9):
        app.aspect = aspect
        for name, args in screens:
            getattr(m, name)(*args)
        m.achievements(m.main)
        m.settings(m.main, "Graphics")
    app.aspect = 16 / 9
    check("all menus build at 5:4, 4:3, 16:10, 21:9 and 32:9")
    app.start_game(new=False, hunt=True)
    frames(app, 30)
    app.toggle_debug(); assert app.debug_on
    CLOCK.dt = 1.0
    frames(app, 1)
    CLOCK.dt = 1 / 60
    frames(app, 90)
    shown = []
    app.debug_text.setText = lambda t: shown.append(t)
    app._debug_update()
    assert shown and all(w in shown[-1] for w in ("FPS", "1% low", "Quality", "Region", "Enemies")), shown
    app.toggle_debug(); assert not app.debug_on
    for lvl in ("Off", "Low", "High", "Off"):
        app.settings["shadows"] = lvl
        app.apply_shadows()
        assert app.world.shadow_level == lvl
    for lvl in ("Low", "Medium", "High"):
        app.settings["effects"] = lvl
        app.apply_effects_setting()
        assert app.combat.fx.scale == EFFECT_SCALE[lvl] and app.weather.density == EFFECT_SCALE[lvl]
    frames(app, 120, ["forward", "attack1", "attack2"])
    check("debug overlay, shadows and effects quality")
    # auto quality: slow frames lower it, fast frames bring it back (never above the chosen level)
    app.settings.values["fps_limit"] = 60
    app.settings["effects"] = "High"; app.apply_effects_setting()
    app.settings["auto_quality"] = True
    app.perf.raise_after = 3.0
    CLOCK.dt = 1 / 20
    frames(app, 20 * 14)
    assert app.quality < 2, (app.quality, app.state, app.settings["auto_quality"], app.settings["fps_limit"], app.perf.avg_fps(), app.perf._recent_fps(), app.perf.t, app.perf.last_change, app._perf_t)
    low = app.quality
    CLOCK.dt = 1 / 240
    frames(app, 240 * 14)
    assert app.quality > low and app.quality <= 2, (low, app.quality)
    CLOCK.dt = 1 / 20
    app.settings["auto_quality"] = False
    q = app.quality
    frames(app, 20 * 20)
    assert app.quality == q, "auto quality off must not change anything"
    CLOCK.dt = 1 / 60
    app.to_main_menu()
    check("auto quality lowers and restores effects")
    # -- the launcher: normal start, flags, and the crash path (report written, friendly box shown, exit code 1) --------
    import importlib
    from mythicalbird import release
    launcher = importlib.import_module("main")
    real_run = getattr(MythicalBirdApp, "run", None)        # the stub engine has no run loop
    MythicalBirdApp.run = lambda self: None
    assert launcher.main([]) == 0
    assert launcher.main(["--safe-mode", "--windowed"]) == 0
    assert launcher.main(["--reset-settings"]) == 0
    assert launcher.main(["--version"]) == 0 and launcher.main(["--help"]) == 0 and launcher.main(["--nope"]) == 2
    def boom(self): raise RuntimeError("deliberate test crash")
    MythicalBirdApp.run = boom
    shown = []
    real_box, release.show_error_box = release.show_error_box, lambda t, m: shown.append(m)
    before = set(release.log_dir().glob("crash_*.txt"))
    try:
        assert launcher.main([]) == 1
    finally:
        release.show_error_box = real_box
        if real_run is None:
            del MythicalBirdApp.run
        else:
            MythicalBirdApp.run = real_run
    new = set(release.log_dir().glob("crash_*.txt")) - before
    assert len(new) == 1 and "deliberate test crash" in new.pop().read_text() and shown and "crash_" in shown[0]
    check("launcher flags, safe mode and the crash-report path")
    assert app.vfx.enabled and app.vfx.errors == 0, "the effects layer must have run every frame without errors"
    check("shadows, wingtip ribbons and speed lines ran without errors")
    print("SMOKE TEST PASSED")


if __name__ == "__main__":
    main()
