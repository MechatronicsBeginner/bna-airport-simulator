"""The limestone walls of the cut that takes Murfreesboro Pike down to the eastern mouth of its tunnel, and the power line beside it.

Where the walls stand, how high they are and the benches behind their edge are measured in the laser scan of 2022 (tools/ground/pike_rocks.tsv).
Beds, joints and fallen blocks are made up after a street picture of November 2025, and so is the power line, of which it shows one pole.
"""
import numpy as np
from big import Big, unit
from build_tunnel import Cliffs
from pike_mouth import ACROSS, spot
from scipy.spatial import ConvexHull

CLIFFS = Cliffs()
LEAN = 0.07  # how far a wall leans back, for each metre of height
COLUMN = 0.8  # metres between the corners along a bed
LOW, HIGH, SEAM = np.array([0.455, 0.45, 0.415]), np.array([0.565, 0.525, 0.45]), np.array([0.39, 0.36, 0.315])
TURF = (0.56, 0.52, 0.38)
WOOD, CABLE = (0.36, 0.31, 0.26), (0.07, 0.07, 0.07)


def _wave(rng, count, s, length):
    """A smooth random line of about 1 up and down, one for each bed."""
    phase, pace = rng.uniform(0, 6.28, (count, 3)), rng.uniform(0.6, 1.6, (count, 3)) / length
    return lambda k: np.sin(s[k][:, None] * pace[k] + phase[k]).mean(1) * 1.4


class Bed:
    """One layer of the rock: blocks with joints between them, some of which fell out long ago."""

    def __init__(self, rng, low, high, first, last, soft):
        self.low, self.high, self.soft = low, high, soft
        tall = high - low
        joints = first + np.cumsum(np.clip(rng.lognormal(np.log(1.1 + 1.6 * tall), 0.6, 600), 0.4, 9.0))
        self.joints = joints[joints < last]
        self.out = rng.normal(0, 0.045, len(self.joints) + 1) - (0.14 if soft else 0.0) + rng.normal(0, 0.05)
        gone = rng.random(len(self.out)) < 0.07
        self.out[gone] -= rng.uniform(0.2, 0.55, gone.sum())
        self.tint = rng.uniform(0.86, 1.12, len(self.out))[:, None] * (1 + rng.normal(0, 0.012, (len(self.out), 3)))
        self.phase, self.pace = rng.uniform(0, 6.28, 3), rng.uniform(0.5, 1.7, 3)

    def columns(self, first, last):
        return np.unique(np.concatenate([np.arange(first, last + 0.01, COLUMN), self.joints - 0.03, self.joints + 0.03]))

    def reach(self, s):
        """How far the bed stands out of the wall."""
        return self.out[np.searchsorted(self.joints, s)] + 0.05 * np.sin(s[:, None] * self.pace + self.phase).sum(1) / 1.7

    def colour(self, s, share):
        base = SEAM if self.soft else LOW + (HIGH - LOW) * share[:, None]
        return np.clip(base * self.tint[np.searchsorted(self.joints, s)], 0, 1)


