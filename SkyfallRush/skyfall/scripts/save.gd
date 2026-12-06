extends Node
## Local progression + settings. Everything is stored offline in user://.

const PATH := "user://skyfall_save.json"
var data: Dictionary = {}

func _ready() -> void:
	load_data()

func _default() -> Dictionary:
	return {
		"coins": 120, "char": "ship_1", "map": "day", "mode": "endless",
		"unlocked_chars": ["ship_1", "ship_3", "ship_6"],
		"unlocked_maps": ["day"],
		"best": {}, "best_score": {}, "tutorial_done": false,
		"upgrades": {"hull": 0, "shield": 0, "boost": 0, "magnet": 0, "damage": 0}, "bosses": 0, "runs": 0, "kills": 0, "total_dist": 0.0,
		"settings": {"master": 0.8, "music": 0.55, "sfx": 0.9, "quality": 1,
			"fullscreen": false, "shake": true, "fps": false, "difficulty": 0, "bars": true}
	}

func load_data() -> void:
	data = _default()
	if FileAccess.file_exists(PATH):
		var f := FileAccess.open(PATH, FileAccess.READ)
		if f:
			var parsed = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				_merge(data, parsed)

func _merge(dst: Dictionary, src: Dictionary) -> void:
	for k in src:
		if dst.has(k) and dst[k] is Dictionary and src[k] is Dictionary:
			_merge(dst[k], src[k])
		else:
			dst[k] = src[k]

func write() -> void:
	var f := FileAccess.open(PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(data, "\t"))

func reset() -> void:
	data = _default()
	write()

func coins() -> int:
	return int(data.coins)

func add_coins(n: int) -> void:
	data.coins = coins() + n
	write()

func spend(n: int) -> bool:
	if coins() < n:
		return false
	data.coins = coins() - n
	write()
	return true

func has_char(id: String) -> bool:
	return id in data.unlocked_chars

func has_map(id: String) -> bool:
	return id in data.unlocked_maps

func unlock_char(id: String) -> void:
	if not has_char(id):
		data.unlocked_chars.append(id)
	write()

func unlock_map(id: String) -> void:
	if not has_map(id):
		data.unlocked_maps.append(id)
	write()

func best(map_id: String) -> int:
	return int(data.best.get(map_id, 0))

func best_score(map_id: String) -> int:
	return int(data.best_score.get(map_id, 0))

## Returns {"new_best": bool, "new_best_score": bool}
func record_run(map_id: String, dist: int, score: int, kills: int, bosses: int, coin_gain: int) -> Dictionary:
	var res := {"new_best": dist > best(map_id), "new_best_score": score > best_score(map_id)}
	if res.new_best:
		data.best[map_id] = dist
	if res.new_best_score:
		data.best_score[map_id] = score
	data.runs = int(data.runs) + 1
	data.kills = int(data.kills) + kills
	data.bosses = int(data.bosses) + bosses
	data.total_dist = float(data.total_dist) + dist
	data.coins = coins() + coin_gain
	write()
	return res

func setting(k: String):
	return data.settings[k]

func set_setting(k: String, v) -> void:
	data.settings[k] = v
	write()

func apply_video(vp: Viewport) -> void:
	var q := clampi(int(data.settings.quality), 0, 2)
	vp.scaling_3d_scale = [0.7, 0.85, 1.0][q]
	vp.msaa_3d = [Viewport.MSAA_DISABLED, Viewport.MSAA_DISABLED, Viewport.MSAA_2X][q]
	if bool(data.settings.fullscreen):
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
	else:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)

# ---- permanent upgrades (bought with coins)
const UPGRADES := {
	"hull":   {"name": "ARMOR PLATING", "desc": "+15% max hull per level"},
	"shield": {"name": "SHIELD CAPACITOR", "desc": "+25 shield energy per level"},
	"boost":  {"name": "THRUST TANKS", "desc": "+25 thrust energy per level"},
	"magnet": {"name": "COIN MAGNET", "desc": "Passively pulls coins from further away"},
	"damage": {"name": "PLASMA CORE", "desc": "+20% weapon damage per level"},
}
const UPGRADE_COST := [150, 300, 500, 800, 1200]

func upgrade_level(k: String) -> int:
	return int(data.upgrades.get(k, 0))

func upgrade_cost(k: String) -> int:
	var l := upgrade_level(k)
	return UPGRADE_COST[l] if l < UPGRADE_COST.size() else -1

func buy_upgrade(k: String) -> bool:
	var c := upgrade_cost(k)
	if c < 0 or not spend(c):
		return false
	data.upgrades[k] = upgrade_level(k) + 1
	write()
	return true
