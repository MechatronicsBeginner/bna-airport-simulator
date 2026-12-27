class_name Services
extends RefCounted
## Shares the crews and vehicles of the ramp among the aircraft at the gates, and works out when each of them can leave.
##
## As soon as an aircraft has stopped, every service gets the first crew that is free from when it is wanted until it is done. So the whole
## turnaround is known at once: the player sees what will be late, and why. The bookings lie in the visits themselves.

const FILE: String = "res://data/ops/services.tsv"
const POOLS: String = "res://data/ops/pools.tsv"
const DOCKED: String = "docked"
const READY: String = "ready"
const LOAD: String = "load"
const UNLOAD: String = "unload"
const PUSH: String = "push"
const PASSENGERS: String = "passengers"
## Why an aircraft left late, besides one of the chains: it came late, or no way over the ground was free.
const ARRIVAL: String = "late arrival"
const WAY: String = "taxiways"
## Less than so many seconds is nobody's fault.
const ON_TIME: float = 60.0
## The places in a booking: begin and end of the work, and when the crew can begin elsewhere. Milliseconds.
const BEGINS: int = 0
const ENDS: int = 1
const FREE: int = 2
## Bookings that ended so many milliseconds before somebody docks matter to nobody any more. Not even when a game begins, and aircraft are there
## that docked up to an hour ago.
const FORGETS: int = 2 * SimTime.HOUR
## A tug that has to wait at its aircraft is booked so many milliseconds longer at a time.
const HOLDS: int = SimTime.MINUTE


class Service:
	extends RefCounted
	var name: String
	var chain: String
	var pool: String
	## Whether its beginning counts back from the moment when the aircraft is ready.
	var is_last: bool
	## Seconds.
	var begins: float
	var takes: float
	var before_ready: float
	var away: float


class Pool:
	extends RefCounted
	var name: String
	var size: int
	var most: int


## In the order in which they are planned.
var all: Dictionary[String, Service] = {}
var pools: Dictionary[String, Pool] = {}

## By pool: number of the aircraft, begin and end of every booking, one after another. The same as in the visits, only faster to search. Whoever
## changes a booking in a visit in another way than _book() empties it, and then it is gathered again.
var _booked: Dictionary[String, PackedInt64Array] = {}


static func load_all(errors: PackedStringArray) -> Services:
	var services: Services = Services.new()
	for row: Dictionary in Tables.load_table(POOLS, [Tables.text("pool"), Tables.text("name"), Tables.whole("size", "", 1, 200),
			Tables.whole("most", "", 1, 200)], errors):
		var pool: Pool = Pool.new()
		pool.name = row["name"]
		pool.size = row["size"]
		pool.most = row["most"]
		services.pools[str(row["pool"])] = pool
	for row: Dictionary in Tables.load_table(FILE, [Tables.text("service"), Tables.text("chain"), Tables.text("pool"), Tables.text("from"),
			Tables.number("begins", "s", -7200.0, 7200.0), Tables.number("takes", "s", 1.0, 7200.0), Tables.number("before_ready", "s", 0.0, 7200.0),
			Tables.number("away", "s", 0.0, 7200.0)], errors):
		var one: Service = Service.new()
		one.name = row["service"]
		one.chain = row["chain"]
		one.pool = row["pool"]
		one.is_last = row["from"] == READY
		one.begins = row["begins"]
		one.takes = row["takes"]
		one.before_ready = row["before_ready"]
		one.away = row["away"]
		if not services.pools.has(one.pool) or one.chain not in GateJobs.CHAINS + [GateJobs.PUSH] or one.is_last != (one.begins < 0.0):
			errors.append("%s: %s does not fit together" % [FILE, one.name])
		services.all[one.name] = one
	for name: String in [UNLOAD, LOAD, PUSH]:
		if not services.all.has(name):
			errors.append("%s: %s is missing" % [FILE, name])
	return services