def wall(m, side, rng):
    first, last = 310.0, CLIFFS.last(side)
    dip = lambda s: 0.012 * (s - 400) + 0.10 * np.sin(s / 23 + side)  # noqa: E731
    foot = lambda s: CLIFFS.at(side, "foot", s) - 0.6  # noqa: E731
    edge = lambda s: CLIFFS.at(side, "edge", s)  # noqa: E731
    every = np.arange(first, last, 1.0)
    level, top = (foot(every) - dip(every)).min(), (edge(every) - dip(every)).max()
    beds = []
    while level < top:
        soft = rng.random() < 0.28
        tall = rng.uniform(0.10, 0.22) if soft else np.clip(rng.lognormal(np.log(0.62), 0.5), 0.25, 1.7)
        beds.append(Bed(rng, level, level + tall, first, last, soft))
        level += tall

    def place(bed, s, share, worn=0.0):
        """A spot on the face of a bed: its height, and how far it lies from the middle of the road."""
        low, high = foot(s), edge(s)
        z = np.clip(bed.low + (bed.high - bed.low) * share + dip(s), low, high)
        away = CLIFFS.at(side, "edge_away", s) - 0.10 - LEAN * (high - z) - bed.reach(s) + worn
        return np.column_stack([spot(s, side * away), z]), (z - low) / np.maximum(high - low, 0.1)

    towards = -side * ACROSS
    for k, bed in enumerate(beds):
        s = bed.columns(first, last)
        s = s[(bed.high + dip(s) > foot(s)) & (bed.low + dip(s) < edge(s))]
        if len(s) < 2:
            continue
        seam = 0.05 * min(1.0, (bed.high - bed.low) / 0.5)
        shares = ((0.0, seam), (1.0, seam)) if bed.soft else ((0.0, seam), (0.09, 0.0), (0.5, -0.02), (0.92, 0.0), (1.0, seam))
        rows = [place(bed, s, *row) for row in shares]
        points = np.array([p for p, _ in rows])
        uv = np.stack([np.broadcast_to(s, points.shape[:2]), points[..., 2]], -1)
        colour = np.array([bed.colour(s, share) for _, share in rows])
        sheet(m, points, uv, colour, towards)
        if k + 1 < len(beds):
            above = beds[k + 1]
            seam = 0.05 * min(1.0, (above.high - above.low) / 0.5)
            ledge = np.array([rows[-1][0], place(above, s, 0.0, seam)[0]])
            sheet(m, ledge, np.stack([np.broadcast_to(s, ledge.shape[:2]), ledge[..., 2] + np.array([[0.0], [0.4]])], -1), colour[-1:].repeat(2, 0) * 0.92, None)
    benches(m, side, first, last, rng)


def sheet(m, points, uv, colour, towards):
    """A grid of rock with a colour for each corner. Pieces without height are left out; without `towards` it lies flat and shows both its sides."""
    rows, columns = points.shape[:2]
    normals = unit(np.cross(np.gradient(points, axis=1), np.gradient(points, axis=0)) + 1e-9)
    wanted = np.array([0, 0, 1.0]) if towards is None else np.array([*towards, 0.0])
    normals[(normals @ wanted) < 0] *= -1
    index = np.arange(rows * columns).reshape(rows, columns)
    a, b, c, d = index[:-1, :-1].ravel(), index[:-1, 1:].ravel(), index[1:, 1:].ravel(), index[1:, :-1].ravel()
    faces = np.concatenate([np.stack((a, b, c), 1), np.stack((a, c, d), 1)])
    flat = points.reshape(-1, 3)
    size = np.linalg.norm(np.cross(flat[faces[:, 1]] - flat[faces[:, 0]], flat[faces[:, 2]] - flat[faces[:, 0]]), axis=1)
    faces = faces[size > 1e-4]
    m.add(flat, normals.reshape(-1, 3), uv.reshape(-1, 2), faces, "rock", colour.reshape(-1, 3), fine=50.0)
    if towards is None:
        m.add(flat, -normals.reshape(-1, 3), uv.reshape(-1, 2), faces, "rock", colour.reshape(-1, 3), fine=50.0)


def benches(m, side, first, last, rng):
    """The ground behind the edge: turf where it is level, rock where it climbs to the next bench."""
    s = np.arange(first, last + 0.01, 1.2)
    away = np.array([-0.35, 0.0, *CLIFFS.BEHIND])
    points = []
    for k, step in enumerate(away):
        z = CLIFFS.at(side, "edge", s) - 0.02 if k < 2 else CLIFFS.at(side, k - 2, s) + rng.normal(0, 0.035, len(s))
        if k == len(away) - 1:
            z = z - 0.35  # goes under the turf of the height map
        points.append(np.column_stack([spot(s, side * (CLIFFS.at(side, "edge_away", s) + step)), z]))
    points = np.array(points)
    uv = np.stack(np.meshgrid(s, away), -1)
    normals = unit(np.cross(np.gradient(points, axis=1), np.gradient(points, axis=0)))
    normals[normals[..., 2] < 0] *= -1
    rows, columns = points.shape[:2]
    index = np.arange(rows * columns).reshape(rows, columns)
    a, b, c, d = index[:-1, :-1].ravel(), index[:-1, 1:].ravel(), index[1:, 1:].ravel(), index[1:, :-1].ravel()
    faces = np.concatenate([np.stack((a, b, c), 1), np.stack((a, c, d), 1)])
    flat = points.reshape(-1, 3)
    up = unit(np.cross(flat[faces[:, 1]] - flat[faces[:, 0]], flat[faces[:, 2]] - flat[faces[:, 0]]))[:, 2]
    steep = np.abs(up) < 0.62
    m.add(flat, normals.reshape(-1, 3), uv.reshape(-1, 2), faces[~steep], "soil", TURF, fine=50.0, material="turf")
    upright = np.stack([uv[..., 0], points[..., 2]], -1)
    m.add(flat, normals.reshape(-1, 3), upright.reshape(-1, 2), faces[steep], "rock", HIGH, fine=50.0)


