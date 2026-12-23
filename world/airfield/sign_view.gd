class_name SignView
extends Node3D
## The airfield's signs: lit faces from one atlas on grey boxes, each on yellow legs that break off when hit.

const TABLE: String = "res://assets/airfield/signs.tsv"
const ATLAS: String = "res://assets/airfield/signs_atlas.png"
const CASING: Color = Color(0.33, 0.34, 0.35)
const DEPTH: float = 0.3
const LEG: float = 0.3 # metres of yellow leg between pad and box
const RIM: float = 0.035 # casing around the faces
const FROM_LEGS: float = 1.4 # metres between legs, about


## `heights` gives the ground at east and north.
func _init(heights: Callable) -> void:
	name = "Signs"
	var columns: Array[Tables.Column] = [
		Tables.whole("sign", "", 1, 100000), Tables.whole("place", "", 0, 20), Tables.text("kind"), Tables.text("text"),
		Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0), Tables.number("heading", "deg", 0.0, 360.0),
		Tables.number("width", "m", 0.1, 10.0), Tables.number("height", "m", 0.1, 3.0), Tables.number("u", "1", 0.0, 1.0),
		Tables.number("v", "1", 0.0, 1.0), Tables.number("uw", "1", 0.0, 1.0), Tables.number("vh", "1", 0.0, 1.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	var signs: Dictionary[int, Array] = {}
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		var number: int = int(row["sign"])
		if not signs.has(number):
			signs[number] = []
		signs[number].append(row)
	for error: String in errors:
		push_error(error)
	var faces: SurfaceTool = AidView.start()
	var casings: SurfaceTool = AidView.start()
	for number: int in signs:
		_sign(faces, casings, signs[number], heights)
	var lit: ShaderMaterial = AidView.lamp_material("res://world/airfield/sign.gdshader")
	lit.set_shader_parameter("atlas", load(ATLAS))
	add_child(AidView.drawing(faces, lit))
	add_child(AidView.drawing(casings, AidView.paint()))


static func _sign(faces: SurfaceTool, casings: SurfaceTool, panels: Array, heights: Callable) -> void:
	var first: Dictionary = panels[0]
	var front: float = deg_to_rad(float(first["heading"]))
	var normal: Vector3 = Vector3(sin(front), 0.0, -cos(front))
	var axis: Vector3 = (-normal).cross(Vector3.UP)
	var origin: Vector3 = Vector3(float(first["east"]), 0.0, -float(first["north"]))
	var low: float = INF
	var high: float = -INF
	var tall: float = 0.0
	for row: Dictionary in panels:
		var along: float = (Vector3(float(row["east"]), 0.0, -float(row["north"])) - origin).dot(axis)
		low = minf(low, along - float(row["width"]) * 0.5)
		high = maxf(high, along + float(row["width"]) * 0.5)
		tall = maxf(tall, float(row["height"]))
	var width: float = high - low
	var middle: Vector3 = origin + axis * (low + high) * 0.5
	var ground: float = float(heights.call(middle.x, -middle.z))
	var bottom: float = ground + LEG + 0.08
	# +x to the right of someone who reads the first face, +z out of it
	var frame: Transform3D = Transform3D(Basis(axis, Vector3.UP, normal), Vector3(middle.x, bottom, middle.z))
	AidView.box(casings, frame, Vector3(0.0, tall * 0.5, 0.0), Vector3(width + RIM * 2.0, tall + RIM * 2.0, DEPTH), CASING)
	AidView.box(casings, frame, Vector3(0.0, -LEG - 0.05, 0.0), Vector3(width + 0.35, 0.1, 0.75), AidView.CONCRETE)
	var legs: int = maxi(2, ceili(width / FROM_LEGS) + 1)
	for index: int in legs:
		var x: float = (width - 0.3) * (float(index) / (legs - 1) - 0.5)
		AidView.rod(casings, frame, Vector3(x, -LEG - 0.02, 0.0), Vector3(x, -RIM, 0.0), 0.04, AidView.YELLOW)
	for row: Dictionary in panels:
		var heading: float = deg_to_rad(float(row["heading"]))
		var out: Vector3 = Vector3(sin(heading), 0.0, -cos(heading))
		var right: Vector3 = (-out).cross(Vector3.UP) * float(row["width"]) * 0.5
		var centre: Vector3 = Vector3(float(row["east"]), bottom, -float(row["north"])) + out * (DEPTH * 0.5 + 0.004)
		var up: Vector3 = Vector3.UP * float(row["height"])
		var u: float = float(row["u"])
		var v: float = float(row["v"])
		var u1: float = u + float(row["uw"])
		var v1: float = v + float(row["vh"])
		var corners: Array[Vector3] = [centre - right + up, centre + right + up, centre + right, centre - right]
		var uvs: Array[Vector2] = [Vector2(u, v), Vector2(u1, v), Vector2(u1, v1), Vector2(u, v1)]
		AidView.quad(faces, corners, Color.WHITE, uvs)
