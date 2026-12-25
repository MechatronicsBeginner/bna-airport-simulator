"""Lays out the gates with flights: what stands there all the time, and the way of every vehicle that comes to the aircraft and leaves again.

place_vehicles.py calls it. Places are metres behind the nose of a 737 at its stand (`back`, the wall is at -9.7) and to its right (`side`).
Headings count from the aircraft's own, so 180 looks from the wall towards the tail, and -90 looks at the aircraft from its right.

Everything waits outside the ground that aircraft pass over: near the wall beside the nose, or in the strip between the wing tips of two stands.
  front loader  waits at the wall and turns to the front hold
  rear loader   waits in the strip, drives on through it and turns to the rear hold
  rear train    waits in the strip behind the loader. It turns round behind the aircraft, so that its carts stand at the loader, goes on
                round into the strip and backs up to where it was
  fuel truck    straight ahead until it stands before the right wing, or at other gates
  catering      waits beside the stand and drives straight to the front galley
  push tug      waits before the nose with its bar, rolls the last metres to the nose wheel, and comes home from where it let go
When each of them drives stands in data/ops/gate_jobs.tsv. Each way is checked against everything that can be there at that time.
"""
import json
import math

import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union

import ways

STEP = 0.5
# metres from a vehicle's middle to its rear axle, which follows the way, to the eye that pulls it, and to its own hook
REAR = {"belt_loader": 1.28, "belt_loader_front": 1.28, "fuel_truck": 2.55, "catering_truck": 2.25, "tug": 0.88, "pushback": 1.42}
HOOK, EYE, CART_HOOK = -1.56, 2.50, -1.75
MARGIN = 0.2
# where each vehicle works
FRONT_LOADER, REAR_LOADER, CATERING, FUEL = (8.76, 4.9), (28.17, 4.8), (5.19, 6.2), 13.5
# the carts that always stand at the front loader: behind the nose, and how far to the right
FRONT_TRAIN = ((("tug", -0.6), ("cart", 3.68), ("cart_empty", 8.04), ("cart", 12.4)), 12.8)
FRONT_CARTS = ((("cart", 9.95), ("cart_empty", 14.31)), 12.6)
POWER_UNIT = (-1.8, 4.7)
# the reel of the fuel truck: ahead of its middle and to its right
REEL = (2.29, 1.54)
# lanes to try, the best first: metres to the right of the aircraft
FRONT_LANES = (9.5, 9.3, 9.0, 8.7)
FRONT_WAITS = (-4.9, -4.2, -3.4, -2.4, -1.4, -0.6, 0.2, 1.0)
STRIPS = (20.0, 19.6, 20.4, 19.2, 20.8, 18.8, 21.3, 18.4, 22.0, 22.8, 23.6)
FUEL_LANES = (16.3, 16.0, 16.8, 17.4)
CATERING_WAITS = (17.0, 16.4, 17.6, 15.6, 18.4)
# where the rear loader waits, by its middle, and the ways of the train: where it turns towards the aircraft and away from it, and how far to
# the right it stands at the loader
LOADER_WAITS = (23.9, 23.0, 22.0, 21.0, 20.0, 18.0, 16.0)
TURNS = ((37.6, 30.6), (36.6, 30.6), (38.6, 30.6), (40.0, 31.0), (35.6, 30.2))
TRAIN_SIDES = (12.5, 13.0, 12.0)
OVAL = 3.4  # the tightest bend that a tug with carts drives here
# the push tug: where it waits and where it stands when its bar is on the nose wheel, the middle of the bar ahead of its own, metres between
# its middle and the nose wheel, how far it backs away when it has let go, and its bend
TUG_WAITS, TUG_WORKS, BAR, TUG_AHEAD, BACKS_OFF, TUG_BEND = (-6.2, -5.9, -5.6, -5.3, -5.0, -4.7), -3.5, 4.95, 7.7, 6.0, 5.2
# from where it backs into its place: straight ahead of that, and then a bend to one side
SHUNTS = tuple((ahead, side) for ahead in (2.0, 4.0, 6.0, 9.0, 12.0, 16.0, 20.0, 25.0) for side in (-1, 1))


