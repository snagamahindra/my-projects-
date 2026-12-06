extends Control
## Main menu, hangar (character select), sector select, settings and controls pages.

signal play_requested(map_id: String, mode: String)

const UIS = preload("res://scripts/ui.gd")
const Maps = preload("res://scripts/maps.gd")
const Chars = preload("res://scripts/chars.gd")
const CharRigS = preload("res://scripts/charrig.gd")
const Studio = preload("res://scripts/studio.gd")

const MODES := [["endless", "ENDLESS RUN"], ["boss_rush", "BOSS RUSH"], ["time_attack", "TIME ATTACK (120s)"]]
const QUALITY := ["LOW (fast)", "MEDIUM", "HIGH"]

var pages: Dictionary = {}
var cur := "main"
var stars: Array = []
var t := 0.0
var view_char := ""
var sel_map := "day"
var sel_mode := "endless"
var preview: TextureRect

func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	for i in 130:
		stars.append(Vector3(randf(), randf(), randf() * 0.9 + 0.1))
	view_char = String(Save.data.char)
	sel_map = String(Save.data.map)
	sel_mode = String(Save.data.mode)
	if not Save.has_map(sel_map):
		sel_map = "day"
	_build_all()
	show_page("main")
	Sfx.play_music("menu")

func _process(dt: float) -> void:
	t += dt
	if preview:
		preview.position.y = sin(t * 1.6) * 8.0
	queue_redraw()

func _draw() -> void:
	var s := size
	var pts := PackedVector2Array([Vector2(0, 0), Vector2(s.x, 0), Vector2(s.x, s.y), Vector2(0, s.y)])
	var cols := PackedColorArray([Color(0.02, 0.03, 0.12), Color(0.04, 0.02, 0.14), Color(0.16, 0.06, 0.3), Color(0.10, 0.08, 0.30)])
	draw_polygon(pts, cols)
	for st in stars:
		var x := fposmod(st.x * s.x - t * 30.0 * st.z, s.x)
		draw_circle(Vector2(x, st.y * s.y), 0.8 + st.z * 1.6, Color(1, 1, 1, 0.25 + st.z * 0.6))

func _build_all() -> void:
	_build_main()
	_build_chars()
	_build_maps()
	_build_settings()
	_build_help()
	_build_upgrades()

func show_page(name: String) -> void:
	cur = name
	for k in pages:
		pages[k].visible = (k == name)

func _new_page(name: String) -> VBoxContainer:
	var was_visible: bool = pages.has(name) and pages[name].visible
	if pages.has(name):
		pages[name].queue_free()
	var m := MarginContainer.new()
	m.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right", "top", "bottom"]:
		m.add_theme_constant_override("margin_" + side, 36)
	add_child(m)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	m.add_child(v)
	pages[name] = m
	m.visible = was_visible
	return v

func _header(v: VBoxContainer, title: String, back_to: String = "main") -> void:
	var h := HBoxContainer.new()
	v.add_child(h)
	h.add_child(UIS.button("< BACK", func(): show_page(back_to), Vector2(140, 44)))
	var l := UIS.label(title, 40, Color(0.7, 0.9, 1.0), HORIZONTAL_ALIGNMENT_CENTER)
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(l)
	h.add_child(UIS.label("COINS  %d" % Save.coins(), 26, Color(1, 0.85, 0.3), HORIZONTAL_ALIGNMENT_RIGHT))

