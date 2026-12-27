class_name JetBridgeView
extends Node3D
## The jet bridges at the gates, put together from the finished parts of tools/workshop/models/jet_bridge.py.
## One at a gate with flights drives to the aircraft's door and back, as the work at its gate says.

const TABLE: String = "res://assets/buildings/bridges.tsv"
## Sizes of the parts in metres, as the workshop made them. A bridge whose tunnels are longer than this one has the long kind.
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
## How far before the cab's middle the platform of the stairs stands.
const LANDING_AT: float = 4.7
const STAIR_WHEEL: float = 0.13
## Radius of a driven wheel.
const WHEEL: float = 0.56
## The hood's zero point before the cab's middle, and how much of its length is left when it is folded.
const HOOD_AT: float = 2.312
const FOLDED: float = 0.24
## A walkway longer than this rests on columns, about so many metres apart.
const POST_EVERY: float = 8.0
## The lamps that turn while a bridge drives: the parts that carry them and their middles from there, as BEACON in jet_bridge.py.
const BEACONS: Dictionary[String, Array] = {
	"bridge_lift": [Vector3(-1.48, 3.50, 0.12), Vector3(1.48, 3.50, 0.12)],
	"bridge_carriage": [Vector3(1.83, 1.59, 0.0)],
	"bridge_cab": [Vector3(-1.45, 3.01, -1.9)],
}
## Turns of such a lamp in a second, its colour, how bright its beam is, the cosine of the angle where it has half its strength, and its size.
const LAMP_TURNS: float = 1.5
const LAMP_COLOUR: Color = Color(1.0, 0.52, 0.06)
const LAMP_STRENGTH: float = 7.0
const LAMP_BEAM: float = 0.80
const LAMP_SIZE: float = 0.20
const LAMP_REACH: float = 1500.0
## The white plates on both sides of the cab that carry the gate's name: their middles, and how high the letters are.
const PLATE: Vector3 = Vector3(1.735, 0.53, -1.55)
const LETTER: float = 0.40
const INK: Color = Color(0.02, 0.05, 0.14)
## A long bridge has a black box over its cab instead: its foot, the middle of its letters above that, and how far they stand off its middle.
const BOARD: Vector3 = Vector3(0.0, 2.90, -0.55)
const BOARD_LETTERS: Vector3 = Vector3(0.0, 0.82, 0.121)
const BOARD_LETTER: float = 0.56
const WHITE_INK: Color = Color(0.93, 0.94, 0.95)
## The rubber that the driven wheels leave on their way to the aircraft, the ground its picture covers, and how far its middle lies behind their stop.
const SCUFFS: String = "res://assets/ground/bridge_wear.png"
const SCUFFED: Vector3 = Vector3(10.0, 2.0, 14.0)
const SCUFFS_BACK: float = 4.0
const REACH: float = 2500.0
const SIGN_REACH: float = 300.0


## A part that hangs on the bridge, with its shade on the ground.
class Part:
	extends RefCounted
	var drawing: Node3D
	var shade: Decal
	## The shade's place from the part's own zero point.
	var offset: Vector3

	## `ground` is the height of the ground below it.
	func put(place: Transform3D, ground: float) -> void:
		drawing.transform = place
		if shade != null:
			var level: Basis = JetBridgeView.along(Vector3(-place.basis.z.x, 0.0, -place.basis.z.z))
			shade.transform = Transform3D(level, Vector3(place.origin.x, ground, place.origin.z) + level * offset)


## Everything that moves on one bridge. Places count from the round joint's floor.
class Bridge:
	extends RefCounted
	## Seconds of its work at the aircraft that are done.
	var clock: float = -1.0
	var way: BridgeWay
	## Length of one tunnel.
	var tunnel: float
	## The ground below the round joint, and where the walkway meets the wall.
	var ground: float
	var wall: Vector3
	var foot: Part
	var rotunda: Part
	var tunnels: Array[Part] = []
	var lift: Part
	var carriage: Part
	var bogie: Part
	var wheels: Array[Part] = []
	var cab: Part
	var hood: Node3D
	var landing: Part
	var stairs: Part
	var curtains: MultiMesh
	var posts: MultiMesh
	## The turning lamps: whether they burn, the parts that carry them and the glow of each.
	var warns: bool = false
	var lit: Array[GeometryInstance3D] = []
	var glows: Array[Node3D] = []


