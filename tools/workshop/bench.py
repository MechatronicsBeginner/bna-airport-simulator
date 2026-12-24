"""The workbench for finished models: shapes with rounded edges, put together part by part.

Blender (the bpy package) rounds the edges, cuts holes and lays the surfaces out flat for the wear map. While building,
x is right, y is forward and z is up, in metres. The written model has Godot's axes: x right, y up, z back.
"""
import json
import math
import struct

import bpy  # first, because it brings the two modules below with it
import bmesh  # noqa: I001
import numpy as np
from mathutils import Matrix, Vector
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

# What a surface is made of. world/kit/kit.gdshader has the same list in the same order.
KINDS = ["paint", "coat", "plastic", "rubber", "steel", "zinc", "chrome", "lamp", "red", "amber", "vinyl", "tread", "hazard",
         "concrete", "screen", "cloth", "alloy", "dark", "light", "precast"]
SMOOTH = math.radians(50.0)
# degrees of a circle that one flat piece covers
STEP = 15.0

NODES = {"body": 0, "label": 1, "glass": 2, "window": 3}
# parts of this node are not drawn: they stand for the neighbours that keep daylight away
AROUND = "around"


def _step(radius):
    """Small bends need fewer pieces to look round."""
    return STEP if radius >= 0.05 else 22.5 if radius >= 0.018 else 30.0 if radius >= 0.008 else 45.0


def rounded(shape, outer, inner=None):
    """The same outline with its corners rounded: `outer` where it points out, `inner` where it points in."""
    inner = outer if inner is None else inner
    if outer > 0:
        shape = shape.buffer(-outer, join_style="mitre", mitre_limit=10).buffer(outer, quad_segs=round(90.0 / _step(outer)))
    if inner > 0:
        shape = shape.buffer(inner, join_style="mitre", mitre_limit=10).buffer(-inner, quad_segs=round(90.0 / _step(inner)))
    return shape.simplify(0.0004)


def polygon(*points):
    return Polygon(points)


def rectangle(x0, y0, x1, y1):
    return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def circle(x, y, radius, step=STEP):
    return Point(x, y).buffer(radius, quad_segs=max(2, round(90.0 / step)))


def stadium(x0, y0, x1, y1, radius):
    return LineString([(x0, y0), (x1, y1)]).buffer(radius, quad_segs=max(2, round(90.0 / STEP)))


def _pieces(shape):
    """The outline cut into pieces without holes, because a face of a mesh cannot have one."""
    if shape.geom_type != "Polygon":
        return [p for part in shape.geoms for p in _pieces(part)]
    if not shape.interiors:
        return [shape]
    x = Polygon(shape.interiors[0]).centroid.x
    x0, y0, x1, y1 = shape.bounds
    halves = [shape.intersection(box(x0 - 1, y0 - 1, x, y1 + 1)), shape.intersection(box(x, y0 - 1, x1 + 1, y1 + 1))]
    return [p for half in halves for p in _pieces(half) if p.area > 1e-9]


class Raw:
    """A mesh as numbers: corners, faces as lists of corners, and for each corner of a face its place in metres (for patterns)."""

    def __init__(self, points, faces, pattern=None, sharp=None):
        self.points, self.faces, self.pattern, self.sharp = np.asarray(points, float), faces, pattern, sharp


def _raw(bm):
    bm.verts.index_update()
    points = [v.co[:] for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return Raw(points, faces)


def _round_edges(bm, width, segments, limit=30.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if width <= 0:
        return
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(limit)]
    bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=segments, profile=0.5, affect="EDGES",
                    clamp_overlap=False, miter_outer="SHARP", miter_inner="SHARP")


