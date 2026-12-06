extends RefCounted
## Procedural low-poly 3D models for every playable character.
## Models face -Z (forward), Y is up. build(id) returns:
##   {"root", "kind", "wings": [{"pivot","side","holders"}], "flame": Vector3, "muzzle": Vector3,
##    "mats": [ShaderMaterial], "spin": Node3D (optional), "rings": [Node3D] (optional), "amp": float}

const SHADER := preload("res://shaders/model.gdshader")
const Chars = preload("res://scripts/chars.gd")
## Characters built from the supplied images: the sprite silhouette is inflated into a thick 3D relief
## (assets/models/*.res), textured with the image itself, and the wings flap via a vertex shader.
const RELIEF := {
	"lumen_bird":   {"amp": 0.55, "hz": 2.6, "rest": 0.62, "bw": 0.2, "emit": 0.5, "rim": Color(0.8, 0.9, 1.0), "rim_e": 0.9, "eyes": true, "eye": Color(0.25, 0.45, 1.0), "flame": false, "lag": 1.0},
	"shadow_raven": {"amp": 0.5, "hz": 2.3, "rest": 0.55, "bw": 0.2, "emit": 0.3, "rim": Color(0.4, 0.65, 1.0), "rim_e": 1.6, "eyes": true, "eye": Color(0.3, 0.95, 1.0), "flame": false, "lag": 1.0},
	"ship_6":       {"amp": 0.5, "hz": 3.0, "rest": 0.35, "bw": 0.18, "emit": 0.2, "rim": Color(0.85, 0.92, 1.0), "rim_e": 0.8, "eyes": true, "eye": Color(0.1, 0.2, 0.55), "flame": false, "lag": 0.9},
	"ship_7":       {"amp": 0.5, "hz": 3.0, "rest": 0.35, "bw": 0.18, "emit": 0.12, "rim": Color(0.45, 0.7, 1.0), "rim_e": 1.7, "eyes": true, "eye": Color(0.5, 0.85, 1.0), "flame": false, "lag": 0.9},
	"ship_9":       {"amp": 0.55, "hz": 2.8, "rest": 0.35, "bw": 0.18, "emit": 0.4, "rim": Color(1, 1, 1), "rim_e": 0.8, "eyes": true, "eye": Color(0.1, 0.1, 0.25), "flame": false, "lag": 0.9},
	"bat_1":        {"amp": 0.6, "hz": 2.2, "rest": 0.32, "bw": 0.3, "emit": 0.3, "rim": Color(0.85, 0.55, 1.0), "rim_e": 1.0, "eyes": false, "eye": Color.WHITE, "flame": false, "lag": 1.0, "eyeball": true},
	"ship_1":       {"amp": 0.22, "hz": 1.0, "rest": 0.14, "bw": 0.35, "emit": 0.25, "rim": Color(0.85, 0.75, 1.0), "rim_e": 0.8, "eyes": false, "eye": Color.WHITE, "flame": true, "lag": 0.8},
	"ship_2":       {"amp": 0.03, "hz": 4.0, "rest": 0.0, "bw": 0.6, "emit": 0.2, "rim": Color(0.85, 0.85, 1.0), "rim_e": 0.7, "eyes": false, "eye": Color.WHITE, "flame": true, "lag": 0.8},
	"ship_3":       {"amp": 0.04, "hz": 3.0, "rest": 0.22, "bw": 0.08, "emit": 0.25, "rim": Color(1, 1, 1), "rim_e": 0.8, "eyes": false, "eye": Color.WHITE, "flame": true, "lag": 0.8},
	"ship_4":       {"amp": 0.3, "hz": 1.5, "rest": 0.2, "bw": 0.3, "emit": 0.25, "rim": Color(0.8, 0.85, 1.0), "rim_e": 0.8, "eyes": false, "eye": Color.WHITE, "flame": true, "lag": 0.8},
	"ship_5":       {"amp": 0.03, "hz": 4.0, "rest": 0.0, "bw": 0.6, "emit": 0.2, "rim": Color(0.8, 0.7, 1.0), "rim_e": 0.8, "eyes": false, "eye": Color.WHITE, "flame": true, "lag": 0.8},
}
static var _cache: Dictionary = {}
static var _mats: Array = []

# ------------------------------------------------------------------ materials & meshes
static func lp(a: Color, b: Color, emit: Color = Color(0, 0, 0), e: float = 0.0, axis: Vector3 = Vector3.UP,
		g0: float = -0.5, g1: float = 0.5, rim: Color = Color(0.7, 0.85, 1.0), rim_e: float = 0.45,
		metal: float = 0.0, rough: float = 0.55, smooth: bool = false) -> ShaderMaterial:
	var k := "%s%s%s%s%s%s%s%s%s%s%s%s" % [a, b, emit, e, axis, g0, g1, rim, rim_e, metal, rough, smooth]
	if _cache.has(k):
		return _cache[k]
	var m := ShaderMaterial.new()
	m.shader = SHADER
	m.set_shader_parameter("col_a", a)
	m.set_shader_parameter("col_b", b)
	m.set_shader_parameter("emit_color", emit)
	m.set_shader_parameter("emit_energy", e)
	m.set_shader_parameter("grad_axis", axis)
	m.set_shader_parameter("g0", g0)
	m.set_shader_parameter("g1", g1)
	m.set_shader_parameter("rim_color", rim)
	m.set_shader_parameter("rim_energy", rim_e)
	m.set_shader_parameter("metal", metal)
	m.set_shader_parameter("rough", rough)
	m.set_shader_parameter("smooth_n", smooth)
	_cache[k] = m
	_mats.append(m)
	return m

