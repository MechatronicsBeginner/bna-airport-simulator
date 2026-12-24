# Job 11: the airlines' colours on the 737-800

The airport comes alive, and aircraft of several airlines stand at their gates. All of them are 737-800s, and so far all wear Delta's colours.
This job paints the others. The aim is that anybody who knows these airlines names each one from 300 m away and finds nothing wrong at 30 m.
It is not a study of rivets: the model itself will be replaced one day, so spend the time on shapes, places and colours of the paint.

## What is there

- `tools/hangar/paint.py` draws the pictures of the 737-800: `NAME_color.png` (paint), `NAME_surface.png` (shade, roughness, metal) and
  `NAME_relief.png` for `body` (8192×2048), `tail` (4096×4096: fin, rudder, winglets), `pod` (2048×2048: engine cowl) and `wing`. It works in
  metres on the aircraft: x from the nose (-19.83) to the tail (+19.6), y up. Run it inside `tools/hangar`: `/tmp/venv/bin/python paint.py OUT_FOLDER body`.
- Only the three colour pictures `body`, `tail` and `pod` change with the airline. Surface and relief stay shared, so doors, windows, joints and dirt
  must stay exactly where they are.
- The game takes a livery from `assets/aircraft/b738/liveries/NAME/{body,tail,pod}_color.png` and from the row NAME in `data/liveries/b738.tsv`
  (colour of the `belly` fairing under the wing, and of `body_plain`, the plain skin between the painted parts).
- On the `tail` sheet the winglets lie to the right of column 3120: column = 3150 + (x - 3.4) × 380, row = 1040 - s × 380 for the side that faces the
  cabin and 1060 rows lower for the outer side; s runs from 0 at the wing tip to 2.62 m at the top. See `build_winglet` in `b738.py`.

## What to make

1. Split the drawing of the paint in `paint.py` from everything that all liveries share, into a new file `tools/hangar/liveries.py`: one small class or
   set of functions per livery that draws the paint of a side, the fin, the winglets and the cowl on the sheets. Windows, doors, joints and dirt
   come on top as before. `python paint.py OUT delta` must still give the same pictures as now (compare them, a difference of 1 step is fine).
   Dirt and shade that darken the paint have to look right on white and on yellow too.
2. The liveries, in this order. Names in brackets are the folder names. The photographs lie in `/mnt/user-data/uploads/`. They belong to their
   photographers: **measure places, shapes and colours from them, never copy a pixel**. A colour in the sun is brighter than the paint, so compare it
   with the white parts of the same photograph.
   - `southwest`, photo `5e298133-image.png` (a 737 MAX 8, the scheme is the same): strong blue body, on its side large white "Southwest" that lies
     over the windows between door 1 and the exits over the wing. Fin and rear body in broad bands that sweep down and forward: yellow in front, then
     red, the widest, then blue again, thin silver lines between them, blue tail cone. Winglets yellow and red. Blue cowls with "Southwest.com" in
     white. Registration and flag on the yellow band. Belly blue; look whether the heart under the middle shows.
   - `american`, photo `7560d35c-image.png`: light silver grey body, "American" in dark blue grey, the eagle's head in blue, white and red behind
     door 1, fin with slanted stripes, red and white at the back, blue and white in front, that run on to the rear body. Winglet tip as in the photo.
   - `united`, photo `f36b6866-image.png`: white above, grey belly with a thin line that swings up from the nose, "UNITED" in blue, blue cowls and
     winglets, fin from light to dark blue with the lattice of the globe.
   - `skyteam`, photo `f5d8564a-image.png`: silver white body with "SKYTEAM" in spaced dark blue capitals above the windows, the red symbol and
     "DELTA" below, the large dark blue ribbon on the rear body, dark blue fin with the white emblem, dark blue winglets.
   - `newmexico`, photo `1738cc9a-image.png`: yellow with the red sun of the Zia around the front body, fin as in the photo.
   - When these five are accepted: `worldcup` from `08927197-image.png` and `hundred` from `7bb0d708-image.png`, both American.
3. The registration in the photo goes on each livery. Fonts: `tools/hangar/fonts` has two; more only from the Google fonts repository on GitHub
   with an open licence, and only if a name is unreadable as itself with the present ones. Letters of a brand may be drawn as shapes.
4. Import settings: every colour picture gets the same `[params]` as `assets/aircraft/b738/body_color.png.import`. Write them with a small script
   `tools/hangar/import_liveries.py` in the manner of `tools/workshop/import_settings.py`, then let Godot import (five minutes, in the background).
5. A row for each livery in `data/liveries/b738.tsv`, colours as six hex digits without a sign in front.

## Looking at it

```
cd WORKTREE && tools/render.sh 1600x900 res://tools/look/studio.tscn what=plane livery=southwest out=FOLDER \
  "eyes=side:-46,3,2,0,1.2,1,26;front:-26,4,-30,0,1,-6,34;tail:-22,5,30,0,4,14,30;right:46,3,2,0,1.2,1,26"
```

An eye is NAME:X,Y,Z,X,Y,Z,LENS: where the camera stands, what it looks at, degrees. x to the right wing, y up, z to the tail. Files are `FOLDER/NAME.jpg`.
Stand where the photographer stood, put both pictures side by side, and be a strict art director for three rounds: proportions first (where a band
begins and ends against doors and windows), then colours, then edges. Look at both sides: letters read from left to right on both, and nothing may be
mirrored that is not mirrored on the real aircraft. Small overview pictures of each livery (left, right, tail) go to
`/mnt/project-files/look/liveries/NAME.jpg`.

## Rules

- Files you may change: `tools/hangar/paint.py`, `tools/hangar/liveries.py`, `tools/hangar/import_liveries.py`, `tools/hangar/fonts/`,
  `assets/aircraft/b738/liveries/`, `data/liveries/b738.tsv`. Nothing else.
- Work in your own work folder on your own branch, commit in small steps, do not push.
- Report in at most twelve lines: what each livery shows, what is guessed, where the pictures are, and what still looks wrong.
