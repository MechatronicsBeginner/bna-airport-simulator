"""Builds the 737-800 as smooth surfaces with separate moving parts. Everything is at rest: flaps, slats and spoilers in.

Body axes: x towards the tail, y up, z towards the left wing, metres. x = 0 lies between the main wheels, about 0.3 m ahead of them.
"""
import json
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator, RectBivariateSpline
from scipy.ndimage import gaussian_filter

from b738_gear import (AXLE, LINKS, MAIN_HALF, MAIN_RADIUS, NOSE_AXLE, NOSE_HALF, NOSE_RADIUS, WELL, bar, belly_skin, build_main_gear, build_nose_gear, build_wells,
                       gear_joints, tube)
from b738_wing import (ATLAS, FOIL_THICKNESS, build_aileron, build_flaps, build_slats, build_spoilers, build_tracks, build_wing, bend, camber_at,
                       half_at, ruled, solid, spread, wing_joints)
from doors import OPENINGS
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


# The measured cross-sections get lumpy where fin and stabilizers grow out of the tail, so the last part is drawn as clean ellipses:
# x, top, bottom and half width. It ends in the round outlet of the APU.
_cone = np.array([[9.0, 2.565, -1.150, 1.745], [10.0, 2.520, -1.020, 1.670], [12.0, 2.425, -0.640, 1.450], [14.0, 2.312, -0.085, 1.065], [15.0, 2.258, 0.225, 0.850],
                  [16.0, 2.206, 0.545, 0.645], [17.0, 2.150, 0.885, 0.465], [17.6, 2.115, 1.100, 0.370], [18.27, 2.075, 1.365, 0.285]])
_top, _low, _side = (PchipInterpolator(_cone[:, 0], _cone[:, k]) for k in (1, 2, 3))


def _coned(x):
    """0 where the measured shape holds, 1 where the clean cone takes over, and the x to ask the cone for."""
    x = np.asarray(x, float)
    share = np.clip((x - 9.6) / 2.6, 0, 1)
    return share * share * (3 - 2 * share), np.clip(x, 9.0, 18.27)


def axis(x):
    share, q = _coned(x)
    return np.interp(station(x), SHAPES["line_s"], SHAPES["line_y"]) * (1 - share) + (_top(q) + _low(q)) / 2 * share


def body_radius(x, t):
    """Distance from the middle line to the skin. Angle 0 is the top, positive to the left."""
    s = station(x)
    share, q = _coned(x)
    high, wide = (_top(q) - _low(q)) / 2, _side(q)
    clean = high * wide / np.sqrt((high * np.sin(t)) ** 2 + (wide * np.cos(t)) ** 2)
    return np.maximum(_body.ev(s, t), 0) * np.clip(s / 0.06, 0, 1) * (1 - share) + clean * share


_lift = SHAPES["bulge_r"] - body_radius(SHAPES["bulge_x"][:, None], SHAPES["bulge_t"][None, :])
_lift = np.where(SHAPES["bulge_r"] > 0, np.maximum(_lift, -0.06), -0.06)
# the measured points sag into the open wells of the main wheels. The skin runs straight across; WELL cuts the holes
_near, _far = (int(np.argmin(np.abs(SHAPES["bulge_x"] - q))) for q in (-0.7, 1.2))
_share = np.linspace(0, 1, _far - _near + 1)[:, None]
_lift[_near:_far + 1] = np.maximum(_lift[_near:_far + 1], _lift[_near] * (1 - _share) + _lift[_far] * _share)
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


