"""Plans the vehicles that drive on the ramp, so that they come round again and again and never meet.

Run after build_height.py: python -I plan_traffic.py REPOSITORY
Reads data/airport/: ramp_roads, ramp_rounds, ramp_units, ramp_movers and bus_ramp, and the sizes of the finished models.
Writes:
  assets/vehicles/rounds.json  every round: places one metre apart with their heights, how far a vehicle has come after every half second,
                               and when it stands at which stop
  assets/vehicles/movers.tsv   who drives which round and where on it they are at the beginning
Every round lasts a multiple of three minutes, the time between two buses. So whoever meets once would meet again and again, and it is
enough to compare rounds modulo that time.
"""
import json
import math
import sys

import numpy as np
from scipy import ndimage as nd

HERE, REPO = __file__.rsplit("/", 1)[0], sys.argv[1]
sys.path.insert(0, HERE)
import ways  # noqa: E402

LANE = 3.7          # width of a lane, m
BEAT = 180          # every round lasts a multiple of this, s
FASTEST = 6.7       # 15 mph, a common limit on ramps
GAIN, LOSS = 0.9, 0.8  # how fast vehicles speed up and slow down, m/s2
ASIDE = 1.0         # the most they are pressed sideways in bends, m/s2
TICK = 0.5          # between two times in rounds.json, s
PAINTS = "white black grey silver red blue brown yellow company lime green".split()  # as in VehicleModels.PAINTS
CARTS = ("grey", "company", "silver")
FOLLOWING, CROSSING, PASSING = 4.0, 4.5, 0.6  # free metres between vehicles one behind the other, across each other's way, side by side


def say(*words):
    print(*words, flush=True)


def table(path):
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/{path}") if line.strip() and not line.startswith("#")]
    names = [name.split(" [")[0] for name in lines[0]]
    return [dict(zip(names, line)) for line in lines[1:]]


def number(cell, otherwise=0.0):
    return float(cell) if cell else otherwise


def height_map(name):
    about = json.load(open(f"{REPO}/assets/ground/height_{name}.json"))
    return about, np.fromfile(f"{REPO}/assets/ground/height_{name}.r16", "<u2").reshape(about["count"], -1) * about["scale"] + about["offset"]


NEAR = height_map("near")


def ground(points):
    about, heights = NEAR
    points = np.atleast_2d(points)
    return nd.map_coordinates(heights, [(about["north"] - points[:, 1]) / about["step"], (points[:, 0] - about["west"]) / about["step"]], order=1)


def read_roads():
    """The middle line of every road."""
    corners = {}
    for row in table("data/airport/ramp_roads.tsv"):
        corners.setdefault(row["road"], []).append([float(row["east"]), float(row["north"]), number(row["radius"])])
    return {name: ways.rounded(np.array(rows)[:, :2], np.array(rows)[:, 2]) for name, rows in corners.items()}


def raised(way):
    """Heights along a closed way: the ground, or the raised lane at the satellite."""
    up = ground(way)
    rows = table("data/airport/bus_ramp.tsv")
    lane = np.array([[float(r["east"]), float(r["north"])] for r in rows])
    top = np.array([number(r["height"], np.nan) for r in rows])
    top = np.where(np.isnan(top), ground(lane), top)
    run = np.r_[0.0, np.cumsum(np.hypot(*np.diff(lane, axis=0).T))]
    fine = np.linspace(0.0, run[-1], int(run[-1] / 0.25))
    spots = np.c_[np.interp(fine, run, lane[:, 0]), np.interp(fine, run, lane[:, 1])]
    for i, spot in enumerate(way):
        away = np.hypot(*(spots - spot).T)
        k = int(np.argmin(away))
        if away[k] < 1.0:
            up[i] = np.interp(fine[k], run, top)
    return nd.gaussian_filter1d(up, 2.0 / ways.STEP, mode="wrap")


