extends Node
## Fully procedural audio: every sound effect and every music loop is synthesised at runtime,
## so the game ships with zero audio files and works completely offline.

const RATE := 22050
const MUSIC := {
	"menu":   {"root": 57, "scale": [0, 3, 5, 7, 10], "bpm": 96,  "wave": 0},
	"day":    {"root": 60, "scale": [0, 2, 4, 7, 9],  "bpm": 128, "wave": 3},
	"night":  {"root": 55, "scale": [0, 3, 5, 7, 10], "bpm": 118, "wave": 1},
	"moon":   {"root": 52, "scale": [0, 2, 5, 7, 9],  "bpm": 100, "wave": 0},
	"sun":    {"root": 50, "scale": [0, 1, 4, 5, 7],  "bpm": 140, "wave": 2},
	"cosmic": {"root": 53, "scale": [0, 2, 3, 7, 8],  "bpm": 124, "wave": 3},
}

var sounds: Dictionary = {}
var players: Array = []
var music_player: AudioStreamPlayer
var music_cache: Dictionary = {}
var current_music := ""
var _pi := 0

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for n in ["Music", "SFX"]:
		if AudioServer.get_bus_index(n) == -1:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, n)
	for i in 14:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		add_child(p)
		players.append(p)
	music_player = AudioStreamPlayer.new()
	music_player.bus = "Music"
	add_child(music_player)
	_build_sounds()
	apply_volumes()

func apply_volumes() -> void:
	if not Save or Save.data.is_empty():
		return
	var s: Dictionary = Save.data.settings
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(0.0001, float(s.master))))
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("Music"), linear_to_db(maxf(0.0001, float(s.music))))
	AudioServer.set_bus_volume_db(AudioServer.get_bus_index("SFX"), linear_to_db(maxf(0.0001, float(s.sfx))))

func play(name: String, pitch: float = 1.0, vol_db: float = 0.0) -> void:
	if not sounds.has(name):
		return
	var p: AudioStreamPlayer = players[_pi]
	_pi = (_pi + 1) % players.size()
	p.stream = sounds[name]
	p.pitch_scale = pitch
	p.volume_db = vol_db
	p.play()

func play_music(id: String) -> void:
	if id == current_music and music_player.playing:
		return
	current_music = id
	if not music_cache.has(id):
		music_cache[id] = _make_music(MUSIC[id], hash(id))
	music_player.stream = music_cache[id]
	music_player.play()

func stop_music() -> void:
	music_player.stop()
	current_music = ""

# ---------------------------------------------------------------- synthesis
func _wav(buf: PackedFloat32Array, rate: int = RATE, loop: bool = false) -> AudioStreamWAV:
	var bytes := PackedByteArray()
	bytes.resize(buf.size() * 2)
	for i in buf.size():
		bytes.encode_s16(i * 2, int(clampf(buf[i], -1.0, 1.0) * 32000.0))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = rate
	w.stereo = false
	w.data = bytes
	if loop:
		w.loop_mode = AudioStreamWAV.LOOP_FORWARD
		w.loop_begin = 0
		w.loop_end = buf.size()
	return w

func _tone(dur: float, f0: float, f1: float, wave: int = 0, vol: float = 0.5, decay: float = 3.0, noise: float = 0.0, rate: int = RATE) -> PackedFloat32Array:
	var n := int(dur * rate)
	var out := PackedFloat32Array()
	out.resize(n)
	var ph := 0.0
	for i in n:
		var t := float(i) / float(n)
		ph += lerpf(f0, f1, t) / float(rate)
		var s := 0.0
		match wave:
			0: s = sin(ph * TAU)
			1: s = 1.0 if fmod(ph, 1.0) < 0.5 else -1.0
			2: s = fmod(ph, 1.0) * 2.0 - 1.0
			_: s = absf(fmod(ph, 1.0) * 4.0 - 2.0) - 1.0
		if noise > 0.0:
			s = lerpf(s, randf() * 2.0 - 1.0, noise)
		out[i] = s * vol * exp(-decay * t) * minf(1.0, float(i) / 60.0)
	return out

func _cat(arrs: Array) -> PackedFloat32Array:
	var out := PackedFloat32Array()
	for a in arrs:
		out.append_array(a)
	return out

func _add(dst: PackedFloat32Array, src: PackedFloat32Array, off: int) -> void:
	var n := mini(src.size(), dst.size() - off)
	for i in n:
		dst[off + i] += src[i]

