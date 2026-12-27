class_name GroundTrip
extends RefCounted
## One aircraft on one path: when it sets off, how fast, and where it waits until when. Tells for every moment where the aircraft is.

## Nobody waits here.
const NEVER: float = -1.0
## Seconds.
const JUST_BEFORE: float = 0.1

var path: TaxiPath
## Milliseconds of game time.
var begin: int
var first_speed: float
## Seconds that it stands at least where the tug lets go.
var pause: float
## The samples where it stops, and the second after the beginning before which it does not go on.
var stops: Dictionary[int, float] = {}

## By sample: seconds after the beginning when the nose wheel comes there and when it goes on, and the speed there.
var _comes: PackedFloat64Array = []
var _goes: PackedFloat64Array = []
var _speed: PackedFloat64Array = []


static func along(p_path: TaxiPath, rules: OpsRules, p_begin: int, p_first_speed: float, p_pause: float,
		p_stops: Dictionary[int, float]) -> GroundTrip:
	var trip: GroundTrip = GroundTrip.new()
	trip.path = p_path
	trip.begin = p_begin
	trip.first_speed = p_first_speed
	trip.pause = p_pause
	trip.stops = p_stops
	trip._work_out(rules)
	return trip


## The same trip at another time. Its stops, if there are any, move with it.
func moved_to(p_begin: int) -> GroundTrip:
	var trip: GroundTrip = GroundTrip.new()
	trip.path = path
	trip.begin = p_begin
	trip.first_speed = first_speed
	trip.pause = pause
	trip.stops = stops
	trip._comes = _comes
	trip._goes = _goes
	trip._speed = _speed
	return trip


func _work_out(rules: OpsRules) -> void:
	# names of its own for everything that the loops touch, because looking into another object at every sample takes twice as long
	var at: PackedFloat64Array = path.at
	var fastest: PackedFloat64Array = path.fastest
	var pushed: int = path.pushed
	var count: int = at.size()
	# squares of the speeds, because steady braking changes them evenly along the way
	var squares: PackedFloat64Array = []
	squares.resize(count)
	for index: int in count:
		squares[index] = fastest[index] * fastest[index]
	for sample: int in stops:
		squares[sample] = 0.0
	if pushed > 0:
		squares[pushed] = 0.0
	squares[count - 1] = 0.0
	var next: float = 0.0
	for index: int in range(count - 2, -1, -1):
		next += 2.0 * (rules.tug_speed_up if index < pushed else rules.slow_down) * (at[index + 1] - at[index])
		if squares[index] > next:
			squares[index] = next
		else:
			next = squares[index]
	var comes: PackedFloat64Array = []
	var goes: PackedFloat64Array = []
	var speeds: PackedFloat64Array = []
	comes.resize(count)
	goes.resize(count)
	speeds.resize(count)
	var before: float = first_speed * first_speed
	var speed: float = first_speed
	var clock: float = maxf(stops.get(0, 0.0), 0.0)
	speeds[0] = first_speed
	goes[0] = clock
	var hardest: float = 2.0 * rules.slow_down_most
	var has_stops: bool = not stops.is_empty()
	for index: int in range(1, count):
		var piece: float = at[index] - at[index - 1]
		var most: float = before + 2.0 * (rules.tug_speed_up if index <= pushed else rules.speed_up) * piece
		# whoever comes in too fast brakes hard, but not at once
		before = maxf(clampf(squares[index], minf(before - hardest * piece, before), most), 0.0)
		var last_speed: float = speed
		speed = sqrt(before)
		clock += 2.0 * piece / maxf(last_speed + speed, 1.0e-3)
		speeds[index] = speed
		comes[index] = clock
		if index == pushed:
			clock += pause
		if has_stops:
			clock = maxf(clock, stops.get(index, NEVER))
		goes[index] = clock
	_comes = comes
	_goes = goes
	_speed = speeds


## Milliseconds of game time when it stands at its goal.
func end() -> int:
	return begin + roundi(_comes[-1] * 1000.0)


## When it takes a block that it needs from so many metres on, and when it leaves one: the two ends of an entry in the GroundPlan.
func takes(metres: float, now: int) -> int:
	return now if metres == -INF else time_at(metres)


func leaves(metres: float) -> int:
	return GroundPlan.FOREVER if metres == INF else time_at(metres, true)


## Milliseconds of game time when the nose wheel has rolled so many metres, before or after a wait at that very place.
func time_at(metres: float, after_wait: bool = false) -> int:
	return begin + roundi(seconds_at(metres, after_wait) * 1000.0)


func seconds_at(metres: float, after_wait: bool = false) -> float:
	if metres <= 0.0:
		return _goes[0] if after_wait else 0.0
	if metres >= path.length:
		return _comes[-1]
	var at: PackedFloat64Array = path.at
	var index: int = clampi(at.bsearch(metres, false) - 1, 0, at.size() - 2)
	var share: float = (metres - at[index]) / (at[index + 1] - at[index])
	if share <= 0.0 and not after_wait:
		return _comes[index]
	return lerpf(_goes[index], _comes[index + 1], share)


## Seconds after the beginning when the nose wheel gets to a sample of the path, and when it goes on from there.
func comes_to(sample: int) -> float:
	return _comes[sample]


func goes_from(sample: int) -> float:
	return _goes[sample]


## Speed where the nose wheel passes this sample.
func speed_at(sample: int) -> float:
	return _speed[sample]


## Where it is at a moment: [the last sample it passed, the share of the way to the next one, speed, acceleration].
func moment(time: float) -> PackedFloat64Array:
	var seconds: float = (time - begin) / 1000.0
	var last: int = _comes.size() - 1
	var index: int = _comes.bsearch(seconds, false) - 1
	if index < 0:
		# a picture between two ticks may show the moment just before the flight module handed it over
		return [0.0, first_speed * maxf(seconds, -JUST_BEFORE) / (path.at[1] - path.at[0]), first_speed, 0.0]
	if index >= last:
		return [last - 1.0, 1.0, 0.0, 0.0]
	if seconds <= _goes[index]:
		return [float(index), 0.0, 0.0 if _goes[index] > _comes[index] else _speed[index], 0.0]
	var passed: float = seconds - _goes[index]
	var takes: float = _comes[index + 1] - _goes[index]
	# after a wait it starts from rest, although it came with some speed
	var gaining: float = (_speed[index + 1] - _speed[index]) / takes
	var way: float = _speed[index] * passed + gaining * passed * passed / 2.0
	var share: float = clampf(way / (path.at[index + 1] - path.at[index]), 0.0, 1.0)
	return [float(index), share, _speed[index] + gaining * passed, gaining]


## Metres the nose wheel has rolled at a moment.
func metres_at(time: float) -> float:
	var now: PackedFloat64Array = moment(time)
	return lerpf(path.at[int(now[0])], path.at[int(now[0]) + 1], now[1])


## Whether it only stands at its goal from now on.
func is_over(time: int) -> bool:
	return time >= end()


func to_dictionary() -> Dictionary:
	return {"path": path.to_dictionary(), "begin": begin, "first_speed": first_speed, "pause": pause, "stops": stops}


static func from_dictionary(net: TaxiNet, rules: OpsRules, values: Dictionary) -> GroundTrip:
	var p_stops: Dictionary[int, float] = {}
	p_stops.assign(values["stops"] as Dictionary)
	return GroundTrip.along(TaxiPath.from_dictionary(net, rules, values["path"] as Dictionary), rules, int(values["begin"]), float(values["first_speed"]),
			float(values["pause"]), p_stops)
