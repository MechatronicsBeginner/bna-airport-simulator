class_name RunwayFrame
extends RefCounted
## Places seen from a landing threshold: how far down the runway, and how far right of its centreline.

## The surveyed lines miss the centreline by up to this many metres.
const ON_CENTRELINE: float = 4.0
## A line leads off the runway once it is this far from the centreline.
const LED_OFF: float = 10.0

var name: String
var threshold_east: float
var threshold_north: float
## Above the field elevation.
var threshold_height: float
var heading: float
## From the landing threshold to the end of the runway.
var length: float
## From the start of the pavement to the landing threshold.
var displaced: float
var width: float
## Places where a runway exit begins, metres past the threshold, nearest first.
var exits: PackedFloat64Array = []

var _sin: float
var _cos: float


static func from_end(end: AirportMap.RunwayEnd, ground: GroundMap, taxiways: Array[AirportMap.Shape] = []) -> RunwayFrame:
	var frame := RunwayFrame.new()
	frame.name = end.name
	frame.heading = end.heading
	frame._sin = sin(end.heading)
	frame._cos = cos(end.heading)
	frame.threshold_east = end.east + end.displaced * frame._sin
	frame.threshold_north = end.north + end.displaced * frame._cos
	frame.threshold_height = ground.height_at(frame.threshold_east, frame.threshold_north)
	frame.displaced = end.displaced
	frame.length = end.landing_distance
	frame.width = end.width
	frame._find_exits(taxiways)
	return frame


## A level runway anywhere, for tests.
static func straight(p_heading: float, p_length: float) -> RunwayFrame:
	var frame := RunwayFrame.new()
	frame.name = "test"
	frame.heading = p_heading
	frame._sin = sin(p_heading)
	frame._cos = cos(p_heading)
	frame.length = p_length
	frame.width = 45.72
	return frame


## An exit is a taxiway line that starts on the centreline and does not lead back toward the threshold.
func _find_exits(taxiways: Array[AirportMap.Shape]) -> void:
	for way: AirportMap.Shape in taxiways:
		for reverse: bool in [false, true]:
			var points: PackedVector2Array = way.points.duplicate()
			if reverse:
				points.reverse()
			var start: float = along(points[0].x, points[0].y)
			if absf(across(points[0].x, points[0].y)) > ON_CENTRELINE or start < 0.0 or start > length:
				continue
			for point: Vector2 in points:
				if absf(across(point.x, point.y)) > LED_OFF:
					if along(point.x, point.y) > start - ON_CENTRELINE:
						exits.append(start)
					break
	exits.sort()


func along(east: float, north: float) -> float:
	return (east - threshold_east) * _sin + (north - threshold_north) * _cos


func across(east: float, north: float) -> float:
	return (east - threshold_east) * _cos - (north - threshold_north) * _sin


func east_at(p_along: float, p_across: float) -> float:
	return threshold_east + p_along * _sin + p_across * _cos


func north_at(p_along: float, p_across: float) -> float:
	return threshold_north + p_along * _cos - p_across * _sin
