class_name GroundShade
extends RefCounted
## The soft shade that things throw on the ground because they hide some of the sky. It only dims the light of the sky, never the sun's.
## tools/workshop/shade.py works out the pictures. Without it everything seems to float.

const TABLE: String = "res://assets/kit/shades.tsv"
const SHEET: String = "res://assets/kit/shades.png"
const OWN: String = "res://assets/kit/shade_%s.png"
## Drawings with this bit in their layers take the shade: the ground and what is painted on it.
const GROUND_LAYER: int = 2
## Ground slopes, so the shade reaches this many metres up and down.
const DEEP: float = 1.6
## Metres from the eye at which the shade starts to fade, and in how many more it is gone.
const FADE_FROM: float = 220.0
const FADE: float = 60.0
## A pavement's roughness, which the shade must set again where it lies.
const ROUGH: float = 0.88

static var _common: GroundShade

var _rows: Dictionary[String, Dictionary] = {}
var _pictures: Dictionary[String, Texture2D] = {}
var _sheet: Image = (load(SHEET) as Texture2D).get_image()
var _dark: ImageTexture


func _init() -> void:
	var columns: Array[Tables.Column] = [Tables.text("model"), Tables.number("column", "", 0.0, 64.0), Tables.number("row", "", 0.0, 64.0)]
	for edge: String in ["left", "right", "front", "back"]:
		columns.append(Tables.number(edge, "m", -200.0, 200.0))
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		_rows[str(row["model"])] = row
	for error: String in errors:
		push_error(error)
	# red: how much light of the sky is left, green: roughness, blue: metal
	var dark: Image = Image.create_empty(8, 8, false, Image.FORMAT_RGB8)
	dark.fill(Color(0.0, ROUGH, 0.0))
	_dark = ImageTexture.create_from_image(dark)


## The one that everybody shares, so that the pictures are cut out of the sheet once.
static func common() -> GroundShade:
	if _common == null:
		_common = GroundShade.new()
	return _common


func has(model: String) -> bool:
	return _rows.has(model)


## The shade of a model that stands with its zero point on the ground, for a node with the model's own axes.
func under(model: String) -> Decal:
	var row: Dictionary = _rows[model]
	var left: float = float(row["left"])
	var right: float = float(row["right"])
	var front: float = float(row["front"])
	var back: float = float(row["back"])
	var shade: Decal = Decal.new()
	shade.name = "Shade"
	shade.size = Vector3(right - left, DEEP, back - front)
	shade.position = Vector3((left + right) / 2.0, 0.0, (front + back) / 2.0)
	shade.texture_albedo = _picture(model, row)
	shade.texture_orm = _dark
	shade.albedo_mix = 0.0
	shade.upper_fade = 0.0
	shade.lower_fade = 0.0
	shade.cull_mask = GROUND_LAYER
	shade.distance_fade_enabled = true
	shade.distance_fade_begin = FADE_FROM
	shade.distance_fade_length = FADE
	return shade


## Takes the model's tile out of the sheet and turns light into opacity.
func _picture(model: String, row: Dictionary) -> Texture2D:
	if _pictures.has(model):
		return _pictures[model]
	var tile: Image
	if ResourceLoader.exists(OWN % model):
		tile = (load(OWN % model) as Texture2D).get_image()
	else:
		var side: int = _sheet.get_width() / 8
		tile = _sheet.get_region(Rect2i(int(row["column"]) * side, int(row["row"]) * side, side, side))
	if tile.is_compressed():
		tile.decompress()
	tile.convert(Image.FORMAT_L8)
	var light: PackedByteArray = tile.get_data()
	var out: PackedByteArray = PackedByteArray()
	out.resize(light.size() * 4)
	for index: int in light.size():
		out[index * 4 + 3] = 255 - light[index]
	var picture: Image = Image.create_from_data(tile.get_width(), tile.get_height(), false, Image.FORMAT_RGBA8, out)
	picture.generate_mipmaps()
	_pictures[model] = ImageTexture.create_from_image(picture)
	return _pictures[model]
