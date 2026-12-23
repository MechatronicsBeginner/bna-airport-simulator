"""Builds the vehicles of the ramp, the car parks and the roads, each as one mesh and a plainer one for far away.

Run: python -I build_vehicles.py REPOSITORY
Writes assets/vehicles/vehicles.glb. Vertex colours are sRGB. Their alpha says what a surface is:
1.0 fixed paint, 0.75 the paint of the copy (the colour here only shades it), 0.5 glass, 0.25 lamp.

Vehicles are built as (f forward, r right, u up) in metres, standing on u = 0, with the origin in the middle of their length.
"""
import json
import struct
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/hangar")
import meshes  # noqa: E402

PAINT = (1.0, 1.0, 1.0, 0.75)
SHADE = (0.72, 0.72, 0.72, 0.75)
GLASS = (0.10, 0.14, 0.18, 0.5)
DARK = (0.09, 0.09, 0.10, 1.0)
TYRE = (0.07, 0.07, 0.07, 1.0)
HUB = (0.62, 0.63, 0.65, 1.0)
GREY = (0.45, 0.46, 0.47, 1.0)
LIGHT = (0.74, 0.75, 0.76, 1.0)
WHITE = (0.86, 0.86, 0.84, 1.0)
YELLOW = (0.93, 0.72, 0.08, 1.0)
ORANGE = (0.95, 0.38, 0.05, 1.0)
AMBER = (1.0, 0.62, 0.05, 0.25)
RED_LAMP = (0.70, 0.05, 0.04, 0.25)
HEAD_LAMP = (0.92, 0.93, 0.88, 0.25)
BAGS = [(0.10, 0.10, 0.12, 1.0), (0.18, 0.20, 0.35, 1.0), (0.45, 0.08, 0.10, 1.0), (0.25, 0.27, 0.25, 1.0), (0.35, 0.22, 0.13, 1.0)]


class Vehicle:
    def __init__(self, name):
        self.part = meshes.Part(name)

    def solid(self, colour, points, faces, crease=38.0):
        """A closed body in (f, r, u). Its faces are turned outwards by the sign of the volume they enclose."""
        p = np.asarray(points, float)
        body = np.stack([-p[:, 0], p[:, 2], -p[:, 1]], 1)
        f = np.asarray(faces, int)
        a, b, c = body[f[:, 0]] - body.mean(0), body[f[:, 1]] - body.mean(0), body[f[:, 2]] - body.mean(0)
        if np.sum(a * np.cross(b, c)) < 0:
            f = f[:, ::-1]
        self.part.add(colour, body, f, crease=crease)

    def loft(self, colour, rings, crease=38.0):
        """Rings of the same number of (f, r, u) points joined in order, with both ends closed."""
        rings = np.asarray(rings, float)
        rows, n = rings.shape[:2]
        points = rings.reshape(-1, 3)
        faces = []
        for i in range(rows - 1):
            for k in range(n):
                a, b, c, d = i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k
                faces += [[a, b, c], [a, c, d]]
        for row, turn in ((0, True), (rows - 1, False)):
            for k in range(1, n - 1):
                tri = [row * n, row * n + k, row * n + k + 1]
                faces.append(tri[::-1] if turn else tri)
        self.solid(colour, points, faces, crease)

    def shell(self, colour, stations, chamfer=0.08, crease=38.0):
        """Stations (f, bottom, top, half width below, half width above) along the vehicle, each an eight-cornered section."""
        rings = []
        for f, u0, u1, low, high in stations:
            c = min(chamfer, (u1 - u0) * 0.35, low * 0.4, high * 0.4)
            rings.append([(f, -low + c, u0), (f, low - c, u0), (f, low, u0 + c), (f, high, u1 - c), (f, high - c, u1),
                          (f, -high + c, u1), (f, -high, u1 - c), (f, -low, u0 + c)])
        self.loft(colour, rings, crease)

    def box(self, colour, f0, f1, r0, r1, u0, u1, bevel=0.0):
        mid, half = (r0 + r1) / 2, (r1 - r0) / 2
        if bevel <= 0:
            self.loft(colour, [[(f, r0, u0), (f, r1, u0), (f, r1, u1), (f, r0, u1)] for f in (f0, f1)], 30.0)
            return
        rings = []
        for f, inset in ((f0, bevel), (f0 + bevel, 0.0), (f1 - bevel, 0.0), (f1, bevel)):
            h, lo, hi = half - inset, u0 + inset, u1 - inset
            rings.append([(f, mid - h + bevel, lo), (f, mid + h - bevel, lo), (f, mid + h, lo + bevel), (f, mid + h, hi - bevel),
                          (f, mid + h - bevel, hi), (f, mid - h + bevel, hi), (f, mid - h, hi - bevel), (f, mid - h, lo + bevel)])
        self.loft(colour, rings, 50.0)

    def beam(self, colour, a, b, thick, wide=None):
        """A square bar from a to b."""
        a, b = np.array(a, float), np.array(b, float)
        way = (b - a) / np.linalg.norm(b - a)
        side = np.cross(way, (0, 0, 1) if abs(way[2]) < 0.9 else (1, 0, 0))
        side /= np.linalg.norm(side)
        up = np.cross(side, way)
        w, h = (wide or thick) / 2, thick / 2
        self.loft(colour, [[p + side * x + up * y for x, y in ((-w, -h), (w, -h), (w, h), (-w, h))] for p in (a, b)], 30.0)

    def tube(self, colour, a, b, radius, sides=10, end=None):
        a, b = np.array(a, float), np.array(b, float)
        way = (b - a) / np.linalg.norm(b - a)
        x = np.cross(way, (0, 0, 1) if abs(way[2]) < 0.9 else (1, 0, 0))
        x /= np.linalg.norm(x)
        y = np.cross(way, x)
        turn = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        self.loft(colour, [[p + (x * np.cos(t) + y * np.sin(t)) * size for t in turn] for p, size in ((a, radius), (b, end or radius))], 40.0)

    def wheel(self, f, r, radius, width, far=False):
        """A wheel whose outer face is at r."""
        side = 1.0 if r > 0 else -1.0
        self.tube(TYRE, (f, r - side * width, radius), (f, r, radius), radius, 8 if far else 12)
        if not far:
            self.tube(HUB, (f, r - side * 0.01, radius), (f, r + side * 0.012, radius), radius * 0.55, 8)

    def wheels(self, places, half, radius, width, far=False, arch=True):
        for f in places:
            if far:
                self.box(TYRE, f - radius * 0.85, f + radius * 0.85, -half, half, 0.02, radius * 1.5)
                continue
            for side in (-1, 1):
                if arch:
                    self.tube(DARK, (f, side * (half - 0.09), radius), (f, side * (half - 0.015), radius), radius * 1.24, 12)
                self.wheel(f, side * half, radius, width)

    def lamps(self, front, back, half, high, low=None):
        for side in (-1, 1):
            a, b = side * (half - 0.38), side * (half - 0.08)
            self.box(HEAD_LAMP, front - 0.03, front + 0.012, min(a, b), max(a, b), high - 0.14, high)
            self.box(RED_LAMP, back - 0.012, back + 0.03, min(a, b), max(a, b), (low or high) - 0.14, low or high)

    def beacon(self, f, r, u):
        self.tube(AMBER, (f, r, u), (f, r, u + 0.16), 0.09, 8, 0.06)

    def mirrors(self, f, half, u, colour=PAINT):
        for side in (-1, 1):
            self.box(colour, f - 0.09, f + 0.09, min(side * half, side * (half + 0.2)), max(side * half, side * (half + 0.2)), u, u + 0.14)

    def triangles(self):
        return sum(len(f) for s in self.part.surfaces.values() for *_, f in s)