static func _mk(v: PackedVector3Array, ind: PackedInt32Array) -> ArrayMesh:
	var arr: Array = []
	arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = v
	arr[Mesh.ARRAY_INDEX] = ind
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return m

## Extrude a 2D outline (x, z) into a thin plate of thickness `thick` (y).
static func poly(pts: PackedVector2Array, thick: float) -> ArrayMesh:
	var n := pts.size()
	var idx := Geometry2D.triangulate_polygon(pts)
	if idx.is_empty():
		for i in range(1, n - 1):
			idx.append_array(PackedInt32Array([0, i, i + 1]))
	var v := PackedVector3Array()
	var h := thick * 0.5
	for p in pts:
		v.append(Vector3(p.x, h, p.y))
	for p in pts:
		v.append(Vector3(p.x, -h, p.y))
	var ind := PackedInt32Array()
	for i in range(0, idx.size(), 3):
		ind.append_array(PackedInt32Array([idx[i], idx[i + 1], idx[i + 2]]))
		ind.append_array(PackedInt32Array([n + idx[i], n + idx[i + 2], n + idx[i + 1]]))
	for i in n:
		var j := (i + 1) % n
		ind.append_array(PackedInt32Array([i, j, n + j, i, n + j, n + i]))
	return _mk(v, ind)

static func mirror(pts: PackedVector2Array) -> PackedVector2Array:
	var o := PackedVector2Array()
	for p in pts:
		o.append(Vector2(-p.x, p.y))
	return o

static func leaf(length: float, width: float) -> PackedVector2Array:
	var top := PackedVector2Array()
	var bot := PackedVector2Array()
	var n := 8
	for i in range(0, n + 1):
		var s := float(i) / float(n)
		var half := width * 0.5 * pow(sin(PI * pow(s, 0.7)), 0.8) * (1.0 - 0.2 * s)
		top.append(Vector2(length * s, half))
	for i in range(n - 1, 0, -1):
		var s2 := float(i) / float(n)
		var half2 := width * 0.5 * pow(sin(PI * pow(s2, 0.7)), 0.8) * (1.0 - 0.2 * s2)
		bot.append(Vector2(length * s2, -half2))
	top.append_array(bot)
	return top

static func ellipse_pts(rx: float, rz: float, n: int = 14, cx: float = 0.0, cz: float = 0.0) -> PackedVector2Array:
	var o := PackedVector2Array()
	for i in n:
		var a := TAU * float(i) / float(n)
		o.append(Vector2(cx + cos(a) * rx, cz + sin(a) * rz))
	return o

static func add(parent: Node3D, mesh: Mesh, mat: Material, pos: Vector3 = Vector3.ZERO, rot_deg: Vector3 = Vector3.ZERO, scl: Vector3 = Vector3.ONE) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.material_override = mat
	m.position = pos
	m.rotation_degrees = rot_deg
	m.scale = scl
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(m)
	return m

static func sphere(r: float = 0.5, seg: int = 10, rings: int = 5) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = r
	s.height = r * 2.0
	s.radial_segments = seg
	s.rings = rings
	return s

static func cyl(top: float, bottom: float, h: float, seg: int = 8) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.top_radius = top
	c.bottom_radius = bottom
	c.height = h
	c.radial_segments = seg
	c.rings = 1
	return c

static func bone(parent: Node3D, p0: Vector3, p1: Vector3, r: float, mat: Material) -> void:
	var d := p1 - p0
	var m := add(parent, cyl(r * 0.6, r, d.length(), 5), mat, (p0 + p1) * 0.5)
	m.basis = Basis(Quaternion(Vector3.UP, d.normalized()))

static func pivot(parent: Node3D, pos: Vector3) -> Node3D:
	var p := Node3D.new()
	p.position = pos
	parent.add_child(p)
	return p

# ------------------------------------------------------------------ wings
## Feathered wing: n leaf-shaped feathers fanned from the shoulder. Returns {"pivot","side","holders"}.
static func feather_wing(root: Node3D, side: float, n: int, span: float, chord: float,
		c_in: Color, c_out: Color, emit: Color, e: float, rim: Color, rim_e: float, rainbow: bool = false) -> Dictionary:
	var piv := pivot(root, Vector3(side * 0.16, 0.05, -0.12))
	var holders: Array = []
	for i in n:
		var t := float(i) / float(n - 1)
		var length := span * (0.42 + 0.58 * sin(PI * 0.5 * (0.3 + 0.7 * t)))
		var phi := deg_to_rad(lerpf(64.0, 7.0, t))
		var w := chord * 0.36 * (1.0 - 0.3 * t)
		var holder := pivot(piv, Vector3(side * (0.04 + t * span * 0.26), 0.004 * float(i), -0.08 + t * 0.02))
		var d2 := Vector2(side * cos(phi), sin(phi))
		var node := Node3D.new()
		node.rotation.y = atan2(-d2.y, d2.x)
		holder.add_child(node)
		var ca := c_in.lerp(c_out, t)
		var cb := c_in.lerp(c_out, minf(1.0, t + 0.25))
		if rainbow:
			ca = Color.from_hsv(0.95 - t * 0.85, 0.85, 1.0)
			cb = Color.from_hsv(0.95 - t * 0.85 - 0.06, 0.7, 1.0)
		var mat := lp(ca, cb, emit.lerp(ca, 0.3), e, Vector3.RIGHT, 0.0, length, rim, rim_e)
		add(node, poly(leaf(length, w), 0.025), mat)
		holders.append(holder)
	return {"pivot": piv, "side": side, "holders": holders}

