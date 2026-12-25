"""The paint of the airlines on the 737-800: what changes from one to the next, and nothing else.

A livery draws on the sheets of paint.py in metres on the aircraft: x from the nose (-19.83) to the tail (19.6) and y up. Both sides use the same x,
so shapes are mirrored and words are not. The places were measured, to about 0.1 m, on photographs of real aircraft that were stretched onto the side
view of this model. Doors, windows, joints and dirt come on top and are the same for everybody.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator, splev, splprep

import b738 as ac

WHITE, NAVY = (229, 231, 233), (12, 27, 66)
HEAVY, BROAD, NARROW = "FiraSans-ExtraBold", "FiraSans-SemiBold", "BarlowSemiCondensed-SemiBold"


def smooth(points, n=60, loose=0.015):
    """A soft curve that passes the given points, which are only known to a few centimetres."""
    p = np.array(points, float)
    knots, _ = splprep(p.T, s=len(p) * loose ** 2, k=min(3, len(p) - 1))
    return list(zip(*splev(np.linspace(0, 1, n), knots)))


def across(points, n=400):
    """A curve through all points, which follow each other from the nose to the tail."""
    p = np.array(points, float)
    x = np.linspace(p[0, 0], p[-1, 0], n)
    return list(zip(x, PchipInterpolator(p[:, 0], p[:, 1])(x)))


def ribbon(s, path, colour, middle=0.0, flip=False):
    """A band whose width changes. `path` holds places on its middle line and the width there: x, y, width. With `flip` it is mirrored about x = middle."""
    p = np.array(path, float)
    knots, u = splprep(p[:, :2].T, s=len(p) * 0.02 ** 2)
    steps = np.linspace(0, 1, 60 * len(p))
    for x, y, w in zip(*splev(steps, knots), np.interp(steps, u, p[:, 2])):
        if w > 0.004:
            s.dot("paint", 2 * middle - x if flip else x, y, w / 2, colour)


def flag(s, x, y, w, h, red=(178, 34, 52), white=(240, 240, 240), blue=(40, 42, 96)):
    """The flag of the United States. Its star field leads: on both sides it lies towards the nose."""
    for k in range(13):
        s.area("paint", [(x, y + h * k / 13), (x + w, y + h * k / 13), (x + w, y + h * (k + 1) / 13), (x, y + h * (k + 1) / 13)], red if k % 2 == 0 else white)
    s.area("paint", [(x, y + h * 6 / 13), (x + w * 0.42, y + h * 6 / 13), (x + w * 0.42, y + h), (x, y + h)], blue)


def bare_edge(s):
    """The front edge of the fin, whose metal rain and ice keep free of paint."""
    s.line("paint", [(ac.fin_lead(y) + 0.045, y) for y in (4.25, 7.0, 9.9)], 0.11, (182, 185, 189))


class Livery:
    """An aircraft without an airline: white with bare edges around its doors."""
    body = fin = winglet = cowl = WHITE  # what lies under everything else
    outline = (176, 180, 185)  # the band around doors and exits
    note = (170, 20, 30)  # small writing on the doors

    def draw_body(self, s, left):
        """Everything on one side of the body, below as far as the middle of the belly and above as far as the middle of the roof."""

    def finish_body(self, s, left):
        """What lies over the doors and windows."""

    def draw_fin(self, s, left):
        """The same as draw_body for the fin with the rudder and its long front edge on the roof."""

    def draw_winglet(self, s):
        """Here x is the usual one and y the metres along the winglet from the wing to its tip, 2.62 m up."""

    def draw_cowl(self, s, left):
        """Here y is the metres round the cowl, 0 on top and below zero to the side that is seen."""


def widget(s, x, foot, w, h, red=(206, 22, 46), maroon=(132, 18, 42)):
    """Delta's symbol, `w` metres wide from x on and `h` high."""
    m = x + w / 2
    s.area("paint", [(m, foot + h), (m - w * 0.245, foot + h * 0.42), (m, foot + h * 0.255), (m + w * 0.245, foot + h * 0.42)], red)
    s.area("paint", [(m - w * 0.285, foot + h * 0.325), (m - w / 2, foot), (m - 0.02, foot + h * 0.145)], maroon)
    s.area("paint", [(m + w * 0.285, foot + h * 0.325), (m + w / 2, foot), (m + 0.02, foot + h * 0.145)], maroon)
    s.area("paint", [(m - w * 0.40, foot), (m, foot + h * 0.105), (m + w * 0.40, foot)], red)


