"""What people on the ramp wear on top of their clothes: a hi-vis vest, a knitted hat, ear defenders. Made to fit whatever is underneath.

Lengths are metres; x points to the person's left, y up and z to the front.
"""
import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
from scipy.ndimage import median_filter, uniform_filter1d

from human import BONES, NUMBER, Part

VEST_WIDE = 0.68  # metres of the body that one half of the vest's picture covers, across and up


def triangles(faces):
    out = []
    for f in faces:
        out.append(f[:3])
        if len(f) == 4:
            out.append([f[0], f[2], f[3]])
    return np.array(out, int).reshape(-1, 3)


class Hull:
    """The outermost surface of what is already worn, found from outside."""

    def __init__(self, parts):
        corners = [p.places[triangles(p.faces)] for p in parts]
        self.scene = rtcore_scene.EmbreeScene()
        self.mesh = TriangleMesh(self.scene, np.concatenate(corners).astype(np.float32))

    def above(self, points, ways, reach):
        """How far the outer surface lies from the points along the ways. Where there is nothing, minus one."""
        found = self.scene.run((points + ways * reach).astype(np.float32), (-ways).astype(np.float32), query="DISTANCE")
        return np.where(found < 2 * reach, reach - found, -1.0)


def share(weights, *names):
    """How much of a corner follows bones whose names start like this."""
    return weights[:, [i for i, b in enumerate(BONES) if b.startswith(names)]].sum(1)


def normals(places, faces):
    t = triangles(faces)
    n = np.cross(places[t[:, 1]] - places[t[:, 0]], places[t[:, 2]] - places[t[:, 0]])
    out = np.zeros_like(places)
    for k in range(3):
        np.add.at(out, t[:, k], n)
    return out / np.maximum(np.linalg.norm(out, axis=1), 1e-12)[:, None]


def _neighbours(count, faces):
    """Pairs of corners that share an edge, and the edges that only one face has, in that face's order."""
    seen = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            seen[(a, b)] = seen.get((a, b), 0) + 1
    rim = [e for e in seen if (e[1], e[0]) not in seen]
    return np.array(list(seen)), rim


def _relax(values, edges, rounds, share_of=0.5, fixed=None):
    values = values.copy()
    both = np.concatenate([edges, edges[:, ::-1]])
    many = np.maximum(np.bincount(both[:, 0], minlength=len(values)), 1)
    for _ in range(rounds):
        total = np.zeros_like(values)
        np.add.at(total, both[:, 0], values[both[:, 1]])
        mean = total / (many[:, None] if values.ndim > 1 else many)
        moved = values + (mean - values) * share_of
        values = moved if fixed is None else np.where(fixed[:, None] if values.ndim > 1 else fixed, values, moved)
    return values


