"""Headless logic tests. Run:  python -m tests.test_logic   (no Panda3D needed)."""
import math
from pathlib import Path
import random
import os
import sys
import tempfile

os.environ["MYTHICALBIRD_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests import fake_panda
fake_panda.install()
from unittest.mock import MagicMock

from panda3d.core import Vec3
import importlib
for m in ("config", "savegame", "birds", "regions", "terrain", "models", "world", "weather", "combat", "flight",
          "enemy", "ambient", "audio", "hud", "menus", "controls", "game"):
    importlib.import_module("mythicalbird." + m)

from mythicalbird import config as _cfg
_cfg.EDITION = "normal"        # these tests assume the Standard edition even when run from the Unlocked folder
from mythicalbird import terrain as T
from mythicalbird import regions as R
from mythicalbird.birds import BIRDS, elemental_multiplier
from mythicalbird.combat import CombatSystem
from mythicalbird.config import Settings
from mythicalbird.enemy import EnemyBird
from mythicalbird.flight import InputState, PlayerBird
from mythicalbird.game import MythicalBirdApp
from mythicalbird.savegame import SaveGame
from mythicalbird.arena import Duel, build_arenas
from mythicalbird import race as RC, survival as SV, exploration as EX
from mythicalbird import cosmetics as CO, achievements as AC
from types import SimpleNamespace


class FakeWorld:
    grid = T.TerrainGrid()
    def ground(self, x, y): return self.grid.height(x, y)
    def floor(self, x, y): return self.grid.floor(x, y)
    def surface(self, x, y, z):
        top = R.island_surface(x, y, z)
        f = self.grid.floor(x, y)
        return f if top is None else max(f, top)
    def air_current(self, x, y, z): return R.air_current(x, y, z, self.grid.floor(x, y))
    def resolve_tree_collision(self, pos, r): return R.island_push(pos, r)


class FakeApp:
    def __init__(self):
        self.render = MagicMock()
        self.world = FakeWorld()
        self.audio = MagicMock()
        self.hud = MagicMock()
        self.notes = []
        self.coins = 0
        self.settings = Settings()
        self.hud.notify = lambda t, *a: self.notes.append(t)
    def on_enemy_defeated(self, e): self.coins += e.reward
    def on_player_death(self): self.dead = True


def inp(down=(), pressed=()):
    s = InputState()
    for k in down: s.down[k] = True
    for k in pressed: s.pressed[k] = True; s.down[k] = True
    return s


def test_flight():
    app = FakeApp(); st = app.settings
    p = PlayerBird(app); p.reset(Vec3(0, 0, 80), 0)
    comb = CombatSystem(app)
    for _ in range(300): p.update(1 / 60, inp(["forward"]), st, comb, [])
    assert p.speed > p.d.glide_speed, p.speed
    y0 = p.pos.y
    assert y0 > 100, "should travel forward (+Y at heading 0)"
    h0 = p.heading
    for _ in range(60): p.update(1 / 60, inp(["left"]), st, comb, [])
    assert p.heading != h0 and p.roll < 0, "left turn banks left"
    # boost drains stamina, exhaustion blocks it
    for _ in range(250): p.update(1 / 60, inp(["boost", "forward"]), st, comb, [])
    assert p.exhausted, "boosting must exhaust stamina"
    # stall without thrust: speed decays to glide, never below floor
    for _ in range(600): p.update(1 / 60, inp(), st, comb, [])
    assert p.speed >= p.d.stall_speed * 0.5
    assert p.pos.z >= app.world.floor(p.pos.x, p.pos.y), "never below terrain"
    # land then take off
    p.reset(Vec3(0, 0, app.world.floor(0, 0) + 10), 0)
    p.update(1 / 60, inp(pressed=["takeoff_land"]), st, comb, [])
    assert p.mode == "landing"
    for _ in range(600):
        p.update(1 / 60, inp(), st, comb, [])
        if p.mode == "landed": break
    assert p.mode == "landed", p.mode
    p.update(1 / 60, inp(pressed=["takeoff_land"]), st, comb, [])
    assert p.mode == "takeoff"
    for _ in range(120): p.update(1 / 60, inp(["forward"]), st, comb, [])
    assert p.mode == "flying" and p.altitude > 3, (p.mode, p.altitude)
    # barrel roll + dodge grant invulnerability
    p.update(1 / 60, inp(pressed=["maneuver"]), st, comb, [])
    assert p.roll_t > 0 and p.invuln > 0
    p.reset(Vec3(0, 0, 100), 0)
    p.update(1 / 60, inp(pressed=["defend"]), st, comb, [])
    assert p.dodge_t > 0 and p.invuln > 0
    print("flight ok")


def test_combat_and_enemy_ai():
    app = FakeApp(); st = app.settings
    comb = CombatSystem(app)
    p = PlayerBird(app); p.reset(Vec3(0, 0, 80), 0)
    e = EnemyBird(app, "storm_hawk", Vec3(0, 200, 0), "Normal")
    e.pos = Vec3(0, 60, 80); e.heading = 0
    # three attacks fire and respect cooldown / energy
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e])
    n1 = len(comb.projectiles); assert n1 == 1
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e])
    assert len(comb.projectiles) == n1, "cooldown must block second shot"
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e]); assert len(comb.projectiles) == n1 + 5
    p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e]); assert len(comb.projectiles) == n1 + 5 + 16
    hp0 = e.hp
    for _ in range(240):
        comb.update(1 / 60, [p, e], app.world)
    assert e.hp < hp0, "projectiles must damage the enemy"
    assert e.hp < hp0 or e.dead, "projectiles must damage the enemy"
    # kill -> reward exactly once (fresh enemy so earlier projectile damage can't interfere)
    app.coins = 0
    e = EnemyBird(app, "storm_hawk", Vec3(0, 200, 0), "Normal")
    e.hp = 1
    e.receive_damage(50, "Normal", comb.fx, app); e.receive_damage(50, "Normal", comb.fx, app)
    assert e.dead and app.coins == e.reward == 50, (e.dead, app.coins)
    for _ in range(300): e.update(1 / 60, p, comb)
    assert e.finished()

    # AI: chases, attacks, retreats when hurt, never goes underground
    e2 = EnemyBird(app, "storm_hawk", Vec3(100, 100, 0), "Hard")
    p.reset(Vec3(0, 0, 90), 0)
    seen = set(); fired = 0
    for i in range(60 * 40):
        p.update(1 / 60, inp(["forward"]), st, comb, [e2])
        e2.update(1 / 60, p, comb); comb.update(1 / 60, [p, e2], app.world)
        seen.add(e2.state); fired = max(fired, len(comb.projectiles))
        assert e2.pos.z >= app.world.floor(e2.pos.x, e2.pos.y), "enemy below ground"
        if p.dead: p.reset(Vec3(0, 0, 90), 0)
    assert "chase" in seen and "attack" in seen, seen
    e2.hp = e2.max_hp * 0.2; e2.on_hit(1)
    assert e2.state == "retreat"
    print("combat+ai ok; states seen:", sorted(seen))


def test_misc():
    assert elemental_multiplier("Fire", "Nature") == 1.5 and elemental_multiplier("Lightning", "Rock") == 0.5
    assert BIRDS["eagle"].implemented and len(BIRDS["eagle"].attacks) == 3
    s = Settings(); s.keys["forward"] = "up"
    assert s.key_owner("up") == "forward" and s.key_owner("up", ignore="forward") is None
    print("misc ok")


def _fly(bird_id, keys, frames=600, alt=120):
    app = FakeApp(); st = app.settings
    p = PlayerBird(app, bird_id); p.reset(Vec3(0, 0, app.world.floor(0, 0) + alt), 0)
    comb = CombatSystem(app)
    for _ in range(frames): p.update(1 / 60, inp(keys), st, comb, [])
    return p


def test_species_flight_differs():
    top = {b: _fly(b, ["forward"]).speed for b in ("eagle", "fire", "ice")}
    assert top["fire"] > top["eagle"] > top["ice"], top                       # phoenix fast, owl slow
    turn = {}
    for b in ("eagle", "fire", "ice"):
        p = _fly(b, [], frames=1)
        h0 = p.heading
        app = FakeApp(); comb = CombatSystem(app)
        for _ in range(30): p.update(1 / 60, inp(["left"]), app.settings, comb, [])
        turn[b] = abs(p.heading - h0)
    assert turn["ice"] > turn["eagle"] > turn["fire"] * 0.99, turn            # owl is the most agile
    assert BIRDS["ice"].stall_speed < BIRDS["eagle"].stall_speed < BIRDS["fire"].stall_speed
    # the owl can hold station at far lower speed without falling out of the sky
    p = _fly("ice", ["brake"], frames=300)
    assert p.pos.z > 0 and p.speed >= BIRDS["ice"].stall_speed * 0.5
    print("species flight ok:", {k: round(v, 1) for k, v in top.items()}, {k: round(v) for k, v in turn.items()})


def _setup_duel(bird_id, enemy_dist=60):
    app = FakeApp(); st = app.settings
    comb = CombatSystem(app)
    p = PlayerBird(app, bird_id); p.reset(Vec3(0, 0, 90), 0)
    e = EnemyBird(app, "storm_hawk", Vec3(0, 200, 0), "Normal")
    e.pos = Vec3(0, enemy_dist, 90); e.heading = 0
    return app, st, comb, p, e


def test_fire_bird():
    app, st, comb, p, e = _setup_duel("fire")
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e])               # Fireball
    hp0 = e.hp
    for _ in range(120): comb.update(1 / 60, [p, e], app.world)
    assert e.hp < hp0 and "burn" in e.status, (e.hp, e.status)
    hp1 = e.hp
    for _ in range(60 * 4): e.tick_status(1 / 60, comb.fx, app)
    assert e.hp < hp1 and "burn" not in e.status, "burn must deal damage over time, then expire"
    # Flame Wings: seven-ish fan, shorter range than the plain burst
    app, st, comb, p, e = _setup_duel("fire")
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e]); assert len(comb.projectiles) == 5
    # Inferno Explosion: area damage with falloff, ignores far enemies
    app, st, comb, p, near = _setup_duel("fire", enemy_dist=15)
    far = EnemyBird(app, "storm_hawk", Vec3(0, 200, 0), "Normal"); far.pos = Vec3(0, 160, 90)
    n0, f0 = near.hp, far.hp
    p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [near, far])
    assert near.hp < n0 and "burn" in near.status and far.hp == f0, (near.hp, far.hp)
    print("fire bird ok")


def test_ice_bird():
    app, st, comb, p, e = _setup_duel("ice")
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e])               # Ice Projectile slows
    for _ in range(120): comb.update(1 / 60, [p, e], app.world)
    assert "slow" in e.status and 0.2 <= e.speed_factor < 1.0, e.status
    # Frost Wave: three rings of shards
    app, st, comb, p, e = _setup_duel("ice")
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e]); assert len(comb.projectiles) == 36
    # Frozen Prison without a target costs nothing
    app, st, comb, p, e = _setup_duel("ice", enemy_dist=500)
    e.pos = Vec3(400, -400, 90)
    stam = p.stamina
    p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
    assert p.stamina >= stam and p.cooldowns[2] == 0 and any("target" in n.lower() for n in app.notes)
    # with a target: frozen enemy cannot move or act, then thaws
    app, st, comb, p, e = _setup_duel("ice", enemy_dist=60)
    p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
    assert e.frozen and e.speed_factor == 0.0
    x0, y0 = e.pos.x, e.pos.y
    for _ in range(60): e.update(1 / 60, p, comb)
    assert (e.pos.x, e.pos.y) == (x0, y0) and not comb.projectiles, "frozen enemies neither move nor shoot"
    for _ in range(60 * 4): e.update(1 / 60, p, comb)
    assert not e.frozen, "freeze must expire"
    print("ice bird ok")


def test_selection_and_unlock():
    fake = MagicMock()
    fake.duel = None
    fake._special_mode = lambda: fake.duel is not None
    fake.save = SaveGame(1)
    fake.save.save = lambda: True
    # cannot select a bird you do not own, cannot unlock without coins
    assert MythicalBirdApp.choose_bird(fake, "fire") is False
    assert MythicalBirdApp.unlock_bird(fake, "fire") is False and "fire" not in fake.save.data["unlocked_birds"]
    fake.save.data["coins"] = 700
    assert MythicalBirdApp.unlock_bird(fake, "fire") is True
    assert fake.save.coins == 700 - BIRDS["fire"].unlock_cost and "fire" in fake.save.data["unlocked_birds"]
    assert MythicalBirdApp.unlock_bird(fake, "fire") is False, "no double charge"
    assert MythicalBirdApp.choose_bird(fake, "fire") is True and fake.save.data["selected_bird"] == "fire"
    # unknown ids and enemy-only birds can be neither unlocked nor selected; every real bird can
    fake.save.data["coins"] = 99999
    assert MythicalBirdApp.unlock_bird(fake, "no_such_bird") is False
    assert MythicalBirdApp.unlock_bird(fake, "storm_hawk") is False and MythicalBirdApp.unlock_bird(fake, "inferno_warden") is False
    assert MythicalBirdApp.unlock_bird(fake, "garuda") is True and fake.save.coins == 99999 - BIRDS["garuda"].unlock_cost
    # every implemented bird has the 3 attacks, distinct silhouettes, and valid kinds
    kinds = {"shot", "burst", "storm", "wave", "nova", "prison", "tornado", "dash", "strike", "chain", "field",
             "teleport", "ambush", "buff", "timeslow"}
    for b in BIRDS.values():
        if b.implemented and not b.enemy_only:
            assert len(b.attacks) == 3 and all(a.kind in kinds for a in b.attacks), b.id
    assert len({BIRDS[i].style for i in ("eagle", "fire", "ice")}) == 3
    print("selection ok")


