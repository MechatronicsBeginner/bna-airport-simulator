"""Lets passengers ride the bus between Concourse C and the satellite: who takes which bus, and where each of them is at every second of its round.

    python -I tools/people/place_riders.py REPOSITORY

Run it after tools/vehicles/plan_traffic.py and tools/ground/place_stations.py. Writes to assets/people:
    riders.tsv   one row for each passenger: the bus (its row among the buses in movers.tsv), the person, colours, size
    rides.tsv    where each of them is, one place after the other, with the second of the bus's round. A place is on the ground (east, north,
                 height), or aboard, in the axes of the bus (right, ahead of its middle, up)

Everybody goes from place to place in straight lines. Nobody comes too close to anybody else: each ride is tried against all rides before it.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

REPO = sys.argv[1]
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vehicles"))
import ways  # noqa: E402

PERSONS = ["suit_a", "suit_b", "man_a", "man_b", "man_c", "woman_a", "woman_b", "woman_c", "woman_d"]
SEATED = ["man_b", "woman_c", "woman_a", "suit_a"]
# Clothes for a winter's day, hair and luggage. Written as on screen (sRGB).
TOPS = ["23283a", "2c2c2f", "5a1f28", "2f4a3c", "8a6f4d", "6d7076", "34507a", "d8d2c4", "16171a", "4d4a2e", "7b3b2a", "b9bcc2", "1d3f4f", "9a8f82", "3c2a45"]
BOTTOMS = ["1c2436", "26282d", "3a4a63", "5b5344", "17181b", "746a58", "2d3a52"]
HAIR = ["1b1310", "2a1c14", "3a281b", "0f0d0c", "57422c", "8a6a44", "4a2a1a"]
SHIRTS = ["d9d6cf", "8f97a3", "b7c3d1", "3b3f46", "e6e2d8", "6b2e33"]
GREY = ["b9b5ae", "8f8a83", "d2cec6"]
CASES = ["15161a", "1c2338", "5a1a22", "3a3d42", "23504f", "a7a9ab", "7c2f52", "c0752a"]
RIDERS = (10, 15)
WITH_CASE = 0.45
# measures of the hall, the walkway and the platform (tools/workshop/models/bus_station.py, tools/ground/place_stations.py)
FLOOR, UPSTAIRS = 0.18, 5.435
UP, DOWN = -1.95, -0.05  # the middles of the escalators
FOOT, SLOPE, HEAD = 3.55, 5.15, 14.10
SLOPE_SPEED = 0.5  # metres a second along the slope
OPENING = 1.34
KEEP_RIGHT = 0.75
OFF, ON = 106.625, 137.625
# of the bus: the lanes through its doors, metres ahead of its middle (a pole stands in the middle of the front door), and its floor
LANES = {"front": (1.05, 1.93), "rear": (-1.50, -0.98)}
ABOARD, DOORWAY, CURBSIDE = 0.345, -1.12, -1.78
SPOTS = [(0.88, 2.02), (0.95, 1.45), (0.95, 0.95), (0.90, 0.15), (0.95, -0.72), (0.95, -1.25), (0.90, -1.72), (0.45, 2.45), (-0.30, 2.85),
         (0.32, 3.05), (-0.88, 0.15), (0.10, 0.50), (0.02, -0.12), (0.38, -1.25), (-0.45, -2.45), (0.42, -2.60), (0.50, 0.55)]
SEATS = [(s * 1.02, y) for s in (-1, 1) for y in (-3.52, -4.02, -4.52)]
SEAT_UP = {"male": -0.045, "female": 0.0}
POLES = [(s * x, y) for s in (-1, 1) for x, y in ((1.06, 2.38), (1.06, 0.55), (1.06, -0.25), (1.06, -2.10), (0.34, -0.55), (0.34, 1.55), (0.34, -3.2))]
# seconds after the bus has stopped: doors open, the last one who still gets in, and doors that begin to close
OPEN, LAST_IN = 3.3, 136.0
TICK = 0.25
NEAR, NEAR_CASE, NEAR_ABOARD = 0.50, 0.36, 0.40


def table(path):
    lines = [line for line in open(f"{REPO}/{path}") if line.strip() and line[0] != "#"]
    rows = csv.reader(lines, delimiter="\t")
    head = [name.split(" [")[0] for name in next(rows)]
    return [dict(zip(head, row)) for row in rows]


class Axes:
    """Places counted from a point: x to the right of a heading, y ahead."""

    def __init__(self, spot, heading, height=0.0):
        self.spot, self.heading, self.height = np.array(spot, float), heading, height
        turn = np.radians(heading)
        self.right, self.ahead = np.array([np.cos(turn), -np.sin(turn)]), np.array([np.sin(turn), np.cos(turn)])

    def at(self, x, y, up=0.0):
        return np.array([*(self.spot + self.right * x + self.ahead * y), self.height + up])


def heading_of(way):
    return float(np.degrees(np.arctan2(way[0], way[1])) % 360)


class Bus:
    """The round all buses drive, and where a bus is in it."""

    def __init__(self):
        file = json.load(open(f"{REPO}/assets/vehicles/rounds.json"))
        about = file["rounds"]["bus"]
        unit = next(row for row in table("data/airport/ramp_units.tsv") if row["unit"] == "cobus")
        front, rear = float(unit["front axle"]), float(unit["rear axle"])
        self.time, self.long = float(about["time"]), about["long"]
        way = np.array(about["places"]).reshape(-1, 3)[:, :2]
        behind, pulled = ways.towed(way, front - rear)
        middle = behind - pulled * rear
        come, tick = np.array(about["come"]), file["tick"]
        # places and headings every quarter second
        self.ticks = int(round(self.time / TICK))
        metres = np.interp(np.arange(self.ticks) * TICK, np.arange(len(come) + 1) * tick, np.r_[come, come[0] + self.long]) / (self.long / len(way))
        loop = np.arange(len(way) + 1)
        turn = np.unwrap(np.arctan2(pulled[:, 0], pulled[:, 1]))
        turn = np.r_[turn, turn[-1] + np.angle(np.exp(1j * (turn[0] - turn[-1])))]
        self.middle = np.stack([np.interp(metres % len(way), loop, np.r_[middle[:, k], middle[0, k]]) for k in (0, 1)], 1)
        self.heading = np.interp(metres % len(way), loop, turn)
        self.stops = {halt["what"]: halt["from"] for halt in about["halts"]}
        self.leaves = {halt["what"]: halt["to"] for halt in about["halts"]}
        self.starts = [float(row["start"]) for row in table("assets/vehicles/movers.tsv") if row["units"] == "cobus"]

    def standing(self, stop):
        k = int((self.stops[stop] + 5) / TICK) % self.ticks
        return Axes(self.middle[k], float(np.degrees(self.heading[k])))


class Ride:
    """Places one after the other: second, aboard or not, place, heading, move."""

    def __init__(self, person, sex, size, pace, case):
        self.person, self.sex, self.size, self.pace, self.case = person, sex, size, pace, case
        self.rows = []

    def speed(self, move):
        return SPEED[move][self.sex] * self.size * self.pace

    def walk(self, now, places, move, frame=None, aboard=False):
        """Goes from place to place with rounded corners and returns when the last one is reached. The last place itself gets no row."""
        places = softened([np.array(p, float) for p in places])
        for here, there in zip(places, places[1:]):
            way = there[:2] - here[:2]
            self.rows.append([now, aboard, here, heading_of(way), move])
            now += np.linalg.norm(there - here) / self.speed(move)
        return now

    def stay(self, now, place, heading, move, aboard=False):
        self.rows.append([now, aboard, np.array(place, float), heading % 360, move])


def softened(places, cut=0.35):
    """Cuts corners off a way, so that nobody turns on the spot."""
    out = [places[0]]
    for before, corner, after in zip(places, places[1:], places[2:]):
        a, b = before - corner, after - corner
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        if la < 0.05 or lb < 0.05:
            continue
        if (a / la) @ (b / lb) > -0.95:
            out += [corner + a / la * min(cut, la * 0.4), corner + b / lb * min(cut, lb * 0.4)]
        else:
            out.append(corner)
    return out + [places[-1]]


def slope(x):
    """How high the steps of an escalator are above the hall's zero."""
    return np.interp(x, (FOOT, SLOPE, HEAD), (FLOOR, 0.25, UPSTAIRS))


