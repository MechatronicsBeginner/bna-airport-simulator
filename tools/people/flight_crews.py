"""Plans the crews at the gates with flights, for place_people.py: where everybody waits near the wall, what they do around the aircraft
during which job of data/ops/gate_jobs.tsv, and the ways between.

Who does what stands in data/airport/crew.tsv under `flight` and `from`. A way is searched on a grid around everything that can be there at
that time: walls, the wheels and stairs of the jet bridge, standing vehicles, those that come and go (assets/vehicles/service.json), and
the aircraft itself.
"""
import json
import math
import sys

import numpy as np
import shapely
from scipy import ndimage
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from skimage.graph import MCP_Geometric

sys.path[:0] = [__file__.rsplit("/", 2)[0] + "/ops"]
from sweeps import OUTLINE, Sweeps  # noqa: E402

# the grid: metres behind the nose and to the right, and the size of a cell
BACK, SIDE, CELL = (-9.4, 47.0), (-26.0, 28.0), 0.25
BODY = 0.33         # half the width of somebody who walks, m
TALL = 1.95         # they fit below what is higher, m
CLOSE = 3.0         # how many metres more a metre right beside something counts
SHORT = 7.0         # the longest straight stretch, so that feet stay on the ground where it bends, m
STAY = 2280.0       # the shortest time at the gate, s. The order of all jobs is the same when an aircraft stays longer
COMES, GOES = 25.0, 65.0  # vehicles are at their place so long after they set off, s
HURRY = 45.0        # nobody walks longer than this to their work, s
# what the jet bridge covers on the ground (world/buildings/jet_bridge_view.gd): from and to metres before the cab's middle, left, right:
# its wheels and the stairs. The foot of the stairs, and the column at the round joint
BRIDGE = ((4.4, 2.2, 1.9, 1.9), (10.0, 4.1, 0.0, 2.6))
STAIRS, COLUMN = (9.9, 1.9), 1.7
# where people wait: metres to the right of the aircraft, and what they do there
WAITS = {"loader_front": (7.0, "talk"), "loader_rear": (8.0, "talk"), "lead_rear": (10.5, "folded"), "lead_nose": (-4.0, "phone")}
OTHERWISE = ["stand", "folded", "phone", "hips", "look", "shift"]
APART = 1.0
BY_HAND = ("take", "put")  # work on a machine, which cannot be done a metre further on


def footprint(size, spot, heading):
    turn = math.radians(heading)
    ahead, right = np.array([math.sin(turn), math.cos(turn)]), np.array([math.cos(turn), -math.sin(turn)])
    front, back, wide = size
    return Polygon([spot + ahead * a + right * b for a, b in ((front, -wide), (front, wide), (-back, wide), (-back, -wide))])


def prepared(shapes):
    cover = unary_union(shapes)
    shapely.prepare(cover)
    return cover


class Vehicle:
    """One way of service.json and the time in which its vehicles are on it."""

    def __init__(self, row, step, sizes, time):
        self.there, self.closed, self.time = int(round(row["there"] / step)), row["closed"], time
        self.poses = [np.reshape(unit["poses"], (-1, 5)) for unit in row["units"]]
        self.shapes = [[footprint(sizes[unit["model"]], pose[:2], pose[3]) for pose in poses] for unit, poses in zip(row["units"], self.poses)]

    def at(self, first, last):
        return [shape for row in self.shapes for shape in row[first:last + 1]]

    def during(self, begins, ends):
        """All ground that it can cover between two moments."""
        comes, goes = self.time
        out = []
        if begins < comes or ends > goes + GOES:
            out += self.at(0, 0)
        if begins < comes + COMES and ends > comes:
            out += self.at(0, self.there)
        if begins < goes and ends > comes + COMES:
            out += self.at(self.there, self.there)
        if begins < goes + GOES and ends > goes:
            out += self.at(self.there, len(self.poses[0])) if self.closed else self.at(0, self.there)
        return out