static func tail_feathers(root: Node3D, n: int, length: float, width: float, ca: Color, cb: Color, emit: Color, e: float, rim: Color, rim_e: float, z0: float = 0.55) -> void:
	for i in n:
		var t := float(i) / float(maxi(n - 1, 1)) - 0.5
		var node := Node3D.new()
		node.position = Vector3(0, 0, z0)
		node.rotation.y = deg_to_rad(-90.0 + t * 50.0)
		root.add_child(node)
		var len2 := length * (1.0 - absf(t) * 0.55)
		add(node, poly(leaf(len2, width), 0.022), lp(ca, cb, emit, e, Vector3.RIGHT, 0.0, len2, rim, rim_e))

# ------------------------------------------------------------------ bird family
static func bird(o: Dictionary) -> Dictionary:
	var root := Node3D.new()
	var body_a: Color = o.body_a
	var body_b: Color = o.body_b
	var emit: Color = o.emit
	var e: float = o.e
	var rim: Color = o.rim
	var rim_e: float = o.rim_e
	var bm := lp(body_a, body_b, emit, e, Vector3.UP, -0.2, 0.2, rim, rim_e)
	var caps := CapsuleMesh.new()
	caps.radius = 0.17
	caps.height = 1.05
	caps.radial_segments = 8
	caps.rings = 3
	add(root, caps, bm, Vector3(0, 0, 0.12), Vector3(90, 0, 0))
	add(root, sphere(0.16, 8, 4), bm, Vector3(0, 0.06, -0.55))
	add(root, cyl(0.0, 0.065, 0.24, 5), lp(o.beak, o.beak, o.beak, 0.5), Vector3(0, 0.03, -0.78), Vector3(-90, 0, 0))
	var eye := lp(o.eye, o.eye, o.eye, 3.0)
	add(root, sphere(0.035, 6, 3), eye, Vector3(0.09, 0.1, -0.6))
	add(root, sphere(0.035, 6, 3), eye, Vector3(-0.09, 0.1, -0.6))
	for ci in 3:
		var cn := Node3D.new()
		cn.position = Vector3(0, 0.2, -0.5)
		cn.rotation = Vector3(deg_to_rad(-30.0), deg_to_rad(-90.0 + (ci - 1) * 18.0), 0)
		root.add_child(cn)
		add(cn, poly(leaf(0.3, 0.1), 0.02), lp(o.f_in, o.f_out, emit, e, Vector3.RIGHT, 0.0, 0.3, rim, rim_e))
	tail_feathers(root, int(o.tail_n), float(o.tail_len), 0.3, o.f_in, o.f_out, emit, e, rim, rim_e)
	var wings: Array = []
	for side in [-1.0, 1.0]:
		wings.append(feather_wing(root, side, int(o.n), float(o.span), float(o.chord), o.f_in, o.f_out, emit, e, rim, rim_e, bool(o.get("rainbow", false))))
	return {"root": root, "kind": "bird", "wings": wings, "flame": Vector3.ZERO, "muzzle": Vector3(0, 0, -1.0), "amp": float(o.get("amp", 0.65)), "rest": float(o.get("rest", 0.38))}

# ------------------------------------------------------------------ bats
static func bat_wing_pts(s: float, d: float) -> PackedVector2Array:
	return PackedVector2Array([
		Vector2(0.05, -0.2 * d), Vector2(0.38 * s, -0.42 * d), Vector2(s, -0.08 * d), Vector2(0.84 * s, 0.05 * d),
		Vector2(0.86 * s, 0.38 * d), Vector2(0.66 * s, 0.24 * d), Vector2(0.6 * s, 0.62 * d), Vector2(0.42 * s, 0.42 * d),
		Vector2(0.28 * s, 0.78 * d), Vector2(0.04, 0.55 * d)])

