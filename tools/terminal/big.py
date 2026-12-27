"""Large shapes with their real light: roofs, halls, decks and garages of the terminal.

Places are metres east, north and up (0 = 599 ft). The written file has the engine's axes: x east, y up, z south.

Every surface is cut into pieces of a few metres, and every corner knows how much light reaches it (light.py). Vertex data, read by
world/buildings/big.gdshader:
  UV     metres along the surface, metres across it
  UV2    a size for the pattern (joint width * 10, then two digits for joint height * 10), and the kind of surface
  COLOR  paint, and in alpha the square root of the light that reaches the corner, against an open field
"""
import json
import struct

import mapbox_earcut
import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient

import signs

# The same list in the same order as in world/buildings/big.gdshader.
KINDS = ["paint", "panel", "seam", "membrane", "concrete", "asphalt", "slats", "steel", "lamp", "skylight", "glazing", "fins", "pavers",
         "plants", "dark", "brick", "gates", "tall", "soil", "rock", "low"]
MATERIALS = ["big", "glass", "label", "turf"]
# how far the shape may be off when corners are left out, in metres, and what an error of 1 in the light is worth in metres
THIN, LIGHT_COUNTS = 0.004, 0.16


def joints(width, height=0.0):
    """The number that tells the shader how far apart the joints of a surface are, in metres."""
    return round(width * 10) * 100 + round(height * 10)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def polygons(shape, least=0.01):
    return [g for g in getattr(shape, "geoms", [shape]) if g.geom_type == "Polygon" and g.area > least]


def rings(shape):
    """Outer ring counterclockwise, holes clockwise, without the repeated last corner."""
    shape = orient(shape, 1.0)
    return [np.array(r.coords[:-1])[:, :2] for r in [shape.exterior, *shape.interiors]]


def at(value, points):
    """A height that is a number, one number for each point, or a function of east and north."""
    points = np.asarray(points, float)
    if callable(value):
        return np.asarray(value(points[:, 0], points[:, 1]), float) * np.ones(len(points))
    return np.asarray(value, float) * np.ones(len(points))


class Part:
    """One surface of one kind."""

    def __init__(self, points, normals, uv, faces, kind, color, size, fine, material):
        self.points, self.normals, self.uv = (np.asarray(a, float) for a in (points, normals, uv))
        self.faces = np.asarray(faces, int).reshape(-1, 3)
        self.kind, self.size, self.fine, self.material = kind, size, fine, material
        self.color = np.broadcast_to(np.asarray(color, float), (len(self.points), 3)).copy()
        self.light = None
        # every triangle faces the way of its corners' normals
        a, b, c = (self.points[self.faces[:, k]] for k in range(3))
        wrong = np.einsum("ij,ij->i", np.cross(b - a, c - a), self.normals[self.faces].sum(1)) < 0
        self.faces[wrong] = self.faces[wrong][:, [0, 2, 1]]
        size_of = np.linalg.norm(np.cross(b - a, c - a), axis=1)
        self.faces = self.faces[size_of > 1e-7]

    def refine(self):
        """Halves every edge that is longer than `fine`. Neighbours split the same edge the same way, so no cracks open."""
        while len(self.faces):
            f = self.faces
            ends = np.sort(np.stack([f, np.roll(f, -1, 1)], -1), -1)  # edges a-b, b-c, c-a
            long = np.linalg.norm(self.points[ends[..., 0]] - self.points[ends[..., 1]], axis=-1) > self.fine
            if not long.any():
                return
            pairs, where = np.unique(ends[long], axis=0, return_inverse=True)
            first = len(self.points)
            for name in ("points", "normals", "uv", "color"):
                values = getattr(self, name)
                middle = (values[pairs[:, 0]] + values[pairs[:, 1]]) / 2
                setattr(self, name, np.concatenate([values, unit(middle) if name == "normals" else middle]))
            new = np.full(long.shape, -1)
            new[long] = first + where.reshape(-1)
            count = long.sum(1)
            out = [f[count == 0]]
            if (count == 3).any():
                (a, b, c), (x, y, z) = f[count == 3].T, new[count == 3].T
                out += [np.stack(t, 1) for t in ((a, x, z), (x, b, y), (z, y, c), (x, y, z))]
            for k in range(3):
                here = (count == 1) & long[:, k]
                a, b, c = (f[here][:, (k + s) % 3] for s in range(3))
                x = new[here][:, k]
                out += [np.stack((a, x, c), 1), np.stack((x, b, c), 1)]
                here = (count == 2) & ~long[:, k]  # the edge a-b stays whole
                a, b, c = (f[here][:, (k + s) % 3] for s in range(3))
                y, z = new[here][:, (k + 1) % 3], new[here][:, (k + 2) % 3]
                out.append(np.stack((z, y, c), 1))
                p = self.points
                short = np.linalg.norm(p[a] - p[y], axis=1) < np.linalg.norm(p[b] - p[z], axis=1)
                out += [np.stack((a, b, y), 1)[short], np.stack((a, y, z), 1)[short],
                        np.stack((a, b, z), 1)[~short], np.stack((b, y, z), 1)[~short]]
            self.faces = np.concatenate(out)