def test_specials_and_dodge_tuning():
    # Eagle: Hunter's Focus raises outgoing damage by 35%, has a cooldown
    app, st, comb, p, e = _setup_duel("eagle")
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e])
    assert "focus" in p.buffs and p.special_cd > 0
    en = p.stamina
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e])
    assert p.stamina >= en, "special on cooldown must cost nothing"
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e])
    assert abs(comb.projectiles[0].damage - 14 * 1.35) < 1e-6, comb.projectiles[0].damage
    # Phoenix: Rebirth Flame heals 35 HP over 4 s (and never above max)
    app, st, comb, p, e = _setup_duel("fire")
    p.hp = 20
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e])
    for _ in range(60 * 5): p.update(1 / 60, inp(), st, comb, [e])
    assert 53 < p.hp <= 56, p.hp
    # Frost Owl: Ice Armor halves damage taken
    app, st, comb, p, e = _setup_duel("ice")
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e])
    hp0 = p.hp; p.receive_damage(20, "Normal", comb.fx, app)
    assert abs((hp0 - p.hp) - 10) < 1e-6, hp0 - p.hp
    # dodge tuning is per species: the owl's i-frames last longest, the phoenix's cost the least
    assert BIRDS["ice"].dodge_invuln > BIRDS["eagle"].dodge_invuln > BIRDS["fire"].dodge_invuln
    assert BIRDS["fire"].dodge_cost < BIRDS["eagle"].dodge_cost
    app, st, comb, p, e = _setup_duel("ice")
    p.update(1 / 60, inp(pressed=["defend"]), st, comb, [e])
    assert p.invuln >= BIRDS["ice"].dodge_invuln - 0.05 and p.dodge_cd == BIRDS["ice"].dodge_cd
    print("specials ok")


def test_elemental_matchups_in_play():
    def dmg_to(foe_id):
        app, st, comb, p, e = _setup_duel("fire")
        foe = EnemyBird(app, foe_id, Vec3(0, 200, 0), "Normal"); foe.pos = Vec3(0, 60, 90); foe.heading = 0
        base = foe.hp
        foe.receive_damage(16, "Fire", comb.fx, app)
        return base - foe.hp
    normal, nature = dmg_to("storm_hawk"), dmg_to("grove_hawk")
    assert abs(nature / normal - 1.5) < 1e-6, (normal, nature)           # Fire beats Nature
    app, st, comb, p, e = _setup_duel("ice")
    foe = EnemyBird(app, "gale_hawk", Vec3(0, 200, 0), "Normal")
    b = foe.hp; foe.receive_damage(10, "Ice", comb.fx, app)
    assert abs((b - foe.hp) - 15) < 1e-6                                  # Ice beats Wind
    foe.hp = foe.max_hp; foe.receive_damage(100, "Normal", comb.fx, app)  # armour of another bird type unaffected
    ember = EnemyBird(app, "ember_hawk", Vec3(0, 200, 0), "Normal")
    assert ember.element == "Fire" and BIRDS["grove_hawk"].element == "Nature"
    # hit reaction
    assert ember.hit_kick == 0
    ember.receive_damage(5, "Normal", comb.fx, app); assert ember.hit_kick == 1.0
    print("elemental matchups ok")


def test_enemy_special_attacks():
    # telegraphed blast: hurts and ignites a player who stays, misses one who leaves
    for stay in (True, False):
        app, st, comb, p, e = _setup_duel("eagle")
        foe = EnemyBird(app, "ember_hawk", Vec3(0, 200, 0), "Normal", always_hunt=True)
        foe.pos = Vec3(0, 40, 90); foe.heading = 180
        p.pos = Vec3(0, 60, 90) if stay else Vec3(0, 300, 90)
        foe.charge = [2, 0.9]
        hp0 = p.hp
        for _ in range(70): foe.update(1 / 60, p, comb)
        assert foe.charge is None, "blast must have detonated"
        if stay:
            assert p.hp < hp0 and "burn" in p.status, (p.hp, p.status)
        else:
            assert p.hp == hp0 and "burn" not in p.status
    # the enemy decides to wind up a blast when the player is inside its radius
    app, st, comb, p, e = _setup_duel("eagle")
    foe = EnemyBird(app, "ember_hawk", Vec3(0, 200, 0), "Normal", always_hunt=True)
    foe.pos = Vec3(0, 40, 90); p.pos = Vec3(0, 60, 90); foe.cooldowns = [9, 9, 0]
    foe._try_fire(p, comb, 20.0)
    assert foe.charge is not None and foe.telegraph is not None
    # Easy enemies never use their special
    foe2 = EnemyBird(app, "ember_hawk", Vec3(0, 200, 0), "Easy", always_hunt=True)
    foe2.pos = Vec3(0, 40, 90); foe2.cooldowns = [9, 9, 0]
    foe2._try_fire(p, comb, 20.0); assert foe2.charge is None
    # frost-owl enemy on Hard can freeze the player, but the freeze is short and blocks control
    app, st, comb, p, e = _setup_duel("eagle")
    owl = EnemyBird(app, "ice", Vec3(0, 200, 0), "Hard", always_hunt=True)
    owl.pos = Vec3(0, 60, 90); owl.heading = 180; owl.cooldowns = [9, 9, 0]
    p.pos = Vec3(0, 0, 90)
    owl._try_fire(p, comb, 60.0)
    assert p.frozen and p.status["freeze"][0] <= 1.2 + 1e-9, p.status
    h0 = p.heading
    for _ in range(30): p.update(1 / 60, inp(["left"]), st, comb, [owl])
    assert abs(p.heading - h0) < 1.0, "frozen player must ignore steering"
    for _ in range(60): p.update(1 / 60, inp(["left"]), st, comb, [owl])
    assert not p.frozen
    print("enemy specials ok")


def test_arena_and_duel_rules():
    from mythicalbird import terrain as T
    grid = T.TerrainGrid()
    arenas = build_arenas(grid)
    assert set(arenas) == {"meadow", "crown", "basin"}
    assert len({(a.cx, a.cy) for a in arenas.values()}) == 3, "arenas must be in different places"
    assert arenas["crown"].fly_z > arenas["basin"].fly_z
    for a in arenas.values():
        for k in range(16):                                # fighters always start above terrain
            import math
            x, y = a.cx + math.cos(k) * a.radius * 0.99, a.cy + math.sin(k) * a.radius * 0.99
            assert grid.floor(x, y) < a.fly_z
        (px, py), ph, (ex, ey), eh = a.start_positions()
        assert math.hypot(px - a.cx, py - a.cy) < a.radius and math.hypot(ex - a.cx, ey - a.cy) < a.radius
        # each side starts facing the other: forward = (-sin h, cos h)
        assert -math.sin(math.radians(ph)) > 0.9 and -math.sin(math.radians(eh)) < -0.9
        pos = Vec3(a.cx + a.radius * 2, a.cy, a.ceiling + 50)
        assert a.contain(pos) and abs(math.hypot(pos.x - a.cx, pos.y - a.cy) - a.radius) < 1e-6 and pos.z == a.ceiling
        inside = Vec3(a.cx, a.cy, a.fly_z); assert not a.contain(inside)
    # best of three; only a player win pays; harder duels pay more; no double counting
    d = Duel("Normal")
    assert d.round_over("enemy") == "next" and d.round == 2
    assert d.round_over("player") == "next" and d.round == 3
    assert d.round_over("enemy") == "match" and d.winner == "player" and d.reward() == 100
    assert d.round_over("enemy") == "match" and d.wins["player"] == 2
    d = Duel("Normal"); d.round_over("player"); d.round_over("player")
    assert d.winner == "enemy" and d.reward() == 0
    d = Duel("Legendary"); d.round_over("enemy"); d.round_over("enemy")
    assert d.reward() == 300
    assert "ROUND" in Duel().scoreboard()
    print("arena + duel ok")


def test_regions_and_terrain():
    import math
    for rid in R.REGION_ORDER:                                   # each centre belongs to its region, cleanly
        cx, cy = R.REGIONS[rid].center
        assert R.region_at(cx, cy) == rid and R.weights(cx, cy)[rid] > 0.99, rid
    assert R.region_at(0, -150) == "hub" and R.region_at(0, 0) == "hub"
    for (x, y) in ((0, 0), (300, 300), (-123, 456), (700, -700)):
        w = R.weights(x, y); assert abs(sum(w.values()) - 1) < 1e-9
        w2 = R.weights(x + 1, y + 1)
        assert max(abs(w[k] - w2[k]) for k in w) < 0.05, "region blend must be smooth"
    # weather follows the region, fades at borders, and the hub is clear
    assert R.weather_for(R.weights(0, 0)) == ("none", 0.0)
    assert R.weather_for(R.weights(520, 520)) == ("ash", 1.0)
    assert R.weather_for(R.weights(-520, 520))[0] == "snow" and R.weather_for(R.weights(-520, -520))[0] == "gust"
    assert R.weather_for(R.weights(520, -520))[0] == "spores"
    # terrain has the promised character
    g = T.TerrainGrid()
    assert max(g.height(470 + dx, 430 + dy) for dx in range(-20, 21, 10) for dy in range(-20, 21, 10)) > 150   # volcano
    def lake_points(rect):
        n = 0
        for x in range(rect[0], rect[2], 20):
            for y in range(rect[1], rect[3], 20):
                if g.height(x, y) < -0.5: n += 1
        return n
    assert lake_points(R.LAVA_RECT) > 40 and lake_points(R.ICE_RECT) > 30, "lava and frozen lakes must exist"
    assert g.height(0, -150) < 40, "the spawn meadow stays gentle"
    # fast-travel arrivals: above ground, inside the world, facing the kingdom's heart
    for rid in R.REGION_ORDER:
        x, y, h = R.travel_destination(rid)
        assert abs(x) < 790 and abs(y) < 790 and g.floor(x, y) < 300
        cx, cy = R.REGIONS[rid].center
        if (cx, cy) != (x, y):
            d = math.hypot(cx - x, cy - y)
            f = (-math.sin(math.radians(h)), math.cos(math.radians(h)))
            assert f[0] * (cx - x) / d + f[1] * (cy - y) / d > 0.99, rid
    # palettes: fire is dark and scorched, ice is bright
    from mythicalbird.world import region_color
    fire = region_color(R.weights(520, 520), 30, 0.95, 0.5); ice = region_color(R.weights(-520, 520), 30, 0.95, 0.5)
    assert sum(fire[:3]) < 1.2 < 2.3 < sum(ice[:3]), (fire, ice)
    print("regions + terrain ok")


def test_wind_kingdom_features():
    ix, iy, top, r = R.ISLANDS[1]
    assert R.island_surface(ix, iy, top + 5) == top and R.island_surface(ix, iy, top - 30) is None
    assert R.island_surface(ix + r * 2, iy, top + 5) is None
    pos = Vec3(ix + 5, iy, top - 8)                                   # inside the rock body
    assert R.island_push(pos, 1.0) and ((pos.x - ix) ** 2 + (pos.y - iy) ** 2) ** 0.5 >= r * 0.95
    pos = Vec3(ix + 5, iy, top + 2); assert not R.island_push(pos, 1.0), "standing on top is not a collision"
    ux, uy = R.UPDRAFTS[0]
    assert R.air_current(ux, uy, 100, 0) > 10 and R.air_current(ux + 250, uy, 100, 0) == 0
    assert R.air_current(ux, uy, R.UPDRAFT_TOP + 50, 0) == 0
    assert R.air_current(ux + 30, uy, 100, 0) < R.air_current(ux, uy, 100, 0)
    # a bird in an updraft climbs; the same bird outside does not
    def alt_after(x, y):
        app = FakeApp(); comb = CombatSystem(app)
        p = PlayerBird(app, "eagle"); p.reset(Vec3(x, y, app.world.floor(x, y) + 150), 0)
        z0 = p.pos.z
        for _ in range(180): p.update(1 / 60, inp(["brake"]), app.settings, comb, [])
        return p.pos.z - z0, p
    up, p = alt_after(ux, uy); out, _ = alt_after(ux + 250, uy)
    assert up > out + 15, (up, out)
    # landing on a floating island
    app = FakeApp(); comb = CombatSystem(app)
    p = PlayerBird(app, "eagle"); p.reset(Vec3(ix, iy, top + 12), 0)
    p.update(1 / 60, inp(pressed=["takeoff_land"]), app.settings, comb, [])
    for _ in range(60 * 14): p.update(1 / 60, inp(["brake"]), app.settings, comb, [])
    assert p.mode == "landed" and top <= p.pos.z <= top + 3, (p.mode, p.pos.z, top)
    print("wind kingdom ok")


def test_territories_and_bosses():
    from mythicalbird.birds import BOSS_IDS
    assert set(BOSS_IDS) == {r.boss for r in R.REGIONS.values() if r.boss}
    for rid, reg in R.REGIONS.items():
        for b in reg.enemy_pool: assert BIRDS[b].implemented and not BIRDS[b].boss, (rid, b)
        if reg.boss:
            d = BIRDS[reg.boss]
            assert d.boss and d.element == reg.element and d.enemy_only and len(d.attacks) == 3 and d.reward_mult > 1
            assert d.max_health > 3 * BIRDS["storm_hawk"].max_health
    assert R.pick_enemy("hub") == "storm_hawk" and R.pick_enemy("fire") in R.REGIONS["fire"].enemy_pool
    app, st, comb, p, e = _setup_duel("eagle")
    warden = EnemyBird(app, "inferno_warden", Vec3(0, 200, 0), "Normal")
    assert warden.reward == 300 and warden.max_hp > 400
    easy = EnemyBird(app, "inferno_warden", Vec3(0, 200, 0), "Easy", always_hunt=True)
    easy.pos = Vec3(0, 40, 90); p.pos = Vec3(0, 60, 90); easy.cooldowns = [9, 9, 0]
    easy._try_fire(p, comb, 20.0); assert easy.charge is not None, "Wardens use specials even on Easy"
    # Frost Warden's Permafrost can freeze the player (capped), even on Easy
    fw = EnemyBird(app, "frost_warden", Vec3(0, 200, 0), "Easy", always_hunt=True)
    fw.pos = Vec3(0, 60, 90); fw.heading = 180; fw.cooldowns = [9, 9, 0]; p.pos = Vec3(0, 0, 90)
    fw._try_fire(p, comb, 60.0); assert p.frozen and p.status["freeze"][0] <= 1.2 + 1e-9
    print("territories + bosses ok")


