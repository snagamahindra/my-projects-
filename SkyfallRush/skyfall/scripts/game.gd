extends Node3D
## Core gameplay: endless forward flight, procedural obstacles, combat, power-ups, bosses.
## All collision is analytic (AABB / sphere / segment tests) so there are no physics bodies,
## and projectiles are pooled -> stable frame-rate even in busy fights.

signal exit_requested(action: String)

const Maps = preload("res://scripts/maps.gd")
const Chars = preload("res://scripts/chars.gd")
const EnemyS = preload("res://scripts/enemy.gd")
const BossS = preload("res://scripts/boss.gd")
const HudS = preload("res://scripts/hud.gd")
const BoltS = preload("res://scripts/bolt.gd")
const PickupS = preload("res://scripts/pickup.gd")
const ObstacleS = preload("res://scripts/obstacle.gd")
const UIS = preload("res://scripts/ui.gd")

# Shooting keys: every letter EXCEPT A, S, D, E, Q (those are flight controls).
const SHOOT_KEYS := [KEY_W, KEY_R, KEY_T, KEY_Y, KEY_U, KEY_I, KEY_O, KEY_P, KEY_F, KEY_G, KEY_H,
	KEY_J, KEY_K, KEY_L, KEY_Z, KEY_X, KEY_C, KEY_V, KEY_B, KEY_N, KEY_M]
const TRACK_HALF := 15.0
const PLAYER_Y := 1.7
const SPAWN_AHEAD := 240.0
const CharRigS = preload("res://scripts/charrig.gd")
const PU_TIME := {"rapid": 10.0, "triple": 12.0, "magnet": 12.0, "x2": 15.0, "slowmo": 6.0, "aegis": 6.0}
const TUT_STEPS := [
	"Move with A / D (or the arrow keys) - fly left and right",
	"Roll with Q / E - tilt sideways to slip through narrow gaps",
	"Hold SPACE for the shield - it blocks shots and smashes obstacles",
	"Hold SHIFT to thrust (uses energy).  S slows you down",
	"Hold LEFT MOUSE to shoot - aim the crosshair at the target",
	"Every enemy shows a letter above it - press that key to hit it!",
	"Grab coins and power-ups. Bosses appear at random. Good luck, pilot!",
]

# run parameters (set by setup)
var map_id := "day"
var map: Dictionary
var mode := "endless"
var char_data: Dictionary
var god_mode := false
var auto_fire := false
var time_limit := 120.0

# nodes
var player: Node3D
var tilt: Node3D
var rollnode: Node3D
var rig
var shield_mat: StandardMaterial3D
var shield_mesh: MeshInstance3D
var cam: Camera3D
var sun_light: DirectionalLight3D
var ground: MeshInstance3D
var hud
var ui_layer: CanvasLayer
var overlay: Control

# state
var state := "play"
var paused := false
var t := 0.0
var dead_t := 0.0
var results_shown := false
var quality := 1
var speed := 0.0
var dist := 0.0
var px := 0.0
var pvx := 0.0
var roll := 0.0
var hull := 100.0
var hull_max := 100.0
var shield_e := 100.0
var shield_on := false
var shield_locked := false
var was_shield := false
var boost_e := 100.0
var boost_on := false
var boost_locked := false
var boost_delay := 0.0
var invuln := 0.0
var flash_red := 0.0
var shake := 0.0
var score := 0
var kills := 0
var run_coins := 0
var bosses_killed := 0
var coin_combo := 0
var coin_combo_t := 0.0
var fire_cd := 0.0
var key_cd: Dictionary = {}
var pu := {"rapid": 0.0, "triple": 0.0, "magnet": 0.0, "x2": 0.0, "slowmo": 0.0, "aegis": 0.0}
var shield_max := 100.0
var boost_max := 100.0
var dmg_player := 1.0
var passive_magnet := 0.0
var diff_level := 0
var since_hit := 0.0
var tut_on := false
var tut_step := 0
var tut_acc := 0.0
var tut_minx := 0.0
var tut_maxx := 0.0
var tut_wait := 0.0
var tut_spawned := false
var tut_kill_base := 0
var scenery: Array = []
var scen_next := -60.0
var _lp: Dictionary = {}

var obstacles: Array = []
var enemies: Array = []
var pickups: Array = []
var bolts: Array = []
var pool_p: Array = []
var pool_e: Array = []
var boss = null
var spawned_to := 140.0
var enemy_timer := 26.0
var pickup_timer := 6.0
var boss_at := 1400.0
var boss_warn := 0.0
var key_free: Array = []
var key_map: Dictionary = {}
var burst_count := 0

var _meshes: Dictionary = {}
var _mats: Dictionary = {}
var _tex: Dictionary = {}
var _burst_meshes: Dictionary = {}

func setup(p_map: String, p_mode: String, p_char: String) -> void:
	map_id = p_map
	mode = p_mode
	map = Maps.MAPS[p_map]
	char_data = Chars.get_char(p_char)

# ------------------------------------------------------------------ shared resources
func mesh_for(kind: String) -> Mesh:
	if _meshes.has(kind):
		return _meshes[kind]
	var m: Mesh
	match kind:
		"box": m = BoxMesh.new()
		"cyl":
			var c := CylinderMesh.new()
			c.top_radius = 0.5
			c.bottom_radius = 0.5
			c.height = 1.0
			c.radial_segments = 10
			c.rings = 1
			m = c
		"cone":
			var c := CylinderMesh.new()
			c.top_radius = 0.0
			c.bottom_radius = 0.5
			c.height = 1.0
			c.radial_segments = 8
			c.rings = 1
			m = c
		"prism": m = PrismMesh.new()
		"sphere":
			var s := SphereMesh.new()
			s.radius = 0.5
			s.height = 1.0
			s.radial_segments = 14
			s.rings = 7
			m = s
		"torus":
			var tm := TorusMesh.new()
			tm.inner_radius = 0.42
			tm.outer_radius = 0.5
			tm.rings = 20
			tm.ring_segments = 8
			m = tm
		"pyr":
			var c2 := CylinderMesh.new()
			c2.top_radius = 0.0
			c2.bottom_radius = 0.5
			c2.height = 1.0
			c2.radial_segments = 4
			c2.rings = 1
			m = c2
		"obelisk":
			var c3 := CylinderMesh.new()
			c3.top_radius = 0.22
			c3.bottom_radius = 0.5
			c3.height = 1.0
			c3.radial_segments = 4
			c3.rings = 1
			m = c3
		"hex":
			var c4 := CylinderMesh.new()
			c4.top_radius = 0.42
			c4.bottom_radius = 0.5
			c4.height = 1.0
			c4.radial_segments = 6
			c4.rings = 1
			m = c4
		_: m = BoxMesh.new()
	_meshes[kind] = m
	return m

