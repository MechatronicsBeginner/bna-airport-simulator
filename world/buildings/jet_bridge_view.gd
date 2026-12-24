class_name JetBridgeView
extends Node3D
## The jet bridges at the gates, put together from the finished parts of tools/workshop/models/jet_bridge.py.

const TABLE: String = "res://assets/buildings/bridges.tsv"
## Sizes of the parts in metres, as the workshop made them.
const TUNNEL: float = 7.6
const ROTUNDA: float = 1.9
const WALK: float = 2.0
const CAB: float = 1.6
const CURTAIN_TURN: float = 12.0
const COLUMN: float = 6.5
const STAIRS: float = 5.1
const LANDING_BACK: float = 0.62
const TUNNEL_SIDE: float = 1.26
const TUNNEL_SEAT: float = -0.2
## Half the opening in the round joint's curtain, as an angle, for the walkway and for the narrowest tunnel.
const WALK_OPENING: float = 40.0
const TUNNEL_OPENING: float = 32.0
## How far before the cab's middle the wheels and the platform of the stairs stand.
const CARRIAGE_BACK: float = 3.3
const LANDING_AT: float = 4.7
const STAIR_WHEEL: float = 0.13
## The white plates on both sides of the cab that carry the gate's name: their middles, and how high the letters are.
const PLATE: Vector3 = Vector3(1.735, 0.53, -1.55)
const LETTER: float = 0.44
const INK: Color = Color(0.02, 0.05, 0.14)
## The rubber that the driven wheels leave, and the ground its picture covers.
const SCUFFS: String = "res://assets/ground/bridge_wear.png"
const SCUFFED: Vector3 = Vector3(14.0, 2.0, 10.0)
const REACH: float = 2500.0
const SIGN_REACH: float = 300.0

var _models: KitModels
var _random: RandomNumberGenerator = RandomNumberGenerator.new()
var _ink: StandardMaterial3D = StandardMaterial3D.new()


func _init(models: KitModels = null) -> void:
	name = "JetBridges"
	_models = models if models != null else KitModels.new()
	_ink.albedo_color = INK
	_ink.roughness = 0.6
	var columns: Array[Tables.Column] = [Tables.text("gate")]
	for part: String in ["wall_east", "wall_north", "wall_floor", "hub_east", "hub_north", "hub_floor", "hub_ground", "cab_east", "cab_north",
			"cab_floor", "cab_ground"]:
		columns.append(Tables.number(part, "m", -5000.0, 5000.0))
	columns.append(Tables.number("cab_heading", "deg", 0.0, 360.0))
	columns.append(Tables.number("docked", "", 0.0, 1.0))
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		_add(row)
	for error: String in errors:
		push_error(error)


static func _place(row: Dictionary, spot: String, height: String) -> Vector3:
	return Vector3(float(row[spot + "_east"]), float(row[spot + "_" + height]), -float(row[spot + "_north"]))


## Looks along a line; the parts have their front at -z.
static func _along(way: Vector3) -> Basis:
	return Basis.looking_at(way, Vector3.UP)


func _add(row: Dictionary) -> void:
	_random.seed = str(row["gate"]).hash()
	var gate: Node3D = Node3D.new()
	gate.name = "Bridge" + str(row["gate"])
	var hub: Vector3 = _place(row, "hub", "floor")
	gate.position = hub
	add_child(gate)
	# from here on every place counts from the round joint's floor
	var wall: Vector3 = _place(row, "wall", "floor") - hub
	var cab: Vector3 = _place(row, "cab", "floor") - hub
	var ground: float = float(row["hub_ground"]) - hub.y
	var cab_ground: float = float(row["cab_ground"]) - hub.y
	var age: float = _random.randf_range(0.35, 0.75)
	var look: Color = Color(0.86, 0.86, 0.84, age)
	var flat: Vector3 = Vector3(cab.x, 0.0, cab.z)
	var level: Basis = _along(flat)
	_part(gate, "bridge_foot", [Transform3D(level, Vector3(0.0, ground, 0.0))], look, true)
	_part(gate, "bridge_rotunda", [Transform3D(level, Vector3.ZERO)], look)
	_dim(gate, "bridge_rotunda", Transform3D(level, Vector3.ZERO), ground)
	_walkway(gate, wall, look)
	for share: float in [0.25, 0.75]:
		_dim(gate, "bridge_walk", Transform3D(_along(wall), wall * share), ground)
	_curtains(gate, wall, flat, look)
	# three tunnels, each running in the next one, drawn out evenly
	var start: Vector3 = flat.normalized() * ROTUNDA
	var stop: Vector3 = cab - flat.normalized() * CAB
	var way: Vector3 = (stop - start).normalized()
	var slack: float = start.distance_to(stop) - TUNNEL
	var slope: Basis = _along(way)
	for index: int in 3:
		var tunnel: Transform3D = Transform3D(slope, start + way * slack * index / 2.0)
		_part(gate, "bridge_tunnel_" + "abc"[index], [tunnel], look)
		_dim(gate, "bridge_tunnel_" + "abc"[index], tunnel, lerpf(ground, cab_ground, (index + 0.5) / 3.0))
	# lifting columns hang on the outer tunnel, their inner posts stand on the driven wheels
	var lift: Vector3 = stop - way * (CARRIAGE_BACK - CAB)
	_part(gate, "bridge_lift", [Transform3D(level, lift)], look)
	_part(gate, "bridge_carriage", [Transform3D(level, Vector3(lift.x, cab_ground, lift.z))], look, true)
	var scuffs: Decal = StandWearView.lay(load(SCUFFS) as Texture2D, SCUFFED)
	scuffs.transform = Transform3D(level, Vector3(lift.x, cab_ground, lift.z))
	gate.add_child(scuffs)
	var turn: Transform3D = Transform3D(Basis(Vector3.UP, -deg_to_rad(float(row["cab_heading"]))), cab)
	_part(gate, "bridge_cab", [turn], look)
	_dim(gate, "bridge_cab", turn, cab_ground)
	for side: float in [-1.0, 1.0]:
		_sign(gate, str(row["gate"]), turn * Transform3D(Basis(Vector3.UP, side * PI / 2.0), PLATE * Vector3(side, 1.0, 1.0)))
	_stairs(gate, stop - way * (LANDING_AT - CAB), slope, level, cab_ground, look)


