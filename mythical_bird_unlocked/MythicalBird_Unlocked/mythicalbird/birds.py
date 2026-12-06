"""Data-driven bird definitions. New birds = new entries, no engine changes."""
from dataclasses import dataclass, field, replace
from typing import List, Dict, Tuple

Color = Tuple[float, float, float, float]


def rgb(r, g, b, a=1.0):
    return (r, g, b, a)


@dataclass
class Attack:
    name: str
    kind: str            # "shot" | "burst" | "storm"
    cooldown: float
    energy: float
    damage: float
    description: str = ""
    element: str = ""            # "" = the bird's own element
    effect: str = ""             # "" | "burn" | "slow" | "freeze"
    effect_time: float = 0.0
    effect_power: float = 0.0    # burn: damage per second; slow: speed multiplier lost (0..1)
    color: Color = (1.0, 0.85, 0.45, 1.0)
    shape: str = "feather"       # projectile mesh: feather | orb | shard
    radius: float = 0.0          # area size (nova/strike/field), dash distance, projectile size (shot/tornado)
    speed: float = 0.0           # projectile speed override (0 = the kind's default)
    count: int = 0               # projectiles in a burst/storm, links in a chain, meteors in a strike
    heal: float = 0.0            # HP restored to the caster when the attack is used
    blast: float = 0.0           # radius of the impact blast at the end of a dash / teleport
    buff: str = ""               # for kind "buff": shield | stealth | decoy | regen | lifesteal | haste | overdrive
    pierce: bool = False         # projectile passes through targets
    life: float = 0.0            # lifetime in seconds (projectiles, tornado, fields)
    pull: float = 0.0            # fields: speed at which enemies are dragged to the centre
    seek: bool = False           # dash/teleport: head for the target instead of straight ahead
    spread: float = 0.0          # strike: how far meteors scatter around the centre


@dataclass
class Special:
    """The E-key ability. kind: focus | heal | armor | haste | overdrive | stealth | evade | lifesteal |
    divine | shield | rewind. `power` meaning depends on the kind (damage multiplier, HP, damage taken, ...)."""
    name: str
    kind: str
    cooldown: float
    energy: float
    duration: float
    power: float
    description: str = ""


ELEMENT_COLORS = {
    "Normal": (1.0, 0.85, 0.45, 1), "Fire": (1.0, 0.5, 0.12, 1), "Ice": (0.6, 0.9, 1.0, 1),
    "Nature": (0.45, 0.9, 0.3, 1), "Wind": (0.8, 1.0, 0.95, 1), "Water": (0.3, 0.6, 1.0, 1),
    "Lightning": (1.0, 0.95, 0.3, 1), "Light": (1.0, 0.95, 0.7, 1), "Dark": (0.55, 0.3, 0.8, 1),
    "Rock": (0.7, 0.6, 0.45, 1), "Poison": (0.6, 0.9, 0.2, 1), "Crystal": (0.7, 0.9, 1.0, 1),
    "Sound": (0.9, 0.8, 1.0, 1), "Time": (0.9, 0.8, 0.5, 1), "Space": (0.5, 0.5, 1.0, 1),
    "Cosmic": (1.0, 0.6, 1.0, 1),
}


@dataclass
class BirdDef:
    id: str
    name: str
    element: str
    description: str
    max_health: float = 100.0
    max_stamina: float = 100.0
    # flight model (units: world units / second, degrees / second)
    stall_speed: float = 14.0
    glide_speed: float = 26.0
    max_speed: float = 46.0
    accel: float = 22.0
    turn_rate: float = 105.0
    climb_angle: float = 28.0
    flap_rate: float = 1.9         # flaps per second at full effort
    wingspan: float = 1.0
    size: float = 1.0
    palette: Dict[str, Color] = field(default_factory=dict)
    attacks: List[Attack] = field(default_factory=list)
    implemented: bool = False
    unlock_cost: int = 0
    style: str = "eagle"           # model silhouette: eagle | phoenix | owl
    trail: Color = ()              # flight trail colour (empty = none)
    quiet: bool = False            # owls: softer flapping sound
    tier: str = "core"             # collection page: core | legendary
    tagline: str = ""
    enemy_only: bool = False       # appears as an opponent, not in the collection
    special: Special = None        # E ability
    dodge_cost: float = 15.0       # Q ability (every bird has a dodge; species tune it)
    dodge_time: float = 0.35
    dodge_invuln: float = 0.45
    dodge_cd: float = 2.0
    boss: bool = False             # Wardens: always use specials, big reward
    reward_mult: float = 1.0


