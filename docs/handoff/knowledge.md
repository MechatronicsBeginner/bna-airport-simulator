# What one has to know that the code does not say

For every AI that works here. Facts only, with a date where they can change. Correct a line when it turns out wrong, do not add a second one.
Last full pass: December 25, 2026. Storage, delivery and gates checked on December 27, 2026.

## What Peter wants

- A living BNA to run, with real physics, good aircraft views and an airport that works. It starts small and grows. No pay-to-speed-up design.
- Peter tests by playing and judges by eye. The finished gate (B4) is the standard for how good things must look. The early low-detail look was
  not acceptable.
- They play on a laptop with the trackpad: everything must work without a mouse.
- Order of work: traffic and the flight cycle first (version 4), then gate chart, crews, delays, skipping and saves (version 5).
- The 737 model: do not spend time on it. Peter is making a very detailed 737-800 and 900ER to import.
- Frame cap: 55 a second stays, because the screen shows 165 and 55 divides it evenly.
- Spend nothing on models. Free sources are fine if their licence allows it, and their credit goes into README.md.
- Peter can be told plainly that something is wrong or guessed. Say which is which.

Wishes for later, not in work unless a job says so:

- The sky looks odd and needs repair.
- Rain and night operations. The wet surface still looks strange.
- The whole area around the satellite is wrong. Peter sent six pictures on December 24 and said how it works: "The area where he busses drop
  passengers off at the satellite concourse is raised up so you walk in at the correct height. it's like a ramp with the turning loop being down and
  the exit also going down". **Parked on purpose until Peter has approved Stop Gate 2** (`docs/SPRINT_QUEUE.md`): the unfinished building, raised lane, buses and
  measures lie on `job/satellite-parked`, with a job card. One test, `test_riders`, fails there. Do not merge that branch and do not start on it.
- Peter's trip may bring photos and video of the airport.

Weak points nobody has fixed: Donelson Pike's old route, missing localizers for 20R, 20L and 13, no roads beyond 3 km, free and gear cameras that pass
through jet bridges and vehicles, no concrete under C11 and the right half of C4, blurred cars and tree shadows on parking lots under the northern
approach, no catering truck at C26, no rear bag train and no fuel truck at D9 (no way in).

## Where things run

- **Peter's laptop**: Windows, NVIDIA RTX 3500 Ada with 12 GB, i7-13800H, 32 GB, 2560x1600 at a fixed 165 Hz. The game draws here for real.
- **Claude's cloud workspace**: Linux without a graphics chip. Pictures take 15 to 40 seconds each and cannot show faults of the NVIDIA chip.
- **GitHub**: quick tests after every push, about 2 minutes, after changed pictures up to 10.
- **GitHub is the only truth** for code, specifications and the state of jobs. `docs/cloud-storage-audit.md` lists every place and what it holds.
- Not on GitHub, only in Claude's project files: map and laser scan sources, work data for the ground, old versions. So tools under
  `tools/ground`, `tools/map`, `tools/workshop`, `tools/terminal`, `tools/people` and `tools/hangar` cannot run on the laptop.
