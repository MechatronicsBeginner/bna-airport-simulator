# Job 4: roads with real lanes

For: Sonnet. Branch: `job/roads`. Read first: `CLAUDE.md`, `tools/ground/build_surfaces.py` (how pavement is cut into pieces, laid on the heights and painted), `tools/ground/build_bridges.py` (the two tunnels of Donelson Pike), `world/terrain/pavement_view.gd`, `world/terrain/pavement.gdshader`, `world/terrain/terrain.gdshader`, `world/grass/grass.gdshader`, `tools/look/field.gd`. You do not need the blueprint.

## Goal

Roads are only a blurred aerial photo now, 0.6 m a pixel, with smeared cars on them and grass blades growing through them. Draw them as asphalt and concrete with lanes, paint, medians and bridges. The owner drives these roads and judges by them: Donelson Pike from I-40 through the two tunnels under the taxiways to Murfreesboro Pike, Murfreesboro Pike itself, I-40 and its ramps, and the terminal loop come first.

## You may change

New: `tools/ground/build_roads.py`, `data/airport/road_lanes.tsv`, `world/roads/*`, `assets/roads/*`. Small edits: `terrain.gdshader` and `terrain_view.gd` (sink the ground under roads), `grass.gdshader` and `grass_view.gd` (no blades on roads), `tools/look/field.gd` (only lines that add your node or a camera). Nothing else. You may copy the triangulating functions from `build_surfaces.py`; do not import that file, it starts working when loaded.

## Inputs

- `/mnt/project-files/plan/map-data/segment.parquet`: Overture roads, on a slow network folder, so copy it to `/tmp/work/ground/` first. Useful columns: `class`, `subclass`, `names`, `connectors` (junctions, as shares of the line's length), `road_flags` with `is_bridge` and `between`, `level_rules` with `between`, `access_restrictions` (heading "backward" denied means one-way), `geometry` (WKB, longitude and latitude). `tools/map/build_tables.py` has `project`, `lines` and `named` to turn them into metres east and north. Skip footpaths, sidewalks, cycleways and rail.
- `/tmp/work/ground/near.jpg`: the photo, 6080 m square from east -3040, north 2740. `/tmp/work/crop.py E0 N0 E1 N1 SCALE OUT.jpg` puts a piece of it beside the heights.
- `/tmp/work/ground/height_drive.r16` with `height_near.json`: heights every 2 m, laser survey. Bridges are not in it, only the ground below them.
- `/tmp/work/ground/pavement.json`: runways, taxiways and aprons. Roads end at its edge.
- `/tmp/work/ground/openings.json`, and in `build_bridges.py` the class `Crossing`: inside the two tunnels a road floor with lanes already exists between `s` = 0 and 131 m. Your Donelson Pike ends at the two mouths, with its lanes and its double yellow line in line with those inside.
- Python: `/tmp/venv/bin/python -I` with numpy, scipy, shapely, skimage, PIL, pyarrow, mapbox_earcut. Mesh writer: `tools/hangar/meshes.py`.

## Make

1. Measure real widths. Along every road in the near square take cross sections of the photo every 5 m. Asphalt and concrete are grey, grass is not (Lab chroma, as in `build_surfaces.py`). Take the median left and right edge of each stretch between junctions; where trees, shadow or a bridge hide the edge, use a width for its class. Lanes follow from width / 3.6 m and from one-way or not.
2. Write `data/airport/road_lanes.tsv`: one line a stretch with id, name, class, one-way, lanes each way, turn lane, left and right edge in metres from the map line, and where the numbers come from (measured, class, by hand). Draw your edges and lanes over the photo, look at crops of the roads named under Goal, and correct those by hand until they lie on the photo's lanes to within half a metre. Pavement of a divided road is two surfaces with the median between them, grass or concrete as in the photo.
3. Build surfaces. Join all stretches to one shape, round the corners of junctions (6 to 10 m), cut away airport pavement and tunnel mouths. Heights: smooth the survey along each road over about 20 m and keep its cross slope, so that nothing ripples; edges get a skirt 0.6 m down, so that no gap shows. Main roads are mid-grey worn asphalt, I-40 is lighter concrete, small service roads and lots stay close to the photo's own colour. `pavement.gdshader` shows how to mix the photo's broad colour with a close-up texture; use only its broad colour (blurred over at least 12 m along the road), because its cars must vanish.
4. Paint, American rules: lane lines white, 0.12 m wide, 3.05 m long with 9.14 m gaps; double yellow line, two of 0.12 m with 0.12 m between, for two-way roads of class tertiary and higher; solid white edge lines on motorways, trunks, primaries and ramps, yellow at the left edge of one-way carriageways; stop lines 0.6 m wide and turn arrows at the large junctions. No paint inside junctions, none on roads under 6 m. Paint lies 8 mm above the surface and is cut so that it follows the same triangles.
5. Bridges: where the map says bridge, the deck runs in a smooth line between the ground at both ends, 1.3 m thick with girders, a 0.9 m wall on each side and piers every 25 to 30 m down to the ground, clear of the road below. At least 4.9 m of room over the road below: raise the deck's approach a little if the numbers disagree, and say so in the report.
6. `assets/roads/road_map.png`: one pixel a metre, same square as `ground.png`, 8 bits: distance to the road edge in steps of 0.1 m, over 128 is inside, bridges left out. The terrain sinks 0.5 m under roads with it, exactly as it does under pavement, and grass stays 0.3 m away from the edge.
7. `world/roads/road_view.gd` (`RoadView`, a `Node3D`, no arguments), `road.gdshader`. One mesh a 500 m tile, so that tiles out of sight cost nothing. Roads cast no shadow, bridges do. Paint is hidden beyond 1,800 m.

## Limits

At most 400,000 triangles, 25 MB of files, 90 seconds for the tool. Same input, same bytes. This machine has 4 cores and no graphics chip, and another job shares it: draw several cameras in one run at 1600x900 with `grass=0 parked= sun=228`, run it in the background with a log file, and only when you need to look.

## Finished when

1. You looked at `cams=tunnel,tunnel_north,pike,valley` and at two new fixed cameras of your own, one over the I-40 interchange with Donelson Pike and one over the terminal loop, at least three rounds, each time naming what is wrong and fixing it. Then one picture with `grass=1` of `tunnel`: no blades on the road.
2. No road floats, dips under the ground or shimmers against it, tunnels join without a step, and every main road has the lanes you count in the photo.
3. `tools/ground/build_roads.py` run twice gives identical files.
4. `$G --headless --path . --script res://tests/run.gd -- modules` shows 0 failed.
5. The branch is committed.

## Report

What changed, numbers (triangles, sizes, build time, how many stretches measured, by class, by hand), the paths of your last pictures, and what still looks wrong. Ten lines at most.