var _models: KitModels
var _random: RandomNumberGenerator = RandomNumberGenerator.new()
var _ink: StandardMaterial3D = StandardMaterial3D.new()
var _white_ink: StandardMaterial3D = StandardMaterial3D.new()
## Those that can move, by gate.
var _bridges: Dictionary[String, Bridge] = {}
var _steps: BridgeSteps
var _glow: ShaderMaterial = ShaderMaterial.new()


func _init(models: KitModels = null) -> void:
	name = "JetBridges"
	_models = models if models != null else KitModels.new()
	_ink.albedo_color = INK
	_ink.roughness = 0.6
	_white_ink.albedo_color = WHITE_INK
	_white_ink.roughness = 0.5
	_glow.shader = preload("res://world/kit/beacon_glow.gdshader")
	for setting: Array in [["light", LAMP_COLOUR], ["strength", LAMP_STRENGTH], ["beam", LAMP_BEAM], ["size", LAMP_SIZE]]:
		_glow.set_shader_parameter(str(setting[0]), setting[1])
	var columns: Array[Tables.Column] = [Tables.text("gate")]
	for part: String in ["wall_east", "wall_north", "wall_floor", "hub_east", "hub_north", "hub_floor", "hub_ground", "cab_east", "cab_north",
			"cab_floor", "cab_ground", "rest_east", "rest_north", "rest_floor", "rest_ground"]:
		columns.append(Tables.number(part, "m", -5000.0, 5000.0))
	for part: String in ["cab_heading", "rest_heading"]:
		columns.append(Tables.number(part, "deg", 0.0, 360.0))
	columns.append(Tables.number("docked", "", 0.0, 1.0))
	columns.append(Tables.number("tunnel", "m", 1.0, 30.0))
	columns.append(Tables.number("smooth", "", 0.0, 1.0))
	var errors: PackedStringArray = PackedStringArray()
	_steps = BridgeSteps.new(errors)
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		_add(row)
	for error: String in errors:
		push_error(error)


## Drives every bridge to where the work at its gate wants it, `now` in seconds of game time.
func show_work(works: Dictionary[String, GateWork], now: float) -> void:
	for gate: String in _bridges:
		var bridge: Bridge = _bridges[gate]
		var clock: float = _steps.clock(works.get(gate) as GateWork, now)
		if clock != bridge.clock:
			_arrange(bridge, clock)
		_warn(bridge, _steps.warns(clock), now)


## The cabs of all bridges that warn everybody, because they drive or are about to.
func ringing() -> PackedVector3Array:
	var cabs: PackedVector3Array = []
	for gate: String in _bridges:
		var bridge: Bridge = _bridges[gate]
		if bridge.warns:
			cabs.append((bridge.cab.drawing.get_parent() as Node3D).position + bridge.cab.drawing.position)
	return cabs


static func _place(row: Dictionary, spot: String, height: String) -> Vector3:
	return Vector3(float(row[spot + "_east"]), float(row[spot + "_" + height]), -float(row[spot + "_north"]))


## Looks along a line; the parts have their front at -z.
static func along(way: Vector3) -> Basis:
	return Basis.looking_at(way, Vector3.UP)


