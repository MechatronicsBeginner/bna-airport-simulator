"""The 737-800's wing: fixed part, slats, Krueger panels, double-slotted flaps, spoilers, aileron, fairings of the flap tracks.

Shapes are drawn in cross-sections: c runs along the chord from 0 at the leading edge to 1, h stands square to it, both as shares
of the chord. Body axes as in b738.py: x towards the tail, y up, z towards the left wing, metres.
"""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import brentq

from meshes import Part, closed

_rows = [tuple(map(float, q.split())) for q in open("shapes/airfoil_b737b.dat").read().split("\n")[1:] if len(q.split()) == 2]
_foil = np.array(_rows)
_n = int(np.argmin(_foil[:, 0]))
_up, _low = _foil[:_n + 1][::-1], _foil[_n:]
_c = (1 - np.cos(np.linspace(0, np.pi, 81))) / 2
_yu, _yl = PchipInterpolator(np.sqrt(_up[:, 0]), _up[:, 1])(np.sqrt(_c)), PchipInterpolator(np.sqrt(_low[:, 0]), _low[:, 1])(np.sqrt(_c))
_camber, _half = (_yu + _yl) / 2, (_yu - _yl) / 2
_camber -= _c * _camber[-1]
FOIL_THICKNESS = 2 * _half.max()
_half = np.maximum(_half, 0.0012 * np.minimum(1, _c * 40))
camber_at, half_at = PchipInterpolator(np.sqrt(_c), _camber), PchipInterpolator(np.sqrt(_c), _half)

_z = [1.4, 1.9, 2.5, 3.5, 4.5, 5.9, 6.5, 8, 10, 12, 14, 15, 16, 16.95]
lead_y = PchipInterpolator(_z, [-0.85, -0.74, -0.60, -0.41, -0.25, -0.12, -0.05, 0.12, 0.32, 0.52, 0.72, 0.82, 0.92, 1.02])
trail_y = PchipInterpolator(_z, [-0.80, -0.74, -0.66, -0.52, -0.39, -0.21, -0.13, 0.08, 0.34, 0.58, 0.78, 0.88, 0.97, 1.05])
_ratio = PchipInterpolator([1.4, 3.5, 5.6, 10, 16.95], [0.150, 0.130, 0.120, 0.112, 0.105])

# where one kind of front or rear edge ends and the next begins
FRONT = [("plain", 1.45, 1.85), ("krueger", 1.85, 4.62), ("plain", 4.62, 5.58), ("slat", 5.58, 16.86), ("plain", 16.86, 16.95)]
REAR = [("plain", 1.45, 1.80), ("flap", 1.80, 5.595), ("flap", 5.595, 10.56), ("aileron", 10.56, 14.09), ("plain", 14.09, 16.95)]
SLATS = ((5.60, 8.50), (8.52, 11.37), (11.39, 14.22), (14.24, 16.84))
KRUEGERS = ((1.90, 3.25), (3.28, 4.58))
FLAPS = (("in", 1.82, 5.57), ("out", 5.62, 10.54))
SPOILERS = ((9.58, 10.52), (8.58, 9.55), (7.56, 8.55), (6.62, 7.53), (5.64, 6.59), (2.42, 4.55))
SLAT_TOP, SLAT_LOW = 0.142, 0.050
HINGE = 0.80
SPLIT = 5.595
# the outer flap follows the chord; the inner one lies square to the body, behind the landing gear, so it is given in metres
FLAP_OUT = {"nose": 0.700, "low": 0.708, "spoiler": 0.735, "shroud": 0.885, "end": 0.945, "end_low": 0.915, "aft": 0.921}
FLAP_IN = {"nose": 0.46, "low": 0.50, "spoiler": 0.33, "shroud": 0.80, "end": 1.115, "end_low": 1.010, "aft": 1.032}
SLAT_TURN, FLAP_TURN, AFT_TURN = 25.0, 37.0, 18.0
ATLAS, WING_PX = 4096, 205.0


def lead_x(z):
    return np.maximum(-4.85 + 0.78 * (z - 1.9), -9) * (z < 3.576) + (-2.31 + 0.529 * (z - 5.9)) * (z >= 3.576)


def trail_x(z):
    return 1.38 + 0.2936 * np.maximum(z - 5.6, 0)


def chord(z):
    return np.hypot(trail_x(z) - lead_x(z), trail_y(z) - lead_y(z))


