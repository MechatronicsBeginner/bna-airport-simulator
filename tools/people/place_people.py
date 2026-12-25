"""Works out who stands and walks where: data/airport/crew.tsv at every gate, as the vehicles there allow it.

    python -I tools/people/place_people.py REPOSITORY

Run it after tools/vehicles/place_vehicles.py and plan_traffic.py: nobody walks through what stands or drives there. Writes to assets/people:
    crew.tsv     one row for each person: who, colours, size. Passengers at the terminal's two roads are in it too
    rounds.tsv   the places each of them goes to one after the other, and what happens there
    shifts.tsv   the same for the crews at the gates with flights: where they wait, and for each job the way there, the round and the way back
    belts.tsv    the conveyor belts that loaders put bags on, from the low end to the hold
"""
import csv
import json
import sys

import numpy as np
from scipy import ndimage
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

sys.path[:0] = [__file__.rsplit("/", 1)[0], __file__.rsplit("/", 2)[0] + "/terminal", __file__.rsplit("/", 2)[0] + "/ops", __file__.rsplit("/", 2)[0] + "/ground"]
import bridge_way  # noqa: E402
import curbs  # noqa: E402
import flight_crews  # noqa: E402
from clothes import PERSONS, dressed  # noqa: E402

REPO = sys.argv[1]
NOSE_FROM_WALL = 9.7  # as in place_vehicles.py
# Who can do a job. The first word of `who` in crew.tsv names it.
ALL = ["ramp_a", "ramp_b", "ramp_c", "ramp_d"]
JOBS = {"loader": ALL, "lead": ALL, "driver": ALL, "headset": ["ramp_a", "ramp_b", "ramp_c"], "wing": ALL, "talker": ALL, "walker": ALL,
        "fueler": ["ramp_b", "ramp_d"], "caterer": ["ramp_c", "ramp_d"], "pilot": ["pilot"]}
LIME, ORANGE = "cdf21a", "ff6a13"
# Jackets of a crew, trousers, hair, hats. Written as on screen (sRGB).
JACKETS = ["1b2233", "15171c", "2a2d33", "1f2a44", "3a3426"]
TROUSERS = ["171a22", "1d2230", "2b2b2d", "3b372e"]
HAIR = ["1b1310", "2a1c14", "3a281b", "0f0d0c", "57422c", "6d6660"]
HATS = ["15161a", "1c2338", "3a3d42", "4a1a1c"]
# Belts of the two loaders that reach a 737 (tools/workshop/models/belt_loader.py): right of the middle, height of the low and the high end
BELTS = {"belt_loader": (0.22, 0.80, 1.73), "belt_loader_front": (0.22, 0.68, 1.36)}
BELT_HALF = 4.0
BELT_OF = {"hold_rear": "belt_loader", "hold_front": "belt_loader_front"}
ROOM = 0.35         # half the width a person needs, m
TALKING = 1.7       # around one of two who talk, so that the other one has room too, m
LANE = 1.5          # half the width that a moving vehicle sweeps, m
FURTHER = np.arange(0.0, 16.0, 0.5)  # how much further from the wall the people at an empty stand go to find room, m
ASIDE = sorted(np.arange(-2.4, 2.5, 0.3), key=abs)  # how far travellers step aside for a column, m
AROUND = sorted(((a, b) for a in np.arange(-1.5, 1.6, 0.3) for b in np.arange(-1.5, 1.6, 0.3)), key=lambda aside: np.hypot(*aside))  # and others for a cone
FREE = ("pilot", "lead", "wing", "talker")  # whose places do not hang on a machine


def table(path):
    """The rows of a table as dictionaries, without comments and units."""
    lines = [line for line in open(f"{REPO}/{path}") if line.strip() and line[0] != "#"]
    rows = csv.reader(lines, delimiter="\t")
    head = [name.split(" [")[0] for name in next(rows)]
    return [dict(zip(head, row)) for row in rows]


def height_map(name):
    about = json.load(open(f"{REPO}/assets/ground/height_{name}.json"))
    return about, np.fromfile(f"{REPO}/assets/ground/height_{name}.r16", "<u2").reshape(about["count"], -1) * about["scale"] + about["offset"]


ABOUT, HEIGHTS = height_map("near")


