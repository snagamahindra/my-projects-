"""Offline JSON save system: automatic + manual saves, multiple slots."""
import json
import time

from . import cosmetics
from . import config
from .config import data_dir

SLOTS = 3


def _path(slot):
    return data_dir() / f"save_{slot}.json"


def new_data():
    return {
        "version": 1, "coins": 0, "unlocked_birds": ["eagle"],
        "selected_bird": "eagle", "completed_regions": [], "visited_regions": ["hub"],
        "discovered_locations": [], "enemies_defeated": 0,
        "race_records": {}, "survival_best": 0, "survival_milestones": [],
        "wisps": [], "wisp_sets": [], "perches": [],
        "races_won": 0, "duels_won": 0, "achievements": [], "bird_stats": {},
        "cosmetics": cosmetics.fresh(),
        "play_time": 0.0, "saved_at": 0, "edition_granted": False,
    }


def apply_edition(d):
    """Unlocked edition: every bird, skin, trail, effect and kingdom is open and the bank holds 100,000,000
    coins (granted once per save). Re-applied on every load so birds added later appear too."""
    if not config.unlocked():
        return d
    from .birds import BIRDS
    from .regions import REGION_ORDER
    d["unlocked_birds"] = [b.id for b in BIRDS.values() if b.implemented and not b.enemy_only]
    d["visited_regions"] = list(REGION_ORDER)
    own = d["cosmetics"].setdefault("owned", cosmetics.default_cosmetics()["owned"])
    for kind, items in cosmetics.CATALOG.items():
        own[kind] = [i["id"] for i in items]
    if not d.get("edition_granted"):
        d["coins"] = max(d["coins"], config.UNLOCKED_COINS)
        d["edition_granted"] = True
    return d


class SaveGame:
    def __init__(self, slot=1):
        self.slot = slot
        self.data = apply_edition(new_data())

    @staticmethod
    def exists(slot=1):
        return _path(slot).exists()

    @staticmethod
    def any_exists():
        return any(_path(s).exists() for s in range(1, SLOTS + 1))

    @classmethod
    def load(cls, slot=1):
        sg = cls(slot)
        try:
            raw = json.loads(_path(slot).read_text(encoding="utf-8"))
            base = new_data()
            base.update({k: v for k, v in raw.items() if k in base})
            sg.data = apply_edition(base)
        except (OSError, ValueError):
            pass
        return sg

    def save(self):
        self.data["saved_at"] = int(time.time())
        tmp = _path(self.slot).with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
            tmp.replace(_path(self.slot))   # atomic: a crash never corrupts a save
            return True
        except OSError:
            return False

    @staticmethod
    def delete(slot):
        try:
            _path(slot).unlink()
            return True
        except OSError:
            return False

    @staticmethod
    def summary(slot):
        """Small description of a slot for the slot picker, or None if it is empty."""
        if not _path(slot).exists():
            return None
        d = SaveGame.load(slot).data
        return {"coins": d["coins"], "birds": len(d["unlocked_birds"]), "play_time": d["play_time"],
                "saved_at": d["saved_at"], "cleared": len(d["completed_regions"]),
                "achievements": len(d["achievements"])}

    def bird_stat(self, bird_id, key, add=1.0):
        st = self.data["bird_stats"].setdefault(bird_id, {})
        st[key] = st.get(key, 0) + add

    def bird_stat_max(self, bird_id, key, value):
        st = self.data["bird_stats"].setdefault(bird_id, {})
        st[key] = max(st.get(key, 0), value)

    @property
    def coins(self):
        return self.data["coins"]

    def add_coins(self, n):
        self.data["coins"] += int(n)