# ------------------------------------------------------------------ main page
func _build_main() -> void:
	var v := _new_page("main")
	var hb := HBoxContainer.new()
	hb.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(hb)
	var left := VBoxContainer.new()
	left.add_theme_constant_override("separation", 9)
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hb.add_child(left)
	left.add_child(UIS.label("SKYFALL RUSH", 76, Color(0.55, 0.9, 1.0)))
	left.add_child(UIS.label("Outrun the horizon. Dodge. Shoot. Survive.", 24, Color(0.85, 0.8, 1.0)))
	var sp := Control.new()
	sp.custom_minimum_size = Vector2(0, 24)
	left.add_child(sp)
	left.add_child(UIS.button("FLY", func(): _build_maps(); show_page("maps"), Vector2(320, 60)))
	left.add_child(UIS.button("HANGAR (CHARACTERS)", func(): _build_chars(); show_page("chars"), Vector2(320, 46), Color(0.8, 0.55, 1.0)))
	left.add_child(UIS.button("UPGRADES", func(): _build_upgrades(); show_page("upgrades"), Vector2(320, 46), Color(1.0, 0.85, 0.3)))
	left.add_child(UIS.button("TUTORIAL", func(): play_requested.emit("day", "tutorial"), Vector2(320, 46), Color(0.5, 1.0, 0.8)))
	left.add_child(UIS.button("SETTINGS", func(): show_page("settings"), Vector2(320, 46), Color(0.6, 0.9, 0.7)))
	left.add_child(UIS.button("CONTROLS", func(): show_page("help"), Vector2(320, 46), Color(1.0, 0.8, 0.4)))
	if not OS.has_feature("web"):
		left.add_child(UIS.button("QUIT", func(): get_tree().quit(), Vector2(320, 46), Color(1.0, 0.4, 0.4)))
	var right := VBoxContainer.new()
	right.custom_minimum_size = Vector2(380, 0)
	right.alignment = BoxContainer.ALIGNMENT_CENTER
	hb.add_child(right)
	var holder := Control.new()
	holder.custom_minimum_size = Vector2(360, 360)
	right.add_child(holder)
	holder.add_child(_preview3d(String(Save.data.char), Vector2(360, 360)))
	right.add_child(UIS.label(Chars.get_char(String(Save.data.char)).name, 30, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER))
	var best_total := 0
	for k in Maps.ORDER:
		best_total = maxi(best_total, Save.best(k))
	right.add_child(UIS.label("Coins %d   |   Best %d m   |   Bosses %d" % [Save.coins(), best_total, int(Save.data.bosses)], 18, Color(1, 0.9, 0.5), HORIZONTAL_ALIGNMENT_CENTER))
	v.add_child(UIS.label("Offline  -  progress is saved locally  -  F11 fullscreen  -  F3 FPS", 16, Color(0.6, 0.65, 0.8)))

# ------------------------------------------------------------------ characters
func _stat_bar(label: String, frac: float, col: Color) -> Control:
	var hb := HBoxContainer.new()
	var l := UIS.label(label, 18, Color.WHITE)
	l.custom_minimum_size = Vector2(90, 0)
	hb.add_child(l)
	var pb := ProgressBar.new()
	pb.min_value = 0.0
	pb.max_value = 1.0
	pb.value = clampf(frac, 0.0, 1.0)
	pb.show_percentage = false
	pb.custom_minimum_size = Vector2(220, 18)
	pb.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	pb.add_theme_stylebox_override("fill", UIS.style(col, Color(0, 0, 0, 0), 0, 4))
	pb.add_theme_stylebox_override("background", UIS.style(Color(0, 0, 0, 0.5), Color(1, 1, 1, 0.25), 1, 4))
	hb.add_child(pb)
	return hb

