# Job 2: the real trees around BNA

For: Sonnet. Branch: `job/trees`. Read first: `CLAUDE.md`, `world/terrain/terrain_view.gd`, `world/terrain/ground_photo.gdshaderinc`, `tools/ground/build_canopy.py`, `tools/look/field.gd`. You do not need the blueprint.

## Goal

Every tree near the airport stands where it really stands, with its real height, and tree lines at 300 m to 5 km look like a photograph taken in Nashville in December. The owner called an earlier test scene with ball trees "laughable", so looks decide. It is winter: most trees are bare, some oaks keep brown leaves, red cedars and pines are dark green.

## You may change

`tools/ground/build_trees.py`, `tools/trees/*`, `assets/trees/*`, `world/trees/*`, and in `tools/look/field.gd` only the lines that add your node. Nothing else.

## Inputs

- `/tmp/work/ground/canopy_near.r8` (one byte a cell, metres of tree height, 6080 x 6080 cells of 1 m) and `canopy_far.r8` (4760 x 4760 cells of 5 m, highest tree in each cell). The `.json` beside each gives west edge, north edge and step. Rows run from north to south.
- `/tmp/work/ground/near.jpg` (0.594 m a pixel, same square) and `far.jpg` (8192 pixels over 23,800 m from east -11,900, north 11,900): photos of December 2021. Green and dark means evergreen, brown or grey means bare.
- `assets/ground/pavement.json`, `data/airport/buildings.json`, `data/airport/water.json`: no tree within 6 m of pavement, inside a building or in water. `data/airport/boundary.json`: inside it, ignore growth below 4 m on the lawns between runways, because the height map mistakes signs and vehicles for bushes.
- Python for data: `/tmp/venv/bin/python -I` (numpy, scipy, shapely, PIL). Blender as a Python package: `/tmp/bl/bin/python` (bpy 5.x, Cycles on the processor). Write your own tree maker, do not download models.

## Make

1. `tools/ground/build_trees.py GROUND_FOLDER REPOSITORY` writes `assets/trees/trees.bin`: records of 12 bytes, little-endian: float32 east, float32 north, uint8 height in 0.2 m, uint8 kind, uint8 tint, uint8 zero. Sorted by 500 m tile, with `assets/trees/tiles.json` giving each tile's first record and count. In the near square take the local peaks of the height map; space them by crown size (about 0.35 of the height, at least 4 m). In the far square one card stands for a small group: one every 12 to 16 m. At most 450,000 records. Fixed random seed, so a second run gives identical files.
2. `tools/trees/grow.py` makes about 12 kinds in Blender and draws them to two atlas pictures, `assets/trees/trees_color.png` (colour without light, alpha) and `trees_relief.png` (surface direction as the camera sees it, plus shade inside the crown in alpha). Cells 512 x 512, trunk foot at the bottom middle, crown filling the cell. Kinds: 5 bare broadleaf trees of different habit, 1 oak with brown leaves, 2 cedars, 1 pine, 1 low thicket, 2 groups of three to five bare trees for far away. Bare crowns need thousands of fine twigs: from 500 m a winter crown reads as a soft grey-brown haze with a few darker limbs, never as a few thick sticks.
3. `world/trees/tree_view.gd` (`TreeView`, one `MultiMeshInstance3D` for each tile) and `world/trees/tree.gdshader`. Cards turn towards the camera around the vertical axis only and are mirrored at random. Light them with the relief picture, let some sun through the crown, darken the foot. Keep fine twigs visible at distance: smaller pictures of an alpha crown lose cover, so raise alpha by mip level. Colour of each card is pulled about half way towards the photo's colour at its foot, so forests match the ground. Trees cast shadows only within 400 m of the camera. The foot stands on the ground: read the heights the way the terrain shader does.

## Limits

Runs at 60 frames a second on a laptop RTX 3500, so 2 triangles a card, no per-frame script work, at most 80 MB of graphics memory. This machine draws in software: the first picture of a run takes about 40 seconds, each further one about 10. Draw several cameras in one run at 1600x900, `grass=0`, and only when you need to look. Two other jobs share its four cores.

## Finished when

1. `tools/render.sh 1600x900 res://tools/look/field.tscn cams=woods,over,spotter grass=0 out=/tmp/work/trees_out` shows tree lines you would take for real ones. Look at each picture yourself with the Read tool, name what is wrong, fix it, look again. Do at least three rounds.
2. `build_trees.py` twice gives identical files.
3. `$G --headless --path . --script res://tests/run.gd -- modules` shows 0 failed.
4. The branch is committed. Keep pictures under 8 MB each.

## Report

What changed, numbers (trees near and far, triangles, file sizes), the paths of your last three pictures, and what still looks wrong. Ten lines at most.
