"""The body that the road cars share: one smooth skin along the length, a separate cabin with raked screens, and what hangs on them.

A car is a dictionary of numbers. Curves are given through a few points (y, value), y forward from the middle of the length. The lower skin is a
run of sections whose lower edge follows the wheel arches; the nose and tail are bent back towards the corners. The cabin's sides are a grid
between a belt line and a roof rail, so that pillars and windows fall on grid lines, and its screens and roof are one strip across it.
"""
import math

import numpy as np
from scipy.interpolate import PchipInterpolator

from fittings import *  # noqa: F403
from bench import Raw, hull, loft

PAINT = (1, 1, 1)
CLAD = (0.045, 0.047, 0.050)
GLOSS = (0.012, 0.012, 0.015)
CHROME = (0.72, 0.73, 0.75)
SEAT = (0.06, 0.062, 0.068)


def curve(points):
    p = sorted(points)
    f = PchipInterpolator([a for a, _ in p], [b for _, b in p])
    return lambda y: float(f(min(max(y, p[0][0]), p[-1][0])))


def grid(rows, inside, keep=None):
    """Faces between rows of points, sorted by what `keep(i, j)` calls them, all looking away from `inside(point)`."""
    rows = np.asarray(rows, float)
    n, k = rows.shape[:2]
    points = rows.reshape(-1, 3)
    out, score = {}, 0.0
    for i in range(n - 1):
        for j in range(k - 1):
            kind = keep(i, j) if keep else "paint"
            face = [i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1]
            face = [v for x, v in enumerate(face) if np.linalg.norm(points[v] - points[face[x - 1]]) > 1e-5]
            if len(face) < 3:
                continue
            p = points[face]
            normal = np.cross(p, np.roll(p, -1, 0)).sum(0)
            middle = p.mean(0)
            score += float(normal @ (middle - inside(middle)))
            if kind:
                out.setdefault(kind, []).append(face)
    made = {}
    for kind, faces in out.items():
        if score < 0:
            faces = [f[::-1] for f in faces]
        used = sorted({v for f in faces for v in f})
        place = {v: i for i, v in enumerate(used)}
        made[kind] = Raw(points[used], [[place[v] for v in f] for f in faces])
    return made