func _add(row: Dictionary) -> void:
	_random.seed = str(row["gate"]).hash()
	var gate: Node3D = Node3D.new()
	gate.name = "Bridge" + str(row["gate"])
	var hub: Vector3 = _place(row, "hub", "floor")
	gate.position = hub
	add_child(gate)
	# from here on every place counts from the round joint's floor
	var bridge: Bridge = Bridge.new()
	bridge.wall = _place(row, "wall", "floor") - hub
	bridge.ground = float(row["hub_ground"]) - hub.y
	bridge.tunnel = float(row["tunnel"])
	var smooth: bool = float(row["smooth"]) > 0.5
	var walkway: String = "bridge_gallery" if smooth else "bridge_walk"
	var tunnels: String = "bridge_long_" if smooth else "bridge_reach_" if bridge.tunnel > TUNNEL + 0.01 else "bridge_tunnel_"
	bridge.way = BridgeWay.new(_place(row, "rest", "floor") - hub, _place(row, "cab", "floor") - hub, deg_to_rad(float(row["cab_heading"])),
			Vector2(float(row["rest_ground"]), float(row["cab_ground"])) - Vector2(hub.y, hub.y))
	var look: Color = Color(0.86, 0.86, 0.84, _random.randf_range(0.35, 0.75))
	bridge.foot = _part(gate, "bridge_foot", look, false, true)
	bridge.rotunda = _part(gate, "bridge_rotunda", look, true)
	_walkway(gate, walkway, bridge.wall, bridge.ground, look)
	for share: float in [0.25, 0.75]:
		var shade: Part = Part.new()
		shade.drawing = Node3D.new()
		_add_shade(gate, shade, walkway)
		shade.put(Transform3D(along(bridge.wall), bridge.wall * share), bridge.ground)
		shade.drawing.free()
	for index: int in 3:
		bridge.tunnels.append(_part(gate, tunnels + "abc"[index], look, true))
	bridge.lift = _part(gate, "bridge_lift", look)
	bridge.carriage = _part(gate, "bridge_carriage", look, false, true)
	bridge.bogie = _part(gate, "bridge_bogie", look, false, true)
	for side: int in 2:
		bridge.wheels.append(_part(gate, "bridge_wheel", look))
	bridge.cab = _part(gate, "bridge_cab", look, true)
	bridge.hood = _part(bridge.cab.drawing, "bridge_hood", look).drawing
	if smooth:
		var board: GeometryInstance3D = _models.copy("bridge_board", Transform3D(Basis.IDENTITY, BOARD), look, false)
		board.visibility_range_end = REACH
		bridge.cab.drawing.add_child(board)
	for side: float in [-1.0, 1.0]:
		if smooth:
			var facing: Basis = Basis(Vector3.UP, 0.0 if side > 0.0 else PI)
			_sign(bridge.cab.drawing, str(row["gate"]), Transform3D(facing, BOARD + facing * BOARD_LETTERS), BOARD_LETTER, _white_ink)
		else:
			_sign(bridge.cab.drawing, str(row["gate"]), Transform3D(Basis(Vector3.UP, side * PI / 2.0), PLATE * Vector3(side, 1.0, 1.0)), LETTER, _ink)
	bridge.landing = _part(gate, "bridge_landing", look)
	bridge.stairs = _part(gate, "bridge_stairs", look)
	bridge.curtains = _many(gate, "bridge_curtain", roundi(360.0 / CURTAIN_TURN), look)
	bridge.posts = _many(gate, "bridge_jamb", 4, look)
	# the driven wheels left their rubber where they stand most of the time, at the aircraft
	_arrange(bridge, _steps.takes)
	var scuffs: Decal = StandWearView.lay(load(SCUFFS) as Texture2D, SCUFFED)
	scuffs.transform = bridge.bogie.drawing.transform.translated_local(Vector3(0.0, 0.0, SCUFFS_BACK))
	gate.add_child(scuffs)
	if bridge.way.moves():
		_bridges[str(row["gate"])] = bridge
		for part: Part in [bridge.lift, bridge.carriage, bridge.cab]:
			bridge.lit.append(part.drawing as GeometryInstance3D)
			for place: Vector3 in BEACONS[String(part.drawing.name)]:
				bridge.glows.append(_add_glow(part.drawing, place))
		_arrange(bridge, 0.0)


