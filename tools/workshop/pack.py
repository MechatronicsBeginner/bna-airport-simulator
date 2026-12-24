"""Adds simpler versions for the distance to finished models and packs them for the game.

Run: /tmp/venv_bpy/bin/python tools/workshop/pack.py REPOSITORY GODOT MODEL...
Reads tools/workshop/out/MODEL.glb and writes assets/kit/MODEL.res with the help of pack.gd. No MODEL means all of them.
assets/kit/sizes.tsv tells other tools how much room every model needs.

Godot's own importer cannot simplify these models: every face has its own place on the wear map, so nearly every corner is a seam that
it must keep. Here the shape is simplified as if it had no seams, and every triangle that is left takes its look from the original
surface nearest to it.
"""
import json
import struct
import subprocess
import sys
from pathlib import Path

import meshoptimizer
import numpy as np
from PIL import Image, ImageDraw
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

# how far a simpler version may be off, in metres; each must save at least this share of the triangles of the one before
ERRORS = (0.003, 0.007, 0.015, 0.03, 0.06, 0.12, 0.25, 0.5)
WORTH = 0.25
# a model of many small parts would fade away although it is big as a whole: this share of its outline must stay
OUTLINE = 0.85
# thin posts and tyres would melt: a part that loses more than this share of its surface keeps the shape it had one step before
MELTED = 0.45
# simpler versions wait a little longer than their error in shape asks for, because their shading is off as well
PATIENCE = 1.4
SAMPLES = 150_000
# cosines: faces that belong to one rounded surface, faces in one plane, and original normals that still fit; from this area in square
# metres on a triangle counts as part of a plate, where the eye sees every wrong shade
ROUND, LEVEL, FITS, FITS_PLATE, PLATE = 0.64, 0.9986, 0.88, 0.99, 0.004


def read(path):
    """The numbers of every material of a .glb written by bench.write()."""
    raw = open(path, "rb").read()
    size = struct.unpack("<I", raw[12:16])[0]
    head, blob = json.loads(raw[20:20 + size]), raw[28 + size:]

    def numbers(index):
        a = head["accessors"][index]
        kind = {5126: np.float32, 5125: np.uint32}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        flat = np.frombuffer(blob, kind, a["count"] * wide, head["bufferViews"][a["bufferView"]]["byteOffset"])
        return flat.reshape(-1, wide).copy() if wide > 1 else flat.reshape(-1, 3).astype(np.int64)

    names = {"position": "POSITION", "normal": "NORMAL", "map": "TEXCOORD_0", "pattern": "TEXCOORD_1", "color": "COLOR_0"}
    out = {}
    for primitive in head["meshes"][0]["primitives"]:
        d = {ours: numbers(primitive["attributes"][theirs]) for ours, theirs in names.items()}
        d["triangles"] = numbers(primitive["indices"])
        out[head["materials"][primitive["material"]]["name"]] = d
    return out


def pieces(count, triangles):
    """A number for every corner: which connected piece of the mesh it belongs to."""
    a = np.concatenate([triangles[:, 0], triangles[:, 1]])
    b = np.concatenate([triangles[:, 1], triangles[:, 2]])
    return connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), (count, count)), directed=False)[1]


def normals_of(points, triangles):
    n = np.cross(points[triangles[:, 1]] - points[triangles[:, 0]], points[triangles[:, 2]] - points[triangles[:, 0]])
    size = np.linalg.norm(n, axis=1)
    return n / np.maximum(size, 1e-20)[:, None], size / 2


def outline(points, triangles, box):
    """How many cells the shape covers seen from the front, the side and above."""
    count, cell = 0, max((box[1] - box[0]).max() / 96, 1e-6)
    flat = (points - box[0]) / cell
    for a, b in ((0, 1), (0, 2), (1, 2)):
        canvas = Image.new("1", (100, 100))
        pen = ImageDraw.Draw(canvas)
        for tri in flat[:, (a, b)][triangles]:
            pen.polygon([tuple(q) for q in tri], fill=1, outline=1)
        count += int(np.asarray(canvas).sum())
    return count


