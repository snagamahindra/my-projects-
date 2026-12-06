extends Control
## In-game HUD drawn with a single custom _draw (cheap, no node churn).

var g
var msgs: Array = []
var alert_text := ""
var alert_t := 0.0
var alert_max := 1.0
var alert_col := Color(1, 0.2, 0.2)
var font: Font

func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	font = ThemeDB.fallback_font

func msg(text: String, col: Color = Color.WHITE) -> void:
	msgs.append({"text": text, "col": col, "t": 2.4})
	if msgs.size() > 4:
		msgs.pop_front()

func alert(text: String, col: Color = Color(1, 0.2, 0.2), time: float = 3.0) -> void:
	alert_text = text
	alert_col = col
	alert_t = time
	alert_max = time

func _process(dt: float) -> void:
	for m in msgs:
		m.t -= dt
	msgs = msgs.filter(func(m): return m.t > 0.0)
	alert_t -= dt
	queue_redraw()

func _txt(pos: Vector2, s: String, size: int, col: Color = Color.WHITE, align: int = HORIZONTAL_ALIGNMENT_LEFT, w: float = -1.0) -> void:
	draw_string(font, pos + Vector2(2, 2), s, align, w, size, Color(0, 0, 0, 0.7))
	draw_string(font, pos, s, align, w, size, col)

func _bar(pos: Vector2, size: Vector2, frac: float, col: Color, label: String) -> void:
	draw_rect(Rect2(pos, size), Color(0, 0, 0, 0.55))
	draw_rect(Rect2(pos, Vector2(size.x * clampf(frac, 0.0, 1.0), size.y)), col)
	draw_rect(Rect2(pos, size), Color(1, 1, 1, 0.45), false, 1.5)
	_txt(pos + Vector2(8, size.y - 5), label, 14, Color.WHITE)

