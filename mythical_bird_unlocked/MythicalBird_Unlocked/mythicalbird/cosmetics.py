"""Cosmetic unlocks: skins, flight trails and takeoff/landing flourishes.

Purely visual by design (no stats), so the game is never pay-to-win. Pure Python: operates on colour tuples
and on the save-data dict, so it is unit-testable without the engine."""
import colorsys
import copy

KEEP_KEYS = ("eye", "beak", "leg")        # skins never recolour eyes, beaks or legs

SKINS = [
    {"id": "default", "name": "Natural", "cost": 0, "tint": None, "amount": 0.0},
    {"id": "midnight", "name": "Midnight", "cost": 150, "tint": (0.14, 0.18, 0.55), "amount": 0.65},
    {"id": "golden", "name": "Golden Dawn", "cost": 200, "tint": (1.00, 0.78, 0.22), "amount": 0.60},
    {"id": "rose", "name": "Rose Quartz", "cost": 200, "tint": (1.00, 0.45, 0.65), "amount": 0.55},
    {"id": "verdant", "name": "Verdant", "cost": 200, "tint": (0.20, 0.80, 0.35), "amount": 0.55},
    {"id": "frost", "name": "Frostglass", "cost": 250, "tint": (0.85, 0.95, 1.00), "amount": 0.60},
    {"id": "ember", "name": "Emberglow", "cost": 250, "tint": (1.00, 0.35, 0.15), "amount": 0.55},
    {"id": "shadow", "name": "Shadow", "cost": 350, "tint": (0.06, 0.06, 0.09), "amount": 0.80},
]

TRAILS = [
    {"id": "default", "name": "Species Default", "cost": 0, "color": None},
    {"id": "none", "name": "No Trail", "cost": 0, "color": None},
    {"id": "starlight", "name": "Starlight", "cost": 120, "color": (1.0, 0.95, 0.6, 1)},
    {"id": "petal", "name": "Blossom", "cost": 120, "color": (1.0, 0.6, 0.78, 1)},
    {"id": "aurora", "name": "Aurora", "cost": 180, "color": (0.4, 1.0, 0.75, 1)},
    {"id": "storm", "name": "Stormlight", "cost": 180, "color": (0.55, 0.6, 1.0, 1)},
    {"id": "rainbow", "name": "Rainbow", "cost": 300, "color": "cycle"},
]

FLOURISHES = [
    {"id": "none", "name": "Plain", "cost": 0, "bursts": []},
    {"id": "feathers", "name": "Feather Burst", "cost": 150,
     "bursts": [{"color": (1.0, 0.85, 0.4, 1), "n": 22, "speed": 14}, {"color": (1, 1, 1, 1), "n": 10, "speed": 9}]},
    {"id": "sparkle", "name": "Sparkle", "cost": 150, "bursts": [{"color": (1.0, 1.0, 0.8, 1), "n": 28, "speed": 6}]},
    {"id": "whirl", "name": "Whirlwind", "cost": 200, "bursts": [{"color": (0.7, 0.9, 1.0, 1), "n": 34, "speed": 20}]},
]

CATALOG = {"skins": SKINS, "trails": TRAILS, "flourishes": FLOURISHES}
KIND_LABEL = {"skins": "Skins", "trails": "Trails", "flourishes": "Takeoff / Landing"}


def default_cosmetics():
    return {"owned": {"skins": ["default"], "trails": ["default", "none"], "flourishes": ["none"]},
            "equipped": {"skin": {}, "trail": "default", "flourish": "none"}}


def item(kind, item_id):
    for it in CATALOG[kind]:
        if it["id"] == item_id:
            return it
    return None


def _lum(c):
    return 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def skin_palette(palette, skin_id):
    """A recoloured copy of a bird palette. Keeps each feather's light/dark variation, so detail survives."""
    sk = item("skins", skin_id)
    if sk is None or sk["tint"] is None:
        return dict(palette)
    out = {}
    for key, c in palette.items():
        if key in KEEP_KEYS:
            out[key] = c
            continue
        k = 0.35 + 0.9 * _lum(c)
        target = [min(1.0, t * k) for t in sk["tint"]]
        a = sk["amount"]
        out[key] = (c[0] + (target[0] - c[0]) * a, c[1] + (target[1] - c[1]) * a, c[2] + (target[2] - c[2]) * a, c[3])
    return out


def trail_color(trail_id, species_default, t):
    """RGBA for the flight trail, or () for none. `t` is a clock for animated trails."""
    if trail_id == "none":
        return ()
    if trail_id == "default":
        return tuple(species_default) if species_default else ()
    it = item("trails", trail_id)
    if it is None:
        return tuple(species_default) if species_default else ()
    if it["color"] == "cycle":
        r, g, b = colorsys.hsv_to_rgb((t * 0.4) % 1.0, 0.65, 1.0)
        return (r, g, b, 1.0)
    return it["color"]


def flourish_bursts(flourish_id):
    it = item("flourishes", flourish_id)
    return list(it["bursts"]) if it else []


# -- operations on the save-data dict ------------------------------------------------------
def _cos(d):
    if "owned" not in d.get("cosmetics", {}):
        d["cosmetics"] = default_cosmetics()
    return d["cosmetics"]


def owns(d, kind, item_id):
    return item_id in _cos(d)["owned"][kind]


def equipped(d, kind, bird_id=None):
    eq = _cos(d)["equipped"]
    if kind == "skins":
        return eq["skin"].get(bird_id, "default")
    return eq["trail" if kind == "trails" else "flourish"]


def buy(d, kind, item_id):
    """Spend coins to own an item. Returns (ok, message)."""
    it = item(kind, item_id)
    if it is None:
        return False, "Unknown item"
    if owns(d, kind, item_id):
        return False, "Already owned"
    if d["coins"] < it["cost"]:
        return False, f"Need {it['cost'] - d['coins']} more coins"
    d["coins"] -= it["cost"]
    _cos(d)["owned"][kind].append(item_id)
    return True, f"Unlocked {it['name']}"


def equip(d, kind, item_id, bird_id=None):
    if item(kind, item_id) is None or not owns(d, kind, item_id):
        return False, "Not owned"
    eq = _cos(d)["equipped"]
    if kind == "skins":
        if bird_id is None:
            return False, "No bird chosen"
        eq["skin"][bird_id] = item_id
    else:
        eq["trail" if kind == "trails" else "flourish"] = item_id
    return True, "Equipped"


def owned_extras(d):
    """How many non-free items the player owns."""
    own = _cos(d)["owned"]
    return sum(1 for kind, ids in own.items() for i in ids if item(kind, i) and item(kind, i)["cost"] > 0)


def fresh():
    return copy.deepcopy(default_cosmetics())