def test_travel_save_audio_weather():
    # save format carries the new progress fields
    assert SaveGame(1).data["visited_regions"] == ["hub"]
    # fast travel only to visited kingdoms, never during a duel
    fake = MagicMock(); fake.duel = None
    fake._special_mode = lambda: fake.duel is not None
    fake.save = SaveGame(1)
    assert MythicalBirdApp.travel_to(fake, "fire") is False and not fake.resume.called
    fake.save.data["visited_regions"].append("fire")
    assert MythicalBirdApp.travel_to(fake, "fire") is True and fake.player.reset.called and fake.resume.called
    fake.duel = object(); fake.resume.reset_mock()
    assert MythicalBirdApp.travel_to(fake, "hub") is False
    # every region has a music track, and the synth produces a loop of the requested length
    from mythicalbird import audio
    for reg in R.REGIONS.values(): assert reg.music in audio.SOUNDS, reg.music
    assert len(audio.synth_music(*([audio.THEMES["music_ice"][0]] + [1.0, 0.5, 2, 0.02]))) == audio.MUSIC_RATE
    # weather pool: right kind per region, particles stay inside the box around the camera
    from mythicalbird.weather import Weather, BOX_XY
    app = FakeApp(); wx = Weather(app)
    wx.set_weights(R.weights(-520, 520)); assert wx.kind == "snow" and wx.intensity == 1.0
    cam = Vec3(-520, 520, 200)
    for _ in range(120): wx.update(1 / 60, cam)
    assert all(abs(q["pos"].x - cam.x) <= BOX_XY + 1 and abs(q["pos"].y - cam.y) <= BOX_XY + 1 for q in wx.p[:20])
    wx.set_weights(R.weights(0, 0)); assert wx.kind == "none" or wx.intensity == 0.0
    print("travel/save/audio/weather ok")


def test_day_night():
    noon, night, dawn = R.time_of_day(0.5), R.time_of_day(0.0), R.time_of_day(0.25)
    assert noon["day"] > 0.99 and night["day"] < 0.01 and 0.3 < dawn["day"] < 0.7
    assert dawn["warm"] > 0.95 and noon["warm"] < 0.1 and night["warm"] < 0.1
    for i in range(48):                               # light always comes from above, as a unit vector
        d = R.time_of_day(i / 48)["sun_dir"]
        assert d[2] > 0.05 and abs(sum(c * c for c in d) - 1) < 1e-9
    assert R.time_of_day(0.3)["sun_dir"][0] * R.time_of_day(0.7)["sun_dir"][0] < 0, "the sun crosses the sky"
    assert R.time_of_day(1.25)["day"] == R.time_of_day(0.25)["day"]                  # wraps
    assert R.clock_string(0.5) == "Day 12:00" and R.clock_string(0.0).startswith("Night") and "Dawn" in R.clock_string(0.27)
    assert 0 <= R.DEFAULT_TIME < 1 and R.time_of_day(R.DEFAULT_TIME)["day"] > 0.9
    print("day/night ok")


def test_race_rules():
    g = T.TerrainGrid()
    for tid, tr in RC.TRACKS.items():
        pts = RC.resolve(tr.points, g.floor)
        assert len(pts) >= 6 and tid in RC.TRACK_ORDER
        for i, p in enumerate(pts):
            assert g.floor(p[0], p[1]) + 19 < p[2] < 620 and abs(p[0]) < 790 and abs(p[1]) < 790, (tid, i)
            q = pts[(i + 1) % len(pts)]
            assert 60 < math.dist(p, q) < 330, (tid, i, math.dist(p, q))               # flyable spacing
        for b in RC.resolve(tr.boosts, g.floor):
            assert min(math.dist(b, p) for p in pts) < 260
        slots, hd = RC.start_slots(pts, 4)
        assert len({tuple(round(c) for c in s) for s in slots}) == 4
        assert min(math.dist(slots[0], s) for s in slots[1:]) >= 14
        assert math.dist(slots[0], pts[0]) < math.dist(slots[0], pts[-1]) * 2 + 200
        gold, silver, bronze = RC.par_times(pts, tr.laps)
        assert 0 < gold < silver < bronze
    # rules: countdown, ordered checkpoints, laps, finish
    tr = RC.TRACKS["circuit"]; pts = RC.resolve(tr.points, g.floor)
    race = RC.Race(tr, pts, RC.resolve(tr.boosts, g.floor), ["You", "A"])
    far = {"You": (0, 0, 900), "A": (0, 0, 900)}
    race.update(1.0, far); assert race.state == "countdown"
    race.update(2.5, far); assert race.state == "running" and race.events[0][0] == "go"
    race.update(0.1, {"You": pts[3], "A": far["A"]}); assert race.racers["You"].idx == 0, "checkpoints must be taken in order"
    for lap in range(tr.laps):
        for i in range(len(pts)):
            race.update(0.1, {"You": pts[i], "A": far["A"]})
    assert race.racers["You"].finished is not None and race.racers["You"].lap == tr.laps
    assert race.place("You", {"You": pts[0], "A": far["A"]}) == 1
    for _ in range(int(RC.FINISH_GRACE * 10) + 5): race.update(0.1, far)
    assert race.state == "finished"
    # boost rings are once per lap
    race = RC.Race(tr, pts, [(0, 0, 100)], ["You"], time_trial=True); race.state = "running"
    assert race.check_boost("You", (5, 0, 100)) and not race.check_boost("You", (5, 0, 100))
    race.racers["You"].taken.clear(); assert race.check_boost("You", (5, 0, 100))
    # medals pay only the improvement, so retries cannot be farmed
    pars = (50.0, 60.0, 70.0)
    assert RC.medal_for(49, pars) == "gold" and RC.medal_for(55, pars) == "silver" and RC.medal_for(65, pars) == "bronze" and RC.medal_for(90, pars) == ""
    assert RC.medal_reward("", "silver") == 30 and RC.medal_reward("silver", "gold") == 30 and RC.medal_reward("gold", "silver") == 0
    assert RC.medal_reward("gold", "gold") == 0 and RC.medal_reward("", "") == 0
    assert RC.place_reward(1, "Normal") == 120 and RC.place_reward(2, "Normal") == 70 and RC.place_reward(4, "Normal") == 15
    assert RC.place_reward(1, "Legendary") > RC.place_reward(1, "Easy")
    assert abs(RC.rubber_band(0, 5) - 1.0) <= 0.05 + 1e-9 and abs(RC.rubber_band(5, 0) - 1.0) <= 0.05 + 1e-9
    assert RC.format_time(75.34) == "1:15.3"
    print("race rules ok")


def test_ai_racers_finish():
    g = T.TerrainGrid()
    for tid in RC.TRACK_ORDER:
        tr = RC.TRACKS[tid]; pts = RC.resolve(tr.points, g.floor)
        slots, hd = RC.start_slots(pts, 3)
        rng = random.Random(4)
        ais = {n: RC.RacerAI(n, BIRDS[b], 0.95, slots[i], hd, rng) for i, (n, b) in enumerate((("a", "eagle"), ("b", "fire"), ("c", "ice")))}
        race = RC.Race(tr, pts, [], list(ais), time_trial=False)
        pos = {n: a.pos for n, a in ais.items()}
        t = 0.0
        while race.state != "finished" and t < 300:
            t += 1 / 30
            for n, a in ais.items():
                if race.state == "running" and race.racers[n].finished is None:
                    a.update(1 / 30, race.next_point(n), g.floor)
                pos[n] = a.pos
                assert pos[n][2] >= g.floor(pos[n][0], pos[n][1]) + 5.9, "AI never flies into the ground"
            race.update(1 / 30, pos)
        assert race.racers["a"].finished and race.racers["b"].finished, (tid, t)
        order = race.standings(pos); assert order[0] in ("a", "b") and sorted(order) == ["a", "b", "c"]
    print("AI racers finish every track")


def test_survival_rules():
    rng = random.Random(1)
    for w in range(1, 26):
        ids = SV.wave_composition(w, rng)
        assert 1 <= len(ids) <= SV.MAX_ALIVE and all(BIRDS[i].implemented for i in ids), (w, ids)
        assert (w % 5 == 0) == any(BIRDS[i].boss for i in ids), (w, ids)
        assert sum(1 for i in ids if BIRDS[i].boss) <= 1
    assert all(i == "storm_hawk" for i in SV.wave_composition(1, rng))
    assert not any(i == "storm_hawk" for i in SV.wave_composition(7, rng))
    assert {SV.wave_composition(5 * k, rng)[0] for k in range(1, 5)} == set(__import__("mythicalbird.birds", fromlist=["x"]).BOSS_IDS)
    hp = [SV.scaling(w)[0] for w in range(1, 12)]; assert hp == sorted(hp) and hp[0] == 1.0
    s = SV.Survival("Normal")
    assert s.update(1.0, 0, rng) is None
    ev = s.update(SV.FIRST_REST, 0, rng); assert ev[0] == "spawn" and s.wave == 1 and s.state == "fight"
    assert s.update(1.0, 2, rng) is None, "a wave is not clear while birds are alive"
    s.kill(50); s.kill(50)
    ev = s.update(0.1, 0, rng); assert ev == ("clear", 20, 0) and s.coins == 120 and s.cleared == 1
    for w in range(2, 6):
        s.update(SV.REST_TIME + 0.1, 0, rng)
        ev = s.update(0.1, 0, rng)
    assert ev == ("clear", 100, 100), ev                     # wave 5 pays a milestone
    s.over = True; assert s.update(100, 0, rng) is None
    summ = s.summary(3); assert summ["cleared"] == 5 and summ["new_best"] and not s.summary(5)["new_best"]
    print("survival rules ok")


def test_exploration_content():
    sites = EX.wisp_sites()
    assert len(sites) == 5 * EX.WISPS_PER_REGION and len({s["id"] for s in sites}) == len(sites)
    assert sites == EX.wisp_sites(), "wisp layout is deterministic"
    assert all(abs(s["x"]) <= 760 and abs(s["y"]) <= 760 and 30 <= s["alt"] <= 90 for s in sites)
    per = {rid: EX.region_wisps(rid) for rid in R.REGION_ORDER}
    assert all(len(v) == EX.WISPS_PER_REGION for v in per.values())
    assert EX.completed_sets(per["fire"]) == ["fire"] and EX.completed_sets([]) == []
    g = T.TerrainGrid()
    perches = EX.build_perches(g)
    assert len(perches) == 6 and len({p[0] for p in perches}) == 6
    assert all(abs(x) < 790 and abs(y) < 790 for _, x, y in perches)
    hub_peak = next(p for p in perches if p[0] == "Skyroost Peak")
    assert math.hypot(hub_peak[1], hub_peak[2]) <= 331 and g.height(hub_peak[1], hub_peak[2]) >= g.height(0, 0)
    isl = {p[0]: p for p in perches}
    assert (isl["Cloud Crown"][1], isl["Cloud Crown"][2]) == tuple(map(float, R.ISLANDS[4][:2]))
    print("exploration content ok")


