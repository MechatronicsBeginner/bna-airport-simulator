"""Builds the 737-800 as smooth surfaces with separate moving parts. Everything is at rest: flaps, slats and spoilers in.

Body axes: x towards the tail, y up, z towards the left wing, metres. x = 0 lies between the main wheels, about 0.3 m ahead of them.
"""
import json
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator, RectBivariateSpline
from scipy.ndimage import gaussian_filter

from meshes import Part, to_godot, write_glb

SHAPES = np.load("shapes/b738.npz", allow_pickle=True)
NOSE, TAIL = float(SHAPES["nose"]), float(SHAPES["tail"])


# ---------------------------------------------------------------- body
def station(x):
    d = np.maximum(np.asarray(x, float) - NOSE, 0)
    return np.where(d < 9, np.sqrt(d), 3 + (d - 9) / 6)


def place(s):
    s = np.asarray(s, float)
    return NOSE + np.where(s < 3, s * s, 9 + (s - 3) * 6)


_t = SHAPES["body_t"]
_wrap = np.r_[_t[-9:-1] - 2 * np.pi, _t, _t[1:9] + 2 * np.pi]
_grid = SHAPES["body_r"]
_body = RectBivariateSpline(SHAPES["body_s"], _wrap, np.c_[_grid[:, -9:-1], _grid, _grid[:, 1:9]])


def axis(x):
    return np.interp(station(x), SHAPES["line_s"], SHAPES["line_y"])


def body_radius(x, t):
    """Distance from the middle line to the skin. Angle 0 is the top, positive to the left."""
    s = station(x)
    return np.maximum(_body.ev(s, t), 0) * np.clip(s / 0.06, 0, 1)


_lift = SHAPES["bulge_r"] - body_radius(SHAPES["bulge_x"][:, None], SHAPES["bulge_t"][None, :])
_lift = np.where(SHAPES["bulge_r"] > 0, np.maximum(_lift, -0.06), -0.06)
_lift = gaussian_filter(np.pad(_lift, ((2, 2), (0, 0)), constant_values=-0.06), (1.1, 0.9), mode="nearest")[2:-2]
_bulge = RectBivariateSpline(SHAPES["bulge_x"], SHAPES["bulge_t"], _lift)


def bulge_lift(x, t):
    """How far the fairing between wing and body stands out of the skin. Below zero there is none."""
    t = np.abs(t)
    inside = (x > SHAPES["bulge_x"][0]) & (x < SHAPES["bulge_x"][-1]) & (t > SHAPES["bulge_t"][0])
    return np.where(inside, _bulge.ev(x, t), -0.06)


def around(x, t, r):
    return np.stack([np.broadcast_to(x, r.shape), axis(x) + r * np.cos(t), r * np.sin(t)], -1)


def body_uv(x, t):
    return np.stack(np.broadcast_arrays((x - NOSE) / (TAIL - NOSE), (t + np.pi) / (2 * np.pi)), -1)


def build_body():
    body = Part("body")
    s = np.r_[np.linspace(0, 3, 100), np.linspace(3, station(4.6), 14)[1:], np.linspace(station(4.6), station(TAIL), 46)[1:]]
    x, t = np.meshgrid(place(s), np.linspace(-np.pi, np.pi, 105), indexing="ij")
    points = around(x, t, body_radius(x, t))
    body.grid("body", points, body_uv(x, t), flip=True)
    ring = points[-1, :-1]
    middle = ring.mean(0)
    inner = middle + (ring - middle) * 0.80 - [0.02, 0, 0]
    deep = middle + (ring - middle) * 0.66 - [0.45, 0, 0]
    body.grid("steel", np.stack([np.r_[ring, ring[:1]], np.r_[inner, inner[:1]]]), flip=True)
    body.grid("soot", np.stack([np.r_[inner, inner[:1]], np.r_[deep, deep[:1]]]), flip=True)
    body.fan("soot", deep, flip=True)
    x, t = np.meshgrid(np.linspace(-5.95, 3.35, 94), np.radians(np.linspace(62, 298, 119)), indexing="ij")
    t = np.where(t > np.pi, t - 2 * np.pi, t)
    r = body_radius(x, t) + bulge_lift(x, t)
    wrapped = body_uv(x, t)
    wrapped[..., 1] = np.where(t < 0, wrapped[..., 1] + 1, wrapped[..., 1])
    body.grid("body", around(x, t, r), wrapped, flip=True)
    for x0, up, size in ((-7.4, 1, 0.34), (-1.8, 1, 0.22), (3.4, 1, 0.30), (-9.6, -1, 0.34), (5.6, -1, 0.30), (-13.2, -1, 0.16)):
        blade(body, x0, up, size)
    return body


def blade(part, x0, up, size):
    """A small radio antenna on the top or the belly."""
    t = 0.0 if up > 0 else np.pi
    h = np.linspace(0, 1, 7)
    base = float(axis(x0) + up * body_radius(np.array([x0]), np.array([t]))[0]) - up * 0.02
    c = np.linspace(0, 1, 9)
    thick = 0.10 * np.sqrt(c) * (1 - c) * 2.4 * size
    chord = size * (1 - 0.45 * h)
    lead = x0 + size * 0.55 * h
    left = np.stack([lead[:, None] + chord[:, None] * c, np.broadcast_to((base + up * h * size)[:, None], (7, 9)), thick * (1 - 0.6 * h[:, None])], -1)
    right = left * [1, 1, -1]
    part.grid("white", left, flip=up > 0)
    part.grid("white", right, flip=up < 0)


# ---------------------------------------------------------------- wing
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
_camber_at, _half_at = PchipInterpolator(np.sqrt(_c), _camber), PchipInterpolator(np.sqrt(_c), _half)

_z = [1.4, 1.9, 2.5, 3.5, 4.5, 5.9, 6.5, 8, 10, 12, 14, 15, 16, 16.95]
_lead_y = PchipInterpolator(_z, [-0.85, -0.74, -0.60, -0.41, -0.25, -0.12, -0.05, 0.12, 0.32, 0.52, 0.72, 0.82, 0.92, 1.02])
_trail_y = PchipInterpolator(_z, [-0.80, -0.74, -0.66, -0.52, -0.39, -0.21, -0.13, 0.08, 0.34, 0.58, 0.78, 0.88, 0.97, 1.05])
_ratio = PchipInterpolator([1.4, 3.5, 5.6, 10, 16.95], [0.150, 0.130, 0.120, 0.112, 0.105])


def lead_x(z):
    return np.maximum(-4.85 + 0.78 * (z - 1.9), -9) * (z < 3.576) + (-2.31 + 0.529 * (z - 5.9)) * (z >= 3.576)


def trail_x(z):
    return 1.38 + 0.2936 * np.maximum(z - 5.6, 0)


def wing_point(z, c, side):
    """A point of the closed wing: c runs from 0 at the leading edge to 1, side is +1 on top and -1 below."""
    z, c = np.broadcast_arrays(np.asarray(z, float), np.asarray(c, float))
    a = np.stack([lead_x(z), _lead_y(z)], -1)
    b = np.stack([trail_x(z), _trail_y(z)], -1)
    chord = np.linalg.norm(b - a, axis=-1, keepdims=True)
    along = (b - a) / chord
    normal = np.stack([-along[..., 1], along[..., 0]], -1)
    k = np.sqrt(np.clip(c, 0, 1))
    offset = _camber_at(k) + side * _half_at(k) * _ratio(z) / FOIL_THICKNESS
    p = a + along * chord * c[..., None] + normal * chord * offset[..., None]
    return np.stack([p[..., 0], p[..., 1], z], -1)