def vest(body, worn):
    """A sleeveless hi-vis vest over what is worn. Its rim is folded in. Returns the part; faces from `part.rim_from` on are the fold."""
    data, places = body.data, body.places
    weights = data.weights
    arm, neck = share(weights, "upperarm", "lowerarm"), share(weights, "neck", "head")
    leg = body.joint("upperleg01.L____head")
    collar = body.joint("clavicle.L____head")
    shoulder = body.joint("upperarm01.L____head")
    keep = []
    for i, f in enumerate(data.faces):
        c = places[f].mean(0)
        opening = 0.055 + 0.30 * max(0.0, c[1] - (collar[1] - 0.14)) if c[2] > collar[2] - 0.01 else 0.0
        if c[1] < leg[1] + 0.02 or arm[f].mean() > 0.45 or neck[f].mean() > 0.28 or abs(c[0]) > shoulder[0] * 0.93:
            continue
        if opening and c[1] > collar[1] - 0.14 and abs(c[0]) < opening - 0.055 + 0.012:
            continue
        keep.append(i)
    faces = [data.faces[i] for i in keep]
    used = np.unique(np.concatenate([np.array(f) for f in faces]))
    number = -np.ones(len(places), int)
    number[used] = np.arange(len(used))
    faces = [[int(number[c]) for c in f] for f in faces]
    p, w = places[used].copy(), weights[used].copy()
    edges, rim = _neighbours(len(p), faces)
    # the cut runs along the body's own faces: straighten it
    rim_edges = np.array(rim)
    on_rim = np.zeros(len(p), bool)
    on_rim[rim_edges.ravel()] = True
    p = np.where(on_rim[:, None], _relax(p, rim_edges, 14, 0.5), p)
    hull = Hull([q for q in worn])
    out = normals(p, faces)
    out = _relax(out, edges, 6)
    out /= np.linalg.norm(out, axis=1)[:, None]
    high = hull.above(p, out, 0.11)
    off = np.maximum(high, 0.0) + 0.009
    # cloth spans the hollows between what sticks out
    for _ in range(3):
        off = np.maximum(_relax(off, edges, 4), off * 0.6 + 0.4 * _relax(off, edges, 2))
    p = p + out * off[:, None]
    p = _relax(p, edges, 3, 0.5, on_rim)
    more = hull.above(p, out, 0.08)
    p += out * np.where(more > -0.004, more + 0.006, 0.0)[:, None]
    # it hangs a little away at the bottom
    low = np.clip(1 - (p[:, 1] - leg[1]) / 0.16, 0, 1)
    p[:, 0] *= 1 + 0.045 * low
    p[:, 2] += np.sign(out[:, 2]) * 0.012 * low
    maps, face_maps = [], []
    face_out = normals(p, faces)
    for f in faces:
        back = face_out[f][:, 2].mean() < 0
        spot = p[f]
        u = 0.25 + (spot[:, 0] if not back else -spot[:, 0]) / VEST_WIDE / 2 + (0.5 if back else 0.0)
        v = (spot[:, 1] - leg[1]) / VEST_WIDE
        face_maps.append(list(range(len(maps), len(maps) + len(f))))
        maps += np.stack([u, v], 1).tolist()
    rim_from = len(faces)
    inner = {}
    extra, extra_w = [], []
    for a, b in rim:
        for c in (a, b):
            if c not in inner:
                inner[c] = len(p) + len(extra)
                extra.append(p[c] - face_out[c] * 0.013)
                extra_w.append(w[c])
        faces.append([b, a, inner[a], inner[b]])
        face_maps.append([len(maps)] * 4)
        maps.append([0.5, 0.02])
    part = Part(np.concatenate([p, extra]), np.concatenate([w, extra_w]), faces, np.array(maps), face_maps)
    part.rim_from = rim_from
    return part


def _head(body):
    """Eye height, and the middle of the skull."""
    data = body.data
    eye = body.joint("eye.L____head")
    skull = body.places[:13380][data.weights[:13380, NUMBER["head"]] > 0.9]
    top = skull[:, 1].max()
    back = skull[skull[:, 1] > eye[1]]
    return eye, np.array([0.0, top - 0.098, (back[:, 2].min() + back[:, 2].max()) / 2]), top


def _bound(count, bone="head"):
    w = np.zeros((count, len(BONES)))
    w[:, NUMBER[bone]] = 1
    return w