## Books everything for an aircraft that has just stopped at its gate, and sets when it is ready and which chain decides that.
func plan(visit: Visit, visits: Array[Visit], least: float) -> void:
	visit.services = {}
	if _booked.is_empty():
		_gather(visits)
	_book(visit, least, -GroundPlan.FOREVER)


## Books again what has not begun, after the number of crews has changed or a tug came home late. Those who are wanted first choose first.
func plan_again(visits: Array[Visit], now: int, times: Dictionary[String, AircraftTimes], only: String = "") -> void:
	var waiting: Array[Visit] = visits.filter(func(visit: Visit) -> bool: return visit.phase == Visit.Phase.PARKED)
	waiting.sort_custom(func(one: Visit, other: Visit) -> bool: return one.due_out * 1000 + one.number % 1000 < other.due_out * 1000 + other.number % 1000)
	for visit: Visit in waiting:
		for name: String in visit.services.keys():
			if int(visit.services[name][BEGINS]) > now and (only == "" or name == only):
				visit.services.erase(name)
	_gather(visits)
	for visit: Visit in waiting:
		var ready: int = visit.ready_at
		_book(visit, times[visit.type_id].gate_time_least, now)
		if visit.ready_at != ready:
			visit.next_try = mini(visit.next_try, maxi(visit.ready_at, now))
		visit.changes += 1


func _book(visit: Visit, least: float, now: int) -> void:
	var pace: float = GateJobs.pace_of(visit.number)
	var boarded: int = visit.since + _ms(least)
	var ready: int = maxi(visit.due_out, boarded)
	visit.critical = PASSENGERS
	var latest: int = boarded
	for name: String in all:
		var service: Service = all[name]
		if not visit.services.has(name):
			var wanted: int = maxi((ready if service.is_last else visit.since) + _ms(service.begins * pace), now)
			if name == LOAD:
				wanted = maxi(wanted, int(visit.services[UNLOAD][ENDS]))
			var takes: int = _ms(service.takes * pace)
			var begins: int = _first_free(service.pool, wanted, takes + _ms(service.away), maxi(now, visit.since))
			visit.services[name] = [begins, begins + takes, begins + takes + _ms(service.away)]
			_booked[service.pool].append_array([visit.number, begins, begins + takes + _ms(service.away)])
		# in one piece from its beginning, so that rounding makes nobody a millisecond late
		var done: int = int(visit.services[name][BEGINS]) + _ms((service.takes + service.before_ready) * pace)
		ready = maxi(ready, done)
		if done > latest and (not service.is_last or done > maxi(visit.due_out, latest)):
			latest = done
			visit.critical = service.chain
	visit.ready_at = ready


## Notes the bookings of everybody.
func _gather(visits: Array[Visit]) -> void:
	for pool: String in pools:
		_booked[pool] = PackedInt64Array()
	for visit: Visit in visits:
		for name: String in visit.services:
			var booking: Array = visit.services[name]
			_booked[all[name].pool].append_array([visit.number, int(booking[BEGINS]), int(booking[FREE])])


## To be called when the visits have become others, as in a loaded game.
func forget() -> void:
	_booked.clear()


## The first moment from `wanted` on when a crew has so much time in one piece. Bookings that are long over are dropped on the way.
func _first_free(pool: String, wanted: int, long: int, now: int) -> int:
	var size: int = pools[pool].size
	var begins: PackedInt64Array = []
	var ends: PackedInt64Array = []
	var row: PackedInt64Array = _booked[pool]
	var old: int = 0
	for at: int in range(2, row.size(), 3):
		if row[at] > wanted:
			begins.append(row[at - 1])
			ends.append(row[at])
		elif row[at] < now - FORGETS:
			old += 1
	if old * 6 > row.size():
		var kept: PackedInt64Array = []
		for at: int in range(0, row.size(), 3):
			if row[at + 2] >= now - FORGETS:
				kept.append_array(row.slice(at, at + 3))
		_booked[pool] = kept
	if begins.size() < size:
		return wanted
	var moments: PackedInt64Array = ends.duplicate()
	moments.append(wanted)
	moments.sort()
	for moment: int in moments:
		if _most_at_once(begins, ends, moment, moment + long) < size:
			return moment
	return moments[-1]


