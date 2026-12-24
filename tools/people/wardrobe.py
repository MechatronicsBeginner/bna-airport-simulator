"""What people on the ramp wear on top of their clothes: a hi-vis vest, a knitted hat, ear defenders. Made to fit whatever is underneath.

Lengths are metres; x points to the person's left, y up and z to the front.
"""
import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.spatial import cKDTree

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
    """A sleeveless hi-vis vest over what is worn. Its rim is folded in; `part.rim` are the places of its edge."""
    data, places = body.data, body.places
    weights = data.weights
    arm, neck = share(weights, "upperarm", "lowerarm", "wrist", "finger", "metacarpal"), share(weights, "neck", "head")
    leg = body.joint("upperleg01.L____head")
    collar = body.joint("clavicle.L____head")
    shoulder = body.joint("upperarm01.L____head")
    torso = [f for f in data.faces if arm[f].mean() < 0.7 and neck[f].mean() < 0.7 and places[f][:, 1].max() > leg[1]]
    # inside of all of these lines the cloth stays: hem, collar, the V in front and the two armholes
    value = np.minimum(places[:, 1] - leg[1] - 0.02, (0.28 - neck) * 0.12)
    deep = places[:, 1] - collar[1] + 0.14
    notch = np.where(places[:, 2] > collar[2] - 0.01, np.abs(places[:, 0]) - 0.30 * deep - 0.012, 1.0)
    value = np.minimum(value, np.where(deep > 0, notch, 1.0))
    for side in (-1, 1):
        ring = places[(np.abs(arm - 0.42) < 0.17) & (places[:, 0] * side > 0)]
        pit = ring[ring[:, 1] < np.quantile(ring[:, 1], 0.08)].mean(0)
        up = np.array([shoulder[0] * 0.90 - pit[0] * side, shoulder[1] + 0.05 - pit[1]])
        up /= np.linalg.norm(up)
        beyond = (places[:, 0] * side - pit[0] * side + 0.012) * up[1] - (places[:, 1] - pit[1]) * up[0]
        # below the armpit the side of the body stays
        value = np.minimum(value, np.maximum(-beyond, pit[1] - 0.02 - places[:, 1]))
    p, w, faces = _cut(places, weights, torso, value)
    edges, rim = _neighbours(len(p), faces)
    rim_edges = np.array(rim)
    on_rim = np.zeros(len(p), bool)
    on_rim[rim_edges.ravel()] = True
    # the cut runs along the body's own faces: straighten it
    p = np.where(on_rim[:, None], _relax(p, rim_edges, 10), p)
    limbs = ("upperarm", "lowerarm", "wrist", "finger", "upperleg", "lowerleg")
    hull = Hull([q.only([i for i, f in enumerate(q.faces) if share(q.weights[f], *limbs).mean() < 0.42 and share(q.weights[f], "neck", "head").mean() < 0.4])
                 for q in worn])
    out = _relax(normals(p, faces), edges, 6)
    out /= np.linalg.norm(out, axis=1)[:, None]
    off = np.maximum(hull.above(p, out, 0.11), 0.0) + 0.009
    # cloth spans the hollows between what sticks out
    for _ in range(3):
        off = np.maximum(_relax(off, edges, 4), off * 0.6 + 0.4 * _relax(off, edges, 2))
    p = _hang(_relax(p + out * off[:, None], edges, 3, 0.5, on_rim), shoulder[1] - 0.10)
    p = _relax(p, edges, 3, 0.5, on_rim)
    _clear(p, faces, hull)
    p = np.where(on_rim[:, None], _relax(p, rim_edges, 12), p)
    _clear(p, faces, hull, rounds=2)
    maps, face_maps, spot = [], [], {}
    face_out = normals(p, faces)
    for f in faces:
        back = face_out[f][:, 2].mean() < 0
        for c in f:
            if (c, back) not in spot:
                spot[(c, back)] = len(maps)
                u = 0.25 + (-1 if back else 1) * p[c, 0] / VEST_WIDE / 2 + (0.5 if back else 0.0)
                maps.append([u, (p[c, 1] - leg[1]) / VEST_WIDE])
        face_maps.append([spot[(c, back)] for c in f])
    inner, extra, extra_w = {}, [], []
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
    part.rim = p[on_rim]
    return part


def _cut(places, weights, faces, value, near=0.004):
    """Cuts faces along the line where `value` is zero and keeps the part above it. Corners closer than `near` stay whole."""
    value = np.where(np.abs(value) < near, 0.0, value)
    number, p, w, out = {}, [], [], []

    def corner(a, b=None):
        key = a if b is None else (min(a, b), max(a, b))
        if key not in number:
            number[key] = len(p)
            t = 0.0 if b is None else value[a] / (value[a] - value[b])
            p.append(places[a] if b is None else places[a] + (places[b] - places[a]) * t)
            w.append(weights[a] if b is None else weights[a] + (weights[b] - weights[a]) * t)
        return number[key]

    for f in faces:
        if value[f].max() <= 0:
            continue
        around = []
        for a, b in zip(f, f[1:] + f[:1]):
            if value[a] >= 0:
                around.append(corner(a))
            if value[a] * value[b] < 0:
                around.append(corner(a, b))
        if len(around) == 5:
            out.append([around[0], around[3], around[4]])
            around = around[:4]
        if len(around) > 2:
            out.append(around)
    return np.array(p), np.array(w), out