def ground(spot):
    row, column = (ABOUT["north"] - spot[1]) / ABOUT["step"], (spot[0] - ABOUT["west"]) / ABOUT["step"]
    return float(ndimage.map_coordinates(HEIGHTS, [[row], [column]], order=1)[0])


class Axes:
    """Places counted from a point with a heading: metres behind it and to its right."""

    def __init__(self, spot, heading, height=None):
        self.spot, self.heading, self.height = np.array(spot, float), heading, height
        turn = np.radians(heading)
        self.ahead = np.array([np.sin(turn), np.cos(turn)])
        self.right = np.array([self.ahead[1], -self.ahead[0]])

    def at(self, back, side):
        return self.spot - self.ahead * back + self.right * side

    def seen(self, spot):
        away = np.array(spot) - self.spot
        return -away @ self.ahead, away @ self.right

    def seen_all(self, spots):
        away = np.asarray(spots) - self.spot
        return -away @ self.ahead, away @ self.right


def way(spots):
    """The closed way through some places, or the one place where somebody stays."""
    spots = [tuple(spot[:2]) for spot in spots]
    return LineString(spots + spots[:1]) if len(set(spots)) > 1 else Point(spots[0])


def around_a_plane(axes, steps, off):
    """The way of somebody at a gate, as wide as they are."""
    return way([axes.at(float(step["back"]), float(step["side"])) + off for step in steps]).buffer(0.2)


def standing(ramp):
    """The ground that each thing on the ramp covers. People step over hoses and cables."""
    sizes = {row["model"]: row for row in table("assets/kit/sizes.tsv")}
    found = []
    for row in ramp:
        if row["vehicle"].endswith(("hose", "cable")):
            continue
        own = Axes((float(row["east"]), float(row["north"])), float(row["heading"]))
        front, back, left, right = (float(sizes[row["vehicle"]][side]) for side in ("front", "back", "left", "right"))
        found.append(Polygon([own.at(-front, -left), own.at(-front, right), own.at(back, right), own.at(back, -left)]))
    return found


def driven():
    """The ground that moving vehicles sweep."""
    rounds = json.load(open(f"{REPO}/assets/vehicles/rounds.json"))["rounds"]
    return unary_union([LineString(np.array(one["places"]).reshape(-1, 3)[:, :2]).buffer(LANE) for one in rounds.values()])


def stands():
    for row in table("assets/buildings/stands.tsv"):
        heading = float(row["heading"])
        turn = np.radians(heading)
        wall = np.array([float(row["east"]), float(row["north"])])
        yield row["gate"], Axes(wall - np.array([np.sin(turn), np.cos(turn)]) * NOSE_FROM_WALL, heading)


def vehicles(axes, everything):
    """What stands within the place of one aircraft: kind to its own axes. The nearest of each kind counts."""
    found = {}
    for row in everything:
        spot = np.array([float(row["east"]), float(row["north"])])
        if np.abs(spot - axes.spot).max() > 60:
            continue
        back, side = axes.seen(spot)
        if -9 < back < 46 and abs(side) < 21:
            near = abs(side) + abs(back - 15) * 0.1
            if row["vehicle"] not in found or near < found[row["vehicle"]][0]:
                found[row["vehicle"]] = (near, Axes(spot, float(row["heading"]), float(row["height"])))
    return {kind: axes_ for kind, (_, axes_) in found.items()}


COLUMNS = unary_union([Point(curbs.place(u, v)).buffer(0.8) for u in curbs.COLUMN_LINES for v in curbs.COLUMN_ROWS])


class Dressing:
    """The looks of a crew: the same colour of vests at one gate, two kinds of jackets, and no face twice."""

    def __init__(self, rng):
        self.rng, self.vest = rng, ORANGE if rng.random() < 0.25 else LIME
        self.jackets, self.trousers, self.faces = rng.choice(JACKETS, 2, replace=False), rng.choice(TROUSERS), list(rng.permutation(ALL))

    def person(self, name, job):
        """The row of somebody for crew.tsv."""
        rng = self.rng
        person = next((face for face in self.faces if face in JOBS[job]), None) or str(rng.choice(JOBS[job]))
        if person in self.faces:
            self.faces.remove(person)
            self.faces.append(person)
        jacket, trousers, vest = str(rng.choice(self.jackets)), self.trousers, ORANGE if job == "fueler" else self.vest
        if job == "pilot":
            jacket, trousers, vest = "14161d", "14161d", LIME
        return [name, person, jacket, trousers, vest, rng.choice(HAIR), rng.choice(HATS), f"{rng.uniform(0.95, 1.05):.3f}", f"{rng.uniform(0.94, 1.06):.3f}",
                f"{rng.uniform(0, 60):.2f}"]


