extends TestCase
## The ground under the wheels: real heights, no steps where one source ends and the next begins.

var _errors: PackedStringArray = []
var _ends: Array[AirportMap.RunwayEnd] = AirportMap.load_runway_ends(_errors)
var _ground: GroundMap = GroundMap.at_airport(_ends, _errors)


func test_everything_loads() -> void:
	check(_errors.is_empty(), "\n".join(_errors))


func test_runway_ends_have_their_published_height() -> void:
	for end: AirportMap.RunwayEnd in _ends:
		var height: float = _ground.height_at(end.east + sin(end.heading), end.north + cos(end.heading))
		within(height - (end.elevation - GroundMap.FIELD_ELEVATION), -0.35, 0.35, "end %s" % end.name)


func test_no_steps_at_the_runway_edge() -> void:
	for end: AirportMap.RunwayEnd in _ends:
		for along: float in range(200, 2000, 90):
			for side: float in [-1.0, 1.0]:
				var out: Array[float] = []
				for across: float in [22.8, 22.9]:
					var east: float = end.east + sin(end.heading) * along + cos(end.heading) * across * side
					var north: float = end.north + cos(end.heading) * along - sin(end.heading) * across * side
					out.append(_ground.height_at(east, north))
				within(out[1] - out[0], -0.2, 0.2, "%s, %d m along, side %d" % [end.name, along, side])


func test_runways_are_smooth() -> void:
	# a rough strip would shake every aircraft that rolls on it. 13/31 passes over the crown of 2L/20R, which counts for 0.18 m
	for end: AirportMap.RunwayEnd in _ends:
		var worst: float = 0.0
		for along: float in range(30, 2200, 5):
			var heights: Array[float] = []
			for step: float in [-15.0, 0.0, 15.0]:
				heights.append(_ground.height_at(end.east + sin(end.heading) * (along + step), end.north + cos(end.heading) * (along + step)))
			worst = maxf(worst, absf(heights[0] - 2.0 * heights[1] + heights[2]))
		within(worst, 0.0, 0.2 if end.name in ["13", "31"] else 0.1, "bend of runway %s over 30 m" % end.name)


func test_the_two_surveys_meet() -> void:
	for north: float in range(-2600, 2600, 170):
		var before: float = _ground.height_at(-3040.0 + 121.0, north)
		for step: int in range(1, 130):
			var here: float = _ground.height_at(-3040.0 + 121.0 - step, north)
			within(here - before, -1.6, 1.6, "west edge, north %d, %d m out" % [north, step])
			before = here


func test_an_empty_map_is_flat() -> void:
	equal(GroundMap.new().height_at(100.0, -400.0), 0.0, "height")
