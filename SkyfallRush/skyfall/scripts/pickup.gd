extends Node3D
## Coins and power-ups.

const PU := {
	"coin":   {"col": Color(1.0, 0.85, 0.2), "name": "COIN"},
	"repair": {"col": Color(0.3, 1.0, 0.4), "name": "HULL REPAIR"},
	"energy": {"col": Color(0.3, 0.9, 1.0), "name": "ENERGY CELL"},
	"rapid":  {"col": Color(1.0, 0.55, 0.15), "name": "RAPID FIRE"},
	"triple": {"col": Color(1.0, 0.3, 0.9), "name": "TRIPLE SHOT"},
	"magnet": {"col": Color(0.4, 0.5, 1.0), "name": "MAGNET"},
	"bomb":   {"col": Color(1.0, 0.25, 0.25), "name": "EMP BOMB"},
	"x2":     {"col": Color(1.0, 0.95, 0.5), "name": "SCORE x2"},
	"slowmo": {"col": Color(0.5, 1.0, 0.9), "name": "TIME WARP"},
	"aegis":  {"col": Color(1.0, 0.85, 0.2), "name": "AEGIS (INVINCIBLE)"},
}

var kind := "coin"
var dead := false
var core: MeshInstance3D
var ring: MeshInstance3D
var t := randf() * 6.0

func setup(g, k: String) -> void:
	kind = k
	var col: Color = PU[k].col
	core = MeshInstance3D.new()
	if k == "coin":
		core.mesh = g.mesh_for("cyl")
		core.scale = Vector3(0.9, 0.12, 0.9)
		core.rotation.x = PI / 2.0
	else:
		core.mesh = g.mesh_for("sphere")
		core.scale = Vector3.ONE * 1.1
	core.material_override = g.mat_for(col, col, 2.5, true)
	add_child(core)
	if k != "coin":
		ring = MeshInstance3D.new()
		ring.mesh = g.mesh_for("torus")
		ring.scale = Vector3.ONE * 1.4
		ring.material_override = g.mat_for(Color.WHITE, col, 2.0, true)
		add_child(ring)

func tick(dt: float, g) -> void:
	t += dt
	if kind == "coin":
		core.rotation.y += 4.0 * dt
		core.rotation.x = PI / 2.0
	else:
		ring.rotate_x(2.0 * dt)
		ring.rotate_z(1.3 * dt)
		core.scale = Vector3.ONE * (1.05 + sin(t * 5.0) * 0.12)
	# magnet pull: power-up pulls everything, the upgrade pulls coins
	var rad := 0.0
	if g.pu.magnet > 0.0:
		rad = 26.0
	elif kind == "coin":
		rad = g.passive_magnet
	if rad > 0.0:
		var to: Vector3 = g.player.position - position
		if to.length() < rad:
			position += to.normalized() * (28.0 + g.speed * 0.4) * dt
