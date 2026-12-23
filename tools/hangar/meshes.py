"""Small mesh kit: surfaces from grids, smooth normals, and a writer for .glb files.

Body axes while building: x towards the tail, y up, z towards the left wing, in metres.
The file uses Godot's axes: x right, y up, z towards the tail.
"""
import json
import struct

import numpy as np


class Part:
    """One node of the model. Its surfaces are kept apart by material."""

    def __init__(self, name, pivot=(0, 0, 0), parent=None):
        self.name, self.pivot, self.parent, self.surfaces = name, np.array(pivot, float), parent, {}
        self.second = {}  # a second set of picture coordinates, for materials that have one on every sheet

    def add(self, material, points, faces, uv=None, normals=None, crease=None, uv2=None):
        points = np.asarray(points, float)
        faces = np.asarray(faces, int)
        a, b, c = points[faces[:, 0]], points[faces[:, 1]], points[faces[:, 2]]
        faces = faces[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-10]
        if crease is not None:
            points, faces, uv = split_corners(points, faces, uv, crease)
        if normals is None:
            normals = smooth_normals(points, faces)
        uv = np.zeros((len(points), 2)) if uv is None else np.asarray(uv, float)
        self.surfaces.setdefault(material, []).append((points, normals, uv, faces))
        if uv2 is not None:
            self.second.setdefault(material, []).append(np.asarray(uv2, float))

    def grid(self, material, points, uv=None, flip=False, normals=None):
        """A sheet from an array of rows x columns x 3."""
        rows, cols = points.shape[:2]
        i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
        a, b, c, d = (i * cols + j).ravel(), ((i + 1) * cols + j).ravel(), ((i + 1) * cols + j + 1).ravel(), (i * cols + j + 1).ravel()
        faces = np.vstack([np.c_[a, b, c], np.c_[a, c, d]])
        if flip:
            faces = faces[:, ::-1]
        self.add(material, points.reshape(-1, 3), faces, None if uv is None else uv.reshape(-1, 2), None if normals is None else normals.reshape(-1, 3))

    def facing(self, material, points, inside, uv=None):
        """A sheet turned so that it looks away from the points `inside`, one for each row."""
        self.grid(material, points, uv, flip=np.sum(outward(points) * (points[:-1, :-1] - np.asarray(inside)[:-1, None])) < 0)

    def fan(self, material, ring, flip=False, uv=None):
        """A flat or slightly curved cap over a closed ring of points."""
        ring = np.asarray(ring, float)
        n = len(ring)
        points = np.vstack([ring, ring.mean(0)])
        faces = np.array([[k, (k + 1) % n, n] for k in range(n)])
        self.add(material, points, faces[:, ::-1] if flip else faces, None if uv is None else np.vstack([uv, np.mean(uv, 0)]))

    def mirrored(self, name):
        """The same part for the other side of the aircraft."""
        flip = np.array([1.0, 1.0, -1.0])
        other = Part(name, self.pivot * flip, self.parent)
        for material, sheets in self.surfaces.items():
            other.surfaces[material] = [(p * flip, n * flip, uv.copy(), f[:, ::-1].copy()) for p, n, uv, f in sheets]
        return other


def outward(points):
    """The way each cell of a sheet looks with the corner order that Part.grid gives it."""
    a = points[:-1, :-1]
    return np.cross(points[1:, :-1] - a, points[1:, 1:] - a)


def closed(part, pieces, caps=None):
    """A solid from sheets that follow each other round a closed cross-section, row by row. `caps` names what closes its ends."""
    loop = np.concatenate([points for _, points, _ in pieces], 1)
    # the area the outline encloses tells on which side of the sheets the inside lies
    x, y = loop[0, :, 0], loop[0, :, 1]
    area = np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
    step = loop[-1, 0, 2] - loop[0, 0, 2]
    flip = area * step > 0
    for material, points, uv in pieces:
        part.grid(material, points, uv, flip=flip)
    if caps:
        for row, last in ((loop[0], False), (loop[-1], True)):
            keep = np.r_[True, np.linalg.norm(np.diff(row, axis=0), axis=1) > 1e-6]
            ring = row[keep]
            part.add(caps, ring, ears(ring[:, :2], up=(step > 0) == last))


def ears(ring, up):
    """Triangles that fill a simple outline. `up` turns them to look along the third axis."""
    left = list(range(len(ring)))
    x, y = ring[:, 0], ring[:, 1]
    if np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0:
        left.reverse()

    def turn(a, b, c):
        return (ring[b, 0] - ring[a, 0]) * (ring[c, 1] - ring[a, 1]) - (ring[b, 1] - ring[a, 1]) * (ring[c, 0] - ring[a, 0])
    out = []
    while len(left) > 3:
        for k in range(len(left)):
            a, b, c = left[k - 1], left[k], left[(k + 1) % len(left)]
            if turn(a, b, c) > 0 and not any(turn(a, b, q) >= 0 and turn(b, c, q) >= 0 and turn(c, a, q) >= 0 for q in left if q not in (a, b, c)):
                out.append((a, b, c))
                left.pop(k)
                break
        else:
            left.pop(int(np.argmin([abs(turn(left[k - 1], left[k], left[(k + 1) % len(left)])) for k in range(len(left))])))
    out.append(tuple(left))
    faces = np.array(out)
    return faces if up else faces[:, ::-1]