class Surface:
    """The original surface, to look up what a simpler triangle should look like."""

    APART = 10.0  # metres between two parts in the look-up, so that a tyre never takes the look of its rim

    def __init__(self, d, part):
        """`part` numbers the connected part that every original triangle belongs to."""
        self.d, self.t = d, d["triangles"]
        p = d["position"].astype(float)
        self.p = p
        self.normal, area = normals_of(p, self.t)
        rng = np.random.default_rng(1)
        # points on the surface, at least one for each triangle, more on big ones
        share = np.maximum(1, np.round(area / max(area.sum(), 1e-12) * SAMPLES)).astype(int)
        self.owner = np.repeat(np.arange(len(self.t)), share)
        w = rng.random((len(self.owner), 2))
        w = np.where(w.sum(1, keepdims=True) > 1, 1 - w, w)
        a, b, c = (p[self.t[self.owner, k]] for k in range(3))
        self.tree = cKDTree(np.c_[a + (b - a) * w[:, :1] + (c - a) * w[:, 1:], part[self.owner] * self.APART])
        self.area = area
        # the patches of the wear map, so that nothing is read from a neighbour's patch
        patch = pieces(len(p), self.t)
        low = np.full((patch.max() + 1, 2), np.inf)
        high = -low
        np.minimum.at(low, patch, d["map"])
        np.maximum.at(high, patch, d["map"])
        self.low, self.high = low[patch[self.t[:, 0]]], high[patch[self.t[:, 0]]]

    def dress(self, corners, part):
        """Normals, map places, patterns and colours for loose triangles (count, 3, 3) of these parts."""
        n, _ = normals_of(corners.reshape(-1, 3), np.arange(len(corners) * 3).reshape(-1, 3))
        middle = corners.mean(1)
        far, near = self.tree.query(np.c_[middle, part * self.APART], k=24)
        near = self.owner[np.minimum(near, len(self.owner) - 1)]
        # the nearest original that looks the same way; big ones give steadier directions than slivers
        cost = far + (1 - (self.normal[near] * n[:, None]).sum(2)) * 0.25 - np.minimum(np.sqrt(self.area[near]), 0.05) * 0.2
        pick = near[np.arange(len(near)), cost.argmin(1)]
        t = self.t[pick]
        a, b, c = (self.p[t[:, k]] for k in range(3))
        e1, e2 = b - a, c - a
        d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
        room = np.maximum(d11 * d22 - d12 * d12, 1e-16)
        out = {k: np.zeros((len(corners), 3, w)) for k, w in (("map", 2), ("pattern", 2))}
        for k in range(3):
            r = corners[:, k] - a
            r1, r2 = (r * e1).sum(1), (r * e2).sum(1)
            v, w = (d22 * r1 - d12 * r2) / room, (d11 * r2 - d12 * r1) / room
            for name in out:
                q = self.d[name].astype(float)
                out[name][:, k] = q[t[:, 0]] + (q[t[:, 1]] - q[t[:, 0]]) * v[:, None] + (q[t[:, 2]] - q[t[:, 0]]) * w[:, None]
            out["map"][:, k] = np.clip(out["map"][:, k], self.low[pick], self.high[pick])
        out["color"] = np.repeat(self.d["color"][t[:, 0]][:, None], 3, 1)
        out["flat"] = np.repeat(n[:, None], 3, 1)
        return out


def pairs(start, of):
    """Every number of the lists `of`, next to the place in `of` that asked for it. List v runs from start[v] to start[v + 1]."""
    many = start[of + 1] - start[of]
    asked = np.repeat(np.arange(len(of)), many)
    return asked, np.arange(len(asked)) - np.repeat(np.cumsum(many) - many, many) + np.repeat(start[of], many)