class Things:
    """Shapes among which somebody looks for a way. They are prepared, because some have thousands of corners and are asked very often."""

    def __init__(self, shapes):
        self.tree = shapely.STRtree(shapes)
        shapely.prepare(self.tree.geometries)

    def touch(self, shapes):
        """Whether any of some shapes touches any of these."""
        shapes = np.atleast_1d(shapes)
        asks, answers = self.tree.query(shapes)
        return bool(shapely.intersects(self.tree.geometries[answers], shapes[asks]).any())


class Way:
    """What one job brings to the aircraft: units one behind the other, and where each is at every STEP metres of the first one's way."""

    def __init__(self, job, units, poses, there, closed, backs=None):
        # `there`: the metre where it stands at the aircraft. A closed way goes on from there to the beginning, others go back the way they
        # came. `backs`: the stretches that it drives backwards, as pairs of poses
        self.job, self.units, self.poses, self.there, self.closed, self.backs = job, units, poses, there, closed, backs or []

    def shapes(self, kit, margin, start=0, stop=None):
        return np.concatenate([kit.footprints(unit, row[start:stop], margin) for unit, row in zip(self.units, self.poses)])

    def at(self, kit, index, margin=0.0):
        return unary_union([kit.footprint(unit, *row[index][:2], row[index][2], margin) for unit, row in zip(self.units, self.poses)])

    def swept(self, kit, margin=MARGIN):
        return unary_union(self.shapes(kit, margin))


def driven(kind, way):
    """The places of a vehicle whose rear axle follows a way: east, north, heading."""
    ahead = ways.ahead(way)
    return np.c_[way + ahead * REAR[kind], np.degrees(np.arctan2(ahead[:, 0], ahead[:, 1])) % 360]


def pulled(hooks, reach):
    """The places of a cart whose eye follows the hook in front of it. At first it stands straight behind it."""
    first = hooks[1] - hooks[0]
    behind, out = hooks[0] - first / np.hypot(*first) * reach, np.empty((len(hooks), 3))
    for i, front in enumerate(hooks):
        pull = (front - behind) / np.hypot(*(front - behind))
        behind = front - pull * reach
        out[i] = (*behind, np.degrees(np.arctan2(*pull)) % 360)
    return out


def hook_of(poses, behind):
    turn = np.radians(poses[:, 2])
    return poses[:, :2] + np.c_[np.sin(turn), np.cos(turn)] * behind