def wing_normal(z):
    a = np.stack([trail_x(z) - lead_x(z), _trail_y(z) - _lead_y(z)], -1)
    a /= np.linalg.norm(a, axis=-1, keepdims=True)
    return np.stack([-a[..., 1], a[..., 0], np.zeros_like(z)], -1)


def chord(z):
    return np.hypot(trail_x(z) - lead_x(z), _trail_y(z) - _lead_y(z))


ATLAS, WING_PX = 4096, 205.0


def wing_uv(points, side):
    x, z = points[..., 0], points[..., 2]
    return np.stack([(z - 1.45) * WING_PX + 6, (x + 4.95) * WING_PX + (6 if side > 0 else 2054)], -1) / ATLAS


def patch_uv(points, row, scale, x0, z0):
    """Flat projection into the free right-hand column of the wing picture."""
    return np.stack([3216 + (points[..., 2] - z0) * scale, row + (points[..., 0] - x0) * scale], -1) / ATLAS


def spread(a, b, n, power=1.0):
    return a + (b - a) * np.linspace(0, 1, n) ** power


def bend(a, b, ca, cb, n):
    """A curve from a to b with two control points, row by row."""
    t = np.linspace(0, 1, n)[None, :, None]
    return a[:, None] * (1 - t) ** 3 + 3 * ca[:, None] * t * (1 - t) ** 2 + 3 * cb[:, None] * t * t * (1 - t) + b[:, None] * t ** 3


def ruled(part, material, first, second, flip=False, uv=None):
    """A sheet between two curves with the same number of points."""
    part.grid(material, np.stack([first, second]), None if uv is None else np.stack([uv, uv]), flip=flip)


SLAT_TOP, SLAT_LOW = 0.142, 0.042
SHROUD, FLAP_LOW, HINGE = 0.885, 0.705, 0.80
FRONT = [("plain", 1.45, 1.85), ("krueger", 1.85, 4.62), ("plain", 4.62, 5.58), ("slat", 5.58, 16.86), ("plain", 16.86, 16.95)]
REAR = [("plain", 1.45, 1.80), ("flap", 1.80, 10.56), ("aileron", 10.56, 14.09), ("plain", 14.09, 16.95)]


def front_curve(z, gap=0.0):
    """The rounded front of the fixed wing behind the slats, from the top skin to the bottom skin."""
    c = chord(z)[:, None]
    a, b = wing_point(z, SLAT_TOP, 1), wing_point(z, SLAT_LOW, -1)
    shift = np.array([gap, 0, 0])
    return bend(a, b, a + (wing_point(z, SLAT_TOP - 0.03, 1) - a) * 3.0 + shift, b + np.c_[-0.045 * c[:, 0], 0.012 * c[:, 0], 0 * z] + shift, 14)


def build_wing():
    wing = Part("wing_l")
    edges = sorted({round(q, 3) for zone in FRONT + REAR for q in zone[1:]})
    for z0, z1 in zip(edges[:-1], edges[1:]):
        mid = (z0 + z1) / 2
        front = next(k for k, a, b in FRONT if a <= mid <= b)
        rear = next(k for k, a, b in REAR if a <= mid <= b)
        z = np.linspace(z0, z1, max(2, int((z1 - z0) / 0.45) + 2))
        top_from = SLAT_TOP if front == "slat" else 0.0
        low_from = SLAT_LOW if front == "slat" else 0.0
        top_to = {"plain": 1.0, "flap": SHROUD, "aileron": HINGE}[rear]
        low_to = {"plain": 1.0, "flap": FLAP_LOW, "aileron": HINGE}[rear]
        power = 1.0 if front == "slat" else 2.0
        top = wing_point(z[:, None], spread(top_from, top_to, 34, power)[None], 1)
        low = wing_point(z[:, None], spread(low_from, low_to, 30, power)[None], -1)
        wing.grid("wing", top, wing_uv(top, 1))
        wing.grid("wing", low, wing_uv(low, -1), flip=True)
        if front == "slat":
            nose = front_curve(z)
            wing.grid("primer", nose, flip=False)
        n = wing_normal(z) * chord(z)[:, None]
        if rear == "flap":
            under = np.stack([wing_point(z, c, 1) - n * d for c, d in ((SHROUD, 0.002), (0.84, 0.007), (0.78, 0.011), (0.735, 0.016))], 1)
            wall = bend(under[:, -1], wing_point(z, FLAP_LOW, -1), under[:, -1] - [0.02, 0.05, 0], wing_point(z, FLAP_LOW, -1) + [0.0, 0.05, 0], 6)
            wing.grid("primer", np.concatenate([top[:, -1:], under, wall[:, 1:]], 1))
        elif rear == "aileron":
            a, b = top[:, -1], low[:, -1]
            wing.grid("primer", bend(a, b, a - n * 0.012 - [0.05, 0, 0], b + n * 0.012 - [0.05, 0, 0], 6))
    z = np.array([1.45, 1.45])
    root = np.concatenate([wing_point(z[:, None], spread(1, 0, 34, 1.6)[None], 1), wing_point(z[:, None], spread(0, 1, 34, 1.6)[None], -1)], 1)
    root[0, :, 2] = 0.55
    wing.grid("wing", root, wing_uv(root, 1), flip=True)
    z = np.array([16.95])
    c = spread(0, 1, 40, 2.0)
    ruled(wing, "wing", wing_point(z, c, 1), wing_point(z, c, -1), uv=wing_uv(wing_point(z, c, 1), 1))
    build_fairings(wing)
    build_pylon(wing)
    return wing


def solid(part, material, upper, lower, uv_up, uv_low, back=None):
    """A closed piece from its upper and lower skins, both running from front to back, with end walls."""
    part.grid(material, upper, uv_up)
    part.grid(material, lower, uv_low, flip=True)
    if back is not None:
        part.grid(material, np.concatenate([upper[:, -1:], back, lower[:, -1:]], 1), np.repeat(uv_up[:, -1:], back.shape[1] + 2, 1))
    n = max(upper.shape[1], lower.shape[1])
    pick = [np.linspace(0, q.shape[1] - 1, n).round().astype(int) for q in (upper, lower)]
    ruled(part, material, upper[0][pick[0]], lower[0][pick[1]], flip=True, uv=uv_up[0][pick[0]])
    ruled(part, material, upper[-1][pick[0]], lower[-1][pick[1]], uv=uv_up[-1][pick[0]])


def build_slats():
    out = []
    for number, (z0, z1) in enumerate(((5.60, 8.50), (8.52, 11.37), (11.39, 14.22), (14.24, 16.84)), 1):
        z = np.linspace(z0, z1, 8)
        part = Part(f"slat_l{number}", wing_point(np.array(z0), 0.05, -1))
        upper = wing_point(z[:, None], spread(0, SLAT_TOP, 18, 2.0)[None], 1)
        lower = wing_point(z[:, None], spread(0, SLAT_LOW, 9, 2.0)[None], -1)
        part.grid("bare", upper, wing_uv(upper, 1))
        part.grid("bare", lower, wing_uv(lower, -1), flip=True)
        inner = front_curve(z, 0.012)
        part.grid("primer", inner, flip=True)
        m = 14
        outer = np.concatenate([upper[:, ::-1], lower[:, 1:]], 1)
        pick = np.linspace(0, outer.shape[1] - 1, m).round().astype(int)
        ruled(part, "bare", outer[0][pick], inner[0])
        ruled(part, "bare", outer[-1][pick], inner[-1], flip=True)
        out.append(part)
    for number, (z0, z1) in enumerate(((1.90, 3.25), (3.28, 4.58)), 1):
        # a flat panel under the leading edge that swings forward
        z = np.linspace(z0, z1, 6)
        part = Part(f"krueger_l{number}", wing_point(np.array(z0), 0.022, -1))
        skin = wing_point(z[:, None], spread(0.022, 0.105, 9)[None], -1)
        n = wing_normal(z)[:, None] * 0.045
        part.grid("wing", skin - n * 0.05, wing_uv(skin, -1), flip=True)
        part.grid("primer", skin + n * np.sin(np.linspace(0.25, np.pi - 0.1, 9))[None, :, None])
        out.append(part)
    return out