def test_mode_flows_with_fake_game():
    # --- Peaceful: collecting a wisp and landing on a perch pay once, persist, and award set bonuses
    fake = MagicMock()
    fake.save = SaveGame(1); fake.save.save = lambda: True
    fake.settings = {"difficulty": "Normal"}
    fake.tod, fake.clock_t = 0.3, 1.0
    first = EX.wisp_sites()[0]
    fake.wisps = [{"id": s["id"], "node": MagicMock(), "pos": Vec3(s["x"], s["y"], 100)} for s in EX.wisp_sites()]
    fake.perches = [{"name": "Skyroost Peak", "node": MagicMock(), "pos": Vec3(10, 10, 50)}]
    fake.player = SimpleNamespace(pos=Vec3(first["x"], first["y"], 100), mode="flying")
    MythicalBirdApp._exploration(fake, 1.0)
    assert fake.save.data["wisps"] == [first["id"]] and fake.save.coins == EX.WISP_COINS
    MythicalBirdApp._exploration(fake, 1.0)
    assert fake.save.coins == EX.WISP_COINS, "a wisp pays once"
    assert fake.tod > 0.3, "time of day advances in peaceful mode"
    for s in EX.wisp_sites():                                                    # collect the rest of that kingdom
        if s["region"] == first["region"] and s["id"] not in fake.save.data["wisps"]:
            fake.player.pos = Vec3(s["x"], s["y"], 100)
            MythicalBirdApp._exploration(fake, 0.1)
    assert first["region"] in fake.save.data["wisp_sets"]
    assert fake.save.coins == EX.WISPS_PER_REGION * EX.WISP_COINS + EX.WISP_SET_BONUS
    c = fake.save.coins
    fake.player = SimpleNamespace(pos=Vec3(12, 10, 51), mode="flying")
    MythicalBirdApp._exploration(fake, 0.1); assert fake.save.coins == c, "flying over a perch is not enough"
    fake.player.mode = "landed"
    MythicalBirdApp._exploration(fake, 0.1); assert fake.save.coins == c + EX.PERCH_COINS
    MythicalBirdApp._exploration(fake, 0.1); assert fake.save.coins == c + EX.PERCH_COINS

    # --- Race result: record + payouts (race pays by place, time trial by medal improvement)
    g = T.TerrainGrid(); tr = RC.TRACKS["islands"]; pts = RC.resolve(tr.points, g.floor)
    def run(time_trial, t_finish, others):
        fk = MagicMock(); fk.save = SaveGame(1); fk.save.save = lambda: True
        fk.settings = {"difficulty": "Normal"}
        names = ["You"] + list(others)
        fk.race = RC.Race(tr, pts, [], names, time_trial)
        fk.race.racers["You"].finished = t_finish
        for n, tt in others.items(): fk.race.racers[n].finished = tt
        fk.race_pars = (20.0, 25.0, 30.0)
        pos = {n: pts[0] for n in names}
        return fk, pos
    fk, pos = run(False, 30.0, {"A": 25.0, "B": 40.0})
    MythicalBirdApp.finish_race(fk, pos)
    assert fk.save.coins == 70 and fk.save.data["race_records"]["islands"]["best"] == 30.0   # second place
    assert fk.menus.mode_result.called
    fk, pos = run(True, 24.0, {})
    MythicalBirdApp.finish_race(fk, pos)
    assert fk.save.coins == 30 and fk.save.data["race_records"]["islands"]["medal"] == "silver"
    fk.race.racers["You"].finished = 19.0
    MythicalBirdApp.finish_race(fk, pos)
    assert fk.save.coins == 60 and fk.save.data["race_records"]["islands"]["medal"] == "gold" and fk.save.data["race_records"]["islands"]["best"] == 19.0
    MythicalBirdApp.finish_race(fk, pos); assert fk.save.coins == 60, "repeating a medal pays nothing"

    # --- Survival step: spawn, clear (bonus + heal), game over, result
    fs = MagicMock(); fs.save = SaveGame(1); fs.save.save = lambda: True
    fs.rng = random.Random(2); fs.enemies = []; fs.survival_end_t = 0.0
    fs.survival = SV.Survival("Normal")
    fs.player = SimpleNamespace(hp=40.0, max_hp=100.0, stamina=0.0, d=SimpleNamespace(max_stamina=100.0, name="Eagle", id="eagle"))
    fs.arena = SimpleNamespace(name="Alpine Crown")
    for _ in range(5): MythicalBirdApp._survival_step(fs, 1.0)
    assert fs._spawn_wave.called and fs.survival.wave == 1
    MythicalBirdApp._survival_step(fs, 0.1)                         # no enemies listed alive -> wave clear
    assert fs.save.coins == 20 and fs.player.hp == 70.0 and fs.player.stamina == 100.0
    fs.finish_survival = lambda: MythicalBirdApp.finish_survival(fs)       # the step calls it on the instance
    fs.survival.over = True; fs.survival_end_t = 0.5
    MythicalBirdApp._survival_step(fs, 1.0)
    assert fs.menus.mode_result.called and fs.save.data["survival_best"] == 1
    print("mode flows ok")


def test_cosmetics():
    for kind, items in CO.CATALOG.items():
        ids = [i["id"] for i in items]
        assert len(ids) == len(set(ids)) and items[0]["cost"] == 0, kind
        assert all(i["cost"] >= 0 for i in items) and all(i["cost"] >= 100 for i in items if i["cost"] > 0)
    pal = BIRDS["eagle"].palette
    lum = lambda c: 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    assert CO.skin_palette(pal, "default") == pal and CO.skin_palette(pal, "nonsense") == pal
    seen = set()
    for sk in CO.SKINS[1:]:
        out = CO.skin_palette(pal, sk["id"])
        assert set(out) == set(pal), "a skin must not add or remove palette entries"
        for k in CO.KEEP_KEYS:
            if k in pal: assert out[k] == pal[k], f"{sk['id']} must not recolour {k}"
        assert out["body"] != pal["body"]
        assert all(0.0 <= c <= 1.0 for v in out.values() for c in v[:3]) and all(v[3] == pal[k][3] for k, v in out.items())
        assert lum(out["belly"]) > lum(out["body"]) or lum(pal["belly"]) <= lum(pal["body"]), "feather shading survives"
        seen.add(tuple(round(c, 3) for c in out["body"]))
    assert len(seen) == len(CO.SKINS) - 1, "every skin looks different"
    assert CO.skin_palette(BIRDS["fire"].palette, "midnight")["body"] != CO.skin_palette(BIRDS["ice"].palette, "midnight")["body"]
    # trails
    assert CO.trail_color("default", (1, .5, .1, 1), 0) == (1, .5, .1, 1) and CO.trail_color("default", (), 0) == ()
    assert CO.trail_color("none", (1, .5, .1, 1), 0) == () and CO.trail_color("aurora", (), 0)[3] == 1
    assert CO.trail_color("rainbow", (), 0.0) != CO.trail_color("rainbow", (), 1.0)
    assert all(0 <= c <= 1 for c in CO.trail_color("rainbow", (), 3.3))
    assert CO.flourish_bursts("none") == [] and CO.flourish_bursts("bogus") == [] and len(CO.flourish_bursts("feathers")) == 2
    # buying and equipping
    d = SaveGame(1).data
    d["coins"] = 100
    ok, msg = CO.buy(d, "skins", "midnight"); assert not ok and d["coins"] == 100 and "50" in msg
    d["coins"] = 500
    assert CO.buy(d, "skins", "midnight")[0] and d["coins"] == 350 and CO.owns(d, "skins", "midnight")
    assert not CO.buy(d, "skins", "midnight")[0] and d["coins"] == 350, "no double charge"
    assert not CO.buy(d, "skins", "nope")[0]
    assert not CO.equip(d, "skins", "golden", "eagle")[0], "cannot equip what you do not own"
    assert not CO.equip(d, "skins", "midnight")[0], "a skin needs a bird"
    assert CO.equip(d, "skins", "midnight", "eagle")[0]
    assert CO.equipped(d, "skins", "eagle") == "midnight" and CO.equipped(d, "skins", "fire") == "default", "skins are per bird"
    assert CO.buy(d, "trails", "aurora")[0] and CO.equip(d, "trails", "aurora")[0] and CO.equipped(d, "trails") == "aurora"
    assert CO.buy(d, "flourishes", "sparkle")[0] and CO.equip(d, "flourishes", "sparkle")[0]
    assert CO.owned_extras(d) == 3
    # economy sanity: cosmetics are cheaper than birds; nothing here touches stats
    assert max(i["cost"] for k in CO.CATALOG.values() for i in k) < BIRDS["fire"].unlock_cost
    assert all(set(i) <= {"id", "name", "cost", "tint", "amount", "color", "bursts"} for k in CO.CATALOG.values() for i in k)
    print("cosmetics ok")


def test_achievements():
    ids = [a.id for a in AC.ACHIEVEMENTS]
    assert len(ids) == len(set(ids)) == 20 and all(a.target > 0 and a.reward > 0 for a in AC.ACHIEVEMENTS)
    d = SaveGame(1).data
    assert AC.unlock_new(d) == [] and d["achievements"] == [] and d["coins"] == 0, "a fresh save earns nothing"
    d["enemies_defeated"] = 30
    got = AC.unlock_new(d)
    assert {a.id for a in got} == {"first_blood", "hunter"} and d["coins"] == 20 + 40
    assert AC.unlock_new(d) == [] and d["coins"] == 60, "each achievement pays once"
    assert AC.progress(d, AC.BY_ID["slayer"]) == (30, 100) and AC.progress({**d, "enemies_defeated": 999}, AC.BY_ID["slayer"]) == (100, 100)
    # every achievement is reachable: a save that satisfies all targets unlocks all 20
    full = SaveGame(1).data
    full.update(enemies_defeated=100, completed_regions=["fire", "ice", "wind", "grove"],
                visited_regions=["hub", "fire", "ice", "wind", "grove"], discovered_locations=list("abcdefgh"),
                wisps=[str(i) for i in range(40)], perches=list("abcdef"), races_won=1, duels_won=5,
                survival_best=10, unlocked_birds=["eagle", "fire", "ice"], play_time=3600.0,
                race_records={t: {"best": 50, "medal": "gold"} for t in RC.TRACK_ORDER})
    for kind, ids_ in (("skins", ["midnight", "golden"]), ("trails", ["aurora", "petal"]), ("flourishes", ["sparkle"])):
        full["cosmetics"]["owned"][kind] += ids_
    got = AC.unlock_new(full)
    assert len(got) == 20 and full["coins"] == sum(a.reward for a in AC.ACHIEVEMENTS), [a.id for a in AC.ACHIEVEMENTS if a not in got]
    catalog = BIRDS["fire"].unlock_cost + BIRDS["ice"].unlock_cost + sum(i["cost"] for k in CO.CATALOG.values() for i in k)
    assert sum(a.reward for a in AC.ACHIEVEMENTS) < 0.30 * catalog, "achievements must not trivialise the economy"
    print("achievements ok")


def test_save_slots_and_stats():
    from mythicalbird.savegame import _path
    for n in (2, 3): SaveGame.delete(n)
    assert SaveGame.summary(2) is None
    s = SaveGame(2); s.data["coins"] = 123; s.data["play_time"] = 61.0
    s.bird_stat("eagle", "kills"); s.bird_stat("eagle", "kills"); s.bird_stat("eagle", "flight_time", 2.5)
    s.bird_stat_max("eagle", "survival_best", 4); s.bird_stat_max("eagle", "survival_best", 2)
    CO.buy(s.data, "skins", "midnight") or None
    s.data["cosmetics"]["owned"]["trails"].append("aurora"); CO.equip(s.data, "trails", "aurora"); assert s.save()
    assert s.data["bird_stats"]["eagle"] == {"kills": 2, "flight_time": 2.5, "survival_best": 4}
    sm = SaveGame.summary(2); assert sm["coins"] == 123 and sm["birds"] == 1 and sm["play_time"] == 61.0
    back = SaveGame.load(2)
    assert back.data["bird_stats"]["eagle"]["kills"] == 2 and CO.equipped(back.data, "trails") == "aurora", "progress round-trips"
    assert SaveGame.load(3).data["coins"] == 0 and SaveGame.summary(3) is None, "slots are independent"
    # saves written by older versions (no cosmetics/achievements keys) still load
    import json
    _path(3).write_text(json.dumps({"coins": 50, "unlocked_birds": ["eagle"]}))
    old = SaveGame.load(3)
    assert old.data["coins"] == 50 and old.data["achievements"] == [] and CO.owns(old.data, "skins", "default")
    assert SaveGame.delete(2) and SaveGame.summary(2) is None and SaveGame.delete(3)
    # switching slots through the app: saves the old one only if it exists, loads the new one, rebuilds the bird
    fake = MagicMock(); fake.slot = 1; fake.save = SaveGame(1); fake.save.data["coins"] = 9
    assert MythicalBirdApp.switch_slot(fake, 1) is False
    assert MythicalBirdApp.switch_slot(fake, 2) is True and fake.slot == 2 and fake.save.slot == 2 and fake.save.coins == 0
    fake.set_player_bird.assert_called_with("eagle", force=True)
    fake.settings.__setitem__.assert_called_with("slot", 2)
    fake.save.data["coins"] = 5; fake.save.save()
    assert MythicalBirdApp.delete_slot(fake, 2) and not SaveGame.exists(2) and fake.save.coins == 0
    print("slots + stats ok")


def test_cosmetics_in_game_and_app():
    # the app buys, equips and rebuilds the model only when the active bird's skin changes
    fake = MagicMock(); fake.save = SaveGame(1); fake.save.save = lambda: True
    fake.save.data["coins"] = 1000; fake.player.d.id = "eagle"
    assert MythicalBirdApp.buy_item(fake, "skins", "golden")[0] and fake.save.coins == 800 and fake.check_achievements.called
    assert MythicalBirdApp.equip_item(fake, "skins", "golden", "fire")[0] and not fake.set_player_bird.called
    assert MythicalBirdApp.equip_item(fake, "skins", "golden", "eagle")[0]
    fake.set_player_bird.assert_called_with("eagle", force=True)
    assert not MythicalBirdApp.equip_item(fake, "skins", "shadow", "eagle")[0]
    # check_achievements pays through the save and queues banners
    fake = MagicMock(); fake.save = SaveGame(1); fake.save.save = lambda: True; fake.ach_queue = []
    fake.save.data["enemies_defeated"] = 1
    new = MythicalBirdApp.check_achievements(fake); assert [a.id for a in new] == ["first_blood"] and len(fake.ach_queue) == 1
    # PlayerBird consults the app for skin, trail colour and takeoff/landing flourish
    app = FakeApp(); app.skin_for = MagicMock(side_effect=lambda d: d.palette)
    app.trail_colour = lambda d: (0.4, 1.0, 0.75, 1)
    app.flourish_bursts = lambda: [{"color": (1, 1, 1, 1), "n": 5, "speed": 5}]
    comb = CombatSystem(app); comb.fx.burst = MagicMock()
    p = PlayerBird(app, "eagle"); assert app.skin_for.called
    p.reset(Vec3(0, 0, app.world.floor(0, 0) + 150), 0)
    for _ in range(60): p.update(1 / 60, inp(["forward"]), app.settings, comb, [])
    assert any(c.args[1] == (0.4, 1.0, 0.75, 1) for c in comb.fx.burst.call_args_list), "equipped trail colour is used"
    comb.fx.burst.reset_mock()
    p.mode = "takeoff"; p.update(1 / 60, inp(), app.settings, comb, [])
    assert any(c.kwargs.get("n") == 5 for c in comb.fx.burst.call_args_list), "flourish fires on takeoff"
    comb.fx.burst.reset_mock()
    p.mode = "flying"; p.update(1 / 60, inp(), app.settings, comb, [])
    assert not any(c.kwargs.get("n") == 5 for c in comb.fx.burst.call_args_list), "no flourish for ordinary flight"
    # trail "none" really disables the phoenix's species trail
    app2 = FakeApp(); app2.trail_colour = lambda d: ()
    comb2 = CombatSystem(app2); comb2.fx.burst = MagicMock()
    ph = PlayerBird(app2, "fire"); ph.reset(Vec3(0, 0, app2.world.floor(0, 0) + 150), 0)
    for _ in range(60): ph.update(1 / 60, inp(["forward"]), app2.settings, comb2, [])
    assert not comb2.fx.burst.called
    print("cosmetics in game ok")


