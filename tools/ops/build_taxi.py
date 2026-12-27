"""Builds the network that aircraft taxi on, and checks it.

python -I tools/ops/build_taxi.py     run from the repository
Reads the taxiway lines of taxiways.json, taxi_lanes.tsv, the runways, stands.tsv and taxi_queues.tsv.
Writes data/airport/taxi.json. All lines are the way of the nose wheel, in metres east and north:
  nodes    places where ways begin, end or meet
  ways     lines between two nodes: [from, to, kind, name, points]. The kinds are taxi, runway (its middle line) and stand (from a taxilane to
           where the nose wheel stops)
  blocks   every way cut into pieces of at most BLOCK metres: [way, begin, end]
  near     for each block the others on which no second aircraft may move at the same time. Blocks that follow each other are not among them,
           so aircraft may stand in a row
  stands   for each gate its `node`, the `heading` of a parked aircraft, the gates it `excludes` because two wings would touch, and one entry in
           `sides` for every direction it can be reached from: `way`, the gates that must be `empty` for it, and how a tug pushes an aircraft
           back to that side: `push` lists the ways from where the push ends to the stand, `tail` the ways under the tail at that moment.
           In both lists a way counts from 1 and is negative where it is followed backwards
  exits    for each runway end the places where arrivals may leave it: [node, metres past the landing threshold]
  queues   for each runway end the node where departures `line_up` and the `places` where they wait, the one at the hold line first
"""
import heapq
import json
import math
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import substring, unary_union

REPO = __file__.rsplit("/", 3)[0]
sys.path += [f"{REPO}/tools/terminal", f"{REPO}/tools/ground"]
from concourse_a import AREA  # noqa: E402

BLOCK = 60.0
HOLD = 86.5  # metres from the middle of a runway to its hold lines, as in build_surfaces.py
SPAN, LENGTH = 35.8, 39.5  # of a 737-800
SIDE = SPAN / 2 + 2.5  # metres that an aircraft needs to each side of its line
TOUCH = 15.0  # square metres that two such strips may share where one leads on into the other around a bend
ROW = 2.0  # metres before the nose and behind the tail where blocks are cut at the places in which departures wait
STOP = 13.9  # metres from the place in stands.tsv to the nose wheel of a parked 737, against its heading
WHEELBASE = 15.6
NOSE, TAIL = 4.2, 35.3  # metres from the nose wheel to both ends of the aircraft
CIRCLES = (40.0, 34.0, 30.0, 26.0, 23.0, 20.0, 17.0, 14.0)  # metres of radius on which the main wheels may turn into a stand, the best first
TURN_LEAST, TURN_MOST = math.radians(5), math.radians(142)  # how far an aircraft may turn from the lane into a stand
STRAIGHT_MOST = 125.0  # metres that the line of a stand may lead straight to the stop. Beyond that lies another taxilane
TIP = 2.4  # metres between the outlines of two parked aircraft
PASSING = 1.5  # metres between the outlines of a parked aircraft and one that rolls past
PUSHES = (40.0, 34.0, 28.0, 22.0, 17.0, 13.0, 9.0, 5.0)  # metres that a tug pushes on along the taxilane once the aircraft stands straight on it, the best first
WALL = 3.0  # metres that an aircraft on the move keeps from every building and from the fence of the building site
BEND_MOST = math.radians(42)  # an aircraft never turns more than this where two ways meet, because every real curve is a way of its own
# metres behind the nose and to one side: the outline of a 737-800
OUTLINE = [(0, 0.3), (1.5, 1.3), (4, 1.9), (13.4, 1.9), (18.6, 17.2), (20.6, 17.9), (21.2, 17.9), (20.6, 6), (21.5, 1.9), (32, 1.6), (36.3, 7.0), (38.6, 7.2), (39.0, 1.0), (39.5, 0.3)]


def table(name):
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/{name}") if not line.startswith("#")]
    names = [column.split(" [")[0] for column in lines[0]]
    return [dict(zip(names, line)) for line in lines[1:]]


def pairs(flat):
    return np.array(flat, float).reshape(-1, 2)


def walls():
    items = json.load(open(f"{REPO}/data/airport/buildings.json"))["items"]
    return shapely.prepared.prep(unary_union([Polygon(pairs(item["points"])).buffer(0) for item in items] + [AREA]).buffer(WALL))