class Round:
    def __init__(self, name, rows, roads, buses):
        self.name = name
        self.buses = buses
        pieces, k = [], 0
        while k < len(rows):
            road, last = rows[k]["road"], k
            while last + 1 < len(rows) and rows[last + 1]["road"] == road:
                last += 1
            some = rows[k: last + 1]
            spots = np.array([[float(r["east"]), float(r["north"])] for r in some])
            if road:
                a, b = ways.nearest(roads[road], spots[0]), ways.nearest(roads[road], spots[-1])
                line = roads[road][a: b + 1] if a < b else roads[road][b: a + 1][::-1]
                pieces.append(ways.beside(line, LANE / 2))
            else:
                pieces.append(ways.rounded(spots, [number(r["radius"]) for r in some]))
            k = last + 1
        self.way = ways.closed(pieces)
        self.long = len(self.way) * np.hypot(*(self.way[1] - self.way[0]))
        self.step = self.long / len(self.way)
        self.stops = []
        for row in rows:
            if row["stop"]:
                spot = np.array([float(row["east"]), float(row["north"])])
                at = ways.nearest(self.way, spot)
                if np.hypot(*(self.way[at] - spot)) > 2.0:
                    sys.exit(f"the stop of {name} at {spot} is off its way")
                self.stops.append([at, float(row["stop"]), row["what"]])
        self.drive()

    def drive(self):
        """How fast it goes everywhere, and from that how long the round takes."""
        count = len(self.way)
        most = np.minimum(FASTEST, np.sqrt(ASIDE / np.maximum(np.abs(ways.bends(self.way)), 1e-4)))
        most = nd.minimum_filter1d(most, 3, mode="wrap")
        speed = most.copy()
        for at, _, _ in self.stops:
            speed[at] = 0.0
        for _ in range(2):
            for i in range(count):
                speed[i] = min(speed[i], math.sqrt(speed[i - 1] ** 2 + 2 * GAIN * self.step))
            for i in range(count - 1, -1, -1):
                speed[i] = min(speed[i], math.sqrt(speed[(i + 1) % count] ** 2 + 2 * LOSS * self.step))
        moving = 2 * self.step / (speed + np.roll(speed, -1))
        natural = moving.sum() + sum(stop[1] for stop in self.stops)
        # a bus comes every three minutes, so their number makes the round's time
        self.time = max(math.ceil(natural / BEAT - 1e-6), self.buses) * BEAT
        spare = self.time - natural
        if self.buses:
            for stop in self.stops:
                stop[1] += spare / len(self.stops)
        else:
            # what would be too long a wait is spread over the whole way
            wait = min(spare, 20.0 * len(self.stops))
            for stop in self.stops:
                stop[1] += wait / len(self.stops)
            moving *= 1 + (spare - wait) / moving.sum()
        clock, now, waits = [], 0.0, {at: long for at, long, _ in self.stops}
        self.halts = []
        for i in range(count):
            clock.append((now, i * self.step))
            if i in waits:
                self.halts.append((now, now + waits[i], next(what for at, _, what in self.stops if at == i)))
                now += waits[i]
                clock.append((now, i * self.step))
            now += moving[i]
        clock.append((now, self.long))
        clock = np.array(clock)
        self.come = np.interp(np.arange(0, self.time / TICK) * TICK, clock[:, 0], clock[:, 1])
        self.mean = self.long / (moving.sum())
        say(f"{self.name}: {self.long:.0f} m in {self.time} s, {self.mean:.1f} m/s on the way, halts", [f"{b - a:.0f} s {what}" for a, b, what in self.halts])


class Train:
    """A vehicle and what it pulls, on one round: outline points of all its parts for every place of the front axle."""
    def __init__(self, way, units, about, sizes):
        spots, looks, wide = [], [], []
        line, leading = way, True
        for unit in units:
            row, (front, back, left, right) = about[unit], sizes[unit]
            if leading:
                reach = float(row["front axle"]) - float(row["rear axle"])
                behind, pull = ways.towed(line, reach)
                zero = behind - pull * float(row["rear axle"])
            else:
                behind, pull = ways.towed(line, float(row["eye"]))
                zero = behind
            half = max(left, right)
            along = np.linspace(-back + half * 0.6, front - half * 0.6, max(int((front + back) / 1.2), 2))
            for a in along:
                spots.append(zero + pull * a)
                looks.append(pull)
                wide.append(half)
            if row["hook"]:
                line = zero + pull * float(row["hook"])
            leading = False
        self.spots, self.looks, self.wide = np.stack(spots, 1), np.stack(looks, 1), np.array(wide)


def at_times(one_round, train):
    """The train's outline at every second of its round."""
    seconds = one_round.come[:: int(1 / TICK)] / one_round.step
    i = np.floor(seconds).astype(int) % len(one_round.way)
    return train.spots[i], train.looks[i], train.wide