func mat_for(col: Color, emit: Color, energy: float = 1.0, unshaded: bool = false) -> StandardMaterial3D:
	var k := "%s|%s|%s|%s" % [col.to_html(), emit.to_html(), energy, unshaded]
	if _mats.has(k):
		return _mats[k]
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.roughness = 0.6
	if energy > 0.0:
		m.emission_enabled = true
		m.emission = emit
		m.emission_energy_multiplier = energy
	if unshaded:
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mats[k] = m
	return m

func lp_mat(bot: Color, top: Color, emit: Color, energy: float) -> ShaderMaterial:
	var k := "%s|%s|%s|%s" % [bot.to_html(), top.to_html(), emit.to_html(), energy]
	if _lp.has(k):
		return _lp[k]
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/lowpoly.gdshader")
	m.set_shader_parameter("col_bottom", bot)
	m.set_shader_parameter("col_top", top)
	m.set_shader_parameter("emit_color", emit)
	m.set_shader_parameter("emit_energy", energy)
	_lp[k] = m
	return m

func bar_mat(col: Color) -> StandardMaterial3D:
	var k := "bar" + col.to_html()
	if _mats.has(k):
		return _mats[k]
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.billboard_keep_scale = true
	m.no_depth_test = true
	m.albedo_color = col
	m.render_priority = 5
	_mats[k] = m
	return m

func chars_tex(id: String) -> Texture2D:
	if not _tex.has(id):
		_tex[id] = Chars.tex(id)
	return _tex[id]

func diff() -> float:
	return clampf(t / 300.0 + dist / 12000.0, 0.0, 1.0)

# ------------------------------------------------------------------ build
func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	randomize()
	quality = clampi(int(Save.setting("quality")), 0, 2)
	hull_max = float(char_data.hull) * (1.0 + 0.15 * Save.upgrade_level("hull"))
	hull = hull_max
	shield_max = 100.0 + 25.0 * Save.upgrade_level("shield")
	boost_max = 100.0 + 25.0 * Save.upgrade_level("boost")
	shield_e = shield_max
	boost_e = boost_max
	dmg_player = 1.0 + 0.2 * Save.upgrade_level("damage")
	passive_magnet = 5.0 * Save.upgrade_level("magnet")
	diff_level = clampi(int(Save.setting("difficulty")), 0, 2)
	key_free = SHOOT_KEYS.duplicate()
	_build_environment()
	_build_ground()
	_build_player()
	_build_camera()
	_build_fx()
	_build_ui()
	match mode:
		"boss_rush": boss_at = 120.0
		"time_attack": boss_at = 1400.0
		_: boss_at = randf_range(2400.0, 3400.0)
	Sfx.play_music(map_id)
	Input.mouse_mode = Input.MOUSE_MODE_CONFINED_HIDDEN
	speed = 24.0
	if mode == "tutorial":
		tut_on = true
		mode = "endless"
	elif mode == "endless" and not bool(Save.data.tutorial_done):
		tut_on = true
	_scenery_update(0.0)
	hud.msg("%s  -  %s" % [map.name, map.tag], map.ui)
	if mode == "boss_rush":
		hud.msg("BOSS RUSH: bosses arrive back to back!", Color(1, 0.6, 0.3))
	elif mode == "time_attack":
		hud.msg("TIME ATTACK: score as much as you can in %d s" % int(time_limit), Color(1, 0.9, 0.4))

func _build_environment() -> void:
	var sm := ShaderMaterial.new()
	sm.shader = load("res://shaders/sky.gdshader")
	sm.set_shader_parameter("top_color", map.sky_top)
	sm.set_shader_parameter("horizon_color", map.sky_hor)
	sm.set_shader_parameter("bottom_color", map.sky_bot)
	sm.set_shader_parameter("star_amount", map.stars)
	sm.set_shader_parameter("nebula_amount", map.nebula)
	sm.set_shader_parameter("nebula_a", map.neb_a)
	sm.set_shader_parameter("nebula_b", map.neb_b)
	sm.set_shader_parameter("body_dir", map.body_dir)
	sm.set_shader_parameter("body_color", map.body_col)
	sm.set_shader_parameter("body_size", map.body_size)
	var sky := Sky.new()
	sky.sky_material = sm
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = map.ambient
	env.ambient_light_energy = map.amb_energy
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.fog_enabled = true
	env.fog_light_color = map.fog
	env.fog_density = map.fog_density
	env.fog_sky_affect = 0.25
	env.glow_enabled = quality >= 1
	env.glow_intensity = 0.7
	env.glow_bloom = 0.04
	env.glow_hdr_threshold = 1.1
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.28
	env.adjustment_contrast = 1.08
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	sun_light = DirectionalLight3D.new()
	sun_light.light_color = map.light_col
	sun_light.light_energy = map.light_energy
	sun_light.shadow_enabled = false
	sun_light.basis = Basis.looking_at(Vector3(0.35, -0.8, -0.5).normalized(), Vector3.UP)
	add_child(sun_light)

func _build_ground() -> void:
	var pm := PlaneMesh.new()
	pm.size = Vector2(260.0, 560.0)
	ground = MeshInstance3D.new()
	ground.mesh = pm
	var sm := ShaderMaterial.new()
	sm.shader = load("res://shaders/ground.gdshader")
	sm.set_shader_parameter("base_color", map.ground)
	sm.set_shader_parameter("base_color2", map.ground2)
	sm.set_shader_parameter("line_color", map.line)
	sm.set_shader_parameter("glow_color", map.glow)
	sm.set_shader_parameter("style", int(map.ground_style))
	ground.material_override = sm
	ground.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(ground)

