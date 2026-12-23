class_name Picking
extends RefCounted
## Which aircraft lies under a click.

## Pixels across at 100 percent scaling that even the smallest aircraft can be clicked.
const TARGET: float = 44.0


## The index of the aircraft at this point of the picture, or -1. `picture` is its size in pixels.
static func pick(camera: Camera3D, picture: Vector2, point: Vector2, ui_scale: float, aircraft: Array[Node3D], length: float) -> int:
	var best: int = -1
	var best_share: float = 1.0
	var focal: float = picture.y / 2.0 / tan(deg_to_rad(camera.fov) / 2.0)
	var view: Transform3D = camera.transform.affine_inverse()
	for index: int in aircraft.size():
		var own: Vector3 = view * aircraft[index].position
		if own.z > -1.0:
			continue
		var seen: Vector2 = picture / 2.0 + Vector2(own.x, -own.y) / -own.z * focal
		var radius: float = maxf(TARGET * ui_scale, length * focal / -own.z) / 2.0
		var share: float = point.distance_to(seen) / radius
		if share <= best_share:
			best = index
			best_share = share
	return best
