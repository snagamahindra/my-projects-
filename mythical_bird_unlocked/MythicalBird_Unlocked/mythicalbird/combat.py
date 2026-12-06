"""Combat: combatant base class, projectiles, attack patterns, damage numbers, FX.

Gameplay state (health, cooldowns, damage) lives in plain Python objects; the
NodePaths are only a view. That split is what lets a future multiplayer server
run the same rules headless."""
import math
import random

from panda3d.core import NodePath, TextNode, Vec3

from .birds import elemental_multiplier
from .models import make_feather, make_orb, make_shard, make_spark, make_telegraph


def forward_vec(h_deg, p_deg):
    h, p = math.radians(h_deg), math.radians(p_deg)
    return Vec3(-math.sin(h) * math.cos(p), math.cos(h) * math.cos(p), math.sin(p))


def right_vec(h_deg):
    h = math.radians(h_deg)
    return Vec3(math.cos(h), math.sin(h), 0)


def angle_diff(a, b):
    """Shortest signed difference b - a in degrees."""
    return (b - a + 180.0) % 360.0 - 180.0


class Combatant:
    """Anything that can be hit. Subclasses implement on_hit / on_death."""
    team = "neutral"
    element = "Normal"

    def __init__(self, max_hp, radius):
        self.max_hp = float(max_hp)
        self.hp = float(max_hp)
        self.hit_radius = radius
        self.invuln = 0.0
        self.flash = 0.0
        self.dead = False
        self.pos = Vec3(0, 0, 0)
        self.status = {}          # name -> [time_left, power]
        self._dot_acc = {}

    # -- status effects (burn / slow / freeze) ----------------------------
    def apply_status(self, name, time, power=0.0):
        cur = self.status.get(name)
        if cur is None:
            self.status[name] = [time, power]
        else:                                   # refresh, keep the stronger power
            cur[0] = max(cur[0], time)
            cur[1] = max(cur[1], power)

    @property
    def frozen(self):
        return "freeze" in self.status

    @property
    def speed_factor(self):
        """1.0 normally; reduced by slow, 0 when frozen."""
        if "freeze" in self.status:
            return 0.0
        if "slow" in self.status:
            return max(0.2, 1.0 - self.status["slow"][1])
        return 1.0

    def tick_status(self, dt, fx, app):
        """Advance timers; burn and poison deal damage in 0.5 s pulses."""
        for name in list(self.status):
            st = self.status[name]
            st[0] -= dt
            if name in ("burn", "poison") and not self.dead:
                acc = self._dot_acc.get(name, 0.0) + dt
                if acc >= 0.5:
                    acc -= 0.5
                    self.receive_damage(st[1] * 0.5, "Fire" if name == "burn" else "Poison", fx, app, ignore_invuln=True)
                self._dot_acc[name] = acc
            if st[0] <= 0:
                del self.status[name]
        if self.dead:
            self.status.clear()

    def damage_taken_mult(self):
        """Hook: armour buffs etc. override this."""
        return 1.0

    def absorb(self, amount):
        """Hook: shields soak damage here. Returns the damage that gets through."""
        return amount

    def heal(self, amount, fx=None):
        if self.dead or amount <= 0:
            return 0.0
        gained = min(self.max_hp - self.hp, amount)
        self.hp += gained
        if fx is not None and gained >= 1:
            fx.damage_number(self.pos + Vec3(0, 0, 2.5), gained, (0.4, 1, 0.5, 1), "", "+")
        return gained

    def velocity(self):
        return Vec3(0, 0, 0)

    def receive_damage(self, amount, element, fx, app, ignore_invuln=False):
        if self.dead or (self.invuln > 0 and not ignore_invuln):
            return 0.0
        mult = elemental_multiplier(element, self.element)
        amount *= mult * self.damage_taken_mult()
        before = amount
        amount = self.absorb(amount)
        if amount <= 0.0:                                    # a shield soaked it all
            fx.damage_number(self.pos + Vec3(0, 0, 2.5), before, (0.6, 0.85, 1, 1), " (absorbed)")
            self.flash = 0.1
            return 0.0
        self.hp = max(0.0, self.hp - amount)
        self.flash = 0.18
        color = (1, 0.35, 0.3, 1) if self.team == "player" else (1, 0.95, 0.4, 1)
        suffix = ""
        if mult > 1.05:
            suffix, color = "!", (1, 0.6, 0.15, 1)           # super effective
        elif mult < 0.95:
            suffix, color = " (resisted)", (0.7, 0.75, 0.85, 1)
        fx.damage_number(self.pos + Vec3(0, 0, 2.5), amount, color, suffix)
        self.on_hit(amount)
        if self.hp <= 0:
            self.dead = True
            self.on_death()
        return amount

    def on_hit(self, amount):
        pass

    def on_death(self):
        pass