WALLS = walls()


class Lines:
    """Lines that are cut wherever another one joins them."""

    def __init__(self):
        self.lines = []  # points, kind, name
        self.marks = set()  # places that must become nodes although no other line joins there

    def add(self, points, kind, name=""):
        self.lines.append([np.array(points, float), kind, name])

    def cut(self, index, place):
        """Puts a corner into a line at the spot nearest to `place`."""
        points = self.lines[index][0]
        line = LineString(points)
        d = line.project(Point(place))
        at = np.r_[0, np.cumsum(np.hypot(*np.diff(points, axis=0).T))]
        if np.abs(at - d).min() < 0.02:
            return points[np.abs(at - d).argmin()]
        spot = np.array(line.interpolate(d).coords[0])
        self.lines[index][0] = np.insert(points, np.searchsorted(at, d), spot, axis=0)
        return spot

    def nearest(self, place, kinds):
        return min((LineString(p).distance(Point(place)), i) for i, (p, kind, _) in enumerate(self.lines) if kind in kinds)

    def mark(self, place, kinds):
        """Makes a node on the nearest line."""
        away, index = self.nearest(place, kinds)
        assert away < 3.0, f"the place {place} is {away:.1f} m beside every line"
        spot = self.cut(index, place)
        self.marks.add(tuple(np.round(spot, 2)))
        return spot