class Gate:
    """What is around one aircraft at its gate, and when."""

    def __init__(self, crews, name, axes):
        self.crews, self.axes, about = crews, axes, crews.gates[name]
        self.vehicles = {row["job"]: Vehicle(row, crews.step, crews.sizes, crews.moments(row["job"])) for row in about["ways"]}
        homes = [Vehicle(row, crews.step, crews.sizes, (0.0, 0.0)) for row in about["homes"]]
        near = Point(axes.at(18, 0)).buffer(60)
        self.always = [shape.intersection(near) for shape in (*crews.standing, *crews.walls, crews.roads) if shape.intersects(near)]
        self.plane = [Polygon([axes.at(b, s) for b, s in points]) for points, clear in OUTLINE if clear < TALL]
        self.foot, self.docked = self.under_bridge(crews.bridges[name], 0.0)
        self.swings = [shape for share in np.linspace(0, 1, 7) for shape in self.under_bridge(crews.bridges[name], share)[1]]
        anything = [shape for way in (*self.vehicles.values(), *homes) for shape in way.at(0, len(way.poses[0]))]
        self.unsafe = prepared(self.always + self.swings + anything)
        self.taken = []
        backs, sides = np.arange(*BACK, CELL), np.arange(*SIDE, CELL)
        self.spots = axes.spot - axes.ahead * backs[:, None, None] + axes.right * sides[None, :, None]

    @staticmethod
    def under_bridge(row, share):
        """The foot of its stairs and what it covers on the ground, at the door (0) or on the way to where it waits (1)."""
        hub, cab, rest = (np.array([float(row[f"{part}_east"]), float(row[f"{part}_north"])]) for part in ("hub", "cab", "rest"))
        a, b = cab - hub, rest - hub
        turn = np.angle(complex(*b) / complex(*a)) * share + np.angle(complex(*a))
        far = np.hypot(*a) + (np.hypot(*b) - np.hypot(*a)) * share
        way = np.array([math.cos(turn), math.sin(turn)])
        side, out = np.array([way[1], -way[0]]), [Point(hub).buffer(COLUMN)]
        for first, last, left, right in BRIDGE:
            out.append(Polygon([hub + way * (far - s) + side * x for s, x in ((first, -left), (last, -left), (last, right), (first, right))]))
        return hub + way * (far - STAIRS[0]) + side * STAIRS[1], out

    def there(self, begins, ends):
        """Everything that can be in the way between two moments, in seconds after docking."""
        docks, leaves = self.crews.moments("bridge")
        shapes = self.always + self.plane + [shape for vehicle in self.vehicles.values() for shape in vehicle.during(begins, ends)]
        return shapes + (self.docked if begins > docks + 50 and ends < leaves else self.swings)

    def cells(self, spots):
        back, side = self.axes.seen_all(np.atleast_2d(spots))
        rows, columns = np.round((back - BACK[0]) / CELL).astype(int), np.round((side - SIDE[0]) / CELL).astype(int)
        return np.clip(rows, 0, self.spots.shape[0] - 1), np.clip(columns, 0, self.spots.shape[1] - 1)

    def costs(self, shapes):
        """What a metre costs for somebody who walks between these shapes. Less than 0 where nobody can."""
        cover = prepared([unary_union(shapes).buffer(BODY)])
        blocked = shapely.contains_xy(cover, self.spots[..., 0], self.spots[..., 1])
        room = ndimage.distance_transform_edt(~blocked) * CELL
        return np.where(blocked, -1.0, 1.0 + CLOSE * np.clip(1.0 - room / 0.8, 0.0, 1.0))

    def way(self, costs, a, b):
        """From one place to another around everything, with as few corners as possible. None if there is no way."""
        costs = costs.copy()
        (start_row, stop_row), (start_column, stop_column) = self.cells([a, b])
        for row, column in ((start_row, start_column), (stop_row, stop_column)):
            # the first and the last step may be close to something: a cart, or the wall
            part = costs[max(row - 1, 0):row + 2, max(column - 1, 0):column + 2]
            part[part < 0] = 1.0 + CLOSE
        search = MCP_Geometric(costs)
        reached, _ = search.find_costs([(start_row, start_column)], [(stop_row, stop_column)])
        if not np.isfinite(reached[stop_row, stop_column]):
            return None
        cells = np.array(search.traceback((stop_row, stop_column)))
        points = np.vstack([[a], self.spots[tuple(cells[1:-1].T)], [b]])
        cost = reached[tuple(cells.T)] * CELL
        # leave out every corner that the straight line does not need, unless it would lead much closer to something
        kept, at = [0], 0
        while at < len(points) - 1:
            for ahead in range(len(points) - 1, at, -1):
                away = np.hypot(*(points[ahead] - points[at]))
                on = costs[self.cells(np.linspace(points[at], points[ahead], max(int(away / 0.1), 2)))]
                if ahead == at + 1 or on.min() > 0 and on.mean() * away < (cost[ahead] - cost[at]) * 1.08 + 0.4:
                    kept.append(ahead)
                    at = ahead
                    break
        return points[kept]

    def rest(self, side):
        """A free place near the wall, as close as possible to `side`."""
        found = [(abs(aside - side) + abs(back + 7.6) * 1.5, back, aside) for back in np.arange(-8.4, -3.5, 0.6) for aside in np.arange(-17.0, 19.0, 0.5)]
        for _, back, aside in sorted(found):
            spot = self.axes.at(back, aside)
            shape = Point(spot).buffer(0.5)
            if all(np.hypot(*(spot - other)) > APART - 0.01 for other in self.taken) and not self.unsafe.intersects(shape) and not self.crews.sweeps.hits(shape):
                self.taken.append(spot)
                return spot
        return None