def slab(shape, thick, bevel=0.004, segments=2, limit=30.0):
    """An outline (x, y) made solid from z = 0 to z = thick, with all its edges rounded."""
    bm = bmesh.new()
    corners = {}

    def corner(x, y, z):
        key = (round(x, 5), round(y, 5), z)
        if key not in corners:
            corners[key] = bm.verts.new((x, y, z))
        return corners[key]

    single = {}
    for piece in _pieces(shape):
        ring = list(piece.exterior.coords)[:-1]
        if not piece.exterior.is_ccw:
            ring.reverse()
        flat = []
        for p in ring:
            if not flat or math.dist(p, flat[-1]) > 2e-5:
                flat.append(p)
        if math.dist(flat[0], flat[-1]) <= 2e-5:
            flat.pop()
        bm.faces.new([corner(*p, thick) for p in flat])
        bm.faces.new([corner(*p, 0.0) for p in reversed(flat)])
        for a, b in zip(flat, flat[1:] + flat[:1]):
            a, b = (round(a[0], 5), round(a[1], 5)), (round(b[0], 5), round(b[1], 5))
            if (b, a) in single:
                del single[(b, a)]
            else:
                single[(a, b)] = True
    for a, b in single:
        bm.faces.new([corner(*a, 0.0), corner(*b, 0.0), corner(*b, thick), corner(*a, thick)])
    _round_edges(bm, bevel, segments, limit)
    return _raw(bm)