func _card(c: Dictionary) -> Button:
	var owned := Save.has_char(c.id)
	var equipped: bool = (c.id == String(Save.data.char))
	var inspected: bool = (c.id == view_char)
	var col := Color(0.4, 0.45, 0.6)
	if owned:
		col = Color(0.3, 0.85, 1.0)
	if inspected:
		col = Color(1.0, 0.85, 0.3)
	var b := Button.new()
	b.custom_minimum_size = Vector2(150, 170)
	b.add_theme_stylebox_override("normal", UIS.style(Color(0.06, 0.08, 0.16, 0.92), col, 3 if inspected else 2))
	b.add_theme_stylebox_override("hover", UIS.style(Color(0.12, 0.15, 0.28, 0.95), col, 3))
	b.add_theme_stylebox_override("pressed", UIS.style(Color(0.15, 0.2, 0.35, 0.95), Color.WHITE, 3))
	var vb := VBoxContainer.new()
	vb.set_anchors_preset(Control.PRESET_FULL_RECT)
	vb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.alignment = BoxContainer.ALIGNMENT_CENTER
	b.add_child(vb)
	var tr := TextureRect.new()
	tr.texture = Chars.thumb(c.id)
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	tr.custom_minimum_size = Vector2(0, 100)
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if not owned:
		tr.modulate = Color(0.35, 0.35, 0.45)
	vb.add_child(tr)
	var n := UIS.label(c.name, 15, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER)
	n.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(n)
	var st := "EQUIPPED" if equipped else ("OWNED" if owned else "%d coins" % int(c.cost))
	var s := UIS.label(st, 15, Color(0.5, 1.0, 0.6) if owned else Color(1, 0.85, 0.3), HORIZONTAL_ALIGNMENT_CENTER)
	s.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(s)
	b.pressed.connect(func():
		Sfx.play("click")
		view_char = c.id
		_build_chars()
		show_page("chars"))
	return b

func _build_chars() -> void:
	var v := _new_page("chars")
	_header(v, "HANGAR")
	var hb := HBoxContainer.new()
	hb.size_flags_vertical = Control.SIZE_EXPAND_FILL
	hb.add_theme_constant_override("separation", 20)
	v.add_child(hb)
	var sc := ScrollContainer.new()
	sc.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	hb.add_child(sc)
	var grid := GridContainer.new()
	grid.columns = 5
	grid.add_theme_constant_override("h_separation", 10)
	grid.add_theme_constant_override("v_separation", 10)
	sc.add_child(grid)
	for c in Chars.LIST:
		grid.add_child(_card(c))
	# details
	var c: Dictionary = Chars.get_char(view_char)
	var pc := PanelContainer.new()
	pc.custom_minimum_size = Vector2(390, 0)
	pc.add_theme_stylebox_override("panel", UIS.style(Color(0.04, 0.05, 0.12, 0.9), Color(0.5, 0.6, 1.0), 2, 14))
	hb.add_child(pc)
	var dv := VBoxContainer.new()
	dv.add_theme_constant_override("separation", 10)
	pc.add_child(dv)
	dv.add_child(_preview3d(c.id, Vector2(350, 260)))
	dv.add_child(UIS.label(c.name, 32, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER))
	dv.add_child(UIS.label(c.blurb, 18, Color(0.8, 0.85, 1.0), HORIZONTAL_ALIGNMENT_CENTER))
	dv.add_child(_stat_bar("SPEED", (float(c.speed) - 0.8) / 0.4, Color(1.0, 0.7, 0.2)))
	dv.add_child(_stat_bar("HANDLING", (float(c.handle) - 0.8) / 0.5, Color(0.3, 0.9, 1.0)))
	dv.add_child(_stat_bar("FIRE RATE", (float(c.fire) - 0.8) / 0.5, Color(1.0, 0.4, 0.8)))
	dv.add_child(_stat_bar("HULL", (float(c.hull) - 70.0) / 110.0, Color(0.4, 1.0, 0.5)))
	var owned := Save.has_char(c.id)
	if owned:
		var eq: bool = (c.id == String(Save.data.char))
		var btn := UIS.button("EQUIPPED" if eq else "EQUIP", func():
			Save.data.char = c.id
			Save.write()
			_build_main()
			_build_chars()
			show_page("chars"), Vector2(300, 52), Color(0.4, 1.0, 0.6))
		btn.disabled = eq
		dv.add_child(btn)
	else:
		var cost := int(c.cost)
		var btn := UIS.button("UNLOCK  -  %d coins" % cost, func():
			if Save.spend(cost):
				Save.unlock_char(c.id)
				Sfx.play("buy")
			else:
				Sfx.play("lock")
			_build_chars()
			show_page("chars"), Vector2(300, 52), Color(1.0, 0.85, 0.3))
		btn.disabled = Save.coins() < cost
		dv.add_child(btn)

