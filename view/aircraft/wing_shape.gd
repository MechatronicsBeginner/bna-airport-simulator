class_name WingShape
extends RefCounted
## Where a bent wing is. The shader bends the drawn wing with the same numbers that place the lamps and engines on it here.

var _root: Vector4
var _way: Vector3
var _curve: Vector3


## `row` is the "_wing" entry of the joints file, empty for an aircraft whose wings stay stiff.
func _init(row: Dictionary) -> void:
	if row.is_empty():
		_way = Vector3(1.0, 0.0, 1.0e9)
		return
	var root: Array = row["root"] as Array
	var sweep: float = deg_to_rad(float(row["sweep"]))
	var curve: Array = row["curve"] as Array
	_root = Vector4(float(root[0]), float(root[1]), float(root[2]), float(row["rise"]))
	_way = Vector3(cos(sweep), sin(sweep), float(row["length"]))
	_curve = Vector3(float(curve[0]), float(curve[1]), float(curve[2]))


func dress(material: ShaderMaterial) -> void:
	material.set_shader_parameter("wing_root", _root)
	material.set_shader_parameter("wing_way", _way)
	material.set_shader_parameter("wing_curve", _curve)


## How far a place on the aircraft moves when the tips stand this far above the wing without load. All in the aircraft's axes.
func shift(place: Vector3, left: float, right: float) -> Vector3:
	var load: float = left if place.x < 0.0 else right
	var aside: float = absf(place.x) - _root.x
	var share: float = (aside * _way.x + (place.z - _root.z) * _way.y) / _way.z
	if share <= 0.0:
		return Vector3.ZERO
	var inner: float = minf(share, 1.0)
	var slope: float = inner * (2.0 * _curve.x + inner * (3.0 * _curve.y + inner * 4.0 * _curve.z))
	var up: float = inner * inner * (_curve.x + inner * (_curve.y + inner * _curve.z)) + slope * (share - inner)
	var tilt: float = load * slope / _way.z * (place.y - _root.y - _root.w * aside)
	return Vector3(-signf(place.x) * _way.x * tilt, load * up, -_way.y * tilt)
