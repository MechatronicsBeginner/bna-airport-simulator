class_name GiveWay
extends RefCounted
## Lets the vehicles on the ramp wait for aircraft, as every driver there has to. Their rounds are a timetable on which they never meet.
##
## The way of an aircraft is known to its end, with times. So it reserves every place of a round that its body comes over, from when until
## when. A vehicle goes onto reserved places only if its end leaves them before the aircraft comes, or if the aircraft has gone by the time
## it gets there. Otherwise it stops where nothing is reserved under its whole length.
##
## Whoever has waited is late, makes up for it by driving a little faster, and until then also looks out for the other vehicles. This is the
## only part of the scenery that depends on what was before, so it remembers how late everybody was: a look back at the last minutes shows
## the same again.

## An aircraft from above: body, inner wing with engines, outer wing, tail. Metres ahead of the nose wheel from and to, and half the width.
const PARTS: Array[Vector3] = [Vector3(-35.3, 4.2, 2.0), Vector3(-21.5, -10.2, 6.5), Vector3(-21.5, -13.5, 17.9), Vector3(-35.3, -28.8, 7.2)]
## The middle of all that, as metres ahead of the nose wheel, and how far from there the parts reach.
const MIDDLE: float = -15.5
const REACH: float = 21.5
## Metres from the middle line of a vehicle to an aircraft: half its width and more than a metre. The places of an aircraft are some metres
## apart, so to the front and to the back it is half of that more.
const ROOM: float = 2.6
const ROOM_ALONG: float = 4.6
## Side of the squares in which places are looked up. Not less than REACH and ROOM_ALONG together.
const SQUARE: float = 27.0
## Metres between two places of a round, how far a driver looks ahead, and how far one would go back to make room.
const STEP: float = 2.0
const AHEAD: float = 70.0
const BACK: float = 30.0
## Where an aircraft follows the lane, more than AHEAD is reserved in one piece. Then a driver looks on to where it ends, but not farther than this.
## Somebody who drove in and found the far end shut could neither go on nor get out in time.
const FARTHEST: float = 300.0
## Seconds that a vehicle keeps free after an aircraft has gone and before it comes.
const AFTER: float = 1.0
const BEFORE: float = 2.5
## Somebody who waits does not stand where another aircraft comes within so many seconds after the one that it waits for.
const NEXT_ONE: float = 240.0
## Metres from the front axle to the front of a vehicle, and what it leaves free before a reserved place or another vehicle.
const FRONT: float = 2.6
const GAP: float = 2.0
const GAP_VEHICLE: float = 1.6
## Metres a second squared: how it plans to brake, how hard it can, and how it gains speed again. Metres a second when it backs up.
const BRAKES: float = 1.4
const BRAKES_HARD: float = 4.0
const GAINS: float = 0.8
const BACKS_UP: float = 1.3
## How much faster than planned somebody drives who is late. With 0.2, delays from one crossing to the next added up to 8 minutes on a busy ramp. With less than SOON seconds left to make up for it gets slower again.
const HURRIES: float = 0.3
const SOON: float = 2.0
## Seconds between two looks. How many steps ahead other vehicles matter.
const EVERY: float = 0.25
const STEPS: int = 14
## Two vehicles that wait for each other would do so for ever, so one of them drives on for so many seconds without a look at the other.
const GOES_ON: float = 8.0
## Half the width of a lane. The points of a vehicle are this many metres apart, and those farther away than NEAR do not matter.
const LANE: float = 2.3
const POINTS: float = 2.5
const NEAR: float = 32.0
## Seconds that are remembered, and the longest time between two pictures that counts as going on.
const KEPT: int = 600
const LONGEST: float = 5.0
## How many places of an aircraft's way are gone through in a second to reserve the ground under it, so that no picture has to do it all.
const RESERVES: float = 2500.0


## The way of one aircraft over the ground: its nose wheel and the heading of its body at places a few metres apart, and the seconds of game
## time when it gets there and when it goes on from there. A push tug that drives home has one too, with its own outline.
class Way:
	extends RefCounted
	var number: int
	var parts: Array[Vector3] = PARTS
	var middle: float = MIDDLE
	var east: PackedFloat64Array = []
	var north: PackedFloat64Array = []
	var heading: PackedFloat64Array = []
	var comes: PackedFloat64Array = []
	var goes: PackedFloat64Array = []


