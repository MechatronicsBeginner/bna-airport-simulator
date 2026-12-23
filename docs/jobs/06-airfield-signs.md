# Job 6: what stands on BNA's airfield

For: Sonnet. Branch: `job/airfield-signs`, worktree `/home/user/wt/signs`. Read first: `CLAUDE.md`, `world/airfield/fixture_view.gd`, `world/airfield/approach_light_view.gd` with `approach_lamp.gdshader`, `tools/ground/build_approach_lights.py`, `tools/look/field.gd`. You do not need the blueprint.

## Goal

The owner knows this airport and called the airfield "modeled quite poorly". Runways and taxiways are bare: no signs, no PAPI lights, no wind cones, no localizer aerials, no runway end lights. Put them where they really stand. Every landing passes them, so looks decide, from 20 m away and from 2 km away.

## You may change

`tools/ground/build_signs.py` (new), `assets/airfield/*` (new), `world/airfield/sign_view.gd`, `papi_view.gd`, `wind_cone_view.gd`, `aid_view.gd` and their shaders (new), `tools/ground/build_approach_lights.py` with its table (only for the two missing systems), and in `tools/look/field.gd` only lines that add your nodes and cameras. Nothing else. `view/airport_view.gd` is changed later by someone else: say in your report which nodes it must add.

## Inputs

- `/tmp/work/v2/infield_objects.tsv`: small things on the airfield in a 2022 laser scan (east, north, heading of the long side, length, thickness, top, middle height, metres to the pavement, share of plants). Signs show as 0.8 to 1.3 m tall, 1 to 5 m long, 5 to 35 m from the pavement, square to the taxiway they serve. Two short pieces less than 4 m apart in one line are one sign. PAPI units show as four pieces under 1 m in a row square to the runway. Wind cones and glide slope masts are thin and 4 to 17 m tall. Localizer aerials are rows of posts 2 to 4 m tall, square to the runway, beyond its end. `/tmp/work/v2/infield_look.py E0 E1 N0 N1 OUT.jpg` draws them over the aerial photo (yellow under 1.6 m, cyan under 4 m, red taller; the text is top/length).
- `data/airport/taxiways.json` (names and middle lines), `runways.tsv` (ends, headings, `papi_side`, `papi_angle`, `approach_lights`), `boundary.json`, `buildings.json`.
- The FAA's chart as a picture to look at: `pdftoppm -r 200 -png /mnt/user-data/uploads/75905bf0-bna_airport_diagram_2026.pdf OUT` shows every taxiway name.
- Ground heights: `assets/ground/height_near.r16` with `height_near.json` (uint16, 0.01 m a step above -100 m, rows from north to south).
- Python: `/tmp/venv/bin/python -I` with numpy, scipy, shapely 2, PIL.
- Rules for signs: FAA AC 150/5340-18 (look it up on the web). In short: at a runway holding position a red sign with white letters outlined black ("2L-20R", the left number is the end to the left); location signs black with yellow letters and a yellow border; direction signs yellow with black letters and an arrow, in order of the turn from left to right with the location sign between them; distance remaining signs black with one large white number, every 1,000 ft along the runway. Common face height 0.76 m on legs 0.3 m high.

## Make

1. `tools/ground/build_signs.py GROUND_FOLDER REPOSITORY` writes `assets/airfield/signs.tsv` (one line a panel: sign, place in the row, kind, text, east, north, heading, width, height) and `assets/airfield/aids.tsv` (kind, east, north, heading, height, runway end). Take places from the scan. Where a holding position has none in the scan, put a sign 12 m left of the taxiway edge. Work out texts from the taxiway names and the runway next to it. Distance remaining signs: from the scan if they show, else 18 m outside the runway edge on the right-hand side.
2. `SignView`: all panels in one picture atlas made by the Python script (sharp letters, about 256 pixels for the face height, FAA-like bold sans letters), drawn as few MultiMeshes or one mesh. Box 0.3 m deep, grey back and legs, yellow frangible legs, face slightly lit from inside at any time of day.
3. `PapiView`: four white and red light boxes beside each runway's touchdown area on `papi_side`, 1,000 ft past the threshold unless the scan shows them. Each lamp shows white above its own angle and red below it, computed in the shader from the camera's place: 3.5, 3.17, 2.83 and 2.5 degrees from the unit next to the runway outward. A glare sprite keeps a lamp visible from 5 km, never larger than about 4 pixels.
4. `WindConeView`: orange cone 3.7 m long on a 5 m mast at the real places, with `set_wind(from_heading: float, speed: float)` in radians and metres a second. It hangs in calm air, stands straight at 15 knots, and flutters a little.
5. `AidView`: localizer aerials (orange and white where real ones are), glide slope masts, runway end lights in two groups of four (red towards the runway, green towards the approach), and the small equipment huts beside them (white or beige, 3 by 4 m).
6. Approach lights: 20L gets the MALSR it has on the 2026 chart, 20R a MALSF (like MALSR, but with three flashers at the outer three bars instead of the flashers beyond). Add the layout to `data/airport/approach_light_layouts.tsv` and the names to `runways.tsv` and `tools/map/build_tables.py`; you may change those three for this.

## Limits

At most 200,000 triangles in all and 15 draw calls. One texture of at most 2048 by 2048. This machine draws in software: the first picture of a run takes about 40 seconds, each further one about 10. Draw several cameras in one run at 1600x900 with `grass=0`. Another job shares its four cores.

## Finished when

1. Your field cameras `signs_2l` (standing at the holding position of 2L), `papi` (from 20R's approach at 60 m height, 1,200 m out), `runway_20r` (eye 4 m high at the threshold looking along it) and `localizer` show things you would take for real. Look at every picture with the Read tool, name what is wrong, fix it, look again. At least three rounds.
2. `$G --headless --path . --script res://tests/run.gd -- modules tables airport` shows 0 failed.
3. The branch is committed in small steps (first lines that say what changed).

## Report

Twelve lines at most: what changed, how many signs from the scan and how many by rule, triangles, the paths of your last pictures, which nodes and calls `AirportView` needs, what still looks wrong.