class Car:
    def __init__(self, spec):
        self.s = spec
        self.front, self.rear = spec["length"] / 2, -spec["length"] / 2
        self.W = spec["width"] / 2
        self.r = spec["wheel"] / 2
        self.arch_r = self.r + spec.get("arch_gap", 0.065)
        self.axles = (self.front - spec["front_overhang"], self.front - spec["front_overhang"] - spec["wheelbase"])
        self.top = curve(spec["top"])
        self.sill = curve(spec["sill"])
        self.clad = curve(spec["clad"])
        cab = spec["cabin"]
        self.rail = curve(cab["rail"])
        self.cab_front, self.cab_rear = cab["columns"][0][0], cab["columns"][-1][0]

    # ------------------------------------------------ the lower body

    def half(self, y):
        """Half the widest width at y: narrower towards both ends."""
        out = self.W
        for end, sign, length, lost in ((self.front, 1, 1.25, self.s.get("nose_in", 0.13)), (self.rear, -1, 0.95, self.s.get("tail_in", 0.09))):
            d = (end - y) * sign
            if d < length:
                out -= lost * (1 - max(d, 0) / length) ** 2.2
        # the rounded edge of the ends
        for end, sign in ((self.front, 1), (self.rear, -1)):
            d, radius = (end - y) * sign, self.s.get("end_round", 0.20)
            if d < radius:
                out -= radius - math.sqrt(max(radius ** 2 - (radius - max(d, 0)) ** 2, 0))
        return out

    def low(self, y):
        z = self.sill(y)
        for a in self.axles:
            if abs(y - a) <= self.arch_r:
                z = max(z, self.r + math.sqrt(max(self.arch_r ** 2 - (y - a) ** 2, 0)))
        return z

    def shoulder(self, y):
        return self.top(y) - self.s.get("shoulder_drop", 0.085)

    def side_x(self, y, z):
        """Half width of the skin's side at a height below the shoulder."""
        sill, sh = self.sill(y), self.shoulder(y)
        t = min(max((z - sill) / max(sh - sill, 0.05), 0.0), 1.0)
        x = np.interp(t, (0.0, 0.07, 0.17, 0.34, 0.55, 0.72, 0.85, 0.93, 1.0), (-0.085, -0.040, -0.012, 0.0, -0.004, -0.014, -0.012, -0.024, -0.050))
        out = self.half(y) + x
        # fenders stand out a little around the wheels
        for a in self.axles:
            d = math.hypot(y - a, z - self.r)
            out += self.s.get("flare", 0.018) * max(0.0, 1 - max(d - self.arch_r, 0) / 0.20) * (1 - 0.6 * max(t - 0.7, 0) / 0.3)
        return out

    def inner(self, y):
        """Half width of the belt line, where the deck ends and the cabin stands."""
        return self.half(y) - self.s.get("belt_in", 0.105)

    def bend(self, x, y, z):
        """How far the skin lies back from y: the ends are curved seen from above, and lean."""
        out = 0.0
        for end, sign, depth, lean in ((self.front, 1, self.s.get("nose_curve", 0.20), self.s["nose_lean"]),
                                       (self.rear, -1, self.s.get("tail_curve", 0.11), self.s["tail_lean"])):
            f = max(0.0, 1 - (end - y) * sign / 0.75) ** 1.5
            if f > 0:
                out -= sign * f * (depth * abs(x / self.W) ** 2.6 + float(np.interp(z, *zip(*lean))))
        return out

    def place(self, x, y, z):
        return (x, y + self.bend(x, y, z), z)

    def section(self, y):
        """The right half from the lower edge to the middle of the deck, always with the same number of points."""
        low, sill, sh, top = self.low(y), self.sill(y), self.shoulder(y), self.top(y)
        low = min(low, sh - 0.06)
        clad = min(max(low + self.s.get("lip", 0.065), self.clad(y)), sh - 0.035)
        heights = [low, low + 0.018, clad] + [clad + (sh - clad) * t for t in (0.12, 0.28, 0.46, 0.64, 0.78, 0.87, 0.94, 1.0)]
        out = [(self.side_x(y, max(low, sill)) - 0.055, low + 0.004)] + [(self.side_x(y, z), z) for z in heights]
        edge, inner = self.side_x(y, sh), self.inner(y)
        step = edge - inner
        out += [(edge - step * 0.16, sh + (top - sh) * 0.55), (edge - step * 0.45, top - 0.012), (inner, top)]
        crown = self.s.get("crown", 0.05)
        if self.s.get("open") and y < self.cab_rear:
            crown = 0.006
        for t in (0.86, 0.62, 0.36, 0.0):
            # a hood has two soft creases
            out.append((inner * t, top + crown * (1 - t * t) + (0.008 if t == 0.62 and y > self.cab_front else 0.0)))
        return out

    def stations(self):
        ys = set(np.round(np.arange(self.rear, self.front, 0.13), 4))
        for end, sign in ((self.front, -1), (self.rear, 1)):
            ys |= {round(end + sign * d, 4) for d in (0.0, 0.006, 0.02, 0.045, 0.08, 0.13, 0.20, 0.30)}
        for a in self.axles:
            ys |= {round(a + math.cos(t) * self.arch_r, 4) for t in np.linspace(0, math.pi, 17)}
            ys |= {round(a + e * (self.arch_r + 0.004), 4) for e in (-1, 1)}
        ys |= {round(v, 4) for v in (self.cab_front, self.cab_rear, *[v for o in self.s.get("open", ()) for v in o])}
        out = []
        for y in sorted(ys):
            if not out or y - out[-1] > 0.0035:
                out.append(float(y))
        return out

    def skin(self, m):
        ys = self.stations()
        opened = [(self.cab_rear, self.cab_front)] + list(self.s.get("open", ()))
        sections = [self.section(y) for y in ys]
        for side in (-1, 1):
            rows = [[self.place(side * x, y, z) for x, z in sec] for y, sec in zip(ys, sections)]

            def keep(i, j, ys=ys):
                middle = (ys[i] + ys[i + 1]) / 2
                if j >= 14 and any(a < middle < b for a, b in opened):
                    return None
                if j < 3:
                    return "clad"
                return "paint"

            made = grid(rows, lambda p: np.array([0.0, p[1] * 0.85, 0.62]), keep)
            for kind, raw in made.items():
                if kind == "clad":
                    # a hair apart, so that the simpler versions for the distance never mix the two colours
                    raw.points = raw.points + (side * 0.0006, 0.0, 0.0)
                m.add(raw, "paint" if kind == "paint" else "plastic", PAINT if kind == "paint" else CLAD)
        # the faces of both ends
        for y, sec, sign in ((ys[0], sections[0], -1), (ys[-1], sections[-1], 1)):
            across = np.linspace(-1, 1, 13)
            rows = [[self.place(x * t, y, z) for t in across] for x, z in sec[1:12]]
            made = grid(rows, lambda p, sign=sign, y=y: np.array([p[0], y - sign, p[2]]), lambda i, j: "clad" if i < 2 else "paint")
            for kind, raw in made.items():
                m.add(raw, "paint" if kind == "paint" else "plastic", PAINT if kind == "paint" else CLAD)
            z = sec[11][1]
            upper = [(-x, zz) for x, zz in sec[11:]] + [(x, zz) for x, zz in sec[11:][::-1][1:]]
            rows = [[self.place(x, y, z), self.place(x, y, zz)] for x, zz in upper]
            for raw in grid(rows, lambda p, sign=sign, y=y: np.array([p[0], y - sign, p[2]])).values():
                m.add(raw, "paint", PAINT)

    # ------------------------------------------------ what lies on the skin

    def end_y(self, x, z, sign):
        """The y of the front (1) or rear (-1) face at (x, z)."""
        end = self.front if sign > 0 else self.rear

        def wide(y):
            return self.side_x(y, min(z, self.shoulder(y))) >= abs(x)

        y = end
        if not wide(y):
            a, b = end, end - sign * 1.3
            for _ in range(22):
                mid = (a + b) / 2
                a, b = (a, mid) if wide(mid) else (mid, b)
            y = b
        return y + self.bend(x, y, z)

    def patch(self, m, kind, color, sign, x0, x1, low, high, off=0.010, cols=10, rows=4, node="body"):
        """A piece lying on the front or rear face between two x, its lower and upper edge as functions of x."""
        low_, high_ = (low if callable(low) else (lambda x: low)), (high if callable(high) else (lambda x: high))
        out = []
        for x in np.linspace(x0, x1, cols + 1):
            column = [(float(x), self.end_y(float(x), z, sign) + sign * off, z) for z in np.linspace(low_(x), high_(x), rows + 1)]
            out.append(column)
        for raw in grid(out, lambda p, sign=sign: np.array([p[0], p[1] - sign, p[2]])).values():
            m.add(raw, kind, color, node=node)

    def surface(self, side, y, z, out=0.0):
        return (side * (self.side_x(y, z) + out), y, z)

    def line(self, m, side, points, radius=0.0045, kind="dark", color=SOOT, out=0.0015, step=0.07):
        """A gap or a strip along the side, through points (y, z)."""
        fine = []
        for (a, b), (c, d) in zip(points, points[1:]):
            count = max(1, math.ceil(math.hypot(c - a, d - b) / step))
            fine += [(a + (c - a) * k / count, b + (d - b) * k / count) for k in range(count)]
        fine.append(points[-1])
        m.pipe(kind, color, [self.surface(side, y, z, out) for y, z in fine], radius, 5, caps=False, density=0.3)

    # ------------------------------------------------ the cabin

    def cabin(self, m):
        cab = self.s["cabin"]
        cols = cab["columns"]       # (y at the belt, y at the rail, what lies behind this line)
        roof_in = cab.get("roof_in", 0.27)
        stops = [0.0, 0.045, 0.085, 0.22, 0.40, 0.58, 0.74, 0.87, 0.915, 1.0]
        lines, kinds = [], []
        for (b0, t0, what), (b1, t1, _) in zip(cols, cols[1:]):
            count = max(1, math.ceil(max(abs(b1 - b0), abs(t1 - t0)) / 0.17))
            for k in range(count):
                lines.append((b0 + (b1 - b0) * k / count, t0 + (t1 - t0) * k / count))
                kinds.append(what)
        lines.append(cols[-1][:2])

        def corner(yb, yt, v):
            zb, zt = self.top(yb), self.rail(yt)
            xb, xt = self.inner(yb), self.half(yt) - roof_in
            return np.array([xb + (xt - xb) * v + 0.035 * 4 * v * (1 - v), yb + (yt - yb) * v, zb + (zt - zb) * v])

        cells = [[corner(yb, yt, v) for v in stops] for yb, yt in lines]
        # the side ends a radius short of the true edge, where the strip across rounds it off
        radius = 0.055
        edge = [(0, j) for j in range(len(stops))] + [(i, len(stops) - 1) for i in range(1, len(lines))] \
            + [(len(lines) - 1, j) for j in range(len(stops) - 2, -1, -1)]
        sharp = {key: cells[key[0]][key[1]].copy() for key in edge}

        def inward(i, j):
            steps = []
            if i == 0:
                steps.append(cells[1][j] - sharp[(i, j)] if j else np.array([0, -1.0, 0]))
            if i == len(lines) - 1:
                steps.append(cells[i - 1][j] - sharp[(i, j)] if j else np.array([0, 1.0, 0]))
            if j == len(stops) - 1:
                steps.append(cells[i][j - 1] - sharp[(i, j)])
            total = sum(s / np.linalg.norm(s) for s in steps)
            return total / np.linalg.norm(total)

        moves = {key: inward(*key) * radius * (0.35 if key[1] == 0 else 1.0) for key in edge}
        for (i, j), by in moves.items():
            cells[i][j] = sharp[(i, j)] + by

        def side_kind(i, j):
            what = kinds[i]
            if what == "black":
                return "gloss"
            if what in ("glass", "tint") and 1 <= j <= 7:
                return what if 2 <= j <= 6 else "seal"
            return "paint"

        for side in (-1, 1):
            rows = [[(side * p[0], p[1], p[2]) for p in column] for column in cells]
            made = grid(rows, lambda p: np.array([0.0, p[1], p[2] - 0.2]), side_kind)
            self._emit(m, made, side)
        # the strip across: up the windscreen, along the roof, down the rear window
        across = [-1.0, -0.955, -0.88, -0.62, -0.32, 0.0, 0.32, 0.62, 0.88, 0.955, 1.0]
        crown, bows = cab.get("crown", 0.05), cab.get("bow", (0.13, 0.07, -0.03, -0.07))
        top_count = len(stops) - 1
        rows = []
        for n, key in enumerate(edge):
            i, j = key
            c = sharp[key]
            if n <= top_count:
                bow = bows[0] + (bows[1] - bows[0]) * stops[j]
            elif i == len(lines) - 1:
                bow = bows[3] + (bows[2] - bows[3]) * stops[j]
            else:
                t = (lines[i][1] - lines[0][1]) / (lines[-1][1] - lines[0][1])
                bow = bows[1] + (bows[2] - bows[1]) * t
            x = c[0] - radius
            row = [(x * t, c[1] + bow * (1 - t * t), c[2] + crown * (1 - t * t)) for t in across]
            rows.append(row)
        screen = cab.get("rear_glass", "glass")

        def top_kind(n, j):
            if n < top_count:
                if 1 <= j <= 8 and 1 <= n <= 7:
                    return "glass"
                return "seal" if n < 8 else "paint"
            if n >= len(edge) - 1 - top_count:
                v = len(edge) - 2 - n
                if screen and 1 <= j <= 8 and cab.get("rear_low", 2) <= v <= 7:
                    return screen
                return "paint"
            return "paint"

        made = grid(rows, lambda p: np.array([0.0, p[1], p[2] - 0.4]), top_kind)
        self._emit(m, made, 0)
        # the rounded edges between them
        for side, end in ((-1, 0), (1, len(across) - 1)):
            strip = []
            for n, key in enumerate(edge):
                c = sharp[key]
                a = cells[key[0]][key[1]]
                d = np.array(rows[n][end])
                a, c = np.array([side * a[0], a[1], a[2]]), np.array([side * c[0], c[1], c[2]])
                strip.append([(1 - t) ** 2 * a + 2 * t * (1 - t) * c + t * t * d for t in (0.0, 0.3, 0.7, 1.0)])
            for raw in grid(strip, lambda p: np.array([0.0, p[1], p[2] - 0.4])).values():
                m.add(raw, "paint", PAINT)
        self.cells, self.lines, self.stops, self.kinds = cells, lines, stops, kinds

    @staticmethod
    def _emit(m, made, side):
        for kind, raw in made.items():
            if kind in ("seal", "gloss"):
                # a hair apart from the paint, as the cladding is
                raw.points = raw.points + ((side * 0.0006, 0.0, 0.0) if side else (0.0, 0.0, 0.0006))
            if kind == "paint":
                m.add(raw, "paint", PAINT)
            elif kind == "gloss":
                m.add(raw, "screen", GLOSS)
            elif kind == "seal":
                m.add(raw, "rubber", BLACK)
            else:
                m.add(raw, "coat", (0, 0, 0), node="glass")
                if kind == "tint":
                    # layers of glass behind each other make it darker
                    inwards = np.array([-side, 0, 0]) if side else np.array([0, 0.8, -0.6])
                    for deep in (0.012, 0.024, 0.036):
                        m.add(Raw(raw.points + inwards * deep, raw.faces), "coat", (0, 0, 0), node="glass")

    # ------------------------------------------------ inside and under

    def inside(self, m, rows):
        """Floor, walls, dash, wheel and seats. `rows` are the y of the seat rows' front edges."""
        front, rear = self.cab_front, self.cab_rear
        x = self.W - 0.16
        floor = self.s.get("floor", 0.46)
        m.box("dark", SOOT, -x, x, rear + 0.12, front - 0.05, floor - 0.06, floor, 0.0, density=0.15)
        belt = min(self.top(0.0), self.top(rear + 0.3)) - 0.05
        for side in (-1, 1):
            m.box("plastic", (0.07, 0.07, 0.075), side * x, side * (x + 0.02), rear + 0.2, front - 0.1, floor, belt, 0.0, density=0.15)
        for y in (rear + 0.12, front - 0.06):
            m.box("plastic", (0.07, 0.07, 0.075), -x, x, y - 0.01, y + 0.01, floor, self.top(y) - 0.05, 0.0, density=0.15)
        z = self.top(front)
        m.add(block(2 * x, 0.36, 0.20, 0.07, 3), "plastic", (0.05, 0.05, 0.055), at(0, front - 0.20, z - 0.11))
        m.add(block(0.34, 0.13, 0.08, 0.03, 2), "plastic", (0.035, 0.035, 0.04), at(-0.40, front - 0.33, z + 0.005))
        steering(m, (-0.40, front - 0.30, z - 0.17), (-0.40, front - 0.52, z - 0.03), 0.175)
        seat_z = self.top(0.0) - 0.42
        for k, y in enumerate(rows):
            for sx in ((-0.40, 0.40) if k == 0 else (-0.45, 0.0, 0.45)):
                wide = 0.50 if k == 0 else 0.44
                seat(m, (sx, y, seat_z), wide, SEAT, 14, 0.56, 0.46)
                m.add(block(0.24, 0.10, 0.17, 0.045, 2), "vinyl", SEAT, at(sx, y - 0.60, seat_z + 0.74))
        m.box("plastic", (0.05, 0.05, 0.055), -0.14, 0.14, rows[0] - 0.4, front - 0.3, floor, seat_z + 0.16, 0.05, 2)

    def under(self, m):
        front, rear = self.axles
        x = self.W - 0.36
        low = self.s.get("clearance", 0.27)
        m.box("dark", SOOT, -self.W + 0.14, self.W - 0.14, rear + self.arch_r, front - self.arch_r, low, 0.50, 0.02, 1, density=0.15)
        m.box("dark", SOOT, -self.W + 0.45, self.W - 0.45, rear - 0.1, front + 0.1, low + 0.08, 0.55, 0.02, 1, density=0.15)
        for y0, y1 in ((self.rear + 0.28, rear - self.arch_r), (front + self.arch_r, self.front - 0.28)):
            if y1 > y0:
                m.box("dark", SOOT, -self.W + 0.42, self.W - 0.42, y0, y1, max(self.sill(y0), self.sill(y1)) + 0.03, 0.58, 0.02, 1, density=0.15)
        for a in self.axles:
            for side in (-1, 1):
                outer = self.side_x(a, self.r + self.arch_r) - 0.07
                ring = [(a + math.cos(t) * (self.arch_r + 0.012), self.r + math.sin(t) * (self.arch_r + 0.012)) for t in np.linspace(0, math.pi, 17)]
                rows = [[(side * px, y, z) for y, z in ring] for px in (x, outer)]
                # seen from inside the arch
                for raw in grid(rows, lambda p, a=a: np.array([p[0], 2 * p[1] - a, 2 * p[2] - self.r])).values():
                    m.add(raw, "dark", SOOT, density=0.2)
                wall = polygon((a + self.arch_r, 0.30), *ring, (a - self.arch_r, 0.30))
                m.add(slab(wall, 0.01, 0.0), "dark", SOOT, seen(side * x - 0.005), density=0.15)

    def arch_lips(self, m, kind, color, radius=0.016):
        for a in self.axles:
            for side in (-1, 1):
                points = []
                for t in np.linspace(0.02, math.pi - 0.02, 22):
                    y, z = a + math.cos(t) * (self.arch_r + 0.006), self.r + math.sin(t) * (self.arch_r + 0.006)
                    if z > self.sill(y):
                        points.append(self.surface(side, y, z, 0.0))
                m.pipe(kind, color, points, radius, 6, density=0.3)

    def wheels(self, m, width=0.25, spokes=5, color=(0.62, 0.64, 0.66)):
        r, w = self.r, width / 2
        h = r * 0.68
        tyre = [(h, -w * 0.75), (h + 0.02, -w * 0.92, 0.01), (r * 0.86, -w, 0.04), (r * 0.985, -w * 0.82, 0.03), (r, -w * 0.55),
                (r, -w * 0.30), (r - 0.010, -w * 0.27), (r - 0.010, -w * 0.18), (r, -w * 0.15), (r, w * 0.15), (r - 0.010, w * 0.18),
                (r - 0.010, w * 0.27), (r, w * 0.30), (r, w * 0.55), (r * 0.985, w * 0.82, 0.03), (r * 0.86, w, 0.04), (h + 0.02, w * 0.92, 0.01),
                (h, w * 0.75)]
        lip = [(h + 0.004, w * 0.70), (h + 0.006, w * 0.90, 0.004), (h - 0.016, w * 0.93, 0.004), (h - 0.030, w * 0.72), (h - 0.034, w * 0.30)]
        barrel = [(h - 0.032, w * 0.34), (0.05, w * 0.20), (0.0, w * 0.20)]
        for y in self.axles:
            for side in (-1, 1):
                x = side * (self.W - 0.045 - w)
                place = at(x, y, r) @ at(turn=(0, 90 * side, 0))
                m.turns(place, r, width)
                m.add(turned(tyre, 36), "rubber", BLACK, place, density=0.6)
                m.add(turned(lip, 30, looks=1), "alloy", color, place, density=0.7)
                m.add(turned(barrel, 24, looks=1), "dark", SOOT, place, density=0.2)
                m.add(turned([(h * 0.70, w * 0.40), (h * 0.70, w * 0.34), (0.06, w * 0.34)], 24, looks=1), "steel", (0.30, 0.30, 0.30), place, density=0.4)
                m.add(turned([(0, -w * 0.3), (h * 0.9, -w * 0.45), (h + 0.01, -w * 0.75)], 20, looks=-1), "dark", SOOT, place, density=0.2)
                for k in range(spokes):
                    t = math.tau * k / spokes
                    for twin in (-1, 1):
                        inner_, outer_ = t + twin * 0.20, t + twin * 0.12
                        pts = []
                        for rad, ang, z, half in ((0.045, inner_, w * 0.86, 0.017), (h - 0.022, outer_, w * 0.80, 0.014)):
                            c, s = math.cos(ang), math.sin(ang)
                            for e in (-1, 1):
                                for dz in (0.0, -0.028):
                                    pts.append((c * rad - s * half * e, s * rad + c * half * e, z + dz))
                        m.add(hull(pts, 0.004, 1), "alloy", color, place, density=0.5)
                m.add(turned([(0, w * 0.97), (0.038, w * 0.95, 0.008), (0.068, w * 0.86, 0.006), (0.072, w * 0.5)], 20, looks=1), "alloy", color, place)

    # ------------------------------------------------ hardware

    def mirrors(self, m, y, z, high=0.17, wide=0.23):
        for side in (-1, 1):
            x0 = self.inner(y)
            x = self.W + 0.11
            shell = [(side * (x + e * wide / 2 * (1 if back else 0.8)), y + (-0.06 if back else 0.075), z + h * high / 2 * (1 if back else 0.6))
                     for e in (-1, 1) for h in (-1, 1) for back in (0, 1)]
            m.add(hull(shell, 0.03, 3), "paint", PAINT)
            m.add(block(wide - 0.05, 0.006, high - 0.05, 0.002, 1), "chrome", CHROME, at(side * x, y - 0.066, z))
            m.bar("plastic", CLAD, (side * (x0 - 0.02), y, z - high / 2 + 0.01), (side * (x - wide / 3), y, z - 0.03), 0.07, 0.035, 0.012)

    def door_handle(self, m, y, z):
        for side in (-1, 1):
            m.pipe("chrome", CHROME, [self.surface(side, y - 0.085, z, 0.0), self.surface(side, y - 0.07, z, 0.028) , self.surface(side, y + 0.07, z, 0.028),
                                      self.surface(side, y + 0.085, z, 0.0)], 0.011, 8, density=0.3)

    def wipers(self, m):
        cols = self.s["cabin"]["columns"]
        yb, yt = cols[0][0], cols[0][1]
        zb, zt = self.top(yb), self.rail(yt)
        bows, crown = self.s["cabin"].get("bow", (0.13, 0.07, -0.03, -0.07)), self.s["cabin"].get("crown", 0.05)

        def on(x, v):
            t = x / (self.inner(yb) - 0.055)
            bow = bows[0] + (bows[1] - bows[0]) * v
            return (x, yb + (yt - yb) * v + bow * (1 - t * t) + 0.012, zb + (zt - zb) * v + crown * (1 - t * t) + 0.016)

        m.pipe("coat", BLACK, [on(x, 0.02) for x in np.linspace(-0.68, 0.68, 9)], 0.018, 6, density=0.3)
        for a, b in ((-0.62, -0.08), (0.02, 0.50)):
            m.pipe("rubber", BLACK, [on(a, 0.06), on((a + b) / 2, 0.11), on(b, 0.16)], 0.009, 5, density=0.3)

    def plates(self, m, front_z, rear_z):
        for sign, z in ((1, front_z), (-1, rear_z)):
            if z is None:
                continue
            y = max(self.end_y(0.0, z + d, sign) * sign for d in (-0.07, 0, 0.07)) * sign
            m.box("plastic", BLACK, -0.165, 0.165, y, y + sign * 0.022, z - 0.085, z + 0.085, 0.006, 1)
            m.label("number_plate", (0, y + sign * 0.024, z), (0, sign, 0), 0.30)

    def exhaust(self, m, x, z):
        y = self.rear + 0.30
        end = self.end_y(x, max(z + 0.08, self.low(self.rear + 0.05) + 0.03), -1)
        m.pipe("steel", (0.2, 0.2, 0.2), [(x, y + 0.2, z), (x, end, z)], 0.038, 12, caps=False)
        m.pipe("dark", SOOT, [(x, end + 0.04, z), (x, end - 0.002, z)], 0.032, 12)