func _build_player() -> void:
	player = Node3D.new()
	add_child(player)
	tilt = Node3D.new()
	tilt.rotation.x = 0.0
	player.add_child(tilt)
	rollnode = Node3D.new()
	tilt.add_child(rollnode)
	rig = CharRigS.new()
	rollnode.add_child(rig)
	rig.setup(char_data, chars_tex(char_data.id))
	# soft ground shadow
	var shadow := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(3.4, 3.4)
	shadow.mesh = qm
	shadow.rotation.x = deg_to_rad(-90)
	shadow.position = Vector3(0, -PLAYER_Y + 0.04, 0)
	var gt := GradientTexture2D.new()
	var grad := Gradient.new()
	grad.set_color(0, Color(0, 0, 0, 0.55))
	grad.set_color(1, Color(0, 0, 0, 0.0))
	gt.gradient = grad
	gt.fill = GradientTexture2D.FILL_RADIAL
	gt.fill_from = Vector2(0.5, 0.5)
	gt.fill_to = Vector2(1.0, 0.5)
	var smat := StandardMaterial3D.new()
	smat.albedo_texture = gt
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	shadow.material_override = smat
	player.add_child(shadow)
	# shield bubble
	shield_mesh = MeshInstance3D.new()
	var sm := SphereMesh.new()
	sm.radius = 2.2
	sm.height = 4.4
	shield_mesh.mesh = sm
	var shm := StandardMaterial3D.new()
	shm.albedo_color = Color(0.3, 0.8, 1.0, 0.22)
	shm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	shm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	shm.cull_mode = BaseMaterial3D.CULL_DISABLED
	shield_mesh.material_override = shm
	shield_mat = shm
	shield_mesh.visible = false
	player.add_child(shield_mesh)
	# light
	var l := OmniLight3D.new()
	l.light_color = char_data.trail
	l.light_energy = 1.6
	l.omni_range = 14.0
	l.position = Vector3(0, 0, 1.5)
	player.add_child(l)

func _build_camera() -> void:
	cam = Camera3D.new()
	cam.fov = 72.0
	cam.near = 0.1
	cam.far = 700.0
	add_child(cam)
	cam.position = Vector3(0, PLAYER_Y + 3.4, 9.5)
	cam.current = true

func _build_fx() -> void:
	# engine trail
	var tr := CPUParticles3D.new()
	tr.amount = [20, 34, 50][quality]
	tr.lifetime = 0.45
	tr.local_coords = false
	tr.direction = Vector3(0, 0, 1)
	tr.spread = 10.0
	tr.initial_velocity_min = 4.0
	tr.initial_velocity_max = 8.0
	tr.gravity = Vector3.ZERO
	tr.scale_amount_min = 0.6
	tr.scale_amount_max = 1.2
	tr.mesh = _burst_mesh(char_data.trail)
	tr.position = Vector3(0, -0.2, 1.4)
	var cr := Gradient.new()
	cr.set_color(0, Color(1, 1, 1, 1))
	cr.set_color(1, Color(1, 1, 1, 0))
	tr.color_ramp = cr
	player.add_child(tr)
	# speed dust streaks
	var d := CPUParticles3D.new()
	d.amount = [50, 100, 170][quality]
	d.lifetime = 2.2
	d.local_coords = false
	d.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	d.emission_box_extents = Vector3(28, 7, 50)
	d.direction = Vector3.ZERO
	d.spread = 0.0
	d.initial_velocity_min = 0.0
	d.initial_velocity_max = 0.0
	d.gravity = Vector3.ZERO
	var dm := BoxMesh.new()
	dm.size = Vector3(0.05, 0.05, 2.2)
	var dmat := StandardMaterial3D.new()
	dmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var dc: Color = (map.ui as Color).lerp(Color.WHITE, 0.5)
	dc.a = 0.55
	dmat.albedo_color = dc
	dmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dm.material = dmat
	d.mesh = dm
	d.position = Vector3(0, 4, -72)
	player.add_child(d)

func _burst_mesh(col: Color) -> Mesh:
	var k := col.to_html()
	if _burst_meshes.has(k):
		return _burst_meshes[k]
	var m := SphereMesh.new()
	m.radius = 0.12
	m.height = 0.24
	m.radial_segments = 6
	m.rings = 3
	m.material = mat_for(col, col, 3.0, true)
	_burst_meshes[k] = m
	return m

func _build_ui() -> void:
	ui_layer = CanvasLayer.new()
	ui_layer.layer = 5
	add_child(ui_layer)
	hud = HudS.new()
	hud.g = self
	ui_layer.add_child(hud)

# ------------------------------------------------------------------ input
func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause") and (state == "play" or paused):
		_toggle_pause()

func _toggle_pause() -> void:
	paused = not paused
	if paused:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		_show_overlay("PAUSED", [["Distance %d m   -   Score %d" % [int(dist), score], Color.WHITE]],
			[["RESUME", _toggle_pause], ["RESTART", func(): exit_requested.emit("retry")], ["QUIT TO MENU", func(): _quit_to_menu()]])
	else:
		_clear_overlay()
		Input.mouse_mode = Input.MOUSE_MODE_CONFINED_HIDDEN

func _quit_to_menu() -> void:
	# keep partial progress (coins collected) when quitting mid-run
	if state == "play" and (run_coins > 0 or dist > 50.0):
		Save.record_run(map_id, int(dist), score, kills, bosses_killed, run_coins)
	exit_requested.emit("menu")

# ------------------------------------------------------------------ main loop
func _process(delta: float) -> void:
	if paused:
		return
	var dt := minf(delta, 0.05)
	if state == "play":
		t += dt
		_update_player(dt)
		_update_director(dt)
	elif state == "dead":
		dead_t += dt
		speed = lerpf(speed, 0.0, 1.0 - exp(-3.0 * dt))
		dist += speed * dt
		player.position.z = -dist
		if dead_t > 1.3 and not results_shown:
			results_shown = true
			_show_results()
	_update_entities(dt)
	_scenery_update(dt)
	rig.animate(dt, speed, boost_on, pvx)
	_update_camera(dt)
	ground.position = Vector3(0, 0, player.position.z - 170.0)
	if hud:
		hud.g = self

