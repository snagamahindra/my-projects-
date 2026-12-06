extends Node3D
const Models = preload("res://scripts/models.gd")
## Map bosses. Three phases: aimed fans -> + bolt walls with a gap -> + summoned minions.

const DEFS := {
	"sky_warden":      {"name": "SKY WARDEN", "hp": 110.0},
	"solar_titan":     {"name": "SOLAR TITAN", "hp": 150.0},
	"lunar_colossus":  {"name": "LUNAR COLOSSUS", "hp": 140.0},
	"night_matriarch": {"name": "NIGHT MATRIARCH", "hp": 130.0},
	"cosmic_cube":     {"name": "THE COSMIC CUBE", "hp": 180.0},
}

var g
var id := ""
var boss_name := ""
var hp := 100.0
var max_hp := 100.0
var dead := false
var key := 0
var label: Label3D
var t := 0.0
var offset := 160.0
var radius := 6.5
var fire_cd := 2.0
var wall_cd := 6.0
var minion_cd := 9.0
var phase := 1
var flash := 0.0
var body: Node3D
var spinners: Array = []
var arriving := true
var bat_models: Array = []

func center() -> Vector3:
	return position

func setup(game, boss_id: String, hp_scale: float) -> void:
	g = game
	id = boss_id
	boss_name = DEFS[id].name
	max_hp = float(DEFS[id].hp) * hp_scale
	hp = max_hp
	body = Node3D.new()
	add_child(body)
	_build()
	label = Label3D.new()
	label.font_size = 96
	label.pixel_size = 0.012
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = true
	label.shaded = false
	label.modulate = Color(1.0, 0.95, 0.3)
	label.outline_modulate = Color(0, 0, 0, 1)
	label.outline_size = 32
	label.render_priority = 10
	label.position = Vector3(0, radius + 2.0, 0)
	label.scale = Vector3.ONE * 2.2
	add_child(label)
	position = Vector3(0, 8, g.player.position.z - offset)

func set_key(k: int) -> void:
	key = k
	label.text = OS.get_keycode_string(k)

func _mi(kind: String, scl: Vector3, col: Color, emit: Color, e: float, pos: Vector3 = Vector3.ZERO, parent: Node3D = null) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = g.mesh_for(kind)
	m.scale = scl
	m.position = pos
	m.material_override = g.mat_for(col, emit, e)
	(parent if parent else body).add_child(m)
	return m

func _spin(n: Node3D, axis: Vector3, speed: float) -> void:
	spinners.append([n, axis, speed])

func _sprite(file: String, size: float, parent: Node3D = null) -> Sprite3D:
	var sp := Sprite3D.new()
	sp.texture = g.chars_tex(file)
	sp.pixel_size = size / 256.0
	sp.shaded = false
	sp.transparent = true
	sp.double_sided = true
	(parent if parent else body).add_child(sp)
	return sp