static func bat(s: float, d: float, up: float, eye_r: float, iris: Color, petals: bool) -> Dictionary:
	var root := Node3D.new()
	var sclera := lp(Color(0.85, 0.82, 0.9), Color(1, 1, 1), Color(0.5, 0.4, 0.6), 0.15, Vector3.UP, -0.4, 0.4, Color(0.8, 0.6, 1.0), 0.5, 0.0, 0.3, true)
	add(root, sphere(eye_r, 12, 7), sclera, Vector3(0, 0, 0.1))
	var iris_m := lp(iris, iris.lightened(0.3), iris, 0.6, Vector3.UP, -0.2, 0.2, Color(1, 1, 1), 0.2)
	add(root, cyl(eye_r * 0.52, eye_r * 0.52, 0.06, 12), iris_m, Vector3(0, 0, 0.1 + eye_r * 0.93), Vector3(90, 0, 0))
	add(root, cyl(eye_r * 0.24, eye_r * 0.24, 0.07, 10), lp(Color(0.02, 0.02, 0.05), Color(0.02, 0.02, 0.05)), Vector3(0, 0, 0.1 + eye_r * 0.96), Vector3(90, 0, 0))
	add(root, sphere(eye_r * 0.09, 6, 3), lp(Color.WHITE, Color.WHITE, Color.WHITE, 3.0), Vector3(eye_r * 0.15, eye_r * 0.15, 0.1 + eye_r * 1.0))
	# little ears / brow ridge
	var wing_m := lp(Color(0.2, 0.06, 0.28), Color(0.52, 0.24, 0.62), Color(0.4, 0.12, 0.55), 0.3, Vector3.RIGHT, 0.0, s, Color(0.85, 0.55, 1.0), 0.9)
	var wing_ml := lp(Color(0.2, 0.06, 0.28), Color(0.52, 0.24, 0.62), Color(0.4, 0.12, 0.55), 0.3, Vector3.LEFT, 0.0, s, Color(0.85, 0.55, 1.0), 0.9)
	var bone_m := lp(Color(0.12, 0.03, 0.18), Color(0.12, 0.03, 0.18), Color(0.6, 0.2, 0.8), 0.4)
	var wings: Array = []
	for side in [-1.0, 1.0]:
		var piv := pivot(root, Vector3(side * eye_r * 0.8, 0.05, -0.05))
		piv.rotation.z = side * up
		var pts := bat_wing_pts(s, d)
		if side < 0.0:
			pts = mirror(pts)
		add(piv, poly(pts, 0.03), wing_m if side > 0.0 else wing_ml)
		var sh := Vector3(0, 0, -0.1)
		for tp in [Vector2(s, -0.08 * d), Vector2(0.86 * s, 0.38 * d), Vector2(0.6 * s, 0.62 * d), Vector2(0.28 * s, 0.78 * d)]:
			bone(piv, sh, Vector3(side * tp.x, 0.0, tp.y), 0.022, bone_m)
		wings.append({"pivot": piv, "side": side, "holders": [], "base": side * up})
	if petals:
		for i in 8:
			var a := TAU * float(i) / 8.0
			add(root, sphere(eye_r * 0.32, 6, 3), lp(Color(0.2, 0.06, 0.28), Color(0.5, 0.2, 0.6), Color(0.5, 0.1, 0.5), 0.4),
				Vector3(cos(a) * eye_r * 1.05, sin(a) * eye_r * 1.05, 0.1 + eye_r * 0.2))
	return {"root": root, "kind": "membrane", "wings": wings, "flame": Vector3.ZERO, "muzzle": Vector3(0, 0, -0.6), "amp": 0.6, "hz": 1.9}

# ------------------------------------------------------------------ jets
static func _tri_wing(root: Node3D, pts: PackedVector2Array, side: float, thick: float, ma: Color, mb: Color, emit: Color, e: float, rim: Color, base_ang: float, span: float, pos: Vector3 = Vector3.ZERO) -> Dictionary:
	var piv := pivot(root, pos)
	piv.rotation.z = side * base_ang
	var p := pts
	var axis := Vector3.RIGHT
	if side < 0.0:
		p = mirror(pts)
		axis = Vector3.LEFT
	add(piv, poly(p, thick), lp(ma, mb, emit, e, axis, 0.0, span, rim, 0.7))
	return {"pivot": piv, "side": side, "holders": [], "base": side * base_ang}

static func manta() -> Dictionary:
	var root := Node3D.new()
	var body := lp(Color(0.55, 0.32, 0.9), Color(0.9, 0.78, 1.0), Color(0.5, 0.3, 1.0), 0.25, Vector3.UP, -0.1, 0.2, Color(0.8, 0.7, 1.0), 0.7)
	add(root, poly(PackedVector2Array([Vector2(0, -1.35), Vector2(0.55, -0.3), Vector2(0.4, 0.7), Vector2(0, 1.0), Vector2(-0.4, 0.7), Vector2(-0.55, -0.3)]), 0.2), body)
	add(root, sphere(0.5, 8, 4), lp(Color(0.85, 0.75, 1.0), Color(1, 1, 1), Color(0.6, 0.5, 1.0), 0.3), Vector3(0, 0.1, -0.1), Vector3.ZERO, Vector3(0.45, 0.35, 1.5))
	add(root, sphere(0.5, 8, 4), lp(Color(0.2, 0.9, 1.0), Color(0.7, 1, 1), Color(0.2, 0.9, 1.0), 2.0), Vector3(0, 0.2, -0.65), Vector3.ZERO, Vector3(0.28, 0.2, 0.5))
	add(root, cyl(0.0, 0.07, 1.3, 5), lp(Color(0.5, 0.3, 0.9), Color(0.9, 0.8, 1.0)), Vector3(0, 0, 1.55), Vector3(90, 0, 0))
	var wpts := PackedVector2Array([Vector2(0.1, -0.9), Vector2(0.7, -0.55), Vector2(1.85, 0.15), Vector2(1.55, 0.38), Vector2(0.8, 0.42), Vector2(0.1, 0.75)])
	var wings: Array = []
	for side in [-1.0, 1.0]:
		wings.append(_tri_wing(root, wpts, side, 0.09, Color(0.5, 0.28, 0.85), Color(0.92, 0.8, 1.0), Color(0.6, 0.35, 1.0), 0.3, Color(0.9, 0.8, 1.0), 0.15, 1.85, Vector3(side * 0.3, 0, 0)))
	return {"root": root, "kind": "membrane", "wings": wings, "flame": Vector3(0, 0, 1.0), "muzzle": Vector3(0, 0.1, -1.3), "amp": 0.3, "hz": 1.0}

