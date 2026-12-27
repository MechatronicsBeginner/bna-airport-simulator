class_name FlightWords
extends RefCounted
## What a flight does, where and until when, in the words of the flight list and the strip.

const PLACES: PackedStringArray = ["first", "second", "third", "fourth", "fifth", "sixth"]


## `state` is how the aircraft is drawn right now, null for one that is not here yet. `time` is in milliseconds of game time.
static func doing(visit: Visit, state: AircraftState, time: float) -> String:
	match visit.phase:
		Visit.Phase.APPROACH:
			if state != null and state.phase == Pilot.PHASE_NAMES[Pilot.Phase.GO_AROUND]:
				return "goes around"
			return "on approach to %s" % visit.runway
		Visit.Phase.ROLLOUT:
			return "landing on %s" % visit.runway
		Visit.Phase.WAITING:
			return "%s in line for %s" % [PLACES[mini(visit.place, PLACES.size() - 1)], visit.runway]
		Visit.Phase.LINE_UP:
			return "lining up on %s" % visit.runway
		Visit.Phase.TAKEOFF:
			return "taking off from %s" % visit.runway
		Visit.Phase.TAXI_OUT:
			var words: String = visit.doing(time)
			return "taxiing to %s" % visit.runway if words == Visit.NAMES[Visit.Phase.TAXI_OUT] else words
	return visit.doing(time)


## How long until the next thing happens to it. `to_go` is the way to the threshold in metres.
static func until(visit: Visit, state: AircraftState, to_go: float, time: float) -> String:
	match visit.phase:
		Visit.Phase.EXPECTED:
			var wait: float = (visit.next_try - time) / 1000.0
			return "in %s" % span(wait) if wait > 60.0 else "soon"
		Visit.Phase.APPROACH:
			if state == null or to_go <= 0.0:
				return ""
			return "lands in %s" % span(to_go / maxf(Vector2(state.velocity_east, state.velocity_north).length(), 1.0))
		Visit.Phase.TAXI_IN:
			return "there in %s" % span((visit.trip.end() - time) / 1000.0)
		Visit.Phase.PARKED:
			return "leaves in %s" % span((visit.ready_at - time) / 1000.0) if visit.ready_at > time else "ready to leave"
	return ""


## Seconds as a crew would say them: "1:20 min" while it is short, whole minutes later.
static func span(seconds: float) -> String:
	var whole: int = maxi(roundi(seconds), 0)
	if whole >= SimTime.HOUR / SimTime.SECOND:
		return "%d h %02d min" % [whole / 3600, whole / 60 % 60]
	return "%d:%02d min" % [whole / 60, whole % 60] if whole < 300 else "%d min" % roundi(whole / 60.0)


## Clock time in hours and minutes, never seconds or milliseconds.
static func clock(time_ms: float) -> String:
	var minutes: int = maxi(int(floor(time_ms / SimTime.MINUTE)), 0)
	return "%02d:%02d" % [(minutes / 60) % 24, minutes % 60]


## Day and clock time in hours and minutes.
static func day_clock(time_ms: float) -> String:
	return "Day %d, %s" % [SimTime.day_of(maxi(int(floor(time_ms)), 0)), clock(time_ms)]


## One plain sentence explaining the result of Services.cause().
static func delay_sentence(cause: String) -> String:
	match cause:
		"":
			return "On time."
		Services.ARRIVAL:
			return "Late because it arrived behind schedule."
		Services.WAY:
			return "Late waiting for a free taxiway."
		GateJobs.PUSH:
			return "Late waiting for a push tug."
		"passengers":
			return "Late because boarding takes the longest."
		"bags":
			return "Late waiting for bag crews."
		"fuel":
			return "Late waiting for a fuel truck."
		"catering":
			return "Late waiting for a catering truck."
	return "Late because of %s." % cause
