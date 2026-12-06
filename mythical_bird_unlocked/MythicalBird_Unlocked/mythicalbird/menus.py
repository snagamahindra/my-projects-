"""Menus: main, game modes, collection, settings (+ key remapping), credits, pause."""
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame, DirectSlider
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import ButtonRegistry, ClockObject, TextNode, WindowProperties

from . import achievements as AC
from . import cosmetics as CO
from .arena import ARENAS, ARENA_NAMES
from .perf import LEVELS, fit_scale
from .postfx import LEVELS as PostFx_LEVELS
from .birds import BIRDS, CORE_ORDER, LEGEND_ORDER, playable_ids
from .models import BirdModel
from .config import (ACTION_LABELS, DEFAULT_KEYS, DIFFICULTIES, FPS_LIMITS, RESOLUTIONS,
                     pretty_key)
from .savegame import SaveGame

BTN_COLORS = ((0.13, 0.22, 0.34, 0.92), (0.30, 0.52, 0.74, 1), (0.22, 0.38, 0.56, 1), (0.1, 0.1, 0.12, 0.55))
TITLE_FG = (1.0, 0.86, 0.45, 1)
RENDER_DISTANCES = [800, 1200, 1800, 2500]
MSAA_LEVELS = [0, 2, 4, 8]


def button(parent, text, pos, command, w=0.5, args=(), enabled=True, scale=0.05):
    return DirectButton(parent=parent, text=text, text_scale=scale, text_fg=(1, 1, 1, 1),
                        text_pos=(0, -scale * 0.33), frameSize=(-w, w, -0.058, 0.058),
                        pos=(pos[0], 0, pos[1]), command=command, extraArgs=list(args),
                        relief=DGG.FLAT, frameColor=BTN_COLORS,
                        state=DGG.NORMAL if enabled else DGG.DISABLED)


def label(parent, text, pos, scale=0.045, fg=(1, 1, 1, 1), align=TextNode.ALeft, wordwrap=None):
    return OnscreenText(parent=parent, text=text, pos=pos, scale=scale, fg=fg, align=align,
                        shadow=(0, 0, 0, 0.7), wordwrap=wordwrap, mayChange=True)


def _hms(t):
    t = int(t)
    h, r = divmod(t, 3600)
    return f"{h}:{r // 60:02d}:{r % 60:02d}" if h else f"{r // 60}:{r % 60:02d}"