def build_flaps():
    out = []
    for name, z0, z1, row, x0 in (("in", 1.82, 5.57, 1760, -0.75), ("out", 5.62, 10.54, 1500, 0.1)):
        z = np.linspace(z0, z1, 12)
        n = wing_normal(z) * chord(z)[:, None]
        main = Part(f"flap_l_{name}", wing_point(np.array(z0), 0.76, -1))
        rear = spread(0.745, 0.945, 16)
        drop = 0.019 * (1 - np.clip((rear - 0.865) / 0.022, 0, 1))
        skin = wing_point(z[:, None], rear[None], 1) - n[:, None] * drop[None, :, None]
        belly = wing_point(z[:, None], spread(0.722, 0.915, 14)[None], -1) + n[:, None] * 0.0004
        tip = wing_point(z, 0.700, -1) + n * 0.016
        upper = np.concatenate([bend(tip, skin[:, 0], tip + n * 0.022, skin[:, 0] - (skin[:, 1] - skin[:, 0]) * 2.0, 9)[:, :-1], skin], 1)
        lower = np.concatenate([bend(tip, belly[:, 0], tip - n * 0.011, belly[:, 0] - (belly[:, 1] - belly[:, 0]) * 0.8, 6)[:, :-1], belly], 1)
        back = (upper[:, -1:] + lower[:, -1:]) / 2 - [0.03, 0, 0]
        solid(main, "wing", upper, lower, patch_uv(upper, row, 178, x0, z0), wing_uv(lower, -1), back)
        aft = Part(f"flap_l_{name}_aft", wing_point(np.array(z0), 0.925, -1), main.name)
        z = np.linspace(z0 + 0.05, z1 - 0.05, 12)
        n = wing_normal(z) * chord(z)[:, None]
        rear = spread(0.918, 0.9995, 12)
        skin = wing_point(z[:, None], rear[None], 1) - n[:, None] * (0.0045 * (1 - np.clip((rear - 0.94) / 0.01, 0, 1)))[None, :, None]
        belly = wing_point(z[:, None], spread(0.920, 0.9995, 10)[None], -1)
        tip = (skin[:, 0] + belly[:, 0]) / 2 - [0.012, 0, 0] * 1
        upper, lower = np.concatenate([tip[:, None], skin], 1), np.concatenate([tip[:, None], belly], 1)
        solid(aft, "wing", upper, lower, patch_uv(upper, row, 178, x0, z0), wing_uv(lower, -1))
        out += [main, aft]
    return out


def build_spoilers():
    out = []
    spans = ((9.58, 10.52), (8.58, 9.55), (7.56, 8.55), (6.62, 7.53), (5.64, 6.59), (2.42, 4.55))
    for number, (z0, z1) in enumerate(spans, 1):
        z = np.linspace(z0, z1, 5)
        n = wing_normal(z)[:, None]
        c = spread(0.735 if number < 6 else 0.76, SHROUD - 0.002, 9)
        part = Part(f"spoiler_l{number}", wing_point(np.array(z0), c[0], 1))
        skin = wing_point(z[:, None], c[None], 1)
        upper, lower = skin + n * 0.004, skin + n * 0.0015
        solid(part, "wing", upper, lower, wing_uv(upper, 1), wing_uv(upper, 1))
        out.append(part)
    return out


def build_aileron():
    z = np.linspace(10.60, 14.06, 9)
    n = wing_normal(z) * chord(z)[:, None]
    part = Part("aileron_l", wing_point(np.array(10.60), HINGE + 0.03, 0))
    upper = wing_point(z[:, None], spread(HINGE + 0.012, 0.9995, 12)[None], 1)
    lower = wing_point(z[:, None], spread(HINGE + 0.012, 0.9995, 12)[None], -1)
    tip = (upper[:, 0] + lower[:, 0]) / 2 - [0.035, 0, 0]
    round_up = bend(tip, upper[:, 0], tip + n * 0.012, upper[:, 0] - [0.02, 0, 0], 5)[:, :-1]
    round_low = bend(tip, lower[:, 0], tip - n * 0.012, lower[:, 0] - [0.02, 0, 0], 5)[:, :-1]
    upper, lower = np.concatenate([round_up, upper], 1), np.concatenate([round_low, lower], 1)
    solid(part, "wing", upper, lower, wing_uv(upper, 1), wing_uv(lower, -1))
    return part


TRACKS = ((4.45, -0.95, 2.08), (6.42, -0.80, 2.20), (8.92, 0.10, 2.86))
TRACK_SPLIT = 0.42


def track_shape(z0, x0, x1, t):
    """Middle line, half width and depth of a flap track fairing at t = 0 (front) to 1 (tail)."""
    width = 0.165 * np.clip(np.sin(np.pi * np.clip(t, 0, 1) ** 0.62), 0, 1) ** 0.72
    depth = 0.36 * np.clip(np.sin(np.pi * np.clip(t, 0, 1) ** 0.80), 0, 1) ** 0.80
    x = x0 + (x1 - x0) * t
    c = np.clip((x - lead_x(np.full_like(x, z0))) / (trail_x(z0) - lead_x(np.array(z0))), 0.02, 0.985)
    roof = wing_point(np.full_like(x, z0), c, -1)[..., 1] - 0.10 * np.clip((x - trail_x(z0)) / 0.8, 0, 1) - 0.02
    return x, width, depth, roof


def build_fairings(wing):
    for number, (z0, x0, x1) in enumerate(TRACKS, 1):
        canoe(wing, z0, x0, x1, 0.0, TRACK_SPLIT, number)


def canoe(part, z0, x0, x1, t0, t1, number):
    t = spread(t0, t1, 22)
    x, width, depth, roof = track_shape(z0, x0, x1, t)
    a = np.linspace(-0.62 * np.pi, 0.62 * np.pi, 25)
    points = np.stack([np.repeat(x[:, None], 25, 1), roof[:, None] - depth[:, None] * (np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.85 + 0.15), z0 + width[:, None] * np.sin(a)], -1)
    uv = np.stack(np.broadcast_arrays(3216 + (x[:, None] - x0) / 3.2 * 860, 2100 + 190 * (number - 1) + (a / np.pi / 1.3 + 0.5) * 180), -1) / ATLAS
    part.grid("wing", points, uv)
    if t0 > 0:
        part.fan("primer", points[0])
    elif t1 < 1:
        part.fan("primer", points[-1], flip=True)


def build_tracks():
    out = []
    for number, (z0, x0, x1) in enumerate(TRACKS, 1):
        x, _, _, roof = track_shape(z0, x0, x1, np.array([TRACK_SPLIT]))
        part = Part(f"track_l{number}", (x[0], roof[0], z0))
        canoe(part, z0, x0, x1, TRACK_SPLIT + 0.004, 1.0, number)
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


