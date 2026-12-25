# Blueprint

This is the working copy of the Blueprint tab in the [master plan](https://claude.ai/artifact/D4bSp8hcmao2ac7FdGpcvr). Only Opus changes it.

The first tab decides what the game is. This tab decides how it is built. An agent reads sections 1 to 3, the sections its job card names, and nothing else. Short reading keeps jobs cheap.

## 1. Rules nobody breaks

1. **The simulation runs without graphics.** `core`, `flight`, `ops` and `biz` never use anything from `world`, `view` or `ui`. A full day must run with no window open.
2. **Every player action is a command.** A command is a small record with a type, a time and plain data. Screens, automated players and tests all send the same commands.
3. **Same save, same commands, same result.** Randomness comes from named, seeded streams. Events at the same moment run in order of priority, then id.
4. **Numbers live in tables under `data/`, not in code.** A loader checks types, units and ranges at start.
5. **Metres, seconds, kilograms, newtons and radians inside.** Feet, knots, °F and formatted dollars appear only on screen.
6. **Simulation state uses plain `float` numbers.** Godot’s `Vector3` holds 32-bit numbers, so it is for drawing only.
7. **Only Opus changes a contract** between modules, or adds a new dependency.

## 2. How the parts fit together

```
ui     -- commands -->  [ biz -> ops -> flight -> core, data ]  -- snapshot -->  view
tools  -- commands -->  [      simulation, no graphics       ]  -- snapshot -->  world
```

Inside the simulation, each part uses only the parts to its right.

The snapshot is a read-only copy of positions, states and counts, published after every simulation step. `view` blends the last two snapshots, so motion stays smooth at any frame rate.

| Module | Does | May use |
| --- | --- | --- |
| `core` | Clock, event queue, commands, random streams, saving and loading | Nothing |
| `data` | Tables and their checks | `core` |
| `flight` | Forces, landing gear, autopilot, timing tables | `core`, `data` |
| `ops` | Runways, taxiing, gates, turnarounds, delays | `core`, `data`, `flight` |
| `biz` | Airlines, demand, money, construction | `core`, `data`, `ops` |
| `world` | Terrain, pavement, buildings and their build states | `data`, snapshot |
| `view` | Aircraft, cameras, effects, sound | `world`, snapshot |
| `ui` | Screens, gestures, shortcuts | Snapshot, commands |
| `tools` | Map and model converters, timing-table maker, automated players | Anything except `ui` |
| `tests` | The checks in section 12 | Anything |

## 3. Time

The clock counts whole milliseconds from the start of the game, so times never drift or round.

- **Watching.** The clock follows real time at 1 to 8 times speed. Physics moves every aircraft that is on a runway, taking off, or within 10 nautical miles, at 125 steps a second. Two steps make one tick of 16 ms, in which the crew looks once and moves the controls once. Everything else follows its schedule.
- **Skipping.** The clock jumps from event to event. Timing tables stand in for the physics. They are made earlier by running that same physics.
- **Handing over.** Every activity (approach, rollout, taxi, ground job, takeoff) has a start, an end and a function `state_at(t)` that returns position, speed and attitude. That function lets a skipped flight become a watched one at any moment.
  - Skip to watch: build each nearby aircraft from `state_at(now)`. One that is in its flare or rollout finishes on its table, because the springs in its landing gear have no history to start from.
  - Watch to skip: keep what has happened and finish the activity from the tables.
- **Agreement test.** Run 12 random days both ways, ten at stages 1 to 3 and two at full traffic. Movements per hour, average delay and money must agree within 5%.
- **Speed.** A test day with 400 turnarounds and simplified rules took 31 ms. The limit is 10 seconds for a 91-day season at today’s BNA size. If the full rules are slower, simulate 14 typical days and scale up.

## 4. Flight physics

The game integrates its own forces instead of using Godot’s physics engine. That keeps results repeatable, lets tests run without graphics, and allows a real tyre and spring model.

Lift and drag, where φ is the ground effect that cuts drag near the runway:

```latex
L = \tfrac{1}{2}\rho V^2 S\, C_L, \qquad D = \tfrac{1}{2}\rho V^2 S \left( C_{D0} + \varphi\, k\, C_L^2 \right), \qquad \varphi = \frac{(16h/b)^2}{1 + (16h/b)^2}
```

Landing gear and brakes, where s is how far the leg is compressed and μ is the grip of the pavement:

```latex
N = \max(0,\; k_s s + c_s \dot{s}), \qquad F_{\text{brake}} = \min(F_{\text{asked}},\; \mu N)
```

The flare. From 11 m up, the autopilot asks for a sink rate that fades with height and ends at 0.6 m/s:

```latex
\dot{h}_{\text{asked}} = -\left( \frac{h}{\tau} + 0.6 \right)
```

The autopilot uses the same numbers as the aircraft model, so it works for each type without hand tuning. The tested code is in the project files, `/mnt/project-files/plan/test-scripts`.

| Starting number | 737-800 | A320 | 787-8 |
| --- | --- | --- | --- |
| Wing area (m²) | 124.6 | 122.6 | 360 |
| Wingspan (m) | 34.3 | 34.1 | 60.1 |
| Heaviest landing (kg) | 66,361 | 64,500 | 172,365 |
| Average approach speed (m/s) | 77.4 | 72.4 | 75.6 |

Grip in the tests was 0.38 dry, 0.20 wet and 0.13 very wet. Automatic brakes slowed the aircraft at 1.2 to 2.2 m/s².

**Built in milestone 1** (`flight/`): six degrees of freedom, three gear legs with an air spring, an oil damper and a tyre each, wheels that spin up and slide, steering by rudder and nose wheels, wind that grows with height, gusts, the crab in a crosswind, braking for a chosen exit, takeoff and go-around. A crew (`pilot.gd`) decides, hands (`hands.gd`) move the controls, and every crew has its own habits. `FlightModule` runs all flights on one event every 16 ms. Commands: `flight.land`, `flight.take_off`, `flight.go_around`, `flight.remove`, `flight.weather`. The picture comes as a `FlightPicture`.

| Pass mark | Limit |
| --- | --- |
| Average touchdown speed | Within 3% of measured flights |
| Average braking after touchdown | Within 10% of measured flights |
| Average liftoff speed and takeoff run | Within 3% and 10% of measured flights |
| Types without measured flights | Landing and takeoff runway lengths within 10% of the maker’s manual: [Embraer 175](https://www.embraercommercialaviation.com/wp-content/uploads/2017/06/E175-APM_APM_175-1.pdf), [737 MAX 8](https://www.boeing.com/content/dam/boeing/boeingdotcom/commercial/airports/acaps/737MAX_RevK.pdf), [A220](https://aircraft.airbus.com/sites/g/files/jlcbta126/files/2023-11/A220-100APP-Issue032-00-19Oct2023.pdf) |
| Average sink rate at touchdown | 0.5 to 1.7 m/s, and never above 3.05 m/s in normal weather |
| Landing in a 25 kt crosswind | Main wheels stay within 8 m of the centreline |
| 125 against 250 steps a second | Results differ by less than 1% |
| Cost | Under 15 µs per step for each aircraft. The simpler test model took 4 to 5 µs. |

**Result for the 737-800** (December 23, 180 landings in any weather, 150 in a 25 kt crosswind, 150 takeoffs): touchdown speed 0% off through the air and 2% low over the ground (the source does not say which one it measured), braking 5% low, liftoff speed 1% low, takeoff run 5% long, average sink rate 0.95 m/s, hardest 1.8 m/s, never more than 6 m off the centreline, step size effect 0.2%, and about 7 µs a step in the air and 11 µs on the ground on Peter’s laptop. Crews fly 3.5 kt faster than the book on average. That number is an estimate: a [study of airline landings](https://hf.tc.faa.gov/people/andrew-cheng/2007-a-study-of-normal-operational-landing-performance/full_text.pdf) says they do, but not by how much. The oil dampers in the legs get stiffer with compression, as a metering pin does, so the aircraft settles after one swing. Their values are estimates.

**Measured averages** from [OpenAP](https://github.com/junzis/openap) 2.6.2:

| Type | Touchdown speed (m/s) | Braking (m/s²) | Liftoff speed (m/s) | Takeoff run (km) |
| --- | --- | --- | --- | --- |
| 737-700 | 68.8 | 1.03 | 83.6 | 1.71 |
| 737-800 | 75.4 | 1.36 | 86.5 | 1.78 |
| A319 | 66.2 | 1.01 | 82.7 | 1.63 |
| A320 | 69.4 | 1.22 | 85.3 | 1.65 |
| A321 | 72.9 | 1.21 | 90.8 | 1.85 |
| 787-8 | 71.3 | 1.12 | 90.4 | 2.16 |

Three traps in this data and the first test:

- **Do not use OpenAP’s `opt` column.** It holds the most common value, which is lower than the average when the data is skewed. For the 737-800 takeoff run it says 1.64 km.
- **Judge braking force, not stopping distance.** The source does not say at what speed its distances end.
- **The test braked too hard.** It averaged 1.65 to 1.68 m/s². Real crews ease off to reach a later exit, so the autopilot must learn to do the same.

**Timing tables.** For each type, run 30 landings for every mix of 3 weights, 5 headwinds, 3 crosswinds and 3 surfaces. Store the average and spread of seconds on the runway, the exit used and the chance of a go-around. Rebuild the tables whenever `flight` or an aircraft’s numbers change.

## 5. Taxiing without jams

The 263 mapped taxiway lines become a graph. Each stretch between two junctions is one block with a length, a width class and a speed limit, and holds one aircraft.

**The rule that prevents jams.** Before an aircraft moves, it reserves every block up to the next place where it can wait without being on anyone else’s path: a gate, a holding bay, a runway exit or the departure queue. If it cannot have all of them, it stays where it is.

**Why it works.** A jam is a circle: each aircraft holds a place that the next one needs. Two facts break the circle. An aircraft only waits where nobody else’s path runs. And waiting places are always used in one order: runway exit, holding bay, gate, departure queue, runway. Nobody moves backward through that order, so two aircraft can never each want the other’s place. Four details keep this true:

- Paired taxiways run one way each, such as T1 toward the terminal and T2 away from it, so queues never face each other.
- No aircraft may land until its exit and the waiting place behind the exit are free.
- A pushback reserves the apron behind the gate as part of its path.
- An aircraft that must turn back first gets a free gate or stand reserved for it, and moves only then.

Routes take the shortest time, with a penalty for reserved blocks, and are planned again after 60 seconds of waiting. When several aircraft want the same block, the one that has waited longest gets it. Starting speeds are 20 kt on straights and 10 kt in turns.

**Pass mark.** 1,000 random days at every stage, including closures. No aircraft waits more than 45 minutes for another, and no two outlines overlap.

## 6. Runways

- **Spacing.** Arrivals fly at least 3 nautical miles apart, more behind heavy aircraft. A departure may go when the next arrival is at least 2 miles out. The runway must be clear before the next landing.
- **Which runways affect each other.** 2C and 2L are 1,164 ft apart, so arrivals on one count for the other. 2R is 5,846 ft from 2L and 4,682 ft from 2C, so it works independently. 13/31 crosses 2L/20R, so a movement on one blocks the other until it has passed the crossing. Taxiing between 2C and the terminal also crosses 13/31.
- **Direction.** Use the end with the most headwind. Turn the airport around when the tailwind passes 5 kt. Turning around costs about 10 minutes of capacity.
- **Go-around.** An aircraft goes around if the runway is not clear when it is half a mile out, or if its approach is unstable. It rejoins the queue about 10 minutes later.
- **Landing limits.** Refuse a landing when the calculated distance breaks the [60% rule, with 15% added when wet](https://www.law.cornell.edu/cfr/text/14/121.195).
- **Pass mark.** One runway with mixed traffic handles 50 to 63 movements an hour in good weather. The [FAA’s planning figure](https://www.faa.gov/documentLibrary/media/Advisory_Circular/150_5060_5.pdf) is 63 in good weather and 56 in poor.

## 7. Gates and turnarounds

A gate has a size class, a jet bridge, a power connection, and either an airline lease or shared use. Four chains of work run side by side at each gate:

1. Bridge on, passengers off, cleaning, boarding, bridge off.
2. Bags off, bags on.
3. Fuelling, after the passengers are off.
4. Catering, after the passengers are off.

Pushback needs all four chains finished and a free tug. Every job needs a crew or vehicle from a shared pool that the player sizes, so too few fuel trucks is a visible cause of delay. The gate screen marks the longest chain, so the player sees what made a flight late.

Starting targets are 30 minutes for an Embraer 175, 45 for a 737 or A320, and 100 for a 787. Each job varies by about 15%.

## 8. Airlines, demand and money

Demand grows toward a ceiling, and quality decides how fast. Each season, passengers P grow by:

```latex
\frac{\Delta P}{P} = 0.115 \left( 1 - \frac{P}{M} \right) \left( 0.35 + 0.65\, q \right)
```

M is the ceiling. It starts at 7.0 million passengers a year, rises 1.4% a season with the city, and gains 1% for each gate, because more airlines bring more destinations. Quality q runs from 0 to 1. It falls when anything is more than 80% full, or when the average delay passes 6 minutes.

**The mix changes with size.** The right column is close to BNA’s [2025 accounts](https://dwuconsulting.com/airports/BNA): income of $317.6 million, running costs of $176.6 million, and 41% of income from parking.

|  | At 2.2 million passengers | At today’s size |
| --- | --- | --- |
| Passengers per flight | 62 | 118 |
| Flights per gate per day | 4.6 | 6.0 |
| Busiest hour’s share of the day | 11.5% | 7.8% |
| Income per passenger | $17.00 | $12.80 |
| Running cost per passenger | $11.00 | $7.10 |

**Starting prices**, to be multiplied by 1.5 to 2 before tuning, because the test game was too easy at these:

| Build | Cost | Seasons |
| --- | --- | --- |
| Rest of Concourse B, 6 gates | $60 million | 4 |
| Concourse C, each half, 10 gates | $130 and $150 million | 5 |
| Concourse D, 6 gates | $150 million | 5 |
| Satellite, 8 gates | $190 million | 5 |
| D extension, 8 gates | $180 million | 4 |
| New Concourse A, 16 gates | $520 million | 8 |
| Terminal 2, first 20 gates | $900 million | 10 |
| Each added runway | $260 to $300 million | 8 |

**Loans** cost 1.9% a season. A lender agrees only while income after running costs covers payments 1.25 times.

**Airlines** come in five kinds: low-cost, hub, regional, leisure and international. Each has its own aircraft, gate needs and patience with delays.

**Automated players** tune the money. Five styles (careful, greedy, heavy borrower, hub first, do nothing) each play 1,000 games on a fast season-level model, and 20 full games confirm the result.

**Pass mark.** Careful play reaches BNA’s size. Money blocks 10 to 25% of the builds the player wants. Doing nothing stalls. No single style always wins.

## 9. Building the world from real data

All distances are in metres from the airport’s reference point (36.1244753, −86.6781806), in a flat map centred on that point: `+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m`. UTM would shrink every length by 0.04% (3 ft on a runway) and turn north by 0.2°. In Godot, x points east, z points south and y is height above the 599 ft field elevation. Positions stay accurate to about 2 mm at 10 nautical miles, so the origin never has to move.

| Data | Source | Used for |
| --- | --- | --- |
| Taxiways, gates, buildings, roads, water | Overture Maps, release 2026-12-16.0. A copy is in the project files, `/mnt/project-files/plan/map-data`. | Pavement, buildings, taxi graph |
| Ground height near the airport | [USGS 1 m lidar, Davidson County 2022](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/TN_DavidsonCounty_D22/TIFF/USGS_1M_16_x52y400_TN_DavidsonCounty_D22.tif), tiles x52 to x53 and y399 to y401 | Terrain inside the fence |
| Ground height farther out | [USGS 10 m](https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n37w087/USGS_13_n37w087.tif) | Terrain out to 10 nautical miles |
| Ground colour | [USGS NAIP Plus](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer) aerial photos of December 3, 2021, 0.6 m near the airport and 2.9 m out to 12 km | All ground, the edges of the pavement, tree colours |
| Tree heights | Meta and World Resources Institute, High Resolution Canopy Height Maps (CC BY 4.0) | Where trees stand and how tall they are |
| Concrete, asphalt, grass and skies | [Poly Haven](https://polyhaven.com) (CC0) | Close-up detail and light |
| Runway ends and numbers | [AirNav’s BNA page](https://www.airnav.com/airport/KBNA) | Checked to match the map within 4 ft |

**Known gaps.** The map does not have the gates on the Concourse D extension or the new Concourse A, and it still shows the old Concourse A. Those get drawn from the airport’s published plans. The aerial photo is from 2021, so it lacks the satellite concourse and shows a construction yard in its place, and Donelson Pike is drawn on its route from before June 2025. The lidar heights count bridges as solid ground, so `build_bridges.py` opens the two tunnels under taxiways J and R again.

Every building site has four states: empty, under construction, open and closed. Runway markings, lights and signs are generated from the standard rules, not placed by hand. The README names the sources. A credits screen follows before anyone else gets the game.

The scripts in `tools/ground` make all of it, in the order written in their first lines. The real runways are not straight slopes, so wheels and pictures read the same heights, from `data/airport/runway_heights.tsv` and the pavement mesh made in the same run.

**What stands in the airport since version 3.** All of it is scenery that follows from the game time alone (`AirportView.follow(camera, moment)`), so pause, replay and slow motion work. Milestone 2 replaces the fixed rounds with real turnarounds.

| Part | Made by | Drawn by |
| --- | --- | --- |
| Ramp vehicles, cars, jet bridges, concourse walls, hoses, open cargo holds | `tools/workshop`: Blender as a Python library, up to eight simpler versions from `pack.py`, soft shade on the ground from `shade.py` | `KitModels`, `VehicleView`, `JetBridgeView`, `WallView`, `HoseView`, `GroundShade` |
| Terminal, hotel, garages, curbs, concourse D, building site, tunnel mouths, rock walls | `tools/terminal`. Every corner stores how much light reaches it, after two bounces | `BuildingView` with `world/buildings/big.gdshader` |
| People | `tools/people`: free bodies moved by recordings of real people | `PeopleModels`, `CrewView`, `RidersView` |
| Buses, bag trains and trucks on the ramp | `tools/vehicles/plan_traffic.py` plans rounds that never meet | `RampTrafficView`, `BusStationView` |
| Parked cars and road traffic | `tools/vehicles/place_vehicles.py` | `VehicleView`, `CarParkView`, `TrafficView` |
| Stains, tyre marks and cracks at the gates | `tools/ground/build_wear.py` | `StandWearView` |

Sizes and places measured at the real airport stand in `docs/bna-measurements.md`.

## 10. Aircraft models

Every aircraft goes through the same eight steps, so a helper agent can repeat them:

1. Convert the FlightGear file with the tested converter, `ac3d.py`.
2. Check that every surface faces outward.
3. Smooth the nose and the top of the fuselage, where the free models are coarsest.
4. Give the cockpit windows dark glass. The free A320 has them as a separate part that turns white without this.
5. Separate the moving parts and give them the shared names: `gear_nose`, `gear_main_l`, `flap_l`, `slat_l`, `spoiler_l1`, `reverser_l`, `aileron_l`, `elevator_l`, `rudder`, `fan_l`, and the same with `_r`.
6. Paint at 4,096 pixels.
7. Make four detail levels of about 120,000, 30,000, 6,000 and 1,000 triangles.
8. Render six fixed views beside photos of the real aircraft. Opus approves or sends it back.

| Aircraft | Source | Triangles now |
| --- | --- | --- |
| A320 | FlightGear FGAddon, `A320-family` | 102,843 |
| 737-800 | Rebuilt by `tools/hangar/b738.py` from measurements of [FGMEMBERS/737-800YV](https://github.com/FGMEMBERS/737-800YV), which was too coarse. Only its fan blades are kept. | 78,958 in the free model |
| E175 | [YV3399/E-jet-family-YV](https://github.com/YV3399/E-jet-family-YV) | 72,564 |
| A220 | [GodBoyBr/CSeries](https://github.com/GodBoyBr/CSeries) | 32,048 |
| 787-8 | FlightGear base data, `787` | 28,759 |
| 737-700 | FlightGear base data, `737NG`, with Southwest paint | 23,048 |

The free 737 MAX project has no exterior files. The MAX 8 is therefore made from the repaired 737-800, with new engines, wingtips and tail cone. The A319 and A321 are the repaired A320 with a shorter and a longer fuselage.

**What bends.** `flight/flex.gd` works out how far the wings and the engine mounts bend from lift, weight, fuel and landing gear, with the stiffness in the type's table. `AircraftState` carries it, `WingShape` and `bend.gdshaderinc` draw it. `HeatHaze` draws the hot air behind the engines and the APU.

## 11. Cameras and trackpad

Every camera is a small object with a position, a target and a zoom, and one controller moves between them.

- **Two-finger scroll** arrives in Godot as wheel events with a fractional `factor`. Multiply by that factor, or scrolling feels jerky.
- **Pinch** has no event of its own on Windows. On Peter’s laptop it arrives as a scroll with Ctrl held, in whole steps, so it zooms and gets smoothed. No control may depend on it.
- **Zoom** goes toward the pointer, and moving speed grows with height above the ground.
- **Easing** settles within 0.3 seconds. The camera never passes through terrain or buildings. It can still pass through jet bridges, trees and other aircraft.
- **Click targets** are at least 44 pixels across at 125% screen scaling.
- **Every action** works with one finger, a click and the keyboard. Nothing needs a middle button or a drag with the right button.

## 12. Limits and tests

| Limit | Value |
| --- | --- |
| Frame rate at 2560 × 1600 | 60 plugged in, 30 on battery. `SpeedGuard` simplifies shadows, edges and then resolution of a camera whose pictures come late again and again because of the chip. |
| Simulation time per frame | 4 ms |
| Triangles on screen | 12 million |
| Graphics memory | 5 GB |
| Memory | 4 GB |
| Start to playing | 20 seconds |
| Skipping one season | 10 seconds |
| Build to send | 700 MB. It was 400 MB until version 3, whose finished models and ground photos need 634 MB packed and 1,090 MB unpacked. Half-size wear maps would lose the shade of small parts. |
| Repository | No file over 100 MB, which GitHub blocks, and under about 1 GB in total |

**After every change, in under 5 minutes:** table checks, 90 landings, 100 random taxi days, a save test, and a check that no module uses something it may not. GitHub’s free 2,000 minutes a month cover about 400 such runs.

**At every milestone:** 450 landings per aircraft type, 1,000 taxi days per stage, watched against skipped days, pictures from fixed cameras, and the automated players.

**The save test.** Play 3 days, save, load and play 3 more. The result must equal 6 unbroken days exactly. Every save carries a version number. A change of format ships with a converter, and the tests keep opening old saves.

## 13. Jobs for milestones 0 to 2

A helper agent starts with no memory of this plan, so each job goes out as a card with five parts: the goal, the sections to read, the files it may change, its inputs, and a command that proves it is finished.

Each job gets its own branch. The agent returns what it changed, the test output and any open question. Opus reviews every branch before it is merged.

### Milestone 0: foundations

| Job | Who | Finished when |
| --- | --- | --- |
| Project skeleton, test runner, GitHub checks | Opus | An empty day runs with no window, and the checks pass on GitHub |
| Check build for the laptop | Opus | It reports frame rate, graphics chip in use and trackpad events |
| Map data into tables | Haiku | Runway lengths match published figures within 4 ft |

### Milestone 1: one landing done right

| Job | Who | Finished when |
| --- | --- | --- |
| Flight physics in three dimensions | Opus | The 737-800 meets every pass mark in section 4 |
| BNA’s ground, pavement and buildings | Sonnet | Fixed-camera pictures match the map outline |
| 737-800 repaired, with moving parts | Sonnet | Opus approves the six views |
| Cameras and gestures | Sonnet | A scripted run reaches every camera by trackpad events alone |
| Landing readout and replay | Sonnet | Replay ends within 0.1 m of the original |
| Light, sky, tyre smoke, sound | Sonnet | 60 frames a second still holds in the check build |
| Putting it together, build to Google Drive | Opus | Version 1 runs on the laptop, ready to play |

### Milestone 2: a small airport that runs

| Job | Who | Finished when |
| --- | --- | --- |
| Event engine, commands, saves | Opus | The save test passes |
| Taxi reservations | Opus | 1,000 random days without a jam |
| Runway sequencing | Opus | 50 to 63 movements an hour under full load |
| Turnarounds and crews | Sonnet | Target times are met with enough crews |
| Timing tables and skipping | Opus | Watched and skipped days agree within 5% |
| A320, E175 and 737-700 | Sonnet | Opus approves the six views of each |
| Airline schedule for 6 gates | Haiku | A checker finds no two flights on one gate |
| Gate chart, flight list, skip buttons | Sonnet | A scripted player runs a full day through the screens |
| Concourse B and ground vehicles | Sonnet | Every gate job has a vehicle that reaches it |

Cards for later milestones are written after your second stop, because what you say there will change them.