func _build() -> void:
	match id:
		"sky_warden":
			_mi("sphere", Vector3.ONE * 6.0, Color(0.95, 0.97, 1.0), Color(0.3, 0.6, 1.0), 0.5)
			_mi("box", Vector3(18, 0.8, 4.5), Color(0.85, 0.9, 1.0), Color(0.3, 0.6, 1.0), 0.6, Vector3(0, 0, 1))
			_mi("sphere", Vector3.ONE * 2.2, Color(0.4, 0.8, 1.0), Color(0.3, 0.8, 1.0), 3.5, Vector3(0, 0, 2.8))
			for sx in [-7.5, 7.5]:
				var prop := _mi("cyl", Vector3(3.6, 0.15, 3.6), Color(0.7, 0.9, 1.0), Color(0.4, 0.8, 1.0), 1.5, Vector3(sx, 0.6, 2.2))
				_spin(prop, Vector3.UP, 18.0)
			radius = 6.5
		"solar_titan":
			_mi("sphere", Vector3.ONE * 8.0, Color(1.0, 0.5, 0.1), Color(1.0, 0.35, 0.05), 2.4)
			var ring := _mi("torus", Vector3.ONE * 15.0, Color(1.0, 0.8, 0.3), Color(1.0, 0.6, 0.1), 2.5)
			ring.rotation.x = deg_to_rad(80)
			_spin(ring, Vector3(0, 0, 1), 1.2)
			var orbit := Node3D.new()
			body.add_child(orbit)
			for i in 6:
				var a := TAU * float(i) / 6.0
				var sp := _mi("cone", Vector3(1.6, 4.5, 1.6), Color(0.2, 0.05, 0.02), Color(1, 0.3, 0.05), 2.0, Vector3(cos(a) * 7.0, sin(a) * 7.0, 0), orbit)
				sp.rotation.z = a - PI / 2.0
			_spin(orbit, Vector3(0, 0, 1), -1.6)
			radius = 7.5
		"lunar_colossus":
			_mi("sphere", Vector3.ONE * 9.0, Color(0.62, 0.62, 0.68), Color(0.1, 0.2, 0.4), 0.3)
			for i in 6:
				var a := TAU * float(i) / 6.0
				_mi("sphere", Vector3(2.4, 2.4, 1.0), Color(0.35, 0.35, 0.4), Color(0, 0, 0), 0.0, Vector3(cos(a) * 3.4, sin(a) * 3.0, 3.6))
			for sx in [-5.5, 5.5]:
				var c := _mi("cyl", Vector3(1.6, 6.0, 1.6), Color(0.45, 0.45, 0.5), Color(0.2, 0.5, 1.0), 1.0, Vector3(sx, -2.5, 3.0))
				c.rotation.x = deg_to_rad(90)
			var core := _mi("sphere", Vector3.ONE * 2.6, Color(0.5, 0.8, 1.0), Color(0.3, 0.7, 1.0), 4.0, Vector3(0, 0, 4.4))
			_spin(core, Vector3.UP, 3.0)
			radius = 8.0
		"night_matriarch":
			var big := Models.build("bat_1", true)
			big.root.scale = Vector3.ONE * 5.2
			body.add_child(big.root)
			bat_models.append(big)
			_mi("sphere", Vector3.ONE * 2.2, Color(1.0, 0.2, 0.3), Color(1.0, 0.1, 0.2), 3.0, Vector3(0, -3.2, 0.5))
			var orbit := Node3D.new()
			body.add_child(orbit)
			for i in 4:
				var a2 := TAU * float(i) / 4.0
				var sm := Models.build("bat_1", true)
				sm.root.scale = Vector3.ONE * 1.4
				sm.root.position = Vector3(cos(a2) * 11.0, sin(a2) * 6.0, 1.0)
				orbit.add_child(sm.root)
				bat_models.append(sm)
			_spin(orbit, Vector3(0, 0, 1), 0.9)
			radius = 8.5
		"cosmic_cube":
			var cm := Models.build("cube", true)
			cm.root.scale = Vector3.ONE * 5.2
			body.add_child(cm.root)
			_spin(cm.spin, Vector3(0, 0, 1), 0.5)
			for i in 3:
				var r := _mi("torus", Vector3.ONE * (14.0 + i * 3.5), Color(0.4, 0.9, 1.0), Color(0.3 + i * 0.3, 0.9 - i * 0.3, 1.0), 3.0)
				r.rotation = Vector3(randf() * PI, randf() * PI, 0)
				_spin(r, Vector3(randf(), randf(), randf()).normalized(), 0.8 + i * 0.4)
			var orbit := Node3D.new()
			body.add_child(orbit)
			for i in 5:
				var a := TAU * float(i) / 5.0
				_mi("cone", Vector3(1.8, 3.6, 1.8), Color(0.2, 0.1, 0.4), Color(1.0, 0.3, 0.9), 3.0, Vector3(cos(a) * 9.0, sin(a) * 9.0, 0), orbit)
			_spin(orbit, Vector3(0, 0, 1), -1.1)
			radius = 8.0

func hit(d: float) -> void:
	hp -= d
	flash = 1.0
	if hp <= 0.0 and not dead:
		dead = true
		g.on_boss_killed(self)

func tick(dt: float) -> void:
	t += dt
	flash = maxf(0.0, flash - dt * 5.0)
	arriving = offset > 62.0
	offset = move_toward(offset, 58.0, 24.0 * dt)
	var pz: float = g.player.position.z
	position = Vector3(sin(t * 0.55) * (7.0 + phase * 2.5), 8.0 + sin(t * 1.1) * 1.2, pz - offset)
	for s in spinners:
		s[0].rotate(s[1], s[2] * dt)
	var bi := 0
	for md in bat_models:
		Models.flap(md, t * (4.0 + bi) + bi)
		bi += 1
	body.scale = Vector3.ONE * (1.0 + flash * 0.05)
	phase = 1 if hp > max_hp * 0.6 else (2 if hp > max_hp * 0.3 else 3)
	if arriving:
		return
	fire_cd -= dt
	if fire_cd <= 0.0:
		fire_cd = [1.5, 1.1, 0.85][phase - 1]
		_fan()
	if phase >= 2:
		wall_cd -= dt
		if wall_cd <= 0.0:
			wall_cd = 6.0
			_wall()
	if phase >= 3:
		minion_cd -= dt
		if minion_cd <= 0.0:
			minion_cd = 9.0
			var kinds: Array = g.map.enemies
			g.spawn_enemy(kinds[randi() % kinds.size()], randf_range(-10, 10), 70.0)
	label.scale = Vector3.ONE * 2.2

func _fan() -> void:
	var n := 3 if phase == 1 else 5
	var origin := position + Vector3(0, -1.5, 3.0)
	var target: Vector3 = g.player.position + Vector3(g.pvx * 0.4, 0, 0)
	var base := (target - origin).normalized()
	for i in n:
		var a := deg_to_rad((float(i) - float(n - 1) * 0.5) * 9.0)
		g.fire_enemy_bolt(origin, base.rotated(Vector3.UP, a) * 34.0, 10.0, Color(1.0, 0.35, 0.3))
	Sfx.play("ebolt", 0.7, -4)

func _wall() -> void:
	var gap := randi() % 8
	var z := position.z + 4.0
	for i in 9:
		if i == gap or i == gap + 1:
			continue
		var x := -16.0 + float(i) * 3.6
		g.fire_enemy_bolt(Vector3(x, g.PLAYER_Y, z), Vector3(0, 0, 30.0), 12.0, Color(1.0, 0.5, 0.2))
	g.hud.alert("DODGE THE WALL!", Color(1, 0.7, 0.2), 1.2)