# ------------------------------------------------------------------ sectors
func _build_maps() -> void:
	var v := _new_page("maps")
	_header(v, "SELECT SECTOR")
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 14)
	row.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(row)
	for id in Maps.ORDER:
		row.add_child(_map_card(id))
	var det: Dictionary = Maps.MAPS[sel_map]
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", 16)
	bar.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_child(bar)
	var ob := OptionButton.new()
	ob.custom_minimum_size = Vector2(300, 52)
	ob.add_theme_font_size_override("font_size", 20)
	var sel_i := 0
	for i in MODES.size():
		ob.add_item(MODES[i][1], i)
		if MODES[i][0] == sel_mode:
			sel_i = i
	ob.select(sel_i)
	ob.item_selected.connect(func(i): sel_mode = MODES[i][0])
	bar.add_child(ob)
	if Save.has_map(sel_map):
		bar.add_child(UIS.button("LAUNCH  %s" % det.name, func(): play_requested.emit(sel_map, sel_mode), Vector2(340, 56), det.ui))
	else:
		var cost := int(det.cost)
		var btn := UIS.button("UNLOCK  %s  -  %d coins" % [det.name, cost], func():
			if Save.spend(cost):
				Save.unlock_map(sel_map)
				Sfx.play("buy")
			else:
				Sfx.play("lock")
			_build_maps()
			show_page("maps"), Vector2(400, 56), Color(1.0, 0.85, 0.3))
		btn.disabled = Save.coins() < cost
		bar.add_child(btn)
	v.add_child(UIS.label("Equipped: %s   |   Boss: %s" % [Chars.get_char(String(Save.data.char)).name, String(det.boss).replace("_", " ").capitalize()], 18, Color(0.8, 0.85, 1.0), HORIZONTAL_ALIGNMENT_CENTER))

func _map_card(id: String) -> Button:
	var m: Dictionary = Maps.MAPS[id]
	var owned := Save.has_map(id)
	var b := Button.new()
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.custom_minimum_size = Vector2(200, 300)
	var col: Color = m.ui if id == sel_map else Color(0.35, 0.4, 0.55)
	b.add_theme_stylebox_override("normal", UIS.style(Color(0.05, 0.06, 0.12, 0.92), col, 4 if id == sel_map else 2))
	b.add_theme_stylebox_override("hover", UIS.style(Color(0.1, 0.12, 0.22, 0.95), m.ui, 3))
	b.add_theme_stylebox_override("pressed", UIS.style(Color(0.15, 0.18, 0.3, 0.95), Color.WHITE, 3))
	var vb := VBoxContainer.new()
	vb.set_anchors_preset(Control.PRESET_FULL_RECT)
	vb.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_theme_constant_override("separation", 6)
	b.add_child(vb)
	var gt := GradientTexture2D.new()
	var g := Gradient.new()
	g.colors = PackedColorArray([m.sky_top, m.sky_hor, m.ground])
	g.offsets = PackedFloat32Array([0.0, 0.62, 0.64])
	gt.gradient = g
	gt.fill_from = Vector2(0, 0)
	gt.fill_to = Vector2(0, 1)
	var tr := TextureRect.new()
	tr.texture = gt
	tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tr.custom_minimum_size = Vector2(0, 120)
	tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if not owned:
		tr.modulate = Color(0.4, 0.4, 0.45)
	vb.add_child(tr)
	for pair in [[m.name, 30, m.ui], [m.tag, 16, Color(0.85, 0.85, 1.0)]]:
		var l := UIS.label(pair[0], pair[1], pair[2], HORIZONTAL_ALIGNMENT_CENTER)
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		vb.add_child(l)
	var d := UIS.label(m.desc, 14, Color(0.75, 0.78, 0.9), HORIZONTAL_ALIGNMENT_CENTER)
	d.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	d.custom_minimum_size = Vector2(170, 56)
	d.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(d)
	var s := UIS.label(("Best %d m" % Save.best(id)) if owned else ("LOCKED - %d coins" % int(m.cost)), 16, Color(0.5, 1.0, 0.6) if owned else Color(1, 0.85, 0.3), HORIZONTAL_ALIGNMENT_CENTER)
	s.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vb.add_child(s)
	b.pressed.connect(func():
		Sfx.play("click")
		sel_map = id
		_build_maps()
		show_page("maps"))
	return b