class Projectile:
    def __init__(self, node, pos, vel, damage, team, element, life, radius, target=None, homing=0.0,
                 effect=None, color=(1, 0.8, 0.4, 1)):
        self.effect, self.color = effect, color      # effect: (name, time, power) or None
        self.node, self.pos, self.vel = node, Vec3(pos), Vec3(vel)
        self.damage, self.team, self.element = damage, team, element
        self.life, self.radius = life, radius
        self.target, self.homing = target, homing
        self.dead = False
        self.owner = None
        self.pierce, self.rehit, self.hits, self.age = False, 99.0, {}, 0.0


class Zone:
    """A lingering area effect (darkness field, whirlpool, black hole...). Damages and affects enemies inside."""

    def __init__(self, node, pos, radius, life, dps, element, team, effect, pull, owner):
        self.node, self.pos, self.radius, self.life = node, Vec3(pos), radius, life
        self.dps, self.element, self.team, self.effect, self.pull = dps, element, team, effect, pull
        self.owner, self.acc, self.dead = owner, 0.0, False


class FX:
    """Damage numbers, hit sparks, notifications hooks."""

    def __init__(self, app):
        self.app = app
        self.texts = []
        self.sparks = []
        self.scale = 1.0              # effects quality: scales particle counts
        self.spark_proto = make_spark()

    def damage_number(self, pos, amount, color, suffix="", prefix=""):
        tn = TextNode("dmg")
        tn.setText(prefix + str(int(round(amount))) + suffix)
        tn.setAlign(TextNode.ACenter)
        tn.setTextColor(*color)
        tn.setShadow(0.06, 0.06)
        tn.setShadowColor(0, 0, 0, 1)
        np_ = self.app.render.attachNewNode(tn)
        np_.setPos(pos + Vec3(random.uniform(-1, 1), 0, 0))
        np_.setBillboardPointEye()
        np_.setLightOff()
        np_.setFogOff()
        np_.setDepthTest(False)
        np_.setDepthWrite(False)
        np_.setBin("fixed", 50)
        np_.setScale(2.2)
        np_.setTransparency(1)
        self.texts.append([np_, 1.0, color])

    MAX_SPARKS = 400

    def burst(self, pos, color, n=8, speed=14.0):
        n = max(1, int(n * self.scale)) if n > 1 else n
        if len(self.sparks) >= self.MAX_SPARKS:
            return
        for _ in range(n):
            s = self.spark_proto.copyTo(self.app.render)
            s.setPos(pos)
            s.setColorScale(*color)
            s.setH(random.uniform(0, 360))
            v = Vec3(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.2, 1)) * speed * random.uniform(0.4, 1)
            self.sparks.append([s, v, 0.5])

    def update(self, dt):
        for t in self.texts[:]:
            t[1] -= dt
            t[0].setZ(t[0].getZ() + 4.0 * dt)
            t[0].setAlphaScale(max(0.0, min(1.0, t[1] * 2)))
            if t[1] <= 0:
                t[0].removeNode()
                self.texts.remove(t)
        for s in self.sparks[:]:
            s[2] -= dt
            s[1].z -= 12 * dt
            s[0].setPos(s[0].getPos() + s[1] * dt)
            s[0].setAlphaScale(max(0.0, s[2] * 2))
            s[0].setTransparency(1)
            if s[2] <= 0:
                s[0].removeNode()
                self.sparks.remove(s)

    def clear(self):
        for t in self.texts:
            t[0].removeNode()
        for s in self.sparks:
            s[0].removeNode()
        self.texts, self.sparks = [], []