class Delta(Livery):
    fin = winglet = cowl = NAVY
    RED, MAROON = (206, 22, 46), (132, 18, 42)
    BELLY = ((-17.75, -1.165), (-17.50, -1.085), (-17.20, -1.035), (-16.70, -0.985), (-15.75, -0.92), (-14.25, -0.80), (-12.0, -0.60), (-10.5, -0.465),
             (-9.0, -0.345), (-7.5, -0.24), (-6.0, -0.14), (-4.5, -0.065), (-3.4, -0.03), (-2.6, -0.02), (-1.8, -0.035), (0.0, -0.13), (3.0, -0.29),
             (6.0, -0.47), (9.0, -0.65), (11.25, -0.80), (12.6, -0.93))

    def draw_body(self, s, left):
        s.area("paint", across(self.BELLY) + [(12.6, -1.75), (-17.75, -1.75)], NAVY)
        # symbol, then name, above the windows ahead of the wing: both sides read from left to right
        s.text("DELTA", -12.36 if left else -13.60, 1.42, 0.56, NAVY, spacing=0.17, stretch=1.10)
        widget(s, -13.56 if left else -8.60, 1.42, 0.66, 0.60)
        s.text("N3753", 8.55 if left else 9.35, 1.52, 0.30, NAVY, font=NARROW, spacing=0.03)
        flag(s, 7.55 if left else 8.40, 1.52, 0.57, 0.30)

    def draw_fin(self, s, left):
        s.area("paint", [(19.9, 8.34), (15.5, 8.33), (14.0, 6.10), (14.68, 6.51), (16.39, 5.47), (19.9, 7.60)], self.RED)
        s.area("paint", [(14.68, 6.51), (12.6, 5.25), (13.0, 4.55), (13.47, 5.0), (14.84, 1.9), (15.97, 1.9), (16.39, 5.47)], self.MAROON)
        s.area("paint", [(13.47, 5.0), (12.0, 3.4), (12.0, 1.9), (14.84, 1.9)], NAVY)
        s.area("paint", [(19.9, 6.72), (17.25, 4.90), (19.9, 3.20)], self.RED)
        s.area("paint", [(17.25, 4.90), (16.76, 1.9), (19.9, 1.9), (19.9, 3.20)], self.MAROON)
        s.text("3753", 17.45, 9.30, 0.20, (225, 227, 230), font=NARROW, spacing=0.02)