EAGLE_PALETTE = {
    "body": rgb(0.30, 0.19, 0.11), "belly": rgb(0.45, 0.31, 0.19),
    "head": rgb(0.96, 0.96, 0.93), "wing": rgb(0.27, 0.17, 0.10),
    "wing_edge": rgb(0.52, 0.38, 0.22), "wingtip": rgb(0.10, 0.07, 0.05),
    "tail": rgb(0.97, 0.97, 0.95), "beak": rgb(0.98, 0.78, 0.15),
    "eye": rgb(0.04, 0.03, 0.02), "leg": rgb(0.95, 0.75, 0.15),
}

HAWK_PALETTE = {
    "body": rgb(0.20, 0.22, 0.30), "belly": rgb(0.75, 0.55, 0.45),
    "head": rgb(0.30, 0.15, 0.15), "wing": rgb(0.17, 0.19, 0.27),
    "wing_edge": rgb(0.62, 0.22, 0.18), "wingtip": rgb(0.07, 0.07, 0.10),
    "tail": rgb(0.72, 0.24, 0.16), "beak": rgb(0.15, 0.15, 0.15),
    "eye": rgb(1.0, 0.75, 0.1), "leg": rgb(0.9, 0.7, 0.2),
}

SPARROW_PALETTE = {
    "body": rgb(0.50, 0.38, 0.26), "belly": rgb(0.80, 0.74, 0.62),
    "head": rgb(0.45, 0.30, 0.20), "wing": rgb(0.42, 0.30, 0.20),
    "wing_edge": rgb(0.62, 0.50, 0.36), "wingtip": rgb(0.25, 0.18, 0.12),
    "tail": rgb(0.40, 0.30, 0.22), "beak": rgb(0.35, 0.30, 0.25),
    "eye": rgb(0.03, 0.03, 0.03), "leg": rgb(0.6, 0.45, 0.35),
}

PHOENIX_PALETTE = {
    "body": rgb(0.78, 0.18, 0.06), "belly": rgb(1.00, 0.62, 0.12),
    "head": rgb(1.00, 0.45, 0.08), "wing": rgb(0.88, 0.22, 0.05),
    "wing_edge": rgb(1.00, 0.78, 0.20), "wingtip": rgb(1.00, 0.88, 0.35),
    "tail": rgb(1.00, 0.50, 0.10), "beak": rgb(1.00, 0.85, 0.30),
    "eye": rgb(0.10, 0.02, 0.0), "leg": rgb(0.95, 0.70, 0.20),
}

FROST_OWL_PALETTE = {
    "body": rgb(0.72, 0.84, 0.95), "belly": rgb(0.95, 0.98, 1.00),
    "head": rgb(0.88, 0.94, 1.00), "wing": rgb(0.55, 0.74, 0.92),
    "wing_edge": rgb(0.90, 0.97, 1.00), "wingtip": rgb(0.30, 0.52, 0.85),
    "tail": rgb(0.80, 0.92, 1.00), "beak": rgb(0.40, 0.55, 0.70),
    "eye": rgb(0.25, 0.75, 1.00), "leg": rgb(0.70, 0.82, 0.92),
}

BIRDS: Dict[str, BirdDef] = {}


def _reg(b):
    BIRDS[b.id] = b
    return b


# Fully implemented in the vertical slice ---------------------------------
_reg(BirdDef(
    id="eagle", name="Golden Eagle", element="Normal", implemented=True,
    description="A powerful, stable glider. Steady and forgiving - the ideal first wings.",
    max_health=100, max_stamina=100, stall_speed=14, glide_speed=26, max_speed=46,
    accel=22, turn_rate=105, climb_angle=28, flap_rate=1.9, wingspan=1.0, size=1.0,
    palette=EAGLE_PALETTE,
    attacks=[
        Attack("Feather Shot", "shot", 0.45, 4, 14, "A fast, accurate feather."),
        Attack("Feather Burst", "burst", 2.2, 14, 7, "Five feathers in a fan. Damage is per feather."),
        Attack("Feather Storm", "storm", 9.0, 35, 9, "A homing storm of feathers."),
    ],
    special=Special("Hunter's Focus", "focus", 14.0, 20, 6.0, 1.35,
                    "For 6 s your attacks deal +35% damage and aim assist widens.")))