static func paper() -> Dictionary:
	var root := Node3D.new()
	var wpts := PackedVector2Array([Vector2(0.0, -1.4), Vector2(1.6, 0.65), Vector2(0.0, 0.5)])
	var wings: Array = []
	for side in [-1.0, 1.0]:
		wings.append(_tri_wing(root, wpts, side, 0.05, Color(0.65, 0.5, 0.95), Color(0.97, 0.93, 1.0), Color(0.6, 0.45, 1.0), 0.2, Color(1, 1, 1), 0.22, 1.6, Vector3(side * 0.02, 0, 0)))
	add(root, poly(PackedVector2Array([Vector2(0, -1.0), Vector2(-0.38, 0.5), Vector2(0.0, 0.5)]), 0.05), lp(Color(0.45, 0.3, 0.8), Color(0.8, 0.7, 1.0)), Vector3(0, -0.04, 0), Vector3(0, 0, 90))
	add(root, poly(PackedVector2Array([Vector2(0, -1.4), Vector2(0.04, 0.5), Vector2(-0.04, 0.5)]), 0.12), lp(Color(0.75, 0.6, 1.0), Color.WHITE, Color(0.6, 0.5, 1), 0.4), Vector3(0, 0.02, 0))
	return {"root": root, "kind": "jet", "wings": wings, "flame": Vector3(0, 0, 0.6), "muzzle": Vector3(0, 0, -1.4), "amp": 0.05}

static func lancer() -> Dictionary:
	var root := Node3D.new()
	var hull := lp(Color(0.5, 0.3, 0.85), Color(0.95, 0.9, 1.0), Color(0.5, 0.3, 1.0), 0.2, Vector3.FORWARD, -1.2, 1.2, Color(0.8, 0.8, 1.0), 0.6)
	add(root, cyl(0.04, 0.22, 2.5, 8), hull, Vector3(0, 0, 0.0), Vector3(-90, 0, 0))
	add(root, sphere(0.5, 8, 5), lp(Color(0.2, 0.8, 1.0), Color(0.8, 1, 1), Color(0.2, 0.9, 1.0), 1.8), Vector3(0, 0.17, -0.35), Vector3.ZERO, Vector3(0.3, 0.24, 0.7))
	var wpts := PackedVector2Array([Vector2(0.1, -0.15), Vector2(1.5, 0.3), Vector2(1.45, 0.7), Vector2(0.1, 0.72)])
	var wings: Array = []
	for side in [-1.0, 1.0]:
		wings.append(_tri_wing(root, wpts, side, 0.07, Color(0.45, 0.28, 0.8), Color(0.9, 0.85, 1.0), Color(0.5, 0.3, 1.0), 0.2, Color(0.9, 0.9, 1.0), 0.0, 1.5, Vector3(side * 0.1, 0, 0.1)))
		var pod := lp(Color(0.6, 0.6, 0.75), Color(0.95, 0.95, 1.0), Color(0.4, 0.5, 1.0), 0.3, Vector3.FORWARD, -0.5, 0.5)
		add(root, cyl(0.15, 0.18, 1.0, 8), pod, Vector3(side * 1.47, 0, 0.45), Vector3(90, 0, 0))
		add(root, sphere(0.5, 6, 3), lp(Color(0.2, 0.9, 1.0), Color.WHITE, Color(0.3, 1, 1), 2.5), Vector3(side * 1.47, 0, 0.98), Vector3.ZERO, Vector3(0.3, 0.3, 0.2))
		add(root, poly(PackedVector2Array([Vector2(0.1, -0.7), Vector2(0.62 , -0.42), Vector2(0.1, -0.4)]) if side > 0.0 else PackedVector2Array([Vector2(-0.1, -0.7), Vector2(-0.62, -0.42), Vector2(-0.1, -0.4)]), 0.05), hull, Vector3(0, 0, 0))
	add(root, poly(PackedVector2Array([Vector2(0, 0.6), Vector2(-0.65, 1.05), Vector2(0, 1.1)]), 0.06), hull, Vector3(0, 0.0, 0), Vector3(0, 0, 90))
	return {"root": root, "kind": "jet", "wings": wings, "flame": Vector3(0, 0, 1.1), "muzzle": Vector3(0, 0, -1.3), "amp": 0.04}

static func needle() -> Dictionary:
	var root := Node3D.new()
	var hull := lp(Color(0.85, 0.85, 0.98), Color(1, 1, 1), Color(0.5, 0.4, 1.0), 0.15, Vector3.UP, -0.2, 0.2, Color(0.7, 0.6, 1.0), 0.7)
	add(root, cyl(0.02, 0.17, 3.2, 8), hull, Vector3(0, 0, -0.1), Vector3(-90, 0, 0))
	add(root, sphere(0.5, 8, 4), lp(Color(0.25, 0.1, 0.45), Color(0.6, 0.3, 1.0), Color(0.6, 0.2, 1.0), 1.2), Vector3(0, 0.12, -0.2), Vector3.ZERO, Vector3(0.22, 0.18, 0.6))
	var wpts := PackedVector2Array([Vector2(0.1, 0.0), Vector2(1.15, 0.95), Vector2(0.1, 0.95)])
	var wings: Array = []
	var purple := lp(Color(0.5, 0.2, 0.9), Color(0.8, 0.5, 1.0), Color(0.7, 0.3, 1.0), 1.0, Vector3.UP, -0.1, 0.1)
	for side in [-1.0, 1.0]:
		wings.append(_tri_wing(root, wpts, side, 0.06, Color(0.8, 0.8, 0.95), Color(1, 1, 1), Color(0.5, 0.4, 1.0), 0.15, Color(0.7, 0.6, 1.0), 0.0, 1.15, Vector3(side * 0.1, 0, 0.3)))
		add(root, cyl(0.2, 0.2, 0.05, 6), purple, Vector3(side * 0.62, 0.04, 0.95))
		var fin := Node3D.new()
		fin.position = Vector3(side * 0.12, 0.1, 0.9)
		fin.rotation_degrees = Vector3(0, 0, side * -28.0)
		root.add_child(fin)
		add(fin, poly(PackedVector2Array([Vector2(0, 0), Vector2(0.45, 0.4), Vector2(0, 0.55)]), 0.04), hull, Vector3.ZERO, Vector3(0, 0, 90))
	return {"root": root, "kind": "jet", "wings": wings, "flame": Vector3(0, 0, 1.5), "muzzle": Vector3(0, 0, -1.7), "amp": 0.03}