## Puts all moving parts where they belong when so many seconds of its work are done.
func _arrange(bridge: Bridge, clock: float) -> void:
	bridge.clock = clock
	var spot: BridgeWay.Spot = bridge.way.at(_steps.share(BridgeSteps.DRIVE, clock))
	var cab: Vector3 = spot.cab
	var flat: Vector3 = Vector3(cab.x, 0.0, cab.z).normalized()
	var level: Basis = along(flat)
	bridge.foot.put(Transform3D(level, Vector3(0.0, bridge.ground, 0.0)), bridge.ground)
	bridge.rotunda.put(Transform3D(level, Vector3.ZERO), bridge.ground)
	_hang_curtains(bridge, flat)
	# three tunnels, each running in the next one, drawn out evenly
	var start: Vector3 = flat * ROTUNDA
	var stop: Vector3 = cab - flat * CAB
	var way: Vector3 = (stop - start).normalized()
	var slack: float = start.distance_to(stop) - bridge.tunnel
	var slope: Basis = along(way)
	for index: int in 3:
		bridge.tunnels[index].put(Transform3D(slope, start + way * slack * index / 2.0), lerpf(bridge.ground, spot.ground, (index + 0.5) / 3.0))
	# lifting columns hang on the outer tunnel, their inner posts stand on the beam above the driven axle, which turns below it
	var ground: Vector3 = Vector3(spot.axle.x, spot.ground, spot.axle.z)
	bridge.lift.put(Transform3D(level, stop - way * (BridgeWay.AXLE_BACK - CAB)), spot.ground)
	bridge.carriage.put(Transform3D(level, ground), spot.ground)
	var steered: Basis = Basis(Vector3.UP, -spot.heading)
	bridge.bogie.put(Transform3D(steered, ground), spot.ground)
	for side: int in 2:
		# both are the same wheel, whose outer face looks to the right, so the left one is turned round and rolls the other way about its axle
		var out: float = 1.0 if side == 1 else -1.0
		var hub: Vector3 = ground + steered * Vector3(out * BridgeWay.TRACK, WHEEL, 0.0)
		var rolled: float = (spot.right if side == 1 else -spot.left) / WHEEL
		bridge.wheels[side].put(Transform3D(steered * Basis(Vector3.UP, 0.0 if side == 1 else PI) * Basis(Vector3.RIGHT, -rolled), hub), spot.ground)
	bridge.cab.put(Transform3D(along(bridge.way.look), cab), spot.ground)
	bridge.hood.transform = Transform3D(Basis.from_scale(Vector3(1.0, 1.0, lerpf(FOLDED, 1.0, _steps.share(BridgeSteps.HOOD, clock)))),
			Vector3(0.0, 0.0, -HOOD_AT))
	_lean_stairs(bridge, stop - way * (LANDING_AT - CAB), slope, level, spot.ground)


## Lets the lamps turn as long as the bridge warns everybody.
func _warn(bridge: Bridge, warns: bool, now: float) -> void:
	if not warns and not bridge.warns:
		return
	bridge.warns = warns
	var turn: float = fposmod(now * LAMP_TURNS, 1.0) * TAU
	for drawing: GeometryInstance3D in bridge.lit:
		drawing.set_instance_shader_parameter("beacon", fposmod(turn, TAU) if warns else -1.0)
	for glow: Node3D in bridge.glows:
		glow.visible = warns
		glow.basis = (glow.get_parent() as Node3D).basis.inverse() * Basis(Vector3.UP, -turn)


func _add_glow(carrier: Node3D, place: Vector3) -> Node3D:
	var glow: MeshInstance3D = MeshInstance3D.new()
	glow.mesh = QuadMesh.new()
	glow.material_override = _glow
	glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	glow.position = place
	glow.visible = false
	glow.extra_cull_margin = 2.0
	glow.visibility_range_end = LAMP_REACH
	carrier.add_child(glow)
	return glow


## The fixed walkway from the wall to the round joint, in pieces drawn a little longer or shorter so that they fit.
func _walkway(gate: Node3D, model: String, wall: Vector3, ground: float, look: Color) -> void:
	var out: Vector3 = Vector3(wall.x, 0.0, wall.z).normalized()
	var from: Vector3 = out * ROTUNDA
	var length: float = from.distance_to(wall)
	var count: int = maxi(roundi(length / WALK), 1)
	var turn: Basis = along(wall - from)
	turn.z *= length / (count * WALK)
	var places: Array[Transform3D] = []
	for index: int in count:
		places.append(Transform3D(turn, from.lerp(wall, float(index) / count)))
	var drawing: GeometryInstance3D = _models.cluster(model, places, look)
	drawing.visibility_range_end = REACH
	gate.add_child(drawing)
	var columns: int = floori(length / POST_EVERY)
	for index: int in columns:
		var place: Vector3 = wall.lerp(from, (index + 1.0) / (columns + 1.0))
		_part(gate, "bridge_post", look).drawing.transform = Transform3D(along(out), place)
		_part(gate, "bridge_foot", look, false, true).drawing.transform = Transform3D(along(out), Vector3(place.x, ground, place.z))