# Enemy bird used in the slice (same data format as playable birds)
_reg(BirdDef(
    id="storm_hawk", name="Storm Hawk", element="Normal", implemented=True, enemy_only=True,
    description="A territorial hawk. Patrols, dodges and retreats when hurt.",
    max_health=120, stall_speed=14, glide_speed=26, max_speed=44, turn_rate=90,
    wingspan=0.85, size=0.95, palette=HAWK_PALETTE,
    attacks=[
        Attack("Talon Bolt", "shot", 1.8, 0, 9, ""),
        Attack("Talon Fan", "burst", 4.5, 0, 5, ""),
    ]))


# Phase 2 -----------------------------------------------------------------
_reg(BirdDef(
    id="fire", name="Phoenix", element="Fire", implemented=True, unlock_cost=600,
    style="phoenix", trail=(1.0, 0.55, 0.12, 1.0), tagline="Powerful aerial movement and a blazing trail",
    description="A flame-feathered phoenix. Fast, strong and aggressive, but it burns energy quickly.",
    max_health=90, max_stamina=110, stall_speed=15, glide_speed=29, max_speed=52,
    accel=30, turn_rate=100, climb_angle=32, flap_rate=2.2, wingspan=1.1, size=1.05,
    palette=PHOENIX_PALETTE,
    attacks=[
        Attack("Fireball", "shot", 0.6, 6, 16, "A blazing orb that sets targets alight.",
               effect="burn", effect_time=3.0, effect_power=4.0, color=(1.0, 0.45, 0.1, 1), shape="orb"),
        Attack("Flame Wings", "burst", 3.0, 18, 8, "A wide sweep of flame. Damage is per flame; burns.",
               effect="burn", effect_time=2.5, effect_power=3.0, color=(1.0, 0.6, 0.15, 1), shape="orb"),
        Attack("Inferno Explosion", "nova", 11.0, 40, 38, "Detonates around you, burning every enemy nearby.",
               effect="burn", effect_time=4.0, effect_power=6.0, color=(1.0, 0.4, 0.05, 1), radius=34),
    ],
    special=Special("Rebirth Flame", "heal", 25.0, 30, 4.0, 35.0, "Restores 35 health over 4 s."),
    dodge_cost=12, dodge_time=0.32, dodge_invuln=0.4, dodge_cd=1.6))

_reg(BirdDef(
    id="ice", name="Frost Owl", element="Ice", implemented=True, unlock_cost=600,
    style="owl", quiet=True, tagline="Quiet, precise, nearly able to hover",
    description="A crystal-feathered owl. Slow and silent, superb at turning and holding position. "
                "Its ice slows and freezes enemies.",
    max_health=110, max_stamina=100, stall_speed=7, glide_speed=21, max_speed=38,
    accel=20, turn_rate=145, climb_angle=34, flap_rate=1.5, wingspan=0.95, size=1.0,
    palette=FROST_OWL_PALETTE,
    attacks=[
        Attack("Ice Projectile", "shot", 0.55, 5, 13, "A crystal shard that slows its target.",
               effect="slow", effect_time=2.5, effect_power=0.4, color=(0.55, 0.85, 1.0, 1), shape="shard"),
        Attack("Frost Wave", "wave", 6.0, 24, 7, "A ring of ice shards in every direction. Slows.",
               effect="slow", effect_time=3.0, effect_power=0.5, color=(0.7, 0.92, 1.0, 1), shape="shard"),
        Attack("Frozen Prison", "prison", 12.0, 35, 15, "Encases your locked or aimed target in ice for a few seconds.",
               effect="freeze", effect_time=3.0, color=(0.6, 0.9, 1.0, 1), shape="shard"),
    ],
    special=Special("Ice Armor", "armor", 18.0, 25, 5.0, 0.5, "Take half damage for 5 s."),
    dodge_cost=15, dodge_time=0.45, dodge_invuln=0.7, dodge_cd=2.5))


