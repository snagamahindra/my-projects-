extends Node
## Top-level state machine: Menu <-> Game. Also registers input actions and hosts the headless autotest.

const MenuS = preload("res://scripts/menu.gd")
const GameS = preload("res://scripts/game.gd")
const Maps = preload("res://scripts/maps.gd")

var menu = null
var game = null

func _ready() -> void:
	_setup_input()
	Save.apply_video(get_viewport())
	Sfx.apply_volumes()
	if "--bakemeshes" in OS.get_cmdline_user_args():
		_bakemeshes()
		return
	if "--studio" in OS.get_cmdline_user_args():
		_studioshot()
		return
	if "--thumbs" in OS.get_cmdline_user_args():
		_thumbs()
		return
	if "--menushot" in OS.get_cmdline_user_args():
		_menushot()
		return
	if "--rendertest" in OS.get_cmdline_user_args():
		_rendertest()
		return
	if "--gametest" in OS.get_cmdline_user_args():
		_gametest()
		return
	if "--autotest" in OS.get_cmdline_user_args():
		_autotest()
		return
	show_menu()

func _setup_input() -> void:
	var m := {
		"left": [KEY_A, KEY_LEFT], "right": [KEY_D, KEY_RIGHT], "slow": [KEY_S, KEY_DOWN],
		"shield": [KEY_SPACE], "thrust": [KEY_SHIFT], "rot_left": [KEY_Q], "rot_right": [KEY_E],
		"pause": [KEY_ESCAPE],
	}
	for a in m:
		if not InputMap.has_action(a):
			InputMap.add_action(a)
		for k in m[a]:
			var ev := InputEventKey.new()
			ev.physical_keycode = k
			InputMap.action_add_event(a, ev)

func show_menu() -> void:
	if game:
		game.queue_free()
		game = null
	if menu:
		menu.queue_free()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	menu = MenuS.new()
	menu.play_requested.connect(start_game)
	add_child(menu)

func start_game(map_id: String, mode: String) -> void:
	if menu:
		menu.queue_free()
		menu = null
	if game:
		game.queue_free()
	Save.data.map = map_id
	Save.data.mode = mode
	Save.write()
	game = GameS.new()
	game.setup(map_id, mode, String(Save.data.char))
	game.exit_requested.connect(_on_game_exit.bind(map_id, mode))
	add_child(game)

func _on_game_exit(action: String, map_id: String, mode: String) -> void:
	if action == "retry":
		start_game.call_deferred(map_id, mode)
	else:
		show_menu.call_deferred()

func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_F11:
			Save.set_setting("fullscreen", not bool(Save.setting("fullscreen")))
			Save.apply_video(get_viewport())
		elif event.keycode == KEY_F3:
			Save.set_setting("fps", not bool(Save.setting("fps")))

