# Job: the satellite concourse and its bus stops (parked)

Holder: nobody
Branch: job/satellite-parked

## Goal

The satellite (gates C4 to C11) and the two bus stops look like Peter's six pictures of December 25, 2026, and buses carry passengers over the raised road. Peter's words:
"The area where he busses drop passengers off at the satellite concourse is raised up so you walk in at the correct height. it's like a ramp with the turning loop being
down and the exit also going down", and about picture 3: "yes that close up is at concourse C in the main termina".

## Right now

Parked at Peter's wish on December 25, because Version 5 comes first. The branch is Version 4.2 (`21c75fb`) and five commits. The last version that Peter has does not hold
them. On December 27 all quick tests ran on this state: **100 of 101 pass, one fails** (see step 1). Three pictures of the game were drawn (from the air, the stop, the
platform) and look close to Peter's pictures.

In the branch: the building with its light and the raised road (`tools/terminal/satellite.py`), ground, markings, grass and roofs around it, the airport's own bus
(`tools/workshop/models/cobus.py`), the bus route with the turning loop, new places for stops, doors and signs, 124 passengers, 1,021 vehicles, 358 people. All measures are in
`docs/bna-measurements.md`: "Satellite concourse", "Bus stop at Concourse C", "The bus".

## Next steps

1. Bring the branch up to `main`, then repair the failing test, `test_riders`, "they get in and out at a stop": the last passenger at the satellite steps into the bus 2.6 s
   before it leaves, while its doors already close. `LAST_IN` in `tools/people/place_riders.py` counts to the start of the walk, not to the step through the door. Repair it
   there and make the riders again, do not touch the test.
2. **Claude** (needs the workshop) corrects the satellite: buses and people on the raised road throw no soft shade, because `GroundShade` only falls on drawings in its
   `GROUND_LAYER` and `terminal.glb` is not in it. Nobody was seen on the platform in the one moment that was drawn: look at others. The roof's stains are too strong.
   Still missing: parked cars at s 258 to 275, fence at y 23, drain line at y -81.
3. **Claude** rebuilds the bus stop at Concourse C after its measures. Nothing of it is changed yet. Planned: seven bays of 4.6 m a side, window and door bays in turn with
   the used door in the middle bay; a new piece for the upper wall and the higher roof; the tower shorter (x 11.3 to 23.8, with a hole for the escalators, which pass 3.7 m
   there); no columns, no yellow kerb, no lettering outside; a pale yellow wall along the middle of the hall. One opening of 2.0 m instead of two moves the door places in
   `tools/people/place_riders.py` (`OPENING`, 1.34 to about 0.5) and the leaves in `doors()` of `place_stations.py`.
4. **Claude** looks at the game from the angles of Peter's pictures 3, 5 and 6, then runs all tests. A new version only after Peter has asked for it.

## Done

- Everything listed under "Right now". `plan_traffic.py` finds no two buses in each other's way.

## Decided, do not reopen

- C8 and C9 have flights. The other gates of the satellite stay empty, and C4 has to: the bus passes 1.7 m inside the space of a plane there.
- Peter's pictures are copyrighted. Measure in them, never commit them or use them as textures. They lie in the project's files under `reference/satellite-bus/`.
- The ground's work folder is not in the repository. To make it again: `build_surfaces.py FOLDER . outline`, then `photo map`, `clean_land.py`, `mesh`, `markings`, never
  `grade`. Then `build_grass.py` and the import.

## Scripts for measuring and comparing

`docs/parked/satellite/`, quick work, as it was used. They expect to lie in `/tmp/work/v4/sat` and the repository in `/home/user/wt/living`. Delete the folder before a merge.

- `where.py`, `cams.json`: cameras of the bus pictures and where a point in them lies. `bundle.py` worked them out.
- `cam_b5.py`, `cam_b5_60.json`, `cam_b5_400.json`, `station4.py`, `last_measures.py`: the two cameras of picture 3 and every point that was read for the bus stop.
- `flat.py`, `ramp.py`, `fit.py`, `fit4.py`, `cam8.npy`, `hallshift2.py`: the camera of the aerial picture, and boxes drawn into it.
- `draft.py`, `peek_kit.py`, `beside.py`: a workshop model in seconds, seen from the cameras `A` and `B` of the bus pictures. `beside.py` needs two cut-outs: `p6_bus03.png` is
  picture 6 from (1047, 598) to (2020, 1243), twice as large, `bus_b.png` picture 3 from (945, 520) to (1778, 1144), 1.8 times as large. `gridcrop.py` cuts with pixel lines.
- `try_sat.py`, `peek.py`: only the satellite's building. `eyes.py`, `shot.sh`, `when.py`: pictures of the game at the satellite, and where each bus is at a second.

## Needed from others

- Peter: is the bus route right? Up the north-west ramp, stops, down the south-east ramp, round the turning loop, back over the platform's outer lane, down the north-west
  ramp. It is read from the words above.
