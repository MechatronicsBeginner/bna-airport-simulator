"""How a jet bridge drives from where it waits to the door of an aircraft, and what it covers on the way, for all tools that place things at gates.

world/buildings/bridge_way.gd drives the bridges of the game along the same curve: the cab looks at the aircraft all the time, moves over
beside the door and comes in straight at the end, so that the hood never sweeps along the body. A place is (east, north) in metres. `share` is
how much of the way back from the door is gone: 0 where the bridge waits, 1 at the aircraft.
"""
import math

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

REPOSITORY = __file__.rsplit("/", 3)[0]
STRAIGHT = 1.5  # the last metres to the door
# the finished parts (tools/workshop/models/jet_bridge.py): from the middle on which the cab turns to its bumper, with the finger's width that
# stays free, and how far to the right the middle of the hood stands. The cab's floor lies this much below the aircraft's sill
BUMPER, HOOD_RIGHT, STEP = 2.60, 0.18, 0.12
# from the cab's middle back along the tunnel to the driven wheels, and to the round joint's middle at least
WHEELS = 3.3
# length of one tunnel, then the shortest and the longest way from the round joint to the cab's middle that three of them can reach
SETS = ((7.6, 12.3, 20.4), (13.0, 17.7, 36.6))
# the view (world/buildings/jet_bridge_view.gd): the round joint ends and the outer tunnel ends so far from the middles of joint and cab, a walkway
# has a column every so many metres, the feet of columns are twice FOOT wide, and somebody steps from the stairs so far behind the cab and to its right
ROTUNDA, TUNNEL_END, POST_EVERY, FOOT, STAIR_FOOT = 1.9, 1.6, 8.0, 1.55, (9.9, 1.9)
# metres that parts reach below the walking height: walkway, tunnels with their cables, the cab, and the air unit under the outer tunnel, which hangs
# between so many metres from that tunnel's inner end. Its outlet from there: ahead, aside, up
WALK_LOW, TUNNEL_LOW, CAB_LOW, UNIT_LOW, UNIT, OUTLET = 0.35, 1.0, 0.75, 1.95, (2.0, 5.4), (3.75, 0.72, -1.70)


def unit(v):
    return v / np.linalg.norm(v)


def right_of(way):
    return np.array([way[1], -way[0]])


def table(path):
    rows = [line.rstrip("\n").split("\t") for line in open(f"{REPOSITORY}/{path}") if line.strip() and not line.startswith("#")]
    names = [name.split(" ")[0] for name in rows[0]]
    return [dict(zip(names, row)) for row in rows[1:]]


def docked(wheel, heading, aircraft="b738"):
    """Where the cab's middle stands at the door of an aircraft whose nose wheel stands at `wheel`, the way the cab looks, and the height of
    its floor above the ground at the nose wheel. The heading is in radians."""
    door = {name: float(value) for name, value in table(f"data/aircraft_doors/{aircraft}.tsv")[0].items() if name != "door"}
    ahead = np.array([math.sin(heading), math.cos(heading)])
    left, turn = -right_of(ahead), math.radians(door["turn"])
    look = -left * math.cos(turn) - ahead * math.sin(turn)
    touch = wheel - ahead * door["hood_back"] + left * door["hood_aside"]
    return touch - look * BUMPER - right_of(look) * HOOD_RIGHT, look, door["sill"] - STEP


def cab_at(rest, door, look, share):
    """The middle of the cab. All of them are places, `look` is the way the cab looks at the door."""
    far, aside = float((door - rest) @ look), float((rest - door) @ right_of(look))
    left = far * (1.0 - share)
    t = np.clip((left - STRAIGHT) / max(far - STRAIGHT, 1e-6), 0.0, 1.0)
    return door - look * left + right_of(look) * aside * t * t * (3.0 - 2.0 * t)


def _box(origin, way, a, b, left, right):
    """From a to b metres along a way, and so far to its left and right."""
    side = right_of(way)
    return Polygon([origin + way * s + side * x for s, x in ((a, -left), (b, -left), (b, right), (a, right))])


def tunnels(hub, cab):
    """The tunnels with the cables at their sides, without the round joint."""
    way = unit(cab - hub)
    return _box(hub, way, 1.9, float(np.linalg.norm(cab - hub)), 1.45, 1.45)


def wheels(hub, cab):
    """The driven wheels and the hoop around them, however they are turned."""
    way = unit(cab - hub)
    return _box(cab, way, -WHEELS - 1.6, -WHEELS + 1.6, 1.9, 1.9)


def stairs(hub, cab):
    """The platform and the flight that leans from it to the ground."""
    way = unit(cab - hub)
    return _box(cab, way, -10.6, -4.0, 0.0, 2.45)