func _hitbox() -> Vector2:
	var s := absf(sin(roll))
	return Vector2(lerpf(0.95, 0.38, s), lerpf(0.45, 0.95, s))

func _update_player(dt: float) -> void:
	var dirx := (1.0 if Input.is_action_pressed("right") else 0.0) - (1.0 if Input.is_action_pressed("left") else 0.0)
	var steer := 17.0 * float(char_data.handle)
	pvx = lerpf(pvx, dirx * steer, 1.0 - exp(-9.0 * dt))
	px = clampf(px + pvx * dt, -TRACK_HALF, TRACK_HALF)
	if absf(px) >= TRACK_HALF - 0.01:
		pvx = 0.0
	# rotate (Q = left, E = right)
	var rdir := (1.0 if Input.is_action_pressed("rot_left") else 0.0) - (1.0 if Input.is_action_pressed("rot_right") else 0.0)
	if rdir != 0.0:
		roll += rdir * 5.2 * dt
	else:
		roll = move_toward(roll, 0.0, 1.6 * dt)
	roll = clampf(roll, -PI / 2.0, PI / 2.0)
	# shield
	if shield_locked and shield_e > 25.0:
		shield_locked = false
	shield_on = Input.is_action_pressed("shield") and not shield_locked and shield_e > 0.0
	if shield_on:
		shield_e -= 24.0 * dt
		if shield_e <= 0.0:
			shield_e = 0.0
			shield_locked = true
			shield_on = false
	else:
		shield_e = minf(shield_max, shield_e + 16.0 * dt)
	if shield_on and not was_shield:
		Sfx.play("shield", 1.0, -4.0)
	was_shield = shield_on
	# thrust
	if boost_locked and boost_e > 20.0:
		boost_locked = false
	boost_on = Input.is_action_pressed("thrust") and not boost_locked and boost_e > 0.0
	if boost_on:
		boost_e -= 30.0 * dt
		boost_delay = 0.8
		if boost_e <= 0.0:
			boost_e = 0.0
			boost_locked = true
			boost_on = false
	else:
		boost_delay -= dt
		if boost_delay <= 0.0:
			boost_e = minf(boost_max, boost_e + 18.0 * dt)
	# speed
	var base := (26.0 + minf(t, 300.0) / 300.0 * 38.0) * float(map.speed) * float(char_data.speed)
	var target := base
	if boost_on:
		target *= 1.6
	if Input.is_action_pressed("slow"):
		target *= 0.55
	if pu.slowmo > 0.0:
		target *= 0.65
	speed = lerpf(speed, target, 1.0 - exp(-3.5 * dt))
	dist += speed * dt
	player.position = Vector3(px, PLAYER_Y + sin(t * 3.0) * 0.08, -dist)
	rollnode.rotation.z = roll - pvx * 0.018
	shield_mesh.visible = _shielded()
	shield_mat.albedo_color = Color(1.0, 0.85, 0.2, 0.25) if pu.aegis > 0.0 else Color(0.3, 0.8, 1.0, 0.22)
	if _shielded():
		shield_mesh.scale = Vector3.ONE * (1.0 + sin(t * 20.0) * 0.03)
	rig.visible = invuln <= 0.0 or fmod(t * 16.0, 1.0) < 0.6
	rig.set_tint(Color(1.0, 0.55, 0.55) if invuln > 0.0 else Color.WHITE)
	# timers
	invuln = maxf(0.0, invuln - dt)
	flash_red = maxf(0.0, flash_red - dt * 2.5)
	coin_combo_t -= dt
	if coin_combo_t <= 0.0:
		coin_combo = 0
	for k in pu:
		pu[k] = maxf(0.0, pu[k] - dt)
	since_hit += dt
	if since_hit > 8.0 and hull < hull_max:
		hull = minf(hull_max, hull + 1.2 * dt)
	score += int(speed * dt * (2.0 if pu.x2 > 0.0 else 1.0) * 0.5)
	# shooting
	fire_cd -= dt
	var cd: float = 0.15 / float(char_data.fire) * (0.5 if pu.rapid > 0.0 else 1.0)
	for k in key_cd.keys():
		key_cd[k] = maxf(0.0, float(key_cd[k]) - dt)
	if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and fire_cd <= 0.0 and not auto_fire:
		var aim := _mouse_aim()
		_shoot(aim[0], aim[1], 4.5)
		fire_cd = cd
	for k in key_map.keys():
		var tgt = key_map[k]
		if tgt == null or not is_instance_valid(tgt) or tgt.dead:
			continue
		var held: bool = Input.is_physical_key_pressed(k) or auto_fire
		if held and float(key_cd.get(k, 0.0)) <= 0.0:
			var origin := player.position + Vector3(0, 0.2, -1.2)
			_shoot((tgt.center() - origin).normalized(), tgt, 10.0)
			key_cd[k] = cd * 0.9

func _mouse_aim() -> Array:
	var mp := get_viewport().get_mouse_position()
	var ro := cam.project_ray_origin(mp)
	var rd := cam.project_ray_normal(mp)
	var point := ro + rd * 120.0
	var dir := (point - player.position).normalized()
	dir.z = minf(dir.z, -0.35)
	dir = dir.normalized()
	var best = null
	var best_ang := 0.1
	for tg in _targets():
		var to: Vector3 = tg.center() - ro
		var ang := rd.angle_to(to)
		var tol: float = 0.1 + float(tg.radius) / maxf(to.length(), 1.0)
		if ang < tol and ang < best_ang + float(tg.radius) / maxf(to.length(), 1.0):
			best = tg
			best_ang = ang
	return [dir, best]

func _targets() -> Array:
	var a := enemies.duplicate()
	if boss != null and not boss.dead:
		a.append(boss)
	return a

func _shoot(dir: Vector3, target, turn: float) -> void:
	var origin := player.position + Vector3(0, 0.2, -1.2)
	var sp := 150.0 + speed
	var n := 3 if pu.triple > 0.0 else 1
	for i in n:
		var d := dir
		if n == 3:
			d = dir.rotated(Vector3.UP, deg_to_rad((i - 1) * 7.0))
		var b = _get_bolt(true)
		b.launch(origin + Vector3((i - 1) * 0.5, 0, 0), d.normalized() * sp, true, dmg_player, target, turn)
	rig.flash()
	Sfx.play("shoot", randf_range(0.95, 1.1), -7.0)