## Pieces of curtain all around the joint except where the walkway and the tunnel leave it.
func _hang_curtains(bridge: Bridge, flat: Vector3) -> void:
	var tunnel: float = rad_to_deg(atan2(-flat.x, -flat.z))
	var walkway: float = rad_to_deg(atan2(-bridge.wall.x, -bridge.wall.z))
	var post: int = 0
	for opening: Vector2 in [Vector2(tunnel, TUNNEL_OPENING), Vector2(walkway, WALK_OPENING)]:
		for side: float in [-1.0, 1.0]:
			bridge.posts.set_instance_transform(post, Transform3D(Basis(Vector3.UP, deg_to_rad(opening.x + side * opening.y)), Vector3.ZERO))
			post += 1
	var pieces: int = 0
	for index: int in bridge.curtains.instance_count:
		var turn: float = tunnel + TUNNEL_OPENING + CURTAIN_TURN * (index + 0.5)
		var from_tunnel: float = absf(wrapf(turn - tunnel, -180.0, 180.0)) - TUNNEL_OPENING
		var from_walkway: float = absf(wrapf(turn - walkway, -180.0, 180.0)) - WALK_OPENING
		if minf(from_tunnel, from_walkway) > -CURTAIN_TURN * 0.25:
			bridge.curtains.set_instance_transform(pieces, Transform3D(Basis(Vector3.UP, deg_to_rad(turn)), Vector3.ZERO))
			pieces += 1
	bridge.curtains.visible_instance_count = pieces


## The platform at the tunnel's right side and the flight of stairs that reaches from it back down to the ground.
func _lean_stairs(bridge: Bridge, at: Vector3, slope: Basis, level: Basis, ground: float) -> void:
	var platform: Vector3 = at + level.x * TUNNEL_SIDE + slope.y * TUNNEL_SEAT
	bridge.landing.put(Transform3D(level, platform), ground)
	var top: Vector3 = platform + level.x * 0.52 + level.z * LANDING_BACK
	# the flight has a fixed length and leans until its wheels stand on the ground
	var lean: float = asin(clampf((top.y - ground - STAIR_WHEEL) / STAIRS, 0.0, 0.95))
	bridge.stairs.put(Transform3D(level * Basis(Vector3.RIGHT, lean), top), ground)


## The gate's name in flat letters of this height, looking along the place's z.
func _sign(cab: Node3D, text: String, place: Transform3D, high: float, ink: StandardMaterial3D) -> void:
	var letters: TextMesh = TextMesh.new()
	letters.text = text
	letters.font_size = 96
	letters.pixel_size = high / 70.0
	letters.depth = 0.004
	letters.curve_step = 2.0
	letters.material = ink
	var drawing: MeshInstance3D = MeshInstance3D.new()
	drawing.mesh = letters
	drawing.transform = place
	drawing.visibility_range_end = SIGN_REACH
	drawing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	cab.add_child(drawing)


## One part, not yet at its place. One that `hangs` in the air shades the ground below it, one that `stands` brings its own shade.
func _part(gate: Node3D, model: String, look: Color, hangs: bool = false, stands: bool = false) -> Part:
	var part: Part = Part.new()
	var drawing: GeometryInstance3D = _models.copy(model, Transform3D.IDENTITY, look, stands)
	drawing.name = model
	drawing.visibility_range_end = REACH
	gate.add_child(drawing)
	part.drawing = drawing
	if hangs:
		_add_shade(gate, part, model)
	return part


func _add_shade(gate: Node3D, part: Part, model: String) -> void:
	part.shade = GroundShade.common().under(model)
	part.offset = part.shade.position
	gate.add_child(part.shade)


## Room for up to `count` copies of a small part around the joint.
func _many(gate: Node3D, model: String, count: int, look: Color) -> MultiMesh:
	var places: Array[Transform3D] = []
	places.resize(count)
	places.fill(Transform3D.IDENTITY)
	var drawing: MultiMeshInstance3D = _models.cluster(model, places, look)
	drawing.visibility_range_end = REACH
	gate.add_child(drawing)
	return drawing.multimesh