# ---------------------------------------------------------------- wingtip
def build_winglet():
    """The curved-up wingtip of most 737-800s, 2.4 m tall."""
    part = Part("winglet_l", (3.54, 1.02, 16.95))
    s = np.r_[np.linspace(0, 1.1, 15), np.linspace(1.1, 2.62, 14)[1:]]
    tilt = np.radians(6 + (81 - 6) * np.clip(s / 1.1, 0, 1) ** 1.05)
    step = np.diff(s, prepend=0)
    z = 16.95 + np.cumsum(np.cos(tilt) * step)
    y = 1.02 + np.cumsum(np.sin(tilt) * step)
    lead = 3.535 + np.interp(s, [0, 0.3, 1.1, 2.62], [0, 0.17, 0.78, 1.88])
    trail = 4.712 + np.interp(s, [0, 0.5, 1.1, 2.62], [0, 0.10, 0.26, 0.90])
    lead[-3:] += [0.02, 0.07, 0.20]
    size = trail - lead
    c = spread(0, 1, 26, 2.0)
    k = np.sqrt(c)
    ratio = np.interp(s, [0, 0.8, 2.62], [0.105, 0.085, 0.075]) / FOIL_THICKNESS
    n = np.stack([np.zeros_like(s), np.cos(tilt), -np.sin(tilt)], -1)
    middle = np.stack([lead[:, None] + size[:, None] * c, np.repeat(y[:, None], 26, 1), np.repeat(z[:, None], 26, 1)], -1)
    fade = np.interp(s, [0, 0.8], [1, 0.35])[:, None]
    up = middle + n[:, None] * (size[:, None] * (_camber_at(k) * fade + _half_at(k) * ratio[:, None]))[..., None]
    low = middle + n[:, None] * (size[:, None] * (_camber_at(k) * fade - _half_at(k) * ratio[:, None]))[..., None]
    uv = np.stack([3150 + (middle[..., 0] - 3.4) * 380, 1040 - np.broadcast_to(s[:, None], middle.shape[:2]) * 380], -1) / ATLAS
    part.grid("tail", up, uv)
    part.grid("tail", low, uv + [0, 1060 / ATLAS], flip=True)
    ruled(part, "tail", up[-1], low[-1], uv=uv[-1])
    return part


# ---------------------------------------------------------------- tail
TAIL_PX = 250.0


def tail_uv(points, side):
    return np.stack([(points[..., 0] - 7.2) * TAIL_PX + 4, (9.98 - points[..., 1]) * TAIL_PX + (4 if side > 0 else 2054)], -1) / ATLAS


def slab(c, ratio):
    """Half thickness of a symmetrical tail surface, per metre of chord."""
    c = np.clip(c, 0, 1)
    return ratio / 0.2 * (0.2969 * np.sqrt(c) - 0.1260 * c - 0.3516 * c ** 2 + 0.2843 * c ** 3 - 0.1015 * c ** 4)


def fin_lead(y):
    return 12.87 + 0.8285 * (y - 4.2)


def fin_trail(y):
    return 17.78 + 0.2405 * (y - 2.3)


def fin_hinge(y):
    return 16.24 + 0.388 * (y - 2.3)


def fin_point(y, c, side):
    size = fin_trail(y) - fin_lead(y)
    return np.stack(np.broadcast_arrays(fin_lead(y) + size * c, y, side * size * slab(c, np.interp(y, [2, 5, 9.9], [0.112, 0.100, 0.092]))), -1)


def build_fin():
    fin, rudder = Part("fin"), Part("rudder", (float(fin_hinge(2.24)), 2.24, 0))
    y = np.r_[np.linspace(1.9, 9.6, 30), [9.72, 9.82, 9.89, 9.92]]
    shrink = np.r_[np.ones(30), [0.94, 0.80, 0.55, 0.05]][:, None, None]
    limit = (fin_hinge(y) - fin_lead(y)) / (fin_trail(y) - fin_lead(y))
    for side in (1, -1):
        c = limit[:, None] * spread(0, 1, 34, 2.0)[None]
        p = fin_point(y[:, None], c, side) * (1 - np.array([0, 0, 1]) * (1 - shrink))
        fin.grid("tail", p, tail_uv(p, side), flip=side > 0)
    # the cap above the rudder reaches the trailing edge
    top = np.r_[np.linspace(9.575, 9.72, 4), [9.82, 9.89, 9.92]]
    thin = np.array([1, 1, 0.98, 0.94, 0.80, 0.55, 0.05])[:, None, None]
    ends = []
    for side in (1, -1):
        from_c = (fin_hinge(top) - fin_lead(top)) / (fin_trail(top) - fin_lead(top))
        p = fin_point(top[:, None], from_c[:, None] + (0.999 - from_c[:, None]) * spread(0, 1, 12)[None], side) * (1 - np.array([0, 0, 1]) * (1 - thin))
        fin.grid("tail", p, tail_uv(p, side), flip=side > 0)
        ends.append(p[0])
    ruled(fin, "tail", ends[0], ends[1], flip=True, uv=tail_uv(ends[0], 1))
    a, b = fin_point(y, limit, 1), fin_point(y, limit, -1)
    fin.grid("primer", bend(a, b, a - [0.07, 0, 0], b - [0.07, 0, 0], 7), flip=True)
    # rudder, with a rounded front that tucks into the fin
    y = np.linspace(2.24, 9.55, 26)
    limit = (fin_hinge(y) + 0.02 - fin_lead(y)) / (fin_trail(y) - fin_lead(y))
    sheets = {}
    for side in (1, -1):
        c = limit[:, None] + (0.999 - limit[:, None]) * spread(0, 1, 16)[None]
        p = fin_point(y[:, None], c, side)
        tip = p[:, 0] * [1, 1, 0] - [0.06, 0, 0]
        p = np.concatenate([bend(tip, p[:, 0], tip + [0, 0, 0.05 * side], p[:, 0] - [0.03, 0, 0], 6)[:, :-1], p], 1)
        rudder.grid("tail", p, tail_uv(p, side), flip=side > 0)
        sheets[side] = p
    ruled(rudder, "tail", sheets[1][-1], sheets[-1][-1], uv=tail_uv(sheets[1][-1], 1))
    ruled(rudder, "tail", sheets[1][0], sheets[-1][0], flip=True, uv=tail_uv(sheets[1][0], 1))
    # the long low fin ahead of the fin
    x = np.linspace(7.25, 14.2, 40)
    ridge = 2.50 + (x - 7.25) / 4.0
    ridge = np.where(x > 12.6, 3.8375 + (x - 12.6) * 0.62, ridge)
    skin = axis(x) + body_radius(x, 0 * x) - 0.06
    base = np.interp(x, [7.25, 9, 12.6, 14.2], [0.05, 0.13, 0.27, 0.26])
    crown = np.interp(x, [7.25, 9, 12.6, 14.2], [0.02, 0.035, 0.06, 0.05])
    h = np.linspace(0, 1, 12)
    for side in (1, -1):
        up = skin[:, None] + (ridge - skin)[:, None] * np.sin(h * np.pi / 2)
        across = side * (crown[:, None] + (base - crown)[:, None] * (1 - h) ** 1.7) * np.sqrt(np.clip(1 - h ** 6, 0, 1))
        p = np.stack([np.repeat(x[:, None], 12, 1), up, across], -1)
        fin.grid("tail", p, tail_uv(p, side), flip=side < 0)
    return fin, rudder