def _hang(p, chest, narrower=0.10):
    """Lets a cloth fall from the widest part above instead of following the waist."""
    middle = np.array([0.0, (p[:, 2].min() + p[:, 2].max()) / 2])
    flat = p[:, [0, 2]] - middle
    far, turn = np.linalg.norm(flat, axis=1), np.arctan2(flat[:, 0], flat[:, 1])
    out = far.copy()
    for i in np.flatnonzero(p[:, 1] < chest):
        above = (np.abs(np.angle(np.exp(1j * (turn - turn[i])))) < 0.12) & (p[:, 1] > p[i, 1]) & (p[:, 1] < chest)
        if above.any():
            out[i] = max(far[i], (far[above] - narrower * (p[above, 1] - p[i, 1])).max())
    p = p.copy()
    p[:, [0, 2]] = middle + flat * (out / far)[:, None]
    return p


def _clear(p, faces, hull, gap=0.007, rounds=6):
    """Lifts a cloth until nothing underneath looks out, also between its corners. Changes `p`."""
    owners, spots = [], []
    for f in faces:
        n = len(f)
        spots.append(f + [f[0]] * (4 - n))
        for i in range(n):
            spots.append([f[i], f[(i + 1) % n]] * 2)
    spots = np.array(spots)
    for _ in range(rounds):
        out = normals(p, faces)
        way = out[spots].mean(1)
        way /= np.linalg.norm(way, axis=1)[:, None]
        more = hull.above(p[spots].mean(1), way, 0.05)
        lift = np.zeros(len(p))
        need = np.where(more > -gap + 0.001, more + gap, 0.0)
        for k in range(4):
            np.maximum.at(lift, spots[:, k], need)
        if not lift.any():
            break
        p += out * np.minimum(lift, 0.012)[:, None]


def under(cloth, part, inside=0.022, reach=0.06):
    """The faces of a part that a vest hides for certain, so that they need not be drawn and cannot poke through."""
    outer = cloth.places[:len(cloth.places) - len(cloth.rim)]
    tree, rim = cKDTree(outer), cKDTree(cloth.rim)
    near, which = tree.query(part.places)
    deep = rim.query(outer)[0] > inside
    # from the front one looks up under the hem
    hidden = (near < reach) & deep[which] & (part.places[:, 1] > cloth.rim[:, 1].min() + 0.08)
    hidden &= share(part.weights, "upperarm", "lowerarm", "wrist", "finger", "neck", "head") < 0.3
    return part.only([i for i, f in enumerate(part.faces) if not hidden[f].all()])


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


def hat(body, around=44, rings=11):
    """A knitted hat pulled over the upper half of the ears, with a turned-up edge. `part.top` is how high it stands above the skull."""
    data = body.data
    eye, middle, top = _head(body)
    hull = Hull([Part(body.places, data.weights, [f for f in data.faces if data.weights[f, NUMBER["head"]].min() > 0.6], None, None)])
    turn = np.arange(around) / around * 2 * np.pi
    front = (1 + np.cos(turn)) / 2
    start = np.arctan2(eye[1] - 0.030 + 0.070 * front ** 1.5 - middle[1], 0.088)

    def row(tilt, off):
        way = np.stack([np.sin(turn) * np.cos(tilt), np.sin(tilt), np.cos(turn) * np.cos(tilt)], 1)
        far = median_filter(hull.above(np.repeat(middle[None], around, 0), way, 0.25), 9, mode="wrap")
        return middle + way * (uniform_filter1d(far, 5, mode="wrap") + off)[:, None]

    cuff = 0.50  # radians: about five centimetres
    layers = [row(start, 0.001), row(start - 0.01, 0.007), row(start + cuff / 2, 0.0095), row(start + cuff, 0.0085), row(start + cuff + 0.02, 0.003)]
    for k in range(1, rings):
        s = k / rings
        first = start + cuff + 0.03
        layers.append(row(first + (np.pi / 2 - first) * s, 0.005 + 0.007 * np.sin(np.pi * min(1.0, s * 1.2))))
    count = len(layers)
    tip = middle + [0, np.linalg.norm(layers[-1] - middle, axis=1).mean() + 0.002, 0]
    p = np.concatenate(layers + [tip[None]])
    maps = [[i / around, k / count] for k in range(count) for i in range(around + 1)] + [[0.5, 1.0]]
    faces, face_maps = [], []
    for k in range(count - 1):
        for i in range(around):
            j = (i + 1) % around
            faces.append([k * around + i, k * around + j, (k + 1) * around + j, (k + 1) * around + i])
            a, b = k * (around + 1) + i, (k + 1) * (around + 1) + i
            face_maps.append([a, a + 1, b + 1, b])
    k = count - 1
    for i in range(around):
        faces.append([k * around + i, k * around + (i + 1) % around, len(p) - 1])
        face_maps.append([k * (around + 1) + i, k * (around + 1) + i + 1, len(maps) - 1])
    part = Part(p, _bound(len(p)), faces, np.array(maps), face_maps)
    part.top = tip[1] - top
    return part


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
    high = top + over - level - 0.004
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