class Southwest(Livery):
    """The scheme of 2014 with the heart, after N8779Q. The number is that of a 737-800."""
    BLUE, RED, YELLOW, SILVER = (44, 66, 166), (208, 22, 42), (250, 178, 28), (203, 202, 202)
    body = fin = winglet = cowl = BLUE
    outline = note = (228, 229, 232)
    NUMBER = "N8642E"
    # The silver lines between the bands: the middle of the first, and front and rear edge of the others, from the top down.
    FIRST = ((9.75, 3.55), (8.90, 2.92), (8.55, 2.53), (8.10, 1.75), (7.45, 1.20), (7.00, 0.80), (6.20, 0.20), (5.20, -0.47), (4.30, -0.86), (3.4, -1.18),
             (2.2, -1.55))
    SECOND = (((18.70, 10.1), (18.55, 9.93), (17.05, 8.0), (15.45, 6.0), (14.50, 5.0), (13.60, 4.0), (12.80, 3.0), (12.15, 2.2), (11.80, 1.9), (11.20, 1.6),
               (10.55, 1.25), (9.90, 1.0), (9.30, 0.7), (8.67, 0.35), (8.0, 0.0), (7.17, -0.4), (6.40, -0.7), (5.45, -0.95), (4.4, -1.22), (2.9, -1.55)),
              ((19.35, 10.1), (19.20, 9.93), (17.50, 8.0), (16.00, 6.0), (14.95, 5.0), (14.05, 4.0), (13.15, 3.0), (12.50, 2.2), (12.15, 1.9), (11.65, 1.6),
               (11.10, 1.25), (10.40, 1.0), (9.70, 0.7), (9.10, 0.35), (8.45, 0.0), (7.60, -0.4), (6.83, -0.7), (6.00, -0.95), (4.9, -1.22), (3.3, -1.55)))
    THIRD = (((18.60, 5.10), (18.39, 4.87), (16.72, 3.0), (15.95, 2.25), (15.10, 1.42), (14.62, 0.93), (13.95, 0.47), (13.40, 0.14), (12.65, -0.21),
              (11.78, -0.49), (10.9, -0.71), (10.0, -0.88), (8.5, -1.08), (6.5, -1.34), (4.5, -1.60)),
             ((18.60, 4.63), (18.26, 4.30), (17.10, 3.0), (16.35, 2.25), (15.32, 1.35), (14.75, 0.83), (14.05, 0.37), (13.50, 0.04), (12.70, -0.30),
              (11.82, -0.56), (10.9, -0.77), (10.0, -0.93), (8.5, -1.13), (6.5, -1.39), (4.5, -1.65)))

    def bands(self, s):
        first, second, third = smooth(self.FIRST), [smooth(edge) for edge in self.SECOND], [smooth(edge) for edge in self.THIRD]
        s.area("paint", first + second[0][::-1] + [(9.0, 10.5)], self.YELLOW)
        s.area("paint", second[1] + third[0][::-1] + [(20.5, 5.1), (20.5, 10.5)], self.RED)
        s.line("paint", first, 0.20, self.SILVER)
        s.area("paint", second[0] + second[1][::-1], self.SILVER)
        s.area("paint", third[0] + third[1][::-1], self.SILVER)
        flag(s, 11.07, 2.50, 1.06, 0.43)

    def draw_body(self, s, left):
        self.bands(s)
        s.words("Southwest", -13.25, -3.32, 0.52, 1.30, WHITE, HEAVY)
        s.words(self.NUMBER, 8.50, 10.30, 1.45, 0.29, (58, 58, 66), BROAD)
        if left:
            self.heart(s, -13.96, 1.36, 0.17)

    def draw_fin(self, s, left):
        self.bands(s)
        bare_edge(s)

    def draw_winglet(self, s):
        up = np.linspace(0.0, 2.75, 30)
        front, rear = ac.winglet_edges(up)
        # the two colours part at the rear edge near the tip and at the front edge near the wing
        between = front + (rear - front) * np.interp(up, [0.0, 0.3, 1.1, 1.8, 2.3, 2.75], [0.10, 0.22, 0.50, 0.75, 1.0, 1.3])
        middle, back = list(zip(between, up)), list(zip(rear + 0.05, up))
        s.area("paint", list(zip(front - 0.05, up)) + middle[::-1], self.YELLOW)
        s.area("paint", middle + back[::-1], self.RED)
        s.line("paint", middle, 0.035, self.SILVER)
        foot = [(3.40, 0.02), (4.0, 0.06), (4.5, 0.16), (4.9, 0.32)]
        s.area("paint", foot + [(4.9, -0.1), (3.4, -0.1)], (174, 177, 179))
        s.line("paint", foot, 0.04, self.SILVER)

    def draw_cowl(self, s, left):
        front, back = -5.02, -2.44
        at = 0.0
        for part, long, colour in (("Southwest", 1.80, WHITE), (".", 0.08, self.RED), ("com", 0.66, WHITE)):
            x = front + at if left else back - at - long
            s.words(part, x, x + long, -1.16, 0.25, colour, HEAVY)
            at += long + 0.02

    def heart(self, s, x, y, r):
        """The heart of the scheme, `r` metres to each side: yellow, red and blue bands in a silver line."""
        a = np.linspace(0, 2 * np.pi, 60)
        shape = np.stack([np.sin(a) ** 3, (13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)) / 15.5], -1)
        s.area("paint", [(x + 1.16 * r * p[0], y + 1.12 * r * p[1]) for p in shape], self.SILVER)
        s.area("paint", [(x + r * p[0], y + r * p[1]) for p in shape], self.RED)
        # everything above a slanted line is yellow, everything below another one blue
        for cut, above, colour in ((0.30, True, self.YELLOW), (-0.42, False, self.BLUE)):
            part = [p if (p[1] + 0.55 * p[0] > cut) == above else None for p in shape]
            kept = [p for p in part if p is not None]
            if len(kept) > 2:
                s.area("paint", [(x + r * p[0], y + r * p[1]) for p in kept], colour)


