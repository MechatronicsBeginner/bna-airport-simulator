"""The raised road at the satellite's bus stop: where it runs and how high it lies. Shared by the tools that build it and that drive on it.

`s` runs along the wall at the stop to the south-east, `y` out of that wall to the south-west, both from the satellite's corner.
Reads data/airport/bus_stations.tsv and bus_ramp.tsv.
"""
import numpy as np


def _table(path):
    lines = [line.rstrip("\n").split("\t") for line in open(path) if line.strip() and not line.startswith("#")]
    names = [column.split(" [")[0] for column in lines[0]]
    return [dict(zip(names, line)) for line in lines[1:]]


class BusLane:
    def __init__(self, repository):
        row = next(row for row in _table(f"{repository}/data/airport/bus_stations.tsv") if row["place"] == "satellite")
        turn = np.radians(float(row["heading"]))
        self.corner = np.array([float(row["east"]), float(row["north"])])
        self.out = np.array([np.sin(turn), np.cos(turn)])
        self.along = np.array([-np.cos(turn), np.sin(turn)])
        self.floor = float(row["height"])  # of the platform, and of the lounge behind the wall
        rows = _table(f"{repository}/data/airport/bus_ramp.tsv")
        self.s, self.up, self.rounding = (np.array([float(row[name]) for row in rows]) for name in ("along", "height", "rounding"))
        self.edges = float(rows[0]["inner edge"]), float(rows[0]["outer edge"])

    def at(self, s, y):
        """East and north of a spot in the building's axes."""
        s, y = np.broadcast_arrays(np.asarray(s, float), np.asarray(y, float))
        return self.corner + s[..., None] * self.along + y[..., None] * self.out

    def own(self, east, north):
        """The way back: s and y of a place."""
        d = np.stack([np.asarray(east, float), np.asarray(north, float)], -1) - self.corner
        return d @ self.along, d @ self.out

    def height(self, s):
        """Height of the road. Its slopes meet in rounded crests, and go on in a straight line beyond its feet."""
        s = np.asarray(s, float)
        slopes = np.diff(self.up) / np.diff(self.s)
        out = self.up[0] + (s - self.s[0]) * slopes[0]
        for place, before, after, ease in zip(self.s[1:-1], slopes[:-1], slopes[1:], self.rounding[1:-1]):
            x = s - place
            out = out + (after - before) * np.where(x < -ease, 0.0, np.where(x > ease, x, (x + ease) ** 2 / (4 * ease)))
        return out

    def is_on(self, east, north):
        """Which places lie on the raised road, between its feet and its walls."""
        s, y = self.own(east, north)
        return (s > self.s[0]) & (s < self.s[-1]) & (y > self.edges[0]) & (y < self.edges[1])