class Big:
    """Collects the surfaces of one node of the written file."""

    def __init__(self, name):
        self.name, self.parts = name, []

    def add(self, points, normals, uv, faces, kind, color, size=0, fine=3.0, material="big"):
        part = Part(points, normals, uv, faces, kind, color, size, fine, material)
        if len(part.faces):
            self.parts.append(part)

    def grid(self, points, kind, color, size=0, down=False, fine=6.0, uv=None, material="big", towards=None):
        """A bent sheet given as rows of points. `down` turns its face to the ground, `towards` to a side (east, north)."""
        points = np.asarray(points, float)
        rows, columns = points.shape[:2]
        across, along = np.gradient(points, axis=0), np.gradient(points, axis=1)
        normals = unit(np.cross(along, across))
        if (normals[..., 2].mean() < 0) != down if towards is None else (normals[..., :2] @ np.asarray(towards)).mean() < 0:
            normals = -normals
        if uv is None:
            run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points[rows // 2], axis=0), axis=1))])
            rise = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points[:, columns // 2], axis=0), axis=1))])
            uv = np.stack(np.meshgrid(run, rise), -1)
        index = np.arange(rows * columns).reshape(rows, columns)
        a, b, c, d = index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]
        faces = np.concatenate([np.stack((a, b, c), -1).reshape(-1, 3), np.stack((a, c, d), -1).reshape(-1, 3)])
        self.add(points.reshape(-1, 3), normals.reshape(-1, 3), np.reshape(uv, (-1, 2)), faces, kind, color, size, fine, material)

    def flat(self, shape, height, kind, color, size=0, down=False, turn=0.0, fine=3.0, material="big"):
        """A level or gently sloping sheet over an outline with holes. `turn` lays the pattern along a direction, in radians from east."""
        for part in polygons(shape):
            rs = rings(part)
            corners = np.vstack(rs)
            faces = mapbox_earcut.triangulate_float64(corners, np.cumsum([len(r) for r in rs]).astype(np.uint32)).reshape(-1, 3)
            c, s = np.cos(turn), np.sin(turn)
            uv = np.stack([corners[:, 0] * c + corners[:, 1] * s, corners[:, 1] * c - corners[:, 0] * s], 1)
            normal = (0, 0, -1.0 if down else 1.0)
            flat_points = np.c_[corners, np.zeros(len(corners))]
            before = len(self.parts)
            self.add(flat_points, np.tile(normal, (len(corners), 1)), uv, faces, kind, color, size, fine, material)
            if len(self.parts) > before:
                sheet = self.parts[-1]
                if callable(height):
                    sheet.refine()
                sheet.points[:, 2] = at(height, sheet.points)

    def wall(self, path, low, high, kind, color, size=0, closed=False, fine=3.0, start=0.0, floor=None, material="big"):
        """Upright faces along a path, looking to its right. Heights may change along the way. Gentle bends are shaded round."""
        path = np.asarray(path, float)[:, :2]
        if closed:
            path = np.vstack([path, path[:1]])
        keep = np.r_[True, np.linalg.norm(np.diff(path, axis=0), axis=1) > 0.02]
        path = path[keep]
        if len(path) < 2:
            return
        lows, highs = at(low, path), at(high, path)
        floor = float(lows.min()) if floor is None else floor
        ways = unit(np.diff(path, axis=0))
        sides = np.stack([ways[:, 1], -ways[:, 0]], 1)
        run = start + np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        count = len(ways)
        for k in range(count):
            normals = [sides[k], sides[k]]
            for end, other in ((0, k - 1), (1, k + 1)):
                if closed:
                    other %= count
                if 0 <= other < count and ways[k] @ ways[other] > 0.94:
                    normals[end] = unit(sides[k] + sides[other])
            (ax, ay), (bx, by) = path[k], path[k + 1]
            points = [(ax, ay, lows[k]), (bx, by, lows[k + 1]), (bx, by, highs[k + 1]), (ax, ay, highs[k])]
            uv = [(run[k], lows[k] - floor), (run[k + 1], lows[k + 1] - floor), (run[k + 1], highs[k + 1] - floor), (run[k], highs[k] - floor)]
            turned = [(*normals[j], 0.0) for j in (0, 1, 1, 0)]
            self.add(points, turned, uv, [(0, 1, 2), (0, 2, 3)], kind, color, size, fine, material)

    def round(self, shape, low, high, kind, color, size=0, inwards=False, fine=3.0, floor=None, material="big"):
        """Walls round an outline and its holes, looking out, or into it."""
        for part in polygons(shape):
            for ring in rings(part):
                self.wall(ring[::-1] if inwards else ring, low, high, kind, color, size, True, fine, 0.0, floor, material)

    def prism(self, shape, low, high, kind, color, size=0, top=None, bottom=False, turn=0.0, fine=3.0):
        """A body with upright sides. `top` is the kind, colour and joint size of its roof, when that is another surface."""
        self.round(shape, low, high, kind, color, size, fine=fine)
        roof = (kind, color, size) if top is None else top
        self.flat(shape, high, roof[0], roof[1], roof[2] if len(roof) > 2 else 0, turn=turn, fine=fine)
        if bottom:
            self.flat(shape, low, kind, color, size, down=True, turn=turn, fine=fine)

    def block(self, middle, way, length, width, low, high, kind, color, size=0, bottom=True, fine=3.0):
        """A box that lies along `way` (east, north)."""
        way = unit(way)
        side = np.array([-way[1], way[0]])
        middle = np.asarray(middle, float)
        corners = [middle + way * length / 2 * a + side * width / 2 * b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.prism(Polygon(corners), low, high, kind, color, size, bottom=bottom, turn=np.arctan2(way[1], way[0]), fine=fine)

    def sweep(self, path, profile, kind, color, size=0, closed=False, open_profile=False, smooth=False, caps=True, fine=3.0, material="big"):
        """Drags an outline along a path. The outline is given as metres to the right of the way and metres up, counterclockwise when
        seen along the way from behind... its outside is on its right."""
        path = np.asarray(path, float)
        profile = np.asarray(profile, float)
        count = len(path)
        ahead = np.roll(path, -1, 0) - path
        ways = unit(ahead[:, :2])
        before = np.roll(ways, 1, 0)
        if not closed:
            ways[-1] = before[-1]
            before[0] = ways[0]
        middle = unit(ways + before)
        stretch = 1.0 / np.clip(np.einsum("ij,ij->i", middle, ways), 0.3, 1.0)
        right = np.stack([middle[:, 1], -middle[:, 0]], 1) * stretch[:, None]
        steps = np.linalg.norm(np.diff(path, axis=0), axis=1)
        run = np.r_[0, np.cumsum(steps)]
        order = np.arange(count) if not closed else np.r_[np.arange(count), 0]
        run = run if not closed else np.r_[run, run[-1] + np.linalg.norm(path[0] - path[-1])]
        corners = len(profile)
        sides = corners - 1 if open_profile else corners
        edge = np.roll(profile, -1, 0) - profile
        outs = unit(np.stack([edge[:, 1], -edge[:, 0]], 1))
        girth = np.r_[0, np.cumsum(np.linalg.norm(edge, axis=1))]
        spots = path[order][:, None, :] + np.concatenate([right[order][:, None, :] * profile[None, :, :1],
                                                          np.broadcast_to(profile[None, :, 1:], (len(order), corners, 1))], -1)
        flat_right = unit(right)[order]
        for k in range(sides):
            j = (k + 1) % corners
            pair = [outs[k], outs[k]]
            if smooth:
                pair = [unit(outs[k] + outs[k - 1]) if k or not open_profile else outs[k],
                        unit(outs[k] + outs[j]) if j != corners - 1 or not open_profile else outs[k]]
            points = np.stack([spots[:, k], spots[:, j]], 0)
            normals = np.stack([np.c_[flat_right * n[0], np.full(len(order), n[1])] for n in pair], 0)
            uv = np.stack([np.stack([run, np.full(len(order), girth[k])], 1), np.stack([run, np.full(len(order), girth[k + 1])], 1)], 0)
            index = np.arange(2 * len(order)).reshape(2, -1)
            a, b, c, d = index[0, :-1], index[0, 1:], index[1, 1:], index[1, :-1]
            self.add(points.reshape(-1, 3), normals.reshape(-1, 3), uv.reshape(-1, 2),
                     np.concatenate([np.stack((a, b, c), -1), np.stack((a, c, d), -1)]), kind, color, size, fine, material)
        if caps and not closed and not open_profile:
            faces = mapbox_earcut.triangulate_float64(profile, np.array([corners], np.uint32)).reshape(-1, 3)
            for end, sign in ((0, -1.0), (-1, 1.0)):
                normal = (*(ways[end] * sign), 0.0)
                self.add(spots[end], np.tile(normal, (corners, 1)), profile, faces, kind, color, size, fine, material)

    def sign(self, name, middle, way, wide, high):
        """A printed board from signs.py. It is read from the right of `way`; `middle` is its place (east, north), `high` the middle's height."""
        u0, v0, u1, v1, shape = signs.place(name)
        a, b = (np.asarray(middle, float) + unit(way) * wide / 2 * s for s in (-1, 1))
        low, top = high - wide * shape / 2, high + wide * shape / 2
        out = (unit(way)[1], -unit(way)[0], 0.0)
        # red says how many versions of a label there are
        self.add([(*a, low), (*b, low), (*b, top), (*a, top)], [out] * 4, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)], [(0, 1, 2), (0, 2, 3)],
                 "paint", (1.0 / 255.0, 0.0, 0.0), material="label")

    def bar(self, start, end, radius, kind, color, sides=16, other=None, caps=True, fine=3.0):
        """A round bar between two places. `other` is the radius at its end."""
        start, end = np.asarray(start, float), np.asarray(end, float)
        axis = unit(end - start)
        helper = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u = unit(np.cross(axis, helper))
        v = np.cross(axis, u)
        turn = np.linspace(0, 2 * np.pi, sides + 1)
        out = np.cos(turn)[:, None] * u + np.sin(turn)[:, None] * v
        radii = (radius, radius if other is None else other)
        length = np.linalg.norm(end - start)
        points = np.concatenate([start + out * radii[0], end + out * radii[1]])
        uv = np.concatenate([np.stack([turn * radius, np.zeros(sides + 1)], 1), np.stack([turn * radius, np.full(sides + 1, length)], 1)])
        k = np.arange(sides)
        n = sides + 1
        faces = np.concatenate([np.stack((k, k + 1, k + 1 + n), 1), np.stack((k, k + 1 + n, k + n), 1)])
        self.add(points, np.concatenate([out, out]), uv, faces, kind, color, 0, fine)
        if caps:
            fan = np.stack((np.zeros(sides - 2, int), np.arange(1, sides - 1), np.arange(2, sides)), 1)
            for place, r, way in ((start, radii[0], -axis), (end, radii[1], axis)):
                self.add(place + out[:-1] * r, np.tile(way, (sides, 1)), out[:-1, :2] * r, fan, kind, color, 0, fine)

    def turned(self, place, outline, kind, color, sides=24, fine=3.0):
        """A round body on an upright axis: rings of radius and height, from the foot to the top."""
        outline = np.asarray(outline, float)
        turn = np.linspace(0, 2 * np.pi, sides + 1)
        for (r0, h0), (r1, h1) in zip(outline[:-1], outline[1:]):
            slope = unit(np.array([h1 - h0, -(r1 - r0)]))
            ring = np.stack([np.cos(turn), np.sin(turn)], 1)
            points = np.concatenate([np.c_[place + ring * r, np.full(len(turn), h)] for r, h in ((r0, h0), (r1, h1))])
            normals = np.tile(np.c_[ring * slope[0], np.full(len(turn), slope[1])], (2, 1))
            around = max(r0, r1)
            uv = np.concatenate([np.stack([turn * around, np.full(len(turn), h)], 1) for h in (h0, h1)])
            k, n = np.arange(sides), sides + 1
            self.add(points, normals, uv, np.concatenate([np.stack((k, k + 1, k + 1 + n), 1), np.stack((k, k + 1 + n, k + n), 1)]),
                     kind, color, 0, fine)