class American(Livery):
    """The scheme of 2013, after N898NN."""
    SILVER, WHITE, GREY = (194, 196, 199), (229, 230, 231), (203, 204, 206)
    RED, DARK_RED, SLATE = (200, 24, 32), (152, 22, 30), (66, 82, 94)
    body = fin = cowl = winglet = SILVER
    outline = (228, 229, 231)
    # where the painted flag begins, from the front edge of the fin down to the belly
    FRONT = ((13.35, 4.60), (12.98, 3.95), (12.40, 3.12), (11.80, 2.33), (11.30, 1.85), (10.85, 1.53), (10.25, 1.17), (9.65, 0.82), (9.15, 0.42), (8.60, -0.15),
             (8.05, -0.75), (7.55, -1.35), (7.3, -1.75))
    # the red stripes behind the blue field, and those that cross the whole fin and the body: upper and lower edge
    SHORT, LONG = ((10.10, 9.26), (8.42, 7.55), (6.68, 5.84), (4.95, 4.09)), ((3.18, 2.38), (1.55, 0.80))
    END = 17.84  # the tail cone behind it is plain

    def edge(self, y):
        """Where the blue field ends."""
        return 15.42 + 0.553 * (y - 4.05)

    def stripes(self, s):
        front = np.array(smooth(self.FRONT))
        start = lambda y: float(np.interp(-y, -front[:, 1], front[:, 0]))  # noqa: E731
        s.area("paint", [tuple(p) for p in front] + [(self.END, -1.75), (self.END, 2.05), (20.5, 2.05), (20.5, 10.2), (14, 10.2)], self.WHITE)
        self.streaks(s)
        whites = [(9.26, 8.42), (7.55, 6.68), (5.84, 4.95), (4.09, 3.18), (2.38, 1.55), (0.80, -0.10)]
        for red, rows in ((True, self.SHORT + self.LONG), (False, whites)):
            for high, low in rows:
                short = low > 4.0 or (high, low) == self.SHORT[-1]
                left = self.edge if short else start
                end = 20.5 if high > 2.0 else self.END
                part = lambda a, b: [(left(a), a), (end, a), (end, b), (left(b), b)]  # noqa: E731
                step = high - low
                s.area("paint", part(high, low), self.RED if red else self.WHITE)
                # each stripe is a pair: darker red above, a shade of grey low in the white
                if red:
                    s.area("paint", part(high - 0.12 * step, high - 0.62 * step), self.DARK_RED)
                    s.area("paint", part(high - 0.50 * step, high - 0.62 * step), (172, 22, 30))
                else:
                    s.area("paint", part(high - 0.38 * step, high - 0.78 * step), self.GREY)

    def streaks(self, s):
        """The blue field: rows of blue between white lines, each row torn into streaks from light to dark."""
        dice = np.random.default_rng(1935)
        shades = np.array([(16, 30, 66), (18, 58, 112), (20, 92, 152), (26, 126, 182), (48, 152, 200)], float)
        lines = (10.10, 9.18, 8.30, 7.40, 6.52, 5.63, 4.75, 3.97)
        for high, low in zip(lines, lines[1:]):
            rows = np.linspace(high, low, 7)
            for k, (a, b) in enumerate(zip(rows, rows[1:])):
                # light above and dark below, with one row that goes the other way
                level = np.clip(3.4 - 0.62 * k + dice.normal(0, 0.55), 0, 4)
                x, wave = np.linspace(12.0, 19.4, 60), dice.uniform(0, 6.3, 3)
                tone = np.clip(level + 0.65 * np.sin(1.1 * x + wave[0]) + 0.45 * np.sin(2.9 * x + wave[1]), 0, 4)
                for q in range(59):
                    colour = tuple(int(np.interp(tone[q], range(5), shades[:, i])) for i in range(3))
                    s.area("paint", [(x[q], a), (x[q + 1], a), (x[q + 1], b), (x[q], b)], colour)
            if low > 4.0:
                s.area("paint", [(12, low + 0.085), (19.4, low + 0.085), (19.4, low - 0.085), (12, low - 0.085)], self.WHITE)
        s.area("paint", [(self.edge(10.2), 10.2), (20.5, 10.2), (20.5, 3.97), (self.edge(3.97), 3.97)], self.WHITE)

    def draw_body(self, s, left):
        self.stripes(s)
        first, last = -12.02, -3.33
        s.words("Amer\u0131can", first, last, 0.42, 1.34, self.SLATE, BROAD)
        # the dot of this i is a square
        dot = first + 5.14 if left else last - 5.14
        s.area("paint", [(dot - 0.14, 1.70), (dot + 0.14, 1.70), (dot + 0.14, 1.97), (dot - 0.14, 1.97)], self.SLATE)
        # the eagle between two wings
        s.fade([(1.99, (66, 160, 212)), (1.62, (32, 112, 178)), (1.33, (20, 52, 112))],
               [(-12.92, 1.33)] + smooth(((-12.52, 1.84), (-12.40, 1.92), (-12.22, 1.97), (-11.87, 1.99))) + smooth(((-12.26, 1.50), (-12.36, 1.41), (-12.50, 1.36), (-12.92, 1.33))))
        s.area("paint", smooth(((-13.42, 1.19), (-13.20, 1.27), (-12.95, 1.29), (-12.72, 1.27), (-12.54, 1.20)))
               + smooth(((-12.54, 1.20), (-12.60, 1.00), (-12.72, 0.80), (-12.86, 0.58))) + [(-13.1, 0.9)], WHITE)
        s.fade([(1.12, (214, 34, 40)), (0.70, (196, 22, 32)), (0.27, (150, 20, 30))],
               [(-14.02, 0.27)] + smooth(((-13.16, 1.11), (-12.95, 1.08), (-12.80, 0.95), (-12.76, 0.78), (-12.84, 0.55), (-13.00, 0.37), (-13.24, 0.28), (-14.02, 0.27))))
        s.dot("paint", -13.90, 1.32, 0.115, (52, 62, 150))
        flag(s, 5.25, 0.10, 0.57, 0.30)
        s.words("N898NN", 6.65, 8.12, 0.11, 0.31, self.SLATE, NARROW)
        s.words("3JH", 7.22, 7.62, -0.22, 0.14, self.SLATE, NARROW)

    def finish_body(self, s, left):
        # the band round the rear door has to stand out from every stripe
        x0, y0, x1, y1 = 11.66, 0.02, 12.52, 1.66
        s.box("paint", x0 - 0.055, y0 - 0.055, x1 + 0.055, y1 + 0.055, 0.18, (84, 98, 110), 0.05)
        for x in (x0 - 0.03, x1 + 0.03):
            s.area("paint", [(x - 0.025, 1.50), (x + 0.025, 1.50), (x + 0.025, 0.80), (x - 0.025, 0.80)], self.outline)

    def draw_fin(self, s, left):
        self.stripes(s)
        bare_edge(s)

    def draw_winglet(self, s):
        s.area("paint", [(3, 2.17), (7, 2.17), (7, 3), (3, 3)], self.RED)


