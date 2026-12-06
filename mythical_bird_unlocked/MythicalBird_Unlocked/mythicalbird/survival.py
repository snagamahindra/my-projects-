"""Survival / Territory Battle rules: endless escalating waves. Pure Python."""
import random

from .birds import BOSS_IDS

REST_TIME = 5.0
FIRST_REST = 4.0
MILESTONE_EVERY = 5
MAX_ALIVE = 6


def wave_composition(wave, rng=None):
    """Bird ids for a wave. Mixes ordinary and elemental hawks; every 5th wave adds a Warden."""
    rng = rng or random
    n = min(2 + wave // 2, MAX_ALIVE)
    if wave <= 2:
        pool = ["storm_hawk"]
    elif wave <= 5:
        pool = ["storm_hawk", "ember_hawk", "grove_hawk", "gale_hawk"]
    else:
        pool = ["ember_hawk", "grove_hawk", "gale_hawk"]
    ids = [rng.choice(pool) for _ in range(n)]
    if wave % MILESTONE_EVERY == 0:
        boss = BOSS_IDS[(wave // MILESTONE_EVERY - 1) % len(BOSS_IDS)]
        ids = [boss] + ids[:min(n, 4) - 1]
    return ids


def scaling(wave):
    """(health multiplier, damage multiplier) applied to every enemy of a wave."""
    return 1.0 + 0.06 * (wave - 1), 1.0 + 0.03 * (wave - 1)


class Survival:
    def __init__(self, difficulty="Normal"):
        self.difficulty = difficulty
        self.wave = 0
        self.cleared = 0
        self.kills = 0
        self.coins = 0
        self.state = "rest"
        self.timer = FIRST_REST
        self.over = False
        self.bonus_log = []

    def kill(self, coins):
        self.kills += 1
        self.coins += coins

    def update(self, dt, alive, rng=None):
        """Returns None, ("spawn", [bird ids]) or ("clear", bonus_coins, milestone_bonus)."""
        if self.over:
            return None
        if self.state == "rest":
            self.timer -= dt
            if self.timer <= 0:
                self.wave += 1
                self.state = "fight"
                return ("spawn", wave_composition(self.wave, rng))
        elif self.state == "fight" and alive == 0:
            self.cleared += 1
            bonus = 20 * self.wave
            miles = 100 * (self.wave // MILESTONE_EVERY) if self.wave % MILESTONE_EVERY == 0 else 0
            self.coins += bonus + miles
            self.state, self.timer = "rest", REST_TIME
            return ("clear", bonus, miles)
        return None

    def summary(self, best_before):
        return {"wave": self.wave, "cleared": self.cleared, "kills": self.kills, "coins": self.coins,
                "new_best": self.cleared > best_before}

    def hud_text(self):
        if self.state == "rest":
            return f"WAVE {self.wave + 1} INCOMING  ({max(0, self.timer):.0f}s)    Kills {self.kills}    +{self.coins} coins"
        return f"WAVE {self.wave}    Kills {self.kills}    +{self.coins} coins"
