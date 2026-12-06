"""Audio: procedurally synthesised sounds (no copyrighted assets) + mixer.

Sounds are generated once into the user data folder as WAV files and then
loaded through Panda3D's audio manager. Swap in recorded audio by dropping
files of the same name into that folder."""
import array
import math
import random
import wave

from .config import data_dir

RATE = 22050
MUSIC_RATE = 11025


def _write(path, samples, rate):
    buf = array.array("h", (int(max(-1.0, min(1.0, s)) * 32000) for s in samples))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(buf.tobytes())


def synth_shoot():
    rng, out, ph = random.Random(1), [], 0.0
    n = int(RATE * 0.28)
    for i in range(n):
        t = i / RATE
        f = 1100 * math.exp(-t * 7) + 260
        ph += 2 * math.pi * f / RATE
        out.append((math.sin(ph) * 0.45 + (rng.random() * 2 - 1) * 0.25) * math.exp(-t * 11))
    return out


def synth_hit():
    rng, out, lp = random.Random(2), [], 0.0
    for i in range(int(RATE * 0.22)):
        t = i / RATE
        lp += ((rng.random() * 2 - 1) - lp) * 0.25
        out.append((lp * 0.9 + math.sin(2 * math.pi * 110 * t) * 0.5) * math.exp(-t * 18))
    return out


def synth_coin():
    out = []
    for i in range(int(RATE * 0.45)):
        t = i / RATE
        f = 988 if t < 0.09 else 1319
        e = math.exp(-(t if t < 0.09 else t - 0.09) * 9)
        out.append((math.sin(2 * math.pi * f * t) * 0.4 + math.sin(2 * math.pi * f * 2 * t) * 0.1) * e)
    return out


def synth_flap():
    rng, out, lp = random.Random(3), [], 0.0
    n = int(RATE * 0.38)
    for i in range(n):
        t = i / n
        lp += ((rng.random() * 2 - 1) - lp) * 0.07
        out.append(lp * math.sin(math.pi * t) ** 2 * 1.8)
    return out


def synth_wind():
    rng, out, lp, lp2 = random.Random(4), [], 0.0, 0.0
    n = RATE * 4
    for i in range(n):
        lp += ((rng.random() * 2 - 1) - lp) * 0.04
        lp2 += (lp - lp2) * 0.3
        mod = 0.75 + 0.25 * math.sin(2 * math.pi * i / n * 2)     # loops cleanly (2 whole cycles)
        out.append(lp2 * 3.2 * mod)
    # cross-fade the seam so the loop is click-free
    fade = RATE // 20
    for k in range(fade):
        a = k / fade
        out[k] = out[k] * a + out[n - fade + k] * (1 - a)
    return out[:n - fade]


HUB_CHORDS = [(220.00, 261.63, 329.63), (174.61, 220.00, 261.63),
              (261.63, 329.63, 392.00), (196.00, 246.94, 293.66)]
# per-region themes: (chords, loop seconds, arpeggio step, arpeggio octave, upper-harmonic strength)
THEMES = {
    "music_fire": ([(146.83, 174.61, 220.00), (116.54, 146.83, 174.61), (174.61, 220.00, 261.63),
                    (130.81, 164.81, 196.00)], 12.0, 0.75, 1, 0.07),
    "music_ice": ([(329.63, 392.00, 493.88), (261.63, 329.63, 392.00), (220.00, 261.63, 329.63),
                   (246.94, 293.66, 369.99)], 12.0, 0.5, 2, 0.02),
    "music_wind": ([(146.83, 220.00, 293.66), (196.00, 293.66, 392.00), (174.61, 261.63, 349.23),
                    (130.81, 196.00, 261.63)], 12.0, 1.0, 2, 0.04),
    "music_grove": ([(261.63, 329.63, 392.00), (220.00, 261.63, 329.63), (174.61, 220.00, 261.63),
                     (196.00, 246.94, 293.66)], 12.0, 0.33, 2, 0.03),
}


def synth_music(chords=None, total=16.0, step=0.5, octave=1, harm=0.03):
    """Ambient loop: soft chord pads with a bell arpeggio. The hub theme is Am - F - C - G."""
    chords = chords or HUB_CHORDS
    seg = total / len(chords)
    n = int(MUSIC_RATE * total)
    mul = 2 ** octave
    out = []
    for i in range(n):
        t = i / MUSIC_RATE
        s = 0.0
        for c, notes in enumerate(chords):
            dtc = ((t - (c * seg + seg / 2) + total / 2) % total) - total / 2
            if abs(dtc) >= seg:
                continue
            w = math.cos(math.pi * dtc / (2 * seg)) ** 2
            for k, f in enumerate(notes):
                s += w * (math.sin(2 * math.pi * f * t) * 0.10
                          + math.sin(2 * math.pi * f * 2.003 * t) * harm
                          + math.sin(2 * math.pi * f * 3.0 * t) * harm * 0.5) * (0.8 + 0.2 * math.sin(t * 0.7 + k))
        bt = t % step
        bi = int(t / step)
        notes = chords[int(t / seg) % len(chords)]
        f = notes[bi % 3] * mul
        s += math.sin(2 * math.pi * f * t) * 0.05 * math.exp(-bt * 5)
        out.append(s * 1.4)
    return out


SOUNDS = {"shoot": (synth_shoot, RATE), "hit": (synth_hit, RATE), "coin": (synth_coin, RATE),
          "flap": (synth_flap, RATE), "wind": (synth_wind, RATE), "music": (synth_music, MUSIC_RATE)}