class United(Livery):
    """The scheme of 2019, after N37267."""
    BLUE, SKY, GREY = (24, 72, 170), (100, 190, 232), (198, 200, 203)
    cowl = winglet = BLUE
    outline = (120, 124, 130)
    KEEL = ((-18.35, -1.00), (-17.4, -0.75), (-15.5, -0.35), (-13.5, -0.13), (-12.0, -0.05), (-8.0, -0.02), (-6.0, 0.0), (-3.0, -0.04), (0.0, -0.22), (4.0, -0.45),
            (7.0, -0.40), (9.0, -0.25), (11.5, 0.05), (13.5, 0.35), (15.0, 0.75), (16.2, 1.30), (17.0, 1.75))
    # The globe: rings of dark bricks between dark arcs. Each arc goes from the front edge of the fin over its rear side to its foot.
    # The picture shows a narrower fin than this model's: SHIFT says by how much its front edge lies too far back at each height.
    SHIFT = ((1.8, 0.55), (2.2, 0.60), (3.0, 0.80), (3.5, 0.95), (4.2, 0.92), (5.0, 0.68), (6.0, 0.57), (7.0, 0.36), (7.6, 0.36))
    ARCS = (((15.10, 6.95), (15.33, 6.70), (15.42, 6.38), (15.38, 5.98), (15.20, 5.62), (14.90, 5.34), (14.55, 5.18), (14.10, 5.12)),
            ((15.50, 6.98), (15.98, 6.85), (16.35, 6.45), (16.54, 5.95), (16.55, 5.45), (16.36, 5.00), (16.00, 4.60), (15.50, 4.22), (15.00, 3.96), (14.40, 3.76), (13.50, 3.63)),
            ((16.20, 6.78), (16.75, 6.38), (17.10, 5.98), (17.31, 5.50), (17.35, 5.00), (17.21, 4.42), (16.90, 3.90), (16.42, 3.36), (15.90, 2.96), (15.20, 2.61), (14.40, 2.38),
             (13.00, 2.20)),
            ((16.50, 6.68), (17.10, 6.22), (17.56, 5.75), (17.90, 5.20), (18.03, 4.60), (18.00, 4.00), (17.82, 3.40), (17.55, 2.80), (17.15, 2.20), (16.8, 1.8)))
    BRICKS = (((15.00, 6.55), (15.32, 6.48), (15.32, 6.40), (15.00, 6.45)), ((14.90, 6.22), (15.36, 6.15), (15.35, 6.05), (14.85, 6.10)),
              ((14.70, 5.85), (15.28, 5.72), (15.20, 5.62), (14.62, 5.70)), ((14.55, 5.62), (14.95, 5.42), (14.86, 5.33), (14.45, 5.50)),
              ((15.54, 6.62), (16.24, 6.42), (16.30, 6.30), (15.56, 6.50)), ((15.58, 6.26), (16.46, 6.02), (16.50, 5.88), (15.58, 6.12)),
              ((15.52, 5.92), (16.50, 5.42), (16.46, 5.24), (15.46, 5.76)), ((15.32, 5.56), (16.16, 4.86), (16.04, 4.68), (15.22, 5.38)),
              ((15.02, 5.22), (15.76, 4.48), (15.50, 4.26), (14.84, 5.08)), ((14.74, 5.04), (15.18, 4.10), (14.72, 3.90), (14.28, 4.92)),
              ((14.10, 4.75), (14.42, 3.82), (13.40, 3.64), (13.75, 4.55)),
              ((16.56, 6.32), (17.05, 6.10), (17.14, 5.92), (16.60, 6.16)), ((16.70, 5.72), (17.28, 5.32), (17.30, 5.10), (16.72, 5.48)),
              ((16.62, 5.14), (17.26, 4.58), (17.16, 4.32), (16.56, 4.92)), ((16.32, 4.64), (17.00, 4.02), (16.78, 3.72), (16.14, 4.42)),
              ((15.86, 4.16), (16.52, 3.46), (16.28, 3.20), (15.54, 3.94)), ((15.26, 3.80), (15.92, 2.98), (15.36, 2.72), (14.76, 3.60)),
              ((14.42, 3.52), (14.72, 2.52), (14.14, 2.36), (13.78, 3.46)), ((13.50, 3.42), (13.58, 2.38), (12.00, 2.00), (12.60, 3.30)),
              ((17.50, 5.18), (17.96, 4.78), (18.02, 4.50), (17.58, 4.88)), ((17.38, 4.38), (18.00, 3.80), (17.92, 3.50), (17.36, 4.04)),
              ((17.10, 3.74), (17.78, 2.98), (17.60, 2.64), (16.88, 3.54)), ((16.52, 3.08), (17.00, 2.10), (16.32, 2.10), (16.10, 2.82)),
              ((15.72, 2.62), (15.95, 2.05), (14.90, 2.05), (15.12, 2.36)))

    def fit(self, points):
        """Stretches a part of the globe to the front edge of the fin, while the rear edge stays."""
        y = np.array([q for _, q in points])
        shift = np.interp(y, *np.array(self.SHIFT).T)
        front, rear = ac.fin_lead(y) + shift, ac.fin_trail(y)
        return [(x - m * np.clip((b - x) / (b - a), 0, 1.3), q) for (x, q), m, a, b in zip(points, shift, front, rear)]

    def draw_body(self, s, left):
        keel = across(self.KEEL)
        s.area("paint", keel + [(17.0, 2.0), (20, 2.0), (20, -2), (-18.35, -2)], self.GREY)
        s.line("paint", keel, 0.055, (58, 61, 66))
        s.fade([(1.62, (62, 122, 202)), (1.10, (40, 88, 182)), (0.52, (28, 58, 156))],
               lambda layer: s.words("UNITED", -12.70, -2.42, 0.53, 1.09, 255, BROAD, spread=1.16, layer=layer))
        s.words("N37267", 8.20, 9.55, 1.40, 0.27, (34, 35, 38), NARROW)
        flag(s, 9.90, 1.41, 0.54, 0.25)

    def draw_fin(self, s, left):
        front = smooth(self.fit(((12.30, 1.9), (12.52, 2.22), (13.00, 2.62), (13.32, 3.02), (13.52, 3.45), (13.62, 3.80), (13.68, 4.15))))
        s.area("paint", [(7, 1.9), (20.5, 1.9), (20.5, 10.2), (7, 10.2)], WHITE)
        s.fade([(9.93, (48, 164, 220)), (8.6, (34, 122, 188)), (7.2, (24, 72, 142)), (5.6, (14, 34, 92))], [(12, 6), (20.5, 4.0), (20.5, 10.2), (12, 10.2)])
        cap = smooth(self.fit(((14.6, 7.55), (15.72, 7.24), (16.30, 7.00), (16.90, 6.62), (17.40, 6.18), (17.80, 5.70), (18.25, 4.98), (18.7, 4.1))))
        s.area("paint", cap + [(18.7, 1.9)] + front + [(11.5, 4.6)], self.SKY)
        s.line("paint", cap, 0.09, (236, 242, 246))
        dark = lambda x: tuple(int(np.interp(x, (13.0, 17.6), pair)) for pair in ((52, 13), (78, 25), (156, 82)))  # noqa: E731
        for brick in self.BRICKS:
            brick = self.fit(brick)
            s.area("paint", brick, dark(np.mean([x for x, _ in brick])))
        for arc in self.ARCS:
            line = smooth(self.fit(arc))
            for a, b in zip(line, line[1:]):
                s.line("paint", [a, b], 0.085, dark(a[0]))
        # the lattice ends where the white of the roof begins
        s.area("paint", [(7, 1.9)] + front + [(7, 4.15)], WHITE)
        bare_edge(s)


