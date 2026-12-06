extends Node3D
## Animated 3D character. The model comes from models.gd (procedural low-poly meshes); this node
## animates it: wings flap (feathers ripple), membranes beat, jets flex and burn, the cube hovers
## and spins, the orb's rings orbit. Everything reacts to speed, thrust, steering, shooting and damage.

const Models = preload("res://scripts/models.gd")
static var _glow_tex: Texture2D

var kind := "jet"
var t := 0.0
var autoplay := false
var size := 3.4
var trail := Color.WHITE
var body: Node3D
var model: Dictionary
var wings: Array = []
var flame: MeshInstance3D
var aura: MeshInstance3D
var muzzle: MeshInstance3D
var flash_t := 0.0
var _phase := randf() * 6.0
var _amp := 0.6
var _hz := 2.4
var _rest := 0.38
var _bw := 0.0

static func glow_texture() -> Texture2D:
	if _glow_tex == null:
		var gt := GradientTexture2D.new()
		var g := Gradient.new()
		g.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0.35), Color(1, 1, 1, 0)])
		g.offsets = PackedFloat32Array([0.0, 0.35, 1.0])
		gt.gradient = g
		gt.fill = GradientTexture2D.FILL_RADIAL
		gt.fill_from = Vector2(0.5, 0.5)
		gt.fill_to = Vector2(1.0, 0.5)
		gt.width = 128
		gt.height = 128
		_glow_tex = gt
	return _glow_tex

func _mk_glow(col: Color, sz: float, pos: Vector3) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(sz, sz)
	m.mesh = q
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.albedo_texture = glow_texture()
	mat.albedo_color = col
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	mat.billboard_keep_scale = true
	m.material_override = mat
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	m.position = pos
	add_child(m)
	return m

func setup(c: Dictionary, _tex: Texture2D = null) -> void:
	size = float(c.size)
	trail = c.trail
	model = Models.build(c.id)
	kind = model.kind
	wings = model.wings
	_amp = float(model.get("amp", 0.6))
	_hz = float(model.get("hz", 2.4))
	_rest = float(model.get("rest", 0.38))
	_bw = float(model.get("bw", 0.0))
	body = Node3D.new()
	var k := size / 3.4 * 1.4
	body.scale = Vector3.ONE * k
	add_child(body)
	body.add_child(model.root)
	aura = _mk_glow(Color(trail.r, trail.g, trail.b, 0.16), size * 1.7, Vector3(0, 0, 0.3))
	var fp: Vector3 = model.flame
	if fp != Vector3.ZERO:
		flame = _mk_glow(Color(trail.r * 1.2, trail.g * 1.1, trail.b * 1.4, 0.95), size * 0.6, fp * k)
	var mp: Vector3 = model.muzzle
	muzzle = _mk_glow(Color(0.7, 1.0, 1.0, 1.0), size * 0.45, mp * k)
	muzzle.visible = false

func flash() -> void:
	flash_t = 0.07

func set_tint(c: Color) -> void:
	for m in model.mats:
		m.set_shader_parameter("tint", Vector3(c.r, c.g, c.b))

func _process(dt: float) -> void:
	if autoplay:
		animate(dt, 45.0 + sin(t) * 10.0, false, sin(t * 0.8) * 6.0)
		rotation.y = sin(t * 0.45) * 0.8 + 0.5

func animate(dt: float, speed: float, boosting: bool, bank: float) -> void:
	t += dt
	var steer := clampf(bank * 0.025, -0.55, 0.55)
	match kind:
		"bird":
			var hz := _hz * 0.0 + 2.2 + speed * 0.03 + (1.8 if boosting else 0.0)
			var ph := (t + _phase) * hz * TAU
			var a := sin(ph) * _amp + _rest
			for w in wings:
				var side: float = w.side
				w.pivot.rotation.z = side * a
				var hs: Array = w.holders
				for i in hs.size():
					var f := float(i) / float(maxi(hs.size() - 1, 1))
					hs[i].rotation.z = side * sin(ph - 0.9 * f) * 0.28 * f
			model.root.position.y = -sin(ph) * 0.1
			model.root.rotation.x = cos(ph) * 0.05
		"membrane":
			var ph2 := (t + _phase) * (_hz + speed * 0.012 + (1.0 if boosting else 0.0)) * TAU
			for w in wings:
				var side2: float = w.side
				var base: float = float(w.get("base", 0.1 * side2))
				w.pivot.rotation.z = base + side2 * sin(ph2) * _amp
			model.root.position.y = sin(ph2 + 1.2) * 0.1
		"jet":
			for w in wings:
				var side3: float = w.side
				var base3: float = float(w.get("base", 0.0))
				w.pivot.rotation.z = base3 + side3 * (sin(t * 4.0) * _amp + (-0.08 if boosting else 0.0))
			model.root.position.y = sin(t * 2.4) * 0.05
		"relief":
			var hzr := _hz + speed * 0.012 + (0.8 if boosting else 0.0)
			var phr := (t + _phase) * hzr * TAU
			Models.flap(model, phr, 1.0 + (0.35 if boosting else 0.0))
			model.root.position.y = sin(phr + 1.0) * 0.06
		"cube":
			model.spin.rotate_z(dt * 0.9)
			model.root.position.y = sin(t * 2.0) * 0.1
			var br := 1.0 + sin(t * 2.5) * 0.02
			model.root.scale = Vector3(br, br, br)
		"orb":
			model.spin.rotate_x(dt * 1.4)
			model.spin.rotate_y(dt * 0.6)
			var i := 0
			for r in model.rings:
				r.rotate_y(dt * (1.2 + i * 0.7))
				r.rotate_x(dt * 0.4 * (1.0 - i))
				i += 1
			model.root.position.y = sin(t * 3.0) * 0.06
	body.rotation.y = -steer * 0.7
	body.rotation.z = -steer * 0.9
	body.rotation.x = 0.28 + (0.1 if boosting else 0.0)
	if flame:
		var fs := (0.8 + speed * 0.012 + (0.9 if boosting else 0.0)) * (0.9 + 0.1 * sin(t * 45.0))
		flame.scale = Vector3.ONE * fs
	aura.scale = Vector3.ONE * (1.0 + 0.08 * sin(t * 3.0) + (0.25 if boosting else 0.0))
	if flash_t > 0.0:
		flash_t -= dt
		muzzle.visible = true
		muzzle.scale = Vector3.ONE * (1.0 + randf() * 0.3)
	else:
		muzzle.visible = false

## Half-extents of the model in rig space (used by the hangar camera to frame every character).
func bounds() -> Vector3:
	var lo := Vector3(1e9, 1e9, 1e9)
	var hi := Vector3(-1e9, -1e9, -1e9)
	var stack: Array = [[body, Transform3D.IDENTITY]]
	while not stack.is_empty():
		var it: Array = stack.pop_back()
		var n: Node3D = it[0]
		var xf: Transform3D = it[1] * n.transform
		if n is MeshInstance3D and n.mesh:
			var bb: AABB = xf * n.mesh.get_aabb()
			lo = lo.min(bb.position)
			hi = hi.max(bb.end)
		for ch in n.get_children():
			if ch is Node3D:
				stack.append([ch, xf])
	var ext := Vector3(maxf(absf(lo.x), absf(hi.x)), maxf(absf(lo.y), absf(hi.y)), maxf(absf(lo.z), absf(hi.z)))
	if kind == "relief":
		var wl := maxf(ext.x - _bw, 0.0)
		ext.y += wl * sin(_rest + _amp)
		ext.x -= wl * (1.0 - cos(_rest + _amp))
	return ext