def smooth_normals(points, faces):
    """Area-weighted normals. Corners at the same place share one, so seams do not show."""
    _, same = np.unique(np.round(points, 5), axis=0, return_inverse=True)
    same = same.ravel()
    a, b, c = points[faces[:, 0]], points[faces[:, 1]], points[faces[:, 2]]
    face = np.cross(b - a, c - a)
    total = np.zeros((same.max() + 1, 3))
    for k, (p, q, r) in enumerate(((a, b, c), (b, c, a), (c, a, b))):
        u, v = q - p, r - p
        angle = np.arccos(np.clip((u * v).sum(1) / np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-12), -1, 1))
        size = np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-12)
        np.add.at(total, same[faces[:, k]], face / size * angle[:, None])
    out = total[same]
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def split_corners(points, faces, uv, crease):
    """Gives each group of faces that meet at less than `crease` degrees its own corners, so edges stay sharp."""
    _, same = np.unique(np.round(points, 5), axis=0, return_inverse=True)
    same = same.ravel()
    a, b, c = points[faces[:, 0]], points[faces[:, 1]], points[faces[:, 2]]
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    around = {}
    for f, face in enumerate(faces):
        for k in range(3):
            around.setdefault(same[face[k]], []).append((f, k))
    limit = np.cos(np.radians(crease))
    new_points, new_uv, new_faces = [], [], np.zeros_like(faces)
    for spot, corners in around.items():
        groups = []
        for f, k in corners:
            for group in groups:
                if any(n[f] @ n[g] > limit for g, _ in group):
                    group.append((f, k))
                    break
            else:
                groups.append([(f, k)])
        for g, group in enumerate(groups):
            seen = {}
            for f, k in group:
                old = faces[f, k]
                key = None if uv is None else tuple(np.round(uv[old], 5))
                if key not in seen:
                    seen[key] = len(new_points)
                    new_points.append(points[old] + n[f] * 1e-4 * g)
                    new_uv.append((0, 0) if uv is None else uv[old])
                new_faces[f, k] = seen[key]
    return np.array(new_points), new_faces, np.array(new_uv)


def to_godot(v):
    return np.stack([-v[:, 2], v[:, 1], v[:, 0]], 1)


def write_glb(path, parts, materials):
    """`materials` maps a name to a glTF material dictionary; pictures are added inside Godot instead."""
    blob, views, accessors, meshes, nodes = bytearray(), [], [], [], []
    names = sorted({m for p in parts for m in p.surfaces})

    def store(array, kind, target):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        blob.extend(array.tobytes())
        entry = {"bufferView": len(views) - 1, "componentType": 5125 if array.dtype == np.uint32 else 5126, "count": len(array.ravel()) if kind == "SCALAR" else len(array), "type": kind}
        if kind == "VEC3":
            entry["min"], entry["max"] = array.min(0).tolist(), array.max(0).tolist()
        accessors.append(entry)
        return len(accessors) - 1

    index = {p.name: i for i, p in enumerate(parts)}
    pivots = {p.name: p.pivot for p in parts}
    for part in parts:
        primitives = []
        for material, sheets in part.surfaces.items():
            v, n, uv, f, base = [], [], [], [], 0
            for p, q, t, faces in sheets:
                v.append(p - part.pivot)
                n.append(q)
                uv.append(t)
                f.append(faces + base)
                base += len(p)
            second = {"TEXCOORD_1": store(np.vstack(part.second[material]).astype(np.float32), "VEC2", 34962)} if material in part.second else {}
            primitives.append({
                "attributes": {
                    "POSITION": store(to_godot(np.vstack(v)).astype(np.float32), "VEC3", 34962),
                    "NORMAL": store(to_godot(np.vstack(n)).astype(np.float32), "VEC3", 34962),
                    "TEXCOORD_0": store(np.vstack(uv).astype(np.float32), "VEC2", 34962), **second,
                },
                "indices": store(np.vstack(f).astype(np.uint32).ravel(), "SCALAR", 34963),
                "material": names.index(material),
            })
        place = part.pivot - (pivots[part.parent] if part.parent else 0)
        node = {"name": part.name, "translation": to_godot(place[None])[0].tolist()}
        if primitives:
            meshes.append({"name": part.name, "primitives": primitives})
            node["mesh"] = len(meshes) - 1
        children = [index[q.name] for q in parts if q.parent == part.name]
        if children:
            node["children"] = children
        nodes.append(node)
    roots = [i for i, p in enumerate(parts) if p.parent is None]
    doc = {
        "asset": {"version": "2.0", "generator": "BNA hangar"}, "scene": 0, "scenes": [{"nodes": roots}], "nodes": nodes, "meshes": meshes,
        "materials": [{"name": m, **materials.get(m, {})} for m in names], "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        out.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    return sum(len(f) for p in parts for s in p.surfaces.values() for *_, f in s)