## A round as its drivers see it: places at even distances, and who has reserved them.
class Lane:
	extends RefCounted
	var round: RampTrafficView.Round
	var step: float
	var spots: PackedVector3Array = []
	## The places that an aircraft with its middle in a square may come over.
	var near: Dictionary[Vector2i, PackedInt32Array] = {}
	## For every reserved place the number of the aircraft, from when and until when, one after another.
	var reserved: Dictionary[int, PackedFloat64Array] = {}
	var places_of: Dictionary[int, PackedInt32Array] = {}
	## What the way that is gone through now has reserved so far.
	var _found: Dictionary[int, Vector2] = {}

	func _init(p_round: RampTrafficView.Round) -> void:
		round = p_round
		var count: int = roundi(round.long / STEP)
		step = round.long / count
		for index: int in count:
			var spot: Vector3 = round.spot(index * step)
			spots.append(spot)
			var square: Vector2i = square_of(spot.x, -spot.z)
			for east: int in range(-1, 2):
				for north: int in range(-1, 2):
					var key: Vector2i = square + Vector2i(east, north)
					var list: PackedInt32Array = near.get(key, PackedInt32Array())
					list.append(index)
					near[key] = list

	## Goes through a way from one of its places to before another one. After the last one everything that it comes over is reserved, and what
	## the same aircraft had reserved before is free again.
	func reserve(way: Way, first: int, end: int) -> void:
		var last: int = way.east.size() - 1
		for index: int in range(first, mini(end, last + 1)):
			var nose: Vector3 = Vector3(way.east[index], way.north[index], way.heading[index])
			var middle: Vector3 = Vector3(nose.x + way.middle * sin(nose.z), 0.0, -nose.y - way.middle * cos(nose.z))
			var square: Vector2i = square_of(middle.x, -middle.z)
			if not near.has(square):
				continue
			var from: float = way.comes[maxi(index - 1, 0)]
			var until: float = way.goes[mini(index + 1, last)]
			for place: int in near[square]:
				var spot: Vector3 = spots[place]
				if absf(spot.x - middle.x) < SQUARE and absf(spot.z - middle.z) < SQUARE \
						and GiveWay.covers(nose, spot, ROOM, ROOM_ALONG, way.parts):
					var known: Vector2 = _found.get(place, Vector2(from, until))
					_found[place] = Vector2(minf(known.x, from), maxf(known.y, until))
		if end <= last:
			return
		forget(way.number)
		var places: PackedInt32Array = []
		for place: int in _found:
			var row: PackedFloat64Array = reserved.get(place, PackedFloat64Array())
			row.append_array([way.number, _found[place].x, _found[place].y])
			reserved[place] = row
			places.append(place)
		places_of[way.number] = places
		_found = {}

	func forget(number: int) -> void:
		for place: int in places_of.get(number, PackedInt32Array()):
			var row: PackedFloat64Array = reserved[place]
			var kept: PackedFloat64Array = []
			for at: int in range(0, row.size(), 3):
				if int(row[at]) != number:
					kept.append_array(row.slice(at, at + 3))
			if kept.is_empty():
				reserved.erase(place)
			else:
				reserved[place] = kept
		places_of.erase(number)

	static func square_of(east: float, north: float) -> Vector2i:
		return Vector2i(floori(east / SQUARE), floori(north / SQUARE))


class Driver:
	extends RefCounted
	var mover: RampTrafficView.Mover
	var lane: Lane
	## Metres from its front axle to its end.
	var long: float = 0.0
	## How late it is in seconds, and how fast its time goes by.
	var late: float = 0.0
	var pace: float = 1.0
	## Metres that it may go. Less than nothing when it has to go back.
	var free: float = INF
	var looked: float = 0.0
	## How many metres ahead it sees, and from where it looked last. Who backs up still knows what made it go back. Without that it would
	## come forward again as soon as that is out of sight, and dither until the aircraft is there.
	var sees: float = AHEAD
	var looked_from: float = 0.0
	## Whether it stops for an aircraft, and who stands right in front of it.
	var for_aircraft: bool = false
	var behind: Driver = null
	var goes_on_until: float = -INF
	var past: PackedFloat32Array = []

	func needs_nothing() -> bool:
		return late == 0.0 and pace == 1.0 and free == INF


