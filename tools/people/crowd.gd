extends Node
## Draws small flat pictures of people for rooms that are only seen through their windows, all on one sheet.
##
##     tools/render.sh 640x480 res://tools/people/crowd.tscn assets/people/crowd.png
##
## Every picture is WIDE x HIGH metres, 16 in a row. Row 0: standing. Row 1: sitting, then standing with a case. Rows 2 and 3: four people
## who walk to the right, eight pictures of each step cycle. world/kit/kit_window.gdshader counts on this order.

const WIDE: float = 4.0 / 3.0
const HIGH: float = 2.0
const COLUMNS: int = 16
const ROWS: int = 4
const DOTS: int = 96  # a metre
const STEPS: int = 8
const SHIRTS: PackedColorArray = [Color(0.85, 0.84, 0.81), Color(0.56, 0.59, 0.64), Color(0.23, 0.25, 0.28), Color(0.42, 0.18, 0.20)]
# person, move, second, degrees from looking at the window, top, bottom, hair, case
const STANDING: PackedStringArray = [
	"man_a stand 1 170 23283a 3a4a63 1b1310 15161a", "woman_a phone 2 20 5a1f28 26282d 3a281b 15161a", "suit_a look 1 200 23283a 1c2436 8f8a83 15161a",
	"woman_b stand 3 -60 2c2c2f 17181b 1b1310 15161a", "man_b hips 1 10 34507a 5b5344 b9b5ae 15161a", "man_c phone 4 -30 6d7076 3a4a63 2a1c14 15161a",
	"woman_c folded 1 150 7b3b2a 26282d d2cec6 15161a", "woman_d shift 5 0 d8d2c4 2d3a52 1b1310 15161a", "suit_b phone 6 190 16171a 17181b 0f0d0c 15161a",
	"man_a talk 3 90 2f4a3c 26282d 1b1310 15161a", "woman_a talk 7 -90 34507a 3a4a63 57422c 15161a", "man_c stand 5 180 b9bcc2 2d3a52 3a281b 15161a",
	"woman_b look 2 15 8a6f4d 26282d 0f0d0c 15161a", "man_b shift 6 175 4d4a2e 26282d 8f8a83 15161a", "woman_c stand 2 -20 1d3f4f 17181b b9b5ae 15161a",
	"woman_d phone 1 165 3c2a45 26282d 2a1c14 15161a",
]
const SITTING: PackedStringArray = [
	"man_a sit 1 0 5a1f28 26282d 1b1310 15161a", "woman_a sitcross 1 0 6d7076 3a4a63 3a281b 15161a", "man_b sit 2 180 2f4a3c 5b5344 b9b5ae 15161a",
	"woman_d sitcross 2 180 23283a 2d3a52 1b1310 15161a", "suit_b sitcross 1 10 2c2c2f 17181b 0f0d0c 15161a", "woman_c sit 1 -15 8a6f4d 26282d d2cec6 15161a",
	"man_c sit 0 185 34507a 26282d 2a1c14 15161a", "woman_b sitcross 0 170 b9bcc2 17181b 1b1310 15161a",
	"man_a wait 1 20 6d7076 26282d 1b1310 5a1a22", "woman_a wait 2 190 1d3f4f 26282d 57422c 23504f", "suit_a waitlook 1 -40 16171a 17181b 8f8a83 15161a",
	"woman_d waitlook 2 200 7b3b2a 3a4a63 2a1c14 a7a9ab", "man_c wait 3 160 d8d2c4 3a4a63 3a281b 1c2338", "woman_c wait 4 0 3c2a45 26282d b9b5ae 7c2f52",
	"suit_b wait 5 30 23283a 1c2436 0f0d0c 3a3d42", "woman_b waitlook 3 -170 5a1f28 17181b 0f0d0c c0752a",
]
const WALKING: PackedStringArray = [
	"suit_a pull 0 90 23283a 1c2436 8f8a83 15161a", "woman_a walk2 0 90 5a1f28 26282d 3a281b 15161a", "man_c walk 0 90 2f4a3c 3a4a63 2a1c14 15161a",
	"woman_d pull 0 90 d8d2c4 26282d 1b1310 23504f",
]


func _ready() -> void:
	var models: PeopleModels = PeopleModels.new()
	models.set_now(0.0)
	var sheet: SubViewport = SubViewport.new()
	sheet.size = Vector2i(roundi(WIDE * DOTS) * COLUMNS, roundi(HIGH * DOTS) * ROWS)
	sheet.transparent_bg = true
	sheet.own_world_3d = true
	sheet.msaa_3d = Viewport.MSAA_4X
	sheet.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(sheet)
	for index: int in COLUMNS:
		_put(sheet, models, STANDING[index], index, 0, 0.0)
		_put(sheet, models, SITTING[index], index, 1, 0.0)
	for index: int in STEPS * WALKING.size():
		var phase: float = float(index % STEPS) / STEPS
		_put(sheet, models, WALKING[index / STEPS], index % COLUMNS, 2 + index / COLUMNS, phase)
	var camera: Camera3D = Camera3D.new()
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = HIGH * ROWS
	camera.position = Vector3(WIDE * COLUMNS / 2.0, HIGH * (1.0 - ROWS / 2.0), 20.0)
	sheet.add_child(camera)
	_light(sheet)
	for picture: int in 6:
		await RenderingServer.frame_post_draw
	var image: Image = sheet.get_texture().get_image()
	image.convert(Image.FORMAT_RGBA8)
	var error: Error = image.save_png(OS.get_cmdline_user_args()[0])
	print("crowd %s %s" % [image.get_size(), error_string(error)])
	get_tree().quit()


func _put(sheet: SubViewport, models: PeopleModels, about: String, column: int, row: int, phase: float) -> void:
	var words: PackedStringArray = about.split(" ")
	var look: PeopleModels.Look = PeopleModels.Look.new()
	look.top = Color(words[4])
	look.bottom = Color(words[5])
	look.hair = Color(words[6])
	look.extra = Color(words[7])
	look.accent = SHIRTS[(column * 3 + row) % SHIRTS.size()]
	# what somebody pulls trails behind, so the middle of the picture lies there
	var shift: float = 0.27 if words[1] == "pull" else 0.0
	var spot: Vector3 = Vector3(WIDE * (column + 0.5) + shift, -HIGH * row, 0.0)
	var place: Transform3D = Transform3D(Basis(Vector3.UP, PI + deg_to_rad(float(words[3]))), spot)
	var ahead: float = phase * models.length(words[1]) if row >= 2 else float(words[2])
	sheet.add_child(models.copy(words[0], place, words[1], ahead, look))


## Daylight from the window and lamps above, without shadows.
func _light(sheet: SubViewport) -> void:
	var environment: Environment = Environment.new()
	environment.background_mode = Environment.BG_CLEAR_COLOR
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color.WHITE
	environment.ambient_light_energy = 0.55
	var world: WorldEnvironment = WorldEnvironment.new()
	world.environment = environment
	sheet.add_child(world)
	for way: Vector3 in [Vector3(0.3, -0.5, -1.0), Vector3(-0.2, -1.0, 0.1)]:
		var lamp: DirectionalLight3D = DirectionalLight3D.new()
		sheet.add_child(lamp)
		lamp.look_at_from_position(Vector3.ZERO, way)
		lamp.light_energy = 0.7
