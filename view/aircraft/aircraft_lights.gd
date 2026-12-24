class_name AircraftLights
extends Node3D
## The lamps of one aircraft, switched in circuits: landing, taxi, position, strobe and beacon.

## Metres from the middle line beyond which a lamp belongs to a wing tip.
const TIP_FROM: float = 12.0
## Seconds from one flash to the next, and how long each lasts. The lamps' short glow after a flash is part of it.
const FLASHES: Dictionary[String, Vector2] = {"strobe": Vector2(1.15, 0.07), "beacon": Vector2(1.35, 0.16)}
const LAMPS: Dictionary[String, AircraftState.Lamps] = {
	"landing": AircraftState.Lamps.LANDING, "taxi": AircraftState.Lamps.TAXI, "position": AircraftState.Lamps.POSITION,
	"strobe": AircraftState.Lamps.STROBE, "beacon": AircraftState.Lamps.BEACON,
}

var _circuits: Dictionary[String, Array] = {}
var _on: Dictionary[String, bool] = {}
var _time: float = 0.0
## Where each lamp of a wing tip sits on a wing without load.
var _on_tips: Dictionary[MeshInstance3D, Vector3] = {}


func _init(type: String) -> void:
	name = "Lights"
	var columns: Array[Tables.Column] = [
		Tables.text("name"), Tables.number("right", "m", -45.0, 45.0), Tables.number("up", "m", -8.0, 20.0), Tables.number("back", "m", -45.0, 45.0),
		Tables.number("heading", "deg", -180.0, 180.0), Tables.number("pitch", "deg", -90.0, 90.0), Tables.number("red", "", 0.0, 1.0), Tables.number("green", "", 0.0, 1.0),
		Tables.number("blue", "", 0.0, 1.0), Tables.number("strength", "", 0.0, 500.0), Tables.number("spread", "deg", 1.0, 90.0), Tables.number("size", "m", 0.01, 2.0), Tables.text("circuit"),
	]
	var errors: PackedStringArray = PackedStringArray()
	var sheet: QuadMesh = QuadMesh.new()
	for row: Dictionary in Tables.load_table("res://data/aircraft_lights/%s.tsv" % type, columns, errors):
		var material: ShaderMaterial = ShaderMaterial.new()
		material.shader = preload("res://view/aircraft/light_glow.gdshader")
		material.set_shader_parameter("light", Vector3(float(row["red"]), float(row["green"]), float(row["blue"])))
		material.set_shader_parameter("strength", float(row["strength"]))
		material.set_shader_parameter("beam", cos(deg_to_rad(float(row["spread"]) / 2.0)))
		material.set_shader_parameter("size", float(row["size"]))
		var lamp: MeshInstance3D = MeshInstance3D.new()
		lamp.name = str(row["name"])
		lamp.mesh = sheet
		lamp.material_override = material
		lamp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		lamp.extra_cull_margin = 5.0
		lamp.position = Vector3(float(row["right"]), float(row["up"]), float(row["back"]))
		lamp.rotation = Vector3(deg_to_rad(float(row["pitch"])), -deg_to_rad(float(row["heading"])), 0.0)
		add_child(lamp)
		if absf(lamp.position.x) > TIP_FROM:
			_on_tips[lamp] = lamp.position
		var circuit: String = str(row["circuit"])
		if not _circuits.has(circuit):
			_circuits[circuit] = []
			_on[circuit] = true
		_circuits[circuit].append(lamp)
	for error: String in errors:
		push_error(error)


## Lets the flashing lamps flash. Call it for every picture.
func run(delta: float) -> void:
	_time += delta
	for circuit: String in FLASHES:
		_show(circuit, _on.get(circuit, false) and fmod(_time, FLASHES[circuit].x) < FLASHES[circuit].y)


## Moves the lamps of the wing tips with the bent wings.
func follow(wings: WingShape, left: float, right: float) -> void:
	for lamp: MeshInstance3D in _on_tips:
		lamp.position = _on_tips[lamp] + wings.shift(_on_tips[lamp], left, right)


## Switches everything as an AircraftState says: the Lamps that are on, added up.
func show_lamps(lamps: int) -> void:
	for circuit: String in LAMPS:
		switch(circuit, lamps & LAMPS[circuit] != 0)


func switch(circuit: String, on: bool) -> void:
	_on[circuit] = on
	_show(circuit, on)


func _show(circuit: String, on: bool) -> void:
	for lamp: MeshInstance3D in _circuits.get(circuit, []):
		lamp.visible = on
