"""Player bird: arcade-realistic flight model, stamina, abilities, animation."""
import math
from collections import deque
from dataclasses import replace

from panda3d.core import Vec3

from .birds import BIRDS, ELEMENT_COLORS
from .combat import Combatant, angle_diff, forward_vec, right_vec
from .models import AnimState, BirdModel

MAX_ALTITUDE = 620.0


class InputState:
    """Intent snapshot. Produced by keyboard (or AI/demo, or a network later)."""
    FIELDS = ("forward", "brake", "left", "right", "ascend", "descend", "boost",
              "takeoff_land", "maneuver", "attack1", "attack2", "attack3",
              "defend", "special", "lockon", "quick_menu", "pause")

    def __init__(self):
        self.down = {f: False for f in self.FIELDS}
        self.pressed = {f: False for f in self.FIELDS}


class PlayerBird(Combatant):
    team = "player"

    def __init__(self, app, bird_id="eagle"):
        self.app = app
        self.d = BIRDS[bird_id]
        super().__init__(self.d.max_health, 2.2 * self.d.size)
        self.element = self.d.element
        pal = app.skin_for(self.d) if hasattr(app, "skin_for") else self.d.palette      # equipped skin
        self.model = BirdModel(pal, self.d.wingspan, self.d.size, style=self.d.style)
        self.node = self.model.root
        self.node.reparentTo(app.render)
        self.reset(Vec3(0, 0, 40))

    # ------------------------------------------------------------------
    def reset(self, pos, heading=0.0):
        self.pos = Vec3(pos)
        self.heading, self.pitch, self.roll = heading, 0.0, 0.0
        self.speed = self.d.glide_speed
        self.mode = "flying"                 # flying | landing | landed | takeoff
        self.hp, self.dead, self.invuln, self.flash = self.max_hp, False, 0.0, 0.0
        self.stamina = self.d.max_stamina
        self.exhausted = False
        self.turn_smooth = 0.0
        self.flap_phase = 0.0
        self.flap_intensity = 0.5
        self.tuck = 0.0
        self.landed_blend = 0.0
        self.leg_down = 0.0
        self.flare_a, self.boost_a = 0.0, 0.0              # smoothed landing-flare and boost pose blends
        self.timer = 0.0
        self.roll_t = 0.0                    # barrel roll progress 0..1 (0 = idle)
        self.roll_dir = 1
        self.roll_cd = 0.0
        self.dodge_t = 0.0
        self.dodge_dir = 1
        self.dodge_cd = 0.0
        self.cooldowns = [0.0, 0.0, 0.0]
        self.buffs = {}                      # name -> [time_left, power]   (focus, armor, heal, shield, stealth, ...)
        self._clear_decoy()
        self._fd = None
        self.history = deque(maxlen=32)      # (pos, heading, pitch, hp) every 0.1 s, for Rewind
        self._hist_t = 0.0
        self.special_cd = 0.0
        self.status = {}
        self.lock = None
        self.vel = Vec3(0, 0, 0)
        self.hit_kick = 0.0
        self.in_updraft = False
        self.node.show()
        self._apply()

    # ------------------------------------------------------------------
    def velocity(self):
        return self.vel

    # -- statuses and buffs ------------------------------------------------
    def apply_status(self, name, time, power=0.0):
        """Enemy ice/fire hurts the player but never locks the game up: freeze is capped and slow softened."""
        if name == "freeze":
            time = min(time, 1.2)
            if "freeze" not in self.status:
                self.app.hud.notify("Frozen!", (0.6, 0.9, 1, 1))
        elif name == "slow":
            power *= 0.6
            time = min(time, 2.0)
        super().apply_status(name, time, power)

    def damage_taken_mult(self):
        return self.buffs["armor"][1] if "armor" in self.buffs else 1.0

    @property
    def dmg_mult(self):
        m = self.buffs["focus"][1] if "focus" in self.buffs else 1.0
        return m * (1.5 if "stealth" in self.buffs else 1.0)          # a strike from stealth hits harder

    @property
    def fd(self):
        """Flight parameters, scaled while Haste is active."""
        return self._fd or self.d

    @property
    def cd_rate(self):
        return self.buffs["overdrive"][1] if "overdrive" in self.buffs else 1.0

    @property
    def stealthed(self):
        return "stealth" in self.buffs

    def targetable_pos(self):
        """Where enemies think you are: your decoy while one is flying, otherwise you."""
        return self.decoy_pos if self.decoy_pos is not None else self.pos

    def absorb(self, amount):
        sh = self.buffs.get("shield")
        if sh is None:
            return amount
        take = min(sh[1], amount)
        sh[1] -= take
        if sh[1] <= 0.01:
            del self.buffs["shield"]
        return amount - take

    def blink(self, pos, invuln=0.5):
        """Teleport (dash, blink, ambush). Briefly invulnerable."""
        self.pos = Vec3(pos)
        self.invuln = max(self.invuln, invuln)

    def add_buff(self, name, time, power):
        if name == "decoy":
            self._make_decoy(time)
            return
        if name == "regen":
            name = "heal"                                    # Regeneration is HP per second, like Sanctuary
        self.buffs[name] = [time, power]
        if name == "haste":
            d = self.d
            self._fd = replace(d, max_speed=d.max_speed * power, boost_speed=getattr(d, "boost_speed", d.max_speed) * power,
                               accel=d.accel * power, turn_rate=d.turn_rate * power) \
                if hasattr(d, "boost_speed") else replace(d, max_speed=d.max_speed * power, accel=d.accel * power,
                                                          turn_rate=d.turn_rate * power)

    def rewind(self):
        """Return to where you were about 3 seconds ago and recover the health you have lost since."""
        if not self.history:
            return False
        pos, heading, pitch, hp = self.history[0]
        self.pos, self.heading, self.pitch = Vec3(pos), heading, pitch
        self.hp = min(self.max_hp, max(self.hp, hp))
        self.invuln = max(self.invuln, 0.6)
        self.history.clear()
        return True

    # -- decoy (Illusion Clone) ------------------------------------------------------------
    def _make_decoy(self, time):
        self._clear_decoy()
        d = self.d
        pal = self.app.skin_for(d) if hasattr(self.app, "skin_for") else d.palette
        model = BirdModel(pal, d.wingspan, d.size, style=d.style)
        model.root.reparentTo(self.app.render)
        model.root.setTransparency(1)
        model.root.setColorScale(0.8, 0.9, 1.4, 0.5)
        fwd = forward_vec(self.heading, self.pitch)
        right = forward_vec(self.heading - 90.0, 0.0)
        self.decoy_model = model
        self.decoy_pos = Vec3(self.pos) + right * 9.0
        self.decoy_vel = fwd * max(self.speed, d.glide_speed)
        self.buffs["decoy"] = [time, 1.0]

    def _clear_decoy(self):
        model = getattr(self, "decoy_model", None)
        if model is not None:
            model.root.removeNode()
        self.decoy_model, self.decoy_pos, self.decoy_vel = None, None, None

    def cleanup(self):
        """Remove extra scene objects (decoy) before this player object is discarded."""
        self._clear_decoy()

    def _tick_buffs(self, dt):
        self.special_cd = max(0.0, self.special_cd - dt)
        for name in list(self.buffs):
            b = self.buffs[name]
            b[0] -= dt
            if name == "heal" and not self.dead:
                self.hp = min(self.max_hp, self.hp + b[1] * dt)
            if b[0] <= 0:
                del self.buffs[name]
                if name == "decoy":
                    self._clear_decoy()
                elif name == "haste":
                    self._fd = None
        if self.decoy_pos is not None:
            self.decoy_pos += self.decoy_vel * dt
            self.decoy_model.root.setPos(self.decoy_pos)
            self.decoy_model.root.setHpr(self.heading, self.pitch, 0)
            self.decoy_model.animate(self.flap_phase * 1.0 + self.decoy_pos.x * 0.01, 30, glide_bias=6)
        self._hist_t += dt
        if self._hist_t >= 0.1 and not self.dead:
            self._hist_t = 0.0
            self.history.append((Vec3(self.pos), self.heading, self.pitch, self.hp))

    def _special(self, inp, combat):
        sp = self.d.special
        if not inp.pressed["special"] or sp is None or self.dead:
            return
        if self.special_cd > 0:
            return
        if sp.kind == "rewind" and not self.history:
            self.app.hud.notify("Nothing to rewind yet")
            return
        if self.stamina < sp.energy:
            self.app.hud.notify("Not enough energy")
            return
        self.stamina -= sp.energy
        self.special_cd = sp.cooldown
        k = sp.kind
        if k == "focus":
            self.buffs["focus"] = [sp.duration, sp.power]
        elif k == "armor":
            self.buffs["armor"] = [sp.duration, sp.power]
        elif k == "heal":
            self.buffs["heal"] = [sp.duration, sp.power / sp.duration]      # HP per second
        elif k == "haste":
            self.add_buff("haste", sp.duration, sp.power)
        elif k == "overdrive":
            self.buffs["overdrive"] = [sp.duration, sp.power]
        elif k == "lifesteal":
            self.buffs["lifesteal"] = [sp.duration, sp.power]
        elif k == "shield":
            self.buffs["shield"] = [sp.duration, sp.power]
        elif k == "stealth":
            self.buffs["stealth"] = [sp.duration, 1.0]
        elif k == "evade":
            self.invuln = max(self.invuln, sp.duration)
            self.dodge_cd = 0.0
        elif k == "divine":
            self.buffs["armor"] = [sp.duration, sp.power]
            self.buffs["heal"] = [sp.duration, 5.0]
        elif k == "rewind":
            self.rewind()
        col = ELEMENT_COLORS.get(self.element, (1, 1, 1, 1))
        combat.fx.burst(self.pos, col, n=24, speed=10)
        self.app.hud.notify(sp.name, col)
        self.app.audio.play("flap", vol=0.9)

    def on_hit(self, amount):
        self.hit_kick = 1.0
        self.app.audio.play("hit")

    def on_death(self):
        self.app.on_player_death()

    @property
    def altitude(self):
        return self.pos.z - self.app.world.surface(self.pos.x, self.pos.y, self.pos.z)

    # ------------------------------------------------------------------
    def update(self, dt, inp, settings, combat, enemies, demo=False):
        d = self.d
        w = self.app.world
        sens = settings["flight_sens"]
        for i in range(3):
            self.cooldowns[i] = max(0.0, self.cooldowns[i] - dt * self.cd_rate)
        self.invuln = max(0.0, self.invuln - dt)
        self.flash = max(0.0, self.flash - dt)
        self.roll_cd = max(0.0, self.roll_cd - dt)
        self.dodge_cd = max(0.0, self.dodge_cd - dt)
        self.hit_kick = max(0.0, self.hit_kick - dt * 3)
        self.tick_status(dt, combat.fx, self.app)
        self._tick_buffs(dt)
        if self.frozen and not demo:
            inp = InputState()               # encased in ice: no control until it thaws
        old = Vec3(self.pos)

        if self.dead:
            self._fall(dt)
        elif self.mode in ("flying", "takeoff", "landing"):
            self._fly(dt, inp, sens, settings, demo)
        else:
            self._ground(dt, inp, sens)

        if not self.dead:
            self._stamina(dt, inp, demo)
            self._maneuvers(dt, inp)
            if not demo:
                self._attacks(inp, combat, enemies)

        self.vel = (self.pos - old) / max(dt, 1e-4)
        self._animate(dt, inp)
        self._trail(dt, combat)
        self._flourish(combat)
        self._apply()

    # -- flight ------------------------------------------------------------
    def _fly(self, dt, inp, sens, settings, demo):
        d = self.fd
        down = inp.down
        w = self.app.world
        takeoff = self.mode == "takeoff"
        landing = self.mode == "landing"
        self.timer += dt

        # --- speed ------------------------------------------------------
        boosting = down["boost"] and not self.exhausted and not landing and self.stamina > 0
        vmax = d.max_speed * (1.6 if boosting else 1.0)
        if down["forward"] and not landing:
            self.speed += d.accel * (1.8 if boosting else 1.0) * dt
        elif down["brake"] or landing:
            self.speed -= d.accel * (2.4 if landing else 1.5) * dt
        else:
            tgt = d.glide_speed
            self.speed += (tgt - self.speed) * min(1.0, 0.35 * dt)
        self.speed += -math.sin(math.radians(self.pitch)) * 24.0 * dt      # dive gains, climb loses
        if self.speed > vmax:
            self.speed += (vmax - self.speed) * min(1.0, 2.0 * dt)
        floor_speed = 0.0 if landing else (d.stall_speed * 0.55)
        self.speed = max(floor_speed, self.speed)

        # --- steering ---------------------------------------------------
        t_in = (1.0 if down["left"] else 0.0) - (1.0 if down["right"] else 0.0)
        if demo:
            t_in = 0.22
        self.turn_smooth += (t_in - self.turn_smooth) * min(1.0, 5.0 * dt)
        agility = 0.55 + 0.45 * min(1.0, self.speed / d.glide_speed)
        self.heading += self.turn_smooth * d.turn_rate * agility * sens * dt
        self.heading %= 360.0
        roll_target = -self.turn_smooth * 38.0
        self.roll += (roll_target - self.roll) * min(1.0, 4.0 * dt)

        # --- pitch ------------------------------------------------------
        can_climb = self.stamina > 0 and not self.exhausted
        ptarget = None
        if down["ascend"] and can_climb and not landing:
            ptarget = d.climb_angle
        elif down["descend"] or landing:
            ptarget = -34.0 if not landing else -9.0
        elif settings["flight_assist"]:
            ptarget = -2.0 if self.speed > d.stall_speed else -14.0
        if takeoff:
            ptarget = 24.0
        if ptarget is not None:
            self.pitch += (ptarget - self.pitch) * min(1.0, 3.2 * dt * sens)
        self.pitch = max(-70.0, min(70.0, self.pitch))

        # --- stall ------------------------------------------------------
        if not takeoff and not landing and self.speed < d.stall_speed:
            deficit = (d.stall_speed - self.speed) / d.stall_speed
            self.pos.z -= deficit * 14.0 * dt
            self.pitch += (-12.0 - self.pitch) * min(1.0, 1.2 * dt)
        if landing:                      # controlled flare: sink faster the higher we are
            self.pos.z -= (3.5 + min(self.altitude, 24.0) * 0.30) * dt
        if takeoff:
            self.speed = max(self.speed, d.glide_speed * 0.75)
            self.pos.z += 9.0 * dt
            if self.timer > 1.3:
                self.mode = "flying"

        # --- integrate --------------------------------------------------
        fwd = forward_vec(self.heading, self.pitch)
        self.pos += fwd * self.speed * dt
        if self.dodge_t > 0:
            self.pos += right_vec(self.heading) * (self.dodge_dir * 55.0 * self.dodge_t / self.d.dodge_time) * dt
        lift = w.air_current(self.pos.x, self.pos.y, self.pos.z)
        if lift > 0.0:                                   # rising air: free height and a little energy back
            self.pos.z += lift * dt
            self.stamina = min(self.d.max_stamina, self.stamina + 6.0 * dt)
        self.in_updraft = lift > 0.0
        if self.pos.z > MAX_ALTITUDE:
            self.pos.z = MAX_ALTITUDE
            self.pitch = min(self.pitch, 0)
        lim = 790.0
        self.pos.x = max(-lim, min(lim, self.pos.x))
        self.pos.y = max(-lim, min(lim, self.pos.y))

        # --- collisions -------------------------------------------------
        if w.resolve_tree_collision(self.pos, self.hit_radius * 0.6):
            self.speed *= 0.93
        floor = w.surface(self.pos.x, self.pos.y, self.pos.z) + 0.9
        if self.pos.z < floor:
            self.pos.z = floor
            if landing:
                if self.speed < d.stall_speed * 0.9:
                    self._touchdown()
            else:
                self.pitch = max(self.pitch, 0.0)
                self.speed *= max(0.0, 1.0 - 1.8 * dt)
        if landing and self.altitude < 1.2 and self.speed < d.stall_speed * 0.9:
            self._touchdown()

        # --- take off / land request -----------------------------------
        if inp.pressed["takeoff_land"] and self.mode == "flying":
            if self.altitude < 32.0:
                self.mode, self.timer = "landing", 0.0
                self.app.hud.notify("Landing...")
            else:
                self.app.hud.notify("Too high to land - descend first")
        elif inp.pressed["takeoff_land"] and self.mode == "landing":
            self.mode, self.timer = "flying", 0.0
            self.speed = max(self.speed, d.glide_speed * 0.8)

    def _touchdown(self):
        self.mode = "landed"
        self.speed = 0.0
        self.pitch = 0.0
        self.roll = 0.0
        self.app.audio.play("flap", vol=0.5)

    def _ground(self, dt, inp, sens):
        d = self.d
        w = self.app.world
        down = inp.down
        t_in = (1.0 if down["left"] else 0.0) - (1.0 if down["right"] else 0.0)
        self.heading = (self.heading + t_in * 120.0 * sens * dt) % 360.0
        self.pitch += (0 - self.pitch) * min(1.0, 8 * dt)
        self.roll += (0 - self.roll) * min(1.0, 8 * dt)
        v = 0.0
        if down["forward"]:
            v = 9.0 * (1.8 if down["boost"] else 1.0)
        elif down["brake"]:
            v = -3.0
        self.speed = v
        self.pos += forward_vec(self.heading, 0) * v * dt
        w.resolve_tree_collision(self.pos, self.hit_radius * 0.5)
        ground = w.surface(self.pos.x, self.pos.y, self.pos.z)     # terrain, or an island top we stand on
        if ground < 0.3:                       # don't wade into the lake
            self.pos -= forward_vec(self.heading, 0) * v * dt
            ground = w.surface(self.pos.x, self.pos.y, self.pos.z)
        self.pos.z += (ground + 0.85 - self.pos.z) * min(1.0, 14 * dt)
        if inp.pressed["takeoff_land"] or inp.pressed["ascend"]:
            self.mode, self.timer = "takeoff", 0.0
            self.speed = self.d.glide_speed * 0.5
            self.pitch = 15.0
            self.app.audio.play("flap")

    def _fall(self, dt):
        w = self.app.world
        self.pitch += (-60 - self.pitch) * min(1.0, 2 * dt)
        self.roll += 360 * dt
        self.speed *= 0.99
        self.pos += forward_vec(self.heading, self.pitch) * self.speed * dt
        self.pos.z -= 20 * dt
        self.pos.z = max(self.pos.z, w.surface(self.pos.x, self.pos.y, self.pos.z) + 0.5)

    # -- stamina / maneuvers ----------------------------------------------
    def _stamina(self, dt, inp, demo):
        if demo:
            self.stamina = self.d.max_stamina
            return
        drain = 0.0
        down = inp.down
        if self.mode in ("flying", "takeoff"):
            if down["boost"] and not self.exhausted:
                drain += 26.0
            if down["ascend"] and not self.exhausted:
                drain += 4.0
        if drain:
            self.stamina -= drain * dt
        else:
            self.stamina += (14.0 if self.mode != "flying" else 11.0) * dt
        self.stamina = max(0.0, min(self.d.max_stamina, self.stamina))
        if self.stamina <= 0.5:
            self.exhausted = True
        elif self.stamina > 25:
            self.exhausted = False

    def _maneuvers(self, dt, inp):
        if self.roll_t > 0:
            self.roll_t += dt / 0.9
            self.invuln = max(self.invuln, 0.05)
            if self.roll_t >= 1.0:
                self.roll_t = 0.0
        elif inp.pressed["maneuver"] and self.mode == "flying" and self.roll_cd <= 0:
            self.roll_t = 0.001
            self.roll_cd = 3.0
            self.invuln = max(self.invuln, 0.1)
            self.roll_dir = -1 if inp.down["left"] else 1
            self.app.audio.play("flap", vol=0.8)
        if self.dodge_t > 0:
            self.dodge_t = max(0.0, self.dodge_t - dt)
        elif inp.pressed["defend"] and self.mode == "flying" and self.dodge_cd <= 0 \
                and self.stamina >= self.d.dodge_cost:
            self.dodge_t = self.d.dodge_time
            self.dodge_cd = self.d.dodge_cd
            self.stamina -= self.d.dodge_cost
            self.dodge_dir = -1 if inp.down["left"] else 1
            self.invuln = max(self.invuln, self.d.dodge_invuln)
            self.app.audio.play("flap", vol=0.8)

    def _flourish(self, combat):
        """Cosmetic burst when the bird takes off or lands (purely visual)."""
        prev = getattr(self, "_prev_mode", None)
        if prev is not None and self.mode != prev and self.mode in ("takeoff", "landed") and not self.dead \
                and hasattr(self.app, "flourish_bursts"):
            for b in self.app.flourish_bursts():
                combat.fx.burst(Vec3(self.pos.x, self.pos.y, self.pos.z - 0.6), b["color"], n=b["n"], speed=b["speed"])
        self._prev_mode = self.mode

    def _trail(self, dt, combat):
        """Species flight trail (the phoenix leaves embers). Only while actually flying fast."""
        col = self.app.trail_colour(self.d) if hasattr(self.app, "trail_colour") else self.d.trail
        if not col or self.dead or self.mode not in ("flying", "takeoff"):
            return
        self._trail_t = getattr(self, "_trail_t", 0.0) - dt
        if self._trail_t <= 0 and self.speed > self.d.glide_speed * 0.7:
            self._trail_t = 0.045
            behind = self.pos - forward_vec(self.heading, self.pitch) * (1.8 * self.d.size)
            combat.fx.burst(behind, col, n=2, speed=3.0)

    # -- attacks -----------------------------------------------------------
    def _attacks(self, inp, combat, enemies):
        if self.mode == "landed" and not any(inp.pressed[f"attack{i+1}"] for i in range(3)):
            pass
        self._special(inp, combat)
        for i, atk in enumerate(self.d.attacks[:3]):
            if not inp.pressed[f"attack{i+1}"]:
                continue
            if self.cooldowns[i] > 0:
                continue
            if self.stamina < atk.energy:
                self.app.hud.notify("Not enough energy")
                continue
            target = self.lock if (self.lock and not self.lock.dead) else None
            if atk.kind in ("prison", "ambush"):
                target = target or self._assist(enemies)
                if target is None or (target.pos - self.pos).length() > 220:
                    self.app.hud.notify("No target in range - aim at or lock onto an enemy")
                    continue                      # nothing spent: no energy, no cooldown
            elif atk.kind == "chain" and not [e for e in enemies if not e.dead and (e.pos - self.pos).length() <= 170]:
                self.app.hud.notify("No target in range")
                continue
            self.stamina -= atk.energy
            self.cooldowns[i] = atk.cooldown
            origin = self.pos + forward_vec(self.heading, self.pitch) * 2.4
            aim = self._aim(target, enemies)
            combat.fire_attack(self, atk, origin, aim, dmg_mult=self.dmg_mult,
                               target=target or self._assist(enemies), enemies=enemies)
            if "stealth" in self.buffs and atk.kind != "buff":
                del self.buffs["stealth"]         # attacking reveals you
            self.app.audio.play("shoot", pos=self.pos)

    def _assist(self, enemies):
        """Gentle aim assist for homing attacks: nearest enemy inside a narrow cone."""
        fwd = forward_vec(self.heading, self.pitch)
        best, best_dot = None, (0.93 if "focus" in self.buffs else 0.965)
        for e in enemies:
            if e.dead:
                continue
            to = e.pos - self.pos
            L = to.length()
            if L < 1 or L > 220:
                continue
            dot = fwd.dot(to / L)
            if dot > best_dot:
                best, best_dot = e, dot
        return best

    def _aim(self, target, enemies):
        fwd = forward_vec(self.heading, self.pitch)
        tgt = target or self._assist(enemies)
        if tgt is None:
            return fwd
        dist = (tgt.pos - self.pos).length()
        lead = tgt.pos + tgt.velocity() * (dist / 150.0)
        to = lead - self.pos
        to.normalize()
        return to if target else fwd + (to - fwd) * 0.6

    def aim_point(self, enemies, dist=170.0):
        """(world point your next shot heads for, whether a target is locked / assisted)."""
        tgt = self.lock if (self.lock is not None and not self.lock.dead) else None
        on_target = tgt is not None or self._assist(enemies) is not None
        return self.pos + self._aim(tgt, enemies) * dist, on_target

    def cycle_lock(self, enemies):
        if self.lock is not None:
            self.lock = None
            return
        fwd = forward_vec(self.heading, self.pitch)
        best, score = None, -1.0
        for e in enemies:
            if e.dead:
                continue
            to = e.pos - self.pos
            L = to.length()
            if L > 260 or L < 1:
                continue
            s = fwd.dot(to / L) - L / 1200.0
            if s > score:
                best, score = e, s
        self.lock = best
        if best is None:
            self.app.hud.notify("No target in range")

    # -- animation ----------------------------------------------------------
    def _animate(self, dt, inp):
        d = self.d
        down = inp.down
        flying = self.mode in ("flying", "takeoff", "landing")
        want = 0.0
        if flying:
            if down["forward"] or down["ascend"] or down["boost"] or self.mode == "takeoff":
                want = 1.0
            elif self.speed < d.stall_speed * 1.15:
                want = 0.8
            elif self.mode == "landing":
                want = 0.7
            else:
                want = 0.0
        elif inp.down["forward"]:
            want = 0.0
        if self.mode == "takeoff":
            want = 1.4
        self.flap_intensity += (want - self.flap_intensity) * min(1.0, 5 * dt)
        freq = d.flap_rate * (0.5 + self.flap_intensity)
        prev = self.flap_phase
        self.flap_phase += dt * freq * 2 * math.pi
        if flying and self.flap_intensity > 0.4 and int(prev / (2 * math.pi)) != int(self.flap_phase / (2 * math.pi)):
            self.app.audio.play("flap", vol=(0.25 + 0.2 * self.flap_intensity) * (0.4 if self.d.quiet else 1.0))
        dive = max(0.0, min(1.0, (-self.pitch - 12) / 28.0)) if flying and self.mode != "landing" else 0.0
        self.tuck += (dive - self.tuck) * min(1.0, 6 * dt)
        landed_t = 1.0 if self.mode == "landed" else 0.0
        self.landed_blend += (landed_t - self.landed_blend) * min(1.0, 6 * dt)
        leg_t = 1.0 if (self.mode in ("landing", "landed") or (self.mode == "takeoff" and self.timer < 0.5)) else 0.0
        self.leg_down += (leg_t - self.leg_down) * min(1.0, 5 * dt)
        flare_t = 1.0 if (self.mode == "landing" and self.altitude < 22.0) else 0.0
        self.flare_a += (flare_t - self.flare_a) * min(1.0, 7 * dt)
        boost_t = 1.0 if (flying and down["boost"] and self.stamina > 4 and self.mode == "flying") else 0.0
        self.boost_a += (boost_t - self.boost_a) * min(1.0, 8 * dt)
        st = AnimState(flap=self.flap_intensity if self.mode != "landed" else 0.0,
                       turn=(1 if down["right"] else 0) - (1 if down["left"] else 0),
                       climb=(1 if down["ascend"] else 0) - (1 if down["descend"] else 0),
                       dive=self.tuck, landed=self.landed_blend, leg_down=self.leg_down, flare=self.flare_a,
                       boost=self.boost_a, crouch=1.0 if (self.mode == "takeoff" and self.timer < 0.35) else 0.0,
                       roll=self.roll, pitch=self.pitch)
        self.model.update_anim(dt, self.flap_phase, st, glide_bias=9.0)

    def _apply(self):
        extra_roll = 0.0
        if self.roll_t > 0:
            extra_roll = self.roll_dir * 360.0 * (1 - math.cos(math.pi * min(1.0, self.roll_t))) / 2.0
        if self.dodge_t > 0:
            extra_roll += self.dodge_dir * 40.0 * math.sin(math.pi * self.dodge_t / self.d.dodge_time)
        kick = math.sin(self.hit_kick * 14) * 7 * self.hit_kick
        self.node.setPos(self.pos)
        self.node.setHpr(self.heading, self.pitch + kick, self.roll + extra_roll)
        if self.flash > 0:
            self.model.tint(1.0, 0.45, 0.45)
        elif self.frozen:
            self.model.tint(0.55, 0.8, 1.4)
        elif self.invuln > 0.05 and (self.roll_t > 0 or self.dodge_t > 0):
            self.model.tint(0.8, 0.9, 1.3)
        elif "armor" in self.buffs:
            self.model.tint(0.8, 0.95, 1.3)
        elif "focus" in self.buffs:
            self.model.tint(1.25, 1.1, 0.8)
        elif "heal" in self.buffs:
            self.model.tint(1.0, 1.2, 0.9)
        else:
            self.model.tint(1, 1, 1)