static func moth() -> Dictionary:
	var root := Node3D.new()
	add(root, sphere(0.5, 8, 5), lp(Color(0.6, 0.5, 0.85), Color(0.95, 0.9, 1.0), Color(0.5, 0.4, 0.9), 0.2), Vector3(0, 0, 0.1), Vector3.ZERO, Vector3(0.36, 0.34, 1.3))
	add(root, sphere(0.5, 8, 4), lp(Color(0.9, 0.85, 1.0), Color.WHITE, Color(0.6, 0.5, 1), 0.3), Vector3(0, 0.05, -0.6), Vector3.ZERO, Vector3(0.34, 0.32, 0.34))
	for side in [-1.0, 1.0]:
		bone(root, Vector3(side * 0.08, 0.1, -0.7), Vector3(side * 0.35, 0.45, -1.15), 0.015, lp(Color(0.6, 0.5, 0.9), Color.WHITE))
		add(root, sphere(0.045, 5, 3), lp(Color.WHITE, Color.WHITE, Color(0.7, 0.6, 1), 2.0), Vector3(side * 0.35, 0.45, -1.15))
	var wings: Array = []
	var fore := ellipse_pts(0.95, 0.75, 16, 0.95, -0.15)
	var hind := ellipse_pts(0.6, 0.5, 12, 0.6, 0.55)
	for side in [-1.0, 1.0]:
		var piv := pivot(root, Vector3(side * 0.1, 0.05, -0.05))
		var f := fore
		var h := hind
		var axis := Vector3.RIGHT
		if side < 0.0:
			f = mirror(fore)
			h = mirror(hind)
			axis = Vector3.LEFT
		add(piv, poly(f, 0.04), lp(Color(0.45, 0.3, 0.85), Color(0.9, 0.78, 1.0), Color(0.6, 0.4, 1.0), 0.3, axis, 0.0, 1.9, Color(0.9, 0.85, 1.0), 0.7))
		var st := ellipse_pts(0.55, 0.4, 12, 0.95, -0.15)
		if side < 0.0:
			st = mirror(st)
		add(piv, poly(st, 0.045), lp(Color(0.85, 0.7, 1.0), Color(1, 0.95, 1.0), Color(0.8, 0.6, 1.0), 0.5, axis, 0.0, 1.5), Vector3(0, 0.01, 0))
		add(piv, poly(h, 0.04), lp(Color(0.4, 0.25, 0.8), Color(0.8, 0.65, 1.0), Color(0.5, 0.3, 1.0), 0.3, axis, 0.0, 1.2, Color(0.9, 0.85, 1.0), 0.6), Vector3(0, -0.01, 0))
		wings.append({"pivot": piv, "side": side, "holders": [], "base": side * 0.15})
	return {"root": root, "kind": "membrane", "wings": wings, "flame": Vector3.ZERO, "muzzle": Vector3(0, 0, -1.0), "amp": 0.5, "hz": 1.6}

# ------------------------------------------------------------------ cube & orb
static func trunc_cube() -> Array:
	var k := 0.41421356
	var pts: Array = []
	var signs: Array = []
	for sx in [-1.0, 1.0]:
		for sy in [-1.0, 1.0]:
			for sz in [-1.0, 1.0]:
				signs.append(Vector3(sx, sy, sz))
	for s in signs:
		for ax in 3:
			var p: Vector3 = s
			p[ax] = s[ax] * k
			pts.append(p)
	var ov := PackedVector3Array()
	var oi := PackedInt32Array()
	for d in [Vector3.RIGHT, Vector3.LEFT, Vector3.UP, Vector3.DOWN, Vector3.BACK, Vector3.FORWARD]:
		var face: Array = []
		for p in pts:
			if p.dot(d) > 0.99:
				face.append(p)
		var u: Vector3 = d.cross(Vector3.UP if absf(d.y) < 0.9 else Vector3.RIGHT).normalized()
		var v2: Vector3 = d.cross(u)
		face.sort_custom(func(a, b): return atan2(a.dot(v2), a.dot(u)) < atan2(b.dot(v2), b.dot(u)))
		var base := ov.size()
		for p in face:
			ov.append(p)
		for i in range(1, face.size() - 1):
			oi.append_array(PackedInt32Array([base, base + i, base + i + 1]))
	var tv := PackedVector3Array()
	var ti := PackedInt32Array()
	for s in signs:
		var base2 := tv.size()
		for p in pts:
			if p.dot(s) > (2.0 + k) - 0.01:
				tv.append(p)
		ti.append_array(PackedInt32Array([base2, base2 + 1, base2 + 2]))
	return [_mk(ov, oi), _mk(tv, ti)]

