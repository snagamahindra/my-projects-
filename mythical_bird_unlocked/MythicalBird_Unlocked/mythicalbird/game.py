"""Main application: state machine (menu / playing / paused) and game loop."""
import math
import random

from direct.gui.OnscreenText import OnscreenText
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (AntialiasAttrib, ClockObject, NodePath, Point3, TextNode, Vec3, WindowProperties)

from . import achievements as AC
from .release import log as release_log
from . import cosmetics as CO
from . import exploration as EX
from . import race as RC
from . import regions as R
from . import survival as SV
from .ambient import Flock
from .audio import AudioManager
from .combat import CombatSystem, angle_diff
from .controls import CameraRig, InputManager
from .enemy import EnemyBird
from .arena import Duel, build_arenas
from .birds import BIRDS, DIFFICULTY, ENEMY_POOL, FLOCK_PALETTES, playable_ids
from .flight import InputState, PlayerBird
from .hud import HUD
from .menus import Menus
from .perf import EFFECT_SCALE, LEVELS, VIEW_SCALE, PerfMonitor
from .postfx import PostFx
from .vfx import Vfx
from .models import BirdModel, MeshBuilder, make_arena_ring, make_gate, make_orb
from .savegame import SaveGame
from .weather import Weather
from .world import World

LANDMARKS = [
    ("Eagle's Perch", (-210, 180), 25),
    ("Hidden Lake", (310, -260), 25),
    ("Whispering Cairn", (-420, -310), 40),
    ("Sun Ridge", (120, 470), 40),
]
ENEMY_HOME = Vec3(260, 240, 0)
RESPAWN_DELAY = 25.0
AUTOSAVE_EVERY = 60.0


