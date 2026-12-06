extends RefCounted
## "Hangar studio": a self-lit 3D showcase (key light, cool rim light, glowing pedestal) that frames
## any character automatically. Used for the live hangar preview and to bake the card thumbnails.

const CharRigS = preload("res://scripts/charrig.gd")
const Chars = preload("res://scripts/chars.gd")

static func build(id: String, sz: Vector2i, autoplay: bool, elev: float = 0.62) -> SubViewport:
	var vp := SubViewport.new()
	vp.size = sz
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.45, 0.5, 0.75)
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	vp.add_child(we)
	var key := DirectionalLight3D.new()
	key.light_color = Color(1.0, 0.93, 0.82)
	key.light_energy = 1.05
	key.basis = Basis.looking_at(Vector3(-0.5, -0.7, -0.8).normalized(), Vector3.UP)
	vp.add_child(key)
	var rimlight := DirectionalLight3D.new()
	rimlight.light_color = Color(0.45, 0.65, 1.0)
	rimlight.light_energy = 1.2
	rimlight.basis = Basis.looking_at(Vector3(0.6, -0.3, 0.9).normalized(), Vector3.UP)
	vp.add_child(rimlight)
	var rig := CharRigS.new()
	rig.autoplay = autoplay
	vp.add_child(rig)
	var c := Chars.get_char(id)
	rig.setup(c, null)
	rig.t = 0.0
	rig.animate(0.0, 45.0, false, 0.0)
	var b := rig.bounds()
	var rxz := sqrt(b.x * b.x + b.z * b.z)
	var cam := Camera3D.new()
	cam.fov = 32.0
	vp.add_child(cam)
	var aspect := float(sz.x) / float(sz.y)
	var th := tan(deg_to_rad(cam.fov * 0.5))
	var need_h := (b.y + rxz * 0.3) * 1.0
	var need_w := rxz * 0.92
	var d := maxf(need_h / th, need_w / (th * aspect)) + rxz * 0.15
	cam.position = Vector3(0, d * elev, d)
	cam.look_at_from_position(cam.position, Vector3(0, b.y * 0.12, 0), Vector3.UP)
	# glowing pedestal under the model
	var pad := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(rxz * 3.4, rxz * 3.4)
	pad.mesh = q
	var pm := StandardMaterial3D.new()
	pm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	pm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	pm.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	pm.albedo_texture = CharRigS.glow_texture()
	var tr: Color = c.trail
	pm.albedo_color = Color(tr.r, tr.g, tr.b, 0.45)
	pad.material_override = pm
	pad.rotation_degrees = Vector3(-90, 0, 0)
	pad.position = Vector3(0, -b.y - 0.35, 0)
	vp.add_child(pad)
	return vp
