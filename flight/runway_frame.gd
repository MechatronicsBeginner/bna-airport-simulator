class_name RunwayFrame
extends RefCounted
## Places seen from a landing threshold: how far down the runway, and how far right of its centreline.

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


static func from_end(end: AirportMap.RunwayEnd, ground: GroundMap) -> RunwayFrame:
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


func along(east: float, north: float) -> float:
	return (east - threshold_east) * _sin + (north - threshold_north) * _cos


func across(east: float, north: float) -> float:
	return (east - threshold_east) * _cos - (north - threshold_north) * _sin


func east_at(p_along: float, p_across: float) -> float:
	return threshold_east + p_along * _sin + p_across * _cos


func north_at(p_along: float, p_across: float) -> float:
	return threshold_north + p_along * _cos - p_across * _sin