class Crews:
    def __init__(self, repository, table, ground, axes, standing, roads):
        """`axes` is the class of place_people.py, `standing` what stands on the ramp, `roads` the ground that moving vehicles sweep."""
        service = json.load(open(f"{repository}/assets/vehicles/service.json"))
        self.gates, self.step, self.ground, self.Axes, self.standing, self.roads = service["gates"], service["step"], ground, axes, standing, roads
        self.sizes = {row["model"]: (float(row["front"]), float(row["back"]), max(float(row["left"]), float(row["right"]))) for row in table("assets/kit/sizes.tsv")}
        self.times = {row["job"]: (float(row["begins"]), float(row["ends"])) for row in table("data/ops/gate_jobs.tsv")}
        self.bridges = {row["gate"]: row for row in table("assets/buildings/bridges.tsv")}
        walls = json.load(open(f"{repository}/data/airport/buildings.json"))["items"]
        self.walls = [Polygon(np.reshape(one["points"], (-1, 2))).buffer(0.3) for one in walls]
        self.sweeps, self.steps = Sweeps(repository), {}
        for row in table("data/airport/crew.tsv"):
            if row["state"] in ("flight", "from"):
                self.steps.setdefault(row["who"], []).append(row)

    def moments(self, job):
        """When a job begins and ends if the aircraft stays as short as it can, in seconds after docking."""
        begins, ends = self.times[job]
        return begins if begins >= 0 else STAY + begins, ends if ends > 0 else STAY + ends

    def plan(self, name, axes, chance):
        """Everybody at one gate: {who: [(job, part, steps)]}, where part is rest, in, round or out, and a step is a place, height, heading,
        move, seconds and the walk to the next place."""
        gate, out = Gate(self, name, axes), {}
        here = {"-", *gate.vehicles}
        for who, rows in self.steps.items():
            if not any(row["needs"] in here for row in rows) or chance.random() > float(rows[0]["chance"]):
                continue
            hidden = next((row for row in rows if row["state"] == "from"), None)
            if hidden and hidden["needs"] not in here:
                continue
            rest = self.place(gate, hidden)[0] if hidden else gate.rest(WAITS[who][0])
            if rest is None:
                print("  no place to wait at", name, "for", who)
                continue
            jobs, parts = {}, []
            for row in rows:
                if row["state"] == "flight" and row["needs"] in here:
                    jobs.setdefault(row["job"], []).append(row)
            for job, steps in jobs.items():
                hands = {row["move"] for row in rows if row["job"] == job} & set(BY_HAND)
                if not hands <= {row["move"] for row in steps}:
                    continue  # the loader or its carts have no room at this gate
                shift = self.shift(gate, rest, steps, job, chance)
                if shift is None:
                    print("  no way at", name, "for", who, "to", job)
                else:
                    parts += [(job, part, steps_) for part, steps_ in shift]
            if parts:
                heading = axes.heading + 180 + chance.uniform(-50, 50)
                out[who] = [("-", "rest", [(rest, self.ground(rest) + (float(hidden["up"]) if hidden else 0.0), heading, "-" if hidden else WAITS[who][1], 0, "-")])] + parts
        self.let_talk([out[who][0][2] for who in ("loader_front", "loader_rear") if who in out])
        return out

    @staticmethod
    def let_talk(pair):
        """Two who talk look at each other. If they found no room side by side, they do something else."""
        together = len(pair) == 2 and np.hypot(*(pair[0][0][0] - pair[1][0][0])) < 1.6
        for number, rest in enumerate(pair):
            spot, height, heading, *_ = rest[0]
            if together:
                rest[0] = (spot, height, math.degrees(math.atan2(*(pair[1 - number][0][0] - spot))), "talk", 0, "-")
            else:
                rest[0] = (spot, height, heading, OTHERWISE[(number * 3 + int(abs(spot[0]))) % len(OTHERWISE)], 0, "-")

    def place(self, gate, row, off=0.0):
        """Where a step is: east and north, height, heading."""
        own = gate.axes
        if row["on"] == "stairs":
            own = self.Axes(gate.foot, gate.axes.heading)
        elif row["on"] != "-":
            vehicle = gate.vehicles["rear_train" if row["on"] == "rear_cart" else row["on"]]
            pose = vehicle.poses[1 if row["on"] == "rear_cart" else 0][vehicle.there]
            own = self.Axes(pose[:2], pose[3])
        spot = own.at(float(row["back"]), float(row["side"])) + off
        return spot, self.ground(spot) + float(row["up"]), own.heading + float(row["turn"])

    def shift(self, gate, rest, rows, job, chance):
        """The way to a job, the round there and the way back."""
        begins, ends = self.moments(job)
        off = chance.uniform(-1, 1, 2) * float(rows[0]["spread"])
        steps = [(*self.place(gate, row, off), row["move"], float(row["for"]), row["by"]) for row in rows]
        up = float(rows[0]["up"])
        if up > 0.5:
            # on the platform of the catering truck nothing is in the way
            return [("in", self.on_foot([rest, steps[0][0]], up)), ("round", steps), ("out", self.on_foot([steps[0][0], rest], up))]
        steps = self.around(gate, steps, gate.there(begins + HURRY, ends - HURRY))
        if steps is None:
            return None
        comes = gate.way(gate.costs(gate.there(begins, begins + HURRY)), rest, steps[0][0])
        goes = gate.way(gate.costs(gate.there(ends - HURRY, ends + HURRY)), steps[0][0], rest)
        if comes is None or goes is None:
            return None
        return [("in", self.on_foot(comes)), ("round", steps), ("out", self.on_foot(goes))]

    def around(self, gate, steps, shapes):
        """A round whose places are free and whose ways lead around everything. None if there is no such round."""
        cover, costs = prepared(shapes), None
        if not any(step[3] in BY_HAND for step in steps):
            kept = []
            for spot, height, *others in steps:
                for away in sorted(((a, b) for a in np.arange(-2.1, 2.2, 0.3) for b in np.arange(-2.1, 2.2, 0.3)), key=lambda one: np.hypot(*one)):
                    moved = spot + np.array(away)
                    if not cover.intersects(Point(moved).buffer(BODY)):
                        kept.append((moved, self.ground(moved), *others))
                        break
            steps = kept
        if not steps:
            return None
        out = []
        for step, after in zip(steps, steps[1:] + steps[:1]):
            out.append(step)
            if len(steps) > 1 and cover.intersects(LineString([step[0], after[0]]).buffer(0.16)):
                costs = gate.costs(shapes) if costs is None else costs
                way = gate.way(costs, step[0], after[0])
                if way is None:
                    return None
                out += [(spot, self.ground(spot), 0.0, "-", 0, step[5]) for spot in way[1:-1]]
        return out

    def on_foot(self, points, up=0.0):
        """A way as places that somebody passes one after the other."""
        out = []
        for a, b in zip(points, points[1:]):
            count = max(int(math.ceil(np.hypot(*(b - a)) / SHORT)), 1)
            out += [a + (b - a) * k / count for k in range(count)]
        return [(spot, self.ground(spot) + up, 0.0, "-", 0, "walk") for spot in out + [points[-1]]]