def hat(body, around=44, rings=13):
    """A knitted hat pulled over the upper half of the ears, with a turned-up edge."""
    data = body.data
    eye, middle, _ = _head(body)
    bare = Part(body.places, data.weights, [f for f in data.faces if data.weights[f, NUMBER["head"]].min() > 0.6], None, None)
    hull = Hull([bare])
    turn = np.arange(around) / around * 2 * np.pi
    front = (1 + np.cos(turn)) / 2
    edge = eye[1] - 0.030 + 0.075 * front ** 1.5
    start = np.arctan2(edge - middle[1], 0.088)
    rows = []
    for k in range(rings):
        s = k / rings
        tilt = start + (np.pi / 2 - start) * s
        way = np.stack([np.sin(turn) * np.cos(tilt), np.sin(tilt), np.cos(turn) * np.cos(tilt)], 1)
        far = hull.above(np.repeat(middle[None], around, 0), way, 0.25)
        far = median_filter(far, 9, mode="wrap")
        far = uniform_filter1d(far, 5, mode="wrap") + 0.006 + 0.010 * np.sin(np.pi * min(1.0, s * 1.1)) * 0.6
        rows.append((far, way))
    p, w = [], None
    far, way = rows[0]
    lifted = 0.055  # how high the turned-up edge is
    outer = [middle + way * (far + 0.002)[:, None], middle + way * (far + 0.009)[:, None]]
    up = outer[1] + np.array([0, lifted * 0.5, 0]) + way * [0.002, 0, 0.002]
    top = middle + rows[2][1] * (rows[2][0] + 0.010)[:, None]
    fold = middle + rows[2][1] * (rows[2][0] + 0.001)[:, None] + [0, 0.004, 0]
    layers = [outer[0], outer[1], up, top, fold] + [middle + v * f[:, None] for f, v in rows[3:]]
    p = np.concatenate(layers + [np.array([[0, 0, 0]])])
    far, way = rows[-1]
    p[-1] = middle + [0, far.mean() + 0.004, 0]
    faces, maps, face_maps = [], [], []
    count = len(layers)
    for k in range(count):
        for i in range(around + 1):
            maps.append([i / around, k / count])
    maps.append([0.5, 1.0])
    for k in range(count - 1):
        for i in range(around):
            j = (i + 1) % around
            faces.append([k * around + i, k * around + j, (k + 1) * around + j, (k + 1) * around + i])
            a, b = k * (around + 1) + i, (k + 1) * (around + 1) + i
            face_maps.append([a, a + 1, b + 1, b])
    k = count - 1
    for i in range(around):
        faces.append([k * around + i, k * around + (i + 1) % around, len(p) - 1])
        a = k * (around + 1) + i
        face_maps.append([a, a + 1, len(maps) - 1])
    return Part(p, _bound(len(p)), faces, np.array(maps), face_maps)


def muffs(body, over=0.0):
    """Ear defenders: two cups and the band between them, `over` metres above the bare head. The first faces are the cups."""
    data = body.data
    eye, middle, top = _head(body)
    head = body.places[:13380][data.weights[:13380, NUMBER["head"]] > 0.9]
    level = eye[1] - 0.022
    near = head[(np.abs(head[:, 1] - level) < 0.025) & (np.abs(head[:, 2] - middle[2]) < 0.05)]
    ear = near[near[:, 0] > near[:, 0].max() - 0.012].mean(0)
    p, faces = [], []
    turn = np.arange(20) / 20 * 2 * np.pi
    outline = [(0.018, 0.88), (0.004, 1.0), (-0.004, 1.02), (-0.012, 1.0), (-0.024, 0.90), (-0.032, 0.62), (-0.034, 0.0)]
    for s in (1, -1):
        first = len(p)
        for out, wide in outline:
            for a in turn:
                p.append([s * (ear[0] + 0.004 - out), level + 0.041 * wide * np.sin(a), ear[2] + 0.033 * wide * np.cos(a)])
        for k in range(len(outline) - 1):
            for i in range(20):
                j = (i + 1) % 20
                f = [first + k * 20 + i, first + k * 20 + j, first + (k + 1) * 20 + j, first + (k + 1) * 20 + i]
                faces.append(f if s < 0 else f[::-1])
    cups = len(faces)
    high = top + over - level + 0.006
    wide = ear[0] + 0.022
    first = len(p)
    steps = 22
    for k in range(steps + 1):
        a = np.pi * k / steps
        way = np.array([np.cos(a), np.sin(a), 0])
        spot = np.array([wide * np.sign(way[0]) * abs(way[0]) ** 0.8, level + high * abs(way[1]) ** 0.85, middle[2] * 0.6 + ear[2] * 0.4])
        for thick, deep in ((0, -0.011), (0, 0.011), (0.006, 0.011), (0.006, -0.011)):
            p.append(spot + way * thick + [0, 0, deep])
    for k in range(steps):
        for i in range(4):
            j = (i + 1) % 4
            a, b = first + k * 4, first + (k + 1) * 4
            faces.append([a + i, b + i, b + j, a + j])
    p = np.array(p)
    part = Part(p, _bound(len(p)), faces, np.full((1, 2), 0.5), [[0] * len(f) for f in faces])
    part.cups = cups
    return part