# Elemental enemies (Phase 3). Same data format as playable birds; they never appear in the collection.
def _hawk_palette(body, belly, wing, edge, tail, eye):
    return {"body": body, "belly": belly, "head": body, "wing": wing, "wing_edge": edge,
            "wingtip": rgb(0.07, 0.07, 0.09), "tail": tail, "beak": rgb(0.15, 0.15, 0.15),
            "eye": eye, "leg": rgb(0.9, 0.7, 0.2)}

_reg(BirdDef(
    id="ember_hawk", name="Ember Hawk", element="Fire", implemented=True, enemy_only=True,
    description="A fire-touched hawk. Its bolts set targets alight.",
    max_health=110, stall_speed=14, glide_speed=27, max_speed=46, turn_rate=92, wingspan=0.88, size=0.95,
    trail=(1.0, 0.5, 0.1, 1.0),
    palette=_hawk_palette(rgb(0.55, 0.12, 0.06), rgb(0.95, 0.55, 0.2), rgb(0.45, 0.10, 0.05),
                          rgb(1.0, 0.6, 0.15), rgb(0.9, 0.35, 0.1), rgb(1, 0.9, 0.2)),
    attacks=[
        Attack("Ember Bolt", "shot", 1.9, 0, 8, "", effect="burn", effect_time=2.0, effect_power=3.0,
               color=(1.0, 0.45, 0.1, 1), shape="orb"),
        Attack("Ember Fan", "burst", 4.8, 0, 4, "", color=(1.0, 0.55, 0.15, 1), shape="orb"),
        Attack("Cinder Burst", "nova", 12.0, 0, 20, "", effect="burn", effect_time=3.0, effect_power=4.0,
               color=(1.0, 0.4, 0.05, 1), radius=30),
    ]))

_reg(BirdDef(
    id="grove_hawk", name="Grove Hawk", element="Nature", implemented=True, enemy_only=True,
    description="A leaf-feathered hawk. Thorn bolts slow what they hit. Weak to fire.",
    max_health=115, stall_speed=13, glide_speed=26, max_speed=44, turn_rate=96, wingspan=0.9, size=0.97,
    palette=_hawk_palette(rgb(0.16, 0.36, 0.14), rgb(0.7, 0.8, 0.45), rgb(0.12, 0.30, 0.12),
                          rgb(0.6, 0.85, 0.3), rgb(0.35, 0.6, 0.2), rgb(1, 0.95, 0.4)),
    attacks=[
        Attack("Thorn Bolt", "shot", 1.8, 0, 8, "", effect="slow", effect_time=1.5, effect_power=0.25,
               color=(0.5, 0.95, 0.3, 1), shape="shard"),
        Attack("Thorn Fan", "burst", 4.5, 0, 4, "", color=(0.45, 0.85, 0.25, 1), shape="shard"),
    ]))

_reg(BirdDef(
    id="gale_hawk", name="Gale Hawk", element="Wind", implemented=True, enemy_only=True,
    description="A fast, light-framed hawk riding the air currents. Weak to ice.",
    max_health=95, stall_speed=12, glide_speed=30, max_speed=50, turn_rate=110, wingspan=0.92, size=0.92,
    palette=_hawk_palette(rgb(0.55, 0.78, 0.78), rgb(0.95, 0.98, 0.95), rgb(0.45, 0.68, 0.72),
                          rgb(0.9, 1.0, 1.0), rgb(0.8, 0.95, 0.95), rgb(0.2, 0.4, 0.5)),
    attacks=[
        Attack("Gust Bolt", "shot", 1.5, 0, 7, "", color=(0.8, 1.0, 0.95, 1), shape="shard"),
        Attack("Gust Fan", "burst", 4.0, 0, 4, "", color=(0.75, 0.98, 0.92, 1), shape="shard"),
    ]))

ENEMY_POOL = ["storm_hawk", "ember_hawk", "grove_hawk", "gale_hawk"]


def _pal(body, belly, wing, edge, tip, tail, beak, eye):
    return {"body": body, "belly": belly, "head": body, "wing": wing, "wing_edge": edge, "wingtip": tip,
            "tail": tail, "beak": beak, "eye": eye, "leg": rgb(0.5, 0.4, 0.3)}

