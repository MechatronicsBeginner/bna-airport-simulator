# Job 8: the terminal up close and the control tower

For: Sonnet. Branch: `job/terminal`, worktree `/home/user/wt/terminal`. Read first: `CLAUDE.md`, `docs/jobs/03-buildings.md` (the first round), `tools/ground/build_buildings.py`, `world/buildings/*`, `tools/look/field.gd`. You do not need the blueprint.

## Goal

The owner knows this airport and called the terminal area "modeled quite poorly". Bring the terminal, its concourses, the garages, the hotel, the hangars beside the runways and the control tower to a level where someone who works there recognises them.

## You may change

`tools/ground/build_buildings.py`, `assets/buildings/buildings.glb`, `roofs.png`, `stands.tsv`, `world/buildings/building_view.gd` and its shaders, and in `tools/look/field.gd` only camera lines. Nothing else. Another job builds the houses further away in its own files (`city`).

## Inputs

- `/tmp/work/hag.npy` (float32, 10600 rows from north 2400 down, 8400 columns from east -2000, 0.5 m a cell): height above the ground in a 2022 laser scan. Holes read as 0 or nan. `/tmp/work/v2/points.py`: `points(e0, e1, n0, n1)` returns the raw laser points as east, north, height over 599 ft, class, brightness.
- `/tmp/work/faa/ground.pkl`: a pickle of four lists of shapely polygons in our metres, taken from the FAA's airport diagram of October 2026: pavement, black buildings, brown, white. It is newer than the scan. `/tmp/work/faa/over.py E0 E1 N0 N1 OUT.jpg WIDTH` draws it over the 2021 photo.
- `data/airport/buildings.json`, `gates.tsv`, `parked.tsv` (gates where a 737-800 stands). `/tmp/work/ground/near.jpg` (aerial photo of December 2021, 0.594 m a pixel, west edge -3040, north edge 2740).
- You may search the web for descriptions and dimensions of BNA's terminal (New Horizon and BNA Vision projects, the satellite concourse opened in 2023, Concourse D, the Hilton hotel, the 2023 grand lobby and its canopy roof). Text only; many sites are blocked.

## Make

1. Jet bridges. Where `parked.tsv` puts an aircraft, the bridge reaches its front left door: the door is 5.0 m behind the nose, 1.9 m left of the middle, sill 2.65 m above the ground, and the nose stands 9.7 m from the wall point of `stands.tsv` along the heading. Rotunda at the wall end, two or three telescoping boxes that slope gently, the cab turned square to the fuselage with a bellows that touches it, wheels under the outer box, service stairs on the outer box's side. The leg and stairs must look like one machine, not like loose parts. At empty gates the bridge stands parked back, clear of the lead-in line. No bridge may pass through an aircraft, a wall or another bridge.
2. The satellite concourse `b1025` has eight gates that `gates.tsv` lacks. Add them to `stands.tsv` as `S1` to `S8` with bridges, spaced for 737s, four on each long side, no aircraft touching another or a building. Give me the list, so that I can put aircraft there.
3. Terminal: the chart's west wall between concourses B and C runs from about (681, 855) to (745, 646), up to 40 m further west than our outline. Extend the hall there. Take the height of each part of the terminal, the garages, the hotel and the hangars from the scan: cut the roof of every building over 1,500 m2 within the airport into level parts (steps over 1.5 m), at most ten a building, instead of one height for all. Keep the smooth hall roof.
4. The control tower, missing until now, at east 265.55, north -889.65, ground -8.96 m. Measured: round concrete shaft nearly as wide as the cab, walkway with railing 44 to 47 m up with radius 6.0 to 6.5 m, cab glass leaning outward from 47 to 50.5 m, roof 50 to 51 m with radius 5.5 m, equipment and aerials up to 53 m. A base building about 5.4 m high to its east (see the scan). Slim vertical windows for the stairs.
5. The rental car building `b3695` and the garages: parapets, ramps, stair towers and light poles on the top decks, painted stalls on them (the shader can draw them). Cars are placed by another job; leave the decks free.
6. Buildings that stand on the FAA chart (second list of `ground.pkl`) but not in our map. Take their outlines from the chart and add them in `build_buildings.py`: 5,212 m2 at (1056, 287) (8.5 m high in the scan, our map has a third of it), 461 m2 at (70, -699) (3.5 m), 372 m2 at (1027, 796) (17 m), 373 m2 at (-576, 2204) (7 m). The scan does not show these, so they are newer than 2022, height is your choice by kind: 2,963 m2 at (567, -552), 7,128 m2 at (2014, 1849), 4,438 m2 at (-1173, -727), 3,186 m2 at (-1096, -608) (hangars or freight halls, about 11 m), and about 600 m2 each at (-558, 1404), (-628, 1404), (-593, 1342).
7. Small buildings on the airfield (under 150 m2, inside `data/airport/boundary.json`) are equipment huts: flat roof, plain light walls, no house windows, no gables.

## Limits

At most 1.8 million triangles in all, `buildings.glb` under 45 MB. This machine draws in software: the first picture of a run takes about 40 seconds, each further one about 10. Draw several cameras in one run at 1600x900 with `grass=0`, and pass `parked=` with the gates of `parked.tsv`. Two other jobs share its four cores.

## Finished when

1. The field cameras `terminal`, `concourse`, `stand`, `garage`, `loop` and a new `control_tower` (from 120 m away, eye 12 m high) show buildings you would take for the real ones. Look at every picture with the Read tool, name what is wrong, fix it, look again. At least three rounds.
2. `$G --headless --path . --script res://tests/run.gd -- modules cameras` shows 0 failed.
3. The branch is committed in small steps (first lines that say what changed).

## Report

Twelve lines at most: what changed, numbers (triangles, file size), the eight new stands, the paths of your last pictures, what still looks wrong.