def smooth(place, triangles, flat, original, start):
    """Normals (count, 3, 3) for a simpler surface. `original` are the normals of the full one, sorted by place, list v from start[v] on.

    An original normal stays where it fits. Where a rounded edge has shrunk to nothing its normals lean out of the big faces beside it, which
    would then be shaded like cushions, so there the normal comes from the simpler faces themselves.
    """
    corner = triangles.ravel()
    face = np.repeat(np.arange(len(triangles)), 3)
    area = normals_of(place, triangles)[1]
    order = np.argsort(corner, kind="stable")
    first = np.searchsorted(corner[order], np.arange(len(place) + 1))
    here, there = pairs(first, corner)
    there = face[order[there]]
    near = (flat[face[here]] * flat[there]).sum(1) > ROUND
    here, there = here[near], there[near]
    own = np.stack([np.bincount(here, flat[there, k] * area[there], len(corner)) for k in range(3)], 1)
    own /= np.maximum(np.linalg.norm(own, axis=1), 1e-20)[:, None]
    level = ((own * flat[face]).sum(1) > LEVEL) & (area[face] > PLATE)
    here, there = pairs(start, corner)
    fit = (original[there] * own[here]).sum(1)
    best = np.lexsort((-fit, here))
    best = best[np.unique(here[best], return_index=True)[1]]
    keep = fit[best] > np.where(level, FITS_PLATE, FITS)
    own[keep] = original[there[best[keep]]]
    return own.reshape(-1, 3, 3)


def simpler(d, name):
    """Adds corners to the numbers of a surface and returns the triangle lists of its simpler versions with their errors."""
    p, t = d["position"], d["triangles"]
    place, weld = np.unique(np.round(p, 5), axis=0, return_inverse=True)
    weld = weld.ravel()
    joined = weld[t]
    whole = (joined[:, 0] != joined[:, 1]) & (joined[:, 1] != joined[:, 2]) & (joined[:, 0] != joined[:, 2])
    joined = joined[whole]
    piece = pieces(len(place), joined)
    low, high = np.full((piece.max() + 1, 3), np.inf), np.full((piece.max() + 1, 3), -np.inf)
    np.minimum.at(low, piece, place)
    np.maximum.at(high, piece, place)
    size = np.linalg.norm(high - low, axis=1)
    parts = len(size)
    full = np.bincount(piece[joined[:, 0]], normals_of(place, joined)[1], parts)
    look, levels, last, current = Surface(d, piece[weld[t[:, 0]]]), [], len(t), joined
    box = np.stack([place.min(0), place.max(0)])
    covered = outline(place, joined, box)
    # corners at one place, to find the original normal that fits a simpler triangle best
    order = np.argsort(weld, kind="stable")
    start = np.searchsorted(weld[order], np.arange(len(place) + 1))
    for error in ERRORS:
        left = joined[size[piece[joined[:, 0]]] > error * 2.0]
        if len(left) and name == "body":
            room = np.zeros(left.size, np.uint32)
            count = meshoptimizer.simplify(room, left.astype(np.uint32).ravel(), place.astype(np.float32), target_index_count=0, target_error=error,
                                           options=meshoptimizer.SIMPLIFY_ERROR_ABSOLUTE | meshoptimizer.SIMPLIFY_PRUNE)
            left = room[:count].astype(np.int64).reshape(-1, 3)
            of, before = piece[left[:, 0]], piece[current[:, 0]]
            melted = np.bincount(of, normals_of(place, left)[1], parts) < full * (1 - MELTED)
            melted &= size > error * 2.0
            left = np.concatenate([left[~melted[of]], current[melted[before]]])
            current = left
        if len(left) > last * (1 - WORTH):
            continue
        if name == "body" and outline(place, left, box) < covered * OUTLINE:
            break
        last = len(left)
        if last == 0:
            levels.append((error, np.zeros((0, 3), np.int64)))
            break
        corners = place[left].astype(float)
        dress = look.dress(corners, piece[left[:, 0]])
        normal = smooth(place, left, dress["flat"][:, 0], d["normal"][order], start)
        rows = np.concatenate([np.round(corners, 5), np.round(normal, 3), np.round(dress["map"], 5), np.round(dress["pattern"], 4),
                               np.round(dress["color"], 4)], 2).reshape(-1, 14)
        rows, back = np.unique(rows, axis=0, return_inverse=True)
        first = len(d["position"])
        for key, (a, b) in {"position": (0, 3), "normal": (3, 6), "map": (6, 8), "pattern": (8, 10), "color": (10, 14)}.items():
            d[key] = np.concatenate([d[key], rows[:, a:b].astype(np.float32)])
        levels.append((error, back.reshape(-1, 3) + first))
    return levels