class Travellers:
    """Passengers, and those who bring or meet them, in front of the terminal. Places count along its axes (tools/terminal/frame.py)."""
    ROAD, HALL, NORTH = 73.0, 253.0, 343.0  # headings towards the road, the doors, and the traffic that comes
    ALONE = ["wait", "waitlook", "phone", "call", "wait", "phone", "waitlook", "stand", "folded", "look"]
    WALKS = ["pull", "pull", "pull", "walk", "walk2", "stroll"]

    def __init__(self, crew, rounds):
        self.crew, self.rounds, self.rng, self.taken = crew, rounds, np.random.default_rng(77), []

    def add(self, height, steps):
        """One person. A step is a place (east, north), what it stands above the road, heading, move, seconds, and the walk to the next place."""
        rng = self.rng
        person, name = str(rng.choice(PERSONS)), f"curb:{len(self.crew)}"
        self.crew.append([name, person, *dressed(person, rng), f"{rng.uniform(0.95, 1.04):.3f}", f"{rng.uniform(0.92, 1.06):.3f}", f"{rng.uniform(0, 300):.2f}"])
        for spot, up, heading, move, seconds, by in steps:
            self.rounds.append([name, f"{spot[0]:.3f}", f"{spot[1]:.3f}", f"{float(height(spot)[0]) + up:.3f}", f"{heading % 360:.1f}", move, f"{seconds:.1f}", by])

    def free(self, spot, apart=1.1):
        if any(np.hypot(*(spot - other)) < apart for other in self.taken):
            return False
        self.taken.append(np.array(spot))
        return True

    def waiting(self, height, u0, u1, v0, v1, count, columns=()):
        """People who stand between two lines, alone or in pairs that talk."""
        rng = self.rng
        for _ in range(count * 6):
            if count <= 0:
                return
            u, v = rng.uniform(u0, u1), rng.uniform(v0, v1)
            spot = curbs.place(u, v)
            if any(np.hypot(u - a, v - b) < 1.5 for a, b in columns) or not self.free(spot):
                continue
            if rng.random() < 0.3:
                turn = rng.uniform(0, 360)
                away = np.array([np.sin(np.radians(turn)), np.cos(np.radians(turn))])
                self.add(height, [(spot, curbs.KERB, turn, "talk", 0, "-")])
                if self.free(spot + away * 0.95, 0.9):
                    self.add(height, [(spot + away * 0.95, curbs.KERB, turn + 180 + rng.uniform(-15, 15), str(rng.choice(["talk", "waitlook"])), 0, "-")])
                    count -= 1
            else:
                heading = rng.choice([self.ROAD, self.NORTH + 30, self.ROAD, self.HALL]) + rng.uniform(-35, 35)
                self.add(height, [(spot, curbs.KERB, heading, str(rng.choice(self.ALONE)), 0, "-")])
            count -= 1

    @staticmethod
    def past_columns(door, a, c, kerb):
        """The places in a door of the lower road and at its kerb, moved aside until no column stands between them."""
        for aside in ASIDE:
            line = LineString(curbs.place(np.array([curbs.WALK, curbs.WALK + 1.9, kerb]), np.array([a, a, c]) + aside))
            if abs(a + aside - door) < 2.2 and not COLUMNS.intersects(line.buffer(ROOM)):
                return a + aside, c + aside
        return a, c

    def through_a_door(self, height, inside, door, kerb, heading):
        """From the kerb through the door, a while out of sight, and out again."""
        rng = self.rng
        by = str(rng.choice(self.WALKS))
        waits = str(rng.choice(["waitlook", "wait"] if by == "pull" else ["look", "phone", "stand"]))
        self.free(kerb)
        self.add(height, [(kerb, curbs.KERB, heading + rng.uniform(-60, 60), waits, rng.uniform(6, 22), by), (door, curbs.KERB, heading, "-", 0, by),
                          (inside, curbs.KERB, heading, waits, rng.uniform(15, 45), by), (door, curbs.KERB, heading, "-", 0, by)])

    def everywhere(self):
        rng, place = self.rng, curbs.place
        for height, edge, share in ((curbs.upper, curbs.FIRST, 0.8), (curbs.lower, curbs.LOWER_WALK, 0.8)):
            for v in curbs.DOORS:
                for _ in range(2):
                    if rng.random() < share:
                        a, b, c = v + rng.uniform(-2.1, 2.1), v + rng.uniform(-3.5, 3.5), v + rng.uniform(-2, 2)
                        kerb = edge - rng.uniform(0.6, 1.2)
                        if height is curbs.lower:
                            a, c = self.past_columns(v, a, c, kerb)
                        self.through_a_door(height, place(curbs.WALK - 3.0, a), place(curbs.WALK + 1.9, a), place(kerb, b if height is curbs.upper else c), self.ROAD)
        # along the pavement in front of the doors, there and back
        for lane, (u, v0, v1) in enumerate(((79.6, -8, 60), (81.4, 20, 85), (83.0, -10, 84), (84.8, 5, 70), (86.0, -6, 40), (86.0, 48, 86))):
            by = self.WALKS[lane]
            ends = [(place(u, v0), curbs.KERB, 0, "-", 0, by), (place(u, v1), curbs.KERB, 0, "-", 0, by), (place(u + 0.8, v1), curbs.KERB, 0, "-", 0, by),
                    (place(u + 0.8, v0), curbs.KERB, 0, "-", 0, by)]
            self.add(curbs.upper, ends)
        # over the crosswalks to the islands and back
        half = curbs.LOWER_EDGE
        for height, crossings, stops in ((curbs.upper, curbs.UPPER_CROSSINGS, (curbs.FIRST, curbs.ISLAND)),
                                         (curbs.lower, curbs.LOWER_CROSSINGS, (curbs.LOWER_WALK, curbs.LOWER_ISLANDS[0] - half)),
                                         (curbs.lower, curbs.LOWER_CROSSINGS, (curbs.LOWER_WALK, curbs.LOWER_ISLANDS[1] - half))):
            for v in crossings:
                for _ in range(1 if height is curbs.upper else 2):
                    by, there, back = str(rng.choice(self.WALKS)), v + rng.uniform(-1.3, -0.4), v + rng.uniform(0.4, 1.3)
                    level = curbs.KERB if height is curbs.upper else 0.0  # the lower crosswalks run through gaps between the islands
                    legs = [(stops[0] - 4, there, curbs.KERB), (stops[0] - 0.2, there, curbs.KERB), (stops[0] + 0.3, there, 0.0), (stops[1] - 0.3, there, 0.0),
                            (stops[1] + 0.2, there, level), (stops[1] + 1.6, there, level), (stops[1] + 1.6, back, level), (stops[1] + 0.2, back, level), (stops[1] - 0.3, back, 0.0),
                            (stops[0] + 0.3, back, 0.0), (stops[0] - 0.2, back, curbs.KERB), (stops[0] - 4, back, curbs.KERB)]
                    self.add(height, [(place(u, w), up, 0, "-", 0, by) for u, w, up in legs])
        rows = curbs.COLUMN_ROWS
        self.waiting(curbs.upper, curbs.FIRST - 2.6, curbs.FIRST - 0.5, -10, 86, 16)
        for u in (curbs.ISLAND + 0.8, curbs.SECOND - 0.8):
            self.waiting(curbs.upper, u - 0.3, u + 0.3, -34, 112, 9)
        self.waiting(curbs.lower, curbs.LOWER_WALK - 2.2, curbs.LOWER_WALK - 0.5, -24, 95, 16, [(79.5, v) for v in rows])
        for u in curbs.LOWER_ISLANDS:
            for v0, v1 in ((-37, 5), (15, 61), (71, 105)):
                self.waiting(curbs.lower, u - 1.4, u + 1.4, v0, v1, 6, [(u, v) for v in rows])
        self.waiting(curbs.lower, 118.8, 122.4, 22, 68, 7, [(119.0, v) for v in rows])
        self.waiting(curbs.lower, 118.8, 122.4, -48, 10, 7, [(119.0, v) for v in rows])
        # the two check-in halls
        outer = LineString(curbs.OUTER)
        for a, b in curbs.SOUTH_HALL + curbs.NORTH_HALL:
            a, b = np.array(a), np.array(b)
            way, length = (b - a) / np.hypot(*(b - a)), float(np.hypot(*(b - a)))
            out = np.array([way[1], -way[0]])
            heading = float(np.degrees(np.arctan2(*out)))
            count = max(1, int(length / 10.8))
            for k in range(count):
                door = a + way * ((k + 0.5) * length / count + rng.uniform(-2, 2))
                far = 1.5
                while outer.distance(Point(door + out * (far + 0.5))) > 18.3 and far < 14:
                    far += 0.5
                if far > 2.5:
                    self.through_a_door(curbs.upper, door - out * 2.5, door + out * 1.0, door + out * far + way * rng.uniform(-2, 2), heading)
                    if rng.random() < 0.6 and self.free(door + out * (far - 1.2) + way * 2.6):
                        self.add(curbs.upper, [(door + out * (far - 1.2) + way * 2.6, curbs.KERB, heading + rng.uniform(-70, 70), str(rng.choice(self.ALONE)), 0, "-")])


