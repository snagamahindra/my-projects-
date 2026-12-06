extends Node3D
const Models = preload("res://scripts/models.gd")
## Hovering enemy. Keeps pace ahead of the player, strafes, fires, then rams if it survives.

const DEFS := {
	"kite":    {"mesh": "prism",  "col": Color(0.95, 0.95, 1.0), "emit": Color(0.3, 0.6, 1.0), "e": 0.6, "hp": 3, "size": 2.0, "fire": 2.8, "amp": 7.0, "freq": 0.9, "bolt": Color(1.0, 0.6, 0.2)},
	"balloon": {"mesh": "sphere", "col": Color(1.0, 0.35, 0.35), "emit": Color(1.0, 0.2, 0.2), "e": 0.5, "hp": 4, "size": 2.4, "fire": 3.4, "amp": 4.0, "freq": 0.6, "bolt": Color(1.0, 0.4, 0.4)},
	"bat":     {"mesh": "sprite", "hp": 2, "size": 3.2, "fire": 3.0, "amp": 9.0, "freq": 1.6, "bolt": Color(0.9, 0.3, 1.0)},
	"wisp":    {"mesh": "sphere", "col": Color(0.4, 1.0, 1.0), "emit": Color(0.3, 1.0, 1.0), "e": 2.5, "hp": 2, "size": 1.4, "fire": 2.4, "amp": 10.0, "freq": 2.0, "bolt": Color(0.3, 1.0, 1.0)},
	"rover":   {"mesh": "box",    "col": Color(0.7, 0.7, 0.75), "emit": Color(0.2, 0.5, 1.0), "e": 0.8, "hp": 5, "size": 2.2, "fire": 2.6, "amp": 5.0, "freq": 0.7, "bolt": Color(0.5, 0.8, 1.0)},
	"sentry":  {"mesh": "cone",   "col": Color(0.55, 0.55, 0.62), "emit": Color(1.0, 0.3, 0.3), "e": 1.2, "hp": 4, "size": 2.4, "fire": 2.0, "amp": 3.0, "freq": 0.5, "bolt": Color(1.0, 0.3, 0.3)},
	"flare":   {"mesh": "ringed", "col": Color(1.0, 0.5, 0.1), "emit": Color(1.0, 0.4, 0.05), "e": 2.5, "hp": 5, "size": 2.4, "fire": 2.5, "amp": 6.0, "freq": 1.0, "bolt": Color(1.0, 0.5, 0.1)},
	"ember":   {"mesh": "sphere", "col": Color(1.0, 0.8, 0.2), "emit": Color(1.0, 0.6, 0.1), "e": 3.0, "hp": 2, "size": 1.3, "fire": 2.2, "amp": 11.0, "freq": 2.2, "bolt": Color(1.0, 0.8, 0.2)},
	"shard":   {"mesh": "cone",   "col": Color(0.8, 0.3, 1.0), "emit": Color(0.9, 0.2, 1.0), "e": 2.0, "hp": 3, "size": 2.2, "fire": 2.4, "amp": 8.0, "freq": 1.4, "bolt": Color(1.0, 0.3, 1.0)},
	"eye":     {"mesh": "eye",    "col": Color(0.95, 0.95, 1.0), "emit": Color(0.4, 0.7, 1.0), "e": 1.0, "hp": 6, "size": 2.6, "fire": 2.8, "amp": 5.0, "freq": 0.8, "bolt": Color(0.5, 0.9, 1.0)},
}

var g
var kind := "kite"
var def: Dictionary
var hp := 3.0
var dead := false
var key := 0
var radius := 1.6
var t := 0.0
var offset := 100.0
var base_x := 0.0
var phase := 0.0
var fire_cd := 1.5
var flash := 0.0
var visual: Node3D
var label: Label3D
var wing_sprite: Sprite3D
var bat_model = null
var passive := false
var max_hp := 1.0
var bar_bg: MeshInstance3D
var bar_fill: MeshInstance3D

func center() -> Vector3:
	return position

func setup(game, k: String, x: float, start_offset: float = 100.0) -> void:
	g = game
	kind = k
	def = DEFS[k]
	hp = float(def.hp) * (0.7 + minf(g.t / 400.0, 0.8))
	max_hp = hp
	base_x = x
	phase = randf() * TAU
	offset = start_offset
	fire_cd = randf_range(1.2, 2.4)
	radius = float(def.size) * 0.6 + 0.4
	visual = Node3D.new()
	add_child(visual)
	_build()
	position = Vector3(x, 3.0, g.player.position.z - offset)

