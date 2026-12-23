# Job 9: the city under the approaches

For: Sonnet. Branch: `job/city`, worktree `/home/user/wt/city`. Read first: `CLAUDE.md`, `docs/jobs/03-buildings.md` (the first round of buildings), `tools/ground/build_buildings.py`, `tools/ground/heights.py`, `world/buildings/*`, `world/vehicles/vehicle_view.gd` (tiles with visibility ranges), `tools/look/field.gd`. You do not need the blueprint.

## Goal

Buildings stop 3 km from the airport, so for most of an approach the aircraft flies over flat, blurred photo with roofs painted on the ground. Fill the ring from there out to 6 km with every real building, light enough for a laptop, convincing from 60 to 600 m above.

## You may change

`tools/ground/build_city.py` (new), `assets/city/*` (new), `world/buildings/city_view.gd` (new) with its own shader if it needs one, `tools/ground/build_trees.py` with `assets/trees/trees.bin` and `tiles.json` (only so that trees keep off the new buildings, and more of them stand in the ring, see below), and in `tools/look/field.gd` only lines that add your node and cameras. Nothing else.

## Inputs

- `/tmp/work/wide/building.parquet`: 57,746 buildings of Overture Maps from about 6.5 km west to 6.5 km east, same north to south (WKB in longitude and latitude, `height`, `num_floors`, `subtype`, `class`; many heights are missing). Project with `+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m`. Leave out those already in `data/airport/buildings.json`.
- Ground: `tools/ground/heights.py`, `Ground("/tmp/work/ground").at(points)`, the same blend of three maps that the game draws.
- Photos: `/tmp/work/ground/near.jpg` (0.594 m a pixel, west -3040, north 2740, 10240 px) and `/tmp/work/ground/mid.jpg` (1.1875 m a pixel, west -6080, north 5780, 10240 px; it is still being downloaded when you start and will appear in some minutes; until then use `far.jpg`, 2.9053 m a pixel, west -11900, north 11900, 8192 px). December 2021. The game has them as `photo_near`, `photo_mid`, `photo_far` in `world/terrain/ground_photo.gdshaderinc` (`GroundPhoto.dress(material)` hands them over).
- Tree heights: `/tmp/work/ground/canopy_far.r8` with `.json` (5 m a cell).

## Make

1. `tools/ground/build_city.py GROUND_FOLDER REPOSITORY` writes `assets/city/city.glb` (or a compact binary file that `CityView` turns into meshes, if that is much smaller). Kinds from area, class, floors and shape: house (up to 350 m2: gable or hip roof along the long side with 0.4 m eaves, 4 to 7 m high, porch or garage wing where the outline has one), flat block, shop with parapet and front, warehouse (over 2,500 m2: ribbed metal or concrete panel walls, roof lights, loading doors), office and flats with window rows. Missing heights by kind and area with a fixed random seed. Outlines simplified to 0.5 m. Walls reach 1.5 m below the lowest ground at the foot.
2. Roof colours from the photo (robust middle of the pixels inside the outline, 1.5 m away from its edge, cleaned of the blue of the air as `without_air` does it), wall colours typical of Nashville: red and brown brick, beige and white siding, grey concrete. At most two or three materials in all. Windows and seams from the shader, fading to their average when smaller than two pixels.
3. `CityView`: tiles of 1,000 m. Houses fade out of sight (visibility range) where they are smaller than about two pixels; large buildings stay to 9 km. Shadows only within about 1.5 km of the camera.
4. Trees: rebuild with `build_trees.py` so that no tree stands inside or closer than 1.5 m to a building of the ring, and give the ring out to 4,500 m single trees where the photo shows single trees beside houses. Stay under its LIMIT of 450,000 records.

## Limits

At most 1.6 million triangles for the whole ring, files under 45 MB, loading under 1 s, at most 250 draw calls in sight. This machine draws in software: the first picture of a run takes about 40 seconds, each further one about 10. Draw several cameras in one run at 1600x900 with `grass=0`. Two other jobs share its four cores.

## Finished when

1. New field cameras `final_20r` (east 592, north 3445, 117 m above 599 ft, looking along heading 197.65 slightly down, lens 45), `final_2r` (4,500 m before the threshold of 2R on its centre line, 3 degrees up, looking at it) and `suburb` (150 m above houses 4 km out) show a city you would take for a real one. Look at every picture with the Read tool, name what is wrong, fix it, look again. At least three rounds.
2. `$G --headless --path . --script res://tests/run.gd -- modules` shows 0 failed.
3. The branch is committed in small steps (first lines that say what changed).

## Report

Twelve lines at most: what changed, numbers (buildings, triangles, file sizes, trees), the paths of your last pictures, which nodes and calls `AirportView` needs, what still looks wrong.
