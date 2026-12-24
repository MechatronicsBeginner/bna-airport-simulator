class_name StandWearView
extends Node3D
## The tracks, rubber and oil that years of aircraft left on every stand. tools/ground/build_wear.py draws them in the stand's own axes.

const STANDS: String = "res://assets/buildings/stands.tsv"
const PICTURE: String = "res://assets/ground/stand_wear_%d.png"
const PICTURES: int = 3
## What a picture covers: metres to each side of the stand's middle line, and from the wall the nearest and the farthest.
const SIDE: float = 22.0
const NEAR: float = 2.0
const FAR: float = 54.0
## Stands slope, so the picture reaches this many metres up and down in all.
const DEEP: float = 5.0
const FADE_FROM: float = 600.0
const FADE: float = 200.0


## `ground` gives the height of the ground for east and north.
func _init(ground: Callable) -> void:
	name = "StandWear"
	var random: RandomNumberGenerator = RandomNumberGenerator.new()
	var columns: Array[Tables.Column] = [
		Tables.text("gate"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("heading", "deg", 0.0, 360.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table(STANDS, columns, errors):
		random.seed = str(row["gate"]).hash()
		var heading: float = deg_to_rad(float(row["heading"]))
		var middle: float = (NEAR + FAR) / 2.0
		var east: float = float(row["east"]) - sin(heading) * middle
		var north: float = float(row["north"]) - cos(heading) * middle
		var dirt: Decal = lay(load(PICTURE % random.randi_range(0, PICTURES - 1)) as Texture2D, Vector3(SIDE * 2.0, DEEP, FAR - NEAR))
		dirt.position = Vector3(east, float(ground.call(east, north)), -north)
		dirt.rotation.y = -heading
		dirt.modulate.a = random.randf_range(0.7, 1.0)
		add_child(dirt)
	for error: String in errors:
		push_error(error)


## A picture of dirt lying on the ground, and on nothing else.
static func lay(picture: Texture2D, size: Vector3) -> Decal:
	var dirt: Decal = Decal.new()
	dirt.texture_albedo = picture
	dirt.size = size
	dirt.upper_fade = 0.0
	dirt.lower_fade = 0.0
	dirt.cull_mask = GroundShade.GROUND_LAYER
	dirt.distance_fade_enabled = true
	dirt.distance_fade_begin = FADE_FROM
	dirt.distance_fade_length = FADE
	return dirt