func _get_bolt(friendly: bool):
	var pool: Array = pool_p if friendly else pool_e
	var b
	if pool.is_empty():
		b = BoltS.new()
		if friendly:
			var bm := BoxMesh.new()
			bm.size = Vector3(0.16, 0.16, 1.8)
			bm.material = mat_for(Color(0.5, 1.0, 1.0), Color(0.3, 0.95, 1.0), 4.0, true)
			b.mesh = bm
		else:
			b.mesh = mesh_for("sphere")
			b.scale = Vector3.ONE * 0.9
		add_child(b)
	else:
		b = pool.pop_back()
	bolts.append(b)
	return b

func release_bolt(b) -> void:
	if not b.active:
		return
	b.active = false
	b.visible = false
	bolts.erase(b)
	(pool_p if b.friendly else pool_e).append(b)

func fire_enemy_bolt(pos: Vector3, vel: Vector3, dmg: float, col: Color) -> void:
	var b = _get_bolt(false)
	b.material_override = mat_for(col, col, 4.0, true)
	b.launch(pos, vel, false, dmg, null, 0.0)
	Sfx.play("ebolt", randf_range(0.9, 1.2), -12.0)

# ------------------------------------------------------------------ director / spawning
func _update_director(dt: float) -> void:
	if tut_on:
		_update_tutorial(dt)
		if tut_step < 2:
			spawned_to = dist + SPAWN_AHEAD
	while spawned_to < dist + SPAWN_AHEAD:
		spawned_to += _spawn_segment(spawned_to)
	enemy_timer -= dt
	if enemy_timer <= 0.0 and boss == null and boss_warn <= 0.0 and mode != "boss_rush" and not tut_on:
		_spawn_wave()
		enemy_timer = lerpf(11.0, 5.0, diff()) + randf() * 3.0
	pickup_timer -= dt
	if pickup_timer <= 0.0 and not tut_on:
		pickup_timer = randf_range(7.0, 12.0)
		var kinds := ["repair", "energy", "rapid", "triple", "magnet", "bomb", "x2", "rapid", "triple", "slowmo", "aegis"]
		if hull > hull_max * 0.85:
			kinds.erase("repair")
		spawn_pickup(kinds[randi() % kinds.size()], Vector3(randf_range(-11, 11), PLAYER_Y, -(dist + 150.0)))
	if boss == null and boss_warn <= 0.0 and dist >= boss_at and not tut_on:
		boss_warn = 3.5
		hud.alert("WARNING - BOSS APPROACHING", Color(1.0, 0.25, 0.25), 3.5)
		Sfx.play("warn")
	if boss_warn > 0.0:
		boss_warn -= dt
		if boss_warn <= 0.0:
			_spawn_boss()
	if mode == "time_attack" and t >= time_limit:
		_end_run("TIME UP")

func _spawn_segment(d: float) -> float:
	var z := -d
	var df := diff()
	var r := randf()
	if r < 0.35:
		_pat_scatter(z, 2 + int(df * 4.0))
	elif r < 0.62:
		_pat_wall(z, lerpf(14.0, 5.5, df))
	elif r < 0.74 and df > 0.15:
		_pat_slalom(z)
	elif r < 0.88 and df > 0.3:
		_pat_wall(z, lerpf(3.4, 1.8, df))
	elif r < 0.94:
		_pat_columns(z)
	else:
		_pat_scatter(z, 3)
	if randf() < 0.55:
		_coin_line(z - 11.0)
	var boss_up := boss != null or boss_warn > 0.0
	return lerpf(46.0, 20.0, df) * (1.7 if boss_up else 1.0) + randf() * 8.0

func _add_obstacle(x: float, z: float, w: float, h: float, dd: float, shape: String) -> void:
	var o = ObstacleS.new()
	o.mesh = mesh_for(shape)
	o.material_override = lp_mat(map.obs_col, (map.obs_col as Color).lerp(map.obs_emit, 0.5), map.obs_emit, float(map.obs_energy) * 0.7)
	o.scale = Vector3(w, h, dd)
	o.position = Vector3(x, h * 0.5, z)
	o.half = Vector3(w * 0.5, h * 0.5, dd * 0.5)
	o.hit_scale = {"box": 1.0, "cyl": 0.85, "sphere": 0.8, "cone": 0.7, "prism": 0.75, "pyr": 0.6, "obelisk": 0.75, "hex": 0.85}.get(shape, 1.0)
	if map.spin:
		o.spin = randf_range(-1.5, 1.5)
	o.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(o)
	obstacles.append(o)

func _shape() -> String:
	var s: Array = map.obs_shapes
	return s[randi() % s.size()]

func _pat_scatter(z: float, n: int) -> void:
	for i in n:
		var w := randf_range(1.8, 3.4)
		_add_obstacle(randf_range(-13.5, 13.5), z - randf() * 9.0, w, randf_range(3.5, 7.5), w, _shape())

func _pat_wall(z: float, gap_w: float) -> void:
	var gx := randf_range(-9.0, 9.0)
	var l_edge := gx - gap_w * 0.5
	var r_edge := gx + gap_w * 0.5
	var lw := l_edge + 20.0
	var rw := 20.0 - r_edge
	if lw > 0.5:
		_add_obstacle(-20.0 + lw * 0.5, z, lw, 5.5, 2.0, "box")
	if rw > 0.5:
		_add_obstacle(20.0 - rw * 0.5, z, rw, 5.5, 2.0, "box")

func _pat_slalom(z: float) -> void:
	for i in 4:
		var side := 1.0 if i % 2 == 0 else -1.0
		_add_obstacle(side * 7.0, z - i * 12.0, 22.0, 5.0, 2.5, "box")

func _pat_columns(z: float) -> void:
	var skip1 := randi() % 5
	var skip2 := (skip1 + 1 + randi() % 3) % 5
	for i in 5:
		if i == skip1 or i == skip2:
			continue
		_add_obstacle(-12.0 + i * 6.0 + randf_range(-0.8, 0.8), z, 2.4, 6.5, 2.4, _shape())