def stab_uv(points, side):
    return np.stack([3216 + points[..., 2] * 118, (points[..., 0] - 13.9) * 118 + (10 if side > 0 else 730)], -1) / ATLAS


def stab_point(z, c, side):
    lead, trail = 14.07 + 0.690 * z, 17.99 + 0.243 * z
    size = trail - lead
    return np.stack(np.broadcast_arrays(lead + size * c, 1.655 + 0.123 * z + side * size * slab(c, np.interp(z, [0, 7.2], [0.112, 0.098])), z), -1)


def build_stab():
    stab, elevator = Part("stab_l", (15.9, 1.72, 0)), Part("elevator_l", (17.13, 1.75, 0.62), "stab_l")
    hinge = 0.735
    z = np.r_[np.linspace(0.25, 6.95, 22), [7.05, 7.12, 7.165, 7.18]]
    shrink = np.r_[np.ones(22), [0.93, 0.78, 0.5, 0.05]][:, None]
    for side in (1, -1):
        p = stab_point(z[:, None], hinge * spread(0, 1, 30, 2.0)[None], side)
        middle = 1.655 + 0.123 * z[:, None]
        p[..., 1] = middle + (p[..., 1] - middle) * shrink
        stab.grid("wing", p, stab_uv(p, side), flip=side < 0)
        if side > 0:
            a = p[:, -1]
        else:
            stab.grid("primer", bend(a, p[:, -1], a - [0.05, 0, 0], p[:, -1] - [0.05, 0, 0], 6))
    z = np.linspace(0.62, 6.90, 18)
    sheets = []
    for side in (1, -1):
        p = stab_point(z[:, None], spread(hinge + 0.008, 0.999, 14)[None], side)
        tip = (stab_point(z, hinge + 0.008, 1) + stab_point(z, hinge + 0.008, -1)) / 2 - [0.05, 0, 0]
        p = np.concatenate([bend(tip, p[:, 0], tip + [0, 0.04 * side, 0], p[:, 0] - [0.03, 0, 0], 6)[:, :-1], p], 1)
        sheets.append(p)
    solid(elevator, "wing", sheets[0], sheets[1], stab_uv(sheets[0], 1), stab_uv(sheets[1], -1))
    return stab, elevator


# ---------------------------------------------------------------- engine
FAN_Y, FAN_Z, LIP = -1.20, 5.16, -5.345
# where the thrust reverser's sliding sleeve begins, and how far it slides back
SLEEVE, SLEEVE_TRAVEL = -3.28, 0.52
_pt = SHAPES["pod_t"]
_pod = RectBivariateSpline(SHAPES["pod_x"], np.r_[_pt[-7:-1] - 2 * np.pi, _pt, _pt[1:7] + 2 * np.pi], np.c_[SHAPES["pod_r"][:, -7:-1], SHAPES["pod_r"], SHAPES["pod_r"][:, 1:7]])


def ring(x, r, t):
    return np.stack(np.broadcast_arrays(x, FAN_Y + r * np.cos(t), FAN_Z + r * np.sin(t)), -1)


def turned(part, material, profile, n=64, flip=False, uv=None):
    """A surface of revolution about the fan's axis from (x, radius) pairs."""
    profile = np.array(profile, float)
    t = np.linspace(-np.pi, np.pi, n + 1)
    part.grid(material, ring(profile[:, :1], profile[:, 1:], t[None]), uv, flip=not flip)


def build_engine():
    pod = Part("engine_l", (-3.4, FAN_Y, FAN_Z), "wing_l")
    sleeve = Part("sleeve_l", (SLEEVE, FAN_Y, FAN_Z), "engine_l")
    t = np.linspace(-np.pi, np.pi, 97)
    join = -5.06
    outer_join = _pod.ev(join, t)
    crest = np.interp(np.abs(t), [0, np.pi / 2, np.pi], [0.772, 0.806, 0.768])
    a = np.linspace(0, 1, 15)[:, None]
    # outside of the lip: leaves the highlight square to the airflow and ends almost level where the cowl begins
    k = join - LIP
    lip_x = LIP + k * a ** 2
    reach = outer_join - crest
    lip_r = crest + reach * (a * (2 - a))
    def cowl(part, x0, x1, n):
        x = np.linspace(x0, x1, n)[:, None]
        p = ring(x, _pod.ev(np.broadcast_to(x, (n, 97)), np.broadcast_to(t, (n, 97))), t[None])
        part.grid("pod", p, np.stack(np.broadcast_arrays((x - LIP) / 3.75, (t + np.pi) / (2 * np.pi)), -1), flip=True)
    cowl(pod, join, SLEEVE, 21)
    cowl(sleeve, SLEEVE, -1.61, 20)
    # what the sleeve uncovers: rings of vanes that turn the fan's air forward, over a dark wall
    def inside(x, gap):
        return ring(np.full((1, 97), x), _pod.ev(np.full(97, SLEEVE), t)[None] - gap, t[None])
    pod.grid("primer", np.concatenate([inside(SLEEVE, 0.0), inside(SLEEVE, 0.05), inside(SLEEVE + 0.02, 0.11)]), flip=True)
    # its rear end flares out until it meets the sleeve, which has to pass over it when it closes
    last = SLEEVE + SLEEVE_TRAVEL + 0.10
    flare = ring(np.full((1, 97), last), _pod.ev(np.full(97, last), t)[None] - 0.036, t[None])
    pod.grid("soot", np.concatenate([inside(SLEEVE + 0.02, 0.11), inside(last - 0.12, 0.11), flare]), flip=True)
    for k in range(11):
        front = SLEEVE + 0.035 + k * (SLEEVE_TRAVEL - 0.03) / 11
        vane = np.concatenate([inside(front, 0.035), inside(front + 0.022, 0.108)])
        pod.grid("steel", vane, flip=True)
        pod.grid("steel", vane)
    for q in np.linspace(-np.pi, np.pi, 14, endpoint=False):
        across = np.array([q - 0.012, q + 0.012])
        outer = _pod.ev(np.full(2, SLEEVE), across)
        beam = np.stack([ring(np.full(2, SLEEVE + 0.02), outer - 0.032, across), ring(np.full(2, SLEEVE + SLEEVE_TRAVEL + 0.06), outer - 0.032, across)])
        pod.grid("steel", beam, flip=True)
    sleeve.grid("primer", np.concatenate([inside(SLEEVE, 0.0), inside(SLEEVE + 0.01, 0.028)]))
    sleeve.grid("soot", np.concatenate([inside(SLEEVE + 0.01, 0.028), inside(-2.6, 0.03)]))
    for turned_round in (False, True):  # a wall across the gap, so that no daylight shows behind the last vane
        sleeve.grid("soot", np.concatenate([inside(SLEEVE + 0.03, 0.026), inside(SLEEVE + 0.04, 0.17)]), flip=turned_round)
    pod.grid("lip", ring(lip_x, lip_r, t[None]), flip=True)
    throat = np.interp(np.abs(t), [0, np.pi / 2, np.pi], [0.700, 0.728, 0.700])
    inside_x = LIP + 0.30 * a ** 2
    pod.grid("lip", ring(inside_x, crest + (throat - crest) * (a * (2 - a)), t[None]))
    b = np.linspace(0, 1, 10)[:, None]
    pod.grid("liner", ring(LIP + 0.30 + 0.26 * b, throat + (0.785 - throat) * b ** 2 * (3 - 2 * b), t[None]), flip=False)
    turned(pod, "liner", [(-4.785, 0.785), (-4.40, 0.79), (-3.9, 0.80)], flip=True)
    # guide vanes behind the fan
    for q in np.linspace(0, 2 * np.pi, 40, endpoint=False):
        r = np.linspace(0.36, 0.79, 4)
        front = ring(np.full(4, -4.12), r, np.full(4, q))
        back = ring(np.full(4, -3.88), r, np.full(4, q + 0.10))
        pod.grid("steel", np.stack([front, back]))
        pod.grid("steel", np.stack([front, back]), flip=True)
    turned(pod, "soot", [(-4.44, 0.33), (-3.9, 0.42), (-3.85, 0.80)])
    # exhaust: thin edge of the cowl, dark channel, hot core and its plug
    edge = ring(np.full((1, 97), -1.61), _pod.ev(np.full(97, -1.61), t)[None], t[None])
    lip_in = ring(np.full((1, 97), -1.625), _pod.ev(np.full(97, -1.61), t)[None] - 0.016, t[None])
    sleeve.grid("lip", np.concatenate([edge, lip_in]), flip=True)
    deep = ring(np.full((1, 97), -2.7), _pod.ev(np.full(97, -2.0), t)[None] - 0.05, t[None])
    sleeve.grid("soot", np.concatenate([lip_in, deep]), flip=True)
    turned(pod, "steel", [(-2.75, 0.62), (-2.2, 0.625), (-1.85, 0.605), (-1.55, 0.565), (-1.25, 0.505), (-0.95, 0.445), (-0.72, 0.395)])
    turned(pod, "soot", [(-0.72, 0.395), (-0.73, 0.38), (-1.35, 0.40), (-1.5, 0.25)])
    turned(pod, "steel", [(-1.5, 0.27), (-1.1, 0.262), (-0.8, 0.22), (-0.55, 0.155), (-0.32, 0.085), (-0.17, 0.035), (-0.13, 0.0)])
    turned(pod, "soot", [(-2.7, 1.0), (-2.72, 0.6)])
    fan = Part("fan_l", (-4.62, FAN_Y, FAN_Z), "engine_l")
    fan.add("blade", SHAPES["fan_points"], SHAPES["fan_faces"][:, ::-1], None, crease=40)
    cone = np.array([(-5.03, 0.0), (-5.022, 0.03), (-5.00, 0.066), (-4.95, 0.115), (-4.88, 0.168), (-4.79, 0.215), (-4.70, 0.243), (-4.60, 0.255), (-4.45, 0.26)])
    t = np.linspace(-np.pi, np.pi, 49)
    turned(fan, "spinner", cone, 48, uv=np.stack(np.broadcast_arrays(0.5 + 0.49 * cone[:, 1:] / 0.26 * np.cos(t)[None], 0.5 + 0.49 * cone[:, 1:] / 0.26 * np.sin(t)[None]), -1))
    # what the eye sees instead of the fan once it turns fast
    blur = Part("blur_l", (-4.62, FAN_Y, FAN_Z), "engine_l")
    r = np.linspace(0.24, 0.778, 12)[:, None]
    turned(blur, "blur", np.c_[np.interp(r[:, 0], [0.24, 0.5, 0.778], [-4.76, -4.72, -4.66]), r[:, 0]], 64, uv=np.stack(np.broadcast_arrays(r / 0.785, 0 * r + t[None, :1] * 0 + np.linspace(0, 1, 65)[None]), -1))
    turned(blur, "spinner_blur", cone, 48, uv=np.stack(np.broadcast_arrays(cone[:, 1:] / 0.26, np.linspace(0, 1, 49)[None]), -1))
    return pod, sleeve, fan, blur