def test_perf_monitor_and_layout():
    from mythicalbird.perf import PerfMonitor, fit_scale, LEVELS, EFFECT_SCALE, VIEW_SCALE
    def feed(pm, fps, seconds):
        for _ in range(int(fps * seconds)): pm.add(1.0 / fps)
    pm = PerfMonitor(); lvl = 2
    assert pm.advise(60, lvl, 2) == 2, "no decision without data"
    feed(pm, 60, 6); assert pm.advise(60, lvl, 2) == 2 and abs(pm.avg_fps() - 60) < 0.5, "steady 60 fps is left alone"
    feed(pm, 30, 5); lvl = pm.advise(60, lvl, 2); assert lvl == 1, "sustained 30 fps lowers quality"
    assert pm.avg_fps() == 0.0, "history restarts after a change"
    feed(pm, 30, 5); assert pm.advise(60, lvl, 2) == 1, "cooldown prevents an immediate second drop"
    feed(pm, 30, 5); assert pm.advise(60, lvl, 2) == 0, "...but it can keep lowering if frames stay slow"
    feed(pm, 20, 20); assert pm.advise(60, 0, 2) == 0, "never below Low"
    # regression: after reset() the monitor must work again (a stale running total once froze auto quality)
    pm = PerfMonitor(); feed(pm, 60, 12); pm.reset()
    assert pm.avg_fps() == 0.0 and pm.span == 0.0 and not pm.samples
    feed(pm, 30, 5); assert pm.advise(60, 2, 2) == 1, "a reset monitor still lowers quality on slow frames"
    pm = PerfMonitor(); feed(pm, 60, 12); pm.reset(); feed(pm, 30, 5)
    assert pm._recent_fps() is not None and abs(pm._recent_fps() - 30) < 0.5
    # hitches (loading, window drag) are ignored, and brief dips do not trigger anything
    pm = PerfMonitor(); feed(pm, 60, 6)
    pm.add(2.0); pm.add(0.9); pm.add(-1); pm.add(0)
    assert pm.advise(60, 2, 2) == 2 and abs(pm.avg_fps() - 60) < 0.5
    # quality is restored only after long, comfortable headroom, and never above the user's chosen level
    pm = PerfMonitor(); lvl = 0
    for _ in range(40):
        feed(pm, 120, 1); lvl = pm.advise(60, lvl, 1)
        if lvl: break
    assert lvl == 1 and pm.t >= 25
    feed(pm, 120, 40); assert pm.advise(60, 1, 1) == 1, "capped at the user's setting"
    pm = PerfMonitor(); feed(pm, 100, 5)
    assert abs(pm.low_fps() - 100) < 1, "one stray slow frame is under 1% of samples"
    for _ in range(10): pm.add(1 / 5)
    assert pm.low_fps() < 10 and pm.low_fps() < pm.avg_fps() and abs(pm.frame_ms() - 1000 / pm.avg_fps()) < 1.0
    assert LEVELS == ["Low", "Medium", "High"] and all(0 < EFFECT_SCALE[l] <= 1 and 0 < VIEW_SCALE[l] <= 1 for l in LEVELS)
    assert EFFECT_SCALE["Low"] < EFFECT_SCALE["Medium"] < EFFECT_SCALE["High"] == 1.0
    # panel layout: wide panels shrink on narrow screens, never grow
    assert fit_scale(1.35, 16 / 9) == 1.0 and fit_scale(1.35, 4 / 3) < 1.0 and fit_scale(0.5, 4 / 3) == 1.0
    assert abs(fit_scale(1.35, 4 / 3) * 1.35 - 4 / 3 * 0.97) < 1e-9 and fit_scale(0, 1.0) == 1.0
    for aspect in (1.25, 4 / 3, 16 / 10, 16 / 9, 21 / 9, 32 / 9):
        for half in (0.5, 0.8, 1.15, 1.25, 1.35, 1.5):
            assert half * fit_scale(half, aspect) <= aspect + 1e-9, (aspect, half)
    print("perf monitor + layout ok")


def test_polish_settings_and_audio():
    from mythicalbird import audio, config
    d = config.DEFAULT_SETTINGS
    assert d["shadows"] == "Off" and d["effects"] == "High" and d["auto_quality"] is True, "risky options default to off/safe"
    for rid in R.REGION_ORDER:                                    # every kingdom has its own ambience loop
        assert audio.AMBIENCE[rid] in audio.SOUNDS
    seen = set()
    for name in audio.AMBIENCE.values():
        samples = audio.SOUNDS[name][0]()
        assert len(samples) == int(audio.AMB_RATE * audio.AMB_SECONDS) and all(abs(s) < 3 for s in samples)
        assert abs(samples[0]) < 0.05 and abs(samples[-1]) < 0.05, "loop points are faded"
        assert max(abs(s) for s in samples) > 0.05, "ambience is audible"
        seen.add(round(sum(abs(s) for s in samples[:4000]), 3))
    assert len(seen) == len(audio.AMBIENCE), "ambiences differ from one another"
    # effects scale reduces particle counts but never to zero, and sparks are capped
    app = FakeApp(); comb = CombatSystem(app)
    comb.fx.scale = 0.3; comb.fx.burst(Vec3(0, 0, 0), (1, 1, 1, 1), n=30); assert 8 <= len(comb.fx.sparks) <= 10
    comb.fx.burst(Vec3(0, 0, 0), (1, 1, 1, 1), n=1); assert len(comb.fx.sparks) >= 9
    comb.fx.scale = 1.0
    for _ in range(40): comb.fx.burst(Vec3(0, 0, 0), (1, 1, 1, 1), n=30)
    assert len(comb.fx.sparks) <= comb.fx.MAX_SPARKS + 30, "particle count is capped"
    print("polish settings + audio ok")


KNOWN_KINDS = {"shot", "burst", "storm", "wave", "nova", "prison", "tornado", "dash", "strike", "chain", "field",
               "teleport", "ambush", "buff", "timeslow"}


def test_full_roster_data():
    from mythicalbird.birds import playable_ids, CORE_ORDER, LEGEND_ORDER, ai_attacks, AI_KINDS, ELEMENT_COLORS
    from mythicalbird.models import STYLE_SPECS
    ids = playable_ids()
    assert len(CORE_ORDER) == 13 and len(LEGEND_ORDER) == 8 and len(ids) == 21 and len(set(ids)) == 21
    spec_core = ["eagle", "spinning", "fire", "ice", "wind", "lightning", "light", "dark", "stealth", "healing",
                 "rock", "illusion", "garuda"]
    assert CORE_ORDER == spec_core, "the 13 classes from the design spec"
    assert {"water", "nature", "poison", "crystal", "sound", "time", "space", "cosmic"} == set(LEGEND_ORDER)
    assert len({BIRDS[i].name for i in ids}) == 21
    assert len({BIRDS[i].style for i in ids}) == 21, "every bird has its own silhouette"
    for i in ids:
        b = BIRDS[i]
        assert b.implemented and not b.enemy_only and b.tier == ("core" if i in CORE_ORDER else "legendary")
        assert len(b.attacks) == 3 and b.special is not None, i
        assert b.element in ELEMENT_COLORS, (i, b.element)
        assert b.style in STYLE_SPECS or b.style in ("eagle", "phoenix", "owl"), (i, b.style)
        assert set(b.palette) >= {"body", "belly", "head", "wing", "wing_edge", "wingtip", "tail", "beak", "eye", "leg"}, i
        assert 70 <= b.max_health <= 260 and b.stall_speed < b.glide_speed < b.max_speed, i
        for a in b.attacks:
            assert a.kind in KNOWN_KINDS, (i, a.name, a.kind)
            assert a.cooldown > 0 and a.energy > 0 and a.damage >= 0 and a.description, (i, a.name)
            if a.kind in ("buff",): assert a.buff and a.effect_time > 0, (i, a.name)
            if a.kind in ("nova", "strike", "field", "timeslow"): assert a.radius > 0, (i, a.name)
            if a.kind in ("field", "tornado"): assert a.life > 0 or a.kind == "tornado"
            if a.kind not in ("buff", "timeslow", "teleport"): assert a.damage > 0 or a.heal > 0, (i, a.name)
        sp = b.special
        assert sp.kind in {"focus", "heal", "armor", "haste", "overdrive", "stealth", "evade", "lifesteal", "divine",
                           "shield", "rewind"} and sp.cooldown > 0 and sp.energy > 0, i
        ai = ai_attacks(b)
        assert len(ai) == 3 and all(a.kind in AI_KINDS for a in ai) and all(a.damage > 0 for a in ai), i
        if ai[2].kind == "nova": assert ai[2].radius > 0
    # every mechanic kind is used by at least one bird, and the roster is varied
    assert {a.kind for i in ids for a in BIRDS[i].attacks} == KNOWN_KINDS
    assert len({BIRDS[i].special.kind for i in ids}) >= 10
    assert len({(BIRDS[i].max_speed, BIRDS[i].turn_rate, BIRDS[i].max_health) for i in ids}) >= 19, "distinct flight stats"
    assert BIRDS["poison"].stall_speed <= 2 and BIRDS["poison"].stall_speed == min(BIRDS[i].stall_speed for i in ids)
    assert BIRDS["rock"].turn_rate == min(BIRDS[i].turn_rate for i in ids) and BIRDS["rock"].max_health >= 190
    assert BIRDS["garuda"].wingspan == max(BIRDS[i].wingspan for i in ids) and BIRDS["garuda"].size == max(BIRDS[i].size for i in ids)
    assert BIRDS["lightning"].max_speed >= 62 and BIRDS["spinning"].turn_rate >= 150
    # prices: spec classes are cheaper than legendary birds; Garuda is the premium class bird
    assert all(BIRDS[i].unlock_cost == 0 for i in ["eagle"]) and BIRDS["fire"].unlock_cost == BIRDS["ice"].unlock_cost == 600
    assert all(BIRDS[i].unlock_cost >= 1500 for i in LEGEND_ORDER) and BIRDS["garuda"].unlock_cost >= 3000
    # new element matchups
    from mythicalbird.birds import elemental_multiplier as em
    assert em("Poison", "Nature") == 1.5 and em("Nature", "Poison") == 0.75 and em("Sound", "Crystal") == 1.5
    assert em("Fire", "Nature") == 1.5 and em("Water", "Fire") == 1.5 and em("Ice", "Wind") == 1.5
    # every bird model builds (all silhouettes), in every animation pose
    from mythicalbird.models import BirdModel
    for i in ids:
        b = BirdModel(BIRDS[i].palette, BIRDS[i].wingspan, BIRDS[i].size, style=BIRDS[i].style)
        for amp in (0, 14, 34): b.animate(1.3, amp, glide_bias=6)
    print("roster data ok:", len(ids), "birds,", len(KNOWN_KINDS), "attack kinds")


def _mk(app, bird_id="storm_hawk", pos=(0, 60, 90), diff="Normal", hunt=False):
    e = EnemyBird(app, bird_id, Vec3(0, 200, 0), diff, always_hunt=hunt)
    e.pos = Vec3(*pos); e.heading = 180
    return e


def _run(comb, app, targets, frames=60):
    for _ in range(frames):
        comb.update(1 / 60, targets, app.world)
        for t in targets:
            if hasattr(t, "tick_status"): t.tick_status(1 / 60, comb.fx, app)


def test_new_mechanics_projectiles():
    # Tornado: slow, wide, keeps hitting the same target
    app, st, comb, p, e = _setup_duel("spinning", 35)
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e])
    assert comb.projectiles and comb.projectiles[0].pierce
    hp0 = e.hp; _run(comb, app, [p, e], 270)
    hits = (hp0 - e.hp) / BIRDS["spinning"].attacks[1].damage
    assert hits >= 2.5, f"a tornado hits repeatedly ({hits:.1f})"
    # Wind Blade pierces: two enemies in a line are both hit
    app, st, comb, p, e1 = _setup_duel("wind", 50)
    e2 = _mk(app, pos=(0, 110, 90)); e2.heading = 180
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e1, e2])
    _run(comb, app, [p, e1, e2], 60)
    assert e1.hp < e1.max_hp and e2.hp < e2.max_hp, "piercing shot hits everything on its line"
    # a normal shot stops at the first enemy
    app, st, comb, p, e1 = _setup_duel("eagle", 50)
    e2 = _mk(app, pos=(0, 110, 90))
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e1, e2])
    _run(comb, app, [p, e1, e2], 60)
    assert e2.hp == e2.max_hp
    # shot speed and size come from the attack data
    app, st, comb, p, e = _setup_duel("lightning", 200)
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e])
    assert comb.projectiles[0].vel.length() > 400
    app, st, comb, p, e = _setup_duel("rock", 200)
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e])
    assert comb.projectiles[0].radius > 2.0 and comb.projectiles[0].vel.length() < 120
    # burst count follows the data (Prism Condor: 7 shards; Healing Wings: 5 and heals)
    app, st, comb, p, e = _setup_duel("crystal", 200)
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e]); assert len(comb.projectiles) == 7
    app, st, comb, p, e = _setup_duel("healing", 200)
    p.hp = 50; p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
    assert len(comb.projectiles) == 5 and abs(p.hp - 68) < 0.5, p.hp
    # storm counts: Garuda 24, Illusion 10
    app, st, comb, p, e = _setup_duel("garuda", 200)
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e]); assert len(comb.projectiles) == 24
    app, st, comb, p, e = _setup_duel("illusion", 200)
    p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e]); assert len(comb.projectiles) == 10
    print("projectile mechanics ok")