- **Peter plays from Git** since December 25: `bna-play` in PowerShell fetches and starts `C:\BNA\game`. No builds and no uploads, unless Peter asks for a milestone archive.
- Google Drive (`Airport Simulator/`) is a vault: `01_Sources/`, `02_Reference/`, `03_CAD_737/` (Peter's 737 and `737_import_spec.md`), `04_Milestone_Builds/`
  (versions 1 to 4.2). Archives go into the last one, never into the root. Do not search Drive while coding.
- A packed version's start file skips unpacking when a version of the same name is there, so every build needs a new name.
- Project threads of Claude start outside the repository, where the reminder does not fire: first `git fetch --all --prune`, then `handoff.gd -- start`.

## Traps in the engine

- Every table in `data/aircraft/` is read as an aircraft type. Put other tables elsewhere.
- The numbers Godot stores for each copy in a MultiMesh have only 16 bits.
- With edge smoothing (MSAA), values handed from corner to pixel run far out of range on very thin triangles. Clamp them in the shader, or a glow appears.
- Never move single corners of a mesh to one common point in a shader. Lines across the limit become beams over the whole picture.
- Broken pixels (not a number) become white balls through the glow. `view/effects/clean_picture.gd` repairs them before the glow. They come from shading
  walls and wet ground, not from reflections.
- The game clock counts milliseconds. Views count seconds. Mixing them once made all traffic 1,000 times too fast, and still pictures did not show it.
  `tests/play_motion.gd` does.
- Everything that moves as scenery follows from the game time alone, so pause, replay and slow motion work. Keep it so.
- Things that move get a new place in every picture. Leaving pictures out for far vehicles saved 0.15 ms and made them jerk.
- WebP import throws away the colour where alpha is 0.
- Two faces a few millimetres apart flicker or vanish from far away. Split the shape instead.
- A trackpad scroll arrives as wheel events in small fractions, about 165 a second. A pinch arrives as wheel with Ctrl in whole steps, so smooth it.
- A misspelt argument can make Godot open its project manager instead of the game, without an error.

## Physics and flights

- The 737-800 meets every pass mark in section 4 of the blueprint. Damper values, engine mounts and exhaust temperatures are estimates.
- Crews fly 3.5 kt faster than the book. That number was tuned to the measured average.
- Do not use OpenAP's `opt` column: it is the most common value, not the average.
- Runways are not straight slopes. Wheels and pictures read the same heights from `data/airport/runway_heights.tsv`.
- Coordinates: metres east and north of 36.1244753, -86.6781806. Height 0 is 599 ft.

## Taxiing, tower and gates (version 4, `ops/`)

- `TaxiRails` holds the shape of every line for every surrounding it occurs in (about 2,100 pieces). A path is put together from them in 0.4 ms instead of 3.9.
  `OpsModule.warm_up()` works all of them out ahead, in about a second. Samples are 1 to 9 m apart, so never count metres in samples: use `TaxiPath.place_at()`.
- What is kept in stores (`_paths`, `_ways`, pieces) may never change the game, or a loaded game goes on differently. So limits on work count tries, not time.
- `TaxiNet` finds ways, `TaxiPath` turns them into a path with speeds, `GroundTrip` adds times and waits, `GroundPlan` says who holds which block
  when, `TaxiPlanner` plans a whole trip at once, so nobody can meet head on.
- The flight module flies approach, landing and takeoff by full physics. It hands an aircraft over at the runway exit and gets it back when it is lined up.
- South flow uses 20R and 20L, north flow 2L and 2R, all for landings and takeoffs. No flights on 2C and 13/31.
- **27 gates have flights** (`data/ops/airlines.tsv`), out of 50 measured stands. 46 stands have a way out with a tug to every runway end. The other four are B1, C1, C2
  and C3: the tug could not turn an aircraft round there. At B1 and C1 a plane stands all day (`data/airport/parked.tsv`). The 19 stands with a way out but without
  flights are free for later. T2 and T3 exclude each other, T4 has no bridge in Peter's picture of 2023, so no plane stands at T4. Older texts said 25 or 31
  gates and no way out of C20, D11 and T6. That was the network before all stands were measured anew. `tests/test_stands.gd` checks it now.
- Taxiways are one-way (`data/ops/one_ways.tsv`, headings for the south flow, the north flow is the opposite). Going against counts three times as long,
  lanes between gates twice. Without that rule, aircraft waited up to 45 minutes.
- After a change to the network, these rules, or which gates have flights, rebuild in this order: `tools/ops/build_taxi.py`, `tools/ops/save_routes.gd`,
  `tools/ops/save_sweeps.gd`, `tools/ground/build_buildings.py`, `tools/ground/build_surfaces.py ... markings`, `tools/vehicles/place_vehicles.py ... ramp`,
  `tools/people/place_people.py`. The steps from `build_buildings.py` on need Claude's ground work folder, so they are **Claude's**. When a stand itself moves,
  `tools/ground/place_stands.py` comes first, `tools/ground/build_roofs.py` and `tools/vehicles/plan_traffic.py` before `place_vehicles.py`, and
  `tools/ground/build_wear.py` and `tools/terminal/make.py` at the end.
- `data/airport/taxi_sweeps.json` holds every place of the nose wheel near the gates. `tools/ops/sweeps.py` turns it into the ground that wings and tails pass
  over. Everything that a tool puts on the ramp is checked against it, and `place_vehicles.py` prints `PROBLEM` for walls, masts and parked aircraft there. The
  random days only test aircraft against each other: they did not see that aircraft pushed back from B3 went through the fence of the building site.
- Times in `data/ops/rules.tsv` are measured in the real physics with `tools/ops/measure_flights.gd`. Measure again after a change in `flight/`.
- `tests/ops_days.gd` runs whole days with paper aircraft: `-- days=20 seed=1`. Pass: no touches, no jumps, 0 squeezed.
- `tools/ground/build_buildings.py` gives every gate with flights a bridge place at the door and one to wait. It reads `airlines.tsv` and `parked.tsv`, so run
  it again when an airline gets other gates.
- Aim: 20 to 24 arrivals an hour, 45 to 60 minutes at the gate. All flights are 737-800s for now.
- Orbit and chase views rise until nose, middle and tail are seen over roofs and jet bridges, and orbit picks an open side (`view/cameras/open_sight.gd`).
  They read `assets/buildings/roofs.png`, which `tools/ground/build_roofs.py` measures in the finished models. Run it again after every change of a building.
- Skipping: `ops/skip_ahead.gd` is what a screen uses. It changes the pace of `OpsModule` by the command `ops.pace`: "watched" (full physics),
  "by tables" (real tower, flights from `data/flight_tables/`) and "quick" (`ops/quick_tower.gd`, a few events for each visit). It never draws in
  between: in the quick pace visits have no trip, so a snapshot cannot be shown. The last 25 minutes always go by tables.
- After a change in `flight/` or `data/aircraft/` rerun `tools/flight/make_tables.gd`, and after one of the tower, the ways or the demand
  `tools/ops/measure_tower.gd`. Then compare with `tests/skip_days.gd` (12 days, half an hour on four cores; `watched=tables` in two minutes).
- Crews (`ops/services.gd`, `data/ops/pools.tsv`, `data/ops/services.tsv`): everything is booked at the moment when an aircraft docks, so its delay is known at once.
  Bookings lie in `Visit.services`; the store in `Services` only makes them faster to search. A tug stays booked while its aircraft waits for a free taxiway.
  Whoever is at work finishes when the player sends crews home. The sizes in the table are for 22 arrivals an hour: with 12 fuel trucks nobody waits, with 4 it takes an hour.
- `Sim.save_state()` gives a deep copy. When what a module saves changes, raise `Sim.SAVE_VERSION`, add a step to `core/save_upgrades.gd` and keep a save
  of the last version in `tests/saves/`. No version of the game with saves is out yet, so version 2 may still grow until Stop Gate 2.
- `ops/gate_jobs.gd` is the timetable of all work at a gate and covers every gate. `gate_offers.tsv` only says which vehicles have a way there to be
  drawn: 16 gates show no fuel truck, 13 no catering truck, although the work is done. `GateWork.chains` has all services, `GateWork.jobs` only what is drawn.
- Flights follow the hours of `data/ops/hourly_demand.tsv` (its numbers are estimates). Tests that need a full airport call `ops.keep_steady()` before
  `sim.start()`. The game begins at 6:00, a simulation without `run_until()` before `start()` at midnight, when nothing happens.
- `Visit.due_out` is the timetable, `ready_at` the moment when it can really leave, `ops/log_book.gd` counts landings, takeoffs, pushes and delays by hour.
- Everything at a gate follows from the visit and the time (`ops/turnaround.gd`, `data/ops/gate_jobs.tsv`), so replays and saves need nothing extra.
  `tools/vehicles/flight_gates.py` lays the ways of vehicles and tug, `tools/people/flight_crews.py` those of the crews around them. People carry their
  shift in `assets/people/shifts.tsv`: rest near the wall, way in, a round that repeats, way out.
- Ramp traffic is the only scenery with a memory (`world/vehicles/give_way.gd`). Each aircraft reserves the places of the rounds that it will sweep, with
  times. A vehicle stops where nothing is reserved under its whole length. Rules that only looked some seconds ahead did not work: vehicles stopped
  beside a pushed aircraft, exactly where its wing passes a minute later.
- `taxi.json` comes from `tools/ops/build_taxi.py`, `taxi_routes.json` from `tools/ops/save_routes.gd`.

- In `taxi.json` the numbers of ways inside `stands` count from 1, because a negative number means that the way is driven backwards.
- The line into a stand must stay one way. Its first metres lie on the taxilane, so one of its corners can fall on a node there. In version 4.1 the line of C22 was
  cut in two that way: half of it counted as a push of its own, and the aircraft jumped 67 m when the tug began. `tests/test_taxi.gd` now follows every push to
  its stand. One-hour runs do not find such a thing, because only one side of one gate was wrong. Whole random days do.
- A driver must see to the end of a reserved stretch before driving in (`FARTHEST` in `give_way.gd`). Seeing only 70 m, baggage tugs got shut in between two aircraft: 2 of 12
  hours went wrong in version 4.2. Known rest: with seed 10 a bus is brushed for one second at (587, 566). The quick test runs seed 7 only.
- Vehicles that wait for aircraft (`give_way.gd`) must not forget what made them back up. When they did, they came forward again as soon as it was out of
  sight, and dithered until the aircraft was there.

## Stands and jet bridges

- `gates.tsv` holds the doors in the wall, as the airport's map shows them. **They are not where planes stand.** Until version 4 every plane stood 9.7 m in front of
  its door at a right angle, and that was wrong at all gates. Real planes stand 10 to 35 m out, up to 48 m to the side of their door, at other headings.
- `data/airport/measured_stands.tsv` holds the measured stands: nose, heading, aircraft door and the joint of the bridge at the wall. `tools/ground/place_stands.py`
  makes `assets/buildings/stands.tsv` from it. Where each number comes from stands in `docs/bna-measurements.md`.
- `stands.tsv` keeps an old convention: its point lies 9.7 m ahead of the nose. The nose wheel is 13.9 m behind that point.
- One geometry of the bridge for everybody: `tools/ground/bridge_way.py` for the tools, `world/buildings/bridge_way.gd` for the game. The way starts at the place
  where the bridge waits, turns, and comes to the door straight over the last 1.5 m. Seconds of each step in `data/bridge_steps.tsv`.
- The place of the aircraft's door comes from the model: `tools/hangar/measure_doors.gd -- b738` writes `data/aircraft_doors/b738.tsv`. Run it again for a new model.
  The door is cut out of the painted skin by the shader, so a new model needs a node `body` with the painted material and the door's outline in `_openings`.
- `AircraftType.stand` puts an aircraft on its three legs on uneven ground. Everybody who parks an aircraft uses it.
- To look at one gate alone: `tools/look/studio.tscn what=gate gate=C14 at=SECONDS` (0 waits, 62 docked with the door open).
- The vehicle road behind the tails (`ramp` in `data/airport/ramp_roads.tsv`) follows the tails and has no paint. A bag train needs it at least 42 m behind the
  nose beside the right wing. The round `ring` must stay under 4,000 m, or it takes 900 s instead of 720 and finds no free start.
- Tests: `test_bridges.gd` (bridge against bridge, hood on the skin, wheels, lamps, bell), `test_stands.gd` (every plane, parked ones too, against buildings, bridges,
  neighbours and rounds, standing and on its way out; airlines against `data/airport/concourses.tsv`), `test_gates.gd` (compares what is drawn with the
  timetable). `tests/ground_shapes.gd` gives the outlines. Version 4 went out with crossing bridges, a tug frozen in front of its plane and a plane in a
  wall, because nothing compared those.
- `GateView` draws a gate anew only when something moves there. `Spot.is_on_way` says so. A vehicle that pauses between two legs is still on its way.

## Airlines and gates

From the [airport's page](https://flynashville.com/flights/airline-information), read in December 2026:

- B: Delta, United. C: Southwest, American. D: Southwest.
- Satellite C: Southwest (C8, C9), Allegiant, Avelo, Contour, JetBlue, Porter, Sun Country, Aer Lingus.
- T: American, United, Alaska, Air Canada, British Airways, Frontier, Icelandair, Volaris, WestJet, Aer Lingus.
- A is closed for rebuilding, due to reopen in 2028. Southwest flies about 54% of departures.
- Peter checked: Southwest uses the regular C gates and also C8 and C9 at the satellite.
- `data/airport/concourses.tsv` holds this list for the test. Which gate inside a concourse belongs to whom is a guess.

## What a picture costs

- Drawing orders cost the processor, triangles and pixels the graphics chip. `ui/picture_run.gd` prints both for every picture (`detail=2` counts as on the
  laptop's screen). Peter watches the processor's temperature, so count again after adding many things.
- An aircraft has 77 parts and about 190 orders. On the ground, slow and with its flaps in, it is drawn as one shape with 6 orders beyond 600 m
  (`AircraftView.be_far`, `FlightsView.look_from`). `tools/hangar/far.gd` makes that shape from the model: run it again after every change of the model.
- `assets/ground/grass.png` says for every 8 m by 8 m whether any grass grows there. `tools/ground/build_grass.py` makes it from `ground.png` and
  `road_map.png`: run it again when one of them changes.
- People who stand still are not looked at until their next move (`Row.quiet_until` in `world/people/crew_view.gd`).
- The tower's longest thought takes 3.2 to 3.5 ms (seed 20017, whole day, December 27; it was 25 ms). It looks four times a second and thinks one way through each
  time. Measure with `nice -n -20`: the slowest of 576,000 steps is otherwise often another program that got in between (up to 6 ms in one run).

## Liveries of the 737-800

- `tools/hangar/liveries.py` holds one class per livery, `tools/hangar/paint.py` draws it below the doors, windows, joints and dirt that all share.
  Inside `tools/hangar`: `/tmp/venv/bin/python paint.py OUT_FOLDER southwest`. Then `tools/hangar/import_liveries.py .` in the repository, then Godot's import.
- Which airline wears what, and how often, stands in `data/ops/airlines.tsv`; the colours of small unpainted parts in `data/liveries/b738.tsv`.
- Words read right on both sides. The right engine is a mirrored copy, so `b738.py` swaps the halves of its picture.
- Guessed: the right side of every livery (the photos show one side), Southwest's number N8642E (the photo shows a MAX 8), New Mexico One's winglets.
- Not made yet: American's World Cup and 100 years liveries. Independence One and Imua One are 737 MAX 8s and wait for that aircraft.

## Made from measurements, and guessed

- `docs/bna-measurements.md` holds what was measured for the terminal, curbs, concourses and gate numbers.
- The season is winter, because the aerial photo was taken on December 3, 2021: straw-coloured grass and bare trees.
- Windsocks: nine, from the FAA chart. The aerial photo clearly shows those at 2L, 20L, 2C and 20C north. 20R stands on a bare pad in the photo that is
  probably its place. In calm air the hoop leans a little, which is a small fault in the droop formula of `wind_cone.gdshader`.
- Guessed, so say so if asked: tunnel ceilings and lamps, sign words, hidden sides of the hotel and halls, the ramp side at T1 to T6, Concourse D's glass
  front, the inside of the Concourse A building site, colours of the buses, company names on vehicles, gate lead-in lines, about half of the parked cars.
- Peter's photos of the airport may belong to others. Measure from them, never use them as pictures in the game.

## Order of the tools after a change at the gates (Claude)

`plan_traffic.py`, `place_vehicles.py`, `place_stations.py`, `place_people.py`, `place_riders.py`, `build_wear.py`, then the markings. The stations and riders only when
the bus stops change. `tools/workshop/shade.py` needs the `.glb` files of all models, not only of the changed one.
- A game that goes to another moment (skip, load) must tell everything that remembers the last one: `Game._restart_view()`. `GiveWay` takes a step back in time for a replay, in
  which no driver decides anything, so it needs `begin_again()`. `tests/play_screens.gd` plays the real game through its buttons and checks this; run it after changes in `ui/`.
- Skipped days know no delays beyond about 9 minutes unless a crew is too small: the waits are averages of twentieths. So "Next problem" finds what the crews cause, and with
  the crews of a new game it finds nothing in a whole season.
- **A game that Peter saw can be played again.** Its seed is the clock time in seconds at which it was started (`Game._start_simulation()`). From the time of a screenshot, the game's
  clock and a callsign with its gate, trying the seeds of 20 minutes finds the game in about three minutes. It goes the same way as long as nobody gave a command before.
- `TaxiPlanner` finds many ways that cost the same, because waiting costs the same everywhere. Which of them it takes is decided by one comparison in `_cheapest()`: with `<=` it
  waits at the last place before the others, with `<` at the first one after the runway, a mile away. The tests for touches see no difference, only `tests/test_ops.gd` does.