def far_car(v, length, half, belt, roof, cabin, ride):
    """A car in some fifty triangles, for the thousands that are seen from far."""
    r0, r1, r2, r3 = cabin
    back, front = -length / 2, length / 2
    v.box(PAINT, back, front, -half, half, ride, belt)
    top = half - 0.22
    v.loft(GLASS, [[(r0, -half * 0.92, belt), (r0, half * 0.92, belt), (r1, top, roof - 0.04), (r1, -top, roof - 0.04)],
                [(r3, -half * 0.92, belt), (r3, half * 0.92, belt), (r2, top, roof - 0.04), (r2, -top, roof - 0.04)]], 30.0)
    v.box(PAINT, r1, r2, -top, top, roof - 0.04, roof)
    v.box(TYRE, back + 0.6, front - 0.6, -half - 0.01, half + 0.01, 0.02, ride + 0.12)


def car(v, far, length, half, belt, roof, cabin, nose, ride=0.24, radius=0.34):
    """The shared build of passenger cars. `cabin` is (foot of rear window, rear of roof, front of roof, foot of windscreen)."""
    back, front = -length / 2, length / 2
    r0, r1, r2, r3 = cabin
    axles = (back + 0.95, front - 0.92)
    if far:
        far_car(v, length, half, belt, roof, cabin, ride)
        return
    else:
        v.shell(PAINT, [(back, ride + 0.24, belt - 0.12, half - 0.16, half - 0.19), (back + 0.14, ride + 0.07, belt, half - 0.04, half - 0.08),
                        (back + 0.7, ride, belt + 0.01, half, half - 0.05), (r3 - 0.1, ride, belt - 0.02, half, half - 0.05),
                        (front - 0.55, ride + 0.02, nose + 0.08, half - 0.02, half - 0.08), (front - 0.15, ride + 0.1, nose, half - 0.1, half - 0.16),
                        (front, ride + 0.22, nose - 0.12, half - 0.22, half - 0.27)], 0.11)
    wide, top = half - 0.07, half - 0.24
    v.shell(GLASS, [(r0, belt - 0.05, belt + 0.02, wide, wide), (r1, belt - 0.05, roof - 0.03, wide, top),
                    (r2, belt - 0.05, roof - 0.03, wide, top), (r3, belt - 0.07, belt - 0.02, wide, wide)], 0.05)
    v.shell(PAINT, [(r1 - 0.08, roof - 0.09, roof - 0.035, top + 0.015, top - 0.02), (r1 + 0.18, roof - 0.07, roof, top + 0.01, top - 0.07),
                    (r2 - 0.18, roof - 0.07, roof, top + 0.01, top - 0.07), (r2 + 0.07, roof - 0.09, roof - 0.04, top + 0.015, top - 0.02)], 0.04)
    if not far:
        middle = (r1 + r2) / 2
        for side in (-1, 1):
            v.beam(PAINT, (middle, side * (wide - 0.005), belt - 0.02), (middle, side * (top + 0.01), roof - 0.05), 0.05, 0.11)
            v.beam(PAINT, (r1 - 0.04, side * (wide - 0.04), belt), (r1, side * top, roof - 0.05), 0.06, 0.12)
            v.beam(PAINT, (r3, side * (wide - 0.01), belt - 0.04), (r2, side * (top + 0.005), roof - 0.05), 0.06, 0.07)
        v.mirrors(r3 - 0.25, half - 0.08, belt)
        v.lamps(front - 0.05, back + 0.02, half - 0.14, nose - 0.02, belt - 0.14)
        v.box(DARK, front - 0.05, front + 0.01, -0.45, 0.45, ride + 0.18, ride + 0.4)
        for f in (back + 0.01, front - 0.03):
            v.box(LIGHT, f - 0.012, f + 0.012, -0.16, 0.16, ride + 0.3, ride + 0.45)
        v.box(DARK, back + 0.3, front - 0.3, -half + 0.12, half - 0.12, ride - 0.07, ride + 0.05)
    v.wheels(axles, half + 0.012, radius, 0.23, far)