# --------------------------------------------------------------- headless smoke test
func _autotest() -> void:
	print("AUTOTEST start")
	Save.data.tutorial_done = true
	for map_id in Maps.ORDER:
		for mode in ["endless", "time_attack"]:
			if mode == "time_attack" and map_id != "sun":
				continue
			start_game(map_id, mode)
			await get_tree().process_frame
			game.god_mode = true
			game.auto_fire = true
			game.time_limit = 9.0
			for i in 780:
				await get_tree().process_frame
				if not is_instance_valid(game):
					break
				if i == 40:
					Input.action_press("shield")
				if i == 100:
					Input.action_release("shield")
					Input.action_press("thrust")
					Input.action_press("rot_left")
					Input.action_press("right")
				if i == 160:
					Input.action_release("thrust")
					Input.action_release("rot_left")
					Input.action_release("right")
					Input.action_press("slow")
					Input.action_press("left")
				if i == 220:
					Input.action_release("slow")
					Input.action_release("left")
				if i == 260 and mode == "endless":
					game.debug_force_boss()
				if i == 300:
					game.spawn_enemy(game.map.enemies[0], 0.0, 60.0)
					game.spawn_enemy(game.map.enemies[0], -6.0, 70.0)
					game.spawn_pickup("bomb", Vector3(game.px, 1.7, game.player.position.z - 40.0))
					game.spawn_pickup("triple", Vector3(game.px, 1.7, game.player.position.z - 60.0))
				if i == 600 and game.boss != null:
					game.boss.hit(game.boss.max_hp * 0.7)
			print("map ", map_id, " mode ", mode, " dist=", int(game.dist), " score=", game.score, " kills=", game.kills, " bosses=", game.bosses_killed, " enemies=", game.enemies.size(), " obstacles=", game.obstacles.size())
			game.queue_free()
			game = null
			await get_tree().process_frame
	# tutorial run
	start_game("day", "tutorial")
	await get_tree().process_frame
	game.auto_fire = false
	for i in 1500:
		await get_tree().process_frame
		if i == 5: Input.action_press("left")
		if i == 70: Input.action_release("left"); Input.action_press("right")
		if i == 150: Input.action_release("right")
		if i == 160: Input.action_press("rot_left")
		if i == 220: Input.action_release("rot_left")
		if i == 260: Input.action_press("shield")
		if i == 360: Input.action_release("shield"); Input.action_press("thrust")
		if i == 460: Input.action_release("thrust"); game.auto_fire = true
	print("tutorial step=", game.tut_step, " on=", game.tut_on, " kills=", game.kills)
	game.queue_free()
	await get_tree().process_frame
	print("AUTOTEST OK")
	get_tree().quit()

# --------------------------------------------------------------- offscreen render test (needs a GPU / llvmpipe)
func _rendertest() -> void:
	var Chars = preload("res://scripts/chars.gd")
	var CharRigS = preload("res://scripts/charrig.gd")
	for c in Chars.LIST:
		for view in ["threeq", "behind"]:
			var vp := SubViewport.new()
			vp.size = Vector2i(480, 320)
			vp.transparent_bg = false
			vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
			vp.own_world_3d = true
			add_child(vp)
			var env := Environment.new()
			env.background_mode = Environment.BG_COLOR
			env.background_color = Color(0.25, 0.3, 0.45)
			env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
			env.ambient_light_color = Color(0.7, 0.75, 0.95)
			env.ambient_light_energy = 0.8
			var we := WorldEnvironment.new()
			we.environment = env
			vp.add_child(we)
			var sun := DirectionalLight3D.new()
			sun.basis = Basis.looking_at(Vector3(0.35, -0.8, -0.5).normalized(), Vector3.UP) if view == "behind" else Basis.looking_at(Vector3(-0.3, -0.5, -1.0).normalized(), Vector3.UP)
			sun.light_energy = 1.3
			vp.add_child(sun)
			var cam := Camera3D.new()
			vp.add_child(cam)
			if view == "behind":
				cam.position = Vector3(0, 3.3, 9.5)
				cam.look_at_from_position(cam.position, Vector3(0, 1.0, -10.0))
			else:
				cam.position = Vector3(3.2, 3.0, 5.0)
				cam.look_at_from_position(cam.position, Vector3(0, 0, 0))
			var rig := CharRigS.new()
			vp.add_child(rig)
			rig.setup(c, null)
			for i in 12:
				await get_tree().process_frame
				rig.animate(0.1, 45.0, false, 0.0)
			var img := vp.get_texture().get_image()
			img.save_png("/tmp/render/%s_%s.png" % [c.id, view])
			vp.queue_free()
	print("RENDERTEST DONE")
	get_tree().quit()

