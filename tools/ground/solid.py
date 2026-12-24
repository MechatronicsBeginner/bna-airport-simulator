"""Solid shapes for the makers of buildings: walls, flat roofs, boxes, bars and the file they end up in.

Shapes are given as east, north and height in metres; the file has the engine's axes (x east, y up, z south).

Vertex data, read by world/buildings/*.gdshader:
  wall   UV = metres along the wall, metres above the floor; UV2 = wall length, building number * 16 + style; COLOR = paint
  roof   UV = east, north; UV2 = share of the aerial photo, building number; COLOR = roof colour
  metal  UV = metres along, metres above; UV2 = rib period (0 is smooth), finish (0 paint, 1 glass, 2 rubber); COLOR = paint
"""
import json
import struct

import mapbox_earcut
import numpy as np
from shapely.geometry.polygon import orient

CONCOURSE, CURTAIN, GARAGE, METAL_WALL, BRICK, HOUSE, PLAIN, OFFICE = range(8)
PAINTED, GLASS, RUBBER = 0.0, 1.0, 2.0
MATERIALS = ["wall", "roof", "metal"]


class Mesh:
    """Triangles of one material in one node."""

    def __init__(self):
        self.pos, self.nor, self.uv, self.uv2, self.col, self.idx = [], [], [], [], [], []

    def face(self, corners, normal, uvs, uv2, color, faces=None, normals=None):
        """A flat convex polygon, or given triangles. Corners are (east, north, height)."""
        base = len(self.pos)
        for k, (e, n, y) in enumerate(corners):
            m = normal if normals is None else normals[k]
            self.pos.append((e, y, -n))
            self.nor.append((m[0], m[2], -m[1]))
            self.uv.append(uvs[k])
            self.uv2.append(uv2)
            self.col.append(color)
        if faces is None:
            faces = [(0, k, k + 1) for k in range(1, len(corners) - 1)]
        p = np.array([(e, y, -n) for e, n, y in corners])
        want = np.array((normal[0], normal[2], -normal[1]))
        for a, b, c in faces:
            turn = np.dot(np.cross(p[b] - p[a], p[c] - p[a]), want)
            if abs(turn) < 1e-9:
                continue
            self.idx += [base + a, base + b, base + c] if turn > 0 else [base + a, base + c, base + b]


class Node:
    def __init__(self, name):
        self.name, self.meshes = name, {}

    def __getitem__(self, material):
        return self.meshes.setdefault(material, Mesh())


NODES = {}


def node(name):
    if name not in NODES:
        NODES[name] = Node(name)
    return NODES[name]


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def polygons(shape):
    return [g for g in getattr(shape, "geoms", [shape]) if g.geom_type == "Polygon" and g.area > 1.0]


def rings(shape):
    """Outer ring counterclockwise, holes clockwise, without the repeated last corner."""
    shape = orient(shape, 1.0)
    return [np.array(r.coords[:-1]) for r in [shape.exterior, *shape.interiors]]


def walls_of(ring):
    """Edges with the metres run along their wall and the length of that wall; gently bent edges count as one wall."""
    n = len(ring)
    edges = [(ring[k], ring[(k + 1) % n]) for k in range(n) if np.linalg.norm(ring[(k + 1) % n] - ring[k]) > 0.05]
    if not edges:
        return []
    way = [unit(b - a) for a, b in edges]
    corner = [k for k in range(len(edges)) if np.dot(way[k - 1], way[k]) < np.cos(np.radians(20))]
    first = corner[0] if corner else 0
    order = list(range(first, len(edges))) + list(range(first))
    groups = []
    for k in order:
        if not groups or k in corner:
            groups.append([])
        groups[-1].append(edges[k])
    out = []
    for group in groups:
        length = sum(np.linalg.norm(b - a) for a, b in group)
        run = 0.0
        for a, b in group:
            out.append((a, b, run, length))
            run += np.linalg.norm(b - a)
    return out


def wall(mesh, shape, y0, y1, floor, code, color):
    """Upright faces round a shape, from height y0 to y1; floor is where the shader counts metres from."""
    for ring in rings(shape):
        for a, b, run, length in walls_of(ring):
            d = b - a
            normal = (*unit(np.array([d[1], -d[0]])), 0.0)
            far = run + np.linalg.norm(d)
            mesh.face([(a[0], a[1], y0), (b[0], b[1], y0), (b[0], b[1], y1), (a[0], a[1], y1)], normal,
                      [(run, y0 - floor), (far, y0 - floor), (far, y1 - floor), (run, y1 - floor)], (length, code), color)


def flat(mesh, shape, y, uv2, color, down=False):
    """A level face over a shape with holes."""
    for part in polygons(shape):
        rs = rings(part)
        corners = np.vstack(rs)
        ends = np.cumsum([len(r) for r in rs]).astype(np.uint32)
        faces = mapbox_earcut.triangulate_float64(corners, ends).reshape(-1, 3)
        if len(faces):
            mesh.face([(e, n, y) for e, n in corners], (0, 0, -1.0 if down else 1.0), [(e, n) for e, n in corners], uv2, color,
                      faces=[tuple(f) for f in faces])


