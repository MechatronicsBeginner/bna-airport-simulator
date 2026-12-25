# Job: the living airport (version 4)

Holder: claude
Branch: job/living-airport

## Goal

Aircraft of four airlines land, taxi to their gate, are served, get pushed back, taxi out and take off, for hours, without jams and without anybody driving
through anybody. Peter plays it and decides about milestone 3 (business). `docs/blueprint.md` sections 5 to 7 and 13.

## Right now

Version 4 is in Peter's Drive folder since December 24. Peter played it and sent four bugs, and **these come first**:

1. "the walkway isn't actually touching the plane door, nor does the plane door open, and when it moves, the wheels don't turn or spin so it just drags to it's
   spot, and the lights on top don't illuminate spinning yellow nor does the alarm ring sound when they move into position either. and these two are actually
   clipping each other" (B7 and B8)
2. "tug gets clipped by plane after moving it, and it also isn't hooking into the landing gear either."
3. "this gate appears positioned wrong" (the plane at C1, whose tail stood in the wall)
4. The same plane has no flight and stood beside the paint of D1.

All four are repaired on this branch. The reason for 1, 3 and 4 was the same: planes stood at the doors of the airport's map instead of where they really stand.
All 50 stands are measured anew, and bridges, taxi lines, pushback, vehicles, crews, paint and wear are built again from them. See "Stands and jet bridges" in
`docs/handoff/knowledge.md`. The quick tests pass. What is left of this step: pictures of the game from Peter's views, then a build named "Version 4.1".

## Next steps

1. **Claude** looks at pictures, builds "Version 4.1" (`tools/deliver/build.sh`), checks the packed game and sends it to Peter.
2. **Claude** rebuilds the area around the satellite from Peter's six pictures: ground, raised lane for the buses with ramps, platform, canopy, building, walkways to
   C4 and C11, bus colours, bus round with the turning loop, the bus stop at Concourse C.
3. Random days on the present network, towards 1,000 (`tools/ops/many_days.gd`, job `random-days`). They start at zero, because all ways changed.
4. Version 5: saves, skipping ahead, delays, crews from pools, gate chart, other aircraft types.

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
- Ramp traffic waits for aircraft (`tests/test_give_way.gd`).

## Decided, do not reopen

- Everything at a gate follows from the visit and the time alone. Nothing is saved, so pause, replay and saves need nothing extra. Crews and vehicles from
  pools, delays and the gate chart come in version 5.
- Service vehicles wait beside their own stand, outside the red line, as they do at a real gate. They do not come over the ramp roads yet.
- B1 and C1 keep a plane that stays all day, T4 stays empty.
- The present 737 stays as it is. Peter builds a better one.
- All flights are 737-800s for now.

## Needed from others

- Nothing.