## What a driver sees in the places before and under the vehicle, from the back to the front.
class Sight:
	extends RefCounted
	var metres: PackedFloat64Array = []
	var from: PackedFloat64Array = []
	var until: PackedFloat64Array = []


var _drivers: Array[Driver] = []
var _lanes: Array[Lane] = []
var _ways: Dictionary[int, Way] = {}
## Ways that still have to be gone through, each for one lane, and how far the first one is.
var _to_reserve: Array[Array] = []
var _gone_through: int = 0
## Other vehicles in the way: the push tugs on their way home.
var _others: PackedVector3Array = []
var _latest: float = -INF


func _init(movers: Array[RampTrafficView.Mover]) -> void:
	var lanes: Dictionary[RampTrafficView.Round, Lane] = {}
	for mover: RampTrafficView.Mover in movers:
		if not lanes.has(mover.round):
			lanes[mover.round] = Lane.new(mover.round)
			_lanes.append(lanes[mover.round])
		var driver: Driver = Driver.new()
		driver.mover = mover
		driver.lane = lanes[mover.round]
		driver.past.resize(KEPT)
		for length: float in mover.lengths:
			driver.long += length
		driver.long -= FRONT
		_drivers.append(driver)


## Tells the drivers which ways aircraft go. A way that has changed must be another object.
func see(ways: Array[Way], others: PackedVector3Array) -> void:
	_others = others
	var numbers: Dictionary[int, bool] = {}
	for way: Way in ways:
		numbers[way.number] = true
		if _ways.get(way.number) != way:
			_ways[way.number] = way
			for lane: Lane in _lanes:
				_to_reserve.append([lane, way])
	for number: int in _ways.keys():
		if not numbers.has(number):
			_ways.erase(number)
			for lane: Lane in _lanes:
				lane.forget(number)


## Forgets everybody, after the game has gone to another moment. Going back alone would look like a replay, in which nobody decides anything.
func begin_again() -> void:
	see([], PackedVector3Array())
	_latest = -INF


## Goes on to `now`, in seconds of game time, and sets how late every vehicle is.
func go_to(now: float) -> void:
	if now < _latest:
		for driver: Driver in _drivers:
			driver.mover.late = _late_at(driver, now)
		return
	var passed: float = now - _latest
	_reserve(ceili(minf(passed, LONGEST) * RESERVES))
	for index: int in _drivers.size():
		var driver: Driver = _drivers[index]
		if passed > LONGEST:
			_begin_again(driver, now + EVERY * (float(index) / _drivers.size() - 1.0))
		elif passed > 0.0:
			if now - driver.looked >= EVERY:
				driver.looked = maxf(driver.looked + EVERY, now - EVERY)
				_look(driver, now)
			if not driver.needs_nothing():
				_drive(driver, now, passed)
		driver.mover.late = driver.late
		driver.past[posmod(int(now), KEPT)] = driver.late
	_latest = now


## Goes on through the ways that wait for it, over so many places.
func _reserve(places: int) -> void:
	while places > 0 and not _to_reserve.is_empty():
		var lane: Lane = _to_reserve[0][0]
		var way: Way = _to_reserve[0][1]
		var end: int = _gone_through + places
		lane.reserve(way, _gone_through, end)
		places -= mini(end, way.east.size()) - _gone_through
		_gone_through = end
		if end >= way.east.size():
			_gone_through = 0
			_to_reserve.pop_front()
			if _ways.get(way.number) != way:
				lane.forget(way.number)


static func _begin_again(driver: Driver, looked: float) -> void:
	driver.late = 0.0
	driver.pace = 1.0
	driver.free = INF
	driver.behind = null
	driver.for_aircraft = false
	driver.looked = looked
	driver.sees = AHEAD
	driver.past.fill(0.0)


## How late somebody was. Every second keeps the value at its end.
func _late_at(driver: Driver, now: float) -> float:
	if _latest - now > KEPT - 3.0:
		return 0.0
	var second: int = int(now)
	return lerpf(driver.past[posmod(second - 1, KEPT)], driver.past[posmod(second, KEPT)], now - second)