# ---- the ways on the ground

def down_to_hall(ride, now, rng):
    """From the concourse over the walkway and down the escalator, to the foot of it. Returns when and where."""
    side = KEEP_RIGHT + rng.uniform(-0.3, 0.35)
    walk = ride.walking
    top = HALL.at(16.6, DOWN, UPSTAIRS)
    now = ride.walk(now, [WALKWAY.at(8.5, side, 4.10), WALKWAY.at(-9.3, side, 4.10), top, HALL.at(HEAD, DOWN, UPSTAIRS)], walk)
    way = np.hypot(HEAD - SLOPE, UPSTAIRS - 0.25)
    ride.stay(now, HALL.at(HEAD, DOWN, UPSTAIRS), HALL.heading - 90, ride.standing(rng))
    return now + way / SLOPE_SPEED


def up_from_hall(ride, now, place, rng):
    walk = ride.walking
    now = ride.walk(now, [*place, HALL.at(FOOT, UP, FLOOR), HALL.at(SLOPE, UP, 0.25)], walk)
    ride.stay(now, HALL.at(SLOPE, UP, 0.25), HALL.heading + 90, ride.standing(rng))
    now += np.hypot(HEAD - SLOPE, UPSTAIRS - 0.25) / SLOPE_SPEED
    side = -KEEP_RIGHT - rng.uniform(-0.3, 0.35)
    last = WALKWAY.at(8.5, side, 4.10)
    now = ride.walk(now, [HALL.at(HEAD, UP, UPSTAIRS), HALL.at(17.5, UP, UPSTAIRS), WALKWAY.at(-9.3, side, 4.10), last], walk)
    ride.stay(now, last, 0.0, "stand")
    return now


