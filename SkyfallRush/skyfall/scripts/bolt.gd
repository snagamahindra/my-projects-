extends MeshInstance3D
## Pooled projectile (player or enemy).

var vel := Vector3.ZERO
var friendly := true
var dmg := 1.0
var target = null
var turn := 0.0
var life := 3.0
var active := false

func launch(pos: Vector3, v: Vector3, is_friendly: bool, d: float, tgt, turn_rate: float) -> void:
	position = pos
	vel = v
	friendly = is_friendly
	dmg = d
	target = tgt
	turn = turn_rate
	life = 3.0 if is_friendly else 7.0
	active = true
	visible = true
	_orient()

func _orient() -> void:
	if vel.length() > 0.1:
		var f := vel.normalized()
		var up := Vector3.UP if absf(f.y) < 0.95 else Vector3.RIGHT
		basis = Basis.looking_at(f, up)

func tick(dt: float, g) -> void:
	life -= dt
	var old := position
	if friendly and target != null and is_instance_valid(target) and not target.dead:
		var sp := vel.length()
		var want: Vector3 = (target.center() - position).normalized()
		var cur := vel.normalized()
		vel = (cur + (want - cur) * clampf(turn * dt, 0.0, 1.0)).normalized() * sp
		_orient()
	position += vel * dt
	if friendly:
		g.bolt_vs_targets(self, old)
	else:
		g.bolt_vs_player(self, old)
	if active and (life <= 0.0 or position.z > g.player.position.z + 25.0 or position.z < g.player.position.z - 420.0):
		g.release_bolt(self)