def clashes(a, b, ta, tb):
    """For every shift of one train against the other whether they ever come too close."""
    common = math.gcd(ta, tb)
    bad = np.zeros(common, bool)
    far = np.hypot(a[0][:, None, 0, 0] - b[0][None, :, 0, 0], a[0][:, None, 0, 1] - b[0][None, :, 0, 1])
    i, j = np.nonzero(far < 50.0)
    shift = (i - j) % common
    for some in np.array_split(np.arange(len(i)), max(len(i) // 20000, 1)):
        p, q = a[0][i[some]], b[0][j[some]]
        gap = np.hypot(p[:, :, None, 0] - q[:, None, :, 0], p[:, :, None, 1] - q[:, None, :, 1]) - a[2][None, :, None] - b[2][None, None, :]
        same = np.einsum("nik,njk->nij", a[1][i[some]], b[1][j[some]])
        need = np.where(same > 0.8, FOLLOWING, np.where(same < -0.8, PASSING, CROSSING))
        bad[shift[some][(gap < need).any(axis=(1, 2))]] = True
    return bad


def find_starts(movers, rounds, outlines):
    """A moment at which each one starts, such that nobody ever comes too close to another."""
    kinds = sorted({(m["round"], m["units"]) for m in movers})
    known = {}
    for i, a in enumerate(kinds):
        for b in kinds[i:]:
            bad = clashes(outlines[a], outlines[b], rounds[a[0]].time, rounds[b[0]].time)
            known[a, b] = bad
            known[b, a] = np.roll(bad[::-1], 1)
    rng = np.random.default_rng(7)
    buses = [k for k, m in enumerate(movers) if m["round"] == "bus"]
    others = [k for k in range(len(movers)) if k not in buses]
    best = None
    for attempt in range(400):
        start = {k: n * BEAT for n, k in enumerate(buses)}
        order = list(rng.permutation(others))
        for k in order:
            me = (movers[k]["round"], movers[k]["units"])
            time = rounds[me[0]].time
            free = np.ones(time, bool)
            for other, begun in start.items():
                bad = known[me, (movers[other]["round"], movers[other]["units"])]
                free &= ~bad[(np.arange(time) - begun) % len(bad)]
            if not free.any():
                break
            # as far as can be from the others of the same round
            same = [begun for other, begun in start.items() if movers[other]["round"] == me[0]]
            apart = np.min([np.abs((np.arange(time) - s + time / 2) % time - time / 2) for s in same], axis=0) if same else rng.random(time)
            start[k] = int(np.argmax(np.where(free, apart + rng.random(time) * 30, -1)))
        if best is None or len(start) > len(best):
            best = start
        if len(best) == len(movers):
            say("starting times found after", attempt + 1, "tries")
            return best
    missing = [movers[k]["units"] + " on " + movers[k]["round"] for k in range(len(movers)) if k not in best]
    sys.exit(f"no free moment for: {missing}")


def main():
    roads = read_roads()
    rows = {}
    for row in table("data/airport/ramp_rounds.tsv"):
        rows.setdefault(row["round"], []).append(row)
    movers = table("data/airport/ramp_movers.tsv")
    rounds = {name: Round(name, some, roads, sum(m["round"] == name == "bus" for m in movers)) for name, some in rows.items()}
    about = {row["unit"]: row for row in table("data/airport/ramp_units.tsv")}
    sizes = {row["model"]: [float(row[k]) for k in ("front", "back", "left", "right")] for row in table("assets/kit/sizes.tsv")}
    outlines = {}
    for mover in movers:
        key = (mover["round"], mover["units"])
        if key not in outlines:
            one = rounds[key[0]]
            outlines[key] = at_times(one, Train(one.way, key[1].split(","), about, sizes))
    start = find_starts(movers, rounds, outlines)
    found = {}
    for name, one in rounds.items():
        # one place a metre is enough, because the game bends the way smoothly between them
        way = ways.evened(np.vstack([one.way, one.way[:1]]), 1.0)[:-1]
        scale = one.long / len(way)
        up = np.interp(np.arange(len(way)) * scale, np.arange(len(one.way) + 1) * one.step, np.r_[raised(one.way), raised(one.way)[0]])
        found[name] = {"time": one.time, "long": round(one.long, 3), "places": np.round(np.c_[way, up], 3).ravel().tolist(),
                       "come": np.round(one.come, 2).tolist(), "halts": [{"from": round(a, 2), "to": round(b, 2), "what": what} for a, b, what in one.halts]}
    with open(f"{REPO}/assets/vehicles/rounds.json", "w") as file:
        json.dump({"about": "Rounds of vehicles on the ramp: east, north and height of places a metre apart, metres come after every half second, and halts "
                            "in seconds. Made by tools/vehicles/plan_traffic.py; do not edit.", "tick": TICK, "rounds": found}, file, separators=(",", ":"))
    with open(f"{REPO}/assets/vehicles/movers.tsv", "w") as file:
        file.write("# Vehicles that drive on the ramp, and how many seconds of their round lie behind them at the beginning. Made by tools/vehicles/plan_traffic.py; do not edit.\n")
        file.write("round\tstart [s]\tunits\tpaints\tage\tdriver\n")
        rng = np.random.default_rng(3)
        for k, mover in enumerate(movers):
            # all carts of a train belong to the same company
            paints = [PAINTS.index(mover["colour"] if n == 0 else CARTS[k % len(CARTS)]) for n in range(len(mover["units"].split(",")))]
            age = 0.12 if mover["round"] == "bus" else rng.uniform(0.25, 0.75)
            file.write(f"{mover['round']}\t{start[k]}\t{mover['units']}\t{','.join(map(str, paints))}\t{age:.2f}\t{mover['driver']}\n")
    if len(sys.argv) > 2:
        np.savez(sys.argv[2], **{name: one.way for name, one in rounds.items()}, **{f"road_{n}": w for n, w in roads.items()})
    say(len(movers), "movers")


main()