def block(sx, sy, sz, bevel=0.004, segments=2):
    """A box around the origin."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    _round_edges(bm, min(bevel, 0.49 * min(sx, sy, sz)), segments)
    return _raw(bm)


def hull(points, bevel=0.004, segments=2):
    """The smallest body without hollows around these points, with rounded edges."""
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    made = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[g for g in made["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.0), verts=bm.verts, edges=bm.edges)
    _round_edges(bm, bevel, segments)
    return _raw(bm)


def loft(rings, bevel=0.0, segments=2, caps=True):
    """Outlines with the same number of points (x, y, z), joined in order."""
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for k in range(n):
            bm.faces.new([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]])
    if caps:
        bm.faces.new(list(reversed(rows[0])))
        bm.faces.new(rows[-1])
    _round_edges(bm, bevel, segments)
    return _raw(bm)


def turned(outline, sides=24, closed=False, looks=0):
    """An outline of (radius, z) points turned about the z axis. A third number rounds that corner.

    A body looks outwards by itself. For a hollow sheet say where it looks: 1 is up along z, -1 is down.
    """
    line = _bends([(r, 0.0, z) + tuple(rest) for r, z, *rest in outline], closed)[:, [0, 2]]
    points, faces, pattern = [], [], []
    rows = []
    along = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    for r, z in line:
        if r < 1e-6:
            rows.append([len(points)] * sides)
            points.append((0.0, 0.0, z))
        else:
            rows.append(list(range(len(points), len(points) + sides)))
            points += [(r * math.cos(t), r * math.sin(t), z) for t in np.linspace(0, 2 * np.pi, sides, endpoint=False)]
    pairs = list(range(len(rows) - 1)) + ([len(rows) - 1] if closed else [])
    ends = [(line[i], line[(i + 1) % len(line)]) for i in pairs]
    filled = sum((a[0] ** 2 + a[0] * b[0] + b[0] ** 2) * (b[1] - a[1]) / 3 for a, b in ends)
    upwards = sum(a[0] ** 2 - b[0] ** 2 for a, b in ends)
    room = line[:, 0].max() ** 2 * max(np.ptp(line[:, 1]), 1e-9)
    inside_out = upwards * looks < 0 if looks else filled < 0 if abs(filled) > 0.15 * room else upwards < 0
    for i in pairs:
        j = (i + 1) % len(rows)
        middle = max(0.05, (line[i][0] + line[j][0]) / 2)
        for k in range(sides):
            turn = 2 * math.pi * middle / sides
            corners = [rows[i][k], rows[i][(k + 1) % sides], rows[j][(k + 1) % sides], rows[j][k]]
            places = [(k * turn, along[i]), ((k + 1) * turn, along[i]), ((k + 1) * turn, along[j]), (k * turn, along[j])]
            keep = [c for c in range(4) if corners[c] != corners[c - 1]]
            if inside_out:
                keep.reverse()
            if len(keep) >= 3:
                faces.append([corners[c] for c in keep])
                pattern.append([places[c] for c in keep])
    return Raw(points, faces, pattern)


def _bends(points, closed=False, step=None):
    """A line through the points. A point with a fourth number is rounded with that radius."""
    out = []
    n = len(points)
    for i, p in enumerate(points):
        here = np.array(p[:3], float)
        radius = p[3] if len(p) > 3 else 0.0
        if radius <= 0 or (not closed and i in (0, n - 1)):
            out.append(here)
            continue
        a, b = np.array(points[i - 1][:3], float) - here, np.array(points[(i + 1) % n][:3], float) - here
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        a, b = a / la, b / lb
        half = math.acos(max(-1.0, min(1.0, float(a @ b)))) / 2
        if half > math.pi / 2 - 0.02:
            out.append(here)
            continue
        back = min(radius / math.tan(half), 0.499 * la, 0.499 * lb)
        radius = back * math.tan(half)
        middle = here + (a + b) / np.linalg.norm(a + b) * radius / math.sin(half)
        start, end = here + a * back - middle, here + b * back - middle
        turn = math.pi - 2 * half
        count = max(1, round(math.degrees(turn) / (step or _step(radius))))
        for k in range(count + 1):
            t = k / count
            out.append(middle + (start * math.sin((1 - t) * turn) + end * math.sin(t * turn)) / math.sin(turn))
    return np.array(out)


def pipe(points, radius, sides=10, closed=False, caps=True, section=None, step=None):
    """A round bar along a line, or one with its own `section` of (x, y) points. A fourth number at a point bends the line there."""
    line = _bends(points, closed, step)
    n = len(line)
    ways = np.roll(line, -1, 0) - line
    if not closed:
        ways[-1] = ways[-2]
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    tangent = ways + np.roll(ways, 1, 0)
    if not closed:
        tangent[0] = ways[0]
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    side = np.cross(tangent[0], (0, 0, 1) if abs(tangent[0][2]) < 0.9 else (0, 1, 0))
    side /= np.linalg.norm(side)
    if section is None:
        turn = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        section = np.stack([np.cos(turn), np.sin(turn)], 1) * radius
    section = np.asarray(section, float)
    sides = len(section)
    points3, along = [], 0.0
    lengths = [0.0]
    for i in range(n):
        side = side - tangent[i] * (side @ tangent[i])
        side /= np.linalg.norm(side)
        up = np.cross(side, tangent[i])
        # a mitre is wider than the bar by one over the cosine of half the turn
        stretch = 1.0 / max(0.5, float(tangent[i] @ ways[i])) if 0 < i < n - 1 or closed else 1.0
        bend = ways[i] - ways[i - 1] if (0 < i < n - 1 or closed) else np.zeros(3)
        size = np.linalg.norm(bend)
        for x, y in section:
            offset = side * x + up * y
            if size > 1e-6:
                offset = offset + bend / size * (offset @ (bend / size)) * (stretch - 1.0)
            points3.append(line[i] + offset)
        if i:
            along += float(np.linalg.norm(line[i] - line[i - 1]))
            lengths.append(along)
    edge = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.roll(section, -1, 0) - section, axis=1))])
    faces, pattern = [], []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        end = lengths[j] if j else lengths[i] + float(np.linalg.norm(line[0] - line[i]))
        for k in range(sides):
            m = (k + 1) % sides
            faces.append([i * sides + k, j * sides + k, j * sides + m, i * sides + m])
            pattern.append([(edge[k], lengths[i]), (edge[k], end), (edge[k + 1], end), (edge[k + 1], lengths[i])])
    if caps and not closed:
        flat = [tuple(p) for p in section]
        faces.append(list(range(sides)))
        pattern.append(flat)
        faces.append(list(range(n * sides - 1, (n - 1) * sides - 1, -1)))
        pattern.append(flat[::-1])
    a, b = section[0], section[1]
    if a[0] * b[1] < a[1] * b[0]:  # the section was listed clockwise
        faces, pattern = [f[::-1] for f in faces], [p[::-1] for p in pattern]
    return Raw(points3, faces, pattern)


def sheet(line, width, thick, bevel=0.0, segments=1):
    """Bent sheet metal: a line of (y, z) points, with a third number as the bend's radius, as wide as `width` along x."""
    path = _bends([(0.0,) + tuple(p[:2]) + tuple(p[2:]) for p in line])[:, 1:]
    band = LineString(path).buffer(thick / 2, cap_style="flat", join_style="mitre", mitre_limit=3)
    made = slab(band, width, bevel, segments)
    p = made.points
    made.points = np.stack([p[:, 2] - width / 2, p[:, 0], p[:, 1]], 1)
    return made


