class_name GateJobs
extends RefCounted
## What has to be done around an aircraft at its gate, and when. Every aircraft gets all of it, wherever it stands: crews and vehicles come from
## the whole ramp. Which of the vehicles have room to be drawn at a gate is no question for the timetable, see Turnaround.

const FILE: String = "res://data/ops/gate_jobs.tsv"
## The services that run side by side between docking and push.
const CHAINS: Array[String] = ["passengers", "bags", "fuel", "catering"]
const PUSH: String = "push"
const NONE: String = "-"
## Crews are up to this share slower or faster than the table.
const VARIES: float = 0.1
## The golden section spreads flight numbers that follow each other evenly.
const SPREAD: float = 0.618034

## Seconds from docking on, or below 0 back from the moment when the aircraft is ready.
var times: Dictionary[String, Vector2] = {}
## The vehicle that does each job, or NONE, and the chain that it belongs to, or NONE.
var needs: Dictionary[String, String] = {}
var chain_of: Dictionary[String, String] = {}

var _services: Services


static func load_jobs(errors: PackedStringArray) -> GateJobs:
	var jobs: GateJobs = GateJobs.new()
	jobs._services = Services.load_all(errors)
	var columns: Array[Tables.Column] = [
		Tables.text("job"), Tables.number("begins", "s", -3600.0, 3600.0), Tables.number("ends", "s", -3600.0, 3600.0), Tables.text("chain"),
		Tables.text("needs"), Tables.text("what"),
	]
	for row: Dictionary in Tables.load_table(FILE, columns, errors):
		var job: String = row["job"]
		jobs.times[job] = Vector2(float(row["begins"]), float(row["ends"]))
		jobs.needs[job] = row["needs"]
		jobs.chain_of[job] = row["chain"]
		if row["chain"] not in CHAINS + [PUSH, NONE]:
			errors.append("%s: %s belongs to an unknown chain, %s" % [FILE, job, row["chain"]])
	for chain: String in CHAINS + [PUSH]:
		if not jobs.chain_of.values().has(chain):
			errors.append("%s: nobody does anything for %s" % [FILE, chain])
	return jobs


## The crews at an aircraft are this much slower than the table, or faster below 1.
static func pace_of(number: int) -> float:
	return 1.0 + VARIES * (2.0 * fposmod(number * SPREAD, 1.0) - 1.0)


## When every job at an aircraft begins and ends, in seconds of game time. Whoever has to wait for a crew begins later.
func for_visit(visit: Visit) -> Dictionary[String, Vector2]:
	var pace: float = pace_of(visit.number)
	# once it is pushed, nobody knows any more when it stopped here, and everything that counted from then is over
	var docked: float = visit.since / float(SimTime.SECOND) if visit.phase == Visit.Phase.PARKED else -INF
	var ready: float = visit.ready_at / float(SimTime.SECOND)
	# by chain: the seconds that its first and its last service begin later than the table says
	var first: Dictionary[String, float] = {}
	var last: Dictionary[String, float] = {}
	for name: String in visit.services:
		var service: Services.Service = _services.all[name]
		var begins: float = float(visit.services[name][Services.BEGINS]) / SimTime.SECOND
		if service.is_last:
			last[service.chain] = begins - ready - service.begins * pace
		elif is_finite(docked):
			first[service.chain] = begins - docked - service.begins * pace
	var out: Dictionary[String, Vector2] = {}
	for job: String in times:
		var time: Vector2 = times[job] * pace
		var chain: String = chain_of[job]
		out[job] = Vector2(time.x + (docked + first.get(chain, 0.0) if time.x >= 0.0 else ready + last.get(chain, 0.0)),
				time.y + (docked + first.get(chain, 0.0) if time.y > 0.0 else ready + last.get(chain, 0.0)))
	return out


## When each chain begins and ends: from its first job to its last one.
func chains(jobs: Dictionary[String, Vector2]) -> Dictionary[String, Vector2]:
	var out: Dictionary[String, Vector2] = {}
	for job: String in jobs:
		var chain: String = chain_of[job]
		if chain == NONE:
			continue
		var time: Vector2 = out.get(chain, Vector2(INF, -INF))
		out[chain] = Vector2(minf(time.x, jobs[job].x), maxf(time.y, jobs[job].y))
	return out