for _name, (_ch, _tot, _step, _oct, _h) in THEMES.items():
    SOUNDS[_name] = ((lambda ch=_ch, tot=_tot, st=_step, oc=_oct, h=_h: synth_music(ch, tot, st, oc, h)), MUSIC_RATE)


AMB_RATE = RATE
AMB_SECONDS = 4.0


def _amb(kind):
    """Seamless-ish 4 s ambience loops (ends are faded so the loop point is quiet)."""
    rng = random.Random(sum(map(ord, kind)))
    n = int(AMB_RATE * AMB_SECONDS)
    out, lp, lp2 = [], 0.0, 0.0
    chirps = []                                           # (start sample, freq, length)
    if kind in ("amb_hub", "amb_grove"):
        for _ in range(9 if kind == "amb_grove" else 5):
            chirps.append((rng.randrange(0, n - 4000), rng.uniform(2200, 4200), rng.randrange(1200, 3200)))
    pops = [rng.randrange(0, n) for _ in range(40)] if kind == "amb_fire" else []
    pop_set = set(pops)
    pop_env = 0.0
    for i in range(n):
        t = i / AMB_RATE
        white = rng.random() * 2 - 1
        if kind == "amb_fire":                            # low rumble + crackle
            lp += (white - lp) * 0.012
            if i in pop_set:
                pop_env = 1.0
            pop_env *= 0.992
            s = lp * 5.0 + white * pop_env * 0.35
        elif kind == "amb_ice":                           # thin, howling wind
            lp += (white - lp) * 0.09
            lp2 += (lp - lp2) * 0.09
            s = (lp - lp2) * 9.0 * (0.55 + 0.45 * math.sin(2 * math.pi * 0.37 * t))
        elif kind == "amb_wind":                          # strong gusts
            lp += (white - lp) * 0.06
            s = lp * 3.2 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.5 * t) ** 2)
        else:                                             # hub / grove: soft breeze + birdsong
            lp += (white - lp) * 0.04
            s = lp * (1.0 if kind == "amb_hub" else 1.6)
            for st, f, ln in chirps:
                if st <= i < st + ln:
                    u = (i - st) / ln
                    s += math.sin(2 * math.pi * f * (1 + 0.25 * u) * t) * math.sin(math.pi * u) * 0.10
        fade = min(1.0, i / 2000.0, (n - i) / 2000.0)
        out.append(s * fade * 0.8)
    return out


AMBIENCE = {"hub": "amb_hub", "fire": "amb_fire", "ice": "amb_ice", "wind": "amb_wind", "grove": "amb_grove"}
for _k in AMBIENCE.values():
    SOUNDS[_k] = ((lambda k=_k: _amb(k)), AMB_RATE)


def ensure_sounds():
    folder = data_dir() / "sounds"
    folder.mkdir(exist_ok=True)
    paths = {}
    for name, (fn, rate) in SOUNDS.items():
        p = folder / f"{name}.wav"
        if not p.exists():
            _write(p, fn(), rate)
        paths[name] = p
    return paths


class AudioManager:
    def __init__(self, app, settings):
        self.app, self.settings = app, settings
        self.listener = None
        self.snd = {}
        self.base_vol = {"shoot": 0.5, "hit": 0.7, "coin": 0.7, "flap": 0.45}
        try:
            from panda3d.core import Filename
            for name, path in ensure_sounds().items():
                fn = Filename.fromOsSpecific(str(path)).getFullpath()
                self.snd[name] = app.loader.loadMusic(fn) if name.startswith("music") else app.loader.loadSfx(fn)
            for name in ("wind", "music", *THEMES, *AMBIENCE.values()):
                if name in self.snd:
                    self.snd[name].setLoop(True)
                    self.snd[name].setVolume(0.0)
                    self.snd[name].play()
        except Exception as exc:       # audio must never stop the game launching
            print("[audio] disabled:", exc)
            self.snd = {}
        self.apply_volumes()

    def set_music_mix(self, mix):
        """mix: track name -> 0..1 (the region weights). Tracks fade smoothly as you cross borders."""
        self.mix = mix
        self.apply_volumes()

    def set_ambience_mix(self, weights):
        """weights: region id -> 0..1. Each kingdom has its own ambience loop, faded by position."""
        self.amb_mix = {AMBIENCE[k]: v for k, v in weights.items() if k in AMBIENCE}
        self.apply_volumes()

    def apply_volumes(self):
        s = self.settings
        amb = getattr(self, "amb_mix", {"amb_hub": 1.0})
        for name in AMBIENCE.values():
            if name in self.snd:
                self.snd[name].setVolume(s["master"] * s["env"] * 0.5 * amb.get(name, 0.0))
        mix = getattr(self, "mix", {"music": 1.0})
        for name, snd in self.snd.items():
            if name.startswith("music"):
                snd.setVolume(s["master"] * s["music"] * 0.9 * mix.get(name, 0.0))

    def play(self, name, pos=None, vol=1.0):
        snd = self.snd.get(name)
        if not snd:
            return
        v = self.base_vol.get(name, 0.5) * vol * self.settings["master"] * self.settings["sfx"]
        if pos is not None and self.listener is not None:
            dist = (pos - self.listener).length()
            v *= max(0.0, 1.0 - dist / 260.0)
        if v <= 0.01:
            return
        snd.setVolume(v)
        snd.play()

    def update(self, speed, in_game):
        wind = self.snd.get("wind")
        if wind:
            k = min(1.0, speed / 70.0) if in_game else 0.25
            wind.setVolume(self.settings["master"] * self.settings["env"] * (0.1 + 0.9 * k) * 0.8)
            wind.setPlayRate(0.8 + 0.5 * k)