def cabin(cab, look, hood=0.0):
    """The cab, and its hood where that reaches `hood` metres past the bumper."""
    shapes = [Point(cab).buffer(1.86), _box(cab, look, 0.0, 2.46, 1.80, 1.80)]
    if hood > 0.0:
        shapes.append(_box(cab, look, 2.3, BUMPER + hood, 1.30, 1.66))
    return unary_union(shapes)


def walkway(wall, hub):
    """The fixed piece, without the half metre that is part of the wall."""
    way, far = unit(hub - wall), float(np.linalg.norm(hub - wall))
    return unary_union([Point(hub).buffer(2.16), _box(wall, way, min(0.5, far * 0.5), far, 1.25, 1.25)])


def cover(hub, cab, look):
    """Everything of it that moves, seen from above."""
    return unary_union([tunnels(hub, cab), wheels(hub, cab), stairs(hub, cab), cabin(cab, look)])


class Bridge:
    """One line of assets/buildings/bridges.tsv."""

    def __init__(self, row):
        self.gate = row["gate"]
        spot = lambda name: np.array([float(row[f"{name}_east"]), float(row[f"{name}_north"])])  # noqa: E731
        self.wall, self.hub, self.door, self.rest = spot("wall"), spot("hub"), spot("cab"), spot("rest")
        turn = math.radians(float(row["cab_heading"]))
        self.look = np.array([math.sin(turn), math.cos(turn)])
        self.docks, self.tunnel = row["docked"] == "1", float(row["tunnel"])
        self.floors = {name: float(row[f"{name}_floor"]) for name in ("wall", "hub", "cab", "rest")}
        self.grounds = {name: float(row[f"{name}_ground"]) for name in ("hub", "cab", "rest")}
        self.moves = self.docks and float(np.linalg.norm(self.door - self.rest)) > 0.01

    def cab(self, share):
        """Where its cab is. One that never moves is always at its place."""
        return cab_at(self.rest, self.door, self.look, share) if self.moves else self.door

    def shares(self, count):
        """Shares that show its whole way."""
        return np.linspace(0.0, 1.0, count) if self.moves else (1.0,)

    def columns(self):
        """The feet of the column below the round joint and of those below a long walkway."""
        way = unit(self.wall - self.hub)
        inner = self.hub + way * ROTUNDA
        count = int(np.linalg.norm(self.wall - inner) // POST_EVERY)
        return [_box(spot, way, -FOOT, FOOT, FOOT, FOOT) for spot in [self.hub, *(self.wall + (inner - self.wall) * (k + 1) / (count + 1) for k in range(count))]]

    def on_ground(self, share):
        """Everything of it that stands on the ground: columns, driven wheels and stairs."""
        return [*self.columns(), wheels(self.hub, self.cab(share)), stairs(self.hub, self.cab(share))]

    def foot(self, share):
        """Where somebody steps from its stairs."""
        cab = self.cab(share)
        way = unit(cab - self.hub)
        return cab - way * STAIR_FOOT[0] + right_of(way) * STAIR_FOOT[1]

    def below(self, shares):
        """What it leaves free below itself at these shares of its way: pairs of metres above the ground and the shape seen from above."""
        near = self.floors["hub"] - self.grounds["hub"]
        far = min(self.floors[end] - self.grounds[end] for end in ("cab", "rest"))
        out = [(near - WALK_LOW, walkway(self.wall, self.hub))] + [(0.0, foot) for foot in self.columns()]
        for share in shares:
            cab = self.cab(share)
            way, long = unit(cab - self.hub), float(np.linalg.norm(cab - self.hub))
            middle, hangs = (near + far) / 2, long - TUNNEL_END - self.tunnel
            out += [(min(near, middle) - TUNNEL_LOW, _box(self.hub, way, ROTUNDA, long / 2, 1.45, 1.45)),
                    (min(far, middle) - TUNNEL_LOW, _box(self.hub, way, long / 2, long, 1.45, 1.45)),
                    (min(near, far) - UNIT_LOW, _box(self.hub, way, hangs + UNIT[0], hangs + UNIT[1], 1.05, 1.05)),
                    (0.0, wheels(self.hub, cab)), (0.0, stairs(self.hub, cab)), (far - CAB_LOW, cabin(cab, self.look, 0.5))]
        return out

    def air_outlet(self, ahead):
        """At the aircraft's door: where the air unit's hose begins, as east, north and height, and the way to the side it leaves on, which is the
        one that looks towards the tail of an aircraft whose nose points `ahead`."""
        flat = unit(self.door - self.hub)
        start = np.append(self.hub + flat * ROTUNDA, self.floors["hub"])
        stop = np.append(self.door - flat * TUNNEL_END, self.floors["cab"])
        side = right_of(flat)
        side = -side if side @ ahead > 0 else side
        return stop - unit(stop - start) * (self.tunnel - OUTLET[0]) + np.append(side * OUTLET[1], OUTLET[2]), side


def bridges():
    return [Bridge(row) for row in table("assets/buildings/bridges.tsv")]