def saloon(v, far):
    car(v, far, 4.75, 0.92, 0.98, 1.45, (-1.65, -0.95, 0.2, 1.05), 0.74)


def suv(v, far):
    car(v, far, 4.8, 0.97, 1.12, 1.76, (-2.34, -2.08, 0.25, 1.0), 0.93, 0.3, 0.38)


def van(v, far):
    car(v, far, 5.1, 0.99, 1.08, 1.82, (-2.5, -2.3, 0.65, 1.7), 0.86, 0.25, 0.35)


def pickup(v, far):
    ride, half, length = 0.38, 1.0, 5.75
    back, front = -length / 2, length / 2
    if far:
        v.box(PAINT, back, front, -half, half, ride, 1.18)
        v.loft(GLASS, [[(-0.32, -0.93, 1.18), (-0.32, 0.93, 1.18), (-0.25, 0.8, 1.9), (-0.25, -0.8, 1.9)],
                       [(1.55, -0.93, 1.18), (1.55, 0.93, 1.18), (0.85, 0.8, 1.9), (0.85, -0.8, 1.9)]], 30.0)
        v.box(PAINT, -0.25, 0.85, -0.8, 0.8, 1.9, 1.95)
        v.box(TYRE, back + 0.7, front - 0.6, -half - 0.01, half + 0.01, 0.02, ride + 0.14)
        return
    v.shell(PAINT, [(-0.35, ride, 1.18, half, half - 0.04), (1.6, ride, 1.2, half, half - 0.05), (front - 0.15, ride + 0.05, 1.13, half - 0.03, half - 0.09),
                    (front, ride + 0.2, 0.95, half - 0.14, half - 0.18)], 0.1)
    for side in (-1, 1):
        v.box(PAINT, back, -0.36, side * half - 0.09 * (side > 0), side * half + 0.09 * (side < 0), ride + 0.1, 1.2, 0.03)
    v.box(SHADE, back, back + 0.09, -half + 0.08, half - 0.08, ride + 0.1, 1.18, 0.02)
    v.box(DARK, back + 0.08, -0.36, -half + 0.08, half - 0.08, ride + 0.1, ride + 0.32)
    wide, top = half - 0.07, half - 0.22
    v.shell(GLASS, [(-0.32, 1.12, 1.82, wide, top), (-0.2, 1.12, 1.9, wide, top), (0.8, 1.12, 1.9, wide, top), (1.55, 1.1, 1.2, wide, wide)], 0.05)
    v.shell(PAINT, [(-0.34, 1.82, 1.9, top + 0.02, top - 0.03), (-0.15, 1.85, 1.95, top, top - 0.08), (0.65, 1.85, 1.95, top, top - 0.08),
                    (0.86, 1.83, 1.9, top + 0.02, top - 0.03)], 0.04)
    if not far:
        for side in (-1, 1):
            v.beam(PAINT, (-0.28, side * (wide - 0.03), 1.15), (-0.22, side * top, 1.87), 0.07, 0.16)
            v.beam(PAINT, (0.4, side * wide, 1.15), (0.4, side * (top + 0.02), 1.87), 0.05, 0.09)
            v.beam(PAINT, (1.52, side * (wide - 0.01), 1.16), (0.82, side * (top + 0.005), 1.87), 0.06, 0.07)
        v.mirrors(1.25, half - 0.06, 1.2, DARK)
        v.lamps(front - 0.05, back + 0.02, half - 0.1, 1.05, 1.0)
        v.box(DARK, front - 0.05, front + 0.015, -0.55, 0.55, 0.68, 1.02, 0.02)
        v.box(GREY, front - 0.1, front + 0.05, -half + 0.1, half - 0.1, ride + 0.05, ride + 0.25, 0.03)
    v.wheels((back + 1.15, front - 0.98), half + 0.012, 0.42, 0.27, far)


def cab(v, far, f0, f1, half, floor, top, colour=PAINT, nose=0.12):
    """A forward cab of a truck: painted body with windows all round its upper part."""
    sill = floor + (top - floor) * 0.48
    v.shell(colour, [(f0, floor, sill, half, half), (f1 - 0.06, floor, sill, half, half), (f1, floor + 0.08, sill - 0.03, half - 0.06, half - 0.06)], 0.1)
    v.shell(GLASS, [(f0 + 0.04, sill - 0.02, top - 0.1, half - 0.03, half - 0.08), (f1 - nose - 0.08, sill - 0.02, top - 0.1, half - 0.03, half - 0.08),
                    (f1 - 0.02, sill - 0.02, sill + 0.04, half - 0.08, half - 0.08)], 0.04)
    v.shell(colour, [(f0, top - 0.14, top - 0.02, half - 0.05, half - 0.1), (f0 + 0.1, top - 0.14, top, half - 0.06, half - 0.14),
                     (f1 - nose - 0.15, top - 0.14, top, half - 0.06, half - 0.14), (f1 - nose - 0.05, top - 0.14, top - 0.07, half - 0.05, half - 0.1)], 0.05)
    if not far:
        for side in (-1, 1):
            for f in (f0 + 0.04, (f0 + f1 - nose) / 2):
                v.beam(colour, (f, side * (half - 0.04), sill - 0.04), (f, side * (half - 0.09), top - 0.08), 0.07, 0.09)
            v.beam(colour, (f1 - 0.03, side * (half - 0.09), sill), (f1 - nose - 0.1, side * (half - 0.09), top - 0.08), 0.07, 0.07)
        v.mirrors(f1 - 0.25, half - 0.02, sill + 0.1, DARK)