func _coin_line(z: float) -> void:
	var x0 := randf_range(-10.0, 10.0)
	var curve := randf_range(-0.5, 0.5)
	for i in 7:
		spawn_pickup("coin", Vector3(clampf(x0 + curve * i * 1.2, -13.0, 13.0), PLAYER_Y, z - i * 3.2))

func spawn_pickup(kind: String, pos: Vector3) -> void:
	if pickups.size() > 60:
		return
	var p = PickupS.new()
	p.setup(self, kind)
	p.position = pos
	add_child(p)
	pickups.append(p)

func _spawn_wave() -> void:
	var n := 1 + randi() % (1 + int(diff() * 2.5))
	var kinds: Array = map.enemies
	var base := randf_range(-7.0, 7.0)
	for i in n:
		var x := base + (float(i) - float(n - 1) * 0.5) * 8.0
		spawn_enemy(kinds[randi() % kinds.size()], x, 100.0 + i * 10.0)

func _take_key() -> int:
	if key_free.is_empty():
		return 0
	return int(key_free.pop_at(randi() % key_free.size()))

func spawn_enemy(kind: String, x: float, start_offset: float = 100.0):
	if enemies.size() >= 6 or key_free.is_empty():
		return null
	var e = EnemyS.new()
	e.setup(self, kind, clampf(x, -13.0, 13.0), start_offset)
	var k := _take_key()
	e.set_key(k)
	key_map[k] = e
	add_child(e)
	enemies.append(e)
	return e

func _spawn_boss() -> void:
	var b = BossS.new()
	b.setup(self, map.boss, 0.75 + 0.3 * bosses_killed)
	var k := _take_key()
	b.set_key(k)
	key_map[k] = b
	add_child(b)
	boss = b
	hud.msg("%s engages!" % b.boss_name, Color(1.0, 0.5, 0.4))

func debug_force_boss() -> void:
	boss_at = dist

# ------------------------------------------------------------------ entities
func _update_entities(dt: float) -> void:
	var edt := dt * (0.6 if pu.slowmo > 0.0 else 1.0)
	var pz := player.position.z
	var hb := _hitbox()
	for o in obstacles.duplicate():
		o.tick(dt)
		var dz: float = o.position.z - pz
		if dz > 16.0:
			obstacles.erase(o)
			o.queue_free()
			continue
		if state != "play" or invuln > 0.0:
			continue
		if absf(dz) < o.half.z * o.hit_scale + 0.9 and absf(o.position.x - px) < o.half.x * o.hit_scale + hb.x and absf(o.position.y - player.position.y) < o.half.y + hb.y:
			_obstacle_hit(o)
	for e in enemies.duplicate():
		e.tick(edt)
		if e.dead:
			continue
		if state == "play" and absf(e.position.z - pz) < 2.0 and absf(e.position.x - px) < e.radius + hb.x:
			burst(e.position, e.def.bolt, 22, 1.2)
			damage_player(28.0, e.position)
			e.dead = true
			kill_enemy(e, false)
	if boss != null:
		boss.tick(edt)
	for b in bolts.duplicate():
		if b.active:
			b.tick(edt, self)
	for p in pickups.duplicate():
		p.tick(dt, self)
		var dz: float = p.position.z - pz
		if dz > 14.0:
			pickups.erase(p)
			p.queue_free()
			continue
		if state == "play" and absf(dz) < 2.2 and absf(p.position.x - px) < 1.9 + hb.x:
			_collect(p)

func _obstacle_hit(o) -> void:
	var col: Color = map.obs_emit
	if _shielded():
		shield_e = maxf(0.0, shield_e - (0.0 if pu.aegis > 0.0 else 12.0))
		score += 15
		Sfx.play("shield_hit")
	else:
		damage_player(18.0 + diff() * 10.0, o.position)
	burst(Vector3(o.position.x, minf(o.position.y, 3.0), o.position.z), col, 26, 1.3)
	obstacles.erase(o)
	o.queue_free()

func damage_player(amount: float, src: Vector3) -> void:
	if state != "play" or invuln > 0.0 or god_mode or tut_on or pu.aegis > 0.0:
		return
	amount *= [0.65, 1.0, 1.4][diff_level]
	if shield_on:
		shield_e = maxf(0.0, shield_e - amount * 1.1)
		Sfx.play("shield_hit")
		burst(src, Color(0.3, 0.8, 1.0), 10, 0.6)
		return
	hull -= amount
	invuln = 1.0
	since_hit = 0.0
	flash_red = 1.0
	shake = maxf(shake, 0.9)
	Sfx.play("hit")
	if hull <= 0.0:
		hull = 0.0
		_end_run("SHIP DESTROYED")

func _shielded() -> bool:
	return shield_on or pu.aegis > 0.0

func bolt_vs_targets(b, old: Vector3) -> void:
	for tg in _targets():
		if tg.dead:
			continue
		if _seg_hit(old, b.position, tg.center(), tg.radius):
			var p: Vector3 = b.position
			release_bolt(b)
			burst(p, Color(0.5, 1.0, 1.0), 6, 0.5, 0.35)
			Sfx.play("hit", randf_range(1.1, 1.4), -10.0)
			tg.hit(b.dmg)
			return

func bolt_vs_player(b, old: Vector3) -> void:
	if state != "play":
		return
	var hb := _hitbox()
	if _seg_hit(old, b.position, player.position, 0.9 + (hb.x + hb.y) * 0.4):
		var p: Vector3 = b.position
		var d: float = b.dmg
		release_bolt(b)
		damage_player(d, p)

func _seg_hit(a: Vector3, b: Vector3, c: Vector3, r: float) -> bool:
	var ab := b - a
	var l2 := ab.length_squared()
	var s := 0.0 if l2 < 0.0001 else clampf((c - a).dot(ab) / l2, 0.0, 1.0)
	return (a + ab * s).distance_squared_to(c) <= r * r

func _free_key(k: int) -> void:
	if k != 0:
		key_map.erase(k)
		key_free.append(k)
		key_cd.erase(k)

func drop_enemy(e) -> void:
	_free_key(e.key)
	enemies.erase(e)
	e.queue_free()