static func cube() -> Dictionary:
	var root := Node3D.new()
	var spin := Node3D.new()
	root.add_child(spin)
	var body := Node3D.new()
	spin.add_child(body)
	var c := Vector3(1, 1, 1).normalized()
	body.basis = Basis(Quaternion(c, Vector3(0, 0.45, -1.0).normalized()))
	var meshes := trunc_cube()
	var sc := 0.78
	var black := lp(Color(0.02, 0.02, 0.04), Color(0.1, 0.1, 0.14), Color(0.2, 0.25, 0.4), 0.2, Vector3.UP, -1.0, 1.0, Color(0.7, 0.85, 1.0), 0.9, 0.5, 0.25)
	add(body, meshes[0], black, Vector3.ZERO, Vector3.ZERO, Vector3.ONE * sc)
	var glow := lp(Color(0.2, 0.6, 0.9), Color(0.7, 1.0, 1.0), Color(0.3, 0.9, 1.0), 1.6, Vector3.UP, -1.0, 1.0, Color.WHITE, 0.6)
	add(body, meshes[1], glow, Vector3.ZERO, Vector3.ZERO, Vector3.ONE * sc * 1.004)
	# the all-seeing eye on the corner that faces the camera
	var eye_pos := c * (2.0 + 0.41421356) / sqrt(3.0) * sc
	var eb := Basis(Quaternion(Vector3.UP, c))
	var e1 := add(body, cyl(0.2, 0.2, 0.05, 12), lp(Color.WHITE, Color(0.8, 1, 1), Color(0.5, 1, 1), 1.0), eye_pos + c * 0.03)
	e1.basis = eb
	var e2 := add(body, cyl(0.11, 0.11, 0.06, 10), lp(Color(0.02, 0.05, 0.1), Color(0.02, 0.05, 0.1)), eye_pos + c * 0.05)
	e2.basis = eb
	return {"root": root, "kind": "cube", "wings": [], "flame": Vector3(0, -0.6, 0.6), "muzzle": Vector3(0, 0, -1.3), "spin": spin, "amp": 0.0}

static func orb() -> Dictionary:
	var root := Node3D.new()
	var spin := Node3D.new()
	root.add_child(spin)
	add(spin, sphere(0.85, 24, 12), lp(Color(0.65, 0.05, 0.18), Color(1.0, 0.35, 0.45), Color(0.9, 0.1, 0.25), 0.35, Vector3.UP, -0.85, 0.85, Color(1.0, 0.7, 0.8), 0.9, 0.35, 0.22, true))
	var gold := lp(Color(1.0, 0.7, 0.2), Color(1.0, 0.9, 0.5), Color(1.0, 0.7, 0.2), 1.2, Vector3.UP, -1, 1, Color(1, 1, 0.8), 0.5, 0.8, 0.3, true)
	var rings: Array = []
	for i in 2:
		var r := Node3D.new()
		root.add_child(r)
		var tm := TorusMesh.new()
		tm.inner_radius = 1.12 + 0.12 * i
		tm.outer_radius = 1.2 + 0.12 * i
		tm.rings = 28
		tm.ring_segments = 6
		add(r, tm, gold, Vector3.ZERO, Vector3.ZERO, Vector3.ONE)
		r.rotation_degrees = Vector3(70.0 + 40.0 * i, 0, 20.0 * i)
		rings.append(r)
	return {"root": root, "kind": "orb", "wings": [], "flame": Vector3(0, 0, 1.0), "muzzle": Vector3(0, 0, -1.0), "spin": spin, "rings": rings, "amp": 0.0}

# ------------------------------------------------------------------ image-based relief characters
static func relief(id: String) -> Dictionary:
	var cfg: Dictionary = RELIEF[id]
	var mesh: Mesh = load("res://assets/models/%s.res" % id)
	var meta: Dictionary = mesh.get_meta("meta")
	var root := Node3D.new()
	var mat := ShaderMaterial.new()
	mat.shader = SHADER
	mat.set_shader_parameter("use_tex", true)
	mat.set_shader_parameter("albedo_tex", Chars.tex(id))
	mat.set_shader_parameter("tex_emit", float(cfg.emit) * 0.45)
	mat.set_shader_parameter("rim_color", cfg.rim)
	mat.set_shader_parameter("rim_energy", float(cfg.rim_e))
	mat.set_shader_parameter("flap_amp", float(cfg.amp))
	mat.set_shader_parameter("flap_rest", float(cfg.rest))
	mat.set_shader_parameter("flap_lag", float(cfg.lag))
	mat.set_shader_parameter("body_w", float(cfg.bw))
	mat.set_shader_parameter("rough", 0.6)
	_mats.append(mat)
	var mi := add(root, mesh, mat)
	mi.extra_cull_margin = 3.0
	var nose: Array = meta.nose
	if bool(cfg.eyes):
		var em := lp(cfg.eye, cfg.eye, cfg.eye, 3.0)
		for sx in [-1.0, 1.0]:
			add(root, sphere(0.045, 6, 3), em, Vector3(float(nose[0]) + sx * 0.07, 0.1, float(nose[1]) + 0.26))
	if bool(cfg.get("eyeball", false)):
		# one big eyeball: iris and pupil point FORWARD (-Z), the direction of travel
		var ee: Array = meta.eye
		var ep := Vector3(float(ee[0]), 0.22, float(ee[1]))
		var er := 0.42
		add(root, sphere(er, 14, 8), lp(Color(0.85, 0.82, 0.92), Color(1, 1, 1), Color(0.5, 0.4, 0.6), 0.15, Vector3.UP, -0.4, 0.4, Color(0.8, 0.6, 1.0), 0.5, 0.0, 0.3, true), ep)
		var iris := Color(0.95, 0.55, 0.15)
		var ib := Basis(Quaternion(Vector3.UP, Vector3(0, 0, -1)))
		var i1 := add(root, cyl(er * 0.55, er * 0.55, 0.06, 14), lp(iris, iris.lightened(0.3), iris, 0.7, Vector3.UP, -0.2, 0.2, Color.WHITE, 0.2), ep + Vector3(0, 0, -er * 0.93))
		i1.basis = ib
		var i2 := add(root, cyl(er * 0.26, er * 0.26, 0.07, 12), lp(Color(0.02, 0.02, 0.05), Color(0.02, 0.02, 0.05)), ep + Vector3(0, 0, -er * 0.97))
		i2.basis = ib
		add(root, sphere(er * 0.09, 6, 3), lp(Color.WHITE, Color.WHITE, Color.WHITE, 3.0), ep + Vector3(er * 0.15, er * 0.18, -er * 1.0))
	var fl := Vector3.ZERO
	if bool(cfg.flame):
		fl = Vector3(0.0, 0.0, float(meta.tail_z) + 0.05)
	return {"root": root, "kind": "relief", "wings": [], "flame": fl, "muzzle": Vector3(float(nose[0]), 0.1, float(nose[1])),
		"amp": float(cfg.amp), "hz": float(cfg.hz), "rest": float(cfg.rest), "bw": float(cfg.bw), "halfw": float(meta.halfw)}