def fallen(m, side, rng):
    """Blocks that came down and lie at the foot."""
    for s in rng.uniform(334, CLIFFS.last(side) - 30, 70):
        size = np.clip(rng.lognormal(np.log(0.22), 0.55), 0.10, 0.75)
        away = CLIFFS.at(side, "edge_away", s) - 1.0 - abs(rng.normal(0, 0.8))
        spread = unit(rng.normal(0, 1, (12, 3))) * np.array([1.0, 0.7, 0.45]) * size
        turn = rng.uniform(0, 6.28)
        spread[:, :2] = spread[:, :2] @ np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
        corners = spread + np.array([*spot(s, side * away), float(CLIFFS.at(side, "foot", s)) + 0.12 * size])
        hull = ConvexHull(corners)
        points = corners[hull.simplices]
        normals = hull.equations[:, :3]
        m.add(points.reshape(-1, 3), np.repeat(normals, 3, 0), points[..., [0, 2]].reshape(-1, 2) + points[..., [1]].reshape(-1, 1), np.arange(points.shape[0] * 3).reshape(-1, 3),
              "rock", LOW * rng.uniform(0.95, 1.25), fine=50.0)


def power_line(m):
    """Wooden poles with a cross arm. The first stands beside the road, the others above the northern wall."""
    poles = [((333.0, -17.4), -13.75, 11.6), ((392.0, -37.0), -1.9, 10.5), ((452.0, -38.0), -2.8, 10.5)]
    ends = []
    for (s, t), ground, tall in poles:
        middle = spot(s, t)
        m.turned(middle, [(0.18, ground - 0.5), (0.115, ground + tall), (0.0, ground + tall + 0.02)], "paint", WOOD, 10)
        across = unit(np.array([0.35, 1.0]))
        line = []
        for drop, reach in ((0.35, 1.15),):
            height = ground + tall - drop
            m.block(middle, across, 2 * reach + 0.2, 0.11, height - 0.06, height + 0.06, "paint", WOOD)
            for away in (-reach, 0.45, reach):
                foot = height + 0.06
                m.turned(middle + across * away, [(0.03, foot), (0.055, foot + 0.08), (0.05, foot + 0.16), (0.0, foot + 0.18)], "paint", (0.60, 0.62, 0.62), 6)
                line.append(np.array([*(middle + across * away), foot + 0.18]))
        line.append(np.array([*(middle + across * 0.2), ground + tall - 3.6]))
        ends.append(line)
    for one, two in zip(ends, ends[1:]):
        for k, (a, b) in enumerate(zip(one, two)):
            share = np.linspace(0, 1, 15)
            way = a + (b - a) * share[:, None]
            way[:, 2] -= 4 * (1.5 if k < 3 else 1.1) * share * (1 - share)
            thick = 0.018 if k < 3 else 0.03
            for p, q in zip(way, way[1:]):
                m.bar(tuple(p), tuple(q), thick, "paint", CABLE, 4, caps=False)


def models():
    m = Big("pike_rocks")
    rng = np.random.default_rng(41)
    for side in (-1, 1):
        wall(m, side, rng)
        fallen(m, side, rng)
    power_line(m)
    return [m]
