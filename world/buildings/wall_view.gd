class_name WallView
extends Node3D
## The outside walls of concourses A, B and C, put together from finished pieces of the workshop.
## tools/ground/concourse.py decides which piece stands where.

const TABLE: String = "res://assets/buildings/walls.tsv"
## The ramp level lies in the shade of the upper floor, so from this far nobody can tell what stands in it.
const RAMP_LEVEL: String = "bay_"
const RAMP_LEVEL_REACH: float = 1500.0
const FADE: float = 100.0


func _init(models: KitModels = null) -> void:
	name = "Walls"
	var kit: KitModels = models if models != null else KitModels.new()
	var columns: Array[Tables.Column] = [
		Tables.text("piece"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("height", "m", -100.0, 500.0), Tables.number("heading", "deg", 0.0, 360.0), Tables.number("stretch", "-", 0.05, 3.0),
		Tables.number("red", "-", 0.0, 1.0), Tables.number("green", "-", 0.0, 1.0), Tables.number("blue", "-", 0.0, 1.0),
		Tables.number("age", "-", 0.0, 1.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		var piece: String = str(row["piece"])
		var turn: Basis = Basis(Vector3.UP, -deg_to_rad(float(row["heading"])))
		turn.x *= float(row["stretch"])
		var place: Transform3D = Transform3D(turn, Vector3(float(row["east"]), float(row["height"]), -float(row["north"])))
		var look: Color = Color(float(row["red"]), float(row["green"]), float(row["blue"]), float(row["age"]))
		var drawing: MeshInstance3D = kit.copy(piece, place, look, false)
		if piece.begins_with(RAMP_LEVEL):
			drawing.visibility_range_end = RAMP_LEVEL_REACH
			drawing.visibility_range_end_margin = FADE
		add_child(drawing)
	for error: String in errors:
		push_error(error)