func _drive(driver: Driver, now: float, passed: float) -> void:
	var round: RampTrafficView.Round = driver.lane.round
	var clock: float = driver.mover.start + now - passed - driver.late
	var here: float = round.come_at(clock)
	var speed: float = maxf(_between(round, here, round.come_at(clock + 0.5)) / 0.5, 0.2)
	var wanted: float = 1.0 + HURRIES * minf(driver.late / SOON, 1.0)
	if is_finite(driver.free):
		var allowed: float = sqrt(2.0 * BRAKES * absf(driver.free))
		wanted = minf(wanted, allowed / speed) if driver.free >= 0.0 else -minf(allowed, BACKS_UP) / speed
	var slower: float = BRAKES_HARD if driver.pace > 0.0 else GAINS
	driver.pace = clampf(wanted, driver.pace - slower * passed / speed, driver.pace + GAINS * passed / speed)
	driver.late = maxf(driver.late + (1.0 - driver.pace) * passed, 0.0)
	if driver.late < 0.01 and absf(driver.pace - 1.0) < 0.01 and driver.free == INF:
		driver.late = 0.0
		driver.pace = 1.0
	driver.free -= _between(round, here, round.come_at(driver.mover.start + now - driver.late))


## Metres from one place of a round to another one close by, ahead or behind.
static func _between(round: RampTrafficView.Round, here: float, there: float) -> float:
	return fposmod(there - here + 100.0, round.long) - 100.0


func _look(driver: Driver, now: float) -> void:
	var round: RampTrafficView.Round = driver.lane.round
	var clock: float = driver.mover.start + now - driver.late
	var axle: float = round.come_at(clock)
	var front: float = axle + FRONT
	driver.sees = clampf(driver.sees - _between(round, driver.looked_from, axle), AHEAD, AHEAD + BACK)
	driver.looked_from = axle
	var sight: Sight = _reserved_near(driver, axle, now)
	var vehicles: Array[Array] = _vehicles_near(driver, round.spot(front)) if now > driver.goes_on_until else ([] as Array[Array])
	driver.free = INF
	driver.for_aircraft = false
	driver.behind = null
	if sight.metres.is_empty() and vehicles.is_empty():
		return
	var speed: float = driver.pace * _between(round, axle, round.come_at(clock + 0.5)) / 0.5
	# going on: where would it meet an aircraft, and when first?
	var stop: float = INF
	var meets: float = INF
	var waits_until: float = now
	var lost: float = (1.0 - minf(driver.pace, 1.0)) ** 2 * speed / maxf(driver.pace, 0.1) / (2.0 * GAINS) if driver.pace > 0.1 else 4.0
	for index: int in sight.metres.size():
		var place: float = sight.metres[index]
		if place < axle - driver.long:
			continue
		var comes: float = 0.0 if place <= front else _seconds_to(round, clock, place - FRONT) / (1.0 + HURRIES)
		var leaves: float = _seconds_to(round, clock, place + driver.long) + lost
		if now + comes - AFTER < sight.until[index] and now + leaves + BEFORE > sight.from[index]:
			meets = minf(meets, maxf(sight.from[index], now + comes))
			waits_until = maxf(waits_until, sight.until[index])
			if place > front:
				stop = minf(stop, place - GAP)
	driver.for_aircraft = is_finite(meets)
	# other vehicles in the way
	var follows: float = INF
	for step: int in STEPS:
		var other: int = _first_on(vehicles, round.spot(front + step * STEP))
		if other >= 0:
			follows = maxf(step * STEP - GAP_VEHICLE, 0.0)
			var ahead_of: Driver = vehicles[other][1]
			if ahead_of == null or absf(ahead_of.pace) < 0.1:
				stop = minf(stop, front + follows)
				driver.behind = ahead_of
			break
	if is_finite(stop):
		driver.free = _way_to_rest(driver, sight, axle, stop, speed, now, meets, waits_until + NEXT_ONE)
	driver.free = minf(driver.free, follows)
	if _waits_for_itself(driver):
		driver.goes_on_until = now + GOES_ON


## Metres to a place where it may stand, if it should not come farther than `stop`: with nothing reserved under its whole length.
func _way_to_rest(driver: Driver, sight: Sight, axle: float, stop: float, speed: float, now: float, meets: float, until: float) -> float:
	var front: float = axle + FRONT
	for index: int in range(sight.metres.size() - 1, -1, -1):
		var place: float = sight.metres[index]
		if place < stop + GAP - 0.01 and place > stop - FRONT - driver.long - 1.0 and sight.from[index] < until:
			stop = place - GAP
	var brakes: float = speed * absf(speed) / (2.0 * BRAKES_HARD)
	if stop - front > brakes - 1.0:
		return maxf(stop - front, 0.0)
	# too late for that. What if it stops at once?
	var comes: float = INF
	for index: int in sight.metres.size():
		if sight.metres[index] > axle - driver.long + brakes - 1.0 and sight.metres[index] < front + brakes + 1.0:
			comes = minf(comes, sight.from[index])
	if comes == INF:
		return maxf(brakes, 0.0)
	if front - stop < BACK and now + (front - stop) / BACKS_UP + BEFORE < comes:
		return stop - front
	return INF if meets > comes else maxf(brakes, 0.0)