def doors(stop):
    """The openings that lie across from the front and the rear door of the bus: their middles, and the way out through them."""
    if stop.endswith("main"):
        side = 1 if stop == "on_main" else -1
        return {door: [HALL.at(x * side, y * side, FLOOR) for y in (5.9, 8.1)] for door, x in (("front", -OPENING), ("rear", OPENING))}
    middle = ON if stop == "on_satellite" else OFF
    return {door: [SATELLITE.at(-(middle + x), y, FLOOR) for y in (-0.9, 1.5)] for door, x in (("front", OPENING), ("rear", -OPENING))}


def get_in(ride, now, places, stop, door, spot, seat, rng):
    """From a place outside through a door of the bus to a place in it."""
    lane = rng.choice(LANES[door]) + rng.uniform(-0.04, 0.04)
    bus = BUS.standing(stop)
    height = (HALL if stop.endswith("main") else SATELLITE).height + FLOOR
    curb = np.array([*bus.at(CURBSIDE, lane)[:2], height])
    step = np.array([*bus.at(DOORWAY, lane)[:2], height + ABOARD - FLOOR])
    now = ride.walk(now, [*places, curb, step], ride.walking)
    aisle = [np.array([x, y, ABOARD]) for x, y in inside(lane, spot, seat)]
    now = ride.walk(now, [np.array([DOORWAY, lane, ABOARD]), *aisle], ride.walking, aboard=True)
    if seat:
        ride.rows.append([now, True, aisle[-1], 90.0 if spot[0] < 0 else 270.0, ride.sitting])
        now += 0.9
    ride.stay(now, [*spot, ABOARD + (SEAT_UP[ride.sex] if seat else 0.0)], ride.facing, ride.sitting if seat else ride.riding, True)
    return now