# ------------------------------------------------------------------ settings
func _slider(v: VBoxContainer, label: String, key: String) -> void:
	var hb := HBoxContainer.new()
	v.add_child(hb)
	var l := UIS.label(label, 22)
	l.custom_minimum_size = Vector2(220, 0)
	hb.add_child(l)
	var s := HSlider.new()
	s.min_value = 0.0
	s.max_value = 1.0
	s.step = 0.01
	s.value = float(Save.setting(key))
	s.custom_minimum_size = Vector2(420, 30)
	s.value_changed.connect(func(val):
		Save.set_setting(key, val)
		Sfx.apply_volumes())
	s.drag_ended.connect(func(_c): Sfx.play("shoot"))
	hb.add_child(s)

func _build_settings() -> void:
	var v := _new_page("settings")
	_header(v, "SETTINGS")
	_slider(v, "Master volume", "master")
	_slider(v, "Music volume", "music")
	_slider(v, "Effects volume", "sfx")
	var hb := HBoxContainer.new()
	v.add_child(hb)
	var l := UIS.label("Graphics quality", 22)
	l.custom_minimum_size = Vector2(220, 0)
	hb.add_child(l)
	var ob := OptionButton.new()
	ob.custom_minimum_size = Vector2(240, 44)
	for q in QUALITY:
		ob.add_item(q)
	ob.select(int(Save.setting("quality")))
	ob.item_selected.connect(func(i):
		Save.set_setting("quality", i)
		Save.apply_video(get_viewport()))
	hb.add_child(ob)
	v.add_child(UIS.label("Low renders at 70% resolution with fewer particles and no bloom; High adds 2x MSAA.", 16, Color(0.7, 0.75, 0.9)))
	var dh := HBoxContainer.new()
	v.add_child(dh)
	var dl := UIS.label("Difficulty", 22)
	dl.custom_minimum_size = Vector2(220, 0)
	dh.add_child(dl)
	var dob := OptionButton.new()
	dob.custom_minimum_size = Vector2(240, 44)
	for dn in ["EASY (relaxed)", "NORMAL", "HARD"]:
		dob.add_item(dn)
	dob.select(int(Save.setting("difficulty")))
	dob.item_selected.connect(func(i): Save.set_setting("difficulty", i))
	dh.add_child(dob)
	for pair in [["Fullscreen (F11)", "fullscreen"], ["Camera shake", "shake"], ["Show FPS (F3)", "fps"], ["Enemy health bars", "bars"]]:
		var cb := CheckButton.new()
		cb.text = pair[0]
		cb.add_theme_font_size_override("font_size", 22)
		cb.button_pressed = bool(Save.setting(pair[1]))
		var key: String = pair[1]
		cb.toggled.connect(func(on):
			Save.set_setting(key, on)
			Save.apply_video(get_viewport()))
		v.add_child(cb)
	v.add_child(UIS.button("REPLAY TUTORIAL ON NEXT FLIGHT", func():
		Save.data.tutorial_done = false
		Save.write(), Vector2(420, 44), Color(0.5, 1.0, 0.8)))
	var rb := UIS.button("RESET ALL PROGRESS", func(): _confirm_reset(), Vector2(320, 48), Color(1.0, 0.4, 0.4))
	v.add_child(rb)