def cuboid(mesh, center, way, length, width, y0, y1, color, finish=PAINTED, rib=0.0, lift=0.0, bottom=True):
    """A box lying along `way`; `lift` raises the far end, for sloping tunnels."""
    way = np.asarray(way, float)
    side = np.array([-way[1], way[0]])
    center = np.asarray(center, float)
    a, b = center - way * length / 2, center + way * length / 2
    plan = [a - side * width / 2, b - side * width / 2, b + side * width / 2, a + side * width / 2]
    c = [(*p, level + rise) for level in (y0, y1) for p, rise in zip(plan, (0.0, lift, lift, 0.0))]
    h = y1 - y0
    for quad, normal, long in (((0, 1, 5, 4), (*(-side), 0), length), ((2, 3, 7, 6), (*side, 0), length),
                               ((1, 2, 6, 5), (*way, 0), width), ((3, 0, 4, 7), (*(-way), 0), width)):
        mesh.face([c[k] for k in quad], normal, [(0, 0), (long, 0), (long, h), (0, h)], (rib, finish), color)
    mesh.face([c[k] for k in (4, 5, 6, 7)], (0, 0, 1.0), [(0, 0), (length, 0), (length, width), (0, width)], (0.0, finish), color)
    if bottom:
        mesh.face([c[k] for k in (3, 2, 1, 0)], (0, 0, -1.0), [(0, 0), (length, 0), (length, width), (0, width)], (0.0, finish), color)


def tube(mesh, p0, p1, r0, r1, sides, color, finish=PAINTED, caps=True):
    """A round bar between two points (east, north, height)."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    axis = unit(p1 - p0)
    other = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = unit(np.cross(axis, other))
    v = np.cross(axis, u)
    angle = np.linspace(0, 2 * np.pi, sides + 1)
    out = [u * np.cos(t) + v * np.sin(t) for t in angle]
    for k in range(sides):
        corners = [p0 + out[k] * r0, p0 + out[k + 1] * r0, p1 + out[k + 1] * r1, p1 + out[k] * r1]
        s0, s1 = angle[k] * r0, angle[k + 1] * r0
        length = np.linalg.norm(p1 - p0)
        mesh.face(corners, unit(out[k] + out[k + 1]), [(s0, 0), (s1, 0), (s1, length), (s0, length)], (0.0, finish), color,
                  normals=[out[k], out[k + 1], out[k + 1], out[k]])
    if caps:
        for end, r, normal in ((p1, r1, axis), (p0, r0, -axis)):
            corners = [end + out[k] * r for k in range(sides)]
            mesh.face(corners, normal, [(0, 0)] * sides, (0.0, finish), color)


def rectangle(shape):
    """Middle, long direction, length and width of the smallest box round a shape."""
    corners = np.array(shape.minimum_rotated_rectangle.exterior.coords[:-1])
    a, b = corners[1] - corners[0], corners[2] - corners[1]
    long, short = (a, b) if np.linalg.norm(a) >= np.linalg.norm(b) else (b, a)
    return corners.mean(0), unit(long), np.linalg.norm(long), np.linalg.norm(short)


def parapet(here, shape, roof_y, floor, number, color, height=0.8, coping=(0.78, 0.78, 0.76)):
    inner = shape.buffer(-0.3, join_style="mitre")
    wall(here["wall"], shape, roof_y, roof_y + height, floor, number * 16 + PLAIN, color)
    for part in polygons(inner):
        # the inner face looks into the roof, so the rings run the other way
        for ring in rings(part):
            for a, b, run, length in walls_of(ring[::-1]):
                d = b - a
                normal = (*unit(np.array([d[1], -d[0]])), 0.0)
                here["wall"].face([(*a, roof_y), (*b, roof_y), (*b, roof_y + height), (*a, roof_y + height)], normal,
                                  [(run, 0), (run + 1, 0), (run + 1, height), (run, height)], (length, number * 16 + PLAIN), color)
    flat(here["metal"], shape.difference(inner), roof_y + height, (0.0, PAINTED), coping)


def write_glb(path, nodes_by_name=None):
    chosen = NODES if nodes_by_name is None else nodes_by_name
    blob, views, accessors, meshes, nodes = bytearray(), [], [], [], []
    materials = MATERIALS

    def store(array, component, kind, target, extra=None):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        blob.extend(array.tobytes())
        count = array.size if kind == "SCALAR" else len(array)
        entry = {"bufferView": len(views) - 1, "componentType": component, "count": count, "type": kind}
        if extra:
            entry.update(extra)
        accessors.append(entry)
        return len(accessors) - 1

    for name in sorted(chosen):
        primitives = []
        for material, m in chosen[name].meshes.items():
            if not m.idx:
                continue
            pos = np.array(m.pos, np.float32)
            colour = np.c_[np.clip(np.array(m.col), 0, 1) * 255 + 0.5, np.full(len(pos), 255)].astype(np.uint8)
            primitives.append({"attributes": {
                "POSITION": store(pos, 5126, "VEC3", 34962, {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()}),
                "NORMAL": store(np.array(m.nor, np.float32), 5126, "VEC3", 34962),
                "TEXCOORD_0": store(np.array(m.uv, np.float32), 5126, "VEC2", 34962),
                "TEXCOORD_1": store(np.array(m.uv2, np.float32), 5126, "VEC2", 34962),
                "COLOR_0": store(colour, 5121, "VEC4", 34962, {"normalized": True})},
                "indices": store(np.array(m.idx, np.uint32), 5125, "SCALAR", 34963),
                "material": materials.index(material)})
        if primitives:
            meshes.append({"name": name, "primitives": primitives})
            nodes.append({"name": name, "mesh": len(meshes) - 1})
    doc = {"asset": {"version": "2.0", "generator": "BNA buildings"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
           "nodes": nodes, "meshes": meshes, "materials": [{"name": m} for m in materials], "accessors": accessors,
           "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        out.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    return sum(len(m.idx) // 3 for n in chosen.values() for m in n.meshes.values())