## The fixed walkway from the wall to the round joint, in pieces drawn a little longer or shorter so that they fit.
func _walkway(gate: Node3D, wall: Vector3, look: Color) -> void:
	var out: Vector3 = Vector3(wall.x, 0.0, wall.z).normalized()
	var from: Vector3 = out * ROTUNDA
	var length: float = from.distance_to(wall)
	var count: int = maxi(roundi(length / WALK), 1)
	var turn: Basis = _along(wall - from)
	turn.z *= length / (count * WALK)
	var places: Array[Transform3D] = []
	for index: int in count:
		places.append(Transform3D(turn, from.lerp(wall, float(index) / count)))
	_part(gate, "bridge_walk", places, look)


## Pieces of curtain all around the joint except where the walkway and the tunnel leave it.
func _curtains(gate: Node3D, wall: Vector3, flat: Vector3, look: Color) -> void:
	var tunnel: float = rad_to_deg(atan2(-flat.x, -flat.z))
	var walkway: float = rad_to_deg(atan2(-wall.x, -wall.z))
	var pieces: Array[Transform3D] = []
	var posts: Array[Transform3D] = []
	for opening: Vector2 in [Vector2(tunnel, TUNNEL_OPENING), Vector2(walkway, WALK_OPENING)]:
		for side: float in [-1.0, 1.0]:
			posts.append(Transform3D(Basis(Vector3.UP, deg_to_rad(opening.x + side * opening.y)), Vector3.ZERO))
	for index: int in roundi(360.0 / CURTAIN_TURN):
		var turn: float = tunnel + TUNNEL_OPENING + CURTAIN_TURN * (index + 0.5)
		var from_tunnel: float = absf(wrapf(turn - tunnel, -180.0, 180.0)) - TUNNEL_OPENING
		var from_walkway: float = absf(wrapf(turn - walkway, -180.0, 180.0)) - WALK_OPENING
		if minf(from_tunnel, from_walkway) > -CURTAIN_TURN * 0.25:
			pieces.append(Transform3D(Basis(Vector3.UP, deg_to_rad(turn)), Vector3.ZERO))
	_part(gate, "bridge_curtain", pieces, look)
	_part(gate, "bridge_jamb", posts, look)


## The platform at the tunnel's right side and the flight of stairs that reaches from it back down to the ground.
func _stairs(gate: Node3D, at: Vector3, slope: Basis, level: Basis, ground: float, look: Color) -> void:
	var right: Vector3 = level.x
	var platform: Vector3 = at + right * TUNNEL_SIDE + slope.y * TUNNEL_SEAT
	_part(gate, "bridge_landing", [Transform3D(level, platform)], look)
	var top: Vector3 = platform + right * 0.52 + level.z * LANDING_BACK
	# the flight has a fixed length and leans until its wheels stand on the ground
	var lean: float = asin(clampf((top.y - ground - STAIR_WHEEL) / STAIRS, 0.0, 0.95))
	_part(gate, "bridge_stairs", [Transform3D(level * Basis(Vector3.RIGHT, lean), top)], look)


## The gate's name in flat letters, looking along the place's z.
func _sign(gate: Node3D, text: String, place: Transform3D) -> void:
	var letters: TextMesh = TextMesh.new()
	letters.text = text
	letters.font_size = 96
	letters.pixel_size = LETTER / 70.0
	letters.depth = 0.004
	letters.curve_step = 2.0
	letters.material = _ink
	var drawing: MeshInstance3D = MeshInstance3D.new()
	drawing.mesh = letters
	drawing.transform = place
	drawing.visibility_range_end = SIGN_REACH
	drawing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	gate.add_child(drawing)


func _part(gate: Node3D, model: String, places: Array[Transform3D], look: Color, stands: bool = false) -> void:
	var drawing: GeometryInstance3D
	if places.size() == 1:
		drawing = _models.copy(model, places[0], look, stands)
	else:
		drawing = _models.cluster(model, places, look)
	drawing.name = model
	drawing.visibility_range_end = REACH
	gate.add_child(drawing)


## The shade on the ground below a part that hangs in the air. `ground` is the height of the ground there.
func _dim(gate: Node3D, model: String, place: Transform3D, ground: float) -> void:
	var shade: Decal = GroundShade.common().under(model)
	var level: Basis = _along(Vector3(-place.basis.z.x, 0.0, -place.basis.z.z))
	shade.transform = Transform3D(level, Vector3(place.origin.x, ground, place.origin.z) + level * shade.position)
	gate.add_child(shade)