def upper(z, c):
    k = np.sqrt(np.clip(c, 0, 1))
    return camber_at(k) + half_at(k) * _ratio(z) / FOIL_THICKNESS


def lower(z, c):
    k = np.sqrt(np.clip(c, 0, 1))
    return camber_at(k) - half_at(k) * _ratio(z) / FOIL_THICKNESS


def spot(z, c, h):
    """The point of a cross-section in the aircraft."""
    z, c, h = np.broadcast_arrays(np.asarray(z, float), np.asarray(c, float), np.asarray(h, float))
    a = np.stack([lead_x(z), lead_y(z)], -1)
    b = np.stack([trail_x(z), trail_y(z)], -1)
    size = np.linalg.norm(b - a, axis=-1, keepdims=True)
    along = (b - a) / size
    normal = np.stack([-along[..., 1], along[..., 0]], -1)
    p = a + along * size * c[..., None] + normal * size * h[..., None]
    return np.stack([p[..., 0], p[..., 1], z], -1)


def wing_point(z, c, side):
    """A point of the closed wing: c runs from 0 at the leading edge to 1, side is +1 on top, -1 below and 0 in the middle."""
    z, c = np.broadcast_arrays(np.asarray(z, float), np.asarray(c, float))
    return spot(z, c, (upper(z, c) + lower(z, c)) / 2 + side * (upper(z, c) - lower(z, c)) / 2)


def wing_normal(z):
    a = np.stack([trail_x(z) - lead_x(z), trail_y(z) - lead_y(z)], -1)
    a /= np.linalg.norm(a, axis=-1, keepdims=True)
    return np.stack([-a[..., 1], a[..., 0], np.zeros_like(z)], -1)


def edge(z, name):
    """Where a line of the flaps crosses the chord at z."""
    z = np.asarray(z, float)
    inner = (FLAP_IN[name] - lead_x(z)) / (trail_x(z) - lead_x(z))
    return np.where(z < SPLIT, inner, FLAP_OUT[name])


def wing_uv(points, side):
    x, z = points[..., 0], points[..., 2]
    return np.stack([(z - 1.45) * WING_PX + 6, (x + 4.95) * WING_PX + (6 if side > 0 else 2054)], -1) / ATLAS


def patch_uv(points, row, scale, x0, z0):
    """Flat projection into the free right-hand column of the wing picture."""
    return np.stack([3216 + (points[..., 2] - z0) * scale, row + (points[..., 0] - x0) * scale], -1) / ATLAS


def spread(a, b, n, power=1.0):
    return a + (b - a) * np.linspace(0, 1, n) ** power


