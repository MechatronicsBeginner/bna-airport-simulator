# Job: the living airport (version 4)

Holder: claude
Branch: job/living-airport

## Goal

Aircraft of four airlines land, taxi to their gate, are served, get pushed back, taxi out and take off, for hours, without jams and without anybody driving
through anybody. Peter plays it and decides about milestone 3 (business). `docs/blueprint.md` sections 5 to 7 and 13.

## Right now

**Version 4.2** (December 25) repairs a fault of version 4.1: aircraft pushed back from C22 on one of its two sides jumped 67 m, because half of the line into that
stand counted as a way of its own (`tools/ops/build_taxi.py`, `graph`). It also changes `ui/speed_guard.gd`: until 4.1 three slow moments in 40 minutes cost Peter's
laptop a fifth of the resolution for good. Now it takes a longer reason, every camera has its own steps, and a camera gets a step back when the player returns to it.
The report says why a step was taken.

Version 4.1 repaired the four bugs that Peter found in version 4: jet bridges that did not reach the door and crossed each other, a tug that stood in the plane's
way, a plane in a wall at C1 and its wrong gate name. The reason for most of it: planes stood at the doors of the airport's map instead of where they really
stand. All 50 stands are measured anew. See "Stands and jet bridges" in `docs/handoff/knowledge.md`. New bugs from Peter come before everything else.

Now in work, on this branch: **the satellite concourse and its raised bus stop**, from Peter's six pictures. The building, the raised lane with its ramps and the
canopy are made by `tools/terminal/satellite.py` (new). It is not in the game yet: `tools/terminal/make.py` must take it in, and `tools/ground/build_buildings.py`
must leave out the old building. Peter's words: "The area where he busses drop passengers off at the satellite concourse is raised up so you walk in at the
correct height. it's like a ramp with the turning loop being down and the exit also going down".

## Next steps

1. **Claude** finishes the satellite: the new building in the game, ground around it (concrete under C4 and C11, the ditch beside taxiway L, turning loop, lawn),
   doors and signs of the bus stop, bus colours, bus round with the turning loop, riders, the bus stop at Concourse C after Peter's picture. Then a new version.
2. Random days on the present network, towards 1,000 (`tools/ops/many_days.gd`, job `random-days`). They start at zero, because all ways changed.
3. Version 5: saves, skipping ahead, delays, crews from pools, gate chart, other aircraft types.

## Done

- Taxi network, ways, reservations, tower, gates, airlines (`ops/`). 109 random days without a fault on the network of version 4.
- Flight module hands aircraft over at the runway exit and takes them back at the lined-up place.
- Crews choose takeoff power and mass for the runway (`flight/takeoff_plan.gd`), brake late for a far exit, keep a windy approach.
- Game screen: every aircraft drawn from its plan, flight list, weather panel, camera on any aircraft, lamps and sounds.
- Turnaround at 27 gates: vehicles, tug, bridge, doors, hoses and crews, all from the timetable `data/ops/gate_jobs.tsv`.
- Jet bridges steer, roll, warn with lamps and bell, close their hood on the skin; the aircraft's door swings open (`data/bridge_steps.tsv`).
- The push tug is hooked on, lets go, drives home, and only then does the plane move. `tests/test_gates.gd` compares what is drawn with the timetable.
- Every plane has room at its stand and on its whole way out, against buildings, bridges and neighbours (`tests/test_stands.gd`), every bridge against every other
  one (`tests/test_bridges.gd`).
- Liveries for Southwest, American, United, SkyTeam and New Mexico One (`tools/hangar/liveries.py`).
- Every airline gets its share of the flights in turn, and an aircraft with special colours is there only once.
- Aircraft on the ground beyond 600 m are drawn as one simple shape. No blades of grass are planted where none grows.
- Orbit and chase views see the aircraft over roofs and jet bridges at every gate from 12 sides (`tests/test_cameras.gd`).
- Ramp traffic waits for aircraft and keeps the way home of a push tug free (`tests/test_give_way.gd`).

## Decided, do not reopen

- Everything at a gate follows from the visit and the time alone. Nothing is saved, so pause, replay and saves need nothing extra. Crews and vehicles from
  pools, delays and the gate chart come in version 5.
- Service vehicles wait beside their own stand, outside the red line, as they do at a real gate. They do not come over the ramp roads yet.
- B1 and C1 keep a plane that stays all day, T4 stays empty.
- The present 737 stays as it is. Peter builds a better one.
- All flights are 737-800s for now.

## Needed from others

- Nothing.