class SkyTeam(Livery):
    """Delta's aircraft in the colours of the alliance, after N3758Y."""
    SILVER, BLUE = (208, 211, 215), (26, 38, 84)
    body = cowl = SILVER
    fin = winglet = BLUE
    outline = (232, 233, 235)
    # the three bands of the symbol, as they lie on the rear body: x, y, width
    BANDS = (((2.22, 0.20, 0.0), (2.55, 0.25, 0.18), (2.95, 0.48, 0.34), (3.40, 0.92, 0.44), (3.85, 1.38, 0.46), (4.35, 1.80, 0.40), (4.90, 2.06, 0.28), (5.45, 2.17, 0.14), (6.0, 2.2, 0.0)),
             ((2.50, -0.63, 0.0), (2.90, -0.80, 0.14), (3.45, -0.74, 0.30), (4.00, -0.33, 0.42), (4.55, 0.33, 0.47), (5.13, 0.98, 0.47), (5.75, 1.52, 0.42), (6.40, 1.83, 0.32),
              (7.10, 1.92, 0.17), (7.87, 1.76, 0.0)),
             ((3.08, -1.33, 0.0), (3.60, -1.34, 0.12), (4.40, -1.20, 0.27), (5.07, -0.84, 0.40), (5.73, -0.23, 0.48), (6.27, 0.36, 0.49), (6.85, 0.90, 0.46), (7.47, 1.22, 0.36),
              (8.10, 1.28, 0.27), (8.60, 1.10, 0.27), (8.76, 0.84, 0.30), (8.52, 0.56, 0.32), (8.00, 0.43, 0.30), (7.20, 0.47, 0.23), (6.40, 0.67, 0.18), (5.60, 0.92, 0.14),
              (4.90, 1.12, 0.12), (4.00, 1.32, 0.14), (3.20, 1.38, 0.0)))
    # the whole symbol, as it stands on the fin; there the first band begins in a loop of its own
    SYMBOL = (((17.20, 5.12, 0.05), (16.70, 5.42, 0.06), (16.20, 5.58, 0.08), (15.75, 5.57, 0.10), (15.42, 5.38, 0.12), (15.42, 5.18, 0.13), (15.65, 5.08, 0.14), (15.95, 5.15, 0.15),
               (16.25, 5.38, 0.16), (16.50, 5.65, 0.15), (16.80, 5.90, 0.12), (17.15, 6.00, 0.06), (17.40, 5.93, 0.0)),
              ((15.60, 4.80, 0.0), (15.80, 4.76, 0.06), (16.05, 4.85, 0.12), (16.30, 5.08, 0.16), (16.55, 5.35, 0.17), (16.80, 5.60, 0.16), (17.10, 5.75, 0.12), (17.40, 5.75, 0.06),
               (17.60, 5.68, 0.0)),
              ((15.85, 4.48, 0.0), (16.05, 4.47, 0.06), (16.30, 4.58, 0.12), (16.55, 4.82, 0.16), (16.80, 5.10, 0.17), (17.05, 5.35, 0.16), (17.30, 5.48, 0.12), (17.50, 5.46, 0.10),
               (17.64, 5.36, 0.11), (17.60, 5.24, 0.12), (17.40, 5.18, 0.12), (17.10, 5.22, 0.10), (16.80, 5.35, 0.07)))
    RING = ((17.68, 6.38, 0.0), (18.02, 5.85, 0.09), (18.12, 5.25, 0.13), (17.88, 4.52, 0.14), (17.32, 3.95, 0.13), (16.60, 3.72, 0.11), (16.02, 3.82, 0.07), (15.55, 4.06, 0.0))
    CENTRE = (16.52, 5.32)

    def draw_body(self, s, left):
        for band in self.BANDS:
            ribbon(s, band, self.BLUE)
        s.area("paint", [(10.4, 2.7), (11.5, 2.42), (12.6, 2.27), (14.0, 2.10), (15.7, 1.95), (16.9, 1.98), (17.9, 2.2), (18.3, 2.7)], self.BLUE)
        s.words("SKYTEAM", -13.02, -6.05, 1.30, 0.56, self.BLUE, BROAD, spread=1.30)
        widget(s, -13.0 if left else -9.60, -0.24, 0.80, 0.62)
        s.words("DELTA", -11.90 if left else -13.0, -8.80 if left else -9.90, -0.20, 0.50, self.BLUE, BROAD, spread=1.05)
        s.words("N3758Y", 7.98, 9.72, 1.52, 0.27, (52, 58, 80), BROAD)
        flag(s, 9.90, 1.42, 0.98, 0.38)

    def draw_fin(self, s, left):
        x, y = self.CENTRE
        # a picture with words is not mirrored: on the right side its front half lies behind
        turned = not left
        way = -1 if turned else 1
        for band in (*self.SYMBOL, self.RING):
            ribbon(s, band, WHITE, x, turned)
        for letter, angle in zip("SKYTEAM", (-114, -93, -73, -54, -33, -10, 16)):
            a = np.radians(angle)
            s.letter(letter, x + way * 1.67 * np.sin(a), y + 1.67 * np.cos(a), 0.41, -angle, WHITE, BROAD)
        s.words("3758", 17.60, 18.20, 9.44, 0.20, (225, 227, 230), NARROW)
        bare_edge(s)


