class_name RoofMap
extends RefCounted
## Heights of roofs above the ground, read from the picture that tools/ground/build_roofs.py draws.

const PICTURE: String = "res://assets/buildings/roofs.png"
## The west and north edges in metres, the metres a pixel covers and the metres of one step of grey.
const WEST: float = -3040.0
const NORTH: float = 2740.0
const PIXEL: float = 2.0
const STEP: float = 0.5

var _bytes: PackedByteArray
var _size: Vector2i


func _init() -> void:
	var picture: Image = (load(PICTURE) as Texture2D).get_image()
	if picture.get_format() != Image.FORMAT_L8:
		picture.convert(Image.FORMAT_L8)
	_size = picture.get_size()
	_bytes = picture.get_data()


func height_at(east: float, north: float) -> float:
	var column: int = floori((east - WEST) / PIXEL)
	var row: int = floori((NORTH - north) / PIXEL)
	if column < 0 or row < 0 or column >= _size.x or row >= _size.y:
		return 0.0
	return _bytes[row * _size.x + column] * STEP
