# Job 1: turn the map extract into checked tables

For: Haiku. Branch: `job/map-tables`. Read first: `CLAUDE.md`, `data/airport_map.gd`, `tests/test_airport_map.gd`. You do not need the blueprint.

## Goal

A script, `tools/map/build_tables.py`, that reads the map extract and writes the files under `data/airport/` that `AirportMap` loads. Running it twice gives identical files.

## You may change

`tools/map/build_tables.py` and `data/airport/*`. Nothing else. The loader and the test are fixed: if you think one is wrong, say so in your report and leave it.

## Inputs

- Map extract: `/tmp/bna/{infra,building,segment,water}.parquet` (Overture Maps 2026-12-16.0). Column `geometry` is WKB, longitude then latitude. `source_tags` is a list of pairs, so use `dict(row["source_tags"] or [])`. `names` can be null, else use `names["primary"]`.
- `tools/map/runways_published.tsv`: runway figures in feet.
- Python: `/tmp/venv/bin/python -I tools/map/build_tables.py /tmp/bna` with pyarrow, shapely 2, pyproj and numpy installed. Take the extract folder as the argument.

## Projection

`Transformer.from_crs("EPSG:4326", "+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m", always_xy=True)`. The result is metres east and north.

## Files to write

JSON layers look like this, with one item per line so that changes are easy to read:

```
{"about": "Taxiway centre lines. Metres east and north of the BNA reference point. Overture Maps 2026-12-16.0, OpenStreetMap contributors, ODbL.",
"items": [
{"id": "t001", "kind": "taxiway", "name": "A", "width": 23.0, "points": [812.31, -40.02, 815.6, -31.77]},
...
]}
```

`points` is one flat list: east, north, east, north. Leave out a key when it has nothing to say (`name` empty, `level` 0, `holes` none, `height_known` true). Sort features by their Overture `id` before you number them, so numbers stay the same between runs.

| File | From | Rules |
| --- | --- | --- |
| `runways.tsv` | published figures | 8 rows, columns as `AirportMap.load_runway_ends` lists them, feet to metres (0.3048), 3 decimals. `heading [deg]` is the angle from this end to the other, clockwise from north, 4 decimals. Flags stay 0 or 1. |
| `gates.tsv` | infra, class `airport_gate` | `gate`, `concourse` (first letter), `east [m]`, `north [m]`. C6 is in the source twice. The one near (712, 602) is really C12. Sort A1, A2, A10 in counting order. |
| `taxiways.json` | infra, class `taxiway` | id `t001`. Kind `taxiway`. Width 23.0 if it has a `ref`, else 18.0. Tag `bridge` = `yes` gives `level` 1. |
| `aprons.json` | infra, class `apron` | id `a1`. Kind `apron`. |
| `boundary.json` | infra, class `international_airport` | id `boundary`. Kind `airport`. |
| `buildings.json` | building | id `b0001`. Kind: class, else subtype, else `building`. Skip underground ones. Height: `height`; else floors × 3.6 + 1; else a guess by kind (hangar 12, house or residential 5.5, warehouse, commercial, retail or office 7, roof 5, anything else 6) with `height_known` false. Heights below 2 become 2. |
| `roads.json` | segment | id `r0001`. Rail gets kind `rail`, width 3.0. Skip footway, steps, path, track, cycleway, pedestrian. Class `unknown` becomes `other`. Widths: motorway 11.0, trunk 11.0, primary 9.5, secondary 9.0, tertiary 8.0, residential 7.5, unclassified 7.0, service 5.0, other 5.0. `level` is the highest value in `level_rules`, if above 0. |
| `water.json` | water | id `w01`. Polygons only. Kind is the class. Skip `swimming_pool`. |

## Cleaning every shape

1. Cut to the square from -4,500 to 4,500 m in both directions. A cut can split a feature: number the parts as features of their own.
2. Repair broken polygons with `shapely.make_valid` and keep only the polygon parts larger than 1 m².
3. Round to 0.01 m, then drop repeated points. Outlines run counter-clockwise, holes clockwise, and the first point is not repeated at the end.

## Finished when

1. The import command and then `run.gd -- airport` (see `CLAUDE.md`) show 0 failed.
2. A second run of the script leaves `git status` clean.
3. The branch is committed.

## Report

The last lines of the test output, the size of each file, how many features you skipped and why, and anything odd in the data.