def chassis(v, far, f0, f1, half, u, axles, radius=0.48):
    v.box(DARK, f0, f1, -half + 0.35, half - 0.35, u - 0.3, u)
    v.wheels(axles, half - 0.02, radius, 0.3, far, arch=False)
    if not far:
        for side in (-1, 1):
            v.box(GREY, f0 + 0.3, f1 - 2.2, side * (half - 0.45) - 0.12, side * (half - 0.45) + 0.12, u - 0.55, u - 0.22)


def boxtruck(v, far):
    chassis(v, far, -3.9, 3.7, 1.2, 1.05, (-2.3, 2.9))
    cab(v, far, 1.9, 4.0, 1.15, 0.65, 2.75)
    v.box(WHITE, -4.0, 1.7, -1.24, 1.24, 1.12, 3.45, 0.05)
    if not far:
        v.lamps(4.0, -4.0, 1.15, 1.1)
        v.box(GREY, -4.03, -3.99, -1.12, 1.12, 1.22, 3.3)
        v.box(DARK, 3.94, 4.04, -0.6, 0.6, 0.8, 1.2)


def semi(v, far):
    v.box(WHITE, -10.4, 5.0, -1.28, 1.28, 1.25, 4.05, 0.06)
    v.box(DARK, -10.0, 4.6, -0.9, 0.9, 0.95, 1.25)
    v.wheels((-9.4, -8.0), 1.27, 0.52, 0.55, far, arch=False)
    v.wheels((3.4, 4.75, 9.1), 1.22, 0.52, 0.5, far, arch=False)
    v.box(DARK, 3.0, 10.0, -0.8, 0.8, 0.7, 1.15)
    cab(v, far, 5.5, 8.4, 1.22, 0.9, 3.35, PAINT)
    v.shell(PAINT, [(8.3, 0.9, 2.15, 1.05, 0.95), (10.1, 0.9, 1.9, 0.95, 0.8), (10.3, 1.0, 1.7, 0.85, 0.7)], 0.2)
    v.shell(PAINT, [(5.5, 3.3, 3.95, 1.18, 1.1), (6.3, 3.3, 3.9, 1.16, 1.05), (7.9, 3.25, 3.38, 1.12, 1.05)], 0.15)
    if not far:
        v.lamps(10.3, -10.4, 1.0, 1.55, 1.3)
        for side in (-1, 1):
            v.tube(HUB, (5.3, side * 1.0, 0.85), (7.3, side * 1.0, 0.85), 0.33, 10)
            v.tube(GREY, (5.3, side * 1.15, 1.2), (5.3, side * 1.15, 3.7), 0.09, 8)
            v.beam(DARK, (-4.0, side * 1.0, 1.2), (-4.0, side * 1.0, 0.0), 0.12)


def shuttle(v, far):
    back, front = -4.6, 4.6
    v.shell(PAINT, [(back, 0.45, 1.35, 1.2, 1.2), (front - 0.3, 0.45, 1.35, 1.24, 1.24), (front, 0.55, 1.3, 1.12, 1.12)], 0.14)
    v.shell(GLASS, [(back + 0.06, 1.3, 2.55, 1.21, 1.19), (front - 0.35, 1.3, 2.55, 1.22, 1.2), (front - 0.04, 1.28, 1.4, 1.13, 1.13)], 0.08)
    v.shell(PAINT, [(back, 2.45, 2.85, 1.21, 1.12), (back + 0.2, 2.5, 3.0, 1.21, 1.05), (front - 0.7, 2.5, 3.0, 1.21, 1.05),
                    (front - 0.25, 2.48, 2.75, 1.19, 1.1)], 0.18)
    if not far:
        for f in np.arange(back + 0.06, front - 0.5, 1.3):
            for side in (-1, 1):
                v.beam(PAINT, (f, side * 1.21, 1.3), (f, side * 1.19, 2.55), 0.06, 0.14)
        v.box(SHADE, back + 1.0, back + 3.2, -0.7, 0.7, 2.98, 3.2, 0.06)
        v.box(DARK, front - 0.12, front + 0.02, -0.7, 0.7, 2.55, 2.75)
        v.lamps(front, back, 1.12, 0.95)
        v.mirrors(front - 0.4, 1.22, 1.9, DARK)
    v.wheels((back + 2.0, front - 1.5), 1.25, 0.48, 0.3, far)


def tug(v, far):
    v.shell(PAINT, [(-3.1, 0.35, 1.05, 1.3, 1.25), (-2.9, 0.3, 1.25, 1.42, 1.36), (0.6, 0.3, 1.25, 1.42, 1.36), (1.0, 0.3, 0.95, 1.42, 1.36),
                    (2.8, 0.3, 0.95, 1.42, 1.36), (3.1, 0.4, 0.75, 1.3, 1.25)], 0.12)
    cab(v, far, -2.7, -0.9, 0.95, 1.2, 2.25, PAINT, 0.2)
    v.wheels((-1.95, 2.0), 1.44, 0.6, 0.5, far)
    if not far:
        v.beacon(-1.8, 0.0, 2.25)
        v.lamps(3.1, -3.1, 1.3, 0.72)
        for f in (-3.14, 3.14):
            v.box(DARK, f - 0.1, f + 0.1, -0.45, 0.45, 0.45, 0.68, 0.03)
        v.box(DARK, 1.1, 2.7, -1.0, 1.0, 0.95, 1.0)