def triangles_of(models, materials=("big",)):
    """All triangles, with the light that their colour throws back (0 to 1)."""
    corners, albedo = [], []
    for model in models:
        for part in model.parts:
            if part.material in materials:
                corners.append(part.points[part.faces])
                albedo.append((np.clip(part.color, 0, 1) ** 2.2)[part.faces].mean((1, 2)))
    return np.concatenate(corners), np.concatenate(albedo)


def thinned(points, looks, light, faces):
    """Leaves out the corners that `refine` made and the light does not need. `looks` holds everything that must stay as it is at a corner.
    Returns the corners that stay and the triangles between them."""
    import ctypes  # here, because the tools that only ask for outlines run without this library

    from meshoptimizer import SIMPLIFY_ERROR_ABSOLUTE, simplifier
    # the Python wrapper forgets to say what this function takes, and then cannot hand over a plain number
    simplify = simplifier.lib.meshopt_simplifyWithAttributes
    simplify.restype = ctypes.c_size_t
    simplify.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p,
                         ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float, ctypes.c_uint, ctypes.c_void_p]
    keys = np.concatenate([np.round(points * 2e3), np.round(looks * 5e2)], 1).astype(np.int64)
    _, first, same = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    faces = same.ravel()[faces]
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    room = np.zeros(faces.size, np.uint32)
    count = simplifier.simplify_with_attributes(
        room, faces.astype(np.uint32).ravel(), (points[first] - points.mean(0)).astype(np.float32), np.ascontiguousarray(light[first][:, None], np.float32),
        np.array([LIGHT_COUNTS], np.float32), target_index_count=0, target_error=THIN, options=SIMPLIFY_ERROR_ABSOLUTE)
    kept = room[:count].reshape(-1, 3).astype(np.int64)
    used, kept = np.unique(kept, return_inverse=True)
    return first[used], kept.reshape(-1, 3)