class CombatSystem:
    def __init__(self, app):
        self.app = app
        self.projectiles = []
        self.zones = []
        self.fx = FX(app)
        self.proto = {
            "player": make_feather((1.0, 0.82, 0.35, 1)),
            "enemy": make_feather((1.0, 0.30, 0.25, 1)),
        }
        self._proto_cache = {}

    def _proto_for(self, owner, atk):
        """Projectile mesh for an attack. Plain feathers keep the team colour; elemental
        attacks use their own shape and colour."""
        if atk is None or (atk.shape == "feather" and atk.color == (1.0, 0.85, 0.45, 1.0)):
            return self.proto[owner.team]
        key = (atk.shape, tuple(atk.color))
        if key not in self._proto_cache:
            if atk.shape == "orb":
                self._proto_cache[key] = make_orb(atk.color)
            elif atk.shape == "shard":
                self._proto_cache[key] = make_shard(atk.color)
            else:
                self._proto_cache[key] = make_feather(atk.color)
        return self._proto_cache[key]

    # -- spawning ---------------------------------------------------------
    def spawn(self, owner, origin, direction, speed, damage, life=3.0, radius=1.4,
              target=None, homing=0.0, scale=1.0, atk=None, pierce=False, rehit=99.0):
        d = Vec3(direction)
        d.normalize()
        node = self._proto_for(owner, atk).copyTo(self.app.render)
        node.setScale(scale)
        node.setPos(origin)
        node.lookAt(origin + d)
        element = (atk.element if atk is not None and atk.element else owner.element)
        effect = (atk.effect, atk.effect_time, atk.effect_power) if atk is not None and atk.effect else None
        color = atk.color if atk is not None and atk.shape != "feather" else \
            ((1, 0.8, 0.4, 1) if owner.team == "player" else (1, 0.35, 0.25, 1))
        p = Projectile(node, origin, d * speed, damage, owner.team, element, life, radius, target, homing,
                       effect=effect, color=color)
        p.owner, p.pierce, p.rehit = owner, pierce or (atk is not None and atk.pierce), rehit
        self.projectiles.append(p)
        return p

    def fire_attack(self, owner, atk, origin, aim, speed_mult=1.0, dmg_mult=1.0, target=None, enemies=None):
        """Execute an Attack definition. `aim` is a unit direction."""
        aim = Vec3(aim)
        aim.normalize()
        up = Vec3(0, 0, 1)
        side = aim.cross(up)
        if side.lengthSquared() < 1e-6:
            side = Vec3(1, 0, 0)
        side.normalize()
        vert = side.cross(aim)
        dmg = atk.damage * dmg_mult
        if atk.kind == "shot":
            rad = atk.radius or 1.4
            self.spawn(owner, origin, aim, (atk.speed or 150) * speed_mult, dmg, target=target,
                       homing=1.2 if (target and not atk.speed) else 0.0, scale=max(1.0, rad / 1.4), radius=rad,
                       life=atk.life or (3.0 if (atk.speed or 150) < 300 else 1.2), atk=atk)
        elif atk.kind == "burst":
            n = atk.count or 5
            for i in range(n):
                k = i - (n - 1) / 2.0
                d = aim + side * (k * 0.11) + vert * (0.03 * (((n - 1) / 2.0) - abs(k)))
                self.spawn(owner, origin, d, 125 * speed_mult, dmg, life=2.2 if atk.name != "Flame Wings" else 1.1,
                           scale=0.85, atk=atk)
        elif atk.kind == "storm":
            n = atk.count or 16
            for i in range(n):
                a = 2 * math.pi * i / n
                ring = 0.34 if i % 2 else 0.18
                d = aim + (side * math.cos(a) + vert * math.sin(a)) * ring
                self.spawn(owner, origin, d, 95 * speed_mult, dmg, life=3.2, target=target,
                           homing=4.5 if target else 0.0, scale=0.9, radius=1.7, atk=atk)

        elif atk.kind == "wave":
            # three rings of shards (below, level, above) so the wave hits at any altitude
            for pitch_k in (-0.45, 0.0, 0.45):
                for i in range(12):
                    a = 2 * math.pi * i / 12 + (0.13 if pitch_k else 0.0)
                    d = side * math.cos(a) + aim * math.sin(a)
                    d = Vec3(d.x, d.y, 0) if d.lengthSquared() > 1e-6 else Vec3(1, 0, 0)
                    d.normalize()
                    d.z = pitch_k
                    self.spawn(owner, owner.pos, d, 62 * speed_mult, dmg, life=0.85, scale=0.8, radius=2.0, atk=atk)
            self.fx.burst(owner.pos, atk.color, n=18, speed=22)
        elif atk.kind == "nova":
            self._nova(owner, atk, dmg, enemies or [])
        elif atk.kind == "prison":
            if target is not None and not target.dead:
                self._prison(owner, atk, dmg, target)
        elif atk.kind == "tornado":
            self.spawn(owner, origin, aim, (atk.speed or 38) * speed_mult, dmg, life=atk.life or 3.2,
                       radius=atk.radius or 6.0, scale=(atk.radius or 6.0) / 2.5, atk=atk, pierce=True, rehit=0.4)
        elif atk.kind == "dash":
            self._dash(owner, atk, dmg, aim, target, enemies or [])
        elif atk.kind == "strike":
            self._strike(owner, atk, dmg, origin, aim, target, enemies or [])
        elif atk.kind == "chain":
            self._chain(owner, atk, dmg, target, enemies or [])
        elif atk.kind == "field":
            self._field(owner, atk, dmg, origin, aim, target)
        elif atk.kind == "teleport":
            dest = self._blink_dest(owner, atk, aim, target)
            self.fx.burst(owner.pos, atk.color, n=26, speed=14)
            owner.blink(dest, 0.6)
            self.fx.burst(dest, atk.color, n=26, speed=14)
            if atk.blast > 0:
                self._blast(owner, atk, dmg, dest, atk.blast, enemies or [])
        elif atk.kind == "ambush":
            if target is not None and not target.dead:
                self._ambush(owner, atk, dmg, target)
        elif atk.kind == "buff":
            owner.add_buff(atk.buff, atk.effect_time, atk.effect_power)
            self.fx.burst(owner.pos, atk.color, n=30, speed=12)
        elif atk.kind == "timeslow":
            self.fx.burst(owner.pos, atk.color, n=50, speed=40)
            for e in enemies or []:
                if not e.dead and e.team != owner.team and (e.pos - owner.pos).length() <= atk.radius:
                    e.apply_status("slow", atk.effect_time, atk.effect_power)
                    if dmg > 0:
                        self._deal(owner, e, dmg, atk)
        if atk.heal > 0 and hasattr(owner, "heal"):
            owner.heal(atk.heal, self.fx)

    def _credit(self, owner, dealt):
        """Lifesteal: heal the attacker for a share of damage it deals."""
        buffs = getattr(owner, "buffs", None)
        if buffs and "lifesteal" in buffs and dealt > 0:
            owner.heal(dealt * buffs["lifesteal"][1], self.fx)

    def _deal(self, owner, target, amount, atk):
        dealt = target.receive_damage(amount, atk.element or owner.element, self.fx, self.app)
        if dealt > 0:
            if atk.effect and not target.dead:
                target.apply_status(atk.effect, atk.effect_time, atk.effect_power)
            self._credit(owner, dealt)
        return dealt

    def _blast(self, owner, atk, dmg, center, radius, enemies):
        """Instant area damage around `center`; damage falls off with distance."""
        self.fx.burst(center, atk.color, n=60, speed=34)
        self.fx.burst(center, (1.0, 0.9, 0.5, 1), n=30, speed=18)
        hit = 0
        for e in enemies:
            if e.dead or e.team == owner.team:
                continue
            dist = (e.pos - center).length()
            if dist > radius + e.hit_radius:
                continue
            falloff = 1.0 - 0.5 * min(1.0, dist / max(radius, 1.0))
            self._deal(owner, e, dmg * falloff, atk)
            hit += 1
        return hit

    def _nova(self, owner, atk, dmg, enemies):
        """Instant area attack centred on the caster."""
        return self._blast(owner, atk, dmg, owner.pos, atk.radius, enemies)

    def _floor_clamp(self, p, margin=3.0):
        f = self.app.world.floor(p.x, p.y)
        return Vec3(p.x, p.y, max(p.z, f + margin))

    def _blink_dest(self, owner, atk, aim, target):
        if atk.seek and target is not None and not target.dead:
            d = target.pos - owner.pos
            if d.lengthSquared() > 1e-6:
                d.normalize()
                return self._floor_clamp(target.pos + d * 12.0)
        return self._floor_clamp(owner.pos + aim * (atk.radius or 70.0))

    def _dash(self, owner, atk, dmg, aim, target, enemies):
        """Burst along a line, damaging everything on the way; optionally explode at the end (dive)."""
        dist = atk.radius or 60.0
        d = Vec3(aim)
        if atk.seek and target is not None and not target.dead:
            to = target.pos - owner.pos
            dist = min(dist, max(10.0, to.length() - 3.0))
            to.normalize()
            d = to
        start = Vec3(owner.pos)
        end = self._floor_clamp(start + d * dist)
        for e in enemies:
            if e.dead or e.team == owner.team:
                continue
            if self._segment_hits(start, end, e.pos, e.hit_radius + 7.0):
                self._deal(owner, e, dmg, atk)
        self.fx.burst(start, atk.color, n=22, speed=16)
        owner.blink(end, 0.5)
        self.fx.burst(end, atk.color, n=22, speed=16)
        if atk.blast > 0:
            self._blast(owner, atk, dmg, end, atk.blast, enemies)

    def _strike(self, owner, atk, dmg, origin, aim, target, enemies):
        """Call damage down on the target (or where you aim); several meteors when count > 1."""
        center = target.pos if (target is not None and not target.dead) else origin + aim * 120.0
        center = self._floor_clamp(Vec3(center), 1.0)
        n = max(1, atk.count)
        for i in range(n):
            c = Vec3(center)
            if i > 0 and atk.spread > 0:
                c += Vec3(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.4, 0.4)) * atk.spread
            for k in range(6):                               # a streak falling from the sky
                self.fx.burst(c + Vec3(0, 0, k * 9.0), atk.color, n=2, speed=3)
            self._blast(owner, atk, dmg, c, atk.radius or 14.0, enemies)

    def _chain(self, owner, atk, dmg, target, enemies):
        """Hit a target, then arc to the nearest other enemies (damage falls 20% per link)."""
        alive = [e for e in enemies if not e.dead and e.team != owner.team]
        if not alive:
            return
        cur = target if (target is not None and not target.dead) else min(alive, key=lambda e: (e.pos - owner.pos).length())
        if (cur.pos - owner.pos).length() > 170.0:
            return
        hit = set()
        prev = Vec3(owner.pos)
        for i in range(max(1, atk.count)):
            hit.add(id(cur))
            for k in range(5):                               # arc of sparks from the previous point
                self.fx.burst(prev + (cur.pos - prev) * (k / 4.0), atk.color, n=2, speed=3)
            self._deal(owner, cur, dmg * (0.8 ** i), atk)
            prev = Vec3(cur.pos)
            nxt = [e for e in alive if id(e) not in hit and not e.dead and (e.pos - prev).length() <= 75.0]
            if not nxt:
                break
            cur = min(nxt, key=lambda e: (e.pos - prev).length())

    def _field(self, owner, atk, dmg, origin, aim, target):
        center = target.pos if (target is not None and not target.dead) else origin + aim * 80.0
        center = self._floor_clamp(Vec3(center), 2.0)
        node = make_telegraph(atk.color)
        node.reparentTo(self.app.render)
        node.setPos(center)
        node.setScale(atk.radius or 24.0)
        effect = (atk.effect, atk.effect_time, atk.effect_power) if atk.effect else None
        self.zones.append(Zone(node, center, atk.radius or 24.0, atk.life or 5.0, dmg, atk.element or owner.element,
                               owner.team, effect, atk.pull, owner))

    def _ambush(self, owner, atk, dmg, target):
        d = target.pos - owner.pos
        if d.lengthSquared() > 1e-6:
            d.normalize()
        dest = self._floor_clamp(target.pos + d * 11.0)
        self.fx.burst(owner.pos, atk.color, n=26, speed=14)
        owner.blink(dest, 0.6)
        mult = 2.0 if "stealth" in getattr(owner, "buffs", {}) else 1.3
        self._deal(owner, target, dmg * mult, atk)
        self.fx.burst(target.pos, atk.color, n=40, speed=20)

    def _prison(self, owner, atk, dmg, target):
        dealt = target.receive_damage(dmg, atk.element or owner.element, self.fx, self.app)
        if dealt > 0 or not target.dead:
            target.apply_status("freeze", atk.effect_time, 1.0)
        self.fx.burst(target.pos, atk.color, n=36, speed=16)

    # -- update -----------------------------------------------------------
    def update(self, dt, targets, world):
        for p in self.projectiles:
            if p.target is not None and not p.target.dead and p.homing > 0:
                to = (p.target.pos - p.pos)
                if to.lengthSquared() > 1e-6:
                    to.normalize()
                    speed = p.vel.length()
                    cur = Vec3(p.vel)
                    cur.normalize()
                    k = min(1.0, p.homing * dt)
                    nd = cur + (to - cur) * k
                    nd.normalize()
                    p.vel = nd * speed
            old = Vec3(p.pos)
            if p.pierce and p.rehit < 1.0:               # tornadoes lose speed and linger where they end up
                p.vel *= max(0.0, 1.0 - 0.7 * dt)
            p.pos += p.vel * dt
            p.life -= dt
            p.age += dt
            p.node.setPos(p.pos)
            p.node.lookAt(p.pos + p.vel)
            hit = False
            for t in targets:
                if t.dead or t.team == p.team:
                    continue
                if p.pierce and id(t) in p.hits and p.age - p.hits[id(t)] < p.rehit:
                    continue
                if self._segment_hits(old, p.pos, t.pos, t.hit_radius + p.radius):
                    dealt = t.receive_damage(p.damage, p.element, self.fx, self.app)
                    if dealt > 0:
                        if p.effect and not t.dead:
                            t.apply_status(*p.effect)
                        self._credit(p.owner, dealt)
                        self.fx.burst(p.pos, p.color)
                        self.app.audio.play("hit", pos=p.pos)
                    if p.pierce:
                        p.hits[id(t)] = p.age                # keeps flying; may hit this target again after `rehit`
                        continue
                    hit = True
                    break
            if not hit and p.pos.z < world.floor(p.pos.x, p.pos.y):
                self.fx.burst(p.pos, (0.8, 0.7, 0.5, 1), n=5, speed=8)
                hit = True
            if hit or p.life <= 0:
                p.dead = True
        for p in self.projectiles:
            if p.dead:
                p.node.removeNode()
        self.projectiles = [p for p in self.projectiles if not p.dead]
        self._update_zones(dt, targets)
        self.fx.update(dt)

    def _update_zones(self, dt, targets):
        for z in self.zones:
            z.life -= dt
            z.acc += dt
            tick = z.acc >= 0.5
            if tick:
                z.acc -= 0.5
            for t in targets:
                if t.dead or t.team == z.team:
                    continue
                to = z.pos - t.pos
                if to.length() > z.radius + t.hit_radius:
                    continue
                if z.pull > 0 and to.lengthSquared() > 1.0:
                    to.normalize()
                    t.pos += to * z.pull * dt
                if tick:
                    if z.dps > 0:
                        dealt = t.receive_damage(z.dps * 0.5, z.element, self.fx, self.app)
                        if dealt > 0:
                            self._credit(z.owner, dealt)
                    if z.effect and not t.dead:
                        t.apply_status(*z.effect)
            if z.life <= 0:
                z.dead = True
        for z in self.zones:
            if z.dead:
                z.node.removeNode()
        self.zones = [z for z in self.zones if not z.dead]

    @staticmethod
    def _segment_hits(a, b, c, r):
        ab = b - a
        l2 = ab.lengthSquared()
        t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, (c - a).dot(ab) / l2))
        closest = a + ab * t
        return (closest - c).lengthSquared() <= r * r

    def clear(self):
        for p in self.projectiles:
            p.node.removeNode()
        self.projectiles = []
        for z in self.zones:
            z.node.removeNode()
        self.zones = []
        self.fx.clear()