# ---------------------------------------------------------------- landing gear
def tube(part, material, a, b, r0, r1=None, n=20, caps=True):
    a, b = np.array(a, float), np.array(b, float)
    r1 = r0 if r1 is None else r1
    d = (b - a) / np.linalg.norm(b - a)
    side = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0, 0])
    side /= np.linalg.norm(side)
    other = np.cross(d, side)
    t = np.linspace(0, 2 * np.pi, n + 1)
    circle = np.cos(t)[:, None] * side + np.sin(t)[:, None] * other
    part.grid(material, np.stack([a + circle * r0, b + circle * r1]), flip=True)
    if caps:
        part.fan(material, (a + circle * r0)[:-1], flip=True)
        part.fan(material, (b + circle * r1)[:-1])


def slab_box(part, material, corners, thick):
    """A flat plate from four corners in order, with a thickness along its own normal."""
    p = np.array(corners, float)
    n = np.cross(p[1] - p[0], p[3] - p[0])
    n = n / np.linalg.norm(n) * thick
    q = p + n
    v = np.vstack([p, q])
    faces = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7]]
    for i in range(4):
        j = (i + 1) % 4
        faces += [[i, j, j + 4], [i, j + 4, i + 4]]
    part.add(material, v, np.array(faces), crease=30)


def wheel(part, z, radius, half, rim, outward, main=True):
    """One tyre on its rim, turned about the axle."""
    cx, cy = part.pivot[0], part.pivot[1]
    t = np.linspace(-np.pi, np.pi, 57)

    def turn(material, profile, flip=False):
        q = np.array(profile, float)
        points = np.stack(np.broadcast_arrays(cx + q[:, :1] * np.sin(t), cy + q[:, :1] * np.cos(t), z + q[:, 1:] * outward), -1)
        part.grid(material, points, flip=flip == (outward < 0))
    groove = 0.010 if main else 0.007
    tread = []
    lanes = 5 if main else 4
    for k in range(lanes):
        a, b = (-0.70 + 1.40 * (k + 0.07) / lanes) * half, (-0.70 + 1.40 * (k + 0.93) / lanes) * half
        crown = [radius - 0.10 * half * (abs(q) / half) ** 2.6 for q in (a, b)]
        tread += [(crown[0] - groove, a - 0.004), (crown[0], a), (crown[1], b), (crown[1] - groove, b + 0.004)]
    wall = [(0.965, 0.80), (0.935, 0.90), (0.88, 0.975), (0.80, 1.0), (0.70, 0.975), (0.61, 0.90), (rim / radius + 0.012, 0.80)]
    profile = [(r * radius, -w * half) for r, w in reversed(wall)] + tread[1:-1] + [(r * radius, w * half) for r, w in wall]
    turn("tyre", profile, flip=True)
    turn("hub", [(rim + 0.008, 0.80 * half), (rim + 0.006, 0.86 * half), (rim - 0.010, 0.86 * half), (rim - 0.022, 0.74 * half), (rim * 0.86, 0.62 * half), (rim * 0.62, 0.50 * half), (rim * 0.50, 0.52 * half),
                 (rim * 0.44, 0.66 * half), (rim * 0.40, 0.72 * half), (rim * 0.12, 0.74 * half), (0.0, 0.74 * half)], flip=True)
    turn("soot", [(rim + 0.006, -0.80 * half), (rim * 0.93, -0.70 * half), (rim * 0.90, -0.2 * half), (rim * 0.3, -0.15 * half), (0.0, -0.15 * half)])
    # bolts and cooling holes read as small dark dots around the hub
    for q in np.linspace(0, 2 * np.pi, 9 if main else 7, endpoint=False):
        middle = np.array([cx + 0.72 * rim * np.sin(q), cy + 0.72 * rim * np.cos(q), z + outward * (0.565 * half)])
        s = np.linspace(0, 2 * np.pi, 9)[:-1]
        disc = middle + np.stack([np.cos(s), np.sin(s), 0 * s], 1) * rim * 0.085 + [0, 0, outward * 0.004]
        part.fan("soot", disc, flip=outward < 0)