def bezier(a, b, c, count=14):
    return [(1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for t in np.linspace(0, 1, count)]


def runway_ends():
    ends = {}
    for row in table("data/airport/runways.tsv"):
        turn = math.radians(float(row["heading"]))
        ahead = np.array([math.sin(turn), math.cos(turn)])
        start = np.array([float(row["east"]), float(row["north"])])
        ends[row["end"]] = {"start": start, "ahead": ahead, "opposite": row["opposite"], "displaced": float(row["displaced"]), "length": float(row["takeoff_run"])}
    for name, end in ends.items():
        end["stop"] = ends[end["opposite"]]["start"]
        end["ahead"] = (end["stop"] - end["start"]) / np.linalg.norm(end["stop"] - end["start"])
    return ends


def outline(stand):
    nose, ahead = stand["wall"] - stand["ahead"] * 9.7, stand["ahead"]
    right = np.array([ahead[1], -ahead[0]])
    return Polygon([nose - ahead * b + right * s for b, s in OUTLINE] + [nose - ahead * b - right * s for b, s in OUTLINE[::-1]])


def build():
    net = Lines()
    for item in json.load(open(f"{REPO}/data/airport/taxiways.json"))["items"]:
        net.add(pairs(item["points"]), "taxi", item.get("name", ""))
    lanes = {}
    for row in table("data/airport/taxi_lanes.tsv"):
        lanes.setdefault(row["lane"], []).append([float(row["east"]), float(row["north"])])
    for name, points in lanes.items():
        for end in (0, -1):
            away, index = net.nearest(points[end], ("taxi",))
            if away < 4.0:
                points[end] = net.cut(index, points[end])
        net.add(points, "taxi", name)
    ends = runway_ends()
    # the middle lines of the runways, and from where lines begin on them
    for name, end in ends.items():
        if name > end["opposite"]:
            continue
        middle = LineString([end["start"], end["stop"]])
        index = len(net.lines)
        net.add([end["start"], end["stop"]], "runway", name + "/" + end["opposite"])
        for line in net.lines[:index]:
            if line[1] != "taxi":
                continue
            for place in (0, -1):
                spot = line[0][place]
                if middle.distance(Point(spot)) < 4.0:
                    line[0][place] = net.cut(index, spot)
    # lines that end beside a runway go on until they meet it, with a bend to both sides
    for name, end in ends.items():
        ahead, right = end["ahead"], np.array([end["ahead"][1], -end["ahead"][0]])
        rows = [i for i, line in enumerate(net.lines) if line[1] == "runway" and name in line[2].split("/")]
        for line in [l for l in net.lines if l[1] == "taxi"]:
            for place, before in ((0, 1), (-1, -2)):
                spot = line[0][place]
                across, along = (spot - end["start"]) @ right, (spot - end["start"]) @ ahead
                if not (4.0 <= abs(across) < 40.0 and -20 < along < 200):
                    continue
                way = (spot - line[0][before]) / np.linalg.norm(spot - line[0][before])
                if abs(way @ right) < 0.5:
                    continue
                corner = spot - way * across / (way @ right)
                bend = corner + ahead * 38.0
                begin = LineString(line[0]).interpolate(max(38.0 - np.linalg.norm(corner - spot), 0.0) if place == 0 else LineString(line[0]).length - max(38.0 - np.linalg.norm(corner - spot), 0.0))
                begin = net.cut(next(i for i, l in enumerate(net.lines) if l is line), begin.coords[0])
                net.cut(rows[0], bend)
                net.add(bezier(begin, corner, bend, 16), "taxi", "")
    stands = {}
    for row in table("assets/buildings/stands.tsv"):
        turn = math.radians(float(row["heading"]))
        ahead = np.array([math.sin(turn), math.cos(turn)])
        stands[row["gate"]] = {"wall": np.array([float(row["east"]), float(row["north"])]), "ahead": ahead, "heading": float(row["heading"])}
    lanes = Network(*graph(net))
    lines = [LineString(way["points"]) for way in lanes.ways]
    found = []
    for gate, stand in stands.items():
        stop = stand["wall"] - stand["ahead"] * STOP
        back = LineString([stop, stop - stand["ahead"] * 160.0])
        hits = []
        for i, line in enumerate(lines):
            for hit in shapely.get_parts(back.intersection(line)):
                if hit.geom_type == "Point" and lanes.ways[i]["kind"] == "taxi" and back.project(hit) > 45:
                    hits.append((back.project(hit), i))
        if hits:
            index = min(hits)[1]
            for step in (index + 1, -index - 1):
                before = lanes.walk(lanes.end(-step), lanes.headings(step)[0] + math.pi, 150.0)[0]
                after = lanes.walk(lanes.end(step), lanes.headings(step)[1], 50.0)[0]
                found.append((gate, stand, stop, LineString(lanes.points([-s for s in before[::-1]] + [step] + after))))
    for gate, stand, stop, lane in found:
        way = entry(lane, stop, stand["ahead"])
        if way is not None:
            begin, points = way
            for push in PUSHES:
                if begin > push + 1.0:
                    a, b = (np.array(lane.interpolate(begin - push + k).coords[0]) for k in (0.0, 1.0))
                    if not WALLS.intersects(shape_at(a, heading(a, b))):
                        net.mark(a, ("taxi",))
                        break
            points[0] = net.mark(lane.interpolate(begin).coords[0], ("taxi",))
            net.add(points, "stand", gate)
            stand["stop"] = stop
    for row in table("data/airport/taxi_queues.tsv"):
        place = net.mark([float(row["east"]), float(row["north"])], ("taxi",) if int(row["place"]) else ("runway",))
        ends[row["runway"]].setdefault("queue", []).append(place)
    return net, ends, stands


def entry(lane, stop, ahead):
    """How the nose wheel swings from a lane into a stand. The aircraft travels along the lane.

    The main wheels roll on a circle that touches the lane and the line of the stand. So the nose wheel leaves the lane late and swings a little
    past the line, as crews do it at tight stands, and the aircraft is straight before it stops. Where a bent lane allows several such circles, the
    one next to the stand counts. Returns metres along the lane, and the points."""
    places = np.arange(1.0, lane.length - 1.0, 0.5)
    spots = shapely.get_coordinates(lane.interpolate(places))
    ways = shapely.get_coordinates(lane.interpolate(places + 1.0)) - shapely.get_coordinates(lane.interpolate(places - 1.0))
    ways /= np.hypot(*ways.T)[:, None]
    for radius in CIRCLES:
        found = []
        for side in (-1.0, 1.0):  # a turn to the left, and to the right
            center = spots + np.column_stack([ways[:, 1], -ways[:, 0]]) * side * radius
            touch = center - np.array([ahead[1], -ahead[0]]) * side * radius
            beside = (touch - stop) @ np.array([ahead[1], -ahead[0]])
            for k in np.flatnonzero(beside[:-1] * beside[1:] <= 0):
                turn = side * (math.atan2(*ahead) - math.atan2(*ways[k])) % (2 * math.pi)
                if WHEELBASE + 1.0 < (stop - touch[k]) @ ahead < STRAIGHT_MOST and TURN_LEAST < turn < TURN_MOST:
                    found.append(((stop - touch[k]) @ ahead, side, turn, center[k], ways[k]))
        if found:
            _, side, turn, center, way = min(found, key=lambda each: each[0])
            points = []
            for angle in np.linspace(0.0, turn, 16) * side:
                now = math.atan2(*way) + angle
                main = center - np.array([math.cos(now), -math.sin(now)]) * side * radius
                points.append(main + np.array([math.sin(now), math.cos(now)]) * WHEELBASE)
            # on a bent lane this begins a little beside it, so the way leaves the lane somewhat earlier
            begin = lane.project(Point(points[0])) - 10.0
            return (begin, [None] + points + [stop]) if begin > 0 else None
    return None


def graph(net):
    """Nodes where lines end or meet, and the ways between them.

    The line into a stand always stays one way. Its first metres lie on the taxilane, so one of its corners can fall on a node there. Cut in two,
    its first half would count as a way into the stand although it ends on the lane."""
    count = {place: 2 for place in net.marks}
    for points, kind, _ in net.lines:
        for k, point in enumerate(points):
            end = k in (0, len(points) - 1)
            if end or kind != "stand":
                key = tuple(np.round(point, 2))
                count[key] = count.get(key, 0) + (2 if end else 1)
    nodes, ways = {}, []
    for points, kind, name in net.lines:
        begin = 0
        for k in range(1, len(points)):
            if k == len(points) - 1 or kind != "stand" and count[tuple(np.round(points[k], 2))] > 1:
                piece = points[begin:k + 1]
                if np.hypot(*np.diff(piece, axis=0).T).sum() > 0.05:
                    a, b = (nodes.setdefault(tuple(np.round(p, 2)), len(nodes)) for p in (piece[0], piece[-1]))
                    ways.append({"from": a, "to": b, "kind": kind, "name": name, "points": piece})
                    begin = k
    return [np.array(key) for key in nodes], ways


def heading(a, b):
    return math.atan2(b[0] - a[0], b[1] - a[1])


def bend(a, b):
    """The turn from one heading to another, between -pi and pi."""
    return math.remainder(b - a, 2 * math.pi)


class Network:
    """The ways as something to travel on. A step is a way's number plus 1, negative where it is followed backwards."""

    def __init__(self, nodes, ways):
        self.nodes, self.ways = nodes, ways
        self.steps = {}
        for i, way in enumerate(ways):
            line = LineString(way["points"])
            way["length"] = line.length
            near = min(6.0, line.length)
            way["headings"] = (heading(way["points"][0], line.interpolate(near).coords[0]), heading(line.interpolate(line.length - near).coords[0], way["points"][-1]))
            self.steps.setdefault(way["from"], []).append(i + 1)
            self.steps.setdefault(way["to"], []).append(-i - 1)

    def end(self, step):
        way = self.ways[abs(step) - 1]
        return way["to"] if step > 0 else way["from"]

    def headings(self, step):
        """The heading of an aircraft where it begins this step, and where it ends it."""
        first, last = self.ways[abs(step) - 1]["headings"]
        return (first, last) if step > 0 else (last + math.pi, first + math.pi)

    def onward(self, node, ahead, kinds=("taxi", "stand", "runway")):
        """The steps an aircraft with this heading can take at a node, the straightest first."""
        steps = [s for s in self.steps.get(node, []) if self.ways[abs(s) - 1]["kind"] in kinds]
        turns = sorted((abs(bend(ahead, self.headings(s)[0])), s) for s in steps)
        return [s for turn, s in turns if turn < BEND_MOST]

    def walk(self, node, ahead, metres):
        """Straight on from a node for at least so many metres. Returns the steps and how far they lead."""
        steps, far = [], 0.0
        while far < metres:
            onward = self.onward(node, ahead, ("taxi",))
            if not onward:
                break
            steps.append(onward[0])
            far += self.ways[abs(onward[0]) - 1]["length"]
            node, ahead = self.end(onward[0]), self.headings(onward[0])[1]
        return steps, far

    def route(self, node, ahead, goals, closed=()):
        """The shortest way from a node, with this heading, to one of the goals: {node: heading there, or None}. Returns its steps, or None."""
        queue, seen, count = [(0.0, 0, node, ahead, None)], {}, 0
        while queue:
            far, _, here, now, step = heapq.heappop(queue)
            if step is not None:
                if step[0] in seen:
                    continue
                seen[step[0]] = step[1]
                if here in goals and (goals[here] is None or abs(bend(now, goals[here])) < 0.2):
                    steps = [step[0]]
                    while seen[steps[-1]] is not None:
                        steps.append(seen[steps[-1]])
                    return steps[::-1]
                if here in closed:
                    continue
            for s in self.onward(here, now):
                if s not in seen:
                    count += 1
                    heapq.heappush(queue, (far + self.ways[abs(s) - 1]["length"], count, self.end(s), self.headings(s)[1], (s, step[0] if step else None)))
        return None

    def points(self, steps):
        out = []
        for s in steps:
            points = self.ways[abs(s) - 1]["points"][:: 1 if s > 0 else -1]
            out.extend(points if not out else points[1:])
        return np.array(out)

    def length(self, steps):
        return sum(self.ways[abs(s) - 1]["length"] for s in steps)


def rail(points):
    """How an aircraft moves whose nose wheel follows a line: the nose wheel every metre and the heading there. As ops/taxi_path.gd does it."""
    line = LineString(points)
    count = max(int(line.length), 2) + 1
    spots = shapely.get_coordinates(line.interpolate(np.linspace(0, line.length, count)))
    for _ in range(2):
        total = np.vstack([[0, 0], np.cumsum(spots, axis=0)])
        half = np.minimum(np.minimum(np.arange(count), count - 1 - np.arange(count)), 8)
        spots = (total[np.arange(count) + half + 1] - total[np.arange(count) - half]) / (2 * half + 1)[:, None]
    now = heading(spots[0], spots[2])
    headings = [now]
    for a, b in zip(spots, spots[1:]):
        now += math.sin(heading(a, b) - now) * np.linalg.norm(b - a) / WHEELBASE
        headings.append(now)
    return spots, np.array(headings)


def shape_at(nose_wheel, turn):
    ahead = np.array([math.sin(turn), math.cos(turn)])
    right = np.array([ahead[1], -ahead[0]])
    nose = nose_wheel + ahead * NOSE
    return Polygon([nose - ahead * b + right * s for b, s in OUTLINE] + [nose - ahead * b - right * s for b, s in OUTLINE[::-1]])


def find_sides(network, stands):
    """From where each stand can be reached, how a tug pushes back to that side, and which neighbours are in the way."""
    parked = {gate: shape_at(stand["stop"], math.radians(stand["heading"])) for gate, stand in stands.items() if "stop" in stand}
    names = list(parked)
    tree = shapely.STRtree([parked[name] for name in names])
    for gate in names:
        stand = stands[gate]
        stand["excludes"] = sorted(other for other in names if other != gate and parked[gate].distance(parked[other]) < TIP)
        stand["sides"] = []
        for i, way in enumerate(network.ways):
            if way["kind"] != "stand" or way["name"] != gate:
                continue
            stand["node"] = way["to"]
            back = network.headings(i + 1)[0] + math.pi
            for least in (PUSHES[0], PUSHES[-1]):
                steps, far = network.walk(way["from"], back, least * 0.6)
                node, away = network.end(steps[-1]), network.headings(steps[-1])[1]
                fits = far >= least * 0.6 and not WALLS.intersects(shape_at(network.nodes[node], away + math.pi))
                if fits:
                    break
            if not fits:
                continue
            push = [-s for s in steps[::-1]] + [i + 1]
            tail = network.walk(node, away, TAIL + 5.0)[0]
            spots, headings = rail(network.points(push))
            empty = set()
            for k in range(0, len(spots), 2):
                shape = shape_at(spots[k], headings[k])
                for other in tree.query(shape, predicate="dwithin", distance=PASSING):
                    if names[other] != gate and names[other] not in stand["excludes"]:
                        empty.add(names[other])
            stand["sides"].append({"way": i + 1, "push": push, "tail": tail, "empty": sorted(empty), "slip": math.degrees(bend(headings[-1], math.radians(stand["heading"])))})
    return parked


def find_cuts(network, queues):
    """Where blocks must end so that aircraft can wait in a row: before the nose and behind the tail of each place. {way: [metres]}"""
    cuts = {}

    def follow(node, ahead, metres):
        for s in network.onward(node, ahead, ("taxi", "runway")):
            length = network.ways[abs(s) - 1]["length"]
            if length < metres:
                follow(network.end(s), network.headings(s)[1], metres - length)
            else:
                cuts.setdefault(abs(s) - 1, set()).add(round(metres if s > 0 else length - metres, 2))

    for queue in queues.values():
        for node, turn in queue["places"]:
            follow(node, math.radians(turn), NOSE + ROW)
            follow(node, math.radians(turn) + math.pi, TAIL + ROW)
    return cuts


def cut_blocks(network, cuts):
    """Cuts every way into pieces and finds the pairs of them where two aircraft would touch."""
    blocks, lines = [], []
    for i, way in enumerate(network.ways):
        line = LineString(way["points"])
        ends = [0.0] + [cut for cut in sorted(cuts.get(i, ())) if 1.0 < cut < line.length - 1.0] + [line.length]
        for first, last in zip(ends, ends[1:]):
            count = max(1, math.ceil((last - first) / BLOCK))
            for k in range(count):
                begin, end = first + (last - first) * k / count, first + (last - first) * (k + 1) / count
                blocks.append([i, begin, end])
                lines.append(substring(line, begin, end))
    strips = [line.buffer(SIDE, cap_style="flat") for line in lines]
    follows = set()  # pairs of which one leads on into the other
    at = {}
    for b, (i, begin, end) in enumerate(blocks):
        if begin > 0:
            follows |= {(b, b - 1), (b - 1, b)}
        else:
            at[i + 1] = b
        if end > network.ways[i]["length"] - 0.01:
            at[-i - 1] = b
    for i, way in enumerate(network.ways):
        for step in (i + 1, -i - 1):
            for other in network.onward(network.end(step), network.headings(step)[1]):
                pair = (at[-step], at[other])
                follows |= {pair, pair[::-1]}
    tree = shapely.STRtree(strips)
    near = [[] for _ in blocks]
    for a, b in zip(*tree.query(strips, predicate="intersects")):
        if a < b and (int(a), int(b)) not in follows and strips[a].intersection(strips[b]).area > TOUCH:
            near[a].append(int(b))
            near[b].append(int(a))
    return blocks, [sorted(each) for each in near]


def find_exits(network, ends, terminal):
    """Where ways lead off a runway, forward and toward the terminal."""
    exits = {}
    for name, end in ends.items():
        ahead = end["ahead"]
        right = np.array([ahead[1], -ahead[0]])
        side = math.copysign(1.0, (terminal - end["start"]) @ right)
        turn = heading((0, 0), ahead)
        exits[name] = []
        for k, node in enumerate(network.nodes):
            along, across = (node - end["start"]) @ ahead - end["displaced"], (node - end["start"]) @ right
            if abs(across) > 0.5 or along < 1000:
                continue
            for s in network.onward(k, turn, ("taxi",)):
                line = LineString(network.points([s]))
                spot = np.array(line.interpolate(min(100.0, line.length)).coords[0])
                if (spot - node) @ right * side > 1.0:
                    exits[name].append([k, round(along, 1)])
                    break
        exits[name].sort(key=lambda e: e[1])
    return exits


def find_queues(network, ends):
    """The nodes where departures wait and line up, each with the heading an aircraft has there."""
    queues = {}
    for name, end in ends.items():
        if "queue" not in end:
            continue
        nodes = [int(np.argmin(np.hypot(*(np.array(network.nodes) - spot).T))) for spot in end["queue"]]
        turn = heading((0, 0), end["ahead"])
        # from the last place forward, so the headings follow from the way itself
        found = None
        for s in network.steps[nodes[-1]]:
            here, ahead, headings = nodes[-1], network.headings(s)[0], []
            for goal in nodes[-2::-1]:
                steps = network.route(here, ahead, {goal: turn if goal == nodes[0] else None})
                if steps is None or network.length(steps) > 400:
                    break
                headings.append(ahead)
                here, ahead = goal, network.headings(steps[-1])[1]
            else:
                found = headings
                break
        assert found, f"no way through the waiting places of {name}"
        queues[name] = {"line_up": [nodes[0], round(math.degrees(turn) % 360, 2)], "places": [[n, round(math.degrees(h) % 360, 2)] for n, h in zip(nodes[1:], found[::-1])]}
    return queues


def check(network, stands, exits, queues, parked):
    """Every gate must be reachable from the runways and lead to them, and nobody may be in the way."""
    problems, longest = [], {}
    closed = {n for i, w in enumerate(network.ways) if w["kind"] == "runway" and not w["name"].startswith("13") for n in (w["from"], w["to"])}
    for gate, stand in stands.items():
        if not stand.get("sides"):
            problems.append(f"{gate}: no way for an aircraft")
            continue
        for side in stand["sides"]:
            ends = [network.end(-side["push"][0])] + [network.end(step) for step in side["push"]]
            if ends[1:-1] != [network.end(-step) for step in side["push"][1:]] or ends[-1] != stand["node"]:
                problems.append(f"{gate}: the push over the ways {side['push']} does not end at the stand")
        for runway, places in exits.items():
            for node, place in places if runway in queues else []:
                steps = network.route(node, math.radians(queues[runway]["line_up"][1]), {stand["node"]: None}, closed)
                if steps is None:
                    problems.append(f"{gate}: not reached from the exit of {runway} at {place:.0f} m")
                else:
                    longest[runway + " in"] = max(longest.get(runway + " in", (0, "")), (round(network.length(steps)), gate))
        for runway, queue in queues.items():
            goals = {queue["places"][-1][0]: math.radians(queue["places"][-1][1])}
            ways = []
            for side in stand["sides"]:
                step = side["push"][0]
                node = network.ways[abs(step) - 1]["from" if step > 0 else "to"]
                steps = network.route(node, network.headings(step)[0], goals, closed)
                if steps:
                    ways.append(round(network.length(steps)))
            if not ways:
                problems.append(f"{gate}: no way to runway {runway}")
            else:
                longest[runway + " out"] = max(longest.get(runway + " out", (0, "")), (min(ways), gate))
    for i, way in enumerate(network.ways):
        if way["kind"] == "taxi":
            line = LineString(way["points"])
            for gate, shape in parked.items():
                clear = line.distance(shape) - SPAN / 2
                if clear < 2.0:
                    problems.append(f"{gate}: a parked aircraft leaves only {clear:.1f} m to a wing on way {i + 1} {way['name']}")
    print("longest ways:", longest)
    for problem in problems:
        print("PROBLEM", problem)


def main():
    net, ends, stands = build()
    network = Network(*graph(net))
    parked = find_sides(network, stands)
    exits = find_exits(network, ends, np.array([768.0, 727.0]))
    queues = find_queues(network, ends)
    blocks, near = cut_blocks(network, find_cuts(network, queues))
    kilometres = sum(way["length"] for way in network.ways) / 1000
    print(f"{len(network.nodes)} nodes, {len(network.ways)} ways, {kilometres:.1f} km, {len(blocks)} blocks with {np.mean([len(n) for n in near]):.1f} neighbours on average")
    check(network, stands, exits, queues, parked)
    numbers = lambda points: [round(float(v), 2) for v in np.ravel(points)]
    out = {
        "nodes": [numbers(node) for node in network.nodes],
        "ways": [[way["from"], way["to"], way["kind"], way["name"], numbers(way["points"])] for way in network.ways],
        "blocks": [[i, round(begin, 2), round(end, 2)] for i, begin, end in blocks],
        "near": near,
        "stands": {gate: {"node": stand["node"], "heading": stand["heading"], "excludes": stand["excludes"],
                "sides": [{key: side[key] for key in ("way", "empty", "push", "tail")} for side in stand["sides"]]} for gate, stand in stands.items() if stand.get("sides")},
        "exits": {name: exits[name] for name in queues},
        "queues": queues,
    }
    text = ",\n".join(json.dumps(key) + ": " + json.dumps(value, separators=(",", ":")) for key, value in out.items())
    open(f"{REPO}/data/airport/taxi.json", "w").write("{\n" + text + "\n}\n")


if __name__ == "__main__":
    main()