def belt(kind, loader):
    """The two ends of a loader's belt, the low one first."""
    right, low, high = BELTS[kind]
    ends = []
    for back, up in ((BELT_HALF, low), (-BELT_HALF, high)):
        e, n = loader.at(back, right)
        ends += [f"{e:.3f}", f"{n:.3f}", f"{loader.height + up:.3f}"]
    return ends


def at_a_flight(flights, gate, axes, rng, crew, shifts, belts):
    """The crew of a gate where flights come and go."""
    dressing = Dressing(rng)
    for who, parts in flights.plan(gate, axes, rng).items():
        name = f"{gate}:{who}"
        crew.append(dressing.person(name, who.split("_")[0]))
        for job, part, steps in parts:
            for spot, height, heading, move, seconds, by in steps:
                shifts.append([name, gate, job, part, f"{spot[0]:.3f}", f"{spot[1]:.3f}", f"{height:.3f}", f"{heading % 360:.1f}", move, seconds, by])
        if who.startswith("loader"):
            for way in flights.gates[gate]["ways"]:
                if way["job"] == who.replace("loader_front", "front_loader").replace("loader_rear", "rear_loader"):
                    pose = np.reshape(way["units"][0]["poses"], (-1, 5))[int(round(way["there"] / flights.step))]
                    belts.append([name] + belt(way["units"][0]["model"], Axes(pose[:2], pose[3], pose[2])))


