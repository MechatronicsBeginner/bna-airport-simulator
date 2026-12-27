class_name SkipAhead
extends RefCounted
## Skips time until something that the player asked for: the next landing, the next morning, the next problem, or the end of the season.
##
## Short ways go by the tables, with the tower as always. For long ones the QuickTower takes over, and the real tower comes back some minutes
## before the end, so that everybody on the ground and in the air has a real way again when the player looks. Until is_over() nothing may be
## drawn. The work can be cut into pieces, so that the screen can show how far it is. The pieces do not change what comes out.

enum Goal {TIME, LANDING, MORNING, PROBLEM, SEASON}

## The real tower runs so many milliseconds before anybody looks again.
const RUN_IN: int = 25 * SimTime.MINUTE
## A landing is watched from so many seconds before the threshold on.
const BEFORE_LANDING: float = 60.0
## Whoever is this close already when it begins is not the next one: the player has seen it.
const TOO_SOON: float = 75.0
## The longest search for a landing or a problem.
const LONGEST_NIGHT: int = 12 * SimTime.HOUR
const LONGEST_SEARCH: int = SimTime.SEASON
## Milliseconds of game time that go by at once: quickly, and with the real tower.
const QUICK_PIECE: int = 6 * SimTime.HOUR
const PIECE: int = SimTime.MINUTE
const LANDING_PIECE: int = 5 * SimTime.SECOND
## While it looks for a problem, it keeps the state at the beginning of so many pieces, to go back to before the problem came up.
const SEARCH_PIECE: int = SimTime.HOUR

var goal: Goal
## Where it began, and where it wants to get to. For a search the latest moment.
var began: int
var until: int
## Whether what it looked for did happen.
var found: bool = false

var _sim: Sim
var _ops: OpsModule
var _over: bool = false
## How many problems there were when it began. The list is cut at its beginning, so the newest one counts.
var _last_problem: int = -1
var _saved: Array[Dictionary] = []
var _seen: Dictionary[int, bool] = {}


func _init(sim: Sim, ops: OpsModule, p_goal: Goal, time: int = 0) -> void:
	_sim = sim
	_ops = ops
	goal = p_goal
	began = sim.now
	match goal:
		Goal.TIME:
			until = maxi(time, sim.now)
		Goal.LANDING:
			until = sim.now + LONGEST_NIGHT
			for visit: Visit in ops.visits:
				if visit.phase == Visit.Phase.APPROACH and ops.seconds_to_threshold(visit.number, sim.now) <= TOO_SOON:
					_seen[visit.number] = true
		Goal.MORNING:
			until = ops.demand.next_morning(sim.now)
		Goal.PROBLEM:
			until = sim.now + LONGEST_SEARCH
			_last_problem = _newest_problem()
		Goal.SEASON:
			until = SimTime.season_of(sim.now) * SimTime.SEASON
	_change(OpsModule.BY_TABLES if goal == Goal.LANDING or until - sim.now <= 2 * RUN_IN else OpsModule.QUICKLY)


func is_over() -> bool:
	return _over


## How much of the time is behind it, 0 to 1.
func share() -> float:
	return 1.0 if _over else clampf(float(_sim.now - began) / maxi(until - began, 1), 0.0, 1.0)


## Works for about so many milliseconds of real time. Returns whether it is over.
func work(milliseconds: int) -> bool:
	var end: int = Time.get_ticks_msec() + milliseconds
	while not _over and Time.get_ticks_msec() < end:
		_go_on()
	return _over


## Works until it is over.
func finish() -> void:
	while not _over:
		_go_on()


func _go_on() -> void:
	if _ops.pace == OpsModule.QUICKLY:
		if goal == Goal.PROBLEM:
			_search()
			return
		_sim.run_until(mini(_sim.now + QUICK_PIECE, until - RUN_IN))
		if _sim.now >= until - RUN_IN:
			_change(OpsModule.BY_TABLES)
		return
	if goal == Goal.LANDING:
		_sim.run_until(_sim.now + LANDING_PIECE)
		found = _somebody_lands_soon()
	else:
		_sim.run_until(mini(_sim.now + PIECE, until))
		found = goal == Goal.PROBLEM and _newest_problem() > _last_problem
		if goal == Goal.PROBLEM and not found and _sim.now >= until and until < began + LONGEST_SEARCH:
			# with the real tower it did not come up, so the search goes on
			until = began + LONGEST_SEARCH
			_saved.clear()
			if until - _sim.now > 2 * RUN_IN:
				_change(OpsModule.QUICKLY)
	if found or _sim.now >= until:
		_change(OpsModule.WATCHED)
		_over = true


## Goes on quickly until a problem comes up, then back to some time before it, so that the real tower leads up to it.
func _search() -> void:
	_saved.append(_sim.save_state())
	if _saved.size() > 2:
		_saved.pop_front()
	_sim.run_until(mini(_sim.now + SEARCH_PIECE, until - RUN_IN))
	var newest: int = _newest_problem()
	if newest <= _last_problem:
		if _sim.now >= until - RUN_IN:
			_change(OpsModule.BY_TABLES)
		return
	var from: int = newest - RUN_IN
	var back: Dictionary = _saved[0]
	for state: Dictionary in _saved:
		if int(state["now"]) <= from:
			back = state
	_sim.load_state(back)
	_sim.run_until(maxi(from, _sim.now))
	_change(OpsModule.BY_TABLES)
	until = mini(newest + 2 * RUN_IN, began + LONGEST_SEARCH)


func _newest_problem() -> int:
	return -1 if _ops.problems.is_empty() else int(_ops.problems[-1]["time"])


func _somebody_lands_soon() -> bool:
	for visit: Visit in _ops.visits:
		if visit.phase == Visit.Phase.APPROACH and not _seen.has(visit.number) \
				and _ops.seconds_to_threshold(visit.number, _sim.now) <= BEFORE_LANDING:
			return true
	return false


func _change(pace: String) -> void:
	_sim.submit(OpsModule.PACE, {"pace": pace})
	# the flight module hears of it at once
	_sim.run_until(_sim.now)
