"""Release support: version, command-line flags, safe mode, crash logs and graphics-driver diagnostics.
Engine-free (no Panda3D imports) so it is unit-testable."""
import ctypes
import os
import platform
import sys
import time
import traceback

from . import config

VERSION = "1.1.0-rc1"
KEEP_CRASH_LOGS = 5
MAX_LOG_BYTES = 200_000

HELP = f"""Mythical Bird {VERSION}

  python main.py [options]

  --safe-mode       conservative graphics for weak or problematic machines (720p windowed, no shadows,
                    low effects, no anti-aliasing, 60 FPS cap, shorter view distance)
  --windowed        force windowed mode this run
  --reset-settings  delete saved settings and key bindings (saves are kept)
  --version         print the version and exit
  --help            this text

Settings, saves and logs live in: {config.data_dir()}
"""

SAFE_MODE = {"resolution": [1280, 720], "fullscreen": False, "msaa": 0, "vsync": True, "fps_limit": 60,
             "render_distance": 1200, "shadows": "Off", "effects": "Low", "auto_quality": True, "post_fx": "Off"}


def parse_args(argv):
    """Very small flag parser. Unknown flags are reported, not ignored."""
    out = {"version": False, "help": False, "safe": False, "windowed": False, "reset": False, "unknown": []}
    for a in argv:
        if a in ("--version", "-V"):
            out["version"] = True
        elif a in ("--help", "-h", "/?"):
            out["help"] = True
        elif a == "--safe-mode":
            out["safe"] = True
        elif a == "--windowed":
            out["windowed"] = True
        elif a == "--reset-settings":
            out["reset"] = True
        else:
            out["unknown"].append(a)
    return out


def apply_safe_mode(settings):
    for k, v in SAFE_MODE.items():
        settings.values[k] = list(v) if isinstance(v, list) else v
    return settings


def edition_label():
    return "Unlocked Edition" if config.unlocked() else "Standard Edition"


def log_dir():
    d = config.data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def log(message):
    """Append a timestamped line to game.log (truncated when it gets large). Never raises."""
    try:
        path = log_dir() / "game.log"
        if path.exists() and path.stat().st_size > MAX_LOG_BYTES:
            path.write_text("", encoding="utf-8")
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message + "\n")
    except OSError:
        pass


def system_summary():
    return (f"Mythical Bird {VERSION} ({edition_label()})\n"
            f"Python {platform.python_version()} on {platform.platform()}\n"
            f"Data folder: {config.data_dir()}")


def write_crash_log(exc_info=None, settings=None):
    """Write crash_<time>.txt with the traceback and system details; keep only the newest few."""
    exc_info = exc_info or sys.exc_info()
    now = time.time_ns()
    stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime(now / 1e9)) + f"_{(now // 1000) % 1_000_000:06d}"   # sorts by time
    path = log_dir() / f"crash_{stamp}.txt"
    body = [system_summary(), "", "".join(traceback.format_exception(*exc_info))]
    if settings is not None:
        try:
            body += ["Settings:", repr(getattr(settings, "values", settings)), repr(getattr(settings, "keys", ""))]
        except Exception:                                  # noqa: BLE001 - a crash report must not crash
            pass
    path.write_text("\n".join(body), encoding="utf-8")
    old = sorted(log_dir().glob("crash_*.txt"))
    for p in old[:-KEEP_CRASH_LOGS]:
        try:
            p.unlink()
        except OSError:
            pass
    return path


def show_error_box(title, message):
    """A native message box on Windows (the game is a windowed app with no console); stderr elsewhere."""
    try:
        if sys.platform.startswith("win"):
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
            return True
    except Exception:                                      # noqa: BLE001
        pass
    print(f"{title}\n{message}", file=sys.stderr)
    return False


def diagnose_gpu(renderer, version=""):
    """Plain-language warnings for common graphics-driver problems."""
    r = (renderer or "").lower()
    v = (version or "").strip()
    warnings = []
    if "gdi generic" in r or r.startswith("microsoft"):
        warnings.append("Windows is using its built-in software OpenGL ('GDI Generic'), not your graphics card. "
                        "Install or update the driver from NVIDIA, AMD or Intel, then start the game again.")
    elif any(s in r for s in ("llvmpipe", "softpipe", "swrast", "software")):
        warnings.append("The game is running on a software renderer, which will be very slow. "
                        "Update your graphics driver, or run the game with --safe-mode.")
    if v[:2] in ("1.", "2.") and not warnings:
        warnings.append(f"Your OpenGL version ({v.split()[0]}) is old. Update your graphics driver; "
                        "if the game is slow or looks wrong, use run_game_safe.bat.")
    return warnings


def gpu_warning_marker():
    return config.data_dir() / "gpu_warned.txt"


def maybe_warn_gpu(renderer, version, show=show_error_box):
    """Log GPU info; show a box once (per machine/data folder) if there is a known problem."""
    log(f"GPU renderer: {renderer!r}  OpenGL: {version!r}")
    warnings = diagnose_gpu(renderer, version)
    for w in warnings:
        log("GPU warning: " + w)
    if warnings and not gpu_warning_marker().exists():
        gpu_warning_marker().write_text("shown\n", encoding="utf-8")
        show("Mythical Bird - graphics driver", "\n\n".join(warnings))
        return True
    return False