def build_main_gear():
    ax, ay, az = 0.29, -2.50, 2.86
    gear = Part("gear_main_l", (0.28, -0.62, 2.88))
    slide = Part("slide_main_l", (0.285, -1.90, az), "gear_main_l")
    tube(gear, "strut", (0.28, -0.58, az), (0.285, -1.90, az), 0.125, 0.115, 28)
    tube(gear, "strut", (0.285, -1.84, az), (0.285, -1.93, az), 0.135, 0.135, 28)
    tube(slide, "chrome", (0.285, -1.45, az), (0.29, -2.38, az), 0.088, 0.088, 28)
    tube(slide, "strut", (0.29, -2.36, az), (0.29, -2.60, az), 0.112, 0.100, 28)
    tube(slide, "strut", (ax, ay, az - 0.62), (ax, ay, az + 0.62), 0.058, 0.058, 18)
    links = torque_links("main_l", (0.17, -1.92, az), (0.17, -2.47, az), -0.24, 0.075, 0.03, 0.026, "gear_main_l", "slide_main_l")
    tube(gear, "strut", (0.43, -1.62, az - 0.02), (0.43, -1.12, 2.34), 0.050, 0.050, 14)
    tube(gear, "strut", (0.43, -1.12, 2.34), (0.43, -0.60, 1.84), 0.055, 0.055, 14)
    tube(gear, "steel", (0.43, -1.12, 2.28), (0.43, -1.12, 2.42), 0.070, 0.070, 14)
    tube(gear, "strut", (0.18, -1.78, az), (-0.06, -0.80, az), 0.045, 0.045, 14)
    for k, (dx, dz) in enumerate(((0.13, 0.06), (0.14, 0.0), (0.12, -0.07))):  # brake lines
        tube(gear, "soot", (0.285 + dx, -0.75, az + dz), (0.285 + dx, -1.86, az + dz * 0.9), 0.009, 0.009, 6, False)
        # the loop below the leg hangs from the sliding half
        tube(slide, "soot", (0.285 + dx, -1.84, az + dz * 0.9), (0.29 + 0.16, -2.18, az + dz * 1.6), 0.009, 0.009, 6, False)
        tube(slide, "soot", (0.29 + 0.16, -2.18, az + dz * 1.6), (0.29 + 0.05, -2.46, az + dz * 3.2), 0.009, 0.009, 6, False)
    # the door that rides on the leg, slightly bowed
    y = np.linspace(-0.66, -1.80, 10)
    for sheet, material, flip in ((0.0, "white", False), (-0.018, "primer", True)):
        x = np.linspace(-0.16, 0.56, 7)
        bow = 0.030 * (1 - ((x - 0.2) / 0.36) ** 2)
        taper = np.interp(y, [-1.80, -1.55, -0.66], [0.55, 1, 1])
        points = np.stack([0.2 + (x[None] - 0.2) * taper[:, None], np.repeat(y[:, None], 7, 1), az + 0.195 + bow[None] + sheet + 0 * y[:, None]], -1)
        gear.grid(material, points, flip=flip)
    axle = Part("wheel_main_l", (ax, ay, az), "slide_main_l")
    wheel(axle, az + 0.43, 0.565, 0.21, 0.275, 1)
    wheel(axle, az - 0.43, 0.565, 0.21, 0.275, -1)
    for side in (-1, 1):  # brake packs, still
        tube(slide, "steel", (ax, ay, az + side * 0.16), (ax, ay, az + side * 0.30), 0.19, 0.19, 28)
    return [gear, slide, axle] + links


# how the torque links fold: the gap between their two hinges with the leg hanging free, and the length of one link
LINKS = {}


def torque_links(name, top, bottom, reach, wide, narrow, thick, above, below):
    """Two hinged links that keep the wheels straight while the leg slides. They fold as the leg is pressed in."""
    knee = ((top[0] + reach), (top[1] + bottom[1]) / 2)
    upper, lower = Part(f"link_{name}_up".replace("_l_up", "_up_l"), top, above), Part(f"link_{name}_low".replace("_l_low", "_low_l"), bottom, below)
    for part, end in ((upper, top), (lower, bottom)):
        for side in (-1, 1):
            tube(part, "strut", (end[0], end[1], end[2] + wide * side), (knee[0], knee[1], end[2] + narrow * side), thick, thick * 0.85, 10)
    tube(lower, "steel", (knee[0], knee[1], top[2] - narrow * 2.3), (knee[0], knee[1], top[2] + narrow * 2.3), thick * 0.9, thick * 0.9, 10)
    LINKS[name.split("_")[0]] = {"gap": top[1] - bottom[1], "arm": float(np.hypot(reach, (top[1] - bottom[1]) / 2)), "ahead": reach < 0}
    return [upper, lower]


def build_nose_gear():
    ax, ay = -15.50, -2.48
    gear = Part("gear_nose", (-15.50, -1.20, 0))
    turn = Part("gear_nose_turn", (-15.50, -1.95, 0), "gear_nose")
    slide = Part("slide_nose", (-15.50, -1.95, 0), "gear_nose_turn")
    tube(gear, "strut", (-15.50, -1.00, 0), (-15.50, -1.92, 0), 0.095, 0.090, 24)
    tube(gear, "strut", (-15.50, -1.20, -0.34), (-15.50, -1.20, 0.34), 0.05, 0.05, 14)
    tube(gear, "strut", (-15.50, -1.72, 0), (-16.45, -1.08, 0), 0.040, 0.040, 14)
    tube(gear, "strut", (-15.50, -1.74, 0), (-15.50, -1.86, 0), 0.115, 0.115, 24)
    for side in (-1, 1):  # steering cylinders
        tube(gear, "strut", (-15.95, -1.80, 0.13 * side), (-15.60, -1.80, 0.13 * side), 0.040, 0.040, 12)
        tube(gear, "chrome", (-15.62, -1.80, 0.13 * side), (-15.50, -1.80, 0.13 * side), 0.020, 0.020, 10)
    tube(turn, "strut", (-15.50, -1.88, 0), (-15.50, -1.98, 0), 0.105, 0.105, 24)
    tube(slide, "chrome", (-15.50, -1.50, 0), (-15.50, -2.36, 0), 0.062, 0.062, 24)
    tube(slide, "strut", (-15.50, -2.34, 0), (-15.50, -2.56, 0), 0.080, 0.070, 20)
    tube(slide, "strut", (ax, ay, -0.27), (ax, ay, 0.27), 0.036, 0.036, 14)
    links = torque_links("nose", (-15.42, -1.92, 0), (-15.42, -2.44, 0), 0.25, 0.055, 0.022, 0.020, "gear_nose_turn", "slide_nose")
    tube(gear, "strut", (-15.60, -1.60, 0), (-15.68, -1.60, 0), 0.085, 0.10, 20)
    tube(gear, "lamp", (-15.68, -1.60, 0), (-15.685, -1.60, 0), 0.090, 0.088, 20)
    axle = Part("wheel_nose", (ax, ay, 0), "slide_nose")
    wheel(axle, 0.205, 0.343, 0.098, 0.19, 1, False)
    wheel(axle, -0.205, 0.343, 0.098, 0.19, -1, False)
    doors = []
    for name, side in (("l", 1), ("r", -1)):
        door = Part(f"gear_nose_door_{name}", (-16.2, -1.09, 0.34 * side))
        x = np.linspace(-17.10, -15.34, 12)
        h = np.linspace(0, 1, 7)
        for sheet, material in ((0.0, "belly"), (-0.014, "primer")):
            y = -1.09 - 0.40 * h
            points = np.stack([np.repeat(x[:, None], 7, 1), np.repeat(y[None], 12, 0), side * (0.345 + sheet + 0.045 * np.sin(h * np.pi / 1.6))[None] + 0 * x[:, None]], -1)
            door.grid(material, points, flip=(side < 0) == (sheet < 0))
        doors.append(door)
    return [gear, turn, slide, axle] + links + doors


