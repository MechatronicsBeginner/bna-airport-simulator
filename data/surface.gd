class_name Surface
extends RefCounted
## How well tyres hold on one kind of ground. Each number is a share of the load on the tyre.

const PATH: String = "res://data/surfaces.tsv"

var name: String
## What the automatic anti-skid gets out of the tyre when braking hard.
var braking: float
## Grip against sliding sideways.
var side: float
## A wheel that does not turn yet, as in the first moment after touchdown.
var sliding: float
var rolling: float


static func load_all(errors: PackedStringArray) -> Dictionary[String, Surface]:
	var columns: Array[Tables.Column] = [
		Tables.text("surface"), Tables.number("braking", "1", 0.02, 1.0), Tables.number("side", "1", 0.02, 1.0),
		Tables.number("sliding", "1", 0.02, 1.0), Tables.number("rolling", "1", 0.005, 0.3),
	]
	var surfaces: Dictionary[String, Surface] = {}
	for row: Dictionary in Tables.load_table(PATH, columns, errors):
		var surface := Surface.new()
		surface.name = row["surface"]
		surface.braking = row["braking"]
		surface.side = row["side"]
		surface.sliding = row["sliding"]
		surface.rolling = row["rolling"]
		surfaces[surface.name] = surface
	return surfaces
