"""Reads the free 737-800 (FlightGear, 737-800YV) once and stores smooth measurements of it in shapes/b738.npz.

The free model is made of flat pieces. Its corner points lie on the true surface, so a smooth skin through them
gives a rounder aircraft than the model itself. The fan blades are taken over as they are.

Run only if the source files change: python measure_b738.py FOLDER_OF_THE_FREE_MODEL
"""
import sys

import numpy as np
from scipy.interpolate import make_lsq_spline

import ac3d
from skin import Skin

SOURCE = sys.argv[1] + "/"
NOSE, TAIL = -19.83, 18.27
SIDEWAYS = 0.017  # the free fuselage sits 17 mm off its own middle


def load(name):
    out = {}
    for node, place in ac3d.walk(ac3d.parse(SOURCE + name)):
        if ac3d.triangles(node):
            faces = [[c[0] for c in f["corners"]] for f in node["faces"] if (f["flags"] & 15) == 0]
            out.setdefault(node["name"], []).append((np.array(node["points"]) + np.array(place), faces))
    return out


def triangles(parts, names):
    out = [v[[f[0], f[i], f[i + 1]]] for n in names for v, faces in parts.get(n, []) for f in faces for i in range(1, len(f) - 1)]
    return np.array(out)


def cut(tri, x):
    s = tri[:, :, 0] - x
    out = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        k = (s[:, i] * s[:, j]) < 0
        t = s[k, i] / (s[k, i] - s[k, j])
        out.append(tri[k, i] + (tri[k, j] - tri[k, i]) * t[:, None])
    return np.vstack(out)


def station(x):
    """Stretches the nose, where the surface closes like a square root."""
    d = np.maximum(np.asarray(x, float) - NOSE, 0)
    return np.where(d < 9, np.sqrt(d), 3 + (d - 9) / 6)


def place(s):
    s = np.asarray(s, float)
    return NOSE + np.where(s < 3, s * s, 9 + (s - 3) * 6)


main, wing = load("737-800.ac"), load("LWing.ac")
SKIN = ["fuselage", "cargodoorF", "cargodoorR", "doorLF", "doorRF", "doorLR", "doorRR", "EexitLF", "EexitLR", "EexitRF", "EexitRR"]
tri = triangles(main, SKIN)
tri[:, :, 2] -= SIDEWAYS

# the middle line: halfway between top and bottom
xs = np.linspace(NOSE + 0.05, TAIL - 0.02, 400)
sections = [cut(tri, x + 1e-4) for x in xs]
middle = np.array([(c[:, 1].max() + c[:, 1].min()) / 2 for c in sections])
s = station(xs)
knots = np.r_[[s[0]] * 4, np.linspace(s[0], s[-1], 16)[1:-1], [s[-1]] * 4]
line = make_lsq_spline(s, middle, knots, 3)


def axis(x):
    return line(np.clip(station(x), s[0], s[-1]))


def polar(points):
    up = points[:, 1] - axis(points[:, 0])
    return station(points[:, 0]), np.arctan2(points[:, 2], up), np.hypot(up, points[:, 2])


corners = np.unique(np.round(tri.reshape(-1, 3), 5), axis=0)
nose = corners[corners[:, 0] < -12.3]
tail = np.vstack([cut(tri, x + 1e-4) for x in np.arange(4.6, TAIL - 0.02, 0.25)])
# the straight part has one section, so take it from all its corners together
straight = corners[(corners[:, 0] > -12.4) & (corners[:, 0] < 4.6)]
one = Skin(np.zeros(len(straight)) + 0.5, polar(straight)[1], polar(straight)[2], 0, 1, ns=6, nt=48, ps=1, pt=1e-7)
print("straight section:", one.note)
xx, tt = np.meshgrid(np.arange(-12.2, 4.6, 0.3), np.linspace(-np.pi, np.pi, 72, endpoint=False), indexing="ij")
rr = one(np.full(xx.shape, 0.5), tt)
even = np.c_[xx.ravel(), (axis(xx) + rr * np.cos(tt)).ravel(), (rr * np.sin(tt)).ravel()]
S, TH, R = (np.concatenate(q) for q in zip(polar(nose), polar(tail), polar(even)))
end = float(station(TAIL))
inner = np.r_[np.linspace(0, 0.85, 9), np.linspace(0.85, 1.75, 16)[1:], np.linspace(1.75, 3, 12)[1:], np.linspace(3, end, 32)[1:]]
body = Skin(S, TH, R, 0, end, nt=56, ps=2.0e-5, pt=1.5e-6, knots=inner, rounds=8, tol=0.010)
print("body:", body.note)
gs, gt = np.linspace(0, end, 241), np.linspace(-np.pi, np.pi, 97)
grid = body(gs[:, None], gt[None, :])