def get_out(ride, now, stop, door, spot, seat, rng):
    """From the place in the bus to the curb. Returns when, and the place."""
    lane = rng.choice(LANES[door]) + rng.uniform(-0.04, 0.04)
    bus = BUS.standing(stop)
    height = (HALL if stop.endswith("main") else SATELLITE).height + FLOOR
    aisle = [np.array([x, y, ABOARD]) for x, y in inside(lane, spot, seat)][::-1]
    if seat:
        ride.rows.append([now, True, np.array([*spot, ABOARD + SEAT_UP[ride.sex]]), ride.facing, ride.standing(rng)])
        now += 0.9
    now = ride.walk(now, [*aisle, np.array([DOORWAY, lane, ABOARD])], ride.walking, aboard=True)
    step = np.array([*bus.at(DOORWAY, lane)[:2], height + ABOARD - FLOOR])
    curb = np.array([*bus.at(CURBSIDE, lane)[:2], height])
    now = ride.walk(now, [step, curb], ride.walking)
    return now, curb


def inside(lane, spot, seat):
    """The corners of the way from a door lane to a place in the bus."""
    x, y = spot
    if seat:
        return [(-0.10, lane), (0.0, y + 0.35), (np.sign(x) * 0.42, y)]
    if abs(y - lane) < 0.45:
        return [(x, y)]
    return [(-0.10, lane), (-0.02, y), (x, y)] if abs(x) > 0.25 else [(-0.10, lane), (x, y)]


# ---- one passenger

def new_ride(rng, seat):
    person = str(rng.choice(SEATED if seat else PERSONS))
    ride = Ride(person, SEX[person], rng.uniform(0.95, 1.05), rng.uniform(0.92, 1.10), not seat and rng.random() < WITH_CASE)
    ride.walking = "pull" if ride.case else str(rng.choice(["walk2", "walk2", "walk3", "stroll", "walk"]))
    ride.riding = str(rng.choice(["wait", "waitlook"] if ride.case else ["stand", "shift", "look", "phone", "phone", "folded", "hips"]))
    ride.sitting = str(rng.choice(["sit", "sitcross"]))
    ride.standing = lambda r: str(r.choice(["wait", "waitlook"] if ride.case else ["stand", "shift", "look", "phone"]))
    return ride


def try_ride(rng, way, seat, spot, waits):
    """One passenger from door to door. `way` is out (to the satellite) or back."""
    ride = new_ride(rng, seat)
    on, off = ("on_main", "off_satellite") if way == "out" else ("on_satellite", "off_main")
    begins, ends = BUS.stops[on], BUS.stops[off]
    ends += BUS.time if ends < begins else 0.0
    door = "rear" if seat or spot[1] < 0.2 else "front"
    if rng.random() < 0.15 and not seat:
        door = "front" if door == "rear" else "rear"
    # faces in the bus: towards the middle, or along it
    ride.facing = (90.0 if spot[0] < 0 else 270.0) if seat else float(rng.choice([0, 180, 270 if spot[0] > 0 else 90])) + rng.uniform(-35, 35)
    out = doors(on)[door]
    if way == "out":
        arrives = down_to_hall(ride, 0.0, rng)
        foot = [HALL.at(SLOPE, DOWN, 0.25), HALL.at(FOOT, DOWN, FLOOR)]
        if waits:
            x = rng.uniform(-6.4, -2.6) if rng.random() < 0.7 else rng.uniform(2.6, 3.3) if rng.random() < 0.6 else rng.uniform(-0.35, 0.35)
            stands = HALL.at(x, rng.uniform(4.3, 6.4), FLOOR)
            there = ride.walk(arrives, [*foot, stands], ride.walking)
            ride.stay(there, stands, HALL.heading + rng.uniform(-60, 60), ride.standing(rng))
            goes = begins + OPEN + rng.uniform(0.0, 16.0)
            comes = goes - rng.uniform(5.0, 30.0)
            shift(ride, comes - there)
            get_in(ride, goes, [stands, *out], on, door, spot, seat, rng)
        else:
            goes = begins + rng.uniform(OPEN + 6, LAST_IN - 14)
            shift(ride, goes - arrives)
            get_in(ride, goes, [*foot, *out], on, door, spot, seat, rng)
    else:
        goes = begins + (OPEN + rng.uniform(0.0, 12.0) if waits else rng.uniform(OPEN + 10, LAST_IN))
        if rng.random() < 0.2:
            # a look at the telephone on the platform first
            stands = SATELLITE.at(-(ON + rng.choice([-1, 1]) * rng.uniform(3.2, 6.5)), rng.uniform(2.2, 5.6), FLOOR)
            there = ride.walk(goes, [*out, stands], ride.walking)
            ride.stay(there, stands, SATELLITE.heading + rng.uniform(-70, 70), "wait" if ride.case else "phone")
            goes = min(there + rng.uniform(8.0, 40.0), begins + LAST_IN)
            out = [stands]
        get_in(ride, goes, out, on, door, spot, seat, rng)
    leaves = ends + OPEN + rng.uniform(0.0, 26.0)
    door = "rear" if spot[1] < 0.2 else "front"
    now, curb = get_out(ride, leaves, off, door, spot, seat, rng)
    back = doors(off)[door][::-1]
    if way == "out":
        if rng.random() < 0.2:
            stands = SATELLITE.at(-(OFF + rng.choice([-1, 1]) * rng.uniform(3.2, 6.5)), rng.uniform(2.2, 5.6), FLOOR)
            now = ride.walk(now, [curb, stands], ride.walking)
            ride.stay(now, stands, SATELLITE.heading + rng.uniform(0, 360), "wait" if ride.case else str(rng.choice(["phone", "look", "stand"])))
            now += rng.uniform(6.0, 25.0)
            curb = stands
        now = ride.walk(now, [curb, *back], ride.walking)
        ride.stay(now, back[-1], 0.0, "stand")
    else:
        up_from_hall(ride, now, [curb, *back], rng)
    return ride


