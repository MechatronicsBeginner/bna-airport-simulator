class_name SimTime
extends RefCounted
## Time as whole milliseconds since midnight of day 1. Integers never drift or round.

const SECOND: int = 1000
const MINUTE: int = 60 * SECOND
const HOUR: int = 60 * MINUTE
const DAY: int = 24 * HOUR
const SEASON_DAYS: int = 91
const SEASON: int = SEASON_DAYS * DAY


## Milliseconds for a clock time. The first day is day 1.
static func at(day: int, hour: int = 0, minute: int = 0, second: int = 0) -> int:
	return (day - 1) * DAY + hour * HOUR + minute * MINUTE + second * SECOND


static func from_seconds(seconds: float) -> int:
	return roundi(seconds * 1000.0)


static func to_seconds(time: int) -> float:
	return time / 1000.0


static func day_of(time: int) -> int:
	return time / DAY + 1


static func season_of(time: int) -> int:
	return time / SEASON + 1


## Milliseconds since the last midnight.
static func time_of_day(time: int) -> int:
	return time % DAY


## "Day 3, 14:05:09", for logs and tests. Screens format their own times.
static func text(time: int) -> String:
	var s: int = time_of_day(time) / SECOND
	return "Day %d, %02d:%02d:%02d" % [day_of(time), s / 3600, s / 60 % 60, s % 60]