static func _most_at_once(begins: PackedInt64Array, ends: PackedInt64Array, from: int, until: int) -> int:
	var most: int = 0
	for index: int in range(-1, begins.size()):
		# only a beginning, or the moment itself, can be the busiest
		var moment: int = from if index < 0 else begins[index]
		if moment < from or moment >= until:
			continue
		var count: int = 0
		for other: int in begins.size():
			if begins[other] <= moment and ends[other] > moment:
				count += 1
		most = maxi(most, count)
	return most


## How many crews of a pool are at work or on the way at a moment. More than there are only while the player has just sent some home.
func busy(pool: String, visits: Array[Visit], now: int) -> int:
	var count: int = 0
	for visit: Visit in visits:
		for name: String in visit.services:
			if all[name].pool == pool and int(visit.services[name][BEGINS]) <= now and int(visit.services[name][FREE]) > now:
				count += 1
	return count


## The tug is busy until some time after the push. Returns whether somebody else had counted on it before that.
func note_push(visit: Visit, visits: Array[Visit]) -> bool:
	return _keep_tug(visit, visits, visit.pushed_at + _ms(all[PUSH].away))


## Whoever may not leave yet although it is ready keeps its tug. Returns whether somebody else had counted on that one.
func hold_tug(visit: Visit, visits: Array[Visit], now: int) -> bool:
	var away: int = _ms(all[PUSH].away)
	if not visit.services.has(PUSH) or int(visit.services[PUSH][FREE]) >= now + away:
		return false
	return _keep_tug(visit, visits, now + away + HOLDS)


func _keep_tug(visit: Visit, visits: Array[Visit], free: int) -> bool:
	if not visit.services.has(PUSH):
		return false
	if _booked.is_empty():
		_gather(visits)
	var pool: String = all[PUSH].pool
	var booked: Array = visit.services[PUSH]
	var before: int = booked[FREE]
	booked[FREE] = maxi(free, int(booked[ENDS]))
	var begins: PackedInt64Array = []
	var ends: PackedInt64Array = []
	var row: PackedInt64Array = _booked[pool]
	for at: int in range(0, row.size(), 3):
		if row[at] == visit.number and row[at + 2] == before:
			row[at + 2] = booked[FREE]
		if row[at + 2] > before:
			begins.append(row[at + 1])
			ends.append(row[at + 2])
	_booked[pool] = row
	return booked[FREE] > before and begins.size() > pools[pool].size and _most_at_once(begins, ends, before, booked[FREE]) > pools[pool].size


## An aircraft is gone. If its tug is not back yet, that one counts as free from now on, also in a game that is loaded later.
func note_gone(visit: Visit, now: int) -> void:
	for name: String in visit.services:
		if int(visit.services[name][FREE]) > now:
			_booked.clear()


## Seconds that each cause has cost an aircraft that leaves its gate now, or would: how late it came, the slowest chain, and the way out.
func delays(visit: Visit, leaves: int, least: float) -> Dictionary[String, float]:
	var on_time: int = maxi(visit.due_out, visit.since + _ms(least))
	return {ARRIVAL: (on_time - visit.due_out) / 1000.0, visit.critical: (visit.ready_at - on_time) / 1000.0,
		WAY: maxf((leaves - maxi(visit.ready_at, on_time)) / 1000.0, 0.0)}


## The cause that cost the most, or "" when it leaves nearly on time.
func cause(visit: Visit, leaves: int, least: float) -> String:
	if leaves - visit.due_out < _ms(ON_TIME):
		return ""
	var worst: String = ARRIVAL
	var costs: Dictionary[String, float] = delays(visit, leaves, least)
	for name: String in costs:
		if costs[name] > costs[worst]:
			worst = name
	return worst


static func _ms(seconds: float) -> int:
	return SimTime.from_seconds(seconds)
