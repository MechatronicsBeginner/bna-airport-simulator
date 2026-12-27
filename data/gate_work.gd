class_name GateWork
extends RefCounted
## What goes on around one aircraft at its gate, and when. The simulation works it out, and the views draw bridges, doors, vehicles, hoses
## and people from it. Times are seconds of game time.

const NEVER: float = INF

var gate: String
## The aircraft's number in the simulation.
var number: int
## When each service begins and ends: passengers, bags, fuel, catering and push. Every aircraft gets all of them.
var chains: Dictionary[String, Vector2] = {}
## When each job of data/ops/gate_jobs.tsv begins and ends that can be seen here. A vehicle without a way to this gate does its work unseen.
var jobs: Dictionary[String, Vector2] = {}
## When the tug begins to push, and when its bar is off again. NEVER while nobody knows.
var pushed: float = NEVER
var let_go: float = NEVER
## The nose wheel: east, north and the heading in which it rolls forward. Now, where the push begins, and where the tug lets go of it.
var nose: Vector3
var nose_at_start: Vector3
var nose_at_end: Vector3
## For what drives beside the aircraft.
var ground: GroundMap


## How far something is that needs `takes` seconds to come and as long to go: 0 away, 1 at its place.
func share(job: String, now: float, takes: float) -> float:
	if not jobs.has(job):
		return 0.0
	var time: Vector2 = jobs[job]
	return clampf(minf(now - time.x, time.y + takes - now) / takes, 0.0, 1.0)


func is_on(job: String, now: float) -> bool:
	return jobs.has(job) and now >= jobs[job].x and now < jobs[job].y
