extends RefCounted
## Tiny helpers for building styled UI from code.

static func shade(c: Color, k: float) -> Color:
	return Color(c.r * k, c.g * k, c.b * k, c.a)

static func style(bg: Color, border: Color = Color(0, 0, 0, 0), bw: int = 0, radius: int = 10) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = bg
	s.border_color = border
	s.set_border_width_all(bw)
	s.set_corner_radius_all(radius)
	s.content_margin_left = 14
	s.content_margin_right = 14
	s.content_margin_top = 8
	s.content_margin_bottom = 8
	return s

static func button(text: String, cb: Callable, size: Vector2 = Vector2(220, 48), accent: Color = Color(0.25, 0.85, 1.0)) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = size
	b.add_theme_stylebox_override("normal", style(Color(0.06, 0.08, 0.16, 0.92), shade(accent, 0.65), 2))
	b.add_theme_stylebox_override("hover", style(shade(accent, 0.30), accent, 2))
	b.add_theme_stylebox_override("pressed", style(shade(accent, 0.45), Color.WHITE, 2))
	b.add_theme_stylebox_override("disabled", style(Color(0.05, 0.05, 0.08, 0.8), Color(0.25, 0.25, 0.3), 2))
	b.add_theme_stylebox_override("focus", style(Color(0, 0, 0, 0), Color.WHITE, 2))
	b.add_theme_color_override("font_color", Color.WHITE)
	b.add_theme_color_override("font_disabled_color", Color(0.5, 0.5, 0.55))
	b.add_theme_font_size_override("font_size", 22)
	b.pressed.connect(cb)
	b.pressed.connect(func(): Sfx.play("click"))
	return b

static func label(text: String, size: int = 20, col: Color = Color.WHITE, align: int = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	l.add_theme_constant_override("outline_size", 4)
	l.horizontal_alignment = align
	return l