CROW_PALETTE = _pal(rgb(0.10, 0.10, 0.12), rgb(0.18, 0.17, 0.2), rgb(0.08, 0.08, 0.1), rgb(0.25, 0.22, 0.25),
                    rgb(0.04, 0.04, 0.05), rgb(0.07, 0.07, 0.09), rgb(0.2, 0.18, 0.15), rgb(0.9, 0.7, 0.2))
SNOWFINCH_PALETTE = _pal(rgb(0.85, 0.9, 0.96), rgb(1.0, 1.0, 1.0), rgb(0.7, 0.8, 0.9), rgb(0.95, 0.97, 1.0),
                         rgb(0.35, 0.45, 0.6), rgb(0.8, 0.88, 0.95), rgb(0.9, 0.7, 0.3), rgb(0.05, 0.05, 0.05))
GULL_PALETTE = _pal(rgb(0.92, 0.93, 0.95), rgb(1.0, 1.0, 1.0), rgb(0.62, 0.68, 0.74), rgb(0.95, 0.96, 0.98),
                    rgb(0.12, 0.12, 0.14), rgb(0.95, 0.95, 0.97), rgb(0.95, 0.75, 0.2), rgb(0.05, 0.05, 0.05))
PARROT_PALETTE = _pal(rgb(0.12, 0.62, 0.22), rgb(0.55, 0.85, 0.3), rgb(0.1, 0.5, 0.25), rgb(0.9, 0.15, 0.1),
                      rgb(0.15, 0.25, 0.8), rgb(0.85, 0.2, 0.1), rgb(0.95, 0.35, 0.2), rgb(0.05, 0.05, 0.05))
FLOCK_PALETTES = {"hub": SPARROW_PALETTE, "fire": CROW_PALETTE, "ice": SNOWFINCH_PALETTE,
                  "wind": GULL_PALETTE, "grove": PARROT_PALETTE}


# Territorial bosses ("Wardens"): one per elemental kingdom. Beating one clears the region.
def _warden(base_id, new_id, name, hp, size, specials, **kw):
    base = BIRDS[base_id]
    return _reg(replace(base, id=new_id, name=name, max_health=hp, size=size, boss=True, reward_mult=6.0,
                        enemy_only=True, implemented=True, attacks=specials,
                        description=f"Warden of the {base.element} kingdom. Uses its full arsenal.", **kw))

_warden("ember_hawk", "inferno_warden", "Inferno Warden", 420, 1.9, [
    Attack("Magma Bolt", "shot", 1.5, 0, 11, "", effect="burn", effect_time=2.5, effect_power=4.0,
           color=(1.0, 0.4, 0.08, 1), shape="orb"),
    Attack("Ember Storm", "burst", 3.8, 0, 6, "", effect="burn", effect_time=2.0, effect_power=3.0,
           color=(1.0, 0.55, 0.15, 1), shape="orb"),
    Attack("Eruption", "nova", 9.0, 0, 28, "", effect="burn", effect_time=4.0, effect_power=6.0,
           color=(1.0, 0.35, 0.05, 1), radius=42),
], max_speed=52, turn_rate=100)

_warden("ice", "frost_warden", "Frost Warden", 400, 2.0, [
    Attack("Glacier Shard", "shot", 1.5, 0, 10, "", effect="slow", effect_time=2.0, effect_power=0.4,
           color=(0.55, 0.85, 1.0, 1), shape="shard"),
    Attack("Blizzard Ring", "wave", 5.0, 0, 8, "", effect="slow", effect_time=2.5, effect_power=0.5,
           color=(0.7, 0.92, 1.0, 1), shape="shard"),
    Attack("Permafrost", "prison", 10.0, 0, 14, "", effect="freeze", effect_time=3.0,
           color=(0.6, 0.9, 1.0, 1), shape="shard"),
], max_speed=44, turn_rate=135, special=None, dodge_invuln=0.45)

_warden("gale_hawk", "gale_warden", "Gale Warden", 380, 1.9, [
    Attack("Cyclone Bolt", "shot", 1.2, 0, 9, "", color=(0.8, 1.0, 0.95, 1), shape="shard"),
    Attack("Gust Ring", "wave", 4.5, 0, 7, "", effect="slow", effect_time=2.0, effect_power=0.35,
           color=(0.75, 0.98, 0.92, 1), shape="shard"),
    Attack("Tempest", "nova", 9.0, 0, 24, "", color=(0.85, 1.0, 1.0, 1), radius=40),
], max_speed=58, turn_rate=118)

