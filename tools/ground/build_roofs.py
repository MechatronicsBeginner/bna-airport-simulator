"""Measures the roof heights that the cameras stay out of, in the finished models of the buildings.

Run: python -I build_roofs.py REPOSITORY after build_buildings.py or a change of the terminal, then let Godot import.
Writes assets/buildings/roofs.png: 2 m a pixel over the square from east -3040, north 2740, 6080 m wide; grey is the height
above the ground in steps of 0.5 m. What stands lower than LOW and thin masts are left out.
The city around the airport, which is another kind of model, comes from the outlines in data/airport/buildings.json.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
import scipy.ndimage as nd
import shapely
from PIL import Image
from shapely.geometry import Polygon

WEST, NORTH, PIXEL, COUNT, STEP = -3040.0, 2740.0, 2.0, 3040, 0.5
MODELS = ("assets/buildings/buildings.glb", "assets/buildings/terminal.glb")
# every triangle is touched at least this often, in metres, so that no pixel under it is missed
SPACING = 1.0
LOW = 1.0
# what stands up more than this many metres from everything within a pixel or two is a mast, and cameras may pass that
THIN = 5.0
# the models hold every building within this many metres of the airport's middle, so a map outline without a model is gone there
MODELLED = 1500.0
# the room the cameras keep around the city's walls, and for what the outlines' heights leave out on their roofs, in metres
AROUND, ABOVE = 1.5 + PIXEL * 2.0 ** 0.5 / 2.0, 2.0
KINDS = {5126: "<f4", 5125: "<u4", 5123: "<u2"}

repository = Path(sys.argv[1])


def read_glb(path):
    data = path.read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20:20 + size]), data[28 + size:]


def values(doc, blob, accessor):
    a = doc["accessors"][accessor]
    view = doc["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC3": 3}[a["type"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.frombuffer(blob, KINDS[a["componentType"]], a["count"] * width, start).reshape(a["count"], -1)


def triangles(path):
    """All corners as east, height, north, three of them in a row."""
    doc, blob = read_glb(path)
    out = []
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        assert not {"rotation", "scale", "matrix"} & node.keys(), node
        offset = np.array(node.get("translation", (0.0, 0.0, 0.0)))
        for part in doc["meshes"][node["mesh"]]["primitives"]:
            corners = values(doc, blob, part["attributes"]["POSITION"]).astype(float) + offset
            corners[:, 2] *= -1.0
            out.append(corners[values(doc, blob, part["indices"]).ravel()].reshape(-1, 3, 3))
    return np.concatenate(out)


def ground_heights():
    """The height of the ground in the middle of every pixel."""
    out = np.full((COUNT, COUNT), np.nan)
    east = WEST + (np.arange(COUNT) + 0.5) * PIXEL
    north = NORTH - (np.arange(COUNT) + 0.5) * PIXEL
    for name in ("mid", "near"):
        about = json.loads((repository / f"assets/ground/height_{name}.json").read_text())
        heights = np.fromfile(repository / f"assets/ground/height_{name}.r16", "<u2").reshape(about["count"], -1)
        row, column = (about["north"] - north) / about["step"], (east - about["west"]) / about["step"]
        rows, columns = np.meshgrid(row, column, indexing="ij")
        found = nd.map_coordinates(heights.astype(np.float32), [rows, columns], order=1, cval=np.nan)
        out = np.where(np.isnan(found), out, found * about["scale"] + about["offset"])
    return out


top = np.full(COUNT * COUNT, -np.inf)
for model in MODELS:
    faces = triangles(repository / model)
    longest = np.linalg.norm(faces - np.roll(faces, 1, axis=1), axis=2).max(axis=1)
    parts = np.maximum(np.ceil(longest / SPACING), 1).astype(int)
    for count in np.unique(parts):
        group = faces[parts == count]
        first, second = np.meshgrid(np.arange(count + 1), np.arange(count + 1), indexing="ij")
        inside = first + second <= count
        shares = np.stack([first[inside], second[inside], (count - first - second)[inside]], axis=1) / count
        # a large triangle has many points, so few of them at a time
        for start in range(0, len(group), max(1, 2_000_000 // len(shares))):
            points = np.einsum("pc,tcx->tpx", shares, group[start:start + max(1, 2_000_000 // len(shares))]).reshape(-1, 3)
            column = np.floor((points[:, 0] - WEST) / PIXEL).astype(int)
            row = np.floor((NORTH - points[:, 2]) / PIXEL).astype(int)
            good = (np.minimum(row, column) >= 0) & (np.maximum(row, column) < COUNT)
            np.maximum.at(top, (row * COUNT + column)[good], points[good, 1])
over = np.nan_to_num(top.reshape(COUNT, COUNT) - ground_heights(), nan=0.0, neginf=0.0)
over[over < LOW] = 0.0
broad = nd.grey_opening(over, size=3)
over = np.where(over > broad + THIN, broad, over)
# the room the cameras keep around walls
over = nd.maximum_filter(over, size=3)
modelled, city = over > 0.0, 0
for item in json.loads((repository / "data/airport/buildings.json").read_text())["items"]:
    outline = np.array(item["points"]).reshape(-1, 2)
    if np.hypot(*outline.mean(axis=0)) < MODELLED:
        continue
    shape = shapely.make_valid(Polygon(outline)).buffer(AROUND, join_style="mitre", mitre_limit=2.0)
    west, south, east, north = shape.bounds
    columns = np.arange(max(int((west - WEST) / PIXEL), 0), min(int((east - WEST) / PIXEL) + 1, COUNT))
    rows = np.arange(max(int((NORTH - north) / PIXEL), 0), min(int((NORTH - south) / PIXEL) + 1, COUNT))
    if not len(columns) or not len(rows):
        continue
    place = np.s_[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1]
    inside = shapely.contains_xy(shape, *np.meshgrid(WEST + (columns + 0.5) * PIXEL, NORTH - (rows + 0.5) * PIXEL))
    # a neighbour's walls may reach into the room around these
    if inside.any() and modelled[place][inside].mean() < 0.3:
        over[place][inside] = np.maximum(over[place][inside], float(item["height"]) + ABOVE)
        city += 1
grid = np.minimum(np.ceil(over / STEP), 255).astype(np.uint8)
Image.fromarray(grid, "L").save(repository / "assets/buildings/roofs.png")
print(f"{city} buildings of the city, {np.count_nonzero(grid)} pixels under a roof, highest {grid.max() * STEP} m")