def shift(ride, seconds):
    for row in ride.rows:
        row[0] += seconds


# ---- keeping apart

def traced(ride, start):
    """Where somebody and the case are on the clock of all buses, on the ground, every quarter second of a round. Not there: NaN."""
    rows = ride.rows
    at = np.arange(np.ceil(rows[0][0] / TICK), np.floor(rows[-1][0] / TICK)) * TICK
    moments = np.array([row[0] for row in rows])
    k = np.clip(np.searchsorted(moments, at, side="right") - 1, 0, len(rows) - 2)
    place = np.array([row[2] for row in rows])
    aboard = np.array([row[1] for row in rows])
    share = ((at - moments[k]) / np.maximum(moments[k + 1] - moments[k], 1e-6))[:, None]
    n = np.round(at / TICK).astype(int) % BUS.ticks
    turn = BUS.heading[n]
    right, ahead = np.stack([np.cos(turn), -np.sin(turn)], 1), np.stack([np.sin(turn), np.cos(turn)], 1)

    def world(which):
        p = place[which]
        inside_ = BUS.middle[n] + right * p[:, :1] + ahead * p[:, 1:2]
        return np.where(aboard[which][:, None], np.c_[inside_, p[:, 2] - 13.4], p)

    here = world(k) * (1 - share) + world(k + 1) * share
    out = np.full((BUS.ticks, 6), np.nan)
    clock = np.round((at - start) / TICK).astype(int) % BUS.ticks
    out[clock, :3] = here
    if ride.case:
        heading = np.radians(np.array([row[3] for row in rows])[k]) + np.where(aboard[k], turn, 0.0)
        pulls = np.array([row[4] == "pull" for row in rows])[k][:, None]
        side, front = np.stack([np.cos(heading), -np.sin(heading)], 1), np.stack([np.sin(heading), np.cos(heading)], 1)
        out[clock, 3:5] = here[:, :2] + np.where(pulls, side * 0.25 - front * 0.6, side * 0.35 + front * 0.10)
        out[clock, 5] = here[:, 2]
    return out, set(n[aboard[k]])


def apart(trace, others):
    """True if nobody comes too close to anybody. All who are there at the same moment and on the same floor count."""
    here = ~np.isnan(trace[:, 0])
    mine = trace[here]
    for other in others:
        theirs = other[here]
        both = ~np.isnan(theirs[:, 0]) & (np.abs(mine[:, 2] - theirs[:, 2]) < 1.8)
        if not both.any():
            continue
        a, b = mine[both], theirs[both]
        if np.nanmin(np.hypot(*(a[:, :2] - b[:, :2]).T)) < NEAR_ABOARD:
            return False
        for p, q in ((a[:, 3:5], b[:, :2]), (a[:, :2], b[:, 3:5]), (a[:, 3:5], b[:, 3:5])):
            far = np.hypot(*(p - q).T)
            if (far < NEAR_CASE).any():
                return False
    return True