def on_wheels(d, lists, notes):
    """For every corner the middle and radius of the wheel it turns with, or zeros. A negative radius steers."""
    place, out = d["position"], np.zeros((len(d["position"]), 4), "<f2")
    piece = pieces(len(place), np.concatenate(lists))
    middles = [(w["middle"][0], w["middle"][2], -w["middle"][1]) for w in notes["wheels"]]
    first = min(m[2] for m in middles)
    for middle, w in zip(middles, notes["wheels"]):
        inside = np.abs(place[:, 0] - middle[0]) <= w["width"] / 2 + 0.03
        inside &= np.hypot(place[:, 1] - middle[1], place[:, 2] - middle[2]) <= w["radius"] * 1.01 + 0.004
        # only what lies inside with all its corners belongs to the wheel
        mine = inside & (np.bincount(piece, ~inside, piece.max() + 1) == 0)[piece]
        steers = notes["steers"] and first < 0 and middle[2] < first + 0.01
        out[mine] = (*middle, -w["radius"] if steers else w["radius"])
    return out


def pack(path, target):
    """Writes one line of JSON and then plain numbers, for pack.gd."""
    head, chunks, said = [], [], []
    file = path.with_suffix(".wheels.json")
    notes = json.loads(file.read_text()) if file.exists() else {"wheels": []}
    for name, d in read(path).items():
        full = d["triangles"]
        levels = simpler(d, name)
        # Godot counts corners the other way round
        lists = [full[:, ::-1]] + [t[:, ::-1] for _, t in levels]
        head.append({"name": name, "corners": len(d["position"]), "triangles": [len(t) for t in lists], "errors": [e * PATIENCE for e, _ in levels]})
        # Godot cuts colours down to 256 steps; the middle of a step stays what it is, and the last one says what a part is made of
        d["color"] = (np.floor(np.clip(d["color"], 0.0, 1.0) * 255.0 + 1e-3) + 0.5) / 255.0
        for key in ("position", "normal", "map", "pattern", "color"):
            chunks.append(d[key].astype("<f4").tobytes())
        head[-1]["wheels"] = bool(name == "body" and notes["wheels"])
        if head[-1]["wheels"]:
            chunks.append(on_wheels(d, lists, notes).tobytes())
        chunks += [t.astype("<i4").tobytes() for t in lists]
        said.append(name + " " + " ".join([str(len(full))] + [f"{len(t)}@{e:g}" for e, t in levels]))
    with open(target, "wb") as file:
        file.write(json.dumps(head).encode() + b"\n" + b"".join(chunks))
    print(path.stem, "|", " | ".join(said), flush=True)
    corners = read(path)["body"]["position"]
    return corners.min(0), corners.max(0)


def note_sizes(file, found):
    """Keeps the lines of models that were not packed this time."""
    rows = {}
    if file.exists():
        rows = {line.split("\t")[0]: line for line in file.read_text().splitlines()[2:]}
    for name, (low, high) in found.items():
        rows[name] = "\t".join([name] + [f"{x:.3f}" for x in (-low[2], high[2], -low[0], high[0], high[1])])
    head = ["# How far every model reaches from its zero point. Made by tools/workshop/pack.py; do not edit.",
            "model\tfront [m]\tback [m]\tleft [m]\tright [m]\tup [m]"]
    file.write_text("\n".join(head + [rows[k] for k in sorted(rows)]) + "\n")


def main():
    repository, godot = Path(sys.argv[1]).resolve(), sys.argv[2]
    out = repository / "tools/workshop/out"
    names = sys.argv[3:] or sorted(p.stem for p in out.glob("*.glb"))
    note_sizes(repository / "assets/kit/sizes.tsv", {name: pack(out / f"{name}.glb", out / f"{name}.kit") for name in names})
    subprocess.run([godot, "--headless", "--path", str(repository), "--script", "res://tools/workshop/pack.gd", "--", *names], check=True,
                   stdout=subprocess.DEVNULL)


main()