def test_new_mechanics_movement_and_area():
    # Air Dash: moves ~70 forward, damages what is on the path, briefly invulnerable
    app, st, comb, p, e = _setup_duel("wind", 40)
    start = Vec3(p.pos); p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
    assert 60 < (p.pos - start).length() < 90 and p.invuln > 0.3 and e.hp < e.max_hp
    # Celestial Dive: seeks the target and explodes on arrival (path hit + blast)
    app, st, comb, p, e = _setup_duel("garuda", 100)
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e])
    assert (p.pos - e.pos).length() < 12 and e.hp < e.max_hp - BIRDS["garuda"].attacks[1].damage * 0.9 and "burn" in e.status
    # Thunder Strike: lands on target, stuns; Meteor Rain: several hits
    app, st, comb, p, e = _setup_duel("lightning", 120)
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e])
    assert e.hp < e.max_hp and e.frozen
    app, st, comb, p, e = _setup_duel("space", 120)
    n0 = e.hp; p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
    assert (n0 - e.hp) >= BIRDS["space"].attacks[2].damage * 1.4 and "burn" in e.status
    # Chain Lightning: three enemies in reach are all hit, damage falls along the chain, far ones are skipped
    app, st, comb, p, e1 = _setup_duel("lightning", 60)
    e2 = _mk(app, pos=(40, 70, 90)); e3 = _mk(app, pos=(80, 80, 90)); far = _mk(app, pos=(0, 300, 90))
    p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e1, e2, e3, far])
    d1, d2, d3 = e1.max_hp - e1.hp, e2.max_hp - e2.hp, e3.max_hp - e3.hp
    assert d1 > 0 and d2 > 0 and d3 > 0 and d1 > d2 > d3 and far.hp == far.max_hp, (d1, d2, d3)
    app, st, comb, p, e = _setup_duel("lightning", 400)
    en = p.stamina; p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
    assert p.stamina >= en and p.cooldowns[2] == 0, "no target in range: nothing is spent"
    # Shadow Teleport: blink ahead, invulnerable, burst hits enemies at the destination
    app, st, comb, p, e = _setup_duel("dark", 75)
    start = Vec3(p.pos); p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
    assert 65 < (p.pos - start).length() < 85 and p.invuln > 0.4 and e.hp < e.max_hp
    # Shadow Ambush: needs a target; strikes from behind for double damage out of stealth
    app, st, comb, p, e = _setup_duel("stealth", 400); e.pos = Vec3(0, 400, 90)
    en = p.stamina; p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e]); assert p.stamina >= en
    def ambush(stealth):
        app, st, comb, p, e = _setup_duel("stealth", 120)
        if stealth: p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e]); assert p.stealthed
        e.hp = e.max_hp = 500; p.cooldowns[2] = 0
        p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
        assert (p.pos - e.pos).length() < 14
        return e.max_hp - e.hp
    assert ambush(True) > 1.4 * ambush(False)
    # Earthquake and Big Bang stun; Time Slow slows all enemies in range only
    app, st, comb, p, e = _setup_duel("rock", 30); p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e]); assert e.frozen
    app, st, comb, p, e = _setup_duel("time", 100); far = _mk(app, pos=(0, 400, 90))
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e, far])
    assert e.speed_factor < 0.5 and far.speed_factor == 1.0
    print("movement/area mechanics ok")


def test_new_mechanics_fields_and_status():
    # Darkness Field: lingering damage + slow inside, nothing outside, cleans itself up
    app, st, comb, p, e = _setup_duel("dark", 80)
    out = _mk(app, pos=(300, 300, 90))
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e, out]); assert len(comb.zones) == 1
    _run(comb, app, [p, e, out], 120)
    assert e.hp < e.max_hp - 10 and "slow" in e.status and out.hp == out.max_hp
    _run(comb, app, [p, e, out], 60 * 5); assert comb.zones == [], "zone expires"
    # Whirlpool / Black Hole drag enemies towards the centre
    app, st, comb, p, e = _setup_duel("water", 80)
    p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e])
    centre = Vec3(comb.zones[0].pos); d0 = (e.pos - centre).length()
    e.pos = centre + Vec3(15, 0, 0); d0 = (e.pos - centre).length()
    _run(comb, app, [p, e], 30); assert (e.pos - centre).length() < d0 - 3
    # Venom Cloud and Toxic Dart poison; poison deals typed damage over time, strongest against Nature
    app, st, comb, p, e = _setup_duel("poison", 60)
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e]); _run(comb, app, [p, e], 60)
    assert "poison" in e.status
    hp1 = e.hp; _run(comb, app, [p, e], 120); assert e.hp < hp1
    def poison_loss(foe):
        app = FakeApp(); comb = CombatSystem(app); f = EnemyBird(app, foe, Vec3(0, 200, 0), "Normal")
        f.apply_status("poison", 3.0, 6.0); b = f.hp
        for _ in range(180): f.tick_status(1 / 60, comb.fx, app)
        return b - f.hp
    assert poison_loss("grove_hawk") > 1.4 * poison_loss("storm_hawk")
    # Confusion Wave: enemies shoot much more wildly
    def mean_miss(confused):
        app, st, comb, p, e = _setup_duel("eagle", 80)
        foe = _mk(app, pos=(0, 80, 90), diff="Hard", hunt=True)
        if confused: foe.apply_status("confuse", 99, 1.0)
        errs = []
        for k in range(40):
            comb.clear(); foe.cooldowns = [0, 9, 9]; foe.heading = 180
            foe._try_fire(p, comb, 80.0)
            for pr in comb.projectiles:
                v = Vec3(pr.vel); v.normalize(); to = p.pos - foe.pos; to.normalize()
                errs.append(math.degrees(math.acos(max(-1, min(1, v.dot(to))))))
        return sum(errs) / max(1, len(errs))
    assert mean_miss(True) > 2.5 * mean_miss(False)
    app, st, comb, p, e = _setup_duel("illusion", 35)          # the wave reaches about 50 units
    p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e]); _run(comb, app, [p, e], 60)
    assert "confuse" in e.status
    print("fields + statuses ok")


def test_new_buffs_and_specials():
    # Shields absorb exactly their pool, then damage gets through
    app, st, comb, p, e = _setup_duel("spinning", 200)
    p.update(1 / 60, inp(pressed=["attack3"]), st, comb, [e]); assert "shield" in p.buffs
    hp0 = p.hp
    assert p.receive_damage(30, "Normal", comb.fx, app) == 0.0 and p.hp == hp0, "fully absorbed"
    p.invuln = 0
    through = p.receive_damage(30, "Normal", comb.fx, app)
    assert abs((hp0 - p.hp) - 5) < 1e-6 and "shield" not in p.buffs, "55-point shield: 25 left, 5 gets through"
    # Rock's Stone Shield and Crystal Armor are bigger
    for bird, pool, key in (("rock", 90, "attack2"), ("crystal", 100, "attack3"), ("light", 70, "attack2")):
        app, st, comb, p, e = _setup_duel(bird, 200)
        p.update(1 / 60, inp(pressed=[key]), st, comb, [e])
        assert p.buffs["shield"][1] == pool, bird
    # Stealth: enemies lose you; attacking reveals you; first strike hits harder
    app, st, comb, p, e = _setup_duel("stealth", 100)
    foe = _mk(app, pos=(0, 100, 90), diff="Hard", hunt=True); foe.state = "chase"
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [foe]); assert p.stealthed
    for _ in range(120): foe.update(1 / 60, p, comb)
    assert foe.state == "patrol" and not comb.projectiles, "enemies lose a stealthed player"
    assert abs(p.dmg_mult - 1.5) < 1e-9
    p.cooldowns[1] = 0; p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [foe])
    assert not p.stealthed and comb.projectiles[0].damage > BIRDS["stealth"].attacks[1].damage * 1.4
    # Decoy: enemies head for the clone, it flies on, and it vanishes when it expires
    app, st, comb, p, e = _setup_duel("illusion", 200)
    foe = _mk(app, pos=(0, 150, 90), diff="Hard", hunt=True); foe.state = "chase"
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [foe])
    assert p.decoy_pos is not None and p.targetable_pos() is p.decoy_pos
    p.decoy_pos = Vec3(400, 150, 90); p.decoy_vel = Vec3(0, 0, 0)
    foe.heading = 180
    for _ in range(60): foe.update(1 / 60, p, comb)
    assert foe.heading % 360 > 200 or foe.heading % 360 < 160 or foe.pos.x > 5, "the enemy chases the decoy, not the player"
    for _ in range(60 * 7): p.update(1 / 60, inp(), st, comb, [])
    assert p.decoy_pos is None and "decoy" not in p.buffs
    # Regeneration, Healing Pulse, Life Drain
    app, st, comb, p, e = _setup_duel("healing", 200)
    p.hp = 30; p.update(1 / 60, inp(pressed=["attack2"]), st, comb, [e])
    for _ in range(60 * 9): p.update(1 / 60, inp(), st, comb, [e])
    assert 80 < p.hp <= 100, p.hp
    app, st, comb, p, e = _setup_duel("healing", 20); p.hp = 40
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e]); assert p.hp >= 66 and e.hp < e.max_hp
    app, st, comb, p, e = _setup_duel("dark", 50); p.hp = 50
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e]); assert "lifesteal" in p.buffs
    p.update(1 / 60, inp(pressed=["attack1"]), st, comb, [e]); _run(comb, app, [p, e], 60)
    dealt = e.max_hp - e.hp; assert dealt > 0 and abs(p.hp - (50 + 0.35 * dealt)) < 1.0, (p.hp, dealt)
    # Haste: faster top speed and sharper turns, restored afterwards
    def top_speed(bird, haste):
        app, st, comb, p, e = _setup_duel(bird, 400); p.reset(Vec3(0, 0, 200), 0)
        if haste: p.update(1 / 60, inp(pressed=["special"]), st, comb, [])
        for _ in range(300): p.update(1 / 60, inp(["forward"]), st, comb, [])
        return p.speed, p
    base, _ = top_speed("spinning", False); fast, pp = top_speed("spinning", True)
    assert fast > base * 1.1
    for _ in range(60 * 6): pp.update(1 / 60, inp(), pp.app.settings if hasattr(pp.app, "settings") else st, CombatSystem(pp.app), [])
    assert "haste" not in pp.buffs and pp.fd is pp.d
    # Overdrive: cooldowns recover twice as fast; Evade: untouchable and dodge reset; Divine: armor + regen
    app, st, comb, p, e = _setup_duel("lightning", 400)
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e]); p.cooldowns[0] = 10.0
    for _ in range(60): p.update(1 / 60, inp(), st, comb, [e])
    assert 7.9 < p.cooldowns[0] < 8.1, p.cooldowns[0]
    app, st, comb, p, e = _setup_duel("stealth", 400); p.dodge_cd = 2.0
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e]); assert p.invuln >= 1.1 and p.dodge_cd == 0
    app, st, comb, p, e = _setup_duel("garuda", 400); p.hp = 100
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e])
    assert p.buffs["armor"][1] == 0.6 and "heal" in p.buffs
    # Rewind: back to where you were with the health you had
    app, st, comb, p, e = _setup_duel("time", 400)
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e]); assert p.special_cd == 0, "nothing to rewind yet: free"
    for _ in range(60 * 4): p.update(1 / 60, inp(["forward"]), st, comb, [e])
    old_pos = Vec3(p.history[0][0]); old_hp = p.history[0][3]
    p.hp = 20; moved = Vec3(p.pos)
    p.update(1 / 60, inp(pressed=["special"]), st, comb, [e])
    assert (p.pos - old_pos).length() < 12 and p.hp >= old_hp - 1 and (p.pos - moved).length() > 50
    print("buffs + specials ok")


def test_every_bird_plays_and_fights():
    from mythicalbird.birds import playable_ids
    random.seed(2026)                                  # the AI rolls dice: keep the test reproducible
    for bid in playable_ids():
        # as the player: every ability, dodge and special pressed repeatedly, with enemies of several kinds around
        app = FakeApp(); st = app.settings; comb = CombatSystem(app)
        p = PlayerBird(app, bid); p.reset(Vec3(0, 0, 90), 0)
        foes = [_mk(app, k, pos=pos) for k, pos in (("storm_hawk", (0, 60, 90)), ("ember_hawk", (40, 90, 100)),
                                                    ("grove_hawk", (-50, 120, 80)))]
        for i in range(600):
            keys = ["forward"] if i % 7 else ["forward", "ascend"]
            pressed = [a for a, every in (("attack1", 9), ("attack2", 31), ("attack3", 47), ("special", 53), ("defend", 71)) if i % every == 0]
            p.stamina = max(p.stamina, 60)
            p.update(1 / 60, inp(keys, pressed), st, comb, foes)
            for f in foes: f.update(1 / 60, p, comb)
            comb.update(1 / 60, [p] + foes, app.world)
            if p.dead: p.reset(Vec3(0, 0, 90), 0)
        assert any(f.hp < f.max_hp for f in foes) or any(c > 0 for c in p.cooldowns) or p.special_cd > 0, bid
        # as an enemy: AI runs and uses its kit without errors; always at least fires something
        app = FakeApp(); comb = CombatSystem(app)
        p = PlayerBird(app, "eagle"); p.reset(Vec3(0, 0, 90), 0)
        foe = EnemyBird(app, bid, Vec3(0, 200, 0), "Hard", always_hunt=True)
        foe.pos = Vec3(0, 55, 90); foe.heading = 180
        fired = 0
        for i in range(900):
            foe.update(1 / 60, p, comb); comb.update(1 / 60, [p, foe], app.world)
            fired += len(comb.projectiles) + (1 if foe.charge else 0)
            p.update(1 / 60, inp(["brake"]), app.settings, comb, [foe])      # a target that does not outrun the AI
            if p.dead: p.reset(Vec3(0, 0, 90), 0)
        assert fired > 0, f"{bid} as an AI opponent never attacked"
    print("every one of the", len(playable_ids()), "birds plays and fights (as player and as AI)")


