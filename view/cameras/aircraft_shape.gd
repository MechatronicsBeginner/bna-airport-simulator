class_name AircraftShape
extends RefCounted
## The room an aircraft takes, as a few capsules, so that no camera ends up inside it.

## Each part: one end, the other end (right, up, back on an aircraft of REFERENCE metres) and the radius.
const PARTS: Array[Array] = [
	[Vector3(0.0, 0.4, -18.5), Vector3(0.0, 0.6, 17.0), 2.4],
	[Vector3(-5.1, -1.3, -4.6), Vector3(-5.1, -1.3, -0.4), 1.3],
	[Vector3(5.1, -1.3, -4.6), Vector3(5.1, -1.3, -0.4), 1.3],
	[Vector3(-1.8, -0.8, -1.5), Vector3(-17.0, 0.9, 7.5), 0.8],
	[Vector3(1.8, -0.8, -1.5), Vector3(17.0, 0.9, 7.5), 0.8],
	[Vector3(-1.8, -0.8, 1.2), Vector3(-10.0, -0.1, 4.0), 0.7],
	[Vector3(1.8, -0.8, 1.2), Vector3(10.0, -0.1, 4.0), 0.7],
	[Vector3(-7.0, 2.4, 18.0), Vector3(7.0, 2.4, 18.0), 0.9],
	[Vector3(0.0, 2.5, 11.0), Vector3(0.0, 9.5, 18.8), 0.9],
]
const REFERENCE: float = 39.5


## A near point to `point` that lies outside every part and no lower than it, so that the ground stays below.
## Both are in the aircraft's own axes.
static func outside(point: Vector3, length: float) -> Vector3:
	var scale: float = length / REFERENCE
	var moved: Vector3 = point
	# leaving one part can lead into its neighbour, so look twice
	for round_number: int in 2:
		for part: Array in PARTS:
			var near: Vector3 = Geometry3D.get_closest_point_to_segment(moved, (part[0] as Vector3) * scale, (part[1] as Vector3) * scale)
			var radius: float = float(part[2]) * scale
			var away: Vector3 = moved - near
			if away.length() >= radius:
				continue
			var side: Vector2 = Vector2(away.x, away.z)
			if side.length() < 0.01:
				side = Vector2(1.0 if moved.x >= 0.0 else -1.0, 0.0)
			if away.y > 0.0:
				moved = near + Vector3(away.x, away.y, away.z).normalized() * radius
			else:
				side = side.normalized() * sqrt(maxf(radius * radius - away.y * away.y, 0.0))
				moved = near + Vector3(side.x, away.y, side.y)
	return moved