func _confirm_reset() -> void:
	var d := ConfirmationDialog.new()
	d.dialog_text = "Erase all coins, unlocks and records?"
	d.confirmed.connect(func():
		Save.reset()
		Sfx.apply_volumes()
		view_char = "ship_1"
		sel_map = "day"
		_build_all()
		show_page("settings")
		d.queue_free())
	d.canceled.connect(func(): d.queue_free())
	add_child(d)
	d.popup_centered(Vector2i(420, 140))

# ------------------------------------------------------------------ controls
func _build_help() -> void:
	var v := _new_page("help")
	_header(v, "CONTROLS")
	var rows := [
		["A / LEFT", "Move left"], ["D / RIGHT", "Move right"], ["S / DOWN", "Slow down"],
		["SPACE", "Shield (blocks bullets and smashes obstacles; drains energy)"],
		["SHIFT", "Thrust - big speed boost (drains energy)"],
		["Q / E", "Rotate left / right - roll sideways to squeeze through narrow gaps"],
		["LEFT MOUSE", "Fire toward the crosshair (hold to keep firing, light auto-aim)"],
		["KEY ABOVE ENEMY", "Each enemy shows its own shoot key (W R T Y U I O P F G H J K L Z X C V B N M)"],
		["ESC", "Pause"], ["F11 / F3", "Fullscreen / FPS counter"],
	]
	for r in rows:
		var hb := HBoxContainer.new()
		v.add_child(hb)
		var k := UIS.label(r[0], 22, Color(1.0, 0.9, 0.4))
		k.custom_minimum_size = Vector2(240, 0)
		hb.add_child(k)
		hb.add_child(UIS.label(r[1], 20))
	v.add_child(UIS.label("Power-ups: Repair, Energy, Rapid Fire, Triple Shot, Magnet, EMP Bomb, Score x2.  Bosses appear at random distances!", 18, Color(0.7, 0.9, 1.0)))

# ------------------------------------------------------------------ animated 3D preview
func _preview3d(id: String, sz: Vector2) -> SubViewportContainer:
	var svc := SubViewportContainer.new()
	svc.stretch = true
	svc.custom_minimum_size = sz
	svc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	svc.add_child(Studio.build(id, Vector2i(sz), true))
	return svc

# ------------------------------------------------------------------ upgrades
func _build_upgrades() -> void:
	var v := _new_page("upgrades")
	_header(v, "UPGRADES")
	v.add_child(UIS.label("Permanent upgrades bought with coins - they apply to every ship.", 20, Color(0.8, 0.85, 1.0)))
	for k in Save.UPGRADES:
		var u: Dictionary = Save.UPGRADES[k]
		var lvl := Save.upgrade_level(k)
		var hb := HBoxContainer.new()
		hb.add_theme_constant_override("separation", 16)
		v.add_child(hb)
		var nm := UIS.label(u.name, 24, Color(1, 0.9, 0.5))
		nm.custom_minimum_size = Vector2(290, 0)
		hb.add_child(nm)
		var ds := UIS.label(u.desc, 18)
		ds.custom_minimum_size = Vector2(420, 0)
		hb.add_child(ds)
		var pips := UIS.label("[" + "#".repeat(lvl) + "-".repeat(5 - lvl) + "]", 24, Color(0.4, 1.0, 0.6))
		pips.custom_minimum_size = Vector2(140, 0)
		hb.add_child(pips)
		var cost := Save.upgrade_cost(k)
		var key: String = k
		var btn := UIS.button("MAX" if cost < 0 else "BUY  %d" % cost, func():
			if Save.buy_upgrade(key):
				Sfx.play("buy")
			else:
				Sfx.play("lock")
			_build_upgrades()
			show_page("upgrades"), Vector2(170, 44), Color(1.0, 0.85, 0.3))
		btn.disabled = cost < 0 or Save.coins() < cost
		hb.add_child(btn)
