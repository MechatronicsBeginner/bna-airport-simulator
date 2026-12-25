class_name RoofMap
extends RefCounted
## Heights above the ground of roofs, read from the picture that tools/ground/build_roofs.py draws, and of the jet bridges.

const PICTURE: String = "res://assets/buildings/roofs.png"
## The west and north edges in metres, the metres a pixel covers and the metres of one step of grey.
const WEST: float = -3040.0
const NORTH: float = 2740.0
const PIXEL: float = 2.0
const STEP: float = 0.5
const BRIDGES: String = "res://assets/buildings/bridges.tsv"
## Metres from a bridge's floor to just over its roof, and from its middle to where the view past it is free.
const BRIDGE_TALL: float = 3.4
const BRIDGE_SIDE: float = 2.5
## The stretches of a bridge: to its round joint, and from there to where its cab waits and to the aircraft.
const STRETCHES: Array[Array] = [["wall", "hub"], ["hub", "rest"], ["hub", "cab"]]

var _bytes: PackedByteArray
var _size: Vector2i
## Metres above the ground, by pixel.
var _bridges: Dictionary[int, float] = {}


func _init() -> void:
	var picture: Image = (load(PICTURE) as Texture2D).get_image()
	if picture.get_format() != Image.FORMAT_L8:
		picture.convert(Image.FORMAT_L8)
	_size = picture.get_size()
	_bytes = picture.get_data()
	_add_bridges()


func height_at(east: float, north: float) -> float:
	var pixel: int = _pixel_at(east, north)
	return _bytes[pixel] * STEP if pixel >= 0 else 0.0


## The height of what can stand between a camera and an aircraft: a roof or a jet bridge, wherever that may drive.
## A camera may go under a bridge, so height_at leaves them out.
func screen_at(east: float, north: float) -> float:
	var pixel: int = _pixel_at(east, north)
	return maxf(_bytes[pixel] * STEP, _bridges.get(pixel, 0.0)) if pixel >= 0 else 0.0


## -1 outside the picture.
func _pixel_at(east: float, north: float) -> int:
	var column: int = floori((east - WEST) / PIXEL)
	var row: int = floori((NORTH - north) / PIXEL)
	if column < 0 or row < 0 or column >= _size.x or row >= _size.y:
		return -1
	return row * _size.x + column


func _add_bridges() -> void:
	var columns: Array[Tables.Column] = [Tables.text("gate"), Tables.number("hub_ground", "m", -5000.0, 5000.0)]
	for spot: String in ["wall", "hub", "cab", "rest"]:
		for part: String in ["_east", "_north", "_floor"]:
			columns.append(Tables.number(spot + part, "m", -5000.0, 5000.0))
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table(BRIDGES, columns, errors):
		for stretch: Array in STRETCHES:
			var from: Vector3 = _spot(row, str(stretch[0]))
			var to: Vector3 = _spot(row, str(stretch[1]))
			var count: int = maxi(ceili(from.distance_to(to) / PIXEL), 1)
			for index: int in count + 1:
				_add_bridge(from.lerp(to, float(index) / count))
	for error: String in errors:
		push_error(error)


## East, height of the roof above the ground, and north.
static func _spot(row: Dictionary, spot: String) -> Vector3:
	return Vector3(float(row[spot + "_east"]), float(row[spot + "_floor"]) - float(row["hub_ground"]) + BRIDGE_TALL, float(row[spot + "_north"]))


func _add_bridge(middle: Vector3) -> void:
	for east: float in [-BRIDGE_SIDE, 0.0, BRIDGE_SIDE]:
		for north: float in [-BRIDGE_SIDE, 0.0, BRIDGE_SIDE]:
			var pixel: int = _pixel_at(middle.x + east, middle.z + north)
			if pixel >= 0:
				_bridges[pixel] = maxf(_bridges.get(pixel, 0.0), middle.y)