def write(path, models):
    """One file with a node for each model."""
    blob, views, accessors, meshes, nodes = bytearray(), [], [], [], []

    def store(array, component, kind, target, extra=None):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        blob.extend(array.tobytes())
        entry = {"bufferView": len(views) - 1, "componentType": component, "count": array.size if kind == "SCALAR" else len(array), "type": kind}
        entry.update(extra or {})
        accessors.append(entry)
        return len(accessors) - 1

    total = 0
    for model in models:
        primitives = []
        for number, material in enumerate(MATERIALS):
            chosen = [p for p in model.parts if p.material == material]
            if not chosen:
                continue
            first = np.cumsum([0] + [len(p.points) for p in chosen])
            points = np.concatenate([p.points for p in chosen])
            normals = np.concatenate([p.normals for p in chosen])
            light = np.concatenate([np.ones(len(p.points)) if p.light is None else p.light for p in chosen])
            color = np.c_[np.concatenate([p.color for p in chosen]), np.sqrt(np.clip(light, 0, 1))]
            # a sign's place on its sheet stands where other surfaces have their joints and kind
            kinds = np.concatenate([p.uv if material == "label" else np.tile((p.size, KINDS.index(p.kind) if p.kind in KINDS else 0), (len(p.points), 1))
                                    for p in chosen])
            faces = np.concatenate([p.faces + n for p, n in zip(chosen, first)])
            uv = np.concatenate([p.uv for p in chosen])
            stay, faces = thinned(points, np.concatenate([normals, uv, kinds, color[:, :3]], 1), color[:, 3], faces)
            points, normals, uv, kinds, color = points[stay], normals[stay], uv[stay], kinds[stay], color[stay]
            seen = np.stack([points[:, 0], points[:, 2], -points[:, 1]], 1).astype(np.float32)
            primitives.append({"attributes": {
                "POSITION": store(seen, 5126, "VEC3", 34962, {"min": seen.min(0).tolist(), "max": seen.max(0).tolist()}),
                "NORMAL": store(np.stack([normals[:, 0], normals[:, 2], -normals[:, 1]], 1).astype(np.float32), 5126, "VEC3", 34962),
                "TEXCOORD_0": store(uv.astype(np.float32), 5126, "VEC2", 34962),
                "TEXCOORD_1": store(kinds.astype(np.float32), 5126, "VEC2", 34962),
                "COLOR_0": store((np.clip(color, 0, 1) * 255 + 0.5).astype(np.uint8), 5121, "VEC4", 34962, {"normalized": True})},
                "indices": store(faces.astype(np.uint32), 5125, "SCALAR", 34963), "material": number})
            total += len(faces)
        meshes.append({"name": model.name, "primitives": primitives})
        nodes.append({"name": model.name, "mesh": len(meshes) - 1})
    doc = {"asset": {"version": "2.0", "generator": "BNA terminal"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
           "nodes": nodes, "meshes": meshes, "materials": [{"name": m} for m in MATERIALS], "accessors": accessors,
           "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        out.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    return total


__all__ = ["Big", "KINDS", "LineString", "Point", "Polygon", "at", "box", "joints", "polygons", "rings", "triangles_of", "unit", "write"]
