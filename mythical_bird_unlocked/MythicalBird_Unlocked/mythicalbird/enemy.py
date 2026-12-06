"""Enemy bird with a small state-machine AI: patrol, chase, attack, dodge, retreat."""
import math
import random

from panda3d.core import CardMaker, NodePath, Vec3

from .birds import BIRDS, DIFFICULTY, ELEMENT_COLORS, ai_attacks
from .combat import Combatant, angle_diff, forward_vec, right_vec
from .models import BirdModel, make_telegraph

PATROL, CHASE, ATTACK, RETREAT, DYING = "patrol", "chase", "attack", "retreat", "dying"


class EnemyBird(Combatant):
    team = "enemy"

    def __init__(self, app, bird_id, home, difficulty="Normal", always_hunt=False, scale=(1.0, 1.0)):
        self.app = app
        self.d = BIRDS[bird_id]
        self.diff = dict(DIFFICULTY[difficulty])
        self.diff["dmg"] *= scale[1]                 # survival waves toughen enemies
        self.difficulty = difficulty
        super().__init__(self.d.max_health * self.diff["hp"] * scale[0], 2.3 * self.d.size)
        self.element = self.d.element
        self.home = Vec3(home.x, home.y, 0)
        self.rng = random.Random()
        self.model = BirdModel(self.d.palette, self.d.wingspan, self.d.size, style=self.d.style)
        self.node = self.model.root
        self.node.reparentTo(app.render)
        self.pos = Vec3(home.x, home.y, app.world.floor(home.x, home.y) + 45)
        self.heading, self.pitch, self.roll = self.rng.uniform(0, 360), 0.0, 0.0
        self.speed = self.d.glide_speed
        self.state = PATROL
        self.waypoint = Vec3(self.pos)
        self._new_waypoint()
        self.attacks = ai_attacks(self.d)           # player-only mechanics mapped to AI-safe attacks
        self.cooldowns = [self.rng.uniform(1.0, 2.0)] * len(self.attacks)
        self.dodge_timer = 0.0
        self.dodge_dir = 1
        self.dodge_cd = 0.0
        self.provoked = 0.0
        self.circle_dir = self.rng.choice((-1, 1))
        self.phase = self.rng.uniform(0, 6.28)
        self.vel = Vec3(0, 0, 0)
        self.death_t = 0.0
        self.retreating_done = False
        self.always_hunt = always_hunt          # duel opponents never lose interest
        self.hit_kick = 0.0
        self.charge = None                      # [attack index, seconds left] while winding up an area blast
        self.telegraph = None
        self._trail_t = 0.0
        self._shattered = False
        self.reward = int(round(50 * self.diff["reward"] * self.d.reward_mult))
        if always_hunt:
            self.state = CHASE
        self._make_bar()

    # -- UI ----------------------------------------------------------------
    def _make_bar(self):
        self.bar = NodePath("hpbar")
        self.bar.reparentTo(self.app.render)
        for name, col, z in (("bg", (0.05, 0.05, 0.05, 0.7), 0.0), ("fg", (0.9, 0.2, 0.2, 0.95), 0.01)):
            cm = CardMaker(name)
            cm.setFrame(-3, 3, -0.3, 0.3)
            n = self.bar.attachNewNode(cm.generate())
            n.setColor(*col)
            n.setY(z)
            setattr(self, "bar_" + name, n)
        self.bar_fg.setY(-0.02)
        self.bar.setBillboardPointEye()
        self.bar.setLightOff()
        self.bar.setFogOff()
        self.bar.setTransparency(1)
        self.bar.setBin("fixed", 40)
        self.bar.setDepthTest(False)

    def _update_bar(self):
        frac = max(0.0, self.hp / self.max_hp)
        self.bar_fg.setSx(max(0.001, frac))
        self.bar_fg.setX(-3.0 + 3.0 * frac)           # left edge stays pinned at -3
        self.bar.setPos(self.pos + Vec3(0, 0, 4.6))

    # -- Combatant hooks ---------------------------------------------------
    def velocity(self):
        return self.vel

    def on_hit(self, amount):
        self.provoked = 8.0
        self.hit_kick = 1.0
        self.speed *= 0.9                      # a hit staggers the bird for a moment
        self.app.audio.play("hit", pos=self.pos)
        if self.hp < self.max_hp * 0.25 and not self.retreating_done and self.state != DYING:
            self.state = RETREAT
            self.retreating_done = True

    def on_death(self):
        self.state = DYING
        self.death_t = 0.0
        self.bar.hide()
        self._cancel_charge()
        fx = self._fx()
        if fx is not None:                       # element-coloured death burst
            fx.burst(self.pos, ELEMENT_COLORS.get(self.element, (1, 1, 1, 1)), n=30, speed=22)
        self.app.on_enemy_defeated(self)

    def _fx(self):
        combat = getattr(self.app, "combat", None)
        return combat.fx if combat is not None else None

    def _cancel_charge(self):
        self.charge = None
        if self.telegraph is not None:
            self.telegraph.removeNode()
            self.telegraph = None

    # -- steering ----------------------------------------------------------
    def _new_waypoint(self):
        a = self.rng.uniform(0, 2 * math.pi)
        r = self.rng.uniform(40, 170)
        x, y = self.home.x + math.cos(a) * r, self.home.y + math.sin(a) * r
        x = max(-720, min(720, x))
        y = max(-720, min(720, y))
        self.waypoint = Vec3(x, y, self.app.world.floor(x, y) + self.rng.uniform(28, 70))

    def _steer(self, target, dt, speed, turn_mult=1.0):
        to = target - self.pos
        flat = math.hypot(to.x, to.y)
        want_h = math.degrees(math.atan2(-to.x, to.y)) if flat > 0.01 else self.heading
        dh = angle_diff(self.heading, want_h)
        max_turn = self.d.turn_rate * turn_mult * dt
        step = max(-max_turn, min(max_turn, dh))
        self.heading = (self.heading + step) % 360
        want_p = math.degrees(math.atan2(to.z, max(flat, 0.01)))
        want_p = max(-38, min(38, want_p))
        # terrain look-ahead
        ahead = self.pos + forward_vec(self.heading, 0) * 40
        if self.pos.z < self.app.world.floor(ahead.x, ahead.y) + 16 or \
                self.pos.z < self.app.world.floor(self.pos.x, self.pos.y) + 12:
            want_p = max(want_p, 28)
        self.pitch += (want_p - self.pitch) * min(1.0, 3 * dt)
        self.roll += ((-max(-1, min(1, dh / 40.0)) * 40) - self.roll) * min(1.0, 4 * dt)
        self.speed += (speed - self.speed) * min(1.0, 1.5 * dt)
        self.pos += forward_vec(self.heading, self.pitch) * self.speed * dt
        self.app.world.resolve_tree_collision(self.pos, self.hit_radius * 0.6)
        floor = self.app.world.floor(self.pos.x, self.pos.y) + 1.5
        if self.pos.z < floor:
            self.pos.z = floor
        self.pos.x = max(-780, min(780, self.pos.x))
        self.pos.y = max(-780, min(780, self.pos.y))

    # -- main update -------------------------------------------------------
    def update(self, dt, player, combat, enemies=None):
        old = Vec3(self.pos)
        for i in range(len(self.cooldowns)):
            self.cooldowns[i] = max(0.0, self.cooldowns[i] - dt)
        self.invuln = max(0.0, self.invuln - dt)
        self.flash = max(0.0, self.flash - dt)
        self.provoked = max(0.0, self.provoked - dt)
        self.dodge_cd = max(0.0, self.dodge_cd - dt)

        self.tick_status(dt, combat.fx, self.app)
        if self.state == DYING:
            self._die(dt, combat)
        elif self.frozen:
            self._cancel_charge()
            self.speed = 0.0                      # encased in ice: hangs in the air, then drifts down
            self.pos.z = max(self.app.world.floor(self.pos.x, self.pos.y) + 1.5, self.pos.z - 2.0 * dt)
        else:
            self._think(dt * self.speed_factor * (0.35 if self.charge else 1.0), player, combat)
        self.vel = (self.pos - old) / max(dt, 1e-4)
        self._animate(dt)
        self.hit_kick = max(0.0, self.hit_kick - dt * 3)
        self._update_charge(dt, player, combat)
        self.node.setPos(self.pos)
        self.node.setHpr(self.heading, self.pitch + math.sin(self.hit_kick * 12) * 8 * self.hit_kick, self.roll)
        if self.flash > 0:
            self.model.tint(1.0, 0.5, 0.5)
        elif self.frozen:
            self.model.tint(0.55, 0.8, 1.4)
        elif "burn" in self.status:
            self.model.tint(1.4, 0.8, 0.45)
        elif "slow" in self.status:
            self.model.tint(0.8, 0.95, 1.25)
        else:
            self.model.tint(1, 1, 1)
        if self.state != DYING:
            self._update_bar()

    def _think(self, dt, player, combat):
        # what the enemy believes: a decoy draws it away, stealth hides you, confusion sends it the wrong way
        tgt = player.targetable_pos() if hasattr(player, "targetable_pos") else player.pos
        stealth = getattr(player, "stealthed", False)
        if "confuse" in self.status:
            tgt = tgt + Vec3(math.sin(self.phase * 0.9) * 90.0, math.cos(self.phase * 0.7) * 90.0, 0)
        to_p = tgt - self.pos
        dist = to_p.length()
        alive_player = not player.dead
        aggro = self.diff["aggro"] * (0.25 if stealth else 1.0)
        # sense
        if self.state == PATROL and alive_player and (dist < aggro or (self.provoked > 0 and not stealth)
                                                      or (self.always_hunt and not stealth)):
            self.state = CHASE
        # regenerate while patrolling
        if self.state == PATROL and self.hp < self.max_hp * 0.6:
            self.hp = min(self.max_hp * 0.6, self.hp + 3.0 * dt)

        # dodge incoming projectiles
        if self.dodge_timer > 0:
            self.dodge_timer -= dt
        elif self.dodge_cd <= 0 and self.state in (CHASE, ATTACK):
            for p in combat.projectiles:
                if p.team != "player":
                    continue
                rel = self.pos - p.pos
                L = rel.length()
                if 4 < L < 38 and p.vel.dot(rel) / (p.vel.length() * L + 1e-6) > 0.93:
                    self.dodge_cd = 1.2
                    if self.rng.random() < self.diff["dodge"]:
                        self.dodge_timer = 0.5
                        v = Vec3(p.vel)
                        v.normalize()
                        side = v.cross(Vec3(0, 0, 1))
                        self.dodge_dir = 1 if self.rng.random() < 0.5 else -1
                        self.dodge_vec = side * self.dodge_dir * 40 + Vec3(0, 0, self.rng.choice((-14, 14)))
                    break
        if self.dodge_timer > 0:
            self.pos += self.dodge_vec * dt

        if self.state == PATROL:
            if (self.waypoint - self.pos).length() < 30:
                self._new_waypoint()
            self._steer(self.waypoint, dt, self.d.glide_speed * 0.95)
        elif self.state == CHASE:
            if not alive_player or (dist > aggro * 2.2 and not self.always_hunt) or (stealth and dist > 60):
                self.state = PATROL
                return
            lead = tgt + player.velocity() * min(1.0, dist / 150.0)
            self._steer(lead, dt, self.d.max_speed * 0.95)
            fwd = forward_vec(self.heading, self.pitch)
            if dist < 95:
                self.state = ATTACK
        elif self.state == ATTACK:
            if not alive_player or dist > 150:
                self.state = CHASE if alive_player else PATROL
                return
            # circle the player at a comfortable range, but whenever the main attack is ready turn in and line up a
            # shot (a pure orbit flies tangent to the target and would never face a slow or hovering player)
            if self.cooldowns[0] <= 0 and dist > 16 and not self.charge:
                want = tgt + player.velocity() * min(1.0, dist / 150.0)
            else:
                ang = math.atan2(self.pos.y - tgt.y, self.pos.x - tgt.x) + self.circle_dir * 0.5
                want = Vec3(tgt.x + math.cos(ang) * 55, tgt.y + math.sin(ang) * 55,
                            tgt.z + 6 * math.sin(self.phase + dist * 0.01))
            self._steer(want, dt, self.d.glide_speed * 1.1, 1.1)
            self._try_fire(player, combat, dist)
            if dist < 16:                                 # too close: break away
                self.circle_dir *= -1
        elif self.state == RETREAT:
            away = self.pos - tgt
            away.z = 0
            if away.lengthSquared() < 1:
                away = Vec3(1, 0, 0)
            away.normalize()
            tgt = self.pos + away * 120
            tgt.z = self.app.world.floor(tgt.x, tgt.y) + 60
            self._steer(tgt, dt, self.d.max_speed * 1.05)
            if dist > 190 or not alive_player:
                self.state = CHASE if self.always_hunt and alive_player else PATROL
                self._new_waypoint()
            elif dist < 45 and self.hp > 0:                # cornered: snap at the player
                self._try_fire(player, combat, dist)

    def _try_fire(self, player, combat, dist):
        fwd = forward_vec(self.heading, self.pitch)
        tgt = player.targetable_pos() if hasattr(player, "targetable_pos") else player.pos
        to = tgt - self.pos
        if to.length() < 1 or self.charge is not None:
            return
        if getattr(player, "stealthed", False) and dist > 35:
            return                                    # cannot shoot what it cannot see
        facing = fwd.dot(to / to.length())
        atks = self.attacks
        hard = self.difficulty in ("Hard", "Legendary") or self.d.boss
        hurt = self.hp < self.max_hp * 0.6 or self.difficulty == "Legendary" or self.d.boss

        def ready(i):
            return i < len(atks) and self.cooldowns[i] <= 0

        # Candidate attacks in priority order. Area attacks (nova, wave) do not need facing;
        # aimed attacks do.
        order = []
        if ready(2) and (self.difficulty != "Easy" or self.d.boss):
            k = atks[2].kind
            if k == "nova" and dist < atks[2].radius * 0.85:
                order.append(2)
            elif k == "prison" and hard and 30 < dist < 150 and facing > 0.92:
                order.append(2)
            elif k in ("burst", "storm") and hurt and facing > 0.9:
                order.append(2)
        if ready(1):
            k = atks[1].kind
            if k == "wave" and dist < 48:
                order.append(1)
            elif k == "burst" and hurt and facing > 0.9:
                order.append(1)
        if ready(0) and facing > 0.9:
            order.append(0)
        for i in order:
            atk = atks[i]
            self.cooldowns[i] = atk.cooldown * self.diff["cd"] * self.rng.uniform(0.9, 1.3)
            if atk.kind == "nova":
                # wind-up: a growing ring warns the player, who can fly out of it
                self.charge = [i, 0.9]
                self.telegraph = make_telegraph(atk.color)
                self.telegraph.reparentTo(self.app.render)
                self.app.hud.notify(f"{atk.name}! Get clear!", (1, 0.7, 0.3, 1))
                return
            lead = tgt + player.velocity() * (dist / 150.0)
            aim = lead - self.pos
            aim.normalize()
            err = math.radians(self.diff["aim"]) * (6.0 if "confuse" in self.status else 1.0)
            aim += Vec3(self.rng.uniform(-err, err), self.rng.uniform(-err, err), self.rng.uniform(-err, err))
            aim.normalize()
            origin = self.pos + fwd * 2.4
            combat.fire_attack(self, atk, origin, aim, speed_mult=0.75, dmg_mult=self.diff["dmg"],
                               target=player if atk.kind == "prison" else None, enemies=[player])
            self.app.audio.play("shoot", pos=self.pos, vol=0.6)
            return

    def _update_charge(self, dt, player, combat):
        """Advance a telegraphed area attack; detonate when the wind-up ends."""
        if self.charge is None:
            return
        idx, left = self.charge
        left -= dt
        atk = self.attacks[idx]
        if self.telegraph is not None:
            prog = max(0.05, 1.0 - left / 0.9)
            self.telegraph.setPos(self.pos)
            self.telegraph.setScale(atk.radius * prog)
        if left <= 0:
            self._cancel_charge()
            combat.fire_attack(self, atk, self.pos, forward_vec(self.heading, self.pitch),
                               dmg_mult=self.diff["dmg"], enemies=[player])
            self.app.audio.play("hit", pos=self.pos, vol=0.9)
        else:
            self.charge[1] = left

    def _die(self, dt, combat=None):
        self.death_t += dt
        fx = combat.fx if combat is not None else self._fx()
        self._trail_t -= dt
        if fx is not None and self._trail_t <= 0 and self.death_t < 2.0:
            self._trail_t = 0.08
            col = ELEMENT_COLORS.get(self.element, (1, 1, 1, 1))
            fx.burst(self.pos, col, n=3, speed=6 if self.element != "Fire" else 10)
        self.pitch += (-65 - self.pitch) * min(1.0, 2 * dt)
        self.roll += 420 * dt
        self.speed = max(10.0, self.speed * 0.99)
        self.pos += forward_vec(self.heading, self.pitch) * self.speed * dt
        self.pos.z -= 18 * dt
        floor = self.app.world.floor(self.pos.x, self.pos.y) + 0.4
        if self.pos.z < floor:
            self.pos.z = floor
            self.speed = 0
            if not self._shattered and fx is not None:           # impact: ice shatters, others burst
                self._shattered = True
                fx.burst(self.pos, ELEMENT_COLORS.get(self.element, (1, 1, 1, 1)),
                         n=40 if self.element == "Ice" else 16, speed=26 if self.element == "Ice" else 14)
        fade = max(0.0, 1.0 - max(0.0, self.death_t - 1.8) / 1.0)
        self.model.model.setTransparency(1)
        self.model.model.setColorScale(1, 1, 1, fade)

    def finished(self):
        return self.state == DYING and self.death_t > 2.9

    def _animate(self, dt):
        from .models import AnimState
        if self.frozen and self.state != DYING:
            self.model.update_anim(dt, self.phase, AnimState(roll=self.roll, pitch=self.pitch))
            return
        self.phase += dt * 6.0 * (1.6 if self.state in (CHASE, RETREAT) else 0.9)
        if self.state == DYING:
            self.model.update_anim(dt, self.phase * 0.6, AnimState(flap=0.55, dive=0.6, roll=self.roll, pitch=self.pitch))
            return
        dive = max(0.0, min(1.0, (-self.pitch - 15) / 25.0))
        flap = 0.05 if self.state == PATROL else 0.58
        turn = max(-1.0, min(1.0, self.roll / 35.0))
        self.model.update_anim(dt, self.phase, AnimState(flap=flap, turn=turn, dive=dive, roll=self.roll, pitch=self.pitch))

    def destroy(self):
        self._cancel_charge()
        self.bar.removeNode()
        self.node.removeNode()
