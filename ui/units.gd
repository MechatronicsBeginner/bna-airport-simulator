class_name Units
extends RefCounted
## What the screens show: knots, feet and pounds. Inside the game everything is metric.

const KNOT: float = 1852.0 / 3600.0
const FOOT: float = 0.3048
const NAUTICAL_MILE: float = 1852.0
const POUND: float = 0.45359237


static func knots(speed: float) -> int:
	return roundi(speed / KNOT)


static func feet(metres: float) -> int:
	return roundi(metres / FOOT)


static func feet_per_minute(speed: float) -> int:
	return roundi(speed / FOOT * 60.0)


## 12500 becomes "12,500".
static func grouped(number: int) -> String:
	var digits: String = str(absi(number))
	var out: String = ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return ("−" if number < 0 else "") + digits + out


## A compass direction as pilots say it: three digits, and 360 for north.
static func compass(radians: float) -> String:
	var degrees: int = roundi(rad_to_deg(fposmod(radians, TAU)))
	return "%03d°" % (360 if degrees % 360 == 0 else degrees)