## Drive the shader wing flap of a relief model (rig, enemies and bosses all use this).
static func flap(model: Dictionary, ph: float, amp_scale: float = 1.0) -> void:
	for m in model.mats:
		m.set_shader_parameter("flap_ph", ph)
		m.set_shader_parameter("flap_amp", float(model.amp) * amp_scale)

# ------------------------------------------------------------------ factory
static func build(id: String, face_player: bool = false) -> Dictionary:
	_cache = {}
	_mats = []
	var r: Dictionary
	if RELIEF.has(id):
		r = relief(id)
		r["mats"] = _mats.duplicate()
		if face_player:
			r.root.rotation.y = PI
		return r
	match id:
		"lumen_bird":
			r = bird({"n": 13, "span": 2.55, "chord": 1.25, "rest": 0.5, "f_in": Color(1, 1, 1), "f_out": Color(0.62, 0.8, 1.0),
				"body_a": Color(0.8, 0.9, 1.0), "body_b": Color(1, 1, 1), "emit": Color(0.8, 0.92, 1.0), "e": 0.28,
				"rim": Color(0.8, 0.9, 1.0), "rim_e": 0.6, "tail_n": 9, "tail_len": 1.3, "beak": Color(1.0, 0.85, 0.4),
				"eye": Color(0.3, 0.5, 1.0), "amp": 0.42})
		"shadow_raven":
			r = bird({"n": 13, "span": 2.4, "chord": 1.2, "rest": 0.5, "f_in": Color(0.2, 0.25, 0.45), "f_out": Color(0.06, 0.08, 0.2),
				"body_a": Color(0.05, 0.07, 0.16), "body_b": Color(0.2, 0.26, 0.5), "emit": Color(0.1, 0.2, 0.6), "e": 0.4,
				"rim": Color(0.4, 0.65, 1.0), "rim_e": 1.4, "tail_n": 7, "tail_len": 1.1, "beak": Color(0.5, 0.6, 0.9),
				"eye": Color(0.3, 0.9, 1.0), "amp": 0.45})
		"ship_6":
			r = bird({"n": 7, "span": 1.9, "chord": 0.5, "f_in": Color(1, 1, 1), "f_out": Color(0.8, 0.9, 1.0),
				"body_a": Color(0.9, 0.93, 1.0), "body_b": Color(1, 1, 1), "emit": Color(0.8, 0.9, 1.0), "e": 0.2,
				"rim": Color(0.8, 0.9, 1.0), "rim_e": 0.6, "tail_n": 3, "tail_len": 0.85, "beak": Color(1, 0.8, 0.4),
				"eye": Color(0.2, 0.3, 0.6), "amp": 0.55})
		"ship_7":
			r = bird({"n": 7, "span": 1.85, "chord": 0.55, "f_in": Color(0.08, 0.08, 0.12), "f_out": Color(0.02, 0.02, 0.05),
				"body_a": Color(0.02, 0.02, 0.05), "body_b": Color(0.12, 0.14, 0.22), "emit": Color(0.1, 0.2, 0.5), "e": 0.3,
				"rim": Color(0.45, 0.7, 1.0), "rim_e": 1.6, "tail_n": 3, "tail_len": 0.85, "beak": Color(0.4, 0.5, 0.8),
				"eye": Color(0.5, 0.8, 1.0), "amp": 0.55})
		"ship_9":
			r = bird({"n": 9, "span": 1.85, "chord": 0.6, "f_in": Color(1, 0.3, 0.3), "f_out": Color(0.3, 0.4, 1.0),
				"body_a": Color(1.0, 0.8, 0.2), "body_b": Color(0.3, 0.9, 0.5), "emit": Color(1, 1, 1), "e": 0.3,
				"rim": Color(1, 1, 1), "rim_e": 0.8, "tail_n": 5, "tail_len": 0.9, "beak": Color(1, 0.7, 0.2),
				"eye": Color(0.1, 0.1, 0.2), "rainbow": true, "amp": 0.65})
		"bat_1": r = bat(1.7, 1.0, 0.55, 0.46, Color(0.95, 0.55, 0.15), false)
		"ship_1": r = manta()
		"ship_3": r = paper()
		"ship_2": r = lancer()
		"ship_5": r = needle()
		"ship_4": r = moth()
		"cube": r = cube()
		"ship_8": r = orb()
		_: r = manta()
	r["mats"] = _mats.duplicate()
	if face_player:
		r.root.rotation.y = PI
	return r
