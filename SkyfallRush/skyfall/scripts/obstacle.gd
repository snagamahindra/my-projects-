extends MeshInstance3D
## Procedural obstacle. Collision is an analytic AABB test done by the game (no physics bodies = fast).

var half := Vector3.ONE
var hit_scale := 1.0
var spin := 0.0

func tick(dt: float) -> void:
	if spin != 0.0:
		rotate_y(spin * dt)