func _mi(mesh_kind: String, scl: Vector3, col: Color, emit: Color, e: float, pos: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = g.mesh_for(mesh_kind)
	m.scale = scl
	m.position = pos
	m.material_override = g.mat_for(col, emit, e)
	visual.add_child(m)
	return m

func _build() -> void:
	var s: float = def.size
	match def.mesh:
		"sprite":
			bat_model = Models.build("bat_1", true)
			bat_model.root.scale = Vector3.ONE * (s / 3.0)
			visual.add_child(bat_model.root)
		"prism":
			var m := _mi("prism", Vector3(s * 1.5, s * 0.25, s * 1.2), def.col, def.emit, def.e)
			m.rotation.x = deg_to_rad(90)
			_mi("sphere", Vector3.ONE * s * 0.35, def.emit, def.emit, 2.0, Vector3(0, 0.2, 0.2))
		"sphere":
			_mi("sphere", Vector3.ONE * s, def.col, def.emit, def.e)
		"box":
			_mi("box", Vector3(s, s * 0.5, s * 1.1), def.col, def.emit, def.e)
			_mi("sphere", Vector3(s * 0.7, s * 0.5, s * 0.7), def.emit, def.emit, 2.0, Vector3(0, s * 0.35, 0))
		"cone":
			var m := _mi("cone", Vector3(s * 0.8, s * 1.3, s * 0.8), def.col, def.emit, def.e)
			m.rotation.x = deg_to_rad(-90)
		"ringed":
			_mi("sphere", Vector3.ONE * s * 0.8, def.col, def.emit, def.e)
			var r := _mi("torus", Vector3.ONE * s * 1.1, def.emit, def.emit, 2.0)
			r.rotation.x = deg_to_rad(70)
		"eye":
			_mi("sphere", Vector3.ONE * s, def.col, def.emit, def.e)
			_mi("sphere", Vector3.ONE * s * 0.45, Color(0.1, 0.1, 0.2), def.emit, 2.5, Vector3(0, 0, s * 0.42))
	label = Label3D.new()
	label.text = OS.get_keycode_string(key) if key != 0 else ""
	label.font_size = 72
	label.pixel_size = 0.01
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = true
	label.shaded = false
	label.modulate = Color(1.0, 0.95, 0.3)
	label.outline_modulate = Color(0, 0, 0, 1)
	label.outline_size = 28
	label.render_priority = 10
	label.position = Vector3(0, radius + 1.5, 0)
	add_child(label)
	if Save.setting("bars"):
		var q := QuadMesh.new()
		q.size = Vector2(2.6, 0.26)
		bar_bg = MeshInstance3D.new()
		bar_bg.mesh = q
		bar_bg.material_override = g.bar_mat(Color(0, 0, 0, 0.75))
		bar_bg.position = Vector3(0, radius + 0.55, 0)
		add_child(bar_bg)
		var q2 := QuadMesh.new()
		q2.size = Vector2(2.5, 0.16)
		bar_fill = MeshInstance3D.new()
		bar_fill.mesh = q2
		bar_fill.material_override = g.bar_mat(Color(1.0, 0.3, 0.3, 1.0))
		bar_fill.position = Vector3(0, radius + 0.55, 0.03)
		add_child(bar_fill)

func set_key(k: int) -> void:
	key = k
	label.text = OS.get_keycode_string(k)

func _update_bar() -> void:
	if bar_fill:
		var f := clampf(hp / max_hp, 0.0, 1.0)
		bar_fill.scale = Vector3(maxf(f, 0.001), 1, 1)
		bar_fill.position.x = -(1.0 - f) * 1.25
		bar_fill.scale.x = maxf(f, 0.001)

func hit(d: float) -> void:
	hp -= d
	flash = 1.0
	_update_bar()
	if hp <= 0.0 and not dead:
		dead = true
		g.kill_enemy(self)

func tick(dt: float) -> void:
	t += dt
	flash = maxf(0.0, flash - dt * 5.0)
	var rate := 4.5 if offset > 28.0 else 15.0
	if passive:
		rate = 6.0 if offset > 52.0 else 0.0
	offset -= rate * dt
	var x := clampf(base_x + sin(t * float(def.freq) + phase) * float(def.amp), -14.0, 14.0)
	var y := 2.6 + sin(t * 2.0 + phase) * 0.7
	position = Vector3(x, y, g.player.position.z - offset)
	visual.scale = Vector3.ONE * (1.0 + flash * 0.25)
	if bat_model != null:
		Models.flap(bat_model, t * 11.0 + phase)
	else:
		visual.rotation.y += dt * 1.5
	label.scale = Vector3.ONE * (0.8 + clampf(offset / 45.0, 0.0, 2.6))
	fire_cd -= dt
	if passive:
		return
	if fire_cd <= 0.0 and offset > 16.0 and offset < 95.0:
		fire_cd = float(def.fire) * 1.35 * randf_range(0.8, 1.2) * (1.0 - g.diff() * 0.3)
		var lead: Vector3 = g.player.position + Vector3(g.pvx * 0.35, 0, 0)
		var dir: Vector3 = (lead - position).normalized()
		g.fire_enemy_bolt(position + Vector3(0, 0, 1), dir * (26.0 + g.diff() * 14.0), 8.0, def.bolt)
	if offset < -14.0:
		dead = true
		g.drop_enemy(self)
