# Job 3: BNA's buildings

For: Sonnet. Branch: `job/buildings`. Read first: `CLAUDE.md`, `world/terrain/pavement_view.gd`, `tools/ground/build_surfaces.py` (functions `cut`, `body`, `Strip` and how it writes a `.glb`), `tools/hangar/meshes.py`, `tools/look/field.gd`. You do not need the blueprint.

## Goal

The terminal, its concourses and everything else with a roof within 3 km of the airport, at the real place and height, with walls that look like real buildings from 200 m and up. The owner called an earlier test scene with plain boxes "laughable", so looks decide. The terminal side facing runway 2L/20R (west) matters most: it stands behind every landing.

## You may change

`tools/ground/build_buildings.py`, `assets/buildings/*`, `world/buildings/*`, and in `tools/look/field.gd` only the lines that add your node. Nothing else.

## Inputs

- `data/airport/buildings.json`: outlines (flat list east, north in metres), `height` of the roof over the ground, `kind`, sometimes `name`. The terminal with concourses A to D is one outline, `b3104`, 14.9 m. `b3695` rental cars, `b5143`, `b3124` and `b1671` garages and hotel, `b4391` 64.6 m is the tower block beside them.
- `data/airport/gates.tsv`: gate, concourse, east, north. Each point lies at the concourse wall.
- `/tmp/work/ground/near.jpg`: aerial photo, 0.594 m a pixel, west edge -3040, north edge 2740. It shows every roof from above, so take roof colours and roof equipment from it. December 2021: buildings finished later are missing in it but present in the outlines.
- `assets/ground/height_near.r16` with `height_near.json`: ground heights (uint16, 0.01 m a step above -100 m, rows from north to south).
- Python: `/tmp/venv/bin/python -I` with numpy, scipy, shapely 2, mapbox_earcut, PIL. Import `tools/hangar/meshes.py` for `Part` and `write_glb`.

## Make

1. `tools/ground/build_buildings.py GROUND_FOLDER REPOSITORY` writes `assets/buildings/buildings.glb`: one part for each 500 m tile and one for each building of the terminal area (from east 450 to 1150, north 150 to 1300). Walls start 1 m under the lowest ground at their foot. Wall coordinates for the shader: first set metres along the wall and metres above the floor, second set wall length and a number that says which building it is. Roofs carry east and north. Flat roofs get a parapet 0.6 to 1.0 m high and 0.3 m thick, air-conditioning boxes, ducts and skylights by size of roof; hangars get a low gable and large doors; houses a pitched roof.
2. The concourses by hand rules, because they are seen most: two floors. Ground floor (0 to 4.5 m): dark recessed bays, service doors, columns every 9 m. Gate floor (4.5 to 10 m): a band of glass with posts every 1.5 m, light metal panels above and below, a projecting roof edge with a bright trim. At each gate a jet bridge: round rotunda on a column, two telescoping boxes with ribbed metal sides, cab at the end 3.5 to 4.5 m above ground, on a wheeled leg, parked back at an angle to the wall. Light masts 25 m high along the apron edge, one every 80 m.
3. `world/buildings/building_view.gd` (`BuildingView`) and `world/buildings/facade.gdshader`: windows, panel joints, streaks and floor lines are computed from the wall coordinates, sharp at any distance and without flicker far away (fade the pattern to its average when a period is smaller than two pixels). Glass reflects the sky (low roughness, dark blue-grey behind it), some rooms are lit. Wall styles by kind: concourse, terminal glass, concrete garage with open decks, metal hangar and warehouse with vertical ribs, brick or plaster with windows, house. Vary colour by building number.

## Limits

At most 1.5 million triangles in all, one material for walls, one for roofs, one for metal parts. Everything casts shadows. This machine draws in software: the first picture of a run takes about 40 seconds, each further one about 10. Draw several cameras in one run at 1600x900, `grass=0`, and only when you need to look. Two other jobs share its four cores.

## Finished when

1. `tools/render.sh 1600x900 res://tools/look/field.tscn cams=terminal,concourse,spotter grass=0 out=/tmp/work/buildings_out` shows an airport terminal you would take for a real one. Look at each picture yourself with the Read tool, name what is wrong, fix it, look again. Do at least three rounds.
2. `$G --headless --path . --script res://tests/run.gd -- modules` shows 0 failed.
3. The branch is committed. Files under 40 MB in all.

## Report

What changed, numbers (buildings, triangles, file sizes), the paths of your last three pictures, and what still looks wrong. Ten lines at most.