func _build_sounds() -> void:
	sounds["shoot"] = _wav(_tone(0.11, 1150, 420, 1, 0.22, 5.0))
	sounds["ebolt"] = _wav(_tone(0.16, 380, 170, 2, 0.22, 4.0))
	sounds["hit"] = _wav(_tone(0.22, 170, 60, 1, 0.5, 5.0, 0.6))
	sounds["explode"] = _wav(_tone(0.55, 230, 40, 2, 0.6, 4.5, 0.85))
	sounds["bigboom"] = _wav(_tone(1.3, 170, 28, 2, 0.75, 2.4, 0.9))
	sounds["dead"] = _wav(_tone(1.0, 320, 30, 2, 0.6, 2.5, 0.5))
	sounds["coin"] = _wav(_cat([_tone(0.05, 1300, 1300, 0, 0.3, 1.0), _tone(0.12, 1950, 1950, 0, 0.3, 4.0)]))
	sounds["power"] = _wav(_cat([_tone(0.07, 523, 523, 1, 0.25, 1.5), _tone(0.07, 659, 659, 1, 0.25, 1.5), _tone(0.07, 784, 784, 1, 0.25, 1.5), _tone(0.16, 1047, 1047, 1, 0.25, 3.0)]))
	sounds["shield"] = _wav(_tone(0.35, 180, 760, 0, 0.4, 2.0))
	sounds["shield_hit"] = _wav(_tone(0.18, 900, 500, 3, 0.4, 6.0))
	sounds["boost"] = _wav(_tone(0.5, 120, 420, 2, 0.3, 1.5, 0.5))
	sounds["warn"] = _wav(_cat([_tone(0.18, 880, 880, 1, 0.3, 1.0), _tone(0.18, 660, 660, 1, 0.3, 1.0), _tone(0.18, 880, 880, 1, 0.3, 1.0), _tone(0.18, 660, 660, 1, 0.3, 1.0), _tone(0.18, 880, 880, 1, 0.3, 1.0), _tone(0.3, 660, 660, 1, 0.3, 3.0)]))
	sounds["click"] = _wav(_tone(0.05, 900, 700, 1, 0.22, 8.0))
	sounds["lock"] = _wav(_tone(0.15, 200, 150, 1, 0.3, 6.0))
	sounds["buy"] = _wav(_cat([_tone(0.08, 440, 440, 3, 0.3, 2.0), _tone(0.08, 660, 660, 3, 0.3, 2.0), _tone(0.2, 880, 880, 3, 0.3, 3.0)]))

func _make_music(m: Dictionary, seed_val: int) -> AudioStreamWAV:
	var rate := 16000
	var step := 60.0 / float(m.bpm) / 2.0
	var steps := 32
	var n := int(step * steps * rate)
	var buf := PackedFloat32Array()
	buf.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val
	var scale: Array = m.scale
	var degs: Array = []
	for i in 8:
		degs.append(rng.randi_range(0, scale.size() * 2 - 1))
	var prog := [0, -4, -2, -5]
	for s in steps:
		var off := int(s * step * rate)
		var bar: int = s / 8
		var base: int = int(m.root) + int(prog[bar])
		if s % 4 == 0:
			_add(buf, _tone(0.14, 130, 45, 0, 0.55, 6.0, 0.0, rate), off)
		if s % 2 == 1:
			_add(buf, _tone(0.04, 6000, 6000, 1, 0.07, 9.0, 0.95, rate), off)
		if s % 2 == 0:
			_add(buf, _tone(step * 1.8, _mtof(base - 12), _mtof(base - 12), 2, 0.17, 3.0, 0.0, rate), off)
		var idx: int = degs[s % 8]
		var note: int = base + int(scale[idx % scale.size()]) + 12 * (idx / scale.size())
		_add(buf, _tone(step * 1.5, _mtof(note), _mtof(note), int(m.wave), 0.13, 5.0, 0.0, rate), off)
		if s % 8 == 0:
			_add(buf, _tone(step * 8.0, _mtof(base + 7), _mtof(base + 7), 3, 0.07, 0.6, 0.0, rate), off)
	for i in n:
		buf[i] = tanh(buf[i] * 1.1)
	return _wav(buf, rate, true)

func _mtof(n: int) -> float:
	return 440.0 * pow(2.0, (float(n) - 69.0) / 12.0)
