"""Works out how much of the sky each finished model hides from the ground around it, for the soft shade that makes things stand on it.

Run: /tmp/venv_bpy/bin/python -I tools/workshop/shade.py REPOSITORY
Reads tools/workshop/out/*.glb and the aircraft. Writes assets/kit/shades.png (a sheet of tiles, white where the sky is open), a picture of
its own for each aircraft, and assets/kit/shades.tsv with the piece of ground that each covers. world/kit/ground_shade.gd lays them down.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
from PIL import Image
from scipy.ndimage import gaussian_filter

TILE, LARGE, COLUMNS, RAYS = 96, 224, 8, 24  # points along the side of a tile and of an aircraft's picture, tiles in a row, 24 x 24 rays a point
AIRCRAFT = {"b738": 2.70}  # how far the ground is below the zero line of the standing aircraft, metres, in the middle of its body
# Parts of a jet bridge hang in the air. Metres from their zero point down to the ground, as they stand at a docked bridge.
HIGH = {"bridge_rotunda": 4.2, "bridge_curtain": 4.2, "bridge_jamb": 4.2, "bridge_walk": 4.2, "bridge_tunnel_a": 3.9, "bridge_tunnel_b": 3.5,
        "bridge_tunnel_c": 3.1, "bridge_reach_a": 3.9, "bridge_reach_b": 3.5, "bridge_reach_c": 3.1, "bridge_long_a": 3.9, "bridge_long_b": 3.5,
        "bridge_long_c": 3.1, "bridge_gallery": 4.2, "bridge_cab": 2.65, "bridge_landing": 2.7}
# too thin or too small to matter, or not worth a tile of their own
WITHOUT = ("power_cable", "cone", "bridge_curtain", "bridge_jamb", "bridge_lift", "bridge_stairs", "bridge_board", "bridge_hood", "bridge_wheel",
           "bridge_post", "cobus_door", "fuel_nozzle")
# ... pieces of walls and stations, whose ground is shaded otherwise, and what is inside an aircraft, lies on a belt or hangs from a bridge
WALLS = ("wall_", "bay_", "stop_", "dock_", "hold_", "galley_", "entry_", "air_", "bag_")
REACH = 1.3  # how far the shade reaches beyond the model, as a share of the height of what throws it
KINDS = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}


def triangles(path):
    """All triangles of a GLB file in the model's axes, as three corners each."""
    data = path.read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    doc, blob = json.loads(data[20:20 + size]), data[20 + size + 8:]

    def read(index, width):
        accessor = doc["accessors"][index]
        view = doc["bufferViews"][accessor["bufferView"]]
        start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        return np.frombuffer(blob, KINDS[accessor["componentType"]], accessor["count"] * width, start).reshape(-1, width)

    found = []

    def walk(index, place):
        node = doc["nodes"][index]
        if "matrix" in node:
            place = place @ np.array(node["matrix"]).reshape(4, 4).T
        else:
            x, y, z, w = node.get("rotation", (0, 0, 0, 1))
            turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            own = np.eye(4)
            own[:3, :3] = turn * np.array(node.get("scale", (1, 1, 1)))
            own[:3, 3] = node.get("translation", (0, 0, 0))
            place = place @ own
        if "mesh" in node:
            for part in doc["meshes"][node["mesh"]]["primitives"]:
                corners = read(part["attributes"]["POSITION"], 3) @ place[:3, :3].T + place[:3, 3]
                found.append(corners[read(part["indices"], 1)[:, 0]].reshape(-1, 3, 3))
        for child in node.get("children", ()):
            walk(child, place)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(root, np.eye(4))
    return np.concatenate(found).astype(np.float32)


def shade(corners, floor, size, rng):
    """The share of the sky's light that reaches the ground, on a square grid, and the ground it covers: west, east, front, back."""
    corners = corners - np.array([0, floor, 0], np.float32)
    low, high = corners.reshape(-1, 3).min(0), corners.reshape(-1, 3).max(0)
    # a tall thin thing hides little sky, so the reach follows the smaller of its height and its half width
    more = REACH * min(high[1], 0.5 * max(high[0] - low[0], high[2] - low[2])) + 0.3
    west, east, front, back = low[0] - more, high[0] + more, low[2] - more, high[2] + more
    x, z = np.meshgrid(west + (np.arange(size) + 0.5) / size * (east - west), front + (np.arange(size) + 0.5) / size * (back - front))
    spots = np.stack([x, np.full_like(x, 0.004), z], -1).reshape(-1, 3)
    scene = rtcore_scene.EmbreeScene()
    TriangleMesh(scene, corners)
    open_sky = np.zeros(len(spots))
    for ring in range(RAYS):
        for step in range(RAYS):
            # as many rays to a piece of sky as it gives light to flat ground
            u, turn = (ring + rng.random(len(spots))) / RAYS, (step + rng.random(len(spots))) / RAYS * 2 * np.pi
            flat = np.sqrt(u)
            ways = np.stack([flat * np.cos(turn), np.sqrt(1 - u), flat * np.sin(turn)], -1)
            open_sky += scene.run(spots.astype(np.float32), ways.astype(np.float32), query="OCCLUDED") == -1
    picture = gaussian_filter((open_sky / RAYS ** 2).reshape(size, size), 0.5, mode="nearest")
    # nothing may show where a tile ends
    edge = np.minimum(np.arange(size), np.arange(size)[::-1]) / (size * 0.12)
    soft = np.clip(np.minimum.outer(edge, edge), 0, 1)
    return 1 - (1 - picture) * (soft * soft * (3 - 2 * soft)), (west, east, front, back)


def main():
    repository = Path(sys.argv[1]).resolve()
    rng = np.random.default_rng(3)
    models = sorted((repository / "tools/workshop/out").glob("*.glb"))
    jobs = [(p.stem, p, -HIGH.get(p.stem, 0.0)) for p in models if p.stem not in WITHOUT and not p.stem.startswith(WALLS)]
    sheet = np.full((TILE * -(-len(jobs) // COLUMNS), TILE * COLUMNS), 255, np.uint8)
    rows = []

    def note(name, picture, ground, row, column):
        rows.append("\t".join([name, str(column), str(row)] + [f"{x:.3f}" for x in ground]))
        print(f"{name}: darkest {picture.min():.2f}, {ground[1] - ground[0]:.1f} x {ground[3] - ground[2]:.1f} m", flush=True)

    for number, (name, path, floor) in enumerate(jobs):
        picture, ground = shade(triangles(path), floor, TILE, rng)
        row, column = divmod(number, COLUMNS)
        sheet[row * TILE:(row + 1) * TILE, column * TILE:(column + 1) * TILE] = np.round(picture * 255)
        note(name, picture, ground, row, column)
    Image.fromarray(sheet).save(repository / "assets/kit/shades.png")
    for name, down in AIRCRAFT.items():
        picture, ground = shade(triangles(repository / f"assets/aircraft/{name}/{name}.glb"), -down, LARGE, rng)
        Image.fromarray(np.round(picture * 255).astype(np.uint8)).save(repository / f"assets/kit/shade_{name}.png")
        note(name, picture, ground, 0, 0)
    head = ["# The ground on which each finished model hides some of the sky, counted from its zero point, and its tile in shades.png."
            " Aircraft have a picture of their own. Made by tools/workshop/shade.py; do not edit.",
            "model\tcolumn\trow\tleft [m]\tright [m]\tfront [m]\tback [m]"]
    (repository / "assets/kit/shades.tsv").write_text("\n".join(head + rows) + "\n")


main()
