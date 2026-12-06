"""Settings, key bindings and per-user data directory (JSON persistence)."""
import json
import os
import sys
from pathlib import Path

APP_NAME = "MythicalBird"

CONTROLS_VERSION = 2        # bump when default bindings change: older saved bindings are then reset

DEFAULT_KEYS = {
    "forward": "lshift", "brake": "space", "left": "a", "right": "d",
    "ascend": "w", "descend": "s", "boost": "lcontrol",
    "takeoff_land": "f", "maneuver": "r",
    "attack1": "1", "attack2": "2", "attack3": "3",
    "defend": "q", "special": "e", "lockon": "t",
    "quick_menu": "tab", "pause": "escape",
}

ACTION_LABELS = {
    "forward": "Accelerate", "brake": "Slow / brake", "left": "Turn left",
    "right": "Turn right", "ascend": "Climb", "descend": "Dive",
    "boost": "Boost (uses energy)", "takeoff_land": "Take off / land",
    "maneuver": "Barrel roll", "attack1": "Attack 1", "attack2": "Attack 2",
    "attack3": "Attack 3", "defend": "Dodge (defensive)",
    "special": "Special ability", "lockon": "Lock-on target",
    "quick_menu": "Bird info", "pause": "Pause",
}

RESOLUTIONS = [(1280, 720), (1600, 900), (1920, 1080), (2560, 1440), (3840, 2160)]
FPS_LIMITS = [30, 60, 90, 120, 144, 240]
DIFFICULTIES = ["Easy", "Normal", "Hard", "Legendary"]

DEFAULT_SETTINGS = {
    "resolution": [1280, 720], "fullscreen": False, "vsync": True,
    "fps_limit": 60, "msaa": 4, "render_distance": 1800,
    "master": 0.8, "music": 0.5, "sfx": 0.8, "env": 0.6,
    "cam_sens": 1.0, "flight_sens": 1.0, "invert_cam": False,
    "flight_assist": True, "difficulty": "Normal", "slot": 1,
    "shadows": "Off", "effects": "High", "auto_quality": True, "post_fx": "Off",
}


def _read_edition():
    """'normal' or 'unlocked'. Set by the MYTHICALBIRD_EDITION environment variable, or by an edition.txt file
    next to the game (next to main.py, or next to the .exe in a packaged build). That file is how the two
    downloadable versions differ."""
    env = os.environ.get("MYTHICALBIRD_EDITION")
    if env:
        return env.strip().lower()
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "edition.txt")
    candidates.append(Path(__file__).resolve().parent.parent / "edition.txt")
    for f in candidates:
        try:
            text = f.read_text(encoding="utf-8").strip().lower()
            if text:
                return text
        except OSError:
            continue
    return "normal"


EDITION = _read_edition()
UNLOCKED_COINS = 100_000_000


def unlocked():
    return EDITION == "unlocked"


def data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".local" / "share")
    folder = APP_NAME + ("_Unlocked" if unlocked() else "")        # the two editions never share saves
    p = Path(os.environ.get("MYTHICALBIRD_HOME", Path(base) / folder))
    p.mkdir(parents=True, exist_ok=True)
    return p


class Settings:
    def __init__(self):
        self.values = dict(DEFAULT_SETTINGS)
        self.keys = dict(DEFAULT_KEYS)

    def __getitem__(self, k):
        return self.values[k]

    def __setitem__(self, k, v):
        self.values[k] = v

    @property
    def path(self) -> Path:
        return data_dir() / "settings.json"

    @classmethod
    def load(cls) -> "Settings":
        s = cls()
        try:
            raw = json.loads(s.path.read_text(encoding="utf-8"))
            for k, v in raw.get("values", {}).items():
                if k in DEFAULT_SETTINGS:
                    s.values[k] = v
            if raw.get("controls_version", 1) >= CONTROLS_VERSION:       # older bindings are dropped on purpose
                for k, v in raw.get("keys", {}).items():
                    if k in DEFAULT_KEYS and isinstance(v, str):
                        s.keys[k] = v
            # never allow two actions on one key after loading a hand-edited file
            if len(set(s.keys.values())) != len(s.keys):
                s.keys = dict(DEFAULT_KEYS)
        except (OSError, ValueError):
            pass
        return s

    def save(self):
        try:
            self.path.write_text(json.dumps(
                {"controls_version": CONTROLS_VERSION, "values": self.values, "keys": self.keys}, indent=2), encoding="utf-8")
        except OSError:
            pass

    def reset_keys(self):
        self.keys = dict(DEFAULT_KEYS)

    def key_owner(self, key, ignore=None):
        for action, k in self.keys.items():
            if k == key and action != ignore:
                return action
        return None


def pretty_key(name: str) -> str:
    table = {"lcontrol": "Left Ctrl", "rcontrol": "Right Ctrl", "lshift": "Left Shift",
             "rshift": "Right Shift", "space": "Space", "escape": "Esc", "tab": "Tab",
             "lalt": "Left Alt", "ralt": "Right Alt", "enter": "Enter",
             "arrow_up": "Up", "arrow_down": "Down", "arrow_left": "Left",
             "arrow_right": "Right", "backspace": "Backspace"}
    return table.get(name, name.upper() if len(name) == 1 else name.title())