# the bulge between wing and body: follow rays from the middle line outward
bulge = triangles(wing, ["lhfairing"])
bulge = np.vstack([bulge, bulge[:, ::-1] * [1, 1, -1]])
fx, ft = np.arange(-6.0, 3.41, 0.1), np.radians(np.arange(60, 181, 2.5))
fr = np.zeros((len(fx), len(ft)))
for i, x in enumerate(fx):
    c = float(axis(x))
    for j, t in enumerate(ft):
        o, d = np.array([x, c, 0.0]), np.array([0, np.cos(t), np.sin(t)])
        e1, e2 = bulge[:, 1] - bulge[:, 0], bulge[:, 2] - bulge[:, 0]
        p = np.cross(d, e2)
        det = (e1 * p).sum(1)
        ok = np.abs(det) > 1e-9
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        q = o - bulge[:, 0]
        u = (q * p).sum(1) * inv
        w = np.cross(q, e1)
        v = (w @ d) * inv
        k = (e2 * w).sum(1) * inv
        hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (k > 0.3)
        fr[i, j] = k[hit].max() if hit.any() else 0
under = body(station(fx)[:, None], ft[None, :])
print("bulge found on", f"{(fr > 0).mean():.0%} of the rays, at most {np.max(fr - under):.2f} m outside the body")

# engine cowl around the fan's axis
AXIS_Y, AXIS_Z = -1.20, 5.16
cowl = triangles(wing, ["engnose", "engnose.001", "lreverserib_1"])
pts = np.vstack([np.unique(np.round(cowl.reshape(-1, 3), 5), axis=0)] + [cut(cowl, x + 1e-4) for x in np.arange(-5.2, -1.65, 0.08)])
r = np.hypot(pts[:, 1] - AXIS_Y, pts[:, 2] - AXIS_Z)
keep = (pts[:, 0] > -5.22) & (r > 0.80 - 0.03 * (pts[:, 0] + 5.2).clip(0, 3.6)) & (r > np.interp(pts[:, 0], [-5.2, -5, -4, -2.4, -1.6], [0.80, 0.86, 0.93, 0.86, 0.77]))
pod = Skin(pts[keep, 0], np.arctan2(pts[keep, 2] - AXIS_Z, pts[keep, 1] - AXIS_Y), r[keep], -5.22, -1.61, ns=22, nt=36, ps=3e-5, pt=1e-6, tol=0.012)
print("engine cowl:", pod.note)
px, pt = np.linspace(-5.2, -1.61, 61), np.linspace(-np.pi, np.pi, 73)

# cabin windows: middles of the free model's window pieces, left side
glass = np.vstack([v for v, _ in main["rearwindows.ext"]])
left = np.sort(np.unique(np.round(glass[glass[:, 2] > 0][:, 0], 3)))
breaks = np.flatnonzero(np.diff(left) > 0.12)
windows = np.array([(g.min() + g.max()) / 2 for g in np.split(left, breaks + 1)])
print("cabin windows:", len(windows), np.round(windows, 2).tolist(), "height", glass[:, 1].min().round(3), glass[:, 1].max().round(3))
panes = []
for v, faces in main["windows.ext"]:
    group = list(range(len(v)))

    def root(i):
        while group[i] != i:
            i = group[i]
        return i
    for f in faces:
        for i in f[1:]:
            group[root(i)] = root(f[0])
    for g in sorted({root(f[0]) for f in faces}):
        edges = {}
        for f in faces:
            if root(f[0]) == g:
                for i in range(len(f)):
                    e = (f[i - 1], f[i])
                    if (e[1], e[0]) in edges:
                        del edges[(e[1], e[0])]
                    else:
                        edges[e] = 1
        step = dict(edges.keys())
        loop, i = [], next(iter(step))
        while i in step and len(loop) < 60:
            loop.append(v[i] - [0, 0, SIDEWAYS])
            i = step.pop(i)
        panes.append(np.array(loop))
print("cockpit panes:", len(panes))
for p in panes:
    if p[:, 2].mean() > 0:
        print("  corners", np.round(p, 2).tolist())
fan, faces = max(load("LWing.ac")["fan"], key=lambda part: len(part[1]))
fan_faces = np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)])
np.savez_compressed("shapes/b738.npz", fan_points=fan, fan_faces=fan_faces, nose=NOSE, tail=TAIL, line_s=gs, line_y=axis(place(gs)), body_s=gs, body_t=gt, body_r=grid, bulge_x=fx, bulge_t=ft, bulge_r=np.where(fr > 0, fr, 0),
                    pod_x=px, pod_t=pt, pod_r=pod(px[:, None], pt[None, :]), windows=windows, panes=np.array(panes, dtype=object), allow_pickle=True)