def test_controls_pointer_and_editions():
    import json, importlib, tempfile
    from mythicalbird import config
    k = config.DEFAULT_KEYS
    assert (k["ascend"], k["descend"], k["forward"]) == ("w", "s", "lshift"), "W climbs, S dives, Shift accelerates"
    assert len(set(k.values())) == len(k), "no two actions share a key"
    assert k["brake"] == "space" and k["boost"] == "lcontrol" and k["left"] == "a" and k["right"] == "d"
    # settings saved by an older version keep their other values but get the new key layout
    os.environ["MYTHICALBIRD_HOME"] = tempfile.mkdtemp()
    path = config.data_dir() / "settings.json"
    old_keys = dict(k, forward="w", brake="s", ascend="space", descend="lcontrol", boost="lshift")
    path.write_text(json.dumps({"values": {"fullscreen": True, "master": 0.3}, "keys": old_keys}))
    s = config.Settings.load()
    assert s["fullscreen"] is True and s["master"] == 0.3 and s.keys["ascend"] == "w" and s.keys["forward"] == "lshift"
    s.keys["attack1"] = "z"; s.save()
    again = config.Settings.load(); assert again.keys["attack1"] == "z", "custom bindings made with the new layout persist"
    # flying with the new keys: Shift speeds up, W climbs, S dives (through the key map used by the game)
    app = FakeApp(); comb = CombatSystem(app)
    def fly(*actions):
        p = PlayerBird(app, "eagle"); p.reset(Vec3(0, 0, 200), 0)
        for _ in range(180): p.update(1 / 60, inp(list(actions)), app.settings, comb, [])
        return p
    base, fast = fly(), fly("forward"); up, down = fly("ascend"), fly("descend")
    assert fast.speed > base.speed * 1.2 and up.pos.z > 200 > down.pos.z
    # shooting pointer: where the next shot goes
    app, st, comb, p, e = _setup_duel("eagle", 200); e.pos = Vec3(0, 400, 90)
    pt, on = p.aim_point([e], 100.0)
    assert not on and abs(pt.y - p.pos.y - 100.0) < 1.0 and abs(pt.x) < 1.0, "straight ahead when nothing is near"
    e.pos = Vec3(8, 120, 92); pt, on = p.aim_point([e], 100.0)
    assert on and (pt - p.pos).length() > 99 and pt.x > 0.5, "snaps toward a target in the aim cone"
    p.lock = e; pt2, on2 = p.aim_point([e]); assert on2
    # editions: the unlocked edition opens everything, once, and never shares saves with the normal one
    from mythicalbird import savegame
    assert config.EDITION == "normal" and SaveGame(1).data["coins"] == 0 and SaveGame(1).data["unlocked_birds"] == ["eagle"]
    config.EDITION = "unlocked"
    try:
        for n in (1, 2, 3): SaveGame.delete(n)
        d = SaveGame(1).data
        from mythicalbird.birds import playable_ids
        assert d["coins"] == 100_000_000 == config.UNLOCKED_COINS
        assert set(d["unlocked_birds"]) == set(playable_ids()) and len(d["unlocked_birds"]) == 21
        assert set(d["visited_regions"]) == set(R.REGION_ORDER)
        for kind, items in CO.CATALOG.items(): assert all(CO.owns(d, kind, i["id"]) for i in [x for x in items])
        assert d["edition_granted"] is True
        s1 = SaveGame(1); s1.data["coins"] = 5_000; assert s1.save()
        assert SaveGame.load(1).data["coins"] == 5_000, "the 100,000,000 grant happens once, spending sticks"
        savegame_old = SaveGame(2); savegame_old.data["unlocked_birds"] = ["eagle"]; savegame_old.data["coins"] = 7
        savegame_old.data["edition_granted"] = False; savegame_old.save()
        loaded = SaveGame.load(2).data
        assert loaded["coins"] == 100_000_000 and len(loaded["unlocked_birds"]) == 21, "older saves are upgraded on load"
        assert config.unlocked() and "_Unlocked" in str(Path_name(config))
    finally:
        config.EDITION = "normal"
    assert not config.unlocked() and SaveGame(3).data["coins"] == 0
    for n in (1, 2, 3): SaveGame.delete(n)
    os.environ["MYTHICALBIRD_EDITION"] = "unlocked"
    try: assert config._read_edition() == "unlocked"
    finally: del os.environ["MYTHICALBIRD_EDITION"]
    assert config._read_edition() in ("normal", "unlocked")
    print("controls, pointer and editions ok")


def Path_name(config):
    """The data folder name the current edition would use (ignoring the test override)."""
    home = os.environ.pop("MYTHICALBIRD_HOME", None)
    try:
        return config.data_dir()
    finally:
        if home is not None: os.environ["MYTHICALBIRD_HOME"] = home


def test_release_support():
    import re, time, io, contextlib, json, tempfile
    from mythicalbird import release, config
    assert re.fullmatch(r"\d+\.\d+\.\d+(-[a-z0-9.]+)?", release.VERSION)
    a = release.parse_args(["--safe-mode", "--windowed", "--reset-settings", "--version", "--help", "--wat"])
    assert a == {"version": True, "help": True, "safe": True, "windowed": True, "reset": True, "unknown": ["--wat"]}
    assert release.parse_args([])["unknown"] == [] and not release.parse_args([])["safe"]
    # safe mode: conservative everything, and it is applied on top of whatever the player had
    os.environ["MYTHICALBIRD_HOME"] = tempfile.mkdtemp()
    s = config.Settings.load(); s.values.update(fullscreen=True, shadows="High", effects="High", msaa=8, render_distance=3500)
    release.apply_safe_mode(s)
    assert (s["fullscreen"], s["shadows"], s["effects"], s["msaa"], s["fps_limit"]) == (False, "Off", "Low", 0, 60)
    assert s["render_distance"] <= 1200 and list(s["resolution"]) == [1280, 720] and s["master"] == config.DEFAULT_SETTINGS["master"]
    # crash reports: contain the traceback, version, edition and settings; only the newest five are kept
    paths = []
    for i in range(8):
        try: raise ValueError(f"boom {i}")
        except ValueError: paths.append(release.write_crash_log(settings=s))
    text = paths[-1].read_text()
    assert "boom 7" in text and "Traceback" in text and release.VERSION in text and "Edition" in text and "Settings:" in text
    kept = sorted(release.log_dir().glob("crash_*.txt")); assert len(kept) == release.KEEP_CRASH_LOGS and paths[-1] in kept
    release.log("hello log"); assert "hello log" in (release.log_dir() / "game.log").read_text()
    # graphics diagnostics speak plainly about the usual driver problems and stay quiet for healthy ones
    assert any("GDI Generic" in w for w in release.diagnose_gpu("GDI Generic", "1.1.0"))
    assert any("software renderer" in w for w in release.diagnose_gpu("llvmpipe (LLVM 15.0)", "4.5 Mesa"))
    assert any("old" in w for w in release.diagnose_gpu("Some GPU", "1.4 vendor"))
    assert release.diagnose_gpu("NVIDIA GeForce RTX 3060/PCIe/SSE2", "4.6.0 NVIDIA 552.22") == []
    assert release.diagnose_gpu("Intel(R) UHD Graphics", "4.6.0 - Build 31.0") == [] and release.diagnose_gpu("", "") == []
    shown = []
    marker = release.gpu_warning_marker(); marker.unlink(missing_ok=True)
    assert release.maybe_warn_gpu("GDI Generic", "1.1", show=lambda t, m: shown.append(m)) is True and len(shown) == 1
    assert release.maybe_warn_gpu("GDI Generic", "1.1", show=lambda t, m: shown.append(m)) is False, "shown only once"
    assert release.maybe_warn_gpu("NVIDIA", "4.6", show=lambda t, m: shown.append(m)) is False and len(shown) == 1
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf): release.show_error_box("t", "message body")
    assert "message body" in buf.getvalue() or sys.platform.startswith("win")
    # the edition can come from edition.txt next to a packaged exe
    folder = Path(tempfile.mkdtemp()); (folder / "edition.txt").write_text("unlocked\n")
    saved_env = os.environ.pop("MYTHICALBIRD_EDITION", None)
    sys.frozen, real_exe = True, sys.executable
    sys.executable = str(folder / "MythicalBird.exe")
    try: assert config._read_edition() == "unlocked"
    finally:
        del sys.frozen; sys.executable = real_exe
        if saved_env: os.environ["MYTHICALBIRD_EDITION"] = saved_env
    marker = Path(config.__file__).resolve().parent.parent / "edition.txt"        # present only in the Unlocked folder
    assert config._read_edition() == (marker.read_text().strip().lower() if marker.exists() else "normal")
    print("release support ok")


class Rec:
    """Records every joint command so tests can assert on actual angles."""
    def __init__(self): self.v = {}
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        def call(*a): self.v[name] = a if len(a) != 1 else a[0]
        return call
    def get(self, name, default=0.0): return self.v.get(name, default)


def _rig(style="eagle", fingers=6):
    """A real BirdModel whose joints are replaced by recorders."""
    from mythicalbird.models import BirdModel
    m = BirdModel(BIRDS["eagle"].palette, 1.0, 1.0, style=style, fingers=fingers)
    m.pivots, m.elbows = [Rec(), Rec()], [Rec(), Rec()]
    m.finger_joints = [[(Rec(), i / (fingers - 1)) for i in range(fingers)] for _ in range(2)]
    m.tail, m.legs, m.model = Rec(), [Rec(), Rec()], Rec()
    m.head_pivot = Rec()
    return m


def _anim(m, st, seconds, phase0=0.0, rate=11.0):
    from mythicalbird.models import AnimState
    frames = int(seconds * 60); ph = phase0; log = []
    for _ in range(frames):
        ph += rate / 60.0
        m.update_anim(1 / 60, ph, st)
        log.append((m.pivots[0].get("setR"), m.pivots[1].get("setR")))
    return log


def test_fluid_animation():
    from mythicalbird.models import (AnimState, BirdModel, flap_wave, smooth_damp, spring_step)
    # the wingbeat: bounded, periodic, and asymmetric (power downstroke faster than the recovery upstroke)
    ph = [i * 2 * math.pi / 3600 for i in range(3600)]
    w = [flap_wave(p) for p in ph]
    assert max(w) <= 1.0001 and min(w) >= -1.0001 and abs(flap_wave(0.7) - flap_wave(0.7 + 2 * math.pi)) < 1e-9
    down = sum(1 for a, b in zip(w, w[1:]) if b < a) / 3599.0
    assert 0.3 < down < 0.46, f"downstroke should take a minority of the cycle ({down:.2f})"
    # springs: critically-damped smoothing never overshoots; the under-damped spring does (lively), then settles
    x, v, peak = 0.0, 0.0, 0.0
    for _ in range(300): x, v = smooth_damp(x, 10.0, v, 9.0, 1 / 60); peak = max(peak, x)
    assert peak <= 10.0001 and abs(x - 10) < 0.01
    x, v, peak = 0.0, 0.0, 0.0
    for _ in range(300): x, v = spring_step(x, v, 10.0, 90.0, 8.5, 1 / 60); peak = max(peak, x)
    assert peak > 10.2 and abs(x - 10) < 0.05, "tail/head springs overshoot a little and settle"
    # every species gets a head joint and individual feathers; background flocks keep the cheap single mesh
    for i in __import__("mythicalbird.birds", fromlist=["x"]).playable_ids():
        b = BIRDS[i]
        m = BirdModel(b.palette, b.wingspan, b.size, style=b.style)
        assert m.head_pivot is not None and all(len(r) >= 4 for r in m.finger_joints), i
    simple = BirdModel(BIRDS["eagle"].palette, 0.8, 0.3, fingers=4, simple=True)
    assert simple.head_pivot is None and all(r == [] for r in simple.finger_joints)
    # transitions are smooth: switching from gliding to hard flapping never makes a wing jump
    m = _rig(); _anim(m, AnimState(flap=0.0), 1.0)
    log = _anim(m, AnimState(flap=1.0), 2.4, phase0=3.0)
    m2 = _rig(); _anim(m2, AnimState(flap=0.0), 1.0)
    m2.update_anim(1 / 60, 3.0, AnimState(flap=1.0)); first = m2.a["amp"]
    _anim(m2, AnimState(flap=1.0), 1.2); settled = m2.a["amp"]
    assert first < 14 and settled > 50, f"stroke amplitude eases in (frame 1: {first:.1f}, after 1.2 s: {settled:.1f})"
    cyc = [max(a[0] for a in log[i:i + 34]) - min(a[0] for a in log[i:i + 34]) for i in (0, 34, 68, 102)]   # per wingbeat
    assert cyc[0] < cyc[1] and cyc[0] < 0.85 * cyc[3] and abs(cyc[3] - cyc[2]) < 10, f"swing builds up then holds: {cyc}"
    swing = max(a[0] for a in log[60:]) - min(a[0] for a in log[60:])
    glide = _anim(_rig(), AnimState(flap=0.0), 1.5); gswing = max(a[0] for a in glide[30:]) - min(a[0] for a in glide[30:])
    assert swing > 60 and gswing < 12, (swing, gswing)
    # banking: a right turn drops the right wing and lifts the left; left turn mirrors it
    for turn, right_lower in ((1.0, True), (-1.0, False)):
        m = _rig(); _anim(m, AnimState(flap=0.0, turn=turn), 1.5)
        right_up, left_up = -m.pivots[0].get("setR"), m.pivots[1].get("setR")        # + = wing raised
        assert (right_up < left_up) == right_lower, (turn, right_up, left_up)
    # feathers fan open when gliding and close when diving or boosting
    def spread(st):
        m = _rig(); _anim(m, st, 1.5); return abs(m.finger_joints[0][-1][0].get("setH"))
    assert spread(AnimState(flap=0.0)) > spread(AnimState(flap=0.0, dive=1.0)) + 5
    assert spread(AnimState(flap=0.0)) > spread(AnimState(flap=0.0, boost=1.0)) + 5
    assert spread(AnimState(flap=0.0, flare=1.0)) > spread(AnimState(flap=0.0)) + 2, "landing flare spreads wide"
    # tail swings out of the turn and settles; head stays level with the horizon and looks into the turn
    m = _rig(); _anim(m, AnimState(flap=0.2, turn=1.0, roll=35.0), 2.0)
    assert m.tail.get("setHpr")[0] < -8 and m.tail.get("setHpr")[2] > 5
    assert abs(m.head_pivot.get("setHpr")[2] - (-35.0 * 0.6)) < 2.0 and m.head_pivot.get("setHpr")[0] < -10
    # legs tuck in flight and drop for landing; crouch bends them for takeoff
    m = _rig(); _anim(m, AnimState(leg_down=0.0), 0.3); tucked = m.legs[0].get("setP")
    _anim(m, AnimState(leg_down=1.0), 0.3); down_ = m.legs[0].get("setP"); _anim(m, AnimState(leg_down=1.0, crouch=1.0), 0.8)
    assert tucked < -60 and down_ > 0 and m.legs[0].get("setP") > down_ + 15
    # perched: wings droop, the bird breathes and glances around
    m = _rig(); heads, scales = set(), []
    for _ in range(60 * 12):
        m.update_anim(1 / 60, 0.0, AnimState(landed=1.0))
        heads.add(round(m.head_pivot.get("setHpr")[0] / 5)); scales.append(m.model.get("setScale")[2])
    assert m.pivots[1].get("setR") < -30, "wings drooped"
    assert max(scales) - min(scales) > 0.015, "breathing"
    assert len(heads) >= 4 and all(abs(h * 5) < 60 for h in heads), "looks around within a natural range"
    # the wingbeat moves the body: it rises on the downstroke
    m = _rig(); zs = []
    for k in range(60):
        m.update_anim(1 / 60, k / 60 * 11.0, AnimState(flap=1.0)); zs.append(m.model.get("setZ"))
    assert max(zs) - min(zs) > 0.04
    # old call style still works for flocks and previews
    BirdModel(BIRDS["fire"].palette, 1, 1, style="phoenix").animate(1.0, 30, glide_bias=8)
    print("fluid animation ok")