class Menus:
    def __init__(self, app):
        self.app = app
        self.screen = None
        self.frames = []
        self.capturing = None
        self.key_buttons = {}
        self.hint = None
        self.pause_hint = None
        self.preview = None            # rotating 3D bird in the collection screen
        self.preview_id = None
        self.preview_t = 0.0
        app.buttonThrowers[0].node().setButtonDownEvent("raw-button")
        app.accept("raw-button", self._raw_button)

    # -- plumbing ---------------------------------------------------------
    def clear(self):
        self._drop_preview()
        for f in self.frames:
            f.destroy()
        self.frames = []
        self.screen = None
        self.capturing = None
        self.key_buttons = {}

    def _panel(self, title, w=0.8, h=0.85, dim=False):
        self.clear()
        if dim:
            self.frames.append(DirectFrame(parent=self.app.aspect2d, frameColor=(0, 0, 0, 0.45),
                                           frameSize=(-3, 3, -2, 2)))
        p = DirectFrame(parent=self.app.aspect2d, frameColor=(0.03, 0.06, 0.11, 0.84),
                        frameSize=(-w, w, -h, h))
        p.setScale(fit_scale(w, self.app.getAspectRatio()))          # narrow screens: shrink wide panels to fit
        self.frames.append(p)
        label(p, title, (0, h - 0.14), 0.09, TITLE_FG, TextNode.ACenter)
        return p

    @property
    def open(self):
        return self.screen is not None

    # -- main menu --------------------------------------------------------
    def main(self):
        p = self._panel("MYTHICAL BIRD", 0.62, 1.0)
        p.reparentTo(self.app.a2dLeftCenter)
        p.setPos(0.75, 0, 0)
        self.screen = "main"
        label(p, "Explore the Skies. Discover the Legends. Rule the Elements.", (0, 0.74), 0.03,
              (0.85, 0.92, 1, 1), TextNode.ACenter)
        a = self.app
        has = SaveGame.exists(a.slot)
        items = [("Start Game", self.confirm_new if has else (lambda: a.start_game(new=True, hunt=True)), True),
                 ("Continue", lambda: a.start_game(new=False, hunt=True), has),
                 ("Game Modes", self.modes, True),
                 ("Bird Collection", lambda: self.collection(None, self.main), True),
                 ("Wardrobe", lambda: self.wardrobe(back=self.main), True),
                 ("Achievements", lambda: self.achievements(self.main), True),
                 (f"Save Slots  (slot {a.slot})", lambda: self.slots(self.main), True),
                 ("Settings", lambda: self.settings(self.main), True),
                 ("Credits", self.credits, True),
                 ("Exit", a.quit, True)]
        y = 0.58
        for text, cmd, en in items:
            button(p, text, (0, y), cmd, 0.42, enabled=en)
            y -= 0.145
        from . import config, release
        label(p, f"v{release.VERSION}   -   {release.edition_label().upper()}", (0, -0.92), 0.028,
              (1, 0.85, 0.4, 1) if config.unlocked() else (0.7, 0.75, 0.85, 1), TextNode.ACenter)

    def confirm_new(self):
        a = self.app
        p = self._panel("NEW GAME", 0.7, 0.45, dim=True)
        self.screen = "confirm_new"
        label(p, f"Slot {a.slot} already has progress.\nStarting a new game erases it.", (0, 0.2), 0.045,
              (1, 0.9, 0.7, 1), TextNode.ACenter)
        button(p, "Erase and start", (0, -0.05), lambda: a.start_game(new=True, hunt=True), 0.38)
        button(p, "Keep my save", (0, -0.22), self.main, 0.38)

    def modes(self):
        p = self._panel("GAME MODES", 1.2, 0.95)
        self.screen = "modes"
        a = self.app
        d = a.save.data
        button(p, "Mythical World - Hunt", (-0.6, 0.5), lambda: a.start_game(new=False, hunt=True), 0.45)
        label(p, "Five kingdoms, local birds, Wardens.", (-0.6, 0.41), 0.032, (0.8, 0.88, 1, 1), TextNode.ACenter)
        button(p, "Peaceful Exploration", (0.6, 0.5), lambda: a.start_game(new=False, hunt=False), 0.45)
        label(p, "No enemies. Day and night, wisps, perches.", (0.6, 0.41), 0.032, (0.8, 0.88, 1, 1), TextNode.ACenter)
        button(p, "One vs One Battle", (-0.6, 0.18), self.duel_setup, 0.45)
        label(p, "Best of three in an arena.", (-0.6, 0.09), 0.032, (0.8, 0.88, 1, 1), TextNode.ACenter)
        button(p, "Bird Racing", (0.6, 0.18), self.race_setup, 0.45)
        label(p, "Race AI or beat the clock for medals.", (0.6, 0.09), 0.032, (0.8, 0.88, 1, 1), TextNode.ACenter)
        button(p, "Survival Battle", (-0.6, -0.14), self.survival_setup, 0.45)
        label(p, "Endless waves. One life.", (-0.6, -0.23), 0.032, (0.8, 0.88, 1, 1), TextNode.ACenter)
        from .race import TRACKS, TRACK_ORDER, format_time
        rec = [f"Records   -   Survival best: {d['survival_best']} waves"]
        for tid in TRACK_ORDER:
            r = d["race_records"].get(tid)
            rec.append(f"{TRACKS[tid].name}: " + (f"{format_time(r['best'])}  {r['medal'] or ''}" if r and r["best"] else "-"))
        label(p, "\n".join(rec), (0.6, -0.1), 0.033, (1, 0.92, 0.7, 1), TextNode.ACenter)
        button(p, "Back", (0, -0.78), self.main, 0.3)

    # -- wardrobe ---------------------------------------------------------------------------
    def wardrobe(self, kind="skins", bird_id=None, sel=None, back=None, note=""):
        a = self.app
        d = a.save.data
        self._ward_back = back or getattr(self, "_ward_back", None) or self.main
        mine = self._my_birds()
        if bird_id not in mine:
            bird_id = a.player.d.id if a.player.d.id in mine else mine[0]
        p = self._panel("WARDROBE", 1.15, 0.95)
        p.reparentTo(a.a2dLeftCenter)
        p.setPos(1.18, 0, 0)
        self.screen = "wardrobe"
        for i, k in enumerate(CO.CATALOG):
            b = button(p, CO.KIND_LABEL[k], (-0.62 + i * 0.62, 0.74), lambda k=k: self.wardrobe(k, bird_id, None), 0.28)
            if k == kind:
                b["frameColor"] = ((0.35, 0.3, 0.1, 1),) * 4
        if kind == "skins":
            nxt = mine[(mine.index(bird_id) + 1) % len(mine)]
            button(p, f"Bird: {BIRDS[bird_id].name}  (click to change)", (0, 0.6),
                   lambda: self.wardrobe(kind, nxt, None), 0.5, scale=0.04)
        items = CO.CATALOG[kind]
        cur = CO.equipped(d, kind, bird_id)
        sel = sel or cur
        y = 0.45
        for it in items:
            status = "EQUIPPED" if it["id"] == cur else ("owned" if CO.owns(d, kind, it["id"]) else f"{it['cost']} coins")
            b = button(p, f"{it['name']}   -   {status}", (-0.45, y),
                       lambda i=it["id"]: self.wardrobe(kind, bird_id, i), 0.5, scale=0.04)
            if it["id"] == sel:
                b["frameColor"] = ((0.3, 0.45, 0.25, 1),) * 4
            y -= 0.085
        chosen = CO.item(kind, sel)
        if kind == "skins":
            self._show_preview(bird_id, sel)
        else:
            self._drop_preview()
            col = chosen.get("color") if kind == "trails" else None
            label(p, "Trails show behind your bird in flight.\nTakeoff/landing effects play when you leave\nor touch the ground."
                  if kind == "trails" else "Takeoff and landing effects play when you\nleave or touch the ground.",
                  (0.4, 0.3), 0.034, (0.85, 0.92, 1, 1), TextNode.ACenter)
            if col == "cycle":
                label(p, "Animated rainbow colours", (0.4, 0.15), 0.04, (1, 0.8, 1, 1), TextNode.ACenter)
        owned = CO.owns(d, kind, sel)
        equipped_now = sel == cur
        label(p, f"Coins: {a.save.coins}", (0.55, -0.45), 0.045, TITLE_FG)
        label(p, note or "Cosmetics are purely visual - they never change stats.", (0.55, -0.52), 0.03,
              (1, 0.8, 0.5, 1), TextNode.ACenter)

        def act():
            if owned:
                ok, msg = a.equip_item(kind, sel, bird_id)
            else:
                ok, msg = a.buy_item(kind, sel)
                if ok:
                    ok, msg = a.equip_item(kind, sel, bird_id)
                    msg = "Unlocked and equipped"
            self.wardrobe(kind, bird_id, sel, note=msg)

        if equipped_now:
            button(p, "Equipped", (0.55, -0.65), lambda: None, 0.3, enabled=False)
        elif owned:
            button(p, "Equip", (0.55, -0.65), act, 0.3)
        else:
            button(p, f"Buy ({chosen['cost']})", (0.55, -0.65), act, 0.3, enabled=a.save.coins >= chosen["cost"])
        button(p, "Back", (-0.78, -0.82), self._leave_wardrobe, 0.3)

    def _leave_wardrobe(self):
        self._drop_preview()
        self._ward_back()

    # -- achievements ---------------------------------------------------------------------------
    def achievements(self, back):
        a = self.app
        d = a.save.data
        p = self._panel("ACHIEVEMENTS", 1.35, 1.0)
        self.screen = "achievements"
        done = sum(1 for x in AC.ACHIEVEMENTS if x.id in d["achievements"])
        label(p, f"{done} / {len(AC.ACHIEVEMENTS)} unlocked", (0, 0.72), 0.04, TITLE_FG, TextNode.ACenter)
        y = 0.62
        for ach in AC.ACHIEVEMENTS:
            got = ach.id in d["achievements"]
            cur, tgt = AC.progress(d, ach)
            col = (0.6, 1, 0.7, 1) if got else (0.85, 0.88, 0.95, 1)
            label(p, f"[{'X' if got else ' '}] {ach.name}   {cur}/{tgt}   +{ach.reward}", (-1.25, y), 0.032, col, TextNode.ALeft)
            label(p, ach.desc, (0.0, y), 0.03, (0.7, 0.78, 0.9, 1), TextNode.ALeft)
            y -= 0.062
        button(p, "Back", (0, -0.9), back, 0.3)

    # -- save slots ---------------------------------------------------------------------------------
    def slots(self, back, armed=None):
        from .savegame import SLOTS
        a = self.app
        p = self._panel("SAVE SLOTS", 1.1, 0.8)
        self.screen = "slots"
        y = 0.45
        for n in range(1, SLOTS + 1):
            active = n == a.slot
            s = SaveGame.summary(n)
            if active and (s is not None or a.save.data["play_time"] > 0):     # show live data for the active slot
                dd = a.save.data
                s = {"coins": dd["coins"], "birds": len(dd["unlocked_birds"]), "play_time": dd["play_time"],
                     "cleared": len(dd["completed_regions"]), "achievements": len(dd["achievements"])}
            title = f"Slot {n}" + ("  (active)" if active else "")
            label(p, title, (-0.95, y + 0.03), 0.045, TITLE_FG if active else (0.9, 0.95, 1, 1), TextNode.ALeft)
            if s:
                label(p, f"{s['coins']} coins   {s['birds']} birds   {s['cleared']}/4 kingdoms cleared   "
                         f"{s['achievements']} achievements   {_hms(s['play_time'])} played", (-0.95, y - 0.03), 0.03,
                      (0.8, 0.88, 1, 1), TextNode.ALeft)
            else:
                label(p, "Empty", (-0.95, y - 0.03), 0.03, (0.65, 0.7, 0.8, 1), TextNode.ALeft)
            if not active:
                button(p, "Use", (0.55, y), lambda n=n: (a.switch_slot(n), self.slots(back)), 0.17, scale=0.04)
            if s:
                armed_here = armed == n
                button(p, "Really delete?" if armed_here else "Delete", (0.9, y),
                       (lambda n=n: (a.delete_slot(n), self.slots(back))) if armed_here else
                       (lambda n=n: self.slots(back, armed=n)), 0.28 if armed_here else 0.17, scale=0.04)
            y -= 0.22
        label(p, "Progress, cosmetics and achievements are stored per slot. 'Start Game' erases only the active slot.",
              (0, -0.35), 0.03, (0.8, 0.9, 1, 1), TextNode.ACenter)
        button(p, "Back", (0, -0.65), back, 0.3)

    # -- race / survival setup, generic result -------------------------------------------
    def _my_birds(self):
        a = self.app
        return [b for b in playable_ids() if b in a.save.data["unlocked_birds"]]

    def race_setup(self):
        from . import race as RC
        a = self.app
        cfg = a.race_cfg
        mine = self._my_birds()
        if cfg["bird"] not in mine:
            cfg["bird"] = mine[0]
        p = self._panel("BIRD RACING", 1.25, 0.85)
        self.screen = "race_setup"
        info = label(p, "", (0, -0.2), 0.036, (1, 0.92, 0.7, 1), TextNode.ACenter)

        def refresh(*_):
            tr = RC.TRACKS[cfg["track"]]
            pts = RC.resolve(tr.points, a.world.floor)
            g, s, b = RC.par_times(pts, tr.laps)
            r = a.save.data["race_records"].get(tr.id)
            best = f"Your best: {RC.format_time(r['best'])} {r['medal'] or ''}" if r and r["best"] else "No time set yet"
            info.setText(f"{tr.blurb}\n{tr.laps} lap(s)   Medal times: gold {RC.format_time(g)}  silver {RC.format_time(s)}"
                         f"  bronze {RC.format_time(b)}\n{best}")

        self._cycle_row(p, 0.45, "Mode", ["race", "trial"], cfg["mode"], lambda v: cfg.__setitem__("mode", v),
                        fmt=lambda v: "Race vs 3 AI" if v == "race" else "Time Trial")
        self._cycle_row(p, 0.30, "Track", list(RC.TRACK_ORDER), cfg["track"],
                        lambda v: (cfg.__setitem__("track", v), refresh()), fmt=lambda t: RC.TRACKS[t].name)
        self._cycle_row(p, 0.15, "Your bird", mine, cfg["bird"], lambda v: cfg.__setitem__("bird", v),
                        fmt=lambda b: BIRDS[b].name)
        self._cycle_row(p, 0.0, "AI skill", list(DIFFICULTIES), a.settings["difficulty"],
                        lambda v: a.settings.__setitem__("difficulty", v))
        refresh()
        label(p, "Fly through every ring in order. Pink rings give a speed boost. Attacks are disabled.",
              (0, -0.42), 0.032, (0.8, 0.9, 1, 1), TextNode.ACenter)
        button(p, "Start Race", (0, -0.58), a.start_race, 0.34)
        button(p, "Back", (0, -0.74), self.modes, 0.3)

    def survival_setup(self):
        a = self.app
        cfg = a.survival_cfg
        mine = self._my_birds()
        if cfg["bird"] not in mine:
            cfg["bird"] = mine[0]
        p = self._panel("SURVIVAL BATTLE", 1.25, 0.85)
        self.screen = "survival_setup"
        self._cycle_row(p, 0.45, "Your bird", mine, cfg["bird"], lambda v: cfg.__setitem__("bird", v),
                        fmt=lambda b: BIRDS[b].name + f" ({BIRDS[b].element})")
        self._cycle_row(p, 0.30, "Arena", [x["id"] for x in ARENAS], cfg["arena"], lambda v: cfg.__setitem__("arena", v),
                        fmt=lambda i: ARENA_NAMES[i])
        self._cycle_row(p, 0.15, "Difficulty", list(DIFFICULTIES), a.settings["difficulty"],
                        lambda v: a.settings.__setitem__("difficulty", v))
        label(p, f"Best: {a.save.data['survival_best']} waves cleared", (0, -0.05), 0.04, (1, 0.92, 0.7, 1),
              TextNode.ACenter)
        label(p, "Waves of hawks get tougher every round; every fifth wave brings a Warden.\n"
                 "Clearing a wave pays a bonus and restores 30% health. You have one life.\n"
                 "Milestone bonus every 5 waves.", (0, -0.25), 0.033, (0.8, 0.9, 1, 1), TextNode.ACenter)
        button(p, "Start Survival", (0, -0.5), a.start_survival, 0.34)
        button(p, "Back", (0, -0.68), self.modes, 0.3)

    def mode_result(self, title, lines, retry, setup):
        p = self._panel(title, 0.8, 0.8, dim=True)
        self.screen = "mode_result"
        label(p, "\n".join(lines), (0, 0.42), 0.04, (1, 0.95, 0.8, 1), TextNode.ACenter)
        button(p, "Retry", (0, -0.35), retry, 0.34)
        button(p, "Change Setup", (0, -0.52), setup, 0.34)
        button(p, "Main Menu", (0, -0.69), self.app.to_main_menu, 0.34)

    # -- duel setup / result ---------------------------------------------
    def travel(self):
        """Fast travel: the hub is always open; a kingdom unlocks the first time you fly into it."""
        from . import regions as R
        a = self.app
        p = self._panel("FAST TRAVEL", 0.75, 0.8, dim=True)
        self.screen = "travel"
        visited = a.save.data["visited_regions"]
        done = a.save.data["completed_regions"]
        y = 0.4
        for rid in R.REGION_ORDER:
            reg = R.REGIONS[rid]
            if rid in visited:
                tag = "  (cleared)" if rid in done else ""
                button(p, reg.name + tag, (0, y), lambda r=rid: a.travel_to(r), 0.5)
            else:
                label(p, "???  -  not yet discovered", (0, y - 0.015), 0.04, (0.6, 0.65, 0.75, 1), TextNode.ACenter)
            y -= 0.17
        label(p, "Fly into a kingdom to discover it.", (0, -0.52), 0.034, (0.7, 0.8, 0.9, 1), TextNode.ACenter)
        button(p, "Back", (0, -0.68), self.pause, 0.3)

    def duel_setup(self):
        a = self.app
        cfg = a.duel_cfg
        mine = [b for b, d in BIRDS.items() if d.implemented and not d.enemy_only
                and b in a.save.data["unlocked_birds"]]
        foes = playable_ids() + [b for b, d in BIRDS.items() if d.implemented and d.enemy_only]
        if cfg["player"] not in mine:
            cfg["player"] = mine[0]
        p = self._panel("ONE VS ONE", 1.25, 0.85)
        self.screen = "duel_setup"
        self._cycle_row(p, 0.45, "Your bird", mine, cfg["player"], lambda v: cfg.__setitem__("player", v),
                        fmt=lambda b: BIRDS[b].name + f" ({BIRDS[b].element})")
        self._cycle_row(p, 0.30, "Opponent", foes, cfg["enemy"], lambda v: cfg.__setitem__("enemy", v),
                        fmt=lambda b: BIRDS[b].name + f" ({BIRDS[b].element})")
        arena_ids = [x["id"] for x in ARENAS]
        self._cycle_row(p, 0.15, "Arena", arena_ids, cfg["arena"], lambda v: cfg.__setitem__("arena", v),
                        fmt=lambda i: ARENA_NAMES[i])
        self._cycle_row(p, 0.0, "Difficulty", list(DIFFICULTIES), a.settings["difficulty"],
                        lambda v: a.settings.__setitem__("difficulty", v))
        label(p, "Elements matter: Fire beats Nature, Ice beats Wind, Water beats Fire,\n"
                 "Lightning beats Water, Light and Dark counter each other, Rock resists Lightning.",
              (0, -0.2), 0.034, (0.8, 0.9, 1, 1), TextNode.ACenter)
        button(p, "Start Duel", (0, -0.45), a.start_duel, 0.34)
        button(p, "Back", (0, -0.65), self.modes, 0.3)

    def duel_result(self, won, lines):
        p = self._panel("VICTORY" if won else "DEFEAT", 0.7, 0.7, dim=True)
        self.screen = "duel_result"
        a = self.app
        label(p, "\n".join(lines), (0, 0.3), 0.045, (1, 0.95, 0.8, 1), TextNode.ACenter)
        button(p, "Rematch", (0, -0.0), a.start_duel, 0.34)
        button(p, "Change Setup", (0, -0.17), a.to_duel_setup, 0.34)
        button(p, "Main Menu", (0, -0.34), a.to_main_menu, 0.34)

    def credits(self):
        p = self._panel("CREDITS", 0.8, 0.7)
        self.screen = "credits"
        label(p, "MYTHICAL BIRD - vertical slice\n\nDesign & code: generated from the project specification\n"
                 "Engine: Panda3D - a free, open-source 3D engine (BSD licence)\nLanguage: Python\n"
                 "Bloom and ambient occlusion: Panda3D's built-in CommonFilters\n"
                 "All models, sounds and music are procedurally\ngenerated - no third-party assets.",
              (0, 0.3), 0.04, align=TextNode.ACenter)
        button(p, "Back", (0, -0.5), self.main, 0.3)

    # -- collection -------------------------------------------------------
    def _drop_preview(self):
        if self.preview is not None:
            self.preview.root.removeNode()
        self.preview, self.preview_id = None, None

    def _show_preview(self, bird_id, skin_id=None):
        """Rotating 3D bird parented to the camera, placed under the right-hand side of the screen."""
        self._drop_preview()
        b = BIRDS[bird_id]
        if not b.implemented:
            return
        from panda3d.core import Point2, Point3
        app = self.app
        near, far = Point3(), Point3()
        ndc_x = 1.15 / max(app.getAspectRatio(), 0.5)
        app.camLens.extrude(Point2(ndc_x, 0.05), near, far)
        d = far - near
        d.normalize()
        skin = skin_id or CO.equipped(app.save.data, "skins", bird_id)
        self.preview = BirdModel(CO.skin_palette(b.palette, skin), b.wingspan, b.size, style=b.style)
        self.preview.root.reparentTo(app.camera)
        self.preview.root.setPos(d * (7.5 / max(b.wingspan, 0.8)))
        self.preview_id = bird_id
        self.preview_t = 0.0

    def update(self, dt):
        """Called every frame by the app: animates the collection preview."""
        if self.preview is None:
            return
        import math
        self.preview_t += dt
        self.preview.animate(self.preview_t * 2.4, 14, glide_bias=10)
        self.preview.root.setHpr(self.preview_t * 28.0, 12, 0)

    def collection(self, selected=None, back=None):
        a = self.app
        data = a.save.data
        if selected is None:
            selected = data["selected_bird"]
        self._back_collection = back or getattr(self, "_back_collection", None) or self.main
        back = self._back_collection
        p = self._panel("BIRD COLLECTION", 1.15, 0.9)
        p.reparentTo(a.a2dLeftCenter)
        p.setPos(1.18, 0, 0)
        self.screen = "collection"
        unlocked = data["unlocked_birds"]
        if BIRDS[selected].enemy_only:
            selected = "eagle"
        tier = BIRDS[selected].tier
        for i, (name, order, tname) in enumerate((("Core (13)", CORE_ORDER, "core"),
                                                  ("Legendary (8)", LEGEND_ORDER, "legendary"))):
            tb = button(p, name, (-0.93 + i * 0.5, 0.66), lambda o=order: self.collection(o[0], back), 0.22, scale=0.036)
            if tname == tier:
                tb["frameColor"] = ((0.35, 0.3, 0.1, 1),) * 4
        y = 0.52
        for bid in (CORE_ORDER if tier == "core" else LEGEND_ORDER):
            bd = BIRDS[bid]
            tag = ""
            if bid == data["selected_bird"]:
                tag = "  *"
            elif bid not in unlocked:
                tag = "  (L)"
            btn = button(p, bd.name + tag, (-0.74, y), self.collection, 0.34, args=[bid, back], scale=0.032)
            if bid == selected:
                btn["frameColor"] = ((0.35, 0.3, 0.1, 1),) * 4
            y -= 0.075
        b = BIRDS[selected]
        owned = selected in unlocked
        label(p, b.name, (-0.38, 0.55), 0.075, TITLE_FG)
        label(p, f"Element: {b.element}" + (f"   -   {b.tagline}" if b.tagline else ""), (-0.38, 0.46), 0.04,
              (0.8, 0.9, 1, 1))
        label(p, b.description, (-0.38, 0.38), 0.038, wordwrap=26)
        if b.implemented:
            self._show_preview(selected)
            label(p, f"Health {int(b.max_health)}    Energy {int(b.max_stamina)}\n"
                     f"Cruise speed {int(b.glide_speed)}    Top speed {int(b.max_speed)}\n"
                     f"Turn rate {int(b.turn_rate)}    Stall speed {int(b.stall_speed)}",
                  (-0.38, 0.1), 0.04)
            label(p, "Abilities", (-0.38, -0.12), 0.045, TITLE_FG)
            label(p, "\n".join(f"{i+1}. {at.name} - {at.description}" for i, at in enumerate(b.attacks)),
                  (-0.38, -0.2), 0.033, wordwrap=36)
        else:
            self._drop_preview()
            label(p, f"Locked - {b.unlock_cost} coins\nThis bird arrives in a later development phase.",
                  (-0.38, 0.1), 0.04, (1, 0.8, 0.5, 1))
        st = data["bird_stats"].get(selected, {})
        if b.implemented and owned:
            label(p, f"Defeated {int(st.get('kills', 0))}   Flight time {_hms(st.get('flight_time', 0))}\n"
                     f"Duels won {int(st.get('duels_won', 0))}   Races won {int(st.get('races_won', 0))}   "
                     f"Survival best {int(st.get('survival_best', 0))}", (-0.38, -0.56), 0.032, (0.85, 0.95, 1, 1))
        label(p, "*  selected      (L)  locked", (-0.9, -0.5), 0.028, (0.75, 0.8, 0.9, 1), TextNode.ALeft)
        label(p, f"Coins: {a.save.coins}", (0.55, -0.45), 0.045, TITLE_FG)
        self.collection_hint = label(p, "", (0.55, -0.52), 0.034, (1, 0.8, 0.5, 1), TextNode.ACenter)
        if owned and b.implemented:
            is_sel = data["selected_bird"] == selected
            button(p, "Selected" if is_sel else "Select", (0.55, -0.65),
                   lambda: self._select_bird(selected, back), 0.28, enabled=not is_sel)
        elif b.implemented:
            can = a.save.coins >= b.unlock_cost
            button(p, f"Unlock ({b.unlock_cost})", (0.55, -0.65),
                   lambda: self._unlock_bird(selected, back), 0.28, enabled=can)
            if not can:
                self.collection_hint.setText(f"Need {b.unlock_cost - a.save.coins} more coins")
        else:
            button(p, "Coming later", (0.55, -0.65), lambda: None, 0.28, enabled=False)
        button(p, "Back", (-0.78, -0.75), self._leave_collection, 0.3)

    def _leave_collection(self):
        self._drop_preview()
        self._back_collection()

    def _select_bird(self, bird_id, back):
        if self.app.choose_bird(bird_id):
            self.collection(bird_id, back)
        elif self.app._special_mode():
            self.collection_hint.setText("Birds cannot be switched during a match")

    def _unlock_bird(self, bird_id, back):
        if self.app.unlock_bird(bird_id):
            self.collection(bird_id, back)

    # -- settings ---------------------------------------------------------
    def settings(self, back, tab="Graphics"):
        p = self._panel("SETTINGS", 1.25, 0.88, dim=back == self.pause)
        self.screen = "settings"
        self._back = back
        s = self.app.settings
        x = -0.93
        for t in ("Graphics", "Audio", "Gameplay", "Controls"):
            b = button(p, t, (x, 0.58), self.settings, 0.2, args=[back, t], scale=0.042)
            if t == tab:
                b["frameColor"] = ((0.35, 0.3, 0.1, 1),) * 4
            x += 0.48
        getattr(self, "_tab_" + tab.lower())(p)
        self.hint = label(p, "", (0, -0.62), 0.036, (1, 0.8, 0.5, 1), TextNode.ACenter)
        button(p, "Back", (0, -0.76), lambda: self._leave_settings(back), 0.3)

    def _leave_settings(self, back):
        self.app.settings.save()
        back()

    def _cycle_row(self, p, y, text, options, current, apply, fmt=str, note=""):
        label(p, text, (-0.95, y + 0.0), 0.045)
        idx = [options.index(current) if current in options else 0]
        b = button(p, fmt(options[idx[0]]), (0.45, y + 0.015), None, 0.38, scale=0.042)

        def click():
            idx[0] = (idx[0] + 1) % len(options)
            b["text"] = fmt(options[idx[0]])
            apply(options[idx[0]])
            if note and self.hint:
                self.hint.setText(note)
        b["command"] = click
        return b

    def _slider_row(self, p, y, text, value, apply):
        label(p, text, (-0.95, y), 0.045)
        val = label(p, f"{int(value * 100)}%", (0.88, y), 0.04)
        sl = DirectSlider(parent=p, range=(0, 1), value=value, pageSize=0.1, scale=0.38, pos=(0.35, 0, y + 0.015),
                          frameColor=(0.15, 0.2, 0.3, 1), thumb_frameColor=(0.9, 0.75, 0.3, 1))

        def changed():
            v = sl["value"]
            val.setText(f"{int(v * 100)}%")
            apply(v)
        sl["command"] = changed

    def _tab_graphics(self, p):
        s, a = self.app.settings, self.app
        y = 0.45
        step = 0.1
        rows = [
            ("Resolution", [tuple(r) for r in RESOLUTIONS], tuple(s["resolution"]),
             lambda v: (s.__setitem__("resolution", list(v)), a.apply_window()), lambda v: f"{v[0]} x {v[1]}", ""),
            ("Display mode", [False, True], s["fullscreen"],
             lambda v: (s.__setitem__("fullscreen", v), a.apply_window()), lambda v: "Fullscreen" if v else "Windowed", ""),
            ("Anti-aliasing (restart)", MSAA_LEVELS, s["msaa"], lambda v: s.__setitem__("msaa", v),
             lambda v: "Off" if not v else f"MSAA {v}x", "Takes effect next launch."),
            ("V-Sync (restart)", [True, False], s["vsync"], lambda v: s.__setitem__("vsync", v),
             lambda v: "On" if v else "Off", "Takes effect next launch."),
            ("Frame-rate limit", FPS_LIMITS, s["fps_limit"],
             lambda v: (s.__setitem__("fps_limit", v), a.apply_fps()), lambda v: f"{v} FPS", ""),
            ("Render distance", RENDER_DISTANCES, s["render_distance"],
             lambda v: (s.__setitem__("render_distance", v), a.apply_render_distance()), lambda v: f"{v} m", ""),
            ("Shadow quality", ["Off", "Low", "High"], s["shadows"],
             lambda v: (s.__setitem__("shadows", v), a.apply_shadows()), str,
             "Sun shadows are experimental: switch off if you see artefacts or low frame rates."),
            ("Effects quality", LEVELS, s["effects"],
             lambda v: (s.__setitem__("effects", v), a.apply_effects_setting()), str,
             "Particles, weather density and view distance."),
            ("Auto quality", [True, False], s["auto_quality"], lambda v: s.__setitem__("auto_quality", v),
             lambda v: "On" if v else "Off", "Lowers effects automatically if the frame rate stays low."),
            ("Visual effects", PostFx_LEVELS, s["post_fx"],
             lambda v: (s.__setitem__("post_fx", v), a.apply_postfx()), str,
             "Bloom glow / ambient occlusion. Needs a capable GPU. F4 toggles; Off if the screen goes black."),
        ]
        for text, options, current, apply, fmt, note in rows:
            self._cycle_row(p, y, text, options, current, apply, fmt, note)
            y -= step
        label(p, "There is no texture-quality option: this build uses vertex colours, not image textures.   F3 shows performance.",
              (0, y - 0.01), 0.028, (0.7, 0.75, 0.85, 1), TextNode.ACenter)

    def _tab_audio(self, p):
        s, a = self.app.settings, self.app
        y = 0.35
        for key, text in (("master", "Master volume"), ("music", "Music volume"),
                          ("sfx", "Sound effects"), ("env", "Environment volume")):
            self._slider_row(p, y, text, s[key],
                             lambda v, k=key: (s.__setitem__(k, v), a.audio.apply_volumes()))
            y -= 0.14

    def _tab_gameplay(self, p):
        s = self.app.settings
        y = 0.4
        self._slider_row(p, y, "Camera sensitivity", min(1.0, s["cam_sens"] / 2.0),
                         lambda v: s.__setitem__("cam_sens", max(0.1, v * 2.0)))
        y -= 0.13
        self._slider_row(p, y, "Flight sensitivity", min(1.0, s["flight_sens"] / 2.0),
                         lambda v: s.__setitem__("flight_sens", max(0.2, v * 2.0)))
        y -= 0.13
        self._cycle_row(p, y, "Invert camera (vertical)", [False, True], s["invert_cam"],
                        lambda v: s.__setitem__("invert_cam", v), lambda v: "Inverted" if v else "Normal")
        y -= 0.11
        self._cycle_row(p, y, "Flight assistance", [True, False], s["flight_assist"],
                        lambda v: s.__setitem__("flight_assist", v), lambda v: "On (auto-glide)" if v else "Off")
        y -= 0.11
        self._cycle_row(p, y, "Difficulty", DIFFICULTIES, s["difficulty"],
                        lambda v: s.__setitem__("difficulty", v), str, "Applies to the next enemy that spawns.")
        y -= 0.11
        label(p, "Mouse: move to look around; the camera recentres behind the bird after a moment.",
              (0, y - 0.02), 0.032, (0.7, 0.75, 0.85, 1), TextNode.ACenter)

    def _tab_controls(self, p):
        s = self.app.settings
        actions = list(ACTION_LABELS)
        half = (len(actions) + 1) // 2
        for i, act in enumerate(actions):
            col, row = divmod(i, half)
            x = -1.12 + col * 1.15
            y = 0.42 - row * 0.1
            label(p, ACTION_LABELS[act], (x, y), 0.04)
            b = button(p, pretty_key(s.keys[act]), (x + 0.82, y + 0.014), self._begin_capture, 0.22,
                       args=[act], scale=0.036)
            self.key_buttons[act] = b
        button(p, "Restore defaults", (0.75, -0.5), self._restore_keys, 0.3, scale=0.04)
        label(p, "Click a key, then press the new key (Esc cancels). Duplicate keys are rejected.",
              (-1.12, -0.5), 0.03, (0.7, 0.75, 0.85, 1))

    def _begin_capture(self, action):
        if self.capturing:
            self.key_buttons[self.capturing]["text"] = pretty_key(self.app.settings.keys[self.capturing])
        self.capturing = action
        self.key_buttons[action]["text"] = "press key..."
        self.hint.setText(f"Rebinding: {ACTION_LABELS[action]}")

    def _raw_button(self, name):
        if not self.capturing or self.screen != "settings":
            return
        if name.startswith("mouse") or name.startswith("wheel") or name in ("raw-button",):
            return
        act = self.capturing
        s = self.app.settings
        if name == "escape":
            self.key_buttons[act]["text"] = pretty_key(s.keys[act])
            self.hint.setText("Cancelled")
            self.capturing = None
            self.app.swallow_escape = True
            return
        if ButtonRegistry.ptr().findButton(name).getName() != name:
            self.hint.setText(f"'{name}' can't be used as a key")
            return
        owner = s.key_owner(name, ignore=act)
        if owner:
            self.hint.setText(f"{pretty_key(name)} is already used by '{ACTION_LABELS[owner]}'")
            return
        s.keys[act] = name
        self.key_buttons[act]["text"] = pretty_key(name)
        self.hint.setText(f"{ACTION_LABELS[act]} -> {pretty_key(name)}")
        self.capturing = None
        s.save()
        self.app.hud.refresh_keys()

    def _restore_keys(self):
        self.app.settings.reset_keys()
        for act, b in self.key_buttons.items():
            b["text"] = pretty_key(self.app.settings.keys[act])
        self.capturing = None
        self.hint.setText("Default controls restored")
        self.app.settings.save()
        self.app.hud.refresh_keys()

    # -- pause ------------------------------------------------------------
    def pause(self):
        p = self._panel("PAUSED", 0.5, 1.05, dim=True)
        self.screen = "pause"
        a = self.app
        y = 0.58
        items = [("Resume", a.resume), ("Bird Collection", lambda: self.collection(None, self.pause)),
                 ("Wardrobe", lambda: self.wardrobe(back=self.pause)),
                 ("Achievements", lambda: self.achievements(self.pause))]
        if not a._special_mode():
            items.append(("Fast Travel", self.travel))
        for text, cmd in (*items,
                          ("Save Game", a.manual_save),
                          ("Settings", lambda: self.settings(self.pause)),
                          ("Main Menu", a.to_main_menu), ("Exit Game", a.quit)):
            button(p, text, (0, y), cmd, 0.34)
            y -= 0.135
        self.pause_hint = label(p, "", (0, -0.82), 0.04, (0.7, 1, 0.7, 1), TextNode.ACenter)