def belly_height(x, z):
    """Height of the lower skin of the body with its fairing under a point, far up where the body does not reach."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    t = np.linspace(np.radians(95), np.pi, 260)
    out = np.empty(x.shape)
    for k in np.ndindex(x.shape):
        r = np.maximum(body_radius(np.full(260, x[k]), t) + np.maximum(bulge_lift(np.full(260, x[k]), t), 0), 0)
        out[k] = np.interp(z[k], (r * np.sin(t))[::-1], (axis(x[k]) + r * np.cos(t))[::-1], right=9.0)
    return out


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
    build_probes(body)
    build_wipers(body)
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
    paint = "white" if up > 0 else "belly"
    part.grid(paint, left, flip=up > 0)
    part.grid(paint, right, flip=up < 0)


def on_skin(x, t):
    """A point of the skin, the way straight out of it and the way aft along it."""
    def at(x, t):
        x, t = np.array([float(x)]), np.array([float(t)])
        return around(x, t, body_radius(x, t))[0]
    aft, over = at(x + 0.03, t) - at(x - 0.03, t), at(x, t + 0.02) - at(x, t - 0.02)
    out = np.cross(aft, over)
    out *= np.sign(out @ (at(x, t) - [x, float(axis(x)), 0]))
    return at(x, t), out / np.linalg.norm(out), aft / np.linalg.norm(aft)


def build_probes(body):
    """Pitot tubes (one on the left, two on the right), a vane on each side that feels the angle of attack, and the temperature probe."""
    for x, t in ((-17.32, 1.30), (-17.32, -1.24), (-17.32, -1.42)):
        spot, out, aft = on_skin(x, t)
        elbow = spot + out * 0.115 - aft * 0.05
        tube(body, "panel", spot - out * 0.004, spot + out * 0.005, 0.045, n=16)
        tube(body, "strut", spot, elbow, 0.020, 0.012, n=10)
        tube(body, "steel", elbow + aft * 0.03, elbow - aft * 0.17, 0.012, 0.008, n=10)
    for t in (1.74, -1.74):
        spot, out, aft = on_skin(-17.05, t)
        tube(body, "panel", spot - out * 0.004, spot + out * 0.006, 0.055, n=18)
        tube(body, "steel", spot, spot + out * 0.075, 0.011, 0.008, n=10)
        bar(body, "steel", spot + out * 0.055 - aft * 0.015, spot + out * 0.055 + aft * 0.095, 0.045, 0.007, np.cross(out, aft))
    spot, out, aft = on_skin(-16.62, 1.18)
    tube(body, "strut", spot, spot + out * 0.09, 0.022, 0.015, n=10)
    tube(body, "steel", spot + out * 0.09 - aft * 0.05, spot + out * 0.09 + aft * 0.05, 0.014, n=10)


def build_wipers(body):
    """Both wipers, parked upright beside the middle post of the windshield."""
    for side in (1, -1):
        def pane(across, up, off):
            """A place on the front window: across from the middle post, up from its lower edge, both as shares, and metres off the glass."""
            low = np.array([-18.26 + 0.40 * across, 1.07 - 0.01 * across, 0.04 + 0.71 * across])
            high = np.array([-18.00 + 0.40 * across, 1.35, 0.04 + 0.69 * across])
            x, y, z = low + (high - low) * up
            spot, out, _ = on_skin(x, side * np.arctan2(z, y - float(axis(x))))
            return spot + out * off
        bar(body, "soot", pane(0.13, 0.06, 0.012), pane(0.17, 0.95, 0.012), 0.012, 0.026, pane(0.15, 0.5, 1.0) - pane(0.15, 0.5, 0.0))
        bar(body, "soot", pane(0.24, -0.34, 0.025), pane(0.15, 0.52, 0.036), 0.020, 0.012, pane(0.15, 0.5, 1.0) - pane(0.15, 0.5, 0.0))
        tube(body, "soot", pane(0.24, -0.34, -0.01), pane(0.24, -0.34, 0.036), 0.024, n=12)


# ---------------------------------------------------------------- wingtip
def winglet_edges(s):
    """Front and rear edge `s` metres along the winglet from the wing."""
    return 3.535 + np.interp(s, [0, 0.3, 1.1, 2.62], [0, 0.17, 0.78, 1.88]), 4.712 + np.interp(s, [0, 0.5, 1.1, 2.62], [0, 0.10, 0.26, 0.90])


def build_winglet():
    """The curved-up wingtip of most 737-800s, 2.4 m tall."""
    part = Part("winglet_l", (3.54, 1.02, 16.95))
    s = np.r_[np.linspace(0, 1.1, 15), np.linspace(1.1, 2.62, 14)[1:]]
    tilt = np.radians(6 + (81 - 6) * np.clip(s / 1.1, 0, 1) ** 1.05)
    step = np.diff(s, prepend=0)
    z = 16.95 + np.cumsum(np.cos(tilt) * step)
    y = 1.02 + np.cumsum(np.sin(tilt) * step)
    lead, trail = winglet_edges(s)
    lead[-3:] += [0.02, 0.07, 0.20]
    size = trail - lead
    c = spread(0, 1, 26, 2.0)
    k = np.sqrt(c)
    ratio = np.interp(s, [0, 0.8, 2.62], [0.105, 0.085, 0.075]) / FOIL_THICKNESS
    n = np.stack([np.zeros_like(s), np.cos(tilt), -np.sin(tilt)], -1)
    middle = np.stack([lead[:, None] + size[:, None] * c, np.repeat(y[:, None], 26, 1), np.repeat(z[:, None], 26, 1)], -1)
    fade = np.interp(s, [0, 0.8], [1, 0.35])[:, None]
    up = middle + n[:, None] * (size[:, None] * (camber_at(k) * fade + half_at(k) * ratio[:, None]))[..., None]
    low = middle + n[:, None] * (size[:, None] * (camber_at(k) * fade - half_at(k) * ratio[:, None]))[..., None]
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
    # the cowl gets slimmer towards the exhaust, and the closed sleeve must hide all of it
    def slim(x, at):
        return np.minimum(_pod.ev(np.full(len(at), SLEEVE), at), _pod.ev(np.full(len(at), x), at))
    def inside(x, gap):
        return ring(np.full((1, 97), x), slim(x, t)[None] - gap, t[None])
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
        beam = np.stack([ring(np.full(2, x), slim(x, across) - 0.034, across) for x in np.linspace(SLEEVE + 0.02, SLEEVE + SLEEVE_TRAVEL + 0.06, 7)])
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
    # the wall behind the bypass channel; the cowl is slimmer than a metre at its top
    pod.grid("soot", np.concatenate([ring(np.full((1, 97), -2.7), _pod.ev(np.full(97, -2.7), t)[None] - 0.05, t[None]), ring(np.full((1, 97), -2.72), np.full((1, 97), 0.6), t[None])]), flip=True)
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


def other_side(name):
    for a, b in (("_l_", "_r_"), ("_l1", "_r1"), ("_l2", "_r2"), ("_l3", "_r3"), ("_l4", "_r4"), ("_l5", "_r5"), ("_l6", "_r6")):
        name = name.replace(a, b)
    return name[:-2] + "_r" if name.endswith("_l") else name


def build():
    body = build_body()
    build_wells(body, belly_skin(belly_height))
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
        if "pod" in copy.surfaces:
            # the cowl's picture has one half for each side that people see, and on this engine they have to change places for words to read right
            copy.surfaces["pod"] = [(p, n, np.stack([uv[:, 0], 1 - uv[:, 1]], -1), f) for p, n, uv, f in copy.surfaces["pod"]]
        parts.append(copy)
    return parts


# How the wing bends, in the axes of the drawn model (right, up, back): where the bending starts at the side of the body on the
# line that stands at 40% of the chord, the sweep and rise of that line, its length and, from wing_beam.py, the shape of the bend.
WING_LINE = {"root": [1.88, -0.66, -2.42], "sweep": 22.8, "rise": 0.112, "length": 16.3, "curve": [0.280, 0.873, -0.153]}


# Where hot gas comes out: the middle of the nozzle, the way it blows, the nozzle's radius and how far the shimmer reaches.
EXHAUSTS = {"engine_l": {"place": [-5.16, -1.2, -0.6], "way": [0, 0, 1], "radius": 0.40, "reach": 45.0},
            "engine_r": {"place": [5.16, -1.2, -0.6], "way": [0, 0, 1], "radius": 0.40, "reach": 45.0},
            "apu": {"place": [0, 1.73, 18.2], "way": [0, 0.17, 1], "radius": 0.20, "reach": 16.0}}


def joints():
    """How each part moves. Axis, slide in metres and turn in degrees are for fully out, in body axes, left side."""
    def line(a, b):
        d = np.array(b, float) - np.array(a, float)
        return d / np.linalg.norm(d)
    left, both = gear_joints()
    out = {**wing_joints(), **left}
    out["stab_l"] = (np.array([0, 0, 1.0]), 10, (0, 0, 0))
    out["elevator_l"] = (line(stab_point(0.62, 0.735, 0), stab_point(6.9, 0.735, 0)), 22, (0, 0, 0))
    out["fan_l"] = (np.array([1.0, 0, 0]), 360, (0, 0, 0))
    out["sleeve_l"] = (np.array([1.0, 0, 0]), 0, (SLEEVE_TRAVEL, 0, 0))
    both.update(out)
    for name, (a, turn, slide) in out.items():
        # a mirrored turn keeps its angle when the axis is mirrored as a turning axis
        both[other_side(name)] = (np.array([-a[0], -a[1], a[2]]), turn, slide)
    both["rudder"] = (line((fin_hinge(2.24), 2.24, 0), (fin_hinge(9.5), 9.5, 0)), 26, (0, 0, 0))
    return both


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "b738.glb"
    built = build()
    count = write_glb(out, built, {})
    with open(out.replace(".glb", "_joints.json"), "w") as file:
        rows = {n: {"axis": to_godot(np.array([a]))[0].round(5).tolist(), "turn": t, "slide": to_godot(np.array([d], float))[0].round(4).tolist()} for n, (a, t, d) in joints().items()}
        # the lowest points of the tyres with the legs hanging free, to line the model up with the flight model
        rows["_wheels"] = {"main": to_godot((AXLE - [0, MAIN_RADIUS, 0])[None])[0].round(4).tolist(), "nose": to_godot((NOSE_AXLE - [0, NOSE_RADIUS, 0])[None])[0].round(4).tolist()}
        rows["_tyres"] = {"main": {"radius": MAIN_RADIUS, "middle": 0.43, "half_width": MAIN_HALF}, "nose": {"radius": NOSE_RADIUS, "middle": 0.205, "half_width": NOSE_HALF}}
        rows["_well"] = WELL
        rows["_links"] = LINKS
        rows["_wing"] = WING_LINE
        rows["_exhausts"] = EXHAUSTS
        rows["_openings"] = OPENINGS
        rows["_mounts"] = {side: {"place": [x, -0.35, -1.6], "parts": [f"{part}_{side}" for part in ("engine", "sleeve", "fan", "blur")]} for side, x in (("l", -5.16), ("r", 5.16))}
        json.dump(rows, file, indent="\t")
    print("parts", len(built), "triangles", count)
    biggest = sorted(((sum(len(f) for s in p.surfaces.values() for *_, f in s), p.name) for p in built), reverse=True)[:8]
    print(biggest)