def tractor(v, far):
    v.shell(PAINT, [(-1.55, 0.35, 0.95, 0.75, 0.72), (-0.4, 0.3, 0.95, 0.75, 0.72), (-0.3, 0.3, 0.62, 0.75, 0.72), (0.45, 0.3, 0.62, 0.75, 0.72),
                    (0.55, 0.3, 1.12, 0.75, 0.7), (1.4, 0.32, 1.02, 0.73, 0.66), (1.55, 0.45, 0.85, 0.65, 0.6)], 0.1)
    v.wheels((-1.0, 1.0), 0.78, 0.34, 0.24, far)
    for side in (-1, 1):
        for f, lean in ((-1.35, 0.0), (0.6, -0.12)):
            v.beam(DARK, (f, side * 0.68, 0.9), (f + lean, side * 0.68, 1.85), 0.06)
    v.box(PAINT, -1.5, 0.62, -0.76, 0.76, 1.85, 1.95, 0.03)
    if not far:
        v.box(DARK, -1.1, -0.7, -0.55, 0.0, 0.95, 1.05, 0.03)
        v.box(DARK, -1.18, -1.05, -0.55, 0.0, 1.05, 1.5, 0.03)
        v.beam(DARK, (0.55, -0.3, 1.1), (0.3, -0.3, 1.32), 0.05)
        v.tube(DARK, (0.3, -0.3, 1.31), (0.27, -0.3, 1.34), 0.19, 10)
        v.lamps(1.55, -1.55, 0.7, 0.8)
        v.beacon(-0.45, 0.0, 1.95)
        v.box(DARK, -1.72, -1.5, -0.07, 0.07, 0.42, 0.52)


def cart(v, far):
    v.box(GREY, -1.45, 1.45, -0.82, 0.82, 0.55, 0.68, 0.02)
    v.wheels((-0.95, 0.95), 0.83, 0.22, 0.15, far, arch=False)
    v.box(PAINT, -1.46, 1.46, -0.86, 0.86, 1.82, 1.94, 0.04)
    for f in (-1.4, 1.4):
        v.box(PAINT, f - 0.04, f + 0.04, -0.82, 0.82, 0.66, 1.84)
    if far:
        v.box(BAGS[1], -1.3, 1.3, -0.7, 0.7, 0.68, 1.35, 0.1)
        return
    rng = np.random.default_rng(4)
    for low in (0.68, 1.02):
        f = -1.32
        while f < 0.95 + (low < 1) * 0.3:
            long, tall = rng.uniform(0.32, 0.55), rng.uniform(0.24, 0.34)
            long = min(long, 1.34 - f)
            for r0, r1 in ((-0.72, -0.02), (0.02, 0.72)):
                if low > 1 and rng.random() < 0.3:
                    continue
                v.box(BAGS[rng.integers(len(BAGS))], f, f + long, r0 + rng.uniform(0, 0.1), r1 - rng.uniform(0, 0.1), low, low + tall, 0.07)
            f += long + 0.04
    v.beam(DARK, (1.45, 0.0, 0.5), (2.15, 0.0, 0.42), 0.07)


def beltloader(v, far):
    """Its belt rises to the front, which rests at a cargo door sill 1.7 m up."""
    v.shell(PAINT, [(-3.6, 0.35, 0.85, 0.95, 0.92), (-3.4, 0.3, 0.95, 1.0, 0.96), (2.0, 0.3, 0.95, 1.0, 0.96), (2.2, 0.4, 0.8, 0.9, 0.88)], 0.08)
    v.wheels((-2.5, 1.35), 1.03, 0.36, 0.28, far)
    low, high = np.array((-4.1, 0.25, 1.05)), np.array((4.1, 0.25, 1.78))
    v.beam(DARK, low, high, 0.1, 0.85)
    for side in (-1, 1):
        offset = np.array((0.0, side * 0.49, 0.02))
        v.beam(PAINT, low + offset, high + offset, 0.22, 0.1)
        if not far:
            rail = np.array((0.0, side * 0.56, 0.75))
            v.beam(LIGHT, low + rail + (0.8, 0, 0.07), high + rail - (0.3, 0, 0.03), 0.04)
            for share in (0.1, 0.4, 0.7, 0.96):
                p = low + (high - low) * share
                v.beam(LIGHT, p + offset, p + rail, 0.035)
    v.beam(GREY, (1.4, 0.25, 0.8), (2.4, 0.25, 1.5), 0.16)
    v.beam(GREY, (-2.3, 0.25, 0.8), (-2.6, 0.25, 1.1), 0.16)
    if not far:
        v.box(DARK, -2.4, -1.9, -0.85, -0.35, 0.95, 1.1, 0.03)
        v.box(DARK, -2.52, -2.38, -0.85, -0.35, 1.05, 1.55, 0.03)
        v.box(PAINT, -1.4, -1.05, -0.9, -0.3, 0.95, 1.35, 0.05)
        v.tube(DARK, (-1.3, -0.6, 1.33), (-1.45, -0.6, 1.45), 0.18, 10)
        v.lamps(2.2, -3.6, 0.9, 0.75)
        v.beacon(-3.2, -0.75, 0.95)
        for share in np.linspace(0.04, 0.96, 12):
            p = low + (high - low) * share
            v.box(GREY, p[0] - 0.03, p[0] + 0.03, -0.17, 0.67, p[2] + 0.04, p[2] + 0.075)