## Whether the one in front of it stands behind somebody who stands behind this very vehicle.
func _waits_for_itself(driver: Driver) -> bool:
	var other: Driver = driver.behind
	for _turn: int in _drivers.size():
		if other == null or other == driver:
			break
		other = other.behind
	return other != null and other == driver


## The seconds until the front axle comes to a place, by the timetable.
static func _seconds_to(round: RampTrafficView.Round, clock: float, metres: float) -> float:
	var seconds: float = fposmod(round.second_at(metres) - clock, round.time)
	return seconds if seconds < round.time - LONGEST else 0.0


static func _reserved_near(driver: Driver, axle: float, now: float) -> Sight:
	var lane: Lane = driver.lane
	var sight: Sight = Sight.new()
	if lane.reserved.is_empty():
		return sight
	var count: int = lane.spots.size()
	var index: int = floori((axle - driver.long - BACK) / lane.step) - 1
	var enough: int = ceili((axle + driver.sees) / lane.step)
	var farthest: int = mini(ceili((axle + FARTHEST) / lane.step), index + count - 1)
	# free ground on which the whole vehicle fits
	var room: int = ceili((driver.long + FRONT + 2.0 * GAP) / lane.step)
	while index < enough:
		index += 1
		var place: int = posmod(index, count)
		if lane.reserved.has(place):
			var row: PackedFloat64Array = lane.reserved[place]
			for at: int in range(0, row.size(), 3):
				if row[at + 2] > now:
					enough = mini(maxi(enough, index + room), farthest)
					sight.metres.append(index * lane.step)
					sight.from.append(row[at + 1])
					sight.until.append(row[at + 2])
	return sight


## Whether an aircraft with its nose wheel at a place, given as east, north and heading, is less than `room` metres beside a spot and less
## than `along` metres before or behind it. Something else that moves gives its own `parts`.
static func covers(nose: Vector3, spot: Vector3, room: float, along: float, parts: Array[Vector3] = PARTS) -> bool:
	var east: float = spot.x - nose.x
	var north: float = -spot.z - nose.y
	var ahead: float = east * sin(nose.z) + north * cos(nose.z)
	var aside: float = absf(east * cos(nose.z) - north * sin(nose.z))
	for part: Vector3 in parts:
		if ahead > part.x - along and ahead < part.y + along and aside < part.z + room:
			return true
	return false


## Points along the other vehicles within reach, each with its driver. While everybody is on time nobody can be in the way.
func _vehicles_near(driver: Driver, here: Vector3) -> Array[Array]:
	var out: Array[Array] = []
	for spot: Vector3 in _others:
		if spot.distance_squared_to(here) < NEAR * NEAR:
			out.append([PackedVector3Array([spot]), null])
	for other: Driver in _drivers:
		if other == driver or driver.late <= 0.0 and other.late <= 0.0:
			continue
		if other.mover.drawings[0].position.distance_to(here) > NEAR + other.long:
			continue
		var points: PackedVector3Array = []
		for part: int in other.mover.drawings.size():
			var place: Transform3D = other.mover.drawings[part].transform
			var reach: float = other.mover.lengths[part] / 2.0 - 1.0
			var count: int = maxi(ceili(2.0 * reach / POINTS), 1)
			for index: int in count + 1:
				points.append(place * Vector3(0.0, 0.0, lerpf(-reach, reach, float(index) / count)))
		out.append([points, other])
	return out


## Which of these vehicles stands on a place of the lane, or -1.
static func _first_on(vehicles: Array[Array], spot: Vector3) -> int:
	for index: int in vehicles.size():
		for point: Vector3 in vehicles[index][0] as PackedVector3Array:
			if Vector2(point.x - spot.x, point.z - spot.z).length_squared() < LANE * LANE:
				return index
	return -1