func _gametest() -> void:
	Save.data.tutorial_done = true
	var chars: Array = ["lumen_bird", "bat_1", "ship_1", "cube", "ship_9"]
	var i := 0
	var only := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("map="):
			only = a.substr(4)
	for map_id in Maps.ORDER:
		if only != "" and map_id != only:
			i += 1
			continue
		Save.data.char = chars[i % chars.size()]
		i += 1
		start_game(map_id, "endless")
		await get_tree().process_frame
		game.god_mode = true
		game.hud.visible = true
		for f in 150:
			await get_tree().process_frame
			if f == 60:
				game.spawn_enemy(game.map.enemies[0], 0.0, 45.0)
			if f == 80:
				Input.action_press("right")
			if f == 120:
				Input.action_release("right")
		get_viewport().get_texture().get_image().save_png("/tmp/shots/%s.png" % map_id)
		game.queue_free()
		await get_tree().process_frame
	print("GAMETEST DONE")
	get_tree().quit()

func _thumbs() -> void:
	var Chars = preload("res://scripts/chars.gd")
	var Studio = preload("res://scripts/studio.gd")
	for c in Chars.LIST:
		var vp: SubViewport = Studio.build(c.id, Vector2i(256, 256), false, 0.95)
		add_child(vp)
		for i in 6:
			await get_tree().process_frame
		var rig = null
		for ch in vp.get_children():
			if ch.has_method("animate"):
				rig = ch
		rig.t = 0.12
		rig.rotation.y = 2.45
		rig.animate(0.0, 45.0, false, 0.0)
		for i in 4:
			await get_tree().process_frame
		vp.get_texture().get_image().save_png("res://assets/thumbs/%s.png" % c.id)
		vp.queue_free()
		await get_tree().process_frame
	print("THUMBS DONE")
	get_tree().quit()

func _menushot() -> void:
	show_menu()
	await get_tree().process_frame
	var which := "chars"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("page="):
			which = a.substr(5)
	var sel := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("char="):
			sel = a.substr(5)
	if sel != "":
		menu.view_char = sel
		menu._build_chars()
	menu.show_page(which)
	for i in 40:
		await get_tree().process_frame
	get_viewport().get_texture().get_image().save_png("/tmp/shots/menu_%s.png" % which)
	print("MENUSHOT DONE")
	get_tree().quit()

func _studioshot() -> void:
	var Studio = preload("res://scripts/studio.gd")
	var ids: Array = []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("ids="):
			ids = a.substr(4).split(",")
	for id in ids:
		for pose in [0, 1, 2]:
			var vp: SubViewport = Studio.build(id, Vector2i(520, 380), false)
			add_child(vp)
			for i in 5:
				await get_tree().process_frame
			var rig = null
			for ch in vp.get_children():
				if ch.has_method("animate"):
					rig = ch
			rig.rotation.y = [0.0, 0.5, -0.5][pose]
			rig.t = [0.0, 0.07, 0.21][pose]
			rig.animate(0.0, 45.0, false, 0.0)
			for i in 4:
				await get_tree().process_frame
			vp.get_texture().get_image().save_png("/tmp/shots/studio_%s_%d.png" % [id, pose])
			vp.queue_free()
			await get_tree().process_frame
	print("STUDIO DONE")
	get_tree().quit()

func _bakemeshes() -> void:
	for id in ["lumen_bird", "shadow_raven", "ship_1", "ship_2", "ship_3", "ship_4", "ship_5", "ship_6", "ship_7", "ship_9", "bat_1"]:
		var f := FileAccess.open("res://assets/models/%s.json" % id, FileAccess.READ)
		var d: Dictionary = JSON.parse_string(f.get_as_text())
		var va: Array = d.v
		var ua: Array = d.uv
		var ia: Array = d.i
		var v := PackedVector3Array()
		var i := 0
		while i < va.size():
			v.append(Vector3(va[i], va[i + 1], va[i + 2]))
			i += 3
		var uv := PackedVector2Array()
		i = 0
		while i < ua.size():
			uv.append(Vector2(ua[i], ua[i + 1]))
			i += 2
		var idx := PackedInt32Array()
		for x in ia:
			idx.append(int(x))
		var arr: Array = []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_INDEX] = idx
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		m.set_meta("meta", d.meta)
		ResourceSaver.save(m, "res://assets/models/%s.res" % id)
		print("baked ", id)
	get_tree().quit()
