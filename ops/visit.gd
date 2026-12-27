class_name Visit
extends RefCounted
## One aircraft at this airport, from the moment it is expected until it has flown off again.

enum Phase {EXPECTED, APPROACH, ROLLOUT, TAXI_IN, PARKED, TAXI_OUT, WAITING, LINE_UP, TAKEOFF}
## What the crew is doing, for the player.
const NAMES: PackedStringArray = ["expected", "on approach", "landing", "taxiing in", "at the gate", "taxiing out", "waiting for the runway",
	"lining up", "taking off"]
const STATE: PackedStringArray = ["number", "airline", "paint", "callsign", "type_id", "gate", "phase", "runway", "since", "next_try", "tries",
	"ready_at", "place", "pause", "distance", "handed_over", "pushed_at", "due_in", "due_out", "is_problem", "services", "critical", "cause",
	"gives_way_to"]

var number: int
var airline: String
var paint: String
var callsign: String
var type_id: String
var gate: String
var phase: Phase = Phase.EXPECTED
## The runway end that it lands on, and later the one that it takes off from.
var runway: String = ""
## Milliseconds: when this phase began, when it may ask again for a way, and when it is ready to leave the gate.
var since: int = 0
var next_try: int = 0
var ready_at: int = 0
## When the timetable wants it at the gate and off again. It leaves later if it came too late for a whole turnaround.
var due_in: int = 0
var due_out: int = 0
var tries: int = 0
## Its place in the line at the runway, 0 at the hold line.
var place: int = 0
## Seconds between push and taxiing.
var pause: float = 0.0
## Metres before the threshold where its approach begins.
var distance: float = 0.0
## How the flight module left it at the runway exit, see Aircraft.handover(). Empty for one that was here when the game began.
var handed_over: Dictionary = {}
## When the tug began to push, milliseconds. While time is skipped also when it will cross the threshold.
var pushed_at: int = 0
## By service of data/ops/services.tsv: when its crew begins, when it is done and when that crew can begin elsewhere, in milliseconds.
var services: Dictionary = {}
## The chain that is done last, on which the time at the gate depends, and why it left late, or "". See Services.
var critical: String = ""
var cause: String = ""
## Whether it has been noted as one that left much too late.
var is_problem: bool = false
## For each stop on its trip, by sample of the path: the callsign of whoever goes first.
var gives_way_to: Dictionary = {}
var trip: GroundTrip:
	set(value):
		trip = value
		changes += 1
## How often something changed that can be seen. A copy with the same number is still good.
var changes: int = 0


func enter(p_phase: Phase, now: int) -> void:
	phase = p_phase
	since = now
	next_try = now
	tries = 0
	changes += 1


func copy() -> Visit:
	var out: Visit = Visit.new()
	for field: String in STATE:
		out.set(field, get(field))
	out.services = services.duplicate(true)
	out.trip = trip
	out.changes = changes
	return out


func is_on_ground() -> bool:
	return phase >= Phase.TAXI_IN and phase <= Phase.LINE_UP


## Whether the tug still pushes, or has not begun yet.
func is_behind_tug(time: float) -> bool:
	return phase == Phase.TAXI_OUT and trip.path.from_stand != "" and time < trip.time_at(trip.path.at[trip.path.pushed])


## What the crew is doing at a moment, for the player.
func doing(time: float) -> String:
	if phase == Phase.TAXI_IN or phase == Phase.TAXI_OUT:
		if time < trip.begin:
			return "about to be pushed back"
		if is_behind_tug(time):
			return "pushing back"
		if phase == Phase.TAXI_OUT and trip.path.from_stand != "" and time < trip.time_at(trip.path.at[trip.path.pushed], true):
			return "starting engines"
		var moment: PackedFloat64Array = trip.moment(time)
		if moment[2] <= 0.0:
			var other: String = gives_way_to.get(int(moment[0]), "")
			return "gives way to %s" % other if other != "" else "gives way"
	return NAMES[phase]