def test_graphics_effects():
    import sys, types
    from mythicalbird import vfx, terrain, postfx
    from mythicalbird.postfx import PostFx
    # shadows grow and fade with altitude and vanish when very high
    s0, a0 = vfx.shadow_params(0, 2.4); s1, a1 = vfx.shadow_params(100, 2.4)
    assert s1 > s0 and a1 < a0 and a0 <= 0.55 and vfx.shadow_params(300, 2.4) == (0.0, 0.0) and vfx.shadow_params(-9, 2.4) == (0.0, 0.0)
    app = FakeApp()
    sh = vfx.BlobShadow(app, 2.4); sh.node = Rec()
    zlow = app.world.floor(0, 0) + 5
    sh.update(Vec3(0, 0, zlow), app.world); low = dict(sh.node.v)
    assert abs(low["setPos"][2] - (app.world.surface(0, 0, zlow) + 0.25)) < 0.01, "the shadow sits on the ground"
    sh.update(Vec3(0, 0, app.world.floor(0, 0) + 150), app.world)
    assert sh.node.get("setScale")[0] > low["setScale"][0] and sh.node.get("setColorScale")[3] < low["setColorScale"][3]
    sh.node.v.clear(); sh.update(Vec3(0, 0, 900), app.world); assert "hide" in sh.node.v and "show" not in sh.node.v
    # ribbon and speed-line strength
    assert vfx.ribbon_intensity(30, 30, 60, False) == 0 and vfx.ribbon_intensity(60, 30, 60, False) == 1
    assert vfx.ribbon_intensity(35, 30, 60, True) > vfx.ribbon_intensity(35, 30, 60, False)
    assert vfx.streak_strength(40, 60, False) == 0 and abs(vfx.streak_strength(60, 60, False) - 0.4) < 1e-9 and vfx.streak_strength(78, 60, False) == 1 and vfx.streak_strength(50, 60, True) > vfx.streak_strength(50, 60, False)
    # ribbon geometry: two vertices per point, fading and tapering along the trail, draining when switched off
    class W:
        def __init__(self, *_): self.rows = []
        def addData3(self, p): self.rows.append(("v", Vec3(p)))
        def addData4(self, r, g, b, a): self.rows.append(("c", a))
    writers = []
    real_writer = vfx.GeomVertexWriter
    vfx.GeomVertexWriter = lambda vd, col: writers.append(W()) or writers[-1]
    try:
        rb = vfx.Ribbon(app); rb.node = Rec()
        for k in range(40): rb.update(Vec3(k * 3.0, 0, 50), 1.0, (1, 1, 1, 1), Vec3(0, -30, 60))
        alphas = [r[1] for r in writers[-1].rows if r[0] == "c"] if False else None
        verts = [r[1] for r in writers[-2].rows]; cols = [r[1] for r in writers[-1].rows]
        assert len(verts) == 2 * rb.N and len(cols) == 2 * rb.N
        assert cols[0] > cols[2 * (rb.N // 2)] > cols[-1] and cols[0] > 0.3, "newest part brightest, tail fades"
        w_new = (verts[0] - verts[1]).length(); w_old = (verts[2 * (rb.N - 2)] - verts[2 * (rb.N - 2) + 1]).length()
        assert w_new > w_old > 0, "tapers"
        assert rb.node.get("show", None) is not None
        for k in range(30): rb.update(Vec3(0, 0, 0), 0.0, (1, 1, 1, 1), Vec3(0, -30, 60))
        assert rb.pts == [] and "hide" in rb.node.v, "drains and hides when intensity is zero"
    finally:
        vfx.GeomVertexWriter = real_writer
    # speed lines: the number of visible streaks follows the strength
    app.camera = MagicMock()                                  # the real camera node is parent of the streaks
    sl = vfx.SpeedLines(app)
    for L in sl.lines: L["n"] = Rec()
    sl.update(1 / 60, 0.5, 60); shown = sum(1 for L in sl.lines if "show" in L["n"].v)
    assert shown == int(sl.N * 0.5)
    for L in sl.lines: L["n"].v.clear()
    sl.update(1 / 60, 0.0, 60); assert not any("show" in L["n"].v for L in sl.lines)
    # baked ambient occlusion: hollows darker, crests lighter, flat ground untouched, always bounded
    flat = [[10.0] * 20 for _ in range(20)]
    assert abs(terrain.ambient_occlusion(flat, 10, 10, 19) - 1.0) < 1e-9
    hollow = [row[:] for row in flat]; hollow[10][10] = -15.0
    crest = [row[:] for row in flat]; crest[10][10] = 40.0
    ao_h, ao_c = terrain.ambient_occlusion(hollow, 10, 10, 19), terrain.ambient_occlusion(crest, 10, 10, 19)
    assert 0.62 <= ao_h < 0.8 and 1.0 < ao_c <= 1.07
    g = T.TerrainGrid()
    vals = [terrain.ambient_occlusion(g.h, i, j, T.CELLS) for i in range(0, T.CELLS, 4) for j in range(0, T.CELLS, 4)]
    assert min(vals) >= 0.62 and max(vals) <= 1.07 and min(vals) < 0.95 < 1.0 < max(vals) + 1e-9, "real terrain has both"
    # post-processing falls back to Off instead of failing
    calls = []
    class FakeFilters:
        mode = "ok"
        def __init__(self, win, cam): calls.append("init"); assert (win, cam) == ("WIN", "CAM"), "uses the game window and camera"
        def setBloom(self, **k): calls.append("bloom"); return False if FakeFilters.mode == "nobloom" else True
        def setAmbientOcclusion(self, **k): calls.append("ao"); return False if FakeFilters.mode == "noao" else True
        def cleanup(self): calls.append("cleanup")
    mod = types.ModuleType("direct.filter.CommonFilters"); mod.CommonFilters = FakeFilters
    sys.modules["direct.filter"] = types.ModuleType("direct.filter"); sys.modules["direct.filter.CommonFilters"] = mod
    app.win, app.cam = "WIN", "CAM"
    logs = []
    fx = PostFx(app, log=logs.append)
    assert fx.set_level("Off") and fx.level == "Off" and calls == []
    assert fx.set_level("Bloom") and fx.level == "Bloom" and calls == ["init", "bloom"]
    assert fx.set_level("Bloom + AO") and fx.level == "Bloom + AO" and calls[-3:] == ["init", "bloom", "ao"] and "cleanup" in calls
    assert fx.set_level("Off") and fx.filters is None and calls[-1] == "cleanup"
    FakeFilters.mode = "noao"
    assert fx.set_level("Bloom + AO") is False and fx.level == "Off" and fx.filters is None and fx.last_error and logs
    FakeFilters.mode = "nobloom"; logs.clear()
    assert fx.set_level("Bloom") is False and fx.level == "Off"
    del sys.modules["direct.filter.CommonFilters"]
    assert PostFx(app, log=lambda *_: None).set_level("Bloom") is False, "missing module is not fatal"
    assert fx.set_level("Nonsense") and fx.level == "Off"
    FakeFilters.mode = "ok"; fx = PostFx(app, log=lambda *_: None); sys.modules["direct.filter.CommonFilters"] = mod
    assert fx.toggle("Bloom + AO") == "Bloom + AO" and fx.toggle("Bloom + AO") == "Off" and fx.toggle("Off") == "Bloom"
    # the app turns the setting off (and tells the player) when the GPU cannot do it
    fake = MagicMock(); fake.settings = {"post_fx": "Bloom"}; FakeFilters.mode = "nobloom"
    fake.postfx = PostFx(app, log=lambda *_: None)
    MythicalBirdApp.apply_postfx(fake); assert fake.settings["post_fx"] == "Off" and fake.hud.notify.called
    # safe mode and defaults keep it off
    from mythicalbird import config, release
    assert config.DEFAULT_SETTINGS["post_fx"] == "Off" and release.SAFE_MODE["post_fx"] == "Off"
    assert postfx.LEVELS == ["Off", "Bloom", "Bloom + AO"]
    print("graphics effects ok")


def test_camera_and_night_sky():
    from mythicalbird.controls import CameraRig
    class Lens:
        def setFov(self, f): self.fov = f
    class Cam(Rec):
        def __init__(self): super().__init__(); self.p = Vec3(0, 0, 0)
        def setPos(self, *a): self.p = Vec3(*a) if len(a) == 3 else Vec3(a[0]); self.v["setPos"] = a
    app = FakeApp(); app.camera, app.camLens = Cam(), Lens()
    rig = CameraRig(app); p = PlayerBird(app, "eagle"); p.reset(Vec3(0, 0, 150), 0)
    rig.snap(p)
    settings = {"cam_sens": 1.0, "invert_cam": False}
    def run(roll, speed, boost, pitch, frames=240):
        p.roll, p.speed, p.boost_a, p.pitch = roll, speed, boost, pitch
        for _ in range(frames): rig.update(1 / 60, p, (0, 0), settings)
        return app.camera.get("setR"), app.camLens.fov
    r0, f0 = run(0, 30, 0, 0)
    r1, f1 = run(40, 30, 0, 0)
    assert abs(r0) < 0.5 and 8 < r1 <= 14.0, "the horizon tilts with the bank, within limits"
    r2, f2 = run(0, 85, 1.0, 0)
    assert f2 > f0 + 8, "the view widens with speed and boost"
    r3, f3 = run(0, 30, 0, -50)
    assert f3 > f0 + 2, "and kicks out in a steep dive"
    run(0, 30, 0, 0, frames=1)
    # hit shake only when hit
    p.hit_kick = 1.0; sx = set()
    for _ in range(10): rig.update(1 / 60, p, (0, 0), settings); sx.add(round(app.camera.p.x, 2))
    assert len(sx) > 3
    # night sky: stars and moon appear after dusk and are gone by day (on a real World with recording nodes)
    from mythicalbird.world import World
    from tests.fake_panda import MagicMock as QuietMock
    w = World(QuietMock())                                    # a full world on a stand-in engine
    w.stars, w.sun = Rec(), Rec()
    wts = R.weights(0, 0)
    w.update_atmosphere(wts, 0.5);  day = (dict(w.stars.v), dict(w.sun.v))
    assert "hide" in day[0] and "show" not in day[0] and "clearColor" in day[1]
    w.stars, w.sun = Rec(), Rec()
    w.update_atmosphere(wts, 0.0);  night = (dict(w.stars.v), dict(w.sun.v))
    assert "show" in night[0] and night[0]["setColorScale"][3] > 0.5, "stars out at midnight"
    assert night[1]["setColor"][2] > 0.95 and night[1]["setScale"] < 4, "the sun disc becomes a smaller, pale moon"
    print("camera + night sky ok")


if __name__ == "__main__":
    test_flight(); test_combat_and_enemy_ai(); test_misc()
    test_species_flight_differs(); test_fire_bird(); test_ice_bird(); test_selection_and_unlock()
    test_specials_and_dodge_tuning(); test_elemental_matchups_in_play()
    test_enemy_special_attacks(); test_arena_and_duel_rules()
    test_regions_and_terrain(); test_wind_kingdom_features()
    test_territories_and_bosses(); test_travel_save_audio_weather()
    test_day_night(); test_race_rules(); test_ai_racers_finish()
    test_survival_rules(); test_exploration_content(); test_mode_flows_with_fake_game()
    test_cosmetics(); test_achievements(); test_save_slots_and_stats(); test_cosmetics_in_game_and_app()
    test_perf_monitor_and_layout(); test_polish_settings_and_audio()
    test_full_roster_data(); test_new_mechanics_projectiles(); test_new_mechanics_movement_and_area()
    test_new_mechanics_fields_and_status(); test_new_buffs_and_specials(); test_every_bird_plays_and_fights()
    test_controls_pointer_and_editions(); test_release_support()
    test_fluid_animation(); test_graphics_effects(); test_camera_and_night_sky()
    print("ALL TESTS PASSED")