def cut(raw, *tools):
    """The first body with the others taken out of it."""
    scene = bpy.context.scene.collection

    def body(r, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(r.points.tolist(), [], r.faces)
        thing = bpy.data.objects.new(name, mesh)
        scene.objects.link(thing)
        return thing

    base = body(raw, "base")
    others = [body(t, "tool") for t in tools]
    for other in others:
        step = base.modifiers.new("cut", "BOOLEAN")
        step.operation, step.solver, step.object = "DIFFERENCE", "EXACT", other
    bpy.context.view_layer.update()
    seen = base.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    result = Raw([v.co[:] for v in seen.vertices], [list(p.vertices) for p in seen.polygons])
    for thing in [base] + others:
        bpy.data.objects.remove(thing, do_unlink=True)
    return result


def soften(raw, bevel, segments=2, limit=30.0):
    """Rounds the edges of a body that was cut."""
    bm = bmesh.new()
    corners = [bm.verts.new(p) for p in raw.points]
    for face in raw.faces:
        try:
            bm.faces.new([corners[i] for i in face])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    _round_edges(bm, bevel, segments, limit)
    return _raw(bm)


def merged(*raws):
    points, faces, pattern = [], [], []
    for r in raws:
        first = sum(len(p) for p in points)
        points.append(r.points)
        faces += [[i + first for i in f] for f in r.faces]
        pattern += r.pattern if r.pattern is not None else _patterns(r)
    return Raw(np.concatenate(points), faces, pattern)


def moved(raw, place):
    m = np.array(place)
    return Raw(raw.points @ m[:3, :3].T + m[:3, 3], raw.faces, raw.pattern if raw.pattern is not None else _patterns(raw))


def _face_normals(points, faces):
    out = np.zeros((len(faces), 3))
    for i, f in enumerate(faces):
        p = points[f]
        out[i] = np.cross(p, np.roll(p, -1, 0)).sum(0) / 2
    return out


def _patterns(raw):
    """Each face laid flat in metres along the axes of the part."""
    out = []
    for f, n in zip(raw.faces, _face_normals(raw.points, raw.faces)):
        p = raw.points[f]
        axis = int(np.argmax(np.abs(n)))
        sign = 1.0 if n[axis] >= 0 else -1.0
        u, v = {0: (p[:, 1] * sign, p[:, 2]), 1: (-p[:, 0] * sign, p[:, 2]), 2: (p[:, 0] * sign, p[:, 1])}[axis]
        out.append(np.stack([u, v], 1).tolist())
    return out


def corner_normals(points, faces):
    """Smooth across gentle edges, with big faces counting more, so flat panels stay flat and only their rounded edges bend light."""
    flat = _face_normals(points, faces)
    area = np.linalg.norm(flat, axis=1)
    unit = flat / np.maximum(area, 1e-15)[:, None]
    owner = np.repeat(np.arange(len(faces)), [len(f) for f in faces])
    corner = np.concatenate([np.asarray(f) for f in faces])
    order = np.argsort(corner, kind="stable")
    starts = np.searchsorted(corner[order], np.arange(len(points) + 1))
    counts = np.diff(starts)[corner]
    first = np.repeat(np.arange(len(corner)), counts)
    offset = np.arange(len(first)) - np.repeat(np.cumsum(counts) - counts, counts)
    second = order[starts[corner][first] + offset]
    near = np.einsum("ij,ij->i", unit[owner[first]], unit[owner[second]]) > math.cos(SMOOTH)
    total = np.zeros((len(corner), 3))
    np.add.at(total, first[near], flat[owner[second[near]]])
    size = np.linalg.norm(total, axis=1)
    lost = size < 1e-14
    total[lost] = unit[owner[lost]]
    return total / np.maximum(np.linalg.norm(total, axis=1), 1e-14)[:, None]


def at(x=0.0, y=0.0, z=0.0, turn=None):
    """A place: moved there, and turned by degrees about x, y and z in this order."""
    place = Matrix.Translation((x, y, z))
    if turn is not None:
        for axis, angle in zip("ZYX", reversed(turn)):
            place = place @ Matrix.Rotation(math.radians(angle), 4, axis)
    return place


def facing(where, way, up=(0, 0, 1)):
    """A place whose z axis points along `way`, for lamps, bolts and labels on a wall. Its y axis is as near to `up` as it can be."""
    z = Vector(way).normalized()
    y = Vector(up)
    if abs(y.normalized().dot(z)) > 0.999:
        y = Vector((0, 1, 0))
    x = y.cross(z).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(where)
    return m


def between(a, b, up=(0, 0, 1)):
    """A place in the middle of a and b whose y axis runs from a to b."""
    a, b = Vector(a), Vector(b)
    y = (b - a).normalized()
    z = Vector(up)
    if abs(z.normalized().dot(y)) > 0.999:
        z = Vector((0, 1, 0))
    x = y.cross(z).normalized()
    z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = (a + b) / 2
    return m


MIRROR = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))