func _draw() -> void:
	if g == null:
		return
	var vs := get_viewport_rect().size
	var ui: Color = g.map.ui
	# bars
	_bar(Vector2(24, 20), Vector2(280, 22), g.hull / g.hull_max, Color(0.3, 1.0, 0.45) if g.hull > g.hull_max * 0.35 else Color(1.0, 0.3, 0.25), "HULL")
	_bar(Vector2(24, 48), Vector2(280, 16), g.shield_e / g.shield_max, Color(0.3, 0.8, 1.0) if not g.shield_locked else Color(0.5, 0.5, 0.6), "SHIELD [SPACE]")
	_bar(Vector2(24, 70), Vector2(280, 16), g.boost_e / g.boost_max, Color(1.0, 0.75, 0.2) if not g.boost_locked else Color(0.5, 0.5, 0.6), "THRUST [SHIFT]")
	# score block
	_txt(Vector2(0, 46), str(int(g.score)), 40, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, vs.x)
	_txt(Vector2(0, 72), "%d m   %d km/h" % [int(g.dist), int(g.speed * 3.6)], 20, ui, HORIZONTAL_ALIGNMENT_CENTER, vs.x)
	# right block
	_txt(Vector2(vs.x - 24 - 300, 40), "COINS  %d" % g.run_coins, 24, Color(1, 0.85, 0.25), HORIZONTAL_ALIGNMENT_RIGHT, 300)
	var mode_text: String = "%s  -  %s" % [g.map.name, String(g.mode).to_upper().replace("_", " ")]
	_txt(Vector2(vs.x - 24 - 400, 66), mode_text, 18, ui, HORIZONTAL_ALIGNMENT_RIGHT, 400)
	if g.mode == "time_attack":
		_txt(Vector2(vs.x - 24 - 300, 92), "TIME  %d" % maxi(0, int(ceil(g.time_limit - g.t))), 22, Color.WHITE, HORIZONTAL_ALIGNMENT_RIGHT, 300)
	if Save.setting("fps"):
		_txt(Vector2(vs.x - 124, vs.y - 16), "%d FPS" % Engine.get_frames_per_second(), 16, Color(0.6, 1, 0.6))
	# power-ups
	var x := 24.0
	for k in g.pu:
		if g.pu[k] > 0.0:
			var col: Color = g.PickupS.PU[k].col if g.PickupS.PU.has(k) else Color.WHITE
			var nm: String = String(k).to_upper()
			_bar(Vector2(x, vs.y - 44), Vector2(130, 20), g.pu[k] / g.PU_TIME[k], col, nm)
			x += 140.0
	# messages
	var y := 130.0
	for m in msgs:
		var c: Color = m.col
		c.a = clampf(m.t / 0.6, 0.0, 1.0)
		_txt(Vector2(0, y), m.text, 22, c, HORIZONTAL_ALIGNMENT_CENTER, vs.x)
		y += 26.0
	# tutorial panel
	if g.tut_on:
		var w2 := minf(vs.x - 60.0, 900.0)
		var r := Rect2(Vector2((vs.x - w2) * 0.5, vs.y - 190), Vector2(w2, 104))
		draw_rect(r, Color(0.02, 0.04, 0.12, 0.82))
		draw_rect(r, Color(0.5, 0.9, 1.0, 0.9), false, 2.5)
		_txt(r.position + Vector2(0, 30), "TUTORIAL  %d / %d" % [mini(g.tut_step + 1, g.TUT_STEPS.size()), g.TUT_STEPS.size()], 18, Color(1.0, 0.85, 0.3), HORIZONTAL_ALIGNMENT_CENTER, w2)
		_txt(r.position + Vector2(0, 66), g.TUT_STEPS[mini(g.tut_step, g.TUT_STEPS.size() - 1)], 26, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, w2)
		_txt(r.position + Vector2(0, 94), "ENTER - skip tutorial", 14, Color(0.7, 0.8, 1.0), HORIZONTAL_ALIGNMENT_CENTER, w2)
	elif g.t < 14.0:
		var fa := clampf((14.0 - g.t) / 2.0, 0.0, 1.0)
		_txt(Vector2(0, vs.y - 100), "A/D move   Q/E roll   SPACE shield   SHIFT thrust   S slow   MOUSE / enemy-letter shoot   ESC pause", 18, Color(1, 1, 1, fa * 0.9), HORIZONTAL_ALIGNMENT_CENTER, vs.x)
	# boost speed lines
	if g.boost_on:
		for i in 14:
			var a: float = float(i) / 14.0 * TAU + float(g.t) * 0.3
			var c: Vector2 = vs * 0.5
			var d1 := Vector2(cos(a), sin(a))
			draw_line(c + d1 * vs.length() * (0.30 + 0.05 * sin(g.t * 20.0 + i)), c + d1 * vs.length() * 0.55, Color(1, 1, 1, 0.14), 2.0)
	# alert
	if alert_t > 0.0:
		var a := clampf(alert_t / 0.5, 0.0, 1.0) * (0.65 + 0.35 * sin(alert_t * 14.0))
		var c := alert_col
		c.a = a
		_txt(Vector2(0, vs.y * 0.3), alert_text, 52, c, HORIZONTAL_ALIGNMENT_CENTER, vs.x)
	# boss bar
	if g.boss != null and not g.boss.dead:
		var w := minf(vs.x * 0.5, 620.0)
		var p := Vector2((vs.x - w) * 0.5, vs.y - 80)
		_bar(p, Vector2(w, 26), g.boss.hp / g.boss.max_hp, Color(1.0, 0.25, 0.3), "%s    [%s]" % [g.boss.boss_name, OS.get_keycode_string(g.boss.key)])
	# damage flash / shield rim
	if g.flash_red > 0.0:
		draw_rect(Rect2(Vector2.ZERO, vs), Color(1, 0.1, 0.1, g.flash_red * 0.35))
	if g.shield_on:
		for i in 6:
			draw_rect(Rect2(Vector2(i * 4, i * 4), vs - Vector2(i * 8, i * 8)), Color(0.3, 0.8, 1.0, 0.08), false, 4.0)
	# crosshair
	if g.state == "play":
		var mp := get_local_mouse_position()
		var cc := Color(0.5, 1.0, 1.0, 0.95)
		draw_arc(mp, 15.0, 0.0, TAU, 28, cc, 2.0)
		draw_circle(mp, 2.0, cc)
		for d in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
			draw_line(mp + d * 20.0, mp + d * 28.0, cc, 2.0)