def main():
    crew, rounds, belts, shifts = [], [], [], []
    jobs = {}
    for row in table("data/airport/crew.tsv"):
        jobs.setdefault((row["state"], row["who"]), []).append(row)
    ramp, doors = table("assets/vehicles/ramp.tsv"), {}
    for row in table("assets/vehicles/doors.tsv"):
        doors.setdefault(row["gate"], set()).add(row["door"])
    parked = {row["gate"]: row["apu"] == "1" for row in table("data/airport/parked.tsv")}
    everything, roads = standing(ramp), driven()
    things = unary_union(everything + [shape for bridge in bridge_way.bridges() for share in bridge.shares(5) for shape in bridge.on_ground(share)])
    both = unary_union([things, roads])
    flights = flight_crews.Crews(REPO, table, ground, Axes, everything, roads)
    for gate, axes in stands():
        rng = np.random.default_rng(sum(map(ord, gate)) * 53 + 7)
        if gate in flights.gates:
            at_a_flight(flights, gate, axes, rng, crew, shifts, belts)
            continue
        state = "idle" if gate not in parked else "leaving" if parked[gate] else "loading"
        around = vehicles(axes, ramp)
        here = set(doors.get(gate, ())) | set(around)
        dressing = Dressing(rng)
        offs, out = {}, {}
        for (when, who), steps in jobs.items():
            if when != state:
                continue
            first = steps[0]
            if rng.random() > float(first["chance"]) or first["needs"] != "-" and first["needs"] not in here:
                continue
            here.add(who)
            job = who.split("_")[0]
            name = f"{gate}:{who}"
            # the second one of two who talk stands beside the first one, wherever that is
            off = rng.uniform(-1, 1, 2) * float(first["spread"]) + offs.get("talker_a", 0.0) * (who == "talker_b")
            offs[who] = off
            if state == "idle" and who != "talker_b":
                spots = [axes.at(float(step["back"]), float(step["side"])) + off for step in steps]
                room = TALKING if job == "talker" else ROOM
                out[job] = next((far for far in FURTHER if not both.intersects(way([spot - axes.ahead * far for spot in spots]).buffer(room))), None)
            if out.get(job, 0.0) is None:
                continue
            off = off - axes.ahead * out.get(job, 0.0)
            if job in FREE and state != "idle":
                line = around_a_plane(axes, steps, off)
                while job == "pilot" and roads.intersects(line):  # where the ramp road is close, the walk ends before the tail
                    steps = [step for step in steps if step is not max(steps, key=lambda step: float(step["back"]))]
                    line = around_a_plane(axes, steps, off)
                off = off + next((aside for aside in AROUND if not things.intersects(translate(line, *aside))), (0.0, 0.0))
            crew.append(dressing.person(name, job))
            for step in steps:
                own = axes if step["on"] == "-" else around[step["on"]]
                spot = own.at(float(step["back"]), float(step["side"])) + off
                height = (ground(spot) if own.height is None else own.height) + float(step["up"])
                rounds.append([name, f"{spot[0]:.3f}", f"{spot[1]:.3f}", f"{height:.3f}", f"{(own.heading + float(step['turn'])) % 360:.1f}",
                               step["move"], step["for"], step["by"]])
            if job == "loader":
                belts.append([name] + belt(BELT_OF[first["needs"]], around[BELT_OF[first["needs"]]]))
    stuck = [name for name, spots in on_foot(rounds).items() if things.buffer(-0.15).union(roads).intersects(way(spots).buffer(0.1))]
    crew_there, at_gates = len(crew), len(rounds)
    Travellers(crew, rounds).everywhere()
    stuck += [name for name, spots in on_foot(rounds[at_gates:]).items()
              if len(spots) > 1 and abs(spots[0][2] - curbs.lower(spots[0][:2])[0]) < 1.5 and COLUMNS.intersects(way(spots).buffer(0.2))]
    if stuck:
        sys.exit(f"nothing written, because these walk through something: {', '.join(stuck)}")
    print(crew_there, "at the gates,", len(crew) - crew_there, "in front of the terminal")
    write("crew", "The people who work at the gates, and passengers in front of the terminal", ["who", "person", "top", "bottom", "accent", "hair", "extra", "size", "pace", "ahead [s]"], crew)
    write("rounds", "Where each of them goes and what happens there", ["who", "east [m]", "north [m]", "height [m]", "heading [deg]", "move", "for [s]", "by"],
          rounds)
    write("shifts", "The crews at the gates with flights: where they wait, and for each job the way there, the round and the way back",
          ["who", "gate", "job", "part", "east [m]", "north [m]", "height [m]", "heading [deg]", "move", "for [s]", "by"], shifts)
    write("belts", "Conveyor belts from the low end to the hold", ["who", "east [m]", "north [m]", "height [m]", "to east [m]", "to north [m]",
                                                                  "to height [m]"], belts)
    print(len(crew), "people,", len(rounds), "places,", len(shifts), "at gates with flights,", len(belts), "belts")


def on_foot(rounds):
    """The places of everybody who walks on the ground."""
    found = {}
    for name, east, north, height, *_ in rounds:
        found.setdefault(name, []).append((float(east), float(north), float(height)))
    return {name: spots for name, spots in found.items() if name.startswith("curb") or spots[0][2] < ground(spots[0][:2]) + 0.4}


def write(name, about, head, rows):
    with open(f"{REPO}/assets/people/{name}.tsv", "w") as file:
        print(f"# {about}. Made by tools/people/place_people.py; do not edit.", file=file)
        for row in [head] + rows:
            print(*row, sep="\t", file=file)


main()