class Gates:
    def __init__(self, kit, ramp, stands):
        """`kit` is place_vehicles.py with its footprints and hoses, `stands` are the gates with flights."""
        self.kit, self.ramp, self.stands = kit, ramp, stands
        self.ways, self.things, self.missing = {}, {}, {}
        self.fuel = {}
        # where the push tug of each gate waits, its ways home, the shapes of what always stands at that gate, and all ground that it uses
        self.waits, self.homes, self.placed, self.ground = {}, {}, {}, {}
        # how many shapes and places there were before a gate was laid out
        self.before = {}

    def trucks(self, stand, fuel):
        """Where the fuel truck or the catering truck can come from."""
        if fuel:
            return [self.straight(stand, "fuel_truck", "fuel_truck", (waits, lane), (FUEL, lane)) for lane in FUEL_LANES for waits in (-4.3, -3.5, -2.0)]
        return [self.straight(stand, "catering_truck", "catering", (CATERING[0], waits), CATERING) for waits in CATERING_WAITS]

    def stand_still(self, stand, rng):
        """The carts beside the front loader and the machine for power stay where they are."""
        kit, ramp = self.kit, self.ramp
        train, side = FRONT_TRAIN if self.fuel[stand.gate] else FRONT_CARTS
        for kind, back in train:
            if not ramp.put(kind, stand.at(back, side) + rng.uniform(-1, 1, 2) * 0.04, stand.heading + rng.uniform(-1, 1), kit.colour_of(kind, rng), margin=-0.12):
                kit.say("  no room at", stand.gate, "for", kind, back, side)
        for kind, spot, turn in (("power_unit", POWER_UNIT, 180), ("extinguisher_cart", (-6.4, 3.3), 160 + rng.uniform(-20, 20))):
            if not ramp.put(kind, stand.at(*spot), stand.heading + turn, kit.colour_of(kind, rng), margin=0.0):
                kit.say("  no room at", stand.gate, "for", kind)
        for back in TUG_WAITS:
            shape = ramp.fits("pushback", stand.at(back, 0.0), stand.heading + 180, 0.0)
            if shape is not None:
                self.waits[stand.gate] = back
                ramp.taken.append(shape)
                break
        else:
            kit.say("  no room at", stand.gate, "for the push tug")

    def free(self, stand, way):
        """Whether nothing is in the way that always stands there, and no other aircraft can come by."""
        for unit, row in zip(way.units, way.poses):
            height = self.kit.SIZES[unit][2]
            shapes = self.kit.footprints(unit, row, MARGIN)
            if self.tree.touch(shapes):
                return False
            if any(self.ramp.sweeps.hits(shape, stand.gate) or not self.ramp.obstacles.free(shape, height) for shape in shapes):
                return False
        # it waits where its own aircraft does not come by either
        return not self.ramp.sweeps.hits(way.at(self.kit, 0, MARGIN))

    def keeps_off(self, stand, way):
        """Not into its own aircraft, except where the vehicle is lower than the part above it. The last metre may touch: it has bumpers."""
        top = max(self.kit.SIZES[unit][2] for unit in way.units)
        parts = [part for part, clear in stand.aircraft() if top > clear]
        shapes = way.shapes(self.kit, 0.1, 0, None if way.closed else -3)
        return not any(shapely.intersects(shapes, part).any() for part in parts)

    def turns_in(self, stand, kind, job, spot, lane, begin, radius):
        """Away from the wall along a lane, then a right turn towards the aircraft, until the middle stands at the spot."""
        corners = [(begin - REAR[kind], lane), (spot[0], lane), (spot[0], spot[1] + REAR[kind])]
        way = ways.rounded([stand.at(b, s) for b, s in corners], [0, radius, 0], STEP)
        return Way(job, [kind], [driven(kind, way)], (len(way) - 1) * STEP, False)

    def straight(self, stand, kind, job, start, stop):
        """Straight ahead from one place of its middle to another."""
        a, b = stand.at(*start), stand.at(*stop)
        ahead = (b - a) / np.hypot(*(b - a))
        way = ways.evened(np.array([a, b]) - ahead * REAR[kind], STEP)
        return Way(job, [kind], [driven(kind, way)], (len(way) - 1) * STEP, False)

    def train(self, stand, strip, waits, side, carts, turns):
        """The rear train. It waits in the strip with the tug's middle at `waits` and looks away from the wall."""
        far, near = turns
        radius, bend = (strip - side) / 2, np.linspace(0, math.pi, 41)[1:]
        on = near + len(carts) * 4.3 + 0.6  # here all its carts are in the strip again
        line = [(waits - REAR["tug"], strip), (far, strip)]
        line += [(far + radius * math.sin(a), strip - radius * (1 - math.cos(a))) for a in bend]
        line += [(near, side)]
        line += [(near - radius * math.sin(a), side + radius * (1 - math.cos(a))) for a in bend]
        line += [(on, strip)]
        way = ways.evened(np.array([stand.at(b, s) for b, s in line]), STEP)
        rows = [driven("tug", way)]
        hooks = hook_of(rows[0], HOOK)
        for _ in carts:
            rows.append(pulled(hooks, EYE))
            hooks = hook_of(rows[-1], CART_HOOK)
        # backwards to where it was, as straight as it stands there
        count = max(int(round((on + REAR["tug"] - waits) / STEP)), 1)
        share = np.linspace(0, 1, count + 1)[1:, None]
        rows = [np.vstack([row, np.c_[row[-1, :2] + (row[0, :2] - row[-1, :2]) * share, np.full(count, row[0, 2])]]) for row in rows]
        there = ways.nearest(rows[0][:, :2], stand.at(near + 0.9, side))
        return Way("rear_train", ["tug", *carts], rows, there * STEP, True, [(len(way) - 1, len(rows[0]) - 1)])

    def ways_home(self, stand, bridges, pushes):
        """How the push tug comes back from each place where it lets go: away from the aircraft, round to the stand, and backwards into its place.
        The bridge of its own gate waits by then. `pushes` holds the nose wheel and the aircraft's heading at the end of each push."""
        kit, wall = self.kit, stand.heading + 180
        own = {id(shape) for shape in self.ground[stand.gate]}
        # everything that stands, the ways of the vehicles at other gates, and the aircraft that may stand there
        still = [shape for shape in self.ramp.taken[self.first:] if id(shape) not in own] + self.placed[stand.gate]
        still += [way.at(kit, 0, 0.2) for way in self.ways[stand.gate].values()]
        for other in self.stands:
            if other is not stand:
                still += [part for part, _ in other.aircraft()]
        top = kit.SIZES["pushback"][2] + self.ramp.obstacles.SPARE
        still += [shape for bridge in bridges.values() for low, shape in bridge.below((0.0,) if bridge.gate == stand.gate else bridge.shares(9)) if low < top]
        tree, out = Things(still), []
        into = []
        for ahead, side in SHUNTS:
            a = stand.at(self.waits[stand.gate] - REAR["pushback"], 0.0)
            into.append(ways.turned((*a, math.radians(wall)), [(0, ahead), (side, TUG_BEND * math.pi / 2)], TUG_BEND, STEP))
        for nose_wheel, heading in pushes:
            ahead = np.array([math.sin(heading), math.cos(heading)])
            middle = nose_wheel + ahead * TUG_AHEAD
            off = np.linspace(0, BACKS_OFF, int(BACKS_OFF / STEP) + 1)
            first = np.c_[middle + ahead * off[:, None], np.full(len(off), math.degrees(heading) + 180)]
            rear = first[-1, :2] + ahead * REAR["pushback"]
            found = []
            for shunt in into:
                last = driven("pushback", shunt)[::-1]
                goal = (*shunt[-1], math.radians(last[0, 2]))
                for way in ways.shortest((*rear, heading + math.pi), goal, TUG_BEND, STEP):
                    if len(way) > 6:
                        poses = np.vstack([first, driven("pushback", ways.evened(way, STEP)), last])
                        found.append((len(poses), len(first) - 1, len(poses) - len(last), poses))
            for _, off_at, shunts_at, poses in sorted(found, key=lambda one: one[0]):
                turn = np.radians(poses[:, 2])
                bar = np.c_[poses[:, :2] + np.c_[np.sin(turn), np.cos(turn)] * BAR, poses[:, 2]]
                way = Way("home", ["pushback", "towbar"], [poses, bar], 0.0, True, [(0, off_at), (shunts_at, len(poses) - 1)])
                if self.clear(way, tree):
                    out.append(way)
                    break
            else:
                kit.say("  no way home for the push tug of", stand.gate, "from", *(round(v) for v in nose_wheel))
        self.homes[stand.gate] = out

    def tug_comes(self, stand):
        """The last metres of the push tug to the nose wheel."""
        far = TUG_WORKS - self.waits[stand.gate]
        backs = np.linspace(self.waits[stand.gate], TUG_WORKS, max(int(round(far / STEP)), 1) + 1)
        rows = [np.array([[*stand.at(back + ahead, 0.0), stand.heading + 180] for back in backs]) for ahead in (0.0, BAR)]
        return Way("tug", ["pushback", "towbar"], rows, (len(backs) - 1) * STEP, False)

    def clear(self, way, tree):
        """Whether nothing of a tree of shapes and no building is in the way. Two poses are half a metre apart, so every second one is enough.
        Bridges must be among the shapes."""
        for unit, row in zip(way.units, way.poses):
            shapes = self.kit.footprints(unit, row[::2], 0.1)
            if tree.touch(shapes) or not all(self.ramp.obstacles.free(shape, self.kit.SIZES[unit][2], False) for shape in shapes):
                return False
        return True

    def find_ways(self, stand):
        """All ways of one gate, or as many as there is room for."""
        kit, found, fuel = self.kit, {}, self.fuel[stand.gate]
        self.tree = Things(self.ramp.taken)

        def first(options, fits=lambda way: True):
            for way in options:
                if fits(way) and self.keeps_off(stand, way) and self.free(stand, way):
                    found[way.job] = way
                    return True
            return False

        first(self.turns_in(stand, "belt_loader_front", "front_loader", FRONT_LOADER, lane, waits, lane - 6.2) for waits in FRONT_WAITS for lane in FRONT_LANES)
        for strip in STRIPS:
            if first(self.turns_in(stand, "belt_loader", "rear_loader", REAR_LOADER, strip, waits, radius) for waits in LOADER_WAITS for radius in (4.0, 3.4)):
                loader = found["rear_loader"]
                rests, drives, works = loader.at(kit, 0, 0.15), loader.swept(kit, 0.1), loader.at(kit, -1, 0.1)
                behind = (loader.poses[0][0, :2] - stand.nose) @ -stand.ahead - 4.06 - 1.56 - 0.45
                # the loader drives while the train waits, and the train drives while the loader stands at the hold
                if first((self.train(stand, strip, behind, side, carts, turns) for carts in (("cart_empty", "cart"), ("cart",)) for turns in TURNS for side in TRAIN_SIDES
                          if strip - side >= 2 * OVAL),
                         lambda way: not any(way.at(kit, 0).intersects(shape) for shape in (rests, drives)) and not shapely.intersects(way.shapes(kit, 0.1), works).any()):
                    break
        others = [way.swept(kit, 0.1) for job, way in found.items() if job != "front_loader"]
        if "front_loader" in found:
            # it has come before the truck does and drives back when the truck is gone
            loader = found["front_loader"]
            drives, others = loader.swept(kit, 0.1), others + [loader.at(kit, -1, 0.1)]
        else:
            drives = Polygon()
        first(self.trucks(stand, fuel), lambda way: not (way.swept(kit, 0.1) if fuel else way.at(kit, 0)).intersects(drives)
              and not any(way.swept(kit, 0.05).intersects(shape) for shape in others))
        self.ways[stand.gate] = found
        self.missing[stand.gate] = [job for job in ("front_loader", "rear_loader", "rear_train", "fuel_truck" if fuel else "catering") if job not in found]
        self.ramp.taken += [way.swept(kit) for way in found.values()]

    def lay_things(self, stand, rng):
        """What only appears during its job, because somebody puts it there by hand: chocks, cones and the cable."""
        kit, out = self.kit, []
        for state, kind, back, side, turn, _, spread, swing, *_, job in kit.table("data/airport/turnaround.tsv"):
            if state != "flight":
                continue
            heading = stand.heading + float(turn) + rng.uniform(-1, 1) * float(swing)
            # a cone in the lane of a vehicle goes closer to the wing tip
            for closer in (0.0, 0.3, 0.6, 0.9, 1.2, 1.5):
                spot = stand.at(float(back), float(side) - math.copysign(closer, float(side))) + rng.uniform(-1, 1, 2) * float(spread)
                if kind != "cone" or not self.tree.touch(kit.footprint(kind, *spot, heading, 0.05)):
                    out.append((job, kind, spot, heading))
                    break
        return out

    def lay_out(self, bridges, pushes):
        self.first = len(self.ramp.taken)
        for number, stand in enumerate(self.stands):
            # every second gate is one where aircraft get fuel, at the others they get meals. If its truck finds no room, the other one may
            wanted = number % 2 == 0
            if not self.arrange(stand, wanted) and not self.arrange(stand, not wanted):
                self.arrange(stand, wanted)
        self.tree = Things(self.ramp.taken)
        for stand in self.stands:
            if stand.gate in self.waits:
                self.ways_home(stand, bridges, pushes[stand.gate])
            rng, found = self.chance(stand, 53), self.ways[stand.gate]
            self.things[stand.gate] = self.lay_things(stand, rng)
            self.kit.hoses.append((stand.gate, "air", self.kit.air_hose(stand, bridges[stand.gate], rng)))
            if "fuel_truck" in found:
                truck = found["fuel_truck"].poses[0][-1]
                turn = math.radians(truck[2])
                ahead = np.array([math.sin(turn), math.cos(turn)])
                away = truck[:2] + ahead * REEL[0] + np.array([ahead[1], -ahead[0]]) * REEL[1] - stand.nose
                self.kit.hoses.append((stand.gate, "fuel", self.kit.fuel_hose(stand, (-away @ stand.ahead, away @ stand.right))))
        for gate, jobs in self.missing.items():
            if jobs:
                self.kit.say("  no way at", gate, "for", ", ".join(jobs))

    def arrange(self, stand, fuel):
        """Lays out one gate, instead of what was there before. Returns whether its truck finds a way."""
        taken, placed = self.before.setdefault(stand.gate, (len(self.ramp.taken), len(self.kit.places)))
        del self.ramp.taken[taken:], self.kit.places[placed:]
        self.fuel[stand.gate] = fuel
        self.waits.pop(stand.gate, None)
        self.stand_still(stand, self.chance(stand, 97))
        self.placed[stand.gate] = self.ramp.taken[taken:]
        if stand.gate in self.waits:
            self.placed[stand.gate].pop()
        self.find_ways(stand)
        self.ground[stand.gate] = self.ramp.taken[taken:]
        return not {"fuel_truck", "catering"} & set(self.missing[stand.gate])

    @staticmethod
    def chance(stand, seed):
        return np.random.default_rng(sum(map(ord, stand.gate)) * seed)

    def write(self, path):
        """For every unit its model, paint and age, and for every STEP metres east, north, height, heading, and how much it climbs a metre."""
        kit, out = self.kit, {}

        def number(x):
            return round(float(x), 3)

        def row_of(way, looks):
            units = []
            for (unit, poses), (colour, age) in zip(zip(way.units, way.poses), looks):
                turn = np.radians(poses[:, 2])
                ahead = np.c_[np.sin(turn), np.cos(turn)]
                climb = (kit.ground(poses[:, :2] + ahead) - kit.ground(poses[:, :2] - ahead)) / 2
                units.append({"model": unit, "colour": colour, "age": age,
                              "poses": [number(x) for x in np.c_[poses[:, :2], kit.ground(poses[:, :2]), poses[:, 2] % 360, climb].ravel()]})
            return {"job": way.job, "there": way.there, "backs": [[a * STEP, b * STEP] for a, b in way.backs], "closed": way.closed, "units": units}

        for stand in self.stands:
            rng, homes = self.chance(stand, 31), []
            looks = lambda way: [(kit.colour_of(unit, rng), round(rng.uniform(0.2, 0.8), 2)) for unit in way.units]  # noqa: E731
            rows = [row_of(way, looks(way)) for way in self.ways[stand.gate].values()]
            if stand.gate in self.waits:
                tug = self.tug_comes(stand)
                look = looks(tug)
                rows.append(row_of(tug, look))
                homes = [row_of(way, look) for way in self.homes[stand.gate]]
            things = [{"job": job, "model": kind, "place": [*map(number, spot), number(kit.ground(spot)[0]), number(heading % 360)]}
                      for job, kind, spot, heading in self.things[stand.gate]]
            out[stand.gate] = {"ways": rows, "homes": homes, "things": things}
        with open(path.replace("assets/vehicles/service.json", "data/ops/gate_offers.tsv"), "w") as file:
            print("# Which vehicles have room to come to an aircraft at each gate with flights. Made by tools/vehicles/place_vehicles.py; do not edit.", file=file)
            print("gate", "vehicles", sep="\t", file=file)
            for gate, about in out.items():
                print(gate, " ".join(row["job"] for row in about["ways"]), sep="\t", file=file)
        with open(path, "w") as file:
            json.dump({"about": "What comes and goes with the flights at each gate. Made by tools/vehicles/place_vehicles.py; do not edit. A pose on a "
                                "way: east [m], north [m], height [m], heading [deg], climb [m/m]; one every `step` metres.",
                       "step": STEP, "gates": out}, file, separators=(",", ":"))