def lane(a, b, n, power=1.0):
    """Numbers from a to b along each row, where a and b may change from row to row."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a[:, None] + (b - a)[:, None] * np.linspace(0, 1, n)[None] ** power


def curve(points, n):
    """A smooth curve through points (c, h), each given for every row."""
    p = np.stack([np.stack(np.broadcast_arrays(c, h), -1) for c, h in points], 1)
    out = []
    for row in p:
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(row, axis=0), axis=1) ** 0.5)]
        out.append(CubicSpline(s, row)(np.linspace(0, s[-1], n)))
    out = np.array(out)
    return out[..., 0], out[..., 1]


def slope(line):
    """How steep the end of a line (c, h) is, for every row."""
    return (line[1][:, -1] - line[1][:, -2]) / (line[0][:, -1] - line[0][:, -2])


def rounded(top, top_slope, tip, low, low_slope, n=9):
    """The nose of a flap: two quarters of an ellipse that meet at the tip and run on smoothly into the sides."""
    t = np.linspace(0, 1, n)[None]
    k = 0.56

    def quarter(end, steep):
        ahead = end[0] - tip[0]
        a = (end[0] - k * ahead, end[1] - k * ahead * steep)
        b = (tip[0], tip[1] + k * (end[1] - tip[1]))
        return [(end[i][:, None] * (1 - t) ** 3 + 3 * a[i][:, None] * t * (1 - t) ** 2 + 3 * b[i][:, None] * t * t * (1 - t) + tip[i][:, None] * t ** 3) for i in (0, 1)]
    over, under = quarter(top, top_slope), quarter(low, low_slope)
    return tuple(np.concatenate([a, b[:, -2::-1]], 1) for a, b in zip(over, under))


def ruled(part, material, first, second, flip=False, uv=None):
    """A sheet between two curves with the same number of points."""
    part.grid(material, np.stack([first, second]), None if uv is None else np.stack([uv, uv]), flip=flip)


# ---------------------------------------------------------------- fixed wing
def nose_curve(z, gap):
    """The rounded front of the fixed wing behind the slats, from the top skin to the bottom skin. `gap` moves it outwards."""
    middle = (upper(z, 0.052) + lower(z, 0.052)) / 2
    return curve([
        (0 * z + SLAT_TOP + 0.001, upper(z, SLAT_TOP) - 0.0016 + gap * 0.2), (0 * z + 0.115, upper(z, 0.115) - 0.0062 + gap), (0 * z + 0.085, upper(z, 0.085) - 0.0145 + gap),
        (0 * z + 0.060 - gap * 0.7, middle + 0.0125 + gap * 0.6), (0 * z + 0.050 - gap, middle - 0.0045), (0 * z + 0.0535 - gap * 0.8, lower(z, 0.055) + 0.0060 - gap * 0.4),
        (0 * z + 0.067, lower(z, 0.067) + 0.0006)], 26)


def build_wing():
    wing = Part("wing_l")
    edges = sorted({round(q, 3) for zone in FRONT + REAR for q in zone[1:]})
    for z0, z1 in zip(edges[:-1], edges[1:]):
        mid = (z0 + z1) / 2
        front = next(k for k, a, b in FRONT if a <= mid <= b)
        rear = next(k for k, a, b in REAR if a <= mid <= b)
        z = np.linspace(z0, z1, max(2, int((z1 - z0) / 0.45) + 2))
        # the row on the border belongs to this side of it
        side = np.clip(z, z0 + 1e-4, z1 - 1e-4)
        zero, one = 0 * z, 0 * z + 1
        top_from, low_from = (zero + SLAT_TOP, zero + 0.067) if front == "slat" else (zero, zero)
        top_to = {"plain": one, "flap": edge(side, "shroud"), "aileron": zero + HINGE}[rear]
        low_to = {"plain": one, "flap": edge(side, "low"), "aileron": zero + HINGE}[rear]
        power = 1.0 if front == "slat" else 2.0
        top = wing_point(z[:, None], lane(top_from, top_to, 34, power), 1)
        low = wing_point(z[:, None], lane(low_from, low_to, 30, power), -1)
        wing.grid("wing", top, wing_uv(top, 1))
        wing.grid("wing", low, wing_uv(low, -1), flip=True)
        if front == "slat":
            c, h = nose_curve(z, 0.0)
            wing.facing("panel", spot(z[:, None], c, h), wing_point(z, 0.12, 0))
        if rear == "flap":
            # the thin roof over the stowed flap, and the wall ahead of it
            end, step = edge(side, "shroud"), edge(side, "low")
            c = np.concatenate([lane(end, end - 0.6 * (end - step), 5), lane(end - 0.75 * (end - step), step, 5)], 1)
            h = np.concatenate([upper(z[:, None], c[:, :5]) - np.linspace(0.0016, 0.0085, 5)[None], upper(z[:, None], c[:, 5:]) - 0.012 -
                                (upper(z, step) - lower(z, step) - 0.012)[:, None] * np.linspace(0, 1, 5)[None] ** 1.5], 1)
            wing.grid("primer", np.concatenate([top[:, -1:], spot(z[:, None], c, h)], 1))
        elif rear == "aileron":
            n = wing_normal(z) * chord(z)[:, None]
            a, b = top[:, -1], low[:, -1]
            wing.grid("primer", bend(a, b, a - n * 0.012 - [0.05, 0, 0], b + n * 0.012 - [0.05, 0, 0], 6))
    z = np.array([1.45, 1.45])
    root = np.concatenate([wing_point(z[:, None], spread(1, 0, 34, 1.6)[None], 1), wing_point(z[:, None], spread(0, 1, 34, 1.6)[None], -1)], 1)
    root[0, :, 2] = 1.32
    wing.grid("wing", root, wing_uv(root, 1), flip=True)
    z = np.array([16.95])
    c = spread(0, 1, 40, 2.0)
    ruled(wing, "wing", wing_point(z, c, 1), wing_point(z, c, -1), uv=wing_uv(wing_point(z, c, 1), 1))
    for number, track in enumerate(TRACKS, 1):
        canoe(wing, *track, 0.0, track_split(*track), number)
    build_pylon(wing)
    return wing


def bend(a, b, ca, cb, n):
    """A curve from a to b with two control points, row by row."""
    t = np.linspace(0, 1, n)[None, :, None]
    return a[:, None] * (1 - t) ** 3 + 3 * ca[:, None] * t * (1 - t) ** 2 + 3 * cb[:, None] * t * t * (1 - t) + b[:, None] * t ** 3


# ---------------------------------------------------------------- front edge
def build_slats():
    out = []
    for number, (z0, z1) in enumerate(SLATS, 1):
        z = np.linspace(z0, z1, 8)
        part = Part(f"slat_l{number}", wing_point(np.array(z0), 0.05, -1))
        top = wing_point(z[:, None], spread(SLAT_TOP, 0, 22, 1.0)[None] ** 2 / SLAT_TOP, 1)
        low = wing_point(z[:, None], spread(0, SLAT_LOW, 12, 2.0)[None], -1)
        c, h = nose_curve(z, 0.0050)
        c, h = c[:, 1:-3], h[:, 1:-3]
        cove = spot(z[:, None], c[:, ::-1], h[:, ::-1])
        heel = np.stack([low[:, -1], cove[:, 0]], 1)
        lip = np.stack([cove[:, -1], top[:, 0]], 1)
        closed(part, [("bare", top, wing_uv(top, 1)), ("bare", low, wing_uv(low, -1)), ("bare", heel, None), ("panel", cove, None), ("bare", lip, None)], caps="panel")
        for z2 in (z0 + 0.18 * (z1 - z0), z0 + 0.82 * (z1 - z0)):
            track(part, z2, z0, z1)
        out.append(part)
    for number, (z0, z1) in enumerate(KRUEGERS, 1):
        # a panel under the leading edge that swings forward; its free end is folded into a round nose
        z = np.linspace(z0, z1, 6)
        part = Part(f"krueger_l{number}", wing_point(np.array(z0), 0.022, -1))
        c = spread(0.022, 0.108, 12)
        skin = wing_point(z[:, None], c[None], -1)
        depth = np.interp(np.linspace(0, 1, 12), [0, 0.15, 0.72, 0.90, 1.0], [0.016, 0.022, 0.030, 0.052, 0.030])
        inner = skin + wing_normal(z)[:, None] * depth[None, :, None]
        closed(part, [("wing", skin, wing_uv(skin, -1)), ("panel", np.stack([skin[:, -1], inner[:, -1]], 1), None), ("panel", inner[:, ::-1], None),
                      ("panel", np.stack([inner[:, 0], skin[:, 0]], 1), None)], caps="panel")
        out.append(part)
    return out


def track(part, z, z0, z1):
    """A curved rail that a slat slides out on. It reaches back into the wing."""
    turn, slide = np.radians(SLAT_TURN), slat_slide(z0, z1)
    pivot = wing_point(np.array(z0), 0.05, -1)
    size = float(chord(np.array(z)))
    # drawn where it lies with the slat out, then carried back with the slat
    start = spot(np.array(z), 0.100, (upper(z, 0.100) + lower(z, 0.100)) / 2 + 0.006)
    axis = slat_axis(z0, z1)
    root = wing_point(np.array(z), 0.030, 0) + [0, 0.004 * size, 0]
    out = pivot + rotate(root - pivot, axis, turn) + slide
    t = np.linspace(0, 1, 9)[:, None]
    middle = (start + out) / 2 + [0, 0.018 * size, 0]
    line = start * (1 - t) ** 2 + 2 * middle * t * (1 - t) + out * t * t
    line = pivot + rotate(line - slide - pivot, axis, -turn)
    along = np.gradient(line, axis=0)
    across = np.cross(along, [0, 0, 1.0])
    across /= np.linalg.norm(across, axis=1, keepdims=True)
    ring = [line + across * a + np.array([0, 0, b]) for a, b in ((0.030, 0.014), (0.030, -0.014), (-0.030, -0.014), (-0.030, 0.014), (0.030, 0.014))]
    for a, b in zip(ring[:-1], ring[1:]):
        part.facing("steel", np.stack([a, b], 1), line)


def rotate(v, axis, angle):
    k = np.asarray(axis, float) / np.linalg.norm(axis)
    v = np.atleast_2d(v)
    return v * np.cos(angle) + np.cross(k, v) * np.sin(angle) + (v @ k)[:, None] * k * (1 - np.cos(angle))


def slat_axis(z0, z1):
    return wing_point(np.array(z1), 0.05, -1) - wing_point(np.array(z0), 0.05, -1)


def slat_slide(z0, z1):
    """How far a slat slides out, so that its rear edge ends just over the fixed nose with a narrow slot between."""
    moves = []
    pivot, axis = wing_point(np.array(z0), 0.05, -1), slat_axis(z0, z1)
    for z in (z0, z1):
        rear = pivot + rotate(wing_point(np.array(z), SLAT_TOP, 1) - pivot, axis, np.radians(SLAT_TURN))[0]
        moves.append(spot(np.array(z), 0.066, upper(z, 0.085) - 0.0145 + 0.009) - rear)
    middle = np.mean(moves, 0)
    return np.array([middle[0], middle[1], 0.0])


# ---------------------------------------------------------------- flaps
def flap_sections(z, name):
    """The outlines (c, h) of the main and the rear flap at the stations z, from the upper rear edge round the nose and back."""
    side = np.minimum(z, SPLIT - 1e-3) if name == "in" else np.maximum(z, SPLIT + 1e-3)
    nose, roof, end, end_low, aft = (edge(side, k) for k in ("nose", "shroud", "end", "end_low", "aft"))
    start = nose + 0.20 * (end - nose)

    def sink(c, cover, first, thin, deep, blend):
        """How far below the wing's own skin the upper side of a flap lies: thin under the cover's edge, deeper towards its nose."""
        ahead = np.clip((cover - c) / (cover - first), 0, 1)
        return np.where(c < cover, thin + deep * ahead ** 2, thin * np.clip(1 - (c - cover) / blend, 0, 1) ** 2)
    c = lane(end, start, 22)
    top = c, upper(z[:, None], c) - sink(c, roof[:, None], start[:, None], 0.0026, 0.0165, 0.014)
    tip = nose, lower(z, nose + 0.012) + 0.42 * (top[1][:, -1] - lower(z, nose + 0.012))
    under = nose + 0.085 * (end - nose)
    ahead = rounded((top[0][:, -1], top[1][:, -1]), slope(top), tip, (under, lower(z, under) + 0.0006), 0 * z - 0.02)
    c = lane(under, end_low, 16)
    low = c, lower(z[:, None], c) + 0.0006
    lip = end - 0.35 * (end - aft)
    cove = curve([(end_low, lower(z, end_low) + 0.0006), (aft - 0.0035, (upper(z, aft) + lower(z, aft)) / 2 - 0.001), (aft + 0.25 * (end - aft), upper(z, aft + 0.25 * (end - aft)) - 0.0060),
                  (lip, upper(z, lip) - 0.0034), (end, upper(z, end) - 0.0010)], 12)
    rear_from = aft + 0.18 * (1 - aft)
    c = lane(0 * z + 0.9995, rear_from, 14)
    rear_top = c, upper(z[:, None], c) - sink(c, end[:, None], rear_from[:, None], 0.0020, 0.0030, 0.012)
    c2 = aft + 0.10 * (1 - aft)
    rear_tip = aft, (rear_top[1][:, -1] + lower(z, c2)) / 2
    rear_nose = rounded((rear_top[0][:, -1], rear_top[1][:, -1]), slope(rear_top), rear_tip, (c2, lower(z, c2) + 0.0004), 0 * z - 0.02)
    c = lane(c2, 0 * z + 0.9995, 14)
    rear_low = c, lower(z[:, None], c) + 0.0004
    return (top, ahead, low, cove), (rear_top, rear_nose, rear_low)


def build_flaps():
    out = []
    for name, z0, z1 in FLAPS:
        row, x0 = {"in": (1760, 0.2), "out": (1500, 0.1)}[name]
        z = np.linspace(z0, z1, 14)
        main = Part(f"flap_l_{name}", flap_pivot(name, z0))
        aft = Part(f"flap_l_{name}_aft", aft_pivot(name, z0), main.name)
        (top, ahead, low, cove), (rear_top, rear_nose, rear_low) = flap_sections(z, name)
        top, ahead, low, cove, rear_top, rear_nose, rear_low = (spot(z[:, None], *q) for q in (top, ahead, low, cove, rear_top, rear_nose, rear_low))
        closed(main, [("wing", top, patch_uv(top, row, 178, x0, z0)), ("wing", ahead, patch_uv(ahead, row, 178, x0, z0)), ("wing", low, wing_uv(low, -1)), ("panel", cove, None)], caps="panel")
        closed(aft, [("wing", rear_top, patch_uv(rear_top, row, 178, x0, z0)), ("wing", rear_nose, patch_uv(rear_nose, row, 178, x0, z0)), ("wing", rear_low, wing_uv(rear_low, -1))], caps="panel")
        out += [main, aft]
    return out


def flap_pivot(name, z):
    return wing_point(np.array(z), edge(_inside(name, z), "nose") + 0.06, -1)


def aft_pivot(name, z):
    return wing_point(np.array(z), edge(_inside(name, z), "aft"), 0)


def _inside(name, z):
    return min(z, SPLIT - 1e-3) if name == "in" else max(z, SPLIT + 1e-3)


def flap_axis(name, pivot):
    z0, z1 = next((a, b) for n, a, b in FLAPS if n == name)
    return pivot(name, z1) - pivot(name, z0)


def flap_slides(name):
    """The ways of the main and the rear flap to their lowest setting. Each ends with its nose tucked under the edge ahead
    of it and a slot of a good hundredth of the chord."""
    z0, z1 = next((a, b) for n, a, b in FLAPS if n == name)
    mains, rears = [], []
    for z in (z0 + 0.15 * (z1 - z0), z0 + 0.85 * (z1 - z0)):
        size = float(chord(np.array(z)))
        main, rear = flap_sections(np.array([z]), name)
        lay = lambda parts: np.concatenate([spot(np.array([z])[:, None], *q)[0] for q in parts])
        top, back = lay(main[:2]), lay(rear[:2])
        c = float(edge(_inside(name, z), "shroud"))
        over = spot(np.array(z), c, float(upper(z, c)) - 0.0016)
        end = float(edge(_inside(name, z), "end"))
        lip = spot(np.array(z), end, float(upper(z, end)) - 0.001)
        mains.append(tuck(top, flap_pivot(name, z0), flap_axis(name, flap_pivot), -FLAP_TURN, over, 0.012 * size, 0.0135 * size))
        rears.append(tuck(back, aft_pivot(name, z0), flap_axis(name, aft_pivot), -AFT_TURN, lip, 0.004 * size, 0.0095 * size))
    return np.average(mains, 0, (0.35, 0.65)), np.average(rears, 0, (0.35, 0.65))


def tuck(points, pivot, axis, turn, over, ahead, gap):
    """The slide after which the turned outline starts `ahead` of the edge `over` and passes below it at the distance `gap`."""
    p = pivot + rotate(points - pivot, axis, np.radians(turn))
    p[:, 0] += over[0] - ahead - p[:, 0].min()
    line = p[np.argsort(p[:, 0])]

    def room(drop):
        d = line[:, :2] + [0, drop] - over[:2]
        t = np.linspace(0, 1, 8)[:, None, None]
        fine = (d[:-1] * (1 - t) + d[1:] * t).reshape(-1, 2)
        return np.min(np.hypot(fine[:, 0], fine[:, 1])) - gap
    highest = np.interp(over[0], line[:, 0], line[:, 1])
    drop = brentq(room, over[1] - line[:, 1].max() - 6 * gap, over[1] - highest - 0.2 * gap)
    start = pivot + rotate(points - pivot, axis, np.radians(turn))
    return np.array([over[0] - ahead - start[:, 0].min(), drop, 0.0])


# ---------------------------------------------------------------- panels on top, aileron
def solid(part, material, top, low, uv_up, uv_low, back=None):
    """A closed piece from its upper and lower skins, both running from front to back, with end walls."""
    part.grid(material, top, uv_up)
    part.grid(material, low, uv_low, flip=True)
    if back is not None:
        part.grid(material, np.concatenate([top[:, -1:], back, low[:, -1:]], 1), np.repeat(uv_up[:, -1:], back.shape[1] + 2, 1))
    n = max(top.shape[1], low.shape[1])
    pick = [np.linspace(0, q.shape[1] - 1, n).round().astype(int) for q in (top, low)]
    ruled(part, material, top[0][pick[0]], low[0][pick[1]], flip=True, uv=uv_up[0][pick[0]])
    ruled(part, material, top[-1][pick[0]], low[-1][pick[1]], uv=uv_up[-1][pick[0]])


def build_spoilers():
    out = []
    for number, (z0, z1) in enumerate(SPOILERS, 1):
        z = np.linspace(z0, z1, 5)
        n = wing_normal(z)[:, None]
        c = lane(edge(z, "spoiler"), edge(z, "shroud") - 0.002, 9)
        part = Part(f"spoiler_l{number}", wing_point(np.array(z0), c[0, 0], 1))
        skin = wing_point(z[:, None], c, 1)
        top, low = skin + n * 0.005, skin + n * 0.0010
        solid(part, "wing", top, low, wing_uv(top, 1), wing_uv(top, 1))
        out.append(part)
    return out


def build_aileron():
    z = np.linspace(10.60, 14.06, 9)
    n = wing_normal(z) * chord(z)[:, None]
    part = Part("aileron_l", wing_point(np.array(10.60), HINGE + 0.03, 0))
    top = wing_point(z[:, None], spread(HINGE + 0.012, 0.9995, 12)[None], 1)
    low = wing_point(z[:, None], spread(HINGE + 0.012, 0.9995, 12)[None], -1)
    tip = (top[:, 0] + low[:, 0]) / 2 - [0.035, 0, 0]
    round_up = bend(tip, top[:, 0], tip + n * 0.012, top[:, 0] - [0.02, 0, 0], 5)[:, :-1]
    round_low = bend(tip, low[:, 0], tip - n * 0.012, low[:, 0] - [0.02, 0, 0], 5)[:, :-1]
    top, low = np.concatenate([round_up, top], 1), np.concatenate([round_low, low], 1)
    solid(part, "wing", top, low, wing_uv(top, 1), wing_uv(low, -1))
    return part


# ---------------------------------------------------------------- fairings
TRACKS = ((4.45, -0.95, 2.08), (6.42, -0.80, 2.20), (8.92, 0.10, 2.86))
TRACK_TURN = 7.0


def track_split(z0, x0, x1):
    """Where a fairing is parted: just behind the nose of the flap that carries its rear part."""
    nose = lead_x(np.array(z0)) + edge(z0, "nose") * (trail_x(z0) - lead_x(np.array(z0)))
    return float((nose + 0.08 - x0) / (x1 - x0))


def track_shape(z0, x0, x1, t):
    """Middle line, half width and depth of a flap track fairing at t = 0 (front) to 1 (tail)."""
    width = 0.165 * np.clip(np.sin(np.pi * np.clip(t, 0, 1) ** 0.62), 0, 1) ** 0.72
    depth = 0.36 * np.clip(np.sin(np.pi * np.clip(t, 0, 1) ** 0.80), 0, 1) ** 0.80
    x = x0 + (x1 - x0) * t
    c = np.clip((x - lead_x(np.full_like(x, z0))) / (trail_x(z0) - lead_x(np.array(z0))), 0.02, 0.985)
    roof = wing_point(np.full_like(x, z0), c, -1)[..., 1] - 0.10 * np.clip((x - trail_x(z0)) / 0.8, 0, 1) - 0.02
    return x, width, depth, roof


def canoe(part, z0, x0, x1, t0, t1, number):
    t = spread(t0, t1, 22)
    x, width, depth, roof = track_shape(z0, x0, x1, t)
    a = np.linspace(-0.62 * np.pi, 0.62 * np.pi, 25)
    points = np.stack([np.repeat(x[:, None], 25, 1), roof[:, None] - depth[:, None] * (np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.85 + 0.15), z0 + width[:, None] * np.sin(a)], -1)
    uv = np.stack(np.broadcast_arrays(3216 + (x[:, None] - x0) / 3.2 * 860, 2100 + 190 * (number - 1) + (a / np.pi / 1.3 + 0.5) * 180), -1) / ATLAS
    part.grid("wing", points, uv)
    # the open top, seen when the flap has carried the rear part away
    part.facing("primer", np.stack([points[:, 0], points[:, -1]], 1), points.mean(1))
    if t0 > 0:
        part.fan("primer", points[0])
    elif t1 < 1:
        part.fan("primer", points[-1], flip=True)


def build_tracks():
    """The rear parts of the fairings hang on the flaps and swing down with them."""
    out = []
    for number, (z0, x0, x1) in enumerate(TRACKS, 1):
        split = track_split(z0, x0, x1)
        x, _, _, roof = track_shape(z0, x0, x1, np.array([split]))
        part = Part(f"track_l{number}", (x[0], roof[0], z0), "flap_l_in" if z0 < SPLIT else "flap_l_out")
        canoe(part, z0, x0, x1, split + 0.004, 1.0, number)
        out.append(part)
    return out


def build_pylon(wing):
    """The strut that carries the engine, and its tail under the wing."""
    x = np.r_[spread(-4.22, -3.0, 14, 1.6), np.linspace(-2.9, 0.75, 26)]
    half = np.interp(x, [-4.22, -4.1, -3.8, -3.2, -2.0, -0.6, 0.3, 0.75], [0.004, 0.12, 0.21, 0.285, 0.30, 0.25, 0.13, 0.01])
    crown = np.interp(x, [-4.22, -3.9, -3.5, -3.0, -2.5], [-0.26, -0.155, -0.045, 0.02, 0.03])
    under = np.array([wing_point(5.0, np.clip((q + 2.786) / 4.166, 0, 1), -1)[1] for q in x])
    top = np.where(x < -2.35, crown, np.minimum(under + 0.10, 0.03))
    low = np.interp(x, [-4.22, -1.7, -1.2, -0.3, 0.75], [-0.60, -0.75, -0.86, -0.80, -0.42])
    # a rounded roof ahead of the wing, straight walls below it
    a = np.linspace(0, np.pi / 2, 9)
    left = np.concatenate([
        np.stack([np.repeat(x[:, None], 9, 1), top[:, None] - 0.13 * (1 - np.cos(a)) * (half[:, None] / 0.3), 5.0 + half[:, None] * np.sin(a)], -1),
        np.stack([np.repeat(x[:, None], 6, 1), (top - 0.13 * half / 0.3)[:, None] + ((low - top + 0.13 * half / 0.3)[:, None]) * np.linspace(0, 1, 7)[None, 1:], np.repeat((5.0 + half)[:, None], 6, 1)], -1)], 1)
    right = left * [1, 1, -1] + [0, 0, 10.0]
    flat = np.stack([3216 + (left[..., 0] + 4.3) * 160, 2700 + (0.3 - left[..., 1]) * 160], -1) / ATLAS
    wing.grid("wing", left, flat)
    wing.grid("wing", right, flat, flip=True)
    wing.grid("wing", np.stack([left[:, -1], right[:, -1]], 1), np.stack([flat[:, -1], flat[:, -1]], 1))


# ---------------------------------------------------------------- how the parts move
def wing_joints():
    """Axis, turn in degrees and slide in metres to fully out, in body axes, for the left wing."""
    out = {}
    for number, (z0, z1) in enumerate(SLATS, 1):
        out[f"slat_l{number}"] = (slat_axis(z0, z1), SLAT_TURN, slat_slide(z0, z1))
    for number, (z0, z1) in enumerate(KRUEGERS, 1):
        out[f"krueger_l{number}"] = (wing_point(np.array(z1), 0.022, -1) - wing_point(np.array(z0), 0.022, -1), -128, (0, 0, 0))
    for name, _, _ in FLAPS:
        main, rear = flap_slides(name)
        out[f"flap_l_{name}"] = (flap_axis(name, flap_pivot), -FLAP_TURN, main)
        out[f"flap_l_{name}_aft"] = (flap_axis(name, aft_pivot), -AFT_TURN, rear)
    for number, (z0, z1) in enumerate(SPOILERS, 1):
        a, b = (wing_point(np.array(z), edge(z, "spoiler"), 1) for z in (z0, z1))
        out[f"spoiler_l{number}"] = (b - a, 40, (0, 0, 0))
    out["aileron_l"] = (wing_point(np.array(14.06), HINGE + 0.03, 0) - wing_point(np.array(10.60), HINGE + 0.03, 0), 20, (0, 0, 0))
    for number in (1, 2, 3):
        out[f"track_l{number}"] = (np.array([0, 0, 1.0]), -TRACK_TURN, (0, 0, 0))
    return {name: (np.asarray(axis, float) / np.linalg.norm(axis), turn, slide) for name, (axis, turn, slide) in out.items()}
