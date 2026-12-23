class_name GroundMap
extends RefCounted
## Height of the ground, the same for wheels and for pictures.
##
## Heights are metres above the field elevation (599 ft), so they are small and can be negative.
## Runways come from their own table, smooth and with a crown in the middle. Everything else comes from a
## laser survey: 2 m squares around the airport, 4 m squares out to 6 km, 20 m squares out to 12 km. An empty map is flat.


## One runway: rows of heights along it, and in each row one height for each lane across.
class Strip:
	var east: float
	var north: float
	var along_east: float
	var along_north: float
	var length: float
	var row_length: float
	var heights: PackedFloat64Array = []

	func height_at(along: float, across: float) -> float:
		var row: int = mini(int(along / row_length), heights.size() / LANES.size() - 2)
		var lane: int = 0
		while lane < LANES.size() - 2 and across > LANES[lane + 1]:
			lane += 1
		var ahead: float = along / row_length - row
		var right: float = (across - LANES[lane]) / (LANES[lane + 1] - LANES[lane])
		var first: int = row * LANES.size() + lane
		var next: int = first + LANES.size()
		return lerpf(lerpf(heights[first], heights[first + 1], right), lerpf(heights[next], heights[next + 1], right), ahead)


## A square grid of heights, rows from north to south, two bytes each.
class Survey:
	var west: float
	var north: float
	var step: float
	var count: int
	var scale: float
	var offset: float
	var bytes: PackedByteArray

	static func read(name: String, errors: PackedStringArray) -> Survey:
		var survey := Survey.new()
		var about: Variant = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + name + ".json"))
		survey.bytes = FileAccess.get_file_as_bytes(FOLDER + name + ".r16")
		if about is not Dictionary or survey.bytes.is_empty():
			errors.append("%s is missing or damaged" % (FOLDER + name))
			return survey
		var box: Dictionary = about
		survey.west = box["west"]
		survey.north = box["north"]
		survey.step = box["step"]
		survey.count = int(box["count"] as float)
		survey.scale = box["scale"]
		survey.offset = box["offset"]
		return survey

	func height_at(p_east: float, p_north: float) -> float:
		var x: float = clampf((p_east - west) / step, 0.0, count - 1.001)
		var y: float = clampf((north - p_north) / step, 0.0, count - 1.001)
		var column: int = int(x)
		var first: int = (int(y) * count + column) * 2
		var next: int = first + count * 2
		var right: float = x - column
		var upper: float = lerpf(bytes.decode_u16(first), bytes.decode_u16(first + 2), right)
		var lower: float = lerpf(bytes.decode_u16(next), bytes.decode_u16(next + 2), right)
		return lerpf(upper, lower, y - int(y)) * scale + offset

	## 1 well inside the grid, 0 at its edge and beyond. The terrain shader fades between the grids in the same way.
	func share(p_east: float, p_north: float) -> float:
		var size: float = step * (count - 1)
		var u: float = (p_east - west) / size
		var v: float = (north - p_north) / size
		return smoothstep(0.0, 0.02, minf(minf(u, 1.0 - u), minf(v, 1.0 - v)))


## Metres above sea level where height is zero.
const FIELD_ELEVATION: float = 182.5752
const FOLDER: String = "res://assets/ground/"
const RUNWAYS: String = "res://data/airport/runway_heights.tsv"
## Metres right of a runway's centreline.
const LANES: PackedFloat64Array = [-22.86, -19.5, -13.0, -6.5, 0.0, 6.5, 13.0, 19.5, 22.86]

var _strips: Array[Strip] = []
var _near: Survey
var _mid: Survey
var _far: Survey


static func at_airport(ends: Array[AirportMap.RunwayEnd], errors: PackedStringArray) -> GroundMap:
	var map := GroundMap.new()
	map._near = Survey.read("height_near", errors)
	map._mid = Survey.read("height_mid", errors)
	map._far = Survey.read("height_far", errors)
	var columns: Array[Tables.Column] = [Tables.text("from"), Tables.number("along", "m", 0.0, 5000.0)]
	for lane: float in LANES:
		columns.append(Tables.number("%.2f" % lane, "m", -100.0, 100.0))
	var strip: Strip = null
	var last: String = ""
	for row: Dictionary in Tables.load_table(RUNWAYS, columns, errors):
		if row["from"] != last:
			last = row["from"]
			strip = Strip.new()
			for end: AirportMap.RunwayEnd in ends:
				if end.name == last:
					strip.east = end.east
					strip.north = end.north
					strip.along_east = sin(end.heading)
					strip.along_north = cos(end.heading)
			map._strips.append(strip)
		elif strip.row_length == 0.0:
			strip.row_length = row["along"]
		strip.length = row["along"]
		for lane: float in LANES:
			strip.heights.append(row["%.2f" % lane] as float)
	return map


func height_at(east: float, north: float) -> float:
	for strip: Strip in _strips:
		var de: float = east - strip.east
		var dn: float = north - strip.north
		var along: float = de * strip.along_east + dn * strip.along_north
		if along < 0.0 or along > strip.length:
			continue
		var across: float = de * strip.along_north - dn * strip.along_east
		if absf(across) <= LANES[-1]:
			return strip.height_at(along, across)
	if _near == null:
		return 0.0
	var share: float = _near.share(east, north)
	if share >= 1.0:
		return _near.height_at(east, north)
	var middle: float = _mid.share(east, north)
	var level: float = _far.height_at(east, north) if middle < 1.0 else 0.0
	level = lerpf(level, _mid.height_at(east, north) if middle > 0.0 else 0.0, middle)
	return lerpf(level, _near.height_at(east, north) if share > 0.0 else 0.0, share)
