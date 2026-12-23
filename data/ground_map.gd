class_name GroundMap
extends RefCounted
## Height of the ground, the same for wheels and for pictures.
##
## Heights are metres above the field elevation (599 ft), so they are small and can be negative.
## Runways follow a straight line between their surveyed ends until a finer grid is loaded.


class Strip:
	var east: float
	var north: float
	var along_east: float
	var along_north: float
	var length: float
	var start_height: float
	var slope: float


## Metres above sea level where height is zero.
const FIELD_ELEVATION: float = 182.5752

var _strips: Array[Strip] = []


static func from_runways(ends: Array[AirportMap.RunwayEnd]) -> GroundMap:
	var map := GroundMap.new()
	var by_name: Dictionary[String, AirportMap.RunwayEnd] = {}
	for end: AirportMap.RunwayEnd in ends:
		by_name[end.name] = end
	for end: AirportMap.RunwayEnd in ends:
		# Each runway has two ends. One strip is enough.
		if end.heading >= PI:
			continue
		var other: AirportMap.RunwayEnd = by_name[end.opposite]
		var strip := Strip.new()
		strip.east = end.east
		strip.north = end.north
		strip.along_east = sin(end.heading)
		strip.along_north = cos(end.heading)
		strip.length = (other.east - end.east) * strip.along_east + (other.north - end.north) * strip.along_north
		strip.start_height = end.elevation - FIELD_ELEVATION
		strip.slope = (other.elevation - end.elevation) / strip.length
		map._strips.append(strip)
	return map


func height_at(east: float, north: float) -> float:
	var best: float = INF
	var height: float = 0.0
	for strip: Strip in _strips:
		var de: float = east - strip.east
		var dn: float = north - strip.north
		var along: float = de * strip.along_east + dn * strip.along_north
		var off: float = absf(de * strip.along_north - dn * strip.along_east)
		var on: float = clampf(along, 0.0, strip.length)
		var distance: float = off + absf(along - on)
		if distance < best:
			best = distance
			height = strip.start_height + strip.slope * on
	return height