_warden("grove_hawk", "grove_warden", "Grove Warden", 440, 2.0, [
    Attack("Briar Bolt", "shot", 1.5, 0, 10, "", effect="slow", effect_time=2.0, effect_power=0.3,
           color=(0.5, 0.95, 0.3, 1), shape="shard"),
    Attack("Thorn Ring", "wave", 5.0, 0, 8, "", effect="slow", effect_time=2.0, effect_power=0.4,
           color=(0.45, 0.85, 0.25, 1), shape="shard"),
    Attack("Spore Burst", "nova", 9.5, 0, 24, "", effect="slow", effect_time=3.0, effect_power=0.5,
           color=(0.7, 0.95, 0.35, 1), radius=40),
], max_speed=48, turn_rate=105)

BOSS_IDS = ["inferno_warden", "frost_warden", "gale_warden", "grove_warden"]

# AI-safe versions of attacks: enemies only understand these kinds (see ai_attacks)
AI_KINDS = {"shot", "burst", "storm", "wave", "nova", "prison"}


def ai_attacks(d):
    """The three attacks an AI-controlled copy of bird `d` uses. Player-only mechanics (buffs, teleports,
    fields...) are mapped onto the closest AI behaviour so every bird can be an opponent."""
    out = []
    for i, a in enumerate(d.attacks[:3]):
        if a.kind in AI_KINDS:
            out.append(a)
            continue
        if i == 0:
            kind = "shot"
        elif i == 1:
            kind = "burst"
        else:
            kind = "nova"
        radius = a.radius if a.radius > 0 and kind == "nova" else (a.blast or 30.0)
        cd_cap = (2.2, 6.0, 14.0)[i]                  # a utility buff's long cooldown makes no sense for an AI gun
        out.append(replace(a, kind=kind, radius=radius, cooldown=min(a.cooldown, cd_cap),
                           speed=0.0, count=0, heal=0.0, blast=0.0, buff="",
                           pierce=False, seek=False, pull=0.0, spread=0.0, life=0.0,
                           damage=a.damage if a.damage > 0 else 12.0))
    return out


def playable_ids():
    """Birds a player can own, in collection order."""
    return [i for i in CORE_ORDER + LEGEND_ORDER if i in BIRDS]


CORE_ORDER = ["eagle", "spinning", "fire", "ice", "wind", "lightning", "light", "dark", "stealth", "healing",
              "rock", "illusion", "garuda"]
LEGEND_ORDER = ["water", "nature", "poison", "crystal", "sound", "time", "space", "cosmic"]

from . import roster  # noqa: E402,F401  (registers the remaining playable birds)


# Elemental interaction table (starting balance rules; tune via playtesting)
_ADVANTAGE = {("Fire", "Nature"), ("Water", "Fire"), ("Ice", "Wind"),
              ("Lightning", "Water"), ("Light", "Dark"), ("Dark", "Light"),
              ("Poison", "Nature"), ("Nature", "Water"), ("Rock", "Ice"), ("Sound", "Crystal"), ("Wind", "Poison")}
_RESISTS = {("Lightning", "Rock")}


def elemental_multiplier(attack_element: str, defender_element: str) -> float:
    if (attack_element, defender_element) in _ADVANTAGE:
        return 1.5
    if (attack_element, defender_element) in _RESISTS:
        return 0.5
    if (defender_element, attack_element) in _ADVANTAGE and attack_element not in ("Light", "Dark"):
        return 0.75
    return 1.0


DIFFICULTY = {
    #            hp    dmg   aim_err  fire_cd  dodge  aggro  reward
    "Easy":      dict(hp=0.7, dmg=0.6, aim=14, cd=1.4, dodge=0.05, aggro=110, reward=0.75),
    "Normal":    dict(hp=1.0, dmg=1.0, aim=8,  cd=1.0, dodge=0.25, aggro=140, reward=1.0),
    "Hard":      dict(hp=1.4, dmg=1.3, aim=4,  cd=0.8, dodge=0.45, aggro=170, reward=1.5),
    "Legendary": dict(hp=2.0, dmg=1.6, aim=2,  cd=0.6, dodge=0.65, aggro=200, reward=3.0),
}