def gpu(v, far):
    v.shell(PAINT, [(-1.6, 0.55, 1.6, 0.85, 0.85), (-1.45, 0.5, 1.75, 0.92, 0.9), (1.45, 0.5, 1.75, 0.92, 0.9), (1.6, 0.55, 1.6, 0.85, 0.85)], 0.14)
    v.wheels((-1.0, 1.0), 0.95, 0.34, 0.22, far, arch=False)
    v.beam(DARK, (1.55, 0.0, 0.55), (2.5, 0.0, 0.4), 0.09)
    if not far:
        v.box(DARK, -1.5, 1.5, -0.7, 0.7, 0.35, 0.55)
        for side in (-1, 1):
            for f in np.arange(-1.2, 0.3, 0.17):
                v.box(DARK, f, f + 0.07, side * 0.905 - 0.012, side * 0.905 + 0.012, 0.8, 1.45)
            v.box(GREY, 0.55, 1.3, side * 0.91 - 0.012, side * 0.91 + 0.012, 0.75, 1.55)
        v.tube(DARK, (-1.0, 0.4, 1.7), (-1.0, 0.4, 2.05), 0.09, 8)
        v.tube(DARK, (-1.62, -0.3, 0.9), (-1.75, -0.3, 0.9), 0.28, 10)


def fueltruck(v, far):
    chassis(v, far, -4.6, 4.3, 1.25, 1.15, (-3.3, -2.0, 3.0), 0.52)
    cab(v, far, 2.5, 4.7, 1.2, 0.7, 2.7, PAINT)
    v.shell(LIGHT, [(-4.6, 1.45, 2.75, 0.75, 0.75), (-4.4, 1.2, 3.05, 1.15, 1.15), (2.0, 1.2, 3.05, 1.15, 1.15), (2.2, 1.45, 2.75, 0.75, 0.75)], 0.6)
    for side in (-1, 1):
        v.box(GREY, -4.4, 2.0, side * 1.1 - 0.13, side * 1.1 + 0.13, 1.15, 1.3)
    if not far:
        v.lamps(4.7, -4.6, 1.2, 1.1)
        for f in (-3.0, -0.9, 1.0):
            v.tube(GREY, (f, 0.0, 3.0), (f, 0.0, 3.14), 0.32, 10)
        v.beam(DARK, (-4.3, -0.55, 3.06), (1.8, -0.55, 3.06), 0.04, 0.3)
        v.box(GREY, -0.9, 0.4, -1.27, -1.05, 0.55, 1.6, 0.05)
        v.tube(DARK, (-0.25, -1.27, 1.05), (-0.25, -1.36, 1.05), 0.38, 12)
        v.beacon(3.0, 0.0, 2.7)
        v.box(RED_LAMP, -4.64, -4.58, -0.6, 0.6, 2.0, 2.3)


def catering(v, far):
    """The box is raised to a main deck door 2.7 m up, with a platform out in front."""
    chassis(v, far, -3.9, 3.9, 1.2, 1.1, (-2.6, 2.9), 0.5)
    cab(v, far, 2.2, 4.3, 1.18, 0.65, 2.5, PAINT)
    for side in (-1, 1):
        for a, b in (((-3.3, 1.1), (1.2, 2.75)), ((1.2, 1.1), (-3.3, 2.75))):
            v.beam(GREY, (a[0], side * 0.85, a[1]), (b[0], side * 0.85, b[1]), 0.16, 0.08)
    v.box(PAINT, -3.9, 2.4, -1.25, 1.25, 2.75, 4.75, 0.08)
    v.box(GREY, -3.9, 4.9, -1.1, 1.1, 2.6, 2.75)
    for side in (-1, 1):
        v.beam(YELLOW, (2.4, side * 1.05, 3.75), (4.9, side * 1.05, 3.75), 0.05)
        for f in (2.5, 3.7, 4.87):
            v.beam(YELLOW, (f, side * 1.05, 2.75), (f, side * 1.05, 3.75), 0.05)
    if not far:
        v.box(SHADE, 2.38, 2.43, -0.55, 0.55, 2.8, 4.45)
        for side in (-1, 1):
            v.box(YELLOW, -3.7, 2.2, side * 1.255 - 0.006, side * 1.255 + 0.006, 2.95, 3.1)
            v.beam(GREY, (-3.7, side * 1.1, 0.8), (-3.7, side * 1.35, 0.0), 0.1)
        v.lamps(4.3, -3.9, 1.15, 1.05)
        v.beacon(3.0, 0.0, 2.5)


def lavatory(v, far):
    chassis(v, far, -2.6, 2.6, 1.05, 0.95, (-1.7, 1.8), 0.4)
    cab(v, far, 0.95, 2.95, 1.05, 0.55, 2.3, PAINT)
    v.box(PAINT, -2.8, 0.75, -1.08, 1.08, 1.0, 2.05, 0.28)
    v.box(GREY, -3.0, -2.5, -0.9, 0.9, 0.75, 0.95)
    if not far:
        v.box(BAGS[1], -2.5, 0.45, -1.09, 1.09, 1.4, 1.55)
        v.tube(DARK, (-1.9, -1.1, 1.0), (-1.9, -1.18, 1.0), 0.32, 12)
        for side in (-1, 1):
            v.beam(YELLOW, (-3.0, side * 0.85, 0.9), (-3.0, side * 0.85, 1.9), 0.05)
        v.beam(YELLOW, (-3.0, -0.85, 1.9), (-3.0, 0.85, 1.9), 0.05)
        v.lamps(2.95, -2.8, 1.0, 0.9)
        v.beacon(1.6, 0.0, 2.3)