class Part:
    def __init__(self, raw, node, kind, color, density, source):
        self.raw, self.node, self.kind, self.color, self.density, self.source = raw, node, kind, color, density, source


class Model:
    """Parts in the model's axes. `add` places a shape; copies of one part share their piece of the wear map."""

    def __init__(self, name, size=1024):
        self.name, self.size, self.parts = name, size, []
        # middle, radius and width of every wheel, for models that drive; the front ones steer unless `steers` is taken back
        self.wheels, self.steers = [], True
        self._frames = [Matrix.Identity(4)]

    def frame(self, place):
        """with model.frame(place): everything added inside is placed from there."""
        model = self

        class Frame:
            def __enter__(self):
                model._frames.append(model._frames[-1] @ place)

            def __exit__(self, *_):
                model._frames.pop()

        return Frame()

    def turns(self, place, radius, width):
        """Notes a wheel, so that it can roll in the game."""
        self.wheels.append((*(self._frames[-1] @ place).translation, radius, width))

    def add(self, raw, kind, color=(1, 1, 1), place=None, copies=None, density=1.0, node="body"):
        source = None
        for each in copies if copies is not None else [place if place is not None else Matrix.Identity(4)]:
            whole = self._frames[-1] @ each
            made = moved(raw, whole)
            if whole.determinant() < 0:
                made.faces = [f[::-1] for f in made.faces]
                made.pattern = [p[::-1] for p in made.pattern]
            self.parts.append(Part(made, node, kind, color, density, source))
            if source is None:
                source = len(self.parts) - 1

    def box(self, kind, color, x0, x1, y0, y1, z0, z1, bevel=0.004, segments=2, **more):
        middle = at((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        self.add(block(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), bevel, segments), kind, color, middle, **more)

    def bar(self, kind, color, a, b, wide, thick, bevel=0.003, segments=1, up=(0, 0, 1), **more):
        """A square bar from a to b."""
        self.add(block(wide, math.dist(a, b), thick, bevel, segments), kind, color, between(a, b, up), **more)

    def pipe(self, kind, color, points, radius, sides=10, density=0.5, **more):
        shape = {k: more.pop(k) for k in ("closed", "caps", "section", "step") if k in more}
        self.add(pipe(points, radius, sides, **shape), kind, color, density=density, **more)

    def label(self, name, where, way, wide, up=(0, 0, 1), off=0.0015):
        """A printed label from labels.py lying on a surface that looks along `way`."""
        import labels  # noqa: PLC0415
        u0, v0, u1, v1, shape, count = labels.place(name)
        w, h = wide / 2, wide * shape / 2
        raw = Raw([(-w, -h, off), (w, -h, off), (w, h, off), (-w, h, off)], [[0, 1, 2, 3]], [[(u0, v1), (u1, v1), (u1, v0), (u0, v0)]])
        # copies of a model show different numbers: how many there are, and how many points of the sheet each is high
        versions = ((count + 0.5) / 255.0, (round((v1 - v0) * labels.SIZE) + 0.5) / 255.0 if count > 1 else 0.0, 0.0)
        self.add(raw, "coat", versions, facing(where, way, up), node="label")

    # what is left turns the parts into one mesh

    def _gather(self, parts):
        points, faces, patterns, owner = [], [], [], []
        first = 0
        for i, part in enumerate(parts):
            points.append(part.raw.points)
            faces += [[k + first for k in f] for f in part.raw.faces]
            patterns += part.raw.pattern
            owner += [i] * len(part.raw.faces)
            first += len(part.raw.points)
        return np.concatenate(points), faces, patterns, np.array(owner)

    def finish(self):
        """Lays the body out flat and gives numbers for every node: position, normal, map place, pattern place, colour, triangles."""
        out = {}
        for node in (*NODES, AROUND):
            parts = [p for p in self.parts if p.node == node]
            if not parts:
                continue
            index = {id(p): i for i, p in enumerate(parts)}
            points, faces, patterns, owner = self._gather(parts)
            normals = corner_normals(points, faces)
            mesh = bpy.data.meshes.new(node)
            mesh.from_pydata(points.tolist(), [], faces)
            counts = np.array([len(f) for f in faces])
            starts = np.concatenate([[0], np.cumsum(counts)])[:-1]
            loops = np.repeat(owner, counts)
            pattern = np.concatenate([np.asarray(p, float) for p in patterns])
            place = np.zeros((len(loops), 2))
            shared = np.zeros(len(loops), bool)
            if node == "body":
                place, shared = self._lay_flat(mesh, parts, index, owner, starts, counts)
            mesh.calc_loop_triangles()
            triangles = np.empty(len(mesh.loop_triangles) * 3, np.int32)
            mesh.loop_triangles.foreach_get("loops", triangles)
            corner = np.concatenate([np.asarray(f) for f in faces])
            # Godot cuts corner colours down to 256 steps, so whole numbers are written half a step higher
            color = np.array([list(p.color[:3]) + [(KINDS.index(p.kind) + 0.5) / 255.0] for p in parts])[loops]
            out[node] = {"position": points[corner], "normal": normals, "map": place, "pattern": pattern, "color": color,
                         "triangles": triangles.reshape(-1, 3), "shared": shared}
        return out

    def _lay_flat(self, mesh, parts, index, owner, starts, counts):
        thing = bpy.data.objects.new("flat", mesh)
        bpy.context.scene.collection.objects.link(thing)
        bpy.context.view_layer.objects.active = thing
        thing.select_set(True)
        mesh.uv_layers.new(name="map")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.5, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = np.empty(len(mesh.loops) * 2)
        mesh.uv_layers[0].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        first_loop = {}
        loops = np.repeat(owner, counts)
        for i in range(len(parts)):
            mine = np.nonzero(loops == i)[0]
            first_loop[i] = mine
        shared = np.zeros(len(loops), bool)
        for i, part in enumerate(parts):
            if part.source is None:
                # each piece on its own spot far from the others, or packing takes touching pieces for one
                uv[first_loop[i]] = uv[first_loop[i]] * part.density + (i * 7.0, 0.0)
        for i, part in enumerate(parts):
            if part.source is not None:
                there = first_loop[index[id(self.parts[part.source])]]
                mine = first_loop[i]
                same = part.raw.faces[0][0] == self.parts[part.source].raw.faces[0][0]
                uv[mine] = uv[there] if same else self._flipped(uv[there], part)
                shared[mine] = True
        mesh.uv_layers[0].data.foreach_set("uv", uv.ravel())
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, rotate_method="AXIS_ALIGNED", scale=True, merge_overlap=True, margin_method="ADD", margin=2.0 / self.size,
                                shape_method="AABB")
        bpy.ops.object.mode_set(mode="OBJECT")
        mesh.uv_layers[0].data.foreach_get("uv", uv_flat := np.empty(len(mesh.loops) * 2))
        bpy.data.objects.remove(thing, do_unlink=True)
        return uv_flat.reshape(-1, 2), shared

    @staticmethod
    def _flipped(uv, part):
        """A mirrored copy lists the corners of each face backwards."""
        out, first = uv.copy(), 0
        for f in part.raw.faces:
            out[first:first + len(f)] = uv[first:first + len(f)][::-1]
            first += len(f)
        return out


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def write(path, nodes):
    """Writes nodes of numbers as a .glb with Godot's axes. The wear map's place is UV, the pattern's place UV2."""
    chunks, views, accessors, meshes, things = [], [], [], [], []

    def put(array, target, kind, code, bounds=False):
        data = array.tobytes()
        data += b"\0" * (-len(data) % 4)
        views.append({"buffer": 0, "byteOffset": sum(map(len, chunks)), "byteLength": len(data), "target": target})
        chunks.append(data)
        entry = {"bufferView": len(views) - 1, "componentType": code, "count": len(array), "type": kind}
        if bounds:
            entry["min"], entry["max"] = array.min(0).tolist(), array.max(0).tolist()
        accessors.append(entry)
        return len(accessors) - 1

    for name, surfaces in nodes.items():
        primitives = []
        for material, d in surfaces.items():
            p, n = d["position"], d["normal"]
            whole = np.concatenate([np.round(p, 5), np.round(n, 3), np.round(d["map"], 5), np.round(d["pattern"], 4), np.round(d["color"], 4)], 1)
            rows, back = np.unique(whole, axis=0, return_inverse=True)
            back = back.ravel()
            turn = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1).astype(np.float32)  # noqa: E731
            normal = rows[:, 3:6] / np.maximum(np.linalg.norm(rows[:, 3:6], axis=1), 1e-9)[:, None]
            place = rows[:, 6:8].astype(np.float32)
            if material == "body":
                place[:, 1] = 1.0 - place[:, 1]
            attributes = {
                "POSITION": put(turn(rows[:, 0:3]), 34962, "VEC3", 5126, True), "NORMAL": put(turn(normal), 34962, "VEC3", 5126),
                "TEXCOORD_0": put(place, 34962, "VEC2", 5126), "TEXCOORD_1": put(rows[:, 8:10].astype(np.float32), 34962, "VEC2", 5126),
                "COLOR_0": put(rows[:, 10:14].astype(np.float32), 34962, "VEC4", 5126),
            }
            triangles = put(back[d["triangles"]].astype(np.uint32).ravel(), 34963, "SCALAR", 5125)
            primitives.append({"attributes": attributes, "indices": triangles, "material": NODES[material]})
        things.append({"name": name, "mesh": len(meshes)})
        meshes.append({"name": name, "primitives": primitives})
    body = b"".join(chunks)
    head = {"asset": {"version": "2.0", "generator": "tools/workshop"}, "scene": 0, "scenes": [{"nodes": list(range(len(things)))}],
            "nodes": things, "meshes": meshes, "materials": [{"name": n} for n in NODES], "accessors": accessors, "bufferViews": views,
            "buffers": [{"byteLength": len(body)}]}
    text = json.dumps(head, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(body)))
        f.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        f.write(struct.pack("<II", len(body), 0x004E4942) + body)