class MythicalBirdApp(ShowBase):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.disableMouse()
        self.setFrameRateMeter(False)
        self.swallow_escape = False
        self.state = "loading"
        loading = OnscreenText(text="MYTHICAL BIRD\nLoading the skies...", scale=0.09, fg=(1, 1, 1, 1),
                               shadow=(0, 0, 0, 1))
        self.graphicsEngine.renderFrame()
        self.graphicsEngine.renderFrame()

        if settings["msaa"]:
            self.render.setAntialias(AntialiasAttrib.MAuto)
        self.world = World(self)
        self.slot = self.settings["slot"]
        self.save = SaveGame.load(self.slot)
        self.ach_queue, self._ach_t = [], 0.0
        self.audio = AudioManager(self, settings)
        self.combat = CombatSystem(self)
        sel = self.save.data.get("selected_bird", "eagle")
        if sel not in BIRDS or not BIRDS[sel].implemented or sel not in self.save.data["unlocked_birds"]:
            sel = "eagle"
        self.player = PlayerBird(self, sel)
        self.input = InputManager(self)
        self.camrig = CameraRig(self)
        self.hud = HUD(self)
        self.menus = Menus(self)
        self.enemies = []
        self.flocks = [Flock(self, c, 9, i) for i, c in enumerate(((0, 0), (-300, 120), (240, -180)))]
        for i, rid in enumerate(("fire", "ice", "wind", "grove")):          # ordinary birds of each kingdom
            lx, ly = R.REGIONS[rid].lair
            self.flocks.append(Flock(self, (lx + 60, ly - 40), 10, 10 + i, FLOCK_PALETTES[rid]))
        self.weather = Weather(self)
        self.region_id = "hub"
        self.weights = R.weights(0, 0)
        self.landmark_nodes = self._make_landmarks()
        self.hunt = True
        self.duel = None                 # Duel rules object while a one-vs-one match is running
        self.duel_cfg = {"player": "eagle", "enemy": "ember_hawk", "arena": "meadow"}
        self.duel_wait = 0.0             # countdown before a round starts
        self.duel_end_t = 0.0            # pause after a round ends
        self.arena = None
        self.arena_node = None
        self.arenas = build_arenas(self.world.grid) if hasattr(self.world, "grid") else {}
        self.respawn_t = 0.0
        self.death_t = 0.0
        self.autosave_t = 0.0
        self.clock_t = 0.0
        self.rng = random.Random()
        self.tod = R.DEFAULT_TIME            # time of day (only Peaceful Exploration advances it)
        self.peaceful = False
        self.race = None
        self.race_cfg = {"track": "circuit", "bird": "eagle", "mode": "race"}
        self.race_ai, self.race_nodes, self.race_gates, self.race_boosts = [], [], [], []
        self._race_count, self._race_idx = -1, -1
        self.survival = None
        self.survival_cfg = {"bird": "eagle", "arena": "crown"}
        self.survival_end_t = 0.0
        self._make_exploration()
        self.apply_fps()
        self.perf = PerfMonitor()
        self.quality = LEVELS.index(settings["effects"])
        self.debug_on = False
        self.debug_text = OnscreenText(parent=self.a2dTopLeft, text="", pos=(0.05, -0.62), scale=0.038,
                                       fg=(0.7, 1, 0.7, 1), shadow=(0, 0, 0, 1), align=TextNode.ALeft, mayChange=True)
        self.debug_text.hide()
        self.accept("f3", self.toggle_debug)
        self.accept("f4", self.toggle_postfx)
        self.postfx = PostFx(self, log=release_log)
        self.vfx = Vfx(self)
        self.apply_render_distance()
        self.apply_shadows()
        self.apply_postfx(announce=False)
        self._perf_t = 0.0

        self.player.reset(Vec3(0, -150, 95), 0)
        self.camrig.snap(self.player)
        loading.destroy()
        self.input.capture(False)
        self.menus.main()
        self.state = "menu"
        self.taskMgr.add(self.update, "game-update")

    # -- window / settings --------------------------------------------------
    def apply_window(self):
        w, h = self.settings["resolution"]
        props = WindowProperties()
        props.setSize(int(w), int(h))
        props.setFullscreen(bool(self.settings["fullscreen"]))
        self.win.requestProperties(props)

    def apply_fps(self):
        clock = ClockObject.getGlobalClock()
        clock.setMode(ClockObject.MLimited)
        clock.setFrameRate(float(self.settings["fps_limit"]))

    def apply_render_distance(self):
        self.apply_quality()

    def apply_quality(self):
        """Apply the current effects-quality level: particle counts, weather density and view distance."""
        name = LEVELS[self.quality]
        if hasattr(self, "combat"):
            self.combat.fx.scale = EFFECT_SCALE[name]
        if hasattr(self, "weather"):
            self.weather.density = EFFECT_SCALE[name]
        self.world.set_render_distance(int(self.settings["render_distance"] * VIEW_SCALE[name]))

    def _auto_quality(self):
        """Once a second while flying: lower effects/view distance if the frame rate stays low (and restore later)."""
        if self.state != "playing" or not self.settings["auto_quality"]:
            return
        target = min(self.settings["fps_limit"] or 60, 60)
        new = self.perf.advise(target, self.quality, LEVELS.index(self.settings["effects"]))
        if new != self.quality:
            lowered = new < self.quality
            self.quality = new
            self.apply_quality()
            self.hud.notify(("Graphics adjusted for performance: " if lowered else "Graphics quality restored: ")
                            + LEVELS[new], (0.8, 0.9, 1, 1))

    def apply_effects_setting(self):
        """The player chose an effects level: that is the new baseline (auto quality may go below it)."""
        self.quality = LEVELS.index(self.settings["effects"])
        self.perf.reset()
        self.apply_quality()

    def apply_shadows(self):
        if not self.world.set_shadows(self.settings["shadows"]):
            self.settings["shadows"] = "Off"

    def apply_postfx(self, announce=True):
        """Apply the Visual effects setting; if the GPU cannot do it, fall back to Off and say so."""
        want = self.settings["post_fx"]
        if not self.postfx.set_level(want):
            self.settings["post_fx"] = "Off"
            if announce and hasattr(self, "hud"):
                self.hud.notify("Visual effects are not supported on this graphics card - turned off", (1, 0.7, 0.5, 1))

    def toggle_postfx(self):
        """F4: panic button / quick compare for the bloom and ambient-occlusion effects."""
        level = self.postfx.toggle(self.settings["post_fx"] if self.settings["post_fx"] != "Off" else "Bloom")
        if hasattr(self, "hud"):
            self.hud.notify(f"Visual effects: {level}", (0.8, 0.9, 1, 1))

    def _shadow_entities(self):
        out = [(id(e), e.pos, 2.4 * e.d.size) for e in self.enemies if not e.dead]
        out += [(id(r["ai"]), Vec3(*r["ai"].pos), 2.4 * r["model"].base_size) for r in self.race_ai]
        return out

    def toggle_debug(self):
        self.debug_on = not self.debug_on
        (self.debug_text.show if self.debug_on else self.debug_text.hide)()

    def _debug_update(self):
        p, pf = self.player, self.perf
        self.debug_text.setText(
            f"FPS {pf.avg_fps():5.1f}   1% low {pf.low_fps():5.1f}   frame {pf.frame_ms():4.1f} ms\n"
            f"Quality {LEVELS[self.quality]}{' (auto)' if self.settings['auto_quality'] else ''}   "
            f"shadows {self.world.shadow_level}\n"
            f"Enemies {len(self.enemies)}   Projectiles {len(self.combat.projectiles)}   "
            f"Sparks {len(self.combat.fx.sparks)}\n"
            f"Region {self.region_id}   Time {R.clock_string(self.tod)}   Alt {p.altitude:.0f}")

    def windowEvent(self, win):
        """Keep ShowBase's own handling (resize, close) and auto-pause on focus loss."""
        super().windowEvent(win)
        if self.win and self.state == "playing":
            if not self.win.getProperties().getForeground():
                self.pause()

    # -- landmarks (exploration rewards) -------------------------------------
    def _make_landmarks(self):
        nodes = []
        for name, (x, y), coins in LANDMARKS + R.REGION_LANDMARKS:
            mb = MeshBuilder()
            mb.ellipsoid((0, 0, 0), (2.2, 2.2, 2.2), (1.0, 0.9, 0.4, 0.85), seg=10, rings=6)
            n = mb.build("landmark")
            n.setLightOff()
            n.setTransparency(1)
            n.reparentTo(self.render)
            n.setPos(x, y, self.world.floor(x, y) + 14)
            nodes.append([name, n, coins, Vec3(x, y, self.world.floor(x, y) + 14)])
        return nodes

    def _check_landmarks(self):
        for lm in self.landmark_nodes:
            name, n, coins, pos = lm
            n.setZ(pos.z + 1.2 * math.sin(self.clock_t * 2 + pos.x))
            n.setH(self.clock_t * 40)
            if name in self.save.data["discovered_locations"]:
                n.hide()
                continue
            if (self.player.pos - pos).length() < 14:
                self.save.data["discovered_locations"].append(name)
                self.save.add_coins(coins)
                self.audio.play("coin")
                self.hud.notify(f"Discovered: {name}   +{coins} coins", (1, 0.9, 0.4, 1))
                self.save.save()
                n.hide()

    # -- game flow --------------------------------------------------------------
    def start_game(self, new=True, hunt=True):
        if new or not SaveGame.exists(self.slot):
            self.save = SaveGame(self.slot)
        else:
            self.save = SaveGame.load(self.slot)
        for name, n, c, p in self.landmark_nodes:
            n.show()
        sel = self.save.data["selected_bird"]
        if sel not in BIRDS or not BIRDS[sel].implemented:
            sel = self.save.data["selected_bird"] = "eagle"
        self.leave_special()
        self.set_player_bird(sel)
        self.hunt = hunt
        self.peaceful = not hunt
        self.tod = 0.30 if self.peaceful else R.DEFAULT_TIME
        self._exploration_show(self.peaceful)
        self.menus.clear()
        self.clear_enemies()
        self.combat.clear()
        self.player.reset(Vec3(0, -60, 45), 0)
        self.camrig.snap(self.player)
        self.state = "playing"
        self.input.capture(True)
        self.hud.show()
        self.region_id = "hub"
        self.hud.show_region(R.REGIONS["hub"].name, "Skyroost Hub" if hunt else "Peaceful Exploration")
        self.death_t = 0.0
        self.hud.show_death(False)
        self.respawn_t = 0.0
        self.autosave_t = 0.0
        if hunt:
            self.spawn_enemy()
        self.save.save()

    # -- bird selection / unlocking ----------------------------------------------
    def set_player_bird(self, bird_id, force=False):
        """Swap the player's bird in place, keeping position, heading and health fraction."""
        old = self.player
        if old.d.id == bird_id and not force:
            return
        frac = 1.0 if old.dead else old.hp / old.max_hp
        stam = 1.0 if old.dead else old.stamina / old.d.max_stamina
        pos, heading = Vec3(old.pos), old.heading
        old.cleanup()
        old.node.removeNode()
        self.player = PlayerBird(self, bird_id)
        self.player.reset(pos, heading)
        self.player.hp = max(1.0, self.player.max_hp * frac)
        self.player.stamina = self.player.d.max_stamina * stam
        self.combat.clear()
        self.camrig.snap(self.player)
        if hasattr(self, "hud"):
            self.hud.refresh_keys()
        if old.dead:
            self.death_t = 0.0
            self.hud.show_death(False)

    # -- progression: cosmetics, achievements, save slots -------------------------------------
    def skin_for(self, bird_def):
        return CO.skin_palette(bird_def.palette, CO.equipped(self.save.data, "skins", bird_def.id))

    def trail_colour(self, bird_def):
        return CO.trail_color(CO.equipped(self.save.data, "trails"), bird_def.trail, self.clock_t)

    def flourish_bursts(self):
        return CO.flourish_bursts(CO.equipped(self.save.data, "flourishes"))

    def buy_item(self, kind, item_id):
        ok, msg = CO.buy(self.save.data, kind, item_id)
        if ok:
            self.audio.play("coin")
            self.check_achievements()
            self.save.save()
        return ok, msg

    def equip_item(self, kind, item_id, bird_id=None):
        ok, msg = CO.equip(self.save.data, kind, item_id, bird_id)
        if ok:
            if kind == "skins" and bird_id == self.player.d.id:
                self.set_player_bird(bird_id, force=True)          # rebuild the model with the new colours
            self.save.save()
        return ok, msg

    def check_achievements(self):
        """Pay and queue any newly completed achievements (shown on the HUD when flying)."""
        new = AC.unlock_new(self.save.data)
        if new:
            self.ach_queue.extend(new)
            self.save.save()
        return new

    def switch_slot(self, n):
        if n == self.slot:
            return False
        if SaveGame.exists(self.slot):
            self.save.save()
        self.slot = n
        self.settings["slot"] = n
        self.settings.save()
        self.save = SaveGame.load(n)
        sel = self.save.data.get("selected_bird", "eagle")
        if sel not in BIRDS or not BIRDS[sel].implemented or sel not in self.save.data["unlocked_birds"]:
            sel = "eagle"
        self.set_player_bird(sel, force=True)
        return True

    def delete_slot(self, n):
        SaveGame.delete(n)
        if n == self.slot:
            self.save = SaveGame(n)
            self.set_player_bird("eagle", force=True)
        return True

    def choose_bird(self, bird_id):
        if self._special_mode():
            return False
        b = BIRDS.get(bird_id)
        if b is None or not b.implemented or b.enemy_only or bird_id not in self.save.data["unlocked_birds"]:
            return False
        self.save.data["selected_bird"] = bird_id
        self.set_player_bird(bird_id)
        self.save.save()
        return True

    def unlock_bird(self, bird_id):
        b = BIRDS.get(bird_id)
        if b is None or not b.implemented or b.enemy_only or bird_id in self.save.data["unlocked_birds"]:
            return False
        if self.save.coins < b.unlock_cost:
            return False
        self.save.data["coins"] -= b.unlock_cost
        self.save.data["unlocked_birds"].append(bird_id)
        self.audio.play("coin")
        self.save.save()
        return True

    # -- one vs one ------------------------------------------------------------------
    def start_duel(self):
        cfg = self.duel_cfg
        if not SaveGame.exists(self.slot):
            self.save = SaveGame(self.slot)
        if cfg["player"] not in self.save.data["unlocked_birds"]:
            cfg["player"] = "eagle"
        self.leave_special()
        for name, n, c, p in self.landmark_nodes:
            n.hide()
        self.menus.clear()
        self.clear_enemies()
        self.combat.clear()
        self.set_player_bird(cfg["player"])
        self.arena = self.arenas[cfg["arena"]]
        a = self.arena
        self.arena_node = make_arena_ring(a.radius, 260, a.color)
        self.arena_node.reparentTo(self.render)
        self.arena_node.setPos(a.cx, a.cy, a.fly_z)
        self.duel = Duel(self.settings["difficulty"])
        self.hunt = False
        self.state = "playing"
        self.input.capture(True)
        self.hud.show()
        self.hud.show_region(a.name, f"{self.player.d.name}  vs  {BIRDS[cfg['enemy']].name}")
        self.begin_round()

    def begin_round(self):
        a, d, cfg = self.arena, self.duel, self.duel_cfg
        (px, py), ph, (ex, ey), eh = a.start_positions()
        self.clear_enemies()
        self.combat.clear()
        self.player.reset(Vec3(px, py, a.fly_z), ph)
        self.camrig.snap(self.player)
        foe = EnemyBird(self, cfg["enemy"], ENEMY_HOME, self.settings["difficulty"], always_hunt=True)
        foe.pos = Vec3(ex, ey, a.fly_z)
        foe.heading = eh
        foe.speed = foe.d.glide_speed
        self.enemies.append(foe)
        self.duel_wait = 3.0
        self.duel_end_t = 0.0
        self.death_t = 0.0
        self.hud.show_death(False)
        self.hud.set_duel_text(d.scoreboard())
        self.hud.notify(f"Round {d.round} - get ready", (1, 0.9, 0.5, 1))

    def duel_round_over(self, loser):
        """Called when a fighter is defeated during a duel."""
        if self.duel_end_t > 0 or self.duel.winner is not None:
            return
        outcome = self.duel.round_over(loser)
        self.hud.set_duel_text(self.duel.scoreboard())
        self.duel_end_t = 3.2 if outcome == "next" else 2.4
        self.duel_outcome = outcome
        if outcome == "next":
            self.hud.notify("Round won!" if loser == "enemy" else "Round lost", (1, 0.9, 0.4, 1))

    def finish_duel(self):
        d = self.duel
        won = d.winner == "player"
        if won:
            self.save.data["duels_won"] += 1
            self.save.bird_stat(self.player.d.id, "duels_won")
        coins = d.reward()
        if coins:
            self.save.add_coins(coins)
            self.audio.play("coin")
        self.check_achievements()
        self.save.save()
        foe = BIRDS[self.duel_cfg["enemy"]].name
        lines = [f"{self.player.d.name} vs {foe} on {self.arena.name}",
                 f"Final score  {d.wins['player']} - {d.wins['enemy']}",
                 (f"Reward: +{coins} coins" if coins else "No reward this time - try again!")]
        self.state = "result"
        self.input.capture(False)
        self.hud.hide()
        self.menus.duel_result(won, lines)

    def to_duel_setup(self):
        """Back from the result screen to the setup screen, with the menu flyover behind it."""
        self._back_to_menu_state()
        self.menus.duel_setup()

    def leave_duel(self):
        """Tear down arena and duel state (safe to call when no duel is active)."""
        if self.arena_node is not None:
            self.arena_node.removeNode()
            self.arena_node = None
        if self.duel is not None:
            self.hud.set_duel_text("")
        self.duel, self.arena = None, None
        self.duel_wait = self.duel_end_t = 0.0

    def _contain_in_arena(self, dt):
        a = self.arena
        for who in [self.player] + self.enemies:
            if who.dead:
                continue
            if a.contain(who.pos):
                want = a.heading_to_center(who.pos)
                who.heading = (who.heading + max(-200 * dt, min(200 * dt, angle_diff(who.heading, want)))) % 360
                if who is self.player and self.clock_t - getattr(self, "_edge_note", -9) > 3:
                    self._edge_note = self.clock_t
                    self.hud.notify("Arena boundary", (0.8, 0.9, 1, 1))

    # -- regions, territories, bosses, fast travel ------------------------------------
    def _regions(self, dt):
        """Blend atmosphere/weather/music by position and announce region changes."""
        p = self.player
        self.weights = R.weights(p.pos.x, p.pos.y)
        self.world.update_atmosphere(self.weights, self.tod)
        self.weather.set_weights(self.weights)
        self.weather.update(dt, self.camera.getPos())
        self.audio.set_music_mix({R.REGIONS[k].music: v for k, v in self.weights.items()})
        self.audio.set_ambience_mix(self.weights)
        rid = max(self.weights, key=self.weights.get)
        if rid != self.region_id:
            self.region_id = rid
            if not self._special_mode():
                self._enter_region(rid)

    def _enter_region(self, rid):
        reg = R.REGIONS[rid]
        d = self.save.data
        cleared = rid in d["completed_regions"]
        first = rid not in d["visited_regions"]
        if first:
            d["visited_regions"].append(rid)
            self.save.add_coins(30)
            self.audio.play("coin")
            self.hud.notify(f"New kingdom discovered: {reg.name}   +30 coins. Fast travel unlocked.", (1, 0.9, 0.4, 1))
            self.save.save()
        sub = f"{reg.element} territory" + ("  -  Cleared" if cleared else "") if rid != "hub" else reg.blurb
        self.hud.show_region(reg.name, sub)

    def _territory(self, dt):
        """Hunt mode: each kingdom spawns its own birds; a Warden guards each elemental kingdom."""
        p = self.player
        for e in list(self.enemies):                      # forget enemies left far behind
            if not e.dead and (e.pos - p.pos).length() > 700:
                self.enemies.remove(e)
                e.destroy()
                if p.lock is e:
                    p.lock = None
        reg = R.REGIONS[self.region_id]
        boss_alive = any(e.d.boss for e in self.enemies)
        if (reg.boss and reg.id not in self.save.data["completed_regions"] and not boss_alive
                and math.hypot(p.pos.x - reg.lair[0], p.pos.y - reg.lair[1]) < 380 and not p.dead):
            b = EnemyBird(self, reg.boss, Vec3(reg.lair[0], reg.lair[1], 0), self.settings["difficulty"])
            self.enemies.append(b)
            self.hud.notify(f"The {b.d.name} guards this land!", (1, 0.55, 0.4, 1))
            boss_alive = True
        if not any(not e.d.boss for e in self.enemies) and not boss_alive:
            self.respawn_t -= dt
            if self.respawn_t <= 0:
                self.spawn_enemy()

    def travel_to(self, rid):
        if self._special_mode() or rid not in self.save.data["visited_regions"]:
            return False
        x, y, heading = R.travel_destination(rid)
        self.clear_enemies()
        self.combat.clear()
        self.player.reset(Vec3(x, y, self.world.surface(x, y, 1e5) + 70), heading)
        self.camrig.snap(self.player)
        self.region_id = None                              # forces the arrival banner
        self.respawn_t = 4.0
        self.resume()
        return True

    # -- mode plumbing -----------------------------------------------------------------
    def _special_mode(self):
        return self.duel is not None or self.race is not None or self.survival is not None

    def leave_special(self):
        """Tear down any duel / race / survival / peaceful state (safe to call at any time)."""
        self.leave_duel()
        self.leave_race()
        self.leave_survival()
        self.peaceful = False
        self.tod = R.DEFAULT_TIME
        self._exploration_show(False)
        self.hud.set_duel_text("")
        self.hud.set_marker(None, "")

    def _back_to_menu_state(self):
        self.leave_special()
        self.vfx.clear()
        self.clear_enemies()
        self.combat.clear()
        self.hud.hide()
        self.player.reset(Vec3(0, -150, 95), 0)
        self.camrig.snap(self.player)
        self.state = "menu"
        self.input.capture(False)

    def _begin_special(self, bird_id):
        """Common start-up for race and survival: fresh state, chosen bird, no landmarks, no enemies."""
        if not SaveGame.exists(self.slot):
            self.save = SaveGame(self.slot)
        if bird_id not in self.save.data["unlocked_birds"]:
            bird_id = "eagle"
        self.leave_special()
        for name, n, c, p in self.landmark_nodes:
            n.hide()
        self.menus.clear()
        self.clear_enemies()
        self.combat.clear()
        self.set_player_bird(bird_id)
        self.hunt = False
        self.state = "playing"
        self.input.capture(True)
        self.hud.show()
        self.hud.show_death(False)
        self.death_t = 0.0

    # -- Peaceful Exploration: wisps, perches, day/night --------------------------------
    def _make_exploration(self):
        self.wisps, self.perches = [], []
        for s in EX.wisp_sites():
            n = make_orb((0.6, 1.0, 0.9, 1.0), 1.0)
            n.reparentTo(self.render)
            z = self.world.floor(s["x"], s["y"]) + s["alt"]
            n.setPos(s["x"], s["y"], z)
            n.setScale(1.6)
            n.hide()
            self.wisps.append({"id": s["id"], "node": n, "pos": Vec3(s["x"], s["y"], z)})
        for name, x, y in EX.build_perches(self.world.grid):
            z = self.world.surface(x, y, 1e5)
            col = make_arena_ring(3.0, 50, (1.0, 0.9, 0.4, 1))
            col.reparentTo(self.render)
            col.setPos(x, y, z + 22)
            col.hide()
            self.perches.append({"name": name, "node": col, "pos": Vec3(x, y, z)})

    def _exploration_show(self, on):
        d = self.save.data
        for w in self.wisps:
            if on and w["id"] not in d["wisps"]:
                w["node"].show()
            else:
                w["node"].hide()
        for pr in self.perches:
            if on and pr["name"] not in d["perches"]:
                pr["node"].show()
            else:
                pr["node"].hide()

    def _exploration(self, dt):
        p, d = self.player, self.save.data
        self.tod = (self.tod + dt / R.DAY_LENGTH) % 1.0
        for w in self.wisps:
            if w["id"] in d["wisps"]:
                continue
            w["node"].setZ(w["pos"].z + 1.5 * math.sin(self.clock_t * 2.0 + w["pos"].x))
            w["node"].setH(self.clock_t * 60)
            if (p.pos - w["pos"]).length() < EX.WISP_PICKUP_RADIUS:
                d["wisps"].append(w["id"])
                w["node"].hide()
                self.save.add_coins(EX.WISP_COINS)
                self.audio.play("coin", vol=0.6)
                self.hud.notify(f"Spirit wisp   +{EX.WISP_COINS} coins", (0.6, 1, 0.9, 1))
                for rid in EX.completed_sets(d["wisps"]):
                    if rid not in d["wisp_sets"]:
                        d["wisp_sets"].append(rid)
                        self.save.add_coins(EX.WISP_SET_BONUS)
                        self.hud.notify(f"All wisps of the {R.REGIONS[rid].name} found!   +{EX.WISP_SET_BONUS} coins",
                                        (1, 0.9, 0.4, 1))
                self.save.save()
        for pr in self.perches:
            if pr["name"] in d["perches"]:
                continue
            near = math.hypot(p.pos.x - pr["pos"].x, p.pos.y - pr["pos"].y) < EX.PERCH_RADIUS
            if near and p.mode == "landed" and abs(p.pos.z - pr["pos"].z) < 8:
                d["perches"].append(pr["name"])
                pr["node"].hide()
                self.save.add_coins(EX.PERCH_COINS)
                self.audio.play("coin")
                self.hud.notify(f"Perch discovered: {pr['name']}   +{EX.PERCH_COINS} coins", (1, 0.9, 0.4, 1))
                self.save.save()
        self.hud.set_duel_text(f"{R.clock_string(self.tod)}    Wisps {len(d['wisps'])}/{len(self.wisps)}"
                               f"    Perches {len(d['perches'])}/{len(self.perches)}")

    # -- Bird Racing ---------------------------------------------------------------------
    def start_race(self):
        cfg = self.race_cfg
        self._begin_special(cfg["bird"])
        tr = RC.TRACKS[cfg["track"]]
        pts = RC.resolve(tr.points, self.world.floor)
        boosts = RC.resolve(tr.boosts, self.world.floor)
        trial = cfg["mode"] == "trial"
        names = ["You"] + ([] if trial else ["Ruby", "Sable", "Kestrel"])
        slots, heading = RC.start_slots(pts, len(names))
        self.race = RC.Race(tr, pts, boosts, names, trial)
        self.race_pars = RC.par_times(pts, tr.laps)
        diff = self.settings["difficulty"]
        for i, nm in enumerate(names[1:], start=1):
            bird = BIRDS[self.rng.choice(playable_ids())]
            ai = RC.RacerAI(nm, bird, RC.SKILL[diff], slots[i], heading, self.rng)
            model = BirdModel(bird.palette, bird.wingspan, bird.size, style=bird.style)
            model.root.reparentTo(self.render)
            self.race_ai.append({"ai": ai, "model": model})
        n = len(pts)
        for i, pt in enumerate(pts):
            gate = make_gate(25.0, (1.0, 0.85, 0.3, 1) if i == n - 1 else (0.5, 0.9, 1.0, 1))
            gate.reparentTo(self.render)
            gate.setPos(*pt)
            gate.lookAt(Point3(*pts[(i + 1) % n]))
            self.race_gates.append(gate)
        for b in boosts:
            nearest = min(range(n), key=lambda k: math.dist(b, pts[k]))
            ring = make_gate(9.0, (1.0, 0.5, 1.0, 1), 1.4)
            ring.reparentTo(self.render)
            ring.setPos(*b)
            ring.lookAt(Point3(*pts[(nearest + 1) % n]))
            self.race_boosts.append(ring)
        self.player.reset(Vec3(*slots[0]), heading)
        self.camrig.snap(self.player)
        self._race_count, self._race_idx = -1, -1
        self.hud.show_region(tr.name, "Time Trial" if trial else "Race vs 3 AI  -  get ready")
        self._race_highlight()

    def leave_race(self):
        for r in self.race_ai:
            r["model"].root.removeNode()
        for n in self.race_gates + self.race_boosts:
            n.removeNode()
        self.race_ai, self.race_gates, self.race_boosts = [], [], []
        self.race = None

    def _race_highlight(self):
        r = self.race.racers["You"]
        for i, gate in enumerate(self.race_gates):
            gate.setColorScale(*((1.9, 1.9, 1.9, 1) if i == r.idx else (0.4, 0.4, 0.4, 1)))
        for i, ring in enumerate(self.race_boosts):
            (ring.hide if i in r.taken else ring.show)()

    def _race_step(self, dt, inp, s):
        p, race, tr = self.player, self.race, self.race.track
        positions = {"You": (p.pos.x, p.pos.y, p.pos.z)}
        for r in self.race_ai:
            positions[r["ai"].name] = r["ai"].pos
        if race.state == "countdown":
            n = int(math.ceil(max(race.count, 0.0)))
            if n != self._race_count:
                self._race_count = n
                self.hud.show_region(str(n), tr.name)
                self.audio.play("hit", vol=0.5)
        else:
            f = InputState()                        # racing: flight, boost and barrel roll only
            for k in ("forward", "brake", "left", "right", "ascend", "descend", "boost"):
                f.down[k] = inp.down[k]
            f.pressed["maneuver"] = inp.pressed["maneuver"]
            p.update(dt, f, s, self.combat, [])
            positions["You"] = (p.pos.x, p.pos.y, p.pos.z)
            mine = race.progress("You", positions["You"])
            for r in self.race_ai:
                ai, model = r["ai"], r["model"]
                if race.racers[ai.name].finished is None:
                    rub = RC.rubber_band(race.progress(ai.name, ai.pos), mine)
                    ai.update(dt, race.next_point(ai.name), self.world.floor, rub)
                positions[ai.name] = ai.pos
        for r in self.race_ai:
            ai, model = r["ai"], r["model"]
            model.root.setPos(*ai.pos)
            model.root.setHpr(ai.heading, ai.pitch, 0)
            model.animate(self.clock_t * 9 + ai.x * 0.01, 34, glide_bias=6)
        race.update(dt, positions)
        for ev in race.events:
            kind, who = ev[0], ev[1]
            if kind == "go":
                self.hud.show_region("GO!", "")
                self.audio.play("shoot")
            elif who == "You" and kind == "checkpoint":
                self.audio.play("coin", vol=0.5)
                self._race_highlight()
            elif who == "You" and kind == "lap":
                self.hud.notify(f"Lap {ev[2]} of {tr.laps}", (0.6, 1, 0.8, 1))
            elif who == "You" and kind == "finish":
                self.hud.show_region("FINISH!", RC.format_time(ev[2]))
                self.audio.play("coin")
        if race.state == "running" and race.check_boost("You", positions["You"]):
            p.speed = min(p.speed + 32.0, p.d.max_speed * 1.5)
            self.combat.fx.burst(p.pos, (1.0, 0.6, 1.0, 1), n=24, speed=22)
            self.hud.notify("BOOST!", (1, 0.6, 1, 1))
            self.audio.play("flap", vol=0.9)
            self._race_highlight()
        me = race.racers["You"]
        nxt = race.pts[me.idx]
        place = race.place("You", positions)
        dist = math.dist(positions["You"], nxt)
        self.hud.set_duel_text(f"{tr.name}\nLAP {min(me.lap + 1, tr.laps)}/{tr.laps}   CP {me.idx + 1}/{race.n}"
                               + ("" if race.time_trial else f"   POS {place}/{len(race.racers)}")
                               + f"   {RC.format_time(race.time)}")
        self.hud.set_marker(nxt if me.finished is None else None, f"{dist:.0f}m")
        if race.state == "finished":
            self.finish_race(positions)

    def finish_race(self, positions):
        race, d = self.race, self.save.data
        me = race.racers["You"]
        tr = race.track
        lines = [tr.name]
        coins = 0
        if me.finished is None:
            lines.append("Did not finish")
        else:
            rec = d["race_records"].setdefault(tr.id, {"best": None, "medal": ""})
            if rec["best"] is None or me.finished < rec["best"]:
                rec["best"] = me.finished
                lines.append(f"Time {RC.format_time(me.finished)}   NEW BEST!")
            else:
                lines.append(f"Time {RC.format_time(me.finished)}   (best {RC.format_time(rec['best'])})")
            if race.time_trial:
                medal = RC.medal_for(me.finished, self.race_pars)
                coins = RC.medal_reward(rec["medal"], medal)
                if RC.MEDALS.index(medal) > RC.MEDALS.index(rec["medal"]):
                    rec["medal"] = medal
                lines.append(f"Medal: {medal.upper() or 'none'}   (gold {RC.format_time(self.race_pars[0])})")
            else:
                place = race.place("You", positions)
                if place == 1:
                    d["races_won"] += 1
                    self.save.bird_stat(self.player.d.id, "races_won")
                coins = RC.place_reward(place, self.settings["difficulty"])
                lines.append(f"Finished {place} of {len(race.racers)}")
                for nm in race.standings(positions):
                    t = race.racers[nm].finished
                    lines.append(f"  {nm}: {RC.format_time(t) if t is not None else 'DNF'}")
        if coins:
            self.save.add_coins(coins)
            self.audio.play("coin")
        lines.append(f"Reward: +{coins} coins" if coins else "No reward this time")
        self.check_achievements()
        self.save.save()
        self.state = "result"
        self.input.capture(False)
        self.hud.hide()
        self.menus.mode_result("RACE COMPLETE" if me.finished is not None else "RACE OVER", lines,
                               self.start_race, self.to_race_setup)

    def to_race_setup(self):
        self._back_to_menu_state()
        self.menus.race_setup()

    # -- Survival / Territory Battle ---------------------------------------------------------
    def start_survival(self):
        cfg = self.survival_cfg
        self._begin_special(cfg["bird"])
        a = self.arena = self.arenas[cfg["arena"]]
        self.arena_node = make_arena_ring(a.radius, 260, a.color)
        self.arena_node.reparentTo(self.render)
        self.arena_node.setPos(a.cx, a.cy, a.fly_z)
        self.survival = SV.Survival(self.settings["difficulty"])
        self.survival_end_t = 0.0
        self.player.reset(Vec3(a.cx, a.cy, a.fly_z), 0)
        self.camrig.snap(self.player)
        self.hud.show_region(a.name, "Survival  -  how many waves can you clear?")

    def leave_survival(self):
        self.survival = None
        self.survival_end_t = 0.0

    def _spawn_wave(self, ids):
        a, sv = self.arena, self.survival
        hp_s, dmg_s = SV.scaling(sv.wave)
        base = self.rng.uniform(0, 360)
        for i, bid in enumerate(ids):
            ang = math.radians(base + 360.0 * i / len(ids))
            e = EnemyBird(self, bid, ENEMY_HOME, self.settings["difficulty"], always_hunt=True, scale=(hp_s, dmg_s))
            e.pos = Vec3(a.cx + math.cos(ang) * a.radius * 0.75, a.cy + math.sin(ang) * a.radius * 0.75,
                         a.fly_z + self.rng.uniform(-20, 20))
            e.heading = a.heading_to_center(e.pos)
            e.speed = e.d.glide_speed
            self.enemies.append(e)
        boss = next((BIRDS[b].name for b in ids if BIRDS[b].boss), None)
        self.hud.show_region(f"Wave {sv.wave}", f"{len(ids)} birds" + (f"  -  {boss}!" if boss else ""))

    def _survival_step(self, dt):
        sv, p = self.survival, self.player
        if not sv.over:
            alive = sum(1 for e in self.enemies if not e.dead)
            ev = sv.update(dt, alive, self.rng)
            if ev and ev[0] == "spawn":
                self._spawn_wave(ev[1])
            elif ev and ev[0] == "clear":
                bonus, miles = ev[1], ev[2]
                self.save.add_coins(bonus + miles)
                p.hp = min(p.max_hp, p.hp + 0.3 * p.max_hp)
                p.stamina = p.d.max_stamina
                self.audio.play("coin")
                self.hud.notify(f"Wave {sv.wave} cleared!   +{bonus} coins" + (f"   Milestone +{miles}!" if miles else ""),
                                (0.6, 1, 0.7, 1))
                self.save.save()
        else:
            self.survival_end_t -= dt
            if self.survival_end_t <= 0:
                self.finish_survival()
                return
        self._contain_in_arena(dt)
        self.hud.set_duel_text(sv.hud_text())

    def finish_survival(self):
        d, sv = self.save.data, self.survival
        s = sv.summary(d["survival_best"])
        self.save.bird_stat_max(self.player.d.id, "survival_best", s["cleared"])
        if s["new_best"]:
            d["survival_best"] = s["cleared"]
        self.check_achievements()
        self.save.save()
        lines = [f"{self.player.d.name} on {self.arena.name}",
                 f"Waves cleared: {s['cleared']}" + ("   NEW BEST!" if s["new_best"] else f"   (best {d['survival_best']})"),
                 f"Birds defeated: {s['kills']}", f"Coins earned: +{s['coins']}"]
        self.state = "result"
        self.input.capture(False)
        self.hud.hide()
        self.menus.mode_result("SURVIVAL OVER", lines, self.start_survival, self.to_survival_setup)

    def to_survival_setup(self):
        self._back_to_menu_state()
        self.menus.survival_setup()

    def spawn_enemy(self):
        rid = self.region_id if self.region_id in R.REGIONS else "hub"
        reg = R.REGIONS[rid]
        home = Vec3(*reg.lair, 0) if rid != "hub" else ENEMY_HOME
        e = EnemyBird(self, R.pick_enemy(rid), home, self.settings["difficulty"])
        self.enemies.append(e)
        self.hud.notify(f"A {e.d.name} enters the territory!", (1, 0.6, 0.5, 1))
        return e

    def clear_enemies(self):
        for e in self.enemies:
            e.destroy()
        self.enemies = []
        self.player.lock = None

    def pause(self):
        if self.state != "playing":
            return
        self.state = "paused"
        self.input.capture(False)
        self.menus.pause()

    def resume(self):
        self.menus.clear()
        self.state = "playing"
        self.input.capture(True)

    def manual_save(self):
        ok = self.save.save()
        self.settings.save()
        if self.menus.pause_hint is not None:
            self.menus.pause_hint.setText("Game saved." if ok else "Could not save!")

    def to_main_menu(self):
        self.leave_special()
        self.save.save()
        self.settings.save()
        self.clear_enemies()
        self.combat.clear()
        self.hud.hide()
        self.player.reset(Vec3(0, -150, 95), 0)
        self.camrig.snap(self.player)
        self.state = "menu"
        self.input.capture(False)
        self.menus.main()

    def quit(self):
        try:
            if self.state in ("playing", "paused"):
                self.save.save()
            self.settings.save()
        finally:
            self.userExit()

    def on_enemy_defeated(self, e):
        self.save.bird_stat(self.player.d.id, "kills")
        if self.survival is not None:
            self.survival.kill(e.reward)
            self.save.add_coins(e.reward)
            self.save.data["enemies_defeated"] += 1
            self.audio.play("coin", vol=0.6)
            self.hud.notify(f"{e.d.name} defeated   +{e.reward} coins", (1, 0.9, 0.4, 1))
            if self.player.lock is e:
                self.player.lock = None
            return
        if self.duel is not None:
            self.player.lock = None
            self.duel_round_over("enemy")
            return
        self.save.add_coins(e.reward)
        self.save.data["enemies_defeated"] += 1
        self.audio.play("coin")
        self.hud.notify(f"{e.d.name} defeated!   +{e.reward} coins", (1, 0.9, 0.4, 1))
        if self.player.lock is e:
            self.player.lock = None
        self.respawn_t = RESPAWN_DELAY
        if e.d.boss:
            rid = next((k for k, r in R.REGIONS.items() if r.boss == e.d.id), None)
            if rid and rid not in self.save.data["completed_regions"]:
                self.save.data["completed_regions"].append(rid)
                self.hud.notify(f"{R.REGIONS[rid].name} cleared!", (0.6, 1, 0.7, 1))
                self.hud.show_region(R.REGIONS[rid].name, "Cleared")
        self.save.save()

    def on_player_death(self):
        if self.survival is not None:
            self.hud.show_death(True)
            self.player.lock = None
            self.survival.over = True
            self.survival_end_t = 2.5
            return
        if self.duel is not None:
            self.hud.show_death(True)
            self.player.lock = None
            self.duel_round_over("player")
            return
        self.death_t = 3.5
        self.hud.show_death(True)
        self.player.lock = None

    # -- main loop ---------------------------------------------------------------
    def update(self, task):
        real_dt = ClockObject.getGlobalClock().getDt()
        self.perf.add(real_dt)
        dt = min(real_dt, 0.05)
        self._perf_t += dt
        if self._perf_t >= 1.0:
            self._perf_t = 0.0
            self._auto_quality()
            if self.debug_on:
                self._debug_update()
        self.clock_t += dt
        s = self.settings
        inp = self.input.poll(s)
        p = self.player

        self.menus.update(dt)
        if self.state == "menu":
            demo = InputState()
            alt = p.altitude
            demo.down["ascend"] = alt < 70
            demo.down["descend"] = alt > 120
            p.update(dt, demo, s, self.combat, [], demo=True)
            self.camrig.update(dt, p, (0, 0), s, menu=True)
            self.audio.listener = p.pos
            self.audio.update(30, False)
            self._ambient(dt)
        elif self.state == "playing":
            if inp.pressed["pause"]:
                self.pause()
                return task.cont
            if inp.pressed["lockon"]:
                p.cycle_lock(self.enemies)
            if inp.pressed["quick_menu"]:
                self.hud.toggle_info()
            if self.race is not None:
                self._race_step(dt, inp, s)
            elif self.duel is not None and self.duel_wait > 0:
                self.duel_wait -= dt
                if self.duel_wait <= 0:
                    self.hud.notify("FIGHT!", (1, 0.5, 0.3, 1))
                    self.hud.show_region("FIGHT!", "")
                inp_p = InputState()                     # no attacks until the bell
                for k in ("forward", "brake", "left", "right", "ascend", "descend", "boost"):
                    inp_p.down[k] = inp.down[k]
                p.update(dt, inp_p, s, self.combat, self.enemies)
                for e in self.enemies:
                    e.update(0.0, p, self.combat)         # opponent holds position during the countdown
            else:
                p.update(dt, inp, s, self.combat, self.enemies)
                for e in self.enemies:
                    e.update(dt, p, self.combat)
            if self.duel is not None:
                self._contain_in_arena(dt)
                if self.duel_end_t > 0:
                    self.duel_end_t -= dt
                    if self.duel_end_t <= 0:
                        if self.duel.winner is not None:
                            self.finish_duel()
                            return task.cont
                        self.begin_round()
            if self.survival is not None:
                self._survival_step(dt)
                if self.survival is None or self.state != "playing":
                    return task.cont
            self.combat.update(dt, [p] + self.enemies, self.world)
            for e in self.enemies[:]:
                if e.finished():
                    e.destroy()
                    self.enemies.remove(e)
            self.hud.aim_enabled = self.race is None          # no shooting in races
            self._regions(dt)
            if self.hunt and self.duel is None:
                self._territory(dt)
            if p.dead and not self._special_mode():
                self.death_t -= dt
                if self.death_t <= 0:
                    p.reset(Vec3(0, -60, 45), 0)
                    self.camrig.snap(p)
                    self.hud.show_death(False)
            self.camrig.update(dt, p, self.input.mouse_delta(), s)
            if not self._special_mode():
                self._check_landmarks()
            if self.peaceful:
                self._exploration(dt)
            self.hud.update(dt, p, self.enemies, self.save.coins, R.REGIONS[self.region_id or 'hub'].name)
            self.audio.listener = p.pos
            self.audio.update(p.speed, True)
            self._ambient(dt)
            self.save.data["play_time"] += dt
            if p.mode != "landed" and not p.dead:
                self.save.bird_stat(p.d.id, "flight_time", dt)
            self._ach_t += dt
            if self._ach_t >= 1.2:                       # check progress and show at most one banner per tick
                self._ach_t = 0.0
                self.check_achievements()
                if self.ach_queue:
                    a = self.ach_queue.pop(0)
                    self.hud.notify(f"Achievement: {a.name}   +{a.reward} coins", (1, 0.85, 0.3, 1))
                    self.audio.play("coin")
            self.autosave_t += dt
            if self.autosave_t >= AUTOSAVE_EVERY:
                self.autosave_t = 0.0
                self.save.save()
        elif self.state == "result":
            self.audio.update(0, False)
        elif self.state == "paused":
            if inp.pressed["pause"] and self.menus.screen == "pause":
                self.resume()
            self.audio.update(0, False)
        self.world.update(self.camera.getPos(), dt)
        if self.state in ("playing", "menu"):                    # shadows, wingtip ribbons, speed lines
            self.vfx.update(dt, self.player, self._shadow_entities() if self.state == "playing" else [], True)
        elif self.state == "result":
            self.vfx.hide()
        return task.cont

    def _ambient(self, dt):
        for f in self.flocks:
            f.update(dt, self.player.pos)
