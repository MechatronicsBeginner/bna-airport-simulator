class_name Demand
extends RefCounted
## How many flights want to come at which time of the day, and how long the last ones stay.

const FILE: String = "res://data/ops/hourly_demand.tsv"
const HOURS: int = 24
## Shares of the morning must add up to this, in percent.
const WHOLE: float = 100.0

## Day and night the same number of flights an hour, for tests that keep the airport full. 0 in the game: the table counts.
var steady: float = 0.0

var _arrivals: PackedFloat64Array = []
var _overnight: PackedFloat64Array = []
var _morning: PackedFloat64Array = []


static func load_table(errors: PackedStringArray) -> Demand:
	var demand: Demand = Demand.new()
	var columns: Array[Tables.Column] = [Tables.whole("hour", "", 0, HOURS - 1), Tables.number("arrivals", "1/h", 0.0, 120.0),
		Tables.number("overnight", "%", 0.0, WHOLE), Tables.number("morning", "%", 0.0, WHOLE)]
	var whole: float = 0.0
	var busiest: float = 0.0
	for row: Dictionary in Tables.load_table(FILE, columns, errors):
		if int(row["hour"]) != demand._arrivals.size():
			errors.append("%s: hour %d is out of order" % [FILE, row["hour"]])
		demand._arrivals.append(float(row["arrivals"]))
		demand._overnight.append(float(row["overnight"]) / WHOLE)
		demand._morning.append(float(row["morning"]) / WHOLE)
		whole += float(row["morning"])
		busiest = maxf(busiest, float(row["arrivals"]))
	if demand._arrivals.size() != HOURS or not is_equal_approx(whole, WHOLE) or busiest <= 0.0:
		errors.append("%s: needs %d hours, some flights, and morning shares that add up to 100" % [FILE, HOURS])
	return demand


## Flights an hour at a moment of the game.
func arrivals_at(time: int) -> float:
	return steady if steady > 0.0 else _arrivals[SimTime.time_of_day(time) / SimTime.HOUR]


## When the next flight comes if the last one came at `time` and `share` of the usual gap passes in between: 1 is the usual gap.
func next_after(time: int, share: float) -> int:
	while true:
		var rate: float = arrivals_at(time)
		var hour_ends: int = (time / SimTime.HOUR + 1) * SimTime.HOUR
		var left: float = rate * (hour_ends - time) / SimTime.HOUR
		if share <= left:
			return time + int(share / rate * SimTime.HOUR)
		share -= left
		time = hour_ends
	return time


func stays_overnight(time: int, chance: RandomNumberGenerator) -> bool:
	return steady <= 0.0 and chance.randf() < _overnight[SimTime.time_of_day(time) / SimTime.HOUR]


## Whether the aircraft that stayed the night are still leaving at a moment, or have not begun to.
func is_before_the_push_ends(time: int) -> bool:
	if steady > 0.0:
		return false
	for hour: int in range(SimTime.time_of_day(time) / SimTime.HOUR + 1, HOURS):
		if _morning[hour] > 0.0:
			return true
	return false


## When an aircraft leaves that stays the night: in the first morning after `time`, spread over its hours as the table says.
func morning_after(time: int, chance: RandomNumberGenerator) -> int:
	var left: float = chance.randf()
	var within: float = chance.randf()
	var hour: int = 0
	while hour < HOURS - 1 and left >= _morning[hour]:
		left -= _morning[hour]
		hour += 1
	var leaves: int = time / SimTime.DAY * SimTime.DAY + int((hour + within) * SimTime.HOUR)
	return leaves if leaves > time else leaves + SimTime.DAY


## The next beginning of a day's work: when the first aircraft leave that stayed the night.
func next_morning(time: int) -> int:
	var first: int = 0
	while _morning[first] <= 0.0:
		first += 1
	var morning: int = time / SimTime.DAY * SimTime.DAY + first * SimTime.HOUR
	return morning if morning > time else morning + SimTime.DAY