def fits_aboard(ride, spot):
    """A case must stand on the floor of the bus, not in its wall or a pole."""
    if not ride.case:
        return True
    turn = np.radians(ride.facing)
    x, y = np.array(spot) + np.array([np.cos(turn), -np.sin(turn)]) * 0.35 + np.array([np.sin(turn), np.cos(turn)]) * 0.10
    return abs(x) < (0.62 if y > 2.4 or y < -2.1 else 1.06) and y < 3.3 and min(np.hypot(x - a, y - b) for a, b in POLES) > 0.19


def main():
    riders, rides, traces = [], [], []
    tries = 0
    for number, start in enumerate(BUS.starts):
        for way in ("out", "back"):
            rng = np.random.default_rng([number, len(way), 11])
            count = int(rng.integers(RIDERS[0], RIDERS[1] + 1))
            seats = [SEATS[k] for k in rng.permutation(len(SEATS))[:int(rng.integers(1, 5))]]
            spots = [SPOTS[k] for k in rng.permutation(len(SPOTS))]
            places = [(spot, True) for spot in seats] + [(spot, False) for spot in spots]
            waiting, here = int(rng.integers(4, 7)), []
            for spot, seat in places:
                if len(here) == count:
                    break
                for _ in range(60):
                    tries += 1
                    ride = try_ride(rng, way, seat, spot, len(here) < waiting)
                    if not fits_aboard(ride, spot) or any(b[0] < a[0] - 1e-6 for a, b in zip(ride.rows, ride.rows[1:])):
                        continue
                    trace, _ = traced(ride, start)
                    if [r.person for r in here].count(ride.person) < 2 and apart(trace, traces):
                        here.append(ride)
                        traces.append(trace)
                        break
            for k, ride in enumerate(here):
                name = f"{number}{way[0]}{k:02d}"
                old = ride.person in ("man_b", "woman_c")
                riders.append([name, number, ride.person, rng.choice(TOPS), rng.choice(BOTTOMS), rng.choice(SHIRTS), rng.choice(GREY if old else HAIR),
                               rng.choice(CASES), f"{ride.size:.3f}", f"{ride.pace:.3f}"])
                for at, aboard, place, heading, move in ride.rows:
                    rides.append([name, f"{at:.2f}", int(aboard), *(f"{v:.3f}" for v in place), f"{heading:.1f}", move])
    write("riders", "Passengers of the bus to the satellite", ["who", "bus", "person", "top", "bottom", "accent", "hair", "extra", "size", "pace"], riders)
    write("rides", "Where each of them is, second by second of the bus's round. aboard: metres in the axes of the bus instead of the ground's",
          ["who", "at [s]", "aboard", "east or right [m]", "north or ahead [m]", "height or up [m]", "heading [deg]", "move"], rides)
    print(len(riders), "passengers,", len(rides), "places,", tries, "tries")


def write(name, about, head, rows):
    with open(f"{REPO}/assets/people/{name}.tsv", "w") as file:
        print(f"# {about}. Made by tools/people/place_riders.py; do not edit.", file=file)
        for row in [head] + rows:
            print(*row, sep="\t", file=file)


def place_of(name):
    row = next(row for row in table("data/airport/bus_stations.tsv") if row["place"] == name)
    return Axes((float(row["east"]), float(row["north"])), float(row["heading"]), float(row["height"]))


SPEED = {row["move"]: {"male": float(row["speed man"]), "female": float(row["speed woman"])} for row in table("assets/people/moves.tsv")}
SEX = {row["person"]: row["sex"] for row in table("assets/people/people.tsv")}
BUS = Bus()
HALL, WALKWAY, SATELLITE = place_of("hall"), place_of("walkway"), place_of("satellite")
WALKWAY.height += 1.335
main()