func kill_enemy(e, reward: bool = true) -> void:
	_free_key(e.key)
	enemies.erase(e)
	if reward:
		kills += 1
		score += 100 * (2 if pu.x2 > 0.0 else 1)
		if randf() < 0.22:
			var kinds := ["coin", "repair", "energy", "rapid", "triple", "magnet"]
			spawn_pickup(kinds[randi() % kinds.size()], Vector3(e.position.x, PLAYER_Y, e.position.z))
	burst(e.position, e.def.bolt, 30, 1.4)
	Sfx.play("explode", randf_range(0.9, 1.2), -4.0)
	e.queue_free()

func on_boss_killed(b) -> void:
	bosses_killed += 1
	score += 2500 * (2 if pu.x2 > 0.0 else 1)
	var col: Color = map.ui
	for i in 6:
		burst(b.position + Vector3(randf_range(-5, 5), randf_range(-3, 3), randf_range(-3, 3)), col.lerp(Color.WHITE, randf() * 0.5), 40, 2.4, 1.1)
	Sfx.play("bigboom")
	shake = 1.6
	_free_key(b.key)
	for i in 10:
		spawn_pickup("coin", Vector3(clampf(b.position.x + (i - 4.5) * 2.0, -13, 13), PLAYER_Y, b.position.z + 10.0 + i * 1.5))
	spawn_pickup(["repair", "energy", "triple", "rapid"][randi() % 4], Vector3(clampf(b.position.x, -12, 12), PLAYER_Y, b.position.z + 18.0))
	hud.alert("BOSS DEFEATED!", Color(0.4, 1.0, 0.5), 3.0)
	for bl in bolts.duplicate():
		if not bl.friendly:
			release_bolt(bl)
	boss = null
	b.queue_free()
	if mode == "boss_rush":
		boss_at = dist + 120.0
	else:
		boss_at = dist + randf_range(1500.0, 2800.0)

func _collect(p) -> void:
	var k: String = p.kind
	var mult := 2 if pu.x2 > 0.0 else 1
	pickups.erase(p)
	match k:
		"coin":
			run_coins += 1
			coin_combo += 1
			coin_combo_t = 1.2
			score += 25 * mult
			Sfx.play("coin", minf(1.0 + coin_combo * 0.05, 1.8), -8.0)
		"repair":
			hull = minf(hull_max, hull + hull_max * 0.35)
		"energy":
			shield_e = shield_max
			boost_e = boost_max
			shield_locked = false
			boost_locked = false
		"rapid", "triple", "magnet", "x2", "slowmo", "aegis":
			pu[k] = PU_TIME[k]
		"bomb":
			_emp()
	if k != "coin":
		hud.msg(PickupS.PU[k].name, PickupS.PU[k].col)
		Sfx.play("power", 1.0, -4.0)
		score += 50 * mult
	burst(p.position, PickupS.PU[k].col, 12, 0.7, 0.45)
	p.queue_free()

func _emp() -> void:
	for e in enemies.duplicate():
		e.hit(99.0)
	if boss != null and not boss.dead:
		boss.hit(boss.max_hp * 0.08)
	for bl in bolts.duplicate():
		if not bl.friendly:
			release_bolt(bl)
	var pz := player.position.z
	for o in obstacles.duplicate():
		if o.position.z < pz and pz - o.position.z < 90.0:
			burst(Vector3(o.position.x, 2.0, o.position.z), map.obs_emit, 14, 1.1)
			obstacles.erase(o)
			o.queue_free()
	flash_red = 0.0
	shake = 1.0
	Sfx.play("bigboom", 1.3, -4.0)
	hud.alert("EMP!", Color(1, 0.5, 0.4), 1.2)

func burst(pos: Vector3, col: Color, amount: int = 20, size: float = 1.0, life: float = 0.7) -> void:
	if burst_count >= 14:
		return
	var amt := int(float(amount) * [0.4, 0.7, 1.0][quality])
	if amt < 3:
		return
	var p := CPUParticles3D.new()
	p.emitting = false
	p.one_shot = true
	p.amount = amt
	p.lifetime = life
	p.explosiveness = 1.0
	p.mesh = _burst_mesh(col)
	p.direction = Vector3.UP
	p.spread = 180.0
	p.initial_velocity_min = 4.0 * size
	p.initial_velocity_max = 14.0 * size
	p.gravity = Vector3.ZERO
	p.scale_amount_min = 0.6 * size
	p.scale_amount_max = 1.6 * size
	p.local_coords = false
	p.position = pos
	add_child(p)
	p.emitting = true
	burst_count += 1
	get_tree().create_timer(life + 0.3).timeout.connect(func():
		burst_count -= 1
		if is_instance_valid(p):
			p.queue_free())

# ------------------------------------------------------------------ camera
func _update_camera(dt: float) -> void:
	var pp := player.position
	var target := Vector3(px * 0.6, PLAYER_Y + 4.4, pp.z + 8.4)
	cam.position = cam.position.lerp(target, 1.0 - exp(-12.0 * dt))
	shake = maxf(0.0, shake - dt * 2.2)
	var sk := 0.0
	if Save.setting("shake"):
		sk = shake * 0.35
	var off := Vector3(randf_range(-1, 1), randf_range(-1, 1), 0) * sk
	cam.look_at_from_position(cam.position + off, Vector3(px * 0.85, 0.8, pp.z - 24.0), Vector3.UP)
	cam.rotate_object_local(Vector3.BACK, -pvx * 0.008)
	var f := clampf((speed - 30.0) / 70.0, 0.0, 1.0)
	cam.fov = lerpf(cam.fov, 70.0 + f * 24.0 + (6.0 if boost_on else 0.0), 1.0 - exp(-4.0 * dt))

# ------------------------------------------------------------------ scenery (Race-the-Sun-style low-poly world)
func _scenery_update(dt: float) -> void:
	var pz := player.position.z
	var step_mul := 1.0 if quality >= 1 else 1.7
	while scen_next < dist + 340.0:
		_spawn_scenery(scen_next)
		scen_next += randf_range(4.5, 9.0) * step_mul
	for sc in scenery.duplicate():
		if sc.position.z > pz + 40.0:
			scenery.erase(sc)
			sc.queue_free()
		elif dt > 0.0 and sc.has_meta("spin"):
			sc.rotate_y(float(sc.get_meta("spin")) * dt)