def other_side(name):
    for a, b in (("_l_", "_r_"), ("_l1", "_r1"), ("_l2", "_r2"), ("_l3", "_r3"), ("_l4", "_r4"), ("_l5", "_r5"), ("_l6", "_r6")):
        name = name.replace(a, b)
    return name[:-2] + "_r" if name.endswith("_l") else name


def build():
    body = build_body()
    wing, winglet, aileron = build_wing(), build_winglet(), build_aileron()
    left = [wing, winglet, aileron] + build_slats() + build_flaps() + build_spoilers() + build_tracks()
    left += list(build_engine()) + list(build_stab()) + list(build_main_gear())
    for part in left:
        if part.parent is None:
            part.parent = "body"
    fin, rudder = build_fin()
    nose = build_nose_gear()
    for part in [fin, rudder] + [p for p in nose if p.parent is None]:
        part.parent = "body"
    parts = [body, fin, rudder] + nose + left

    for part in left:
        copy = part.mirrored(other_side(part.name))
        copy.parent = other_side(part.parent)
        parts.append(copy)
    return parts


def joints():
    """How each part moves. Axis, slide in metres and turn in degrees are for fully out, in body axes, left side."""
    def line(a, b):
        d = np.array(b, float) - np.array(a, float)
        return d / np.linalg.norm(d)
    out = {}
    for number, (z0, z1) in enumerate(((5.60, 8.50), (8.52, 11.37), (11.39, 14.22), (14.24, 16.84)), 1):
        size = float(chord(np.array((z0 + z1) / 2)))
        out[f"slat_l{number}"] = (line(wing_point(np.array(z0), 0.05, -1), wing_point(np.array(z1), 0.05, -1)), 24, (-0.088 * size, -0.050 * size, 0))
    for number, (z0, z1) in enumerate(((1.90, 3.25), (3.28, 4.58)), 1):
        out[f"krueger_l{number}"] = (line(wing_point(np.array(z0), 0.022, -1), wing_point(np.array(z1), 0.022, -1)), -128, (0, 0, 0))
    for name, z0, z1 in (("in", 1.82, 5.57), ("out", 5.62, 10.54)):
        size = float(chord(np.array((z0 + z1) / 2)))
        out[f"flap_l_{name}"] = (line(wing_point(np.array(z0), 0.76, -1), wing_point(np.array(z1), 0.76, -1)), -36, (0.135 * size, -0.050 * size, 0))
        out[f"flap_l_{name}_aft"] = (line(wing_point(np.array(z0), 0.925, -1), wing_point(np.array(z1), 0.925, -1)), -20, (0.034 * size, -0.008 * size, 0))
    spans = ((9.58, 10.52), (8.58, 9.55), (7.56, 8.55), (6.62, 7.53), (5.64, 6.59), (2.42, 4.55))
    for number, (z0, z1) in enumerate(spans, 1):
        c = 0.735 if number < 6 else 0.76
        out[f"spoiler_l{number}"] = (line(wing_point(np.array(z0), c, 1), wing_point(np.array(z1), c, 1)), 40, (0, 0, 0))
    out["aileron_l"] = (line(wing_point(np.array(10.60), HINGE + 0.03, 0), wing_point(np.array(14.06), HINGE + 0.03, 0)), 20, (0, 0, 0))
    for number in (1, 2, 3):
        out[f"track_l{number}"] = (np.array([0, 0, 1.0]), -24, (0.05, -0.05, 0))
    out["stab_l"] = (np.array([0, 0, 1.0]), 10, (0, 0, 0))
    out["elevator_l"] = (line(stab_point(0.62, 0.735, 0), stab_point(6.9, 0.735, 0)), 22, (0, 0, 0))
    out["gear_main_l"] = (np.array([1.0, 0, 0]), 88, (0, 0, 0))
    out["wheel_main_l"] = (np.array([0, 0, 1.0]), 360, (0, 0, 0))
    out["fan_l"] = (np.array([1.0, 0, 0]), 360, (0, 0, 0))
    out["sleeve_l"] = (np.array([1.0, 0, 0]), 0, (SLEEVE_TRAVEL, 0, 0))
    # legs slide in metres and torque links fold in degrees, so their full way counts as one
    out["slide_main_l"] = (np.array([0, 0, 1.0]), 0, (0, 1.0, 0))
    out["link_main_up_l"] = (np.array([0, 0, 1.0]), 1, (0, 0, 0))
    out["link_main_low_l"] = (np.array([0, 0, 1.0]), 1, (0, 0, 0))
    both = dict(out)
    for name, (a, turn, slide) in out.items():
        # a mirrored turn keeps its angle when the axis is mirrored as a turning axis
        both[other_side(name)] = (np.array([-a[0], -a[1], a[2]]) if name not in ("gear_main_l",) else np.array([-1.0, 0, 0]), turn, slide)
    both["rudder"] = (line((fin_hinge(2.24), 2.24, 0), (fin_hinge(9.5), 9.5, 0)), 26, (0, 0, 0))
    both["gear_nose"] = (np.array([0, 0, 1.0]), -95, (0, 0, 0))
    both["gear_nose_turn"] = (np.array([0, 1.0, 0]), 78, (0, 0, 0))
    both["wheel_nose"] = (np.array([0, 0, 1.0]), 360, (0, 0, 0))
    both["slide_nose"] = (np.array([0, 0, 1.0]), 0, (0, 1.0, 0))
    both["link_nose_up"] = (np.array([0, 0, 1.0]), 1, (0, 0, 0))
    both["link_nose_low"] = (np.array([0, 0, 1.0]), 1, (0, 0, 0))
    both["gear_nose_door_l"] = (np.array([1.0, 0, 0]), 90, (0, 0, 0))
    both["gear_nose_door_r"] = (np.array([-1.0, 0, 0]), 90, (0, 0, 0))
    return both


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "b738.glb"
    built = build()
    count = write_glb(out, built, {})
    with open(out.replace(".glb", "_joints.json"), "w") as file:
        rows = {n: {"axis": to_godot(np.array([a]))[0].round(5).tolist(), "turn": t, "slide": to_godot(np.array([d], float))[0].round(4).tolist()} for n, (a, t, d) in joints().items()}
        # the lowest points of the tyres with the legs hanging free, to line the model up with the flight model
        rows["_wheels"] = {"main": to_godot(np.array([[0.29, -2.50 - 0.565, 2.86]]))[0].round(4).tolist(), "nose": to_godot(np.array([[-15.50, -2.48 - 0.343, 0.0]]))[0].round(4).tolist()}
        rows["_links"] = LINKS
        json.dump(rows, file, indent="\t")
    print("parts", len(built), "triangles", count)
    biggest = sorted(((sum(len(f) for s in p.surfaces.values() for *_, f in s), p.name) for p in built), reverse=True)[:8]
    print(biggest)
