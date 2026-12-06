"""Achievements: pure functions of the save-data dict. Each pays coins once."""
from dataclasses import dataclass
from typing import Callable

from . import cosmetics


@dataclass(frozen=True)
class Achievement:
    id: str
    name: str
    desc: str
    reward: int
    target: int
    value: Callable            # save-data dict -> current progress number


def _gold(d):
    return sum(1 for r in d["race_records"].values() if r.get("medal") == "gold")


ACHIEVEMENTS = [
    Achievement("first_blood", "First Feathers", "Defeat an enemy bird.", 20, 1, lambda d: d["enemies_defeated"]),
    Achievement("hunter", "Hunter", "Defeat 25 enemy birds.", 40, 25, lambda d: d["enemies_defeated"]),
    Achievement("slayer", "Sky Slayer", "Defeat 100 enemy birds.", 100, 100, lambda d: d["enemies_defeated"]),
    Achievement("warden", "Warden Slayer", "Clear a kingdom by defeating its Warden.", 60, 1,
                lambda d: len(d["completed_regions"])),
    Achievement("conqueror", "Conqueror", "Clear all four elemental kingdoms.", 150, 4,
                lambda d: len(d["completed_regions"])),
    Achievement("explorer", "Explorer", "Discover all five regions.", 40, 5, lambda d: len(d["visited_regions"])),
    Achievement("pathfinder", "Pathfinder", "Find 8 hidden locations.", 40, 8, lambda d: len(d["discovered_locations"])),
    Achievement("wisp20", "Wisp Collector", "Collect 20 spirit wisps.", 30, 20, lambda d: len(d["wisps"])),
    Achievement("wisp40", "Wisp Master", "Collect all 40 spirit wisps.", 60, 40, lambda d: len(d["wisps"])),
    Achievement("perches", "Perch Hunter", "Land on all 6 scenic perches.", 60, 6, lambda d: len(d["perches"])),
    Achievement("podium", "Winner's Wings", "Win a race against the AI.", 40, 1, lambda d: d["races_won"]),
    Achievement("gold", "Gold Rush", "Earn a gold medal in a time trial.", 40, 1, _gold),
    Achievement("triple_gold", "Triple Crown", "Earn gold on all three tracks.", 100, 3, _gold),
    Achievement("survivor", "Survivor", "Clear 5 survival waves.", 40, 5, lambda d: d["survival_best"]),
    Achievement("unbreakable", "Unbreakable", "Clear 10 survival waves.", 100, 10, lambda d: d["survival_best"]),
    Achievement("duelist", "Duelist", "Win a one-versus-one match.", 40, 1, lambda d: d["duels_won"]),
    Achievement("champion", "Champion", "Win 5 one-versus-one matches.", 80, 5, lambda d: d["duels_won"]),
    Achievement("collector", "Collector", "Own three birds.", 60, 3, lambda d: len(d["unlocked_birds"])),
    Achievement("fashion", "Fashionista", "Own five cosmetic items.", 50, 5, cosmetics.owned_extras),
    Achievement("aviator", "Aviator", "Spend one hour in the air.", 40, 3600, lambda d: int(d["play_time"])),
]
BY_ID = {a.id: a for a in ACHIEVEMENTS}


def progress(d, ach):
    return min(ach.target, ach.value(d)), ach.target


def is_done(d, ach):
    return ach.value(d) >= ach.target


def unlock_new(d):
    """Mark every newly completed achievement, pay its coins, and return the list of them."""
    got = []
    for a in ACHIEVEMENTS:
        if a.id not in d["achievements"] and is_done(d, a):
            d["achievements"].append(a.id)
            d["coins"] += a.reward
            got.append(a)
    return got
