class_name PeopleModels
extends RefCounted
## The people that tools/people built, and how to put one somewhere. They move by themselves, in the shader: set `now` once for all of them.

const FOLDER: String = "res://assets/people/"
## Metres around the feet that no movement leaves: Godot must know, because it cannot see what the shader does.
const ROOM: AABB = AABB(Vector3(-1.1, -0.2, -1.1), Vector3(2.2, 2.4, 2.2))

## One movement: where it lies in the table, and how fast a man and a woman get along with it, in metres per second.
class Move:
	extends RefCounted
	var first: int
	var rows: int
	var long: float
	var speed: Dictionary[String, float] = {}


var _moves: Dictionary[String, Move] = {}
var _sex: Dictionary[String, String] = {}
var _lift: Dictionary[String, float] = {}
var _meshes: Dictionary[String, ArrayMesh] = {}
var _body: ShaderMaterial = ShaderMaterial.new()
var _hair: ShaderMaterial = ShaderMaterial.new()


func _init() -> void:
	_body.shader = preload("res://world/people/person.gdshader")
	_hair.shader = preload("res://world/people/hair.gdshader")
	for material: ShaderMaterial in [_body, _hair]:
		material.set_shader_parameter("moves", load(FOLDER + "moves.res"))
		material.set_shader_parameter("sheet", load(FOLDER + "sheet.png"))
	var errors: PackedStringArray = []
	var columns: Array[Tables.Column] = [
		Tables.text("move"), Tables.number("first row", "", 0.0, 100000.0), Tables.number("rows", "", 2.0, 100000.0),
		Tables.number("long", "s", 0.0, 1000.0), Tables.number("speed man", "m/s", 0.0, 10.0), Tables.number("speed woman", "m/s", 0.0, 10.0),
	]
	for row: Dictionary in Tables.load_table(FOLDER + "moves.tsv", columns, errors):
		var move: Move = Move.new()
		move.first = int(row["first row"])
		move.rows = int(row["rows"])
		move.long = float(row["long"])
		move.speed = {"male": float(row["speed man"]), "female": float(row["speed woman"])}
		_moves[str(row["move"])] = move
	columns = [Tables.text("person"), Tables.text("sex"), Tables.number("lift", "m", -0.2, 0.2), Tables.number("height", "m", 0.5, 2.5)]
	for row: Dictionary in Tables.load_table(FOLDER + "people.tsv", columns, errors):
		_sex[str(row["person"])] = str(row["sex"])
		_lift[str(row["person"])] = float(row["lift"])
	for error: String in errors:
		push_error(error)


## The clock of all movements, in seconds.
func set_now(now: float) -> void:
	_body.set_shader_parameter("now", now)
	_hair.set_shader_parameter("now", now)


func names() -> Array[String]:
	return _sex.keys()


func has_move(move: String) -> bool:
	return _moves.has(move)


## How long a movement lasts, in seconds.
func length(move: String) -> float:
	return _moves[move].long


func sex(person: String) -> String:
	return _sex[person]


## How fast a person gets along with a movement, in metres per second.
func speed(person: String, move: String) -> float:
	return _moves[move].speed[_sex[person]]


## One person. `place` is where the feet stand, looking to -z; `ahead` is how many seconds this copy is ahead of the others.
func copy(person: String, place: Transform3D, move: String, ahead: float, look: Look) -> MeshInstance3D:
	var drawing: MeshInstance3D = MeshInstance3D.new()
	drawing.mesh = _mesh(person)
	drawing.custom_aabb = ROOM
	drawing.transform = standing(person, place, look.size)
	drawing.set_instance_shader_parameter("top", look.top)
	drawing.set_instance_shader_parameter("bottom", look.bottom)
	drawing.set_instance_shader_parameter("accent", look.accent)
	drawing.set_instance_shader_parameter("hair", look.hair)
	drawing.set_instance_shader_parameter("extra", look.extra)
	play(drawing, move, ahead, look.pace)
	return drawing


## Where the drawing of a person goes so that the soles stand on `place`.
func standing(person: String, place: Transform3D, size: float) -> Transform3D:
	return place.translated_local(Vector3(0.0, _lift[person], 0.0)).scaled_local(Vector3.ONE * size)


## Lets a person do something else. `pace` is 1 for the speed it was recorded at. With `since`, the moment on the clock when it began,
## the old movement runs into the new one.
func play(drawing: MeshInstance3D, move: String, ahead: float, pace: float = 1.0, since: float = -INF) -> void:
	var found: Move = _moves[move]
	if is_finite(since):
		drawing.set_instance_shader_parameter("before", drawing.get_instance_shader_parameter("motion"))
	drawing.set_instance_shader_parameter("changed", since if is_finite(since) else -1000.0)
	drawing.set_instance_shader_parameter("motion", Vector4(found.first, found.rows, ahead, found.rows / found.long * pace))


func _mesh(person: String) -> ArrayMesh:
	if not _meshes.has(person):
		var mesh: ArrayMesh = load(FOLDER + person + ".res") as ArrayMesh
		for surface: int in mesh.get_surface_count():
			mesh.surface_set_material(surface, _hair if mesh.surface_get_name(surface) == "hair" else _body)
		_meshes[person] = mesh
	return _meshes[person]


## The colours of one copy, how tall it is against the average, and how briskly it moves.
class Look:
	extends RefCounted
	var top: Color = Color(0.13, 0.16, 0.24)
	var bottom: Color = Color(0.10, 0.11, 0.14)
	var accent: Color = Color(0.80, 0.95, 0.10)
	var hair: Color = Color(0.16, 0.11, 0.08)
	var extra: Color = Color(0.10, 0.10, 0.12)
	var size: float = 1.0
	var pace: float = 1.0
