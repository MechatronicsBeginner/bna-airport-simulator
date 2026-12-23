# Job 7: vehicles on the ramp, in the car parks and on the roads

For: Sonnet. Branch: `job/vehicles`, worktree `/home/user/wt/vehicles`. Read first: `CLAUDE.md`, `tools/hangar/meshes.py` (`Part`, `write_glb`), `world/airfield/fixture_view.gd`, `world/roads/road_view.gd`, `tools/look/field.gd` (function `_park`). You do not need the blueprint.

## Goal

The owner called the terminal area and its surroundings "modeled quite poorly". The ramp is an empty concrete field, the car parks show smeared cars of an aerial photo, the roads are empty. Fill them, so that a view from 15 m or from 300 m looks like a working airport on a winter noon.

## You may change

`tools/vehicles/*` (new), `assets/vehicles/*` (new), `world/vehicles/*` (new), and in `tools/look/field.gd` only lines that add your nodes and cameras. Nothing else. `view/airport_view.gd` is changed later by someone else: say in your report which nodes it must add.

## Inputs

- `assets/buildings/stands.tsv`: gate, a point on the terminal wall, and the heading of an aircraft's nose there. `data/airport/parked.tsv`: the gates where a 737-800 will stand. Its nose is 6 m from the wall point; it is 39.5 m long and 35.8 m wide, wings from 13 to 26 m behind the nose, engines 4.8 m left and right of the middle at 12 to 16 m behind the nose, belly 1.3 m above the ground, cargo doors on the right side 9 m and 26 m behind the nose, front door on the left 5 m behind the nose.
- `assets/buildings/buildings.glb` holds the jet bridges, the walls and the light masts. Do not put anything inside them. `data/airport/buildings.json`: outlines. `/tmp/work/hag.npy` (float32, 10600 rows from north 2400 down, 8400 columns from east -2000, 0.5 m a cell): height above the ground in a 2022 laser scan. Cars show as blobs 3.5 to 6 m long, 1.5 to 2.5 m wide, 1.1 to 2.3 m tall.
- Car parks: rows of class `parking` in `/mnt/project-files/plan/map-data/infra.parquet` (geometry in longitude and latitude as WKB; project with `+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m`). The top decks of the garages `b3124`, `b5143` and `b1671` hold cars too. `b3695` is the rental car building.
- `data/airport/road_lanes.tsv` and `roads.json`: lanes and lines of the roads. Ground heights: `assets/ground/height_near.r16` with `height_near.json` (uint16, 0.01 m a step above -100 m, rows from north to south).
- Python: `/tmp/venv/bin/python -I` with numpy, scipy, shapely 2, pyarrow, pyproj, PIL.

## Make

1. `tools/vehicles/build_vehicles.py REPOSITORY` writes `assets/vehicles/vehicles.glb`: one mesh each, vertex colours, one material, true sizes, rounded or bevelled where the eye expects it, dark glass, lamps, separate dark wheels. For the roads and car parks: saloon, SUV, pickup, van, box truck, semi-trailer, shuttle bus (300 to 900 triangles). For the ramp: pushback tug, baggage tractor, baggage cart with bags, belt loader, ground power unit, fuel truck, catering truck with raised box, lavatory truck, crew van, de-icing truck, air stairs, cone, chocks, tow bar, dumpster, fire truck (300 to 2,500 triangles). Paint white, yellow or plain company colours, no brand names.
2. `tools/vehicles/place_vehicles.py GROUND_FOLDER REPOSITORY` writes `assets/vehicles/places.tsv` (vehicle, east, north, height, heading, colour number).
   - Car parks: the cars of the laser scan with their real place and heading. Snap headings to the rows. Where the scan does not reach, rows along the longest side of the car park with 2.7 by 5.5 m stalls and 7 m lanes, 65% full. Winter colours of American cars: about a quarter white, a fifth black, a fifth grey, a sixth silver, the rest red, blue, brown.
   - Stands with an aircraft: tug at the nose with tow bar or none, belt loader at each cargo door on the right with a tractor and three carts, ground power unit beside the nose, fuel truck under the right wing tip at every second stand, catering truck at the rear right door at every third, cones at wing tips, engines and tail, chocks at the wheels. Vary it by gate with a fixed random seed.
   - Empty stands: equipment parked close to the wall, cones, some carts. Rows of parked tractors, carts and trucks along the ramp's edges, a few vans on the service roads.
3. `world/vehicles/vehicle_view.gd` (`VehicleView`): MultiMeshes split into tiles of about 500 m, with visibility ranges (cones to 400 m, ramp vehicles to 2 km, cars to 4 km) and shadows only for the nearest. The painted colour of a car comes from the copy's custom data or colour (note: Godot stores only 16 bits for each number there).
4. `world/vehicles/traffic_view.gd` (`TrafficView`): moving cars and trucks on I-40, Murfreesboro Pike and Donelson Pike, driving on the right along the lanes of `road_lanes.tsv`, with the speed of the road's class, spaced 40 to 150 m by a fixed random seed, on bridges and the ground without sinking or floating. They appear and vanish at the ends of the map's roads. At most 400 vehicles and 0.5 ms a frame on a fast laptop: precompute the lanes as points and set the whole MultiMesh buffer at once.

## Limits

At most 1.5 million triangles in sight, `places.tsv` under 1.5 MB, no textures over 1024. This machine draws in software: the first picture of a run takes about 40 seconds, each further one about 10. Draw several cameras in one run at 1600x900 with `grass=0`. Another job shares its four cores.

## Finished when

1. The field cameras `terminal`, `concourse`, a new `stand` (eye 3 m high, 35 m from the nose of the aircraft at gate B7, looking at it) and a new `garage` (from east 700, north 1000, 60 m high towards the garages) show a busy airport you would take for a real one. Look at every picture with the Read tool, name what is wrong, fix it, look again. At least three rounds.
2. `$G --headless --path . --script res://tests/run.gd -- modules` shows 0 failed.
3. The branch is committed in small steps (first lines that say what changed).

## Report

Twelve lines at most: what changed, how many cars from the scan and how many by rule, triangles in sight, the paths of your last pictures, which nodes and calls `AirportView` needs, what still looks wrong.