def crewvan(v, far):
    van(v, far)
    if not far:
        for side in (-1, 1):
            v.box(YELLOW, -2.2, 1.6, side * 0.995 - 0.008, side * 0.995 + 0.008, 0.72, 0.9)
        v.box(DARK, -0.65, -0.25, -0.5, 0.5, 1.82, 1.86)
        v.beacon(-0.45, 0.0, 1.85)


def deicer(v, far):
    chassis(v, far, -4.5, 4.2, 1.25, 1.15, (-3.2, -1.9, 3.0), 0.52)
    cab(v, far, 2.5, 4.6, 1.2, 0.7, 2.75, PAINT)
    v.shell(LIGHT, [(-4.5, 1.25, 2.55, 1.0, 0.95), (-4.3, 1.15, 2.7, 1.18, 1.1), (1.0, 1.15, 2.7, 1.18, 1.1), (1.2, 1.25, 2.55, 1.0, 0.95)], 0.35)
    v.tube(GREY, (-3.6, 0.0, 2.65), (-3.6, 0.0, 3.3), 0.45, 10)
    v.beam(PAINT, (-3.6, 0.0, 3.3), (1.4, 0.0, 3.9), 0.34, 0.3)
    v.beam(LIGHT, (1.4, 0.0, 3.9), (3.4, 0.0, 5.0), 0.2)
    v.box(PAINT, 3.3, 4.3, -0.6, 0.6, 4.5, 5.6, 0.12)
    if not far:
        v.box(GLASS, 4.27, 4.32, -0.5, 0.5, 5.0, 5.5)
        v.beam(DARK, (4.2, 0.0, 4.6), (5.0, 0.0, 4.2), 0.08)
        v.lamps(4.6, -4.5, 1.2, 1.1)
        v.beacon(3.2, 0.0, 2.75)
        for side in (-1, 1):
            v.box(ORANGE, -4.1, 0.8, side * 1.17 - 0.008, side * 1.17 + 0.008, 1.6, 1.8)


def airstairs(v, far):
    """Steps that rise to the front to a door 2.8 m up, between white side panels."""
    chassis(v, far, -3.6, 3.0, 1.1, 0.85, (-2.5, 2.0), 0.4)
    cab(v, far, 1.6, 3.4, 0.7, 0.55, 1.85, PAINT)
    steps = 1 if far else 13
    for k in range(steps if not far else 0):
        f = -3.9 + 6.6 * k / steps
        u = 0.55 + 2.25 * (k + 1) / steps
        v.box(GREY, f, f + 6.6 / steps, -0.72, 0.72, u - 0.07, u)
    v.box(GREY, 2.7, 4.1, -0.85, 0.85, 2.7, 2.8)
    for side in (-1, 1):
        # the closed side under the steps and the handrail over them
        v.loft(PAINT, [[(f, side * 0.72, u0), (f, side * 0.8, u0), (f, side * 0.8, u1), (f, side * 0.72, u1)]
                       for f, u0, u1 in ((-3.9, 0.45, 0.85), (2.7, 2.3, 3.05))], 30.0)
        v.box(PAINT, 2.7, 4.1, side * 0.85 - 0.04, side * 0.85 + 0.04, 2.4, 3.05)
        v.beam(PAINT, (-3.9, side * 0.76, 1.8), (2.7, side * 0.76, 3.9), 0.07)
        v.beam(PAINT, (2.7, side * 0.82, 3.9), (4.05, side * 0.82, 3.9), 0.07)
        for f, u in ((-3.9, 0.8), (-2.25, 1.3), (-0.6, 1.85), (1.05, 2.35), (2.7, 2.9), (4.05, 2.9)):
            if not far:
                v.beam(PAINT, (f, side * 0.76, u), (f, side * 0.76, u + 1.0), 0.045)
        v.beam(GREY, (1.3, side * 0.6, 0.8), (2.6, side * 0.6, 2.45), 0.2)


def cone(v, far):
    v.box(DARK, -0.22, 0.22, -0.22, 0.22, 0.0, 0.05)
    sides = 5 if far else 12
    v.tube(ORANGE, (0, 0, 0.05), (0, 0, 0.36), 0.16, sides, 0.11)
    v.tube(WHITE, (0, 0, 0.36), (0, 0, 0.52), 0.11, sides, 0.082)
    v.tube(ORANGE, (0, 0, 0.52), (0, 0, 0.74), 0.082, sides, 0.035)


def chocks(v, far):
    """A pair round one wheel, joined by a rope."""
    for side in (-1, 1):
        v.loft(YELLOW, [[(side * 0.42, r, 0.0), (side * 0.72, r, 0.0), (side * 0.6, r, 0.17), (side * 0.52, r, 0.17)] for r in (-0.25, 0.25)])
    v.beam(DARK, (-0.55, 0.27, 0.03), (0.55, 0.27, 0.03), 0.025)


def towbar(v, far):
    v.beam(PAINT, (-2.4, 0, 0.45), (2.2, 0, 0.45), 0.14)
    v.beam(PAINT, (1.6, 0, 0.45), (2.45, 0.3, 0.45), 0.08)
    v.beam(PAINT, (1.6, 0, 0.45), (2.45, -0.3, 0.45), 0.08)
    v.wheels((-1.4,), 0.42, 0.2, 0.12, far, arch=False)
    v.beam(DARK, (-1.4, -0.3, 0.2), (-1.4, 0.3, 0.2), 0.07)
    v.tube(DARK, (-2.5, 0, 0.42), (-2.3, 0, 0.42), 0.16, 8)