func _spawn_scenery(d: float) -> void:
	var defs: Array = map.scen
	var total := 0.0
	for df in defs:
		total += float(df.ch)
	var r := randf() * total
	var def: Dictionary = defs[0]
	for df in defs:
		r -= float(df.ch)
		if r <= 0.0:
			def = df
			break
	var side := 1.0 if randf() < 0.5 else -1.0
	var w := randf_range(def.w.x, def.w.y)
	var h := randf_range(def.h.x, def.h.y)
	var m := MeshInstance3D.new()
	m.mesh = mesh_for(def.shape)
	m.material_override = lp_mat(def.bot, def.top, def.emit, float(def.e))
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var x: float = side * randf_range(def.x.x, def.x.y)
	var z := -d - randf() * 6.0
	if def.shape == "torus":
		m.scale = Vector3(w, w, w)
		m.rotation_degrees = Vector3(float(def.get("rotx", 90.0)), 0, randf() * 90.0)
		m.position = Vector3(x, float(def.y), z)
	else:
		m.scale = Vector3(w, h, w)
		var yoff: float = float(def.y)
		m.position = Vector3(x, yoff + h * 0.5 - (0.6 if yoff == 0.0 else 0.0), z)
		if yoff > 0.0:
			m.rotation_degrees.y = randf() * 90.0
	if def.has("spin"):
		m.set_meta("spin", float(def.spin) * randf_range(0.5, 1.2))
	add_child(m)
	scenery.append(m)

# ------------------------------------------------------------------ tutorial
func _update_tutorial(dt: float) -> void:
	if Input.is_key_pressed(KEY_ENTER) or Input.is_key_pressed(KEY_KP_ENTER):
		_tut_finish()
		return
	match tut_step:
		0:
			tut_minx = minf(tut_minx, px)
			tut_maxx = maxf(tut_maxx, px)
			if tut_minx < -6.0 and tut_maxx > 6.0:
				_tut_next()
		1:
			if not tut_spawned and tut_acc > 2.0:
				tut_spawned = true
				_pat_wall(-(dist + 70.0), 2.6)
			tut_acc += dt
			if absf(roll) > 1.1:
				_tut_next()
		2:
			if shield_on:
				tut_acc += dt
			if tut_acc > 1.2:
				_tut_next()
		3:
			if boost_on:
				tut_acc += dt
			if tut_acc > 1.2:
				_tut_next()
		4:
			if not tut_spawned:
				tut_spawned = true
				tut_kill_base = kills
				_spawn_passive(0.0)
			elif kills - tut_kill_base >= 1:
				_tut_next()
		5:
			if not tut_spawned:
				tut_spawned = true
				tut_kill_base = kills
				_spawn_passive(-6.0)
				_spawn_passive(6.0)
			elif kills - tut_kill_base >= 2:
				_tut_next()
		_:
			tut_wait += dt
			if tut_wait > 6.0:
				_tut_finish()

func _spawn_passive(x: float) -> void:
	var kinds: Array = map.enemies
	var e = spawn_enemy(kinds[0], x, 90.0)
	if e:
		e.passive = true

func _tut_next() -> void:
	tut_step += 1
	tut_acc = 0.0
	tut_spawned = false
	Sfx.play("power", 1.0, -6.0)
	hud.msg("Nice!", Color(0.5, 1.0, 0.6))

func _tut_finish() -> void:
	tut_on = false
	Save.data.tutorial_done = true
	Save.write()
	for e in enemies.duplicate():
		if e.passive:
			e.passive = false
	enemy_timer = 14.0
	hud.msg("Tutorial complete - the real flight begins!", Color(1.0, 0.9, 0.4))

# ------------------------------------------------------------------ end of run / overlays
func _end_run(title: String) -> void:
	if state != "play":
		return
	state = "dead"
	dead_t = 0.0
	end_title = title
	if title != "TIME UP":
		rig.visible = false
		shield_mesh.visible = false
		burst(player.position, char_data.trail, 50, 2.0, 1.0)
		Sfx.play("dead")
		shake = 1.4
	else:
		Sfx.play("power")
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

var end_title := ""

func _show_results() -> void:
	var gain := run_coins + int(dist / 30.0) + bosses_killed * 120
	var res := Save.record_run(map_id, int(dist), score, kills, bosses_killed, gain)
	var lines: Array = [
		["Distance   %d m%s" % [int(dist), "   NEW BEST!" if res.new_best else ""], Color(0.6, 1.0, 0.7) if res.new_best else Color.WHITE],
		["Score   %d%s" % [score, "   NEW BEST!" if res.new_best_score else ""], Color(0.6, 1.0, 0.7) if res.new_best_score else Color.WHITE],
		["Kills   %d      Bosses   %d" % [kills, bosses_killed], Color.WHITE],
		["Coins earned   %d   (collected %d + distance + bosses)" % [gain, run_coins], Color(1, 0.85, 0.3)],
		["Wallet   %d" % Save.coins(), Color(1, 0.85, 0.3)],
	]
	_show_overlay(end_title, lines, [["FLY AGAIN", func(): exit_requested.emit("retry")], ["MENU / HANGAR", func(): exit_requested.emit("menu")]])

func _clear_overlay() -> void:
	if overlay:
		overlay.queue_free()
		overlay = null

func _show_overlay(title: String, lines: Array, buttons: Array) -> void:
	_clear_overlay()
	overlay = Control.new()
	overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui_layer.add_child(overlay)
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.55)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	overlay.add_child(dim)
	var cc := CenterContainer.new()
	cc.set_anchors_preset(Control.PRESET_FULL_RECT)
	overlay.add_child(cc)
	var pc := PanelContainer.new()
	pc.add_theme_stylebox_override("panel", UIS.style(Color(0.04, 0.05, 0.12, 0.96), map.ui, 3, 18))
	cc.add_child(pc)
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 12)
	vb.custom_minimum_size = Vector2(520, 0)
	pc.add_child(vb)
	vb.add_child(UIS.label(title, 46, map.ui, HORIZONTAL_ALIGNMENT_CENTER))
	for l in lines:
		vb.add_child(UIS.label(l[0], 22, l[1], HORIZONTAL_ALIGNMENT_CENTER))
	for b in buttons:
		vb.add_child(UIS.button(b[0], b[1], Vector2(300, 50), map.ui))

func _exit_tree() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