class NewMexico(Livery):
    """Southwest's New Mexico One with the sun of the Zia, after N8655D."""
    BLUE, RED, YELLOW, SILVER = Southwest.BLUE, (206, 20, 34), (250, 180, 26), Southwest.SILVER
    body = fin = winglet = cowl = YELLOW
    outline, note = (252, 222, 138), (120, 60, 20)
    SUN = (-8.96, 0.59)
    # the rays: from the ring outward, with their widths
    RAYS = (((-10.3, 1.22), (-13.32, 0.82), 0.31), ((-10.6, 0.72), (-14.30, 0.30), 0.31), ((-10.6, 0.27), (-14.16, -0.20), 0.31), ((-10.0, -0.18), (-13.00, -0.55), 0.31),
            ((-7.9, 1.42), (-4.72, 1.70), 0.31), ((-7.3, 1.00), (-3.55, 1.39), 0.31), ((-7.3, 0.55), (-3.52, 0.94), 0.31), ((-7.6, 0.08), (-4.28, 0.48), 0.31),
            ((-10.35, 1.25), (-11.75, 2.90), 0.38), ((-9.85, 1.40), (-10.90, 2.90), 0.38), ((-9.25, 1.45), (-10.15, 2.90), 0.38), ((-8.40, 1.45), (-9.45, 2.90), 0.42),
            ((-9.80, -0.25), (-10.18, -1.80), 0.42), ((-9.18, -0.35), (-9.36, -1.80), 0.42), ((-8.42, -0.35), (-8.56, -1.80), 0.42), ((-7.70, -0.22), (-7.82, -1.80), 0.42))

    def oval(self, s, wide, high, colour):
        a = np.linspace(0, 2 * np.pi, 120)
        s.area("paint", [(self.SUN[0] + wide * np.cos(q), self.SUN[1] + high * np.sin(q)) for q in a], colour)

    def draw_body(self, s, left):
        for start, end, width in self.RAYS:
            s.line("paint", [start, end], width, self.RED)
            s.dot("paint", *end, width / 2, self.RED)
        self.oval(s, 2.05, 1.17, self.RED)
        self.oval(s, 1.56, 0.83, self.YELLOW)
        s.area("paint", [(8.6, 2.8), (9.8, 2.50), (11.5, 2.36), (14.0, 2.16), (16.0, 2.06), (17.8, 2.10), (18.2, 2.8)], self.BLUE)
        s.words("N8655D", 9.20, 10.85, 1.40, 0.27, self.RED, BROAD)

    def draw_fin(self, s, left):
        first = smooth(((20.0, 10.3), (19.55, 9.70), (18.60, 8.35), (17.50, 7.05), (16.30, 6.05), (15.00, 5.28), (13.90, 4.80), (12.6, 4.35)))
        second = smooth(((19.6, 6.85), (18.85, 6.42), (17.85, 5.85), (16.80, 5.22), (15.50, 4.55), (14.20, 4.05), (13.0, 3.72), (11.5, 3.45)))
        s.area("paint", first + [(11.5, 3.45), (7, 1.9), (20.5, 1.9), (20.5, 10.3)], self.RED)
        s.area("paint", second + [(7, 3.45), (7, 1.9), (20.5, 1.9), (20.5, 6.85)], self.BLUE)
        s.line("paint", first, 0.16, self.SILVER)
        s.line("paint", second, 0.16, self.SILVER)
        s.words("Southwest", 12.25, 17.35, 2.48, 0.68, WHITE, HEAVY)
        flag(s, 10.95, 2.50, 0.80, 0.33)
        bare_edge(s)


LIVERIES = {"delta": Delta(), "southwest": Southwest(), "american": American(), "united": United(), "skyteam": SkyTeam(), "newmexico": NewMexico()}