def dumpster(v, far):
    v.loft(PAINT, [[(f * s, r * s, u) for f, r in ((-1.1, -0.85), (1.1, -0.85), (1.1, 0.85), (-1.1, 0.85))] for u, s in ((0.15, 0.85), (1.35, 1.0))])
    v.box(DARK, -1.14, 1.14, -0.9, 0.9, 1.35, 1.45, 0.03)
    for side in (-1, 1):
        v.box(SHADE, -0.8, 0.8, side * 0.9 - 0.05, side * 0.9 + 0.05, 0.8, 0.95)
        for f in (-0.8, 0.8):
            v.box(DARK, f - 0.09, f + 0.09, side * 0.65 - 0.09, side * 0.65 + 0.09, 0.0, 0.18)


def firetruck(v, far):
    chassis(v, far, -5.3, 5.0, 1.55, 1.35, (-3.6, -1.9, 3.6), 0.7)
    v.shell(PAINT, [(-5.5, 1.1, 3.15, 1.45, 1.4), (-5.2, 1.0, 3.3, 1.55, 1.48), (2.2, 1.0, 3.3, 1.55, 1.48), (2.3, 1.0, 3.1, 1.5, 1.45)], 0.18)
    cab(v, far, 2.3, 5.6, 1.52, 1.0, 3.45, PAINT, 0.5)
    v.box(PAINT, -4.6, 1.6, -1.2, 1.2, 3.3, 3.55, 0.08)
    v.beam(GREY, (1.0, 0.0, 3.75), (5.0, 0.0, 3.9), 0.16)
    if not far:
        v.tube(GREY, (4.6, 0.0, 3.4), (4.6, 0.0, 3.85), 0.22, 10)
        for side in (-1, 1):
            v.box(WHITE, -5.2, 2.2, side * 1.555 - 0.008, side * 1.555 + 0.008, 2.2, 2.4)
            for f in (-4.6, -3.0, -1.4, 0.2):
                v.box(GREY, f, f + 1.3, side * 1.55 - 0.012, side * 1.55 + 0.012, 1.25, 2.05)
        v.box(RED_LAMP, 3.4, 3.8, -1.0, 1.0, 3.45, 3.62, 0.04)
        v.lamps(5.6, -5.5, 1.45, 1.6)
        v.box(DARK, 5.45, 5.75, -1.5, 1.5, 0.85, 1.15, 0.04)


VEHICLES = [saloon, suv, pickup, van, boxtruck, semi, shuttle, tug, tractor, cart, beltloader, gpu, fueltruck, catering, lavatory, crewvan, deicer,
            airstairs, cone, chocks, towbar, dumpster, firetruck]


def ground_shade(v):
    """A dark patch under the vehicle, which grounds it where no shadow is drawn."""
    p = np.vstack([s[0] for sheets in v.part.surfaces.values() for s in sheets])
    f, r = -p[:, 0], -p[:, 2]
    f0, f1, half = f.min() * 0.93, f.max() * 0.93, min(np.abs(r).max() * 0.88, 1.45)
    points = np.array([(-f0, 0.025, half), (-f1, 0.025, half), (-f1, 0.025, -half), (-f0, 0.025, -half)])
    faces = np.array([[0, 1, 2], [0, 2, 3]])
    if np.cross(points[1] - points[0], points[2] - points[0])[1] < 0:
        faces = faces[:, ::-1]
    v.part.add((0.10, 0.10, 0.11, 1.0), points, faces)


def write_glb(path, vehicles):
    """One node, mesh and primitive for each vehicle, with its colours on the corners."""
    blob, views, accessors, made, nodes = bytearray(), [], [], [], []

    def store(array, kind, target):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        blob.extend(array.tobytes())
        entry = {"bufferView": len(views) - 1, "componentType": 5125 if array.dtype == np.uint32 else 5126, "count": len(array), "type": kind}
        if kind == "VEC3":
            entry["min"], entry["max"] = array.min(0).tolist(), array.max(0).tolist()
        accessors.append(entry)
        return len(accessors) - 1

    for v in vehicles:
        points, normals, colours, faces, base = [], [], [], [], 0
        for colour, sheets in v.part.surfaces.items():
            for p, n, _, f in sheets:
                points.append(p)
                normals.append(n)
                colours.append(np.tile(colour, (len(p), 1)))
                faces.append(f + base)
                base += len(p)
        made.append({"name": v.part.name, "primitives": [{"attributes": {
            "POSITION": store(meshes.to_godot(np.vstack(points)).astype(np.float32), "VEC3", 34962),
            "NORMAL": store(meshes.to_godot(np.vstack(normals)).astype(np.float32), "VEC3", 34962),
            "COLOR_0": store(np.vstack(colours).astype(np.float32), "VEC4", 34962)},
            "indices": store(np.vstack(faces).astype(np.uint32).ravel(), "SCALAR", 34963), "material": 0}]})
        nodes.append({"name": v.part.name, "mesh": len(made) - 1})
    doc = {"asset": {"version": "2.0", "generator": "BNA vehicles"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes,
           "meshes": made, "materials": [{"name": "vehicle"}], "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        out.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))


def main():
    made = []
    for build in VEHICLES:
        for far in (False, True):
            v = Vehicle(build.__name__ + ("_far" if far else ""))
            build(v, far)
            ground_shade(v)
            made.append(v)
        print(f"{build.__name__:12} {made[-2].triangles():5} near {made[-1].triangles():5} far")
    write_glb(f"{sys.argv[1]}/assets/vehicles/vehicles.glb", made)


if __name__ == "__main__":
    main()
