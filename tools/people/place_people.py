"""Works out who stands and walks where: data/airport/crew.tsv at every gate, as the vehicles there allow it.

    python -I tools/people/place_people.py REPOSITORY

Run it after tools/vehicles/place_vehicles.py. Writes to assets/people:
    crew.tsv     one row for each person: who, colours, size
    rounds.tsv   the places each of them goes to one after the other, and what happens there
    belts.tsv    the conveyor belts that loaders put bags on, from the low end to the hold
"""
import csv
import json
import sys

import numpy as np
from scipy import ndimage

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


def main():
    crew, rounds, belts = [], [], []
    jobs = {}
    for row in table("data/airport/crew.tsv"):
        jobs.setdefault((row["state"], row["who"]), []).append(row)
    ramp, doors = table("assets/vehicles/ramp.tsv"), {}
    for row in table("assets/vehicles/doors.tsv"):
        doors.setdefault(row["gate"], set()).add(row["door"])
    parked = {row["gate"]: row["apu"] == "1" for row in table("data/airport/parked.tsv")}
    for gate, axes in stands():
        rng = np.random.default_rng(sum(map(ord, gate)) * 53 + 7)
        state = "idle" if gate not in parked else "leaving" if parked[gate] else "loading"
        around = vehicles(axes, ramp)
        here = set(doors.get(gate, ())) | set(around)
        vest = ORANGE if rng.random() < 0.25 else LIME
        jackets = rng.choice(JACKETS, 2, replace=False)
        trousers = rng.choice(TROUSERS)
        faces = list(rng.permutation(ALL))
        for (when, who), steps in jobs.items():
            if when != state:
                continue
            first = steps[0]
            if rng.random() > float(first["chance"]) or first["needs"] != "-" and first["needs"] not in here:
                continue
            here.add(who)
            job = who.split("_")[0]
            # the same face should not meet itself at one gate
            person = next((f for f in faces if f in JOBS[job]), None) or str(rng.choice(JOBS[job]))
            if person in faces:
                faces.remove(person)
                faces.append(person)
            name = f"{gate}:{who}"
            off = rng.uniform(-1, 1, 2) * float(first["spread"])
            colour = ORANGE if job == "fueler" else vest
            cut = str(rng.choice(jackets))
            if job == "pilot":
                cut, trousers_, colour = "14161d", "14161d", LIME
            else:
                trousers_ = trousers
            crew.append([name, person, cut, trousers_, colour, rng.choice(HAIR), rng.choice(HATS), f"{rng.uniform(0.95, 1.05):.3f}",
                         f"{rng.uniform(0.94, 1.06):.3f}", f"{rng.uniform(0, 60):.2f}"])
            for step in steps:
                own = axes if step["on"] == "-" else around[step["on"]]
                spot = own.at(float(step["back"]), float(step["side"])) + off
                height = (ground(spot) if own.height is None else own.height) + float(step["up"])
                rounds.append([name, f"{spot[0]:.3f}", f"{spot[1]:.3f}", f"{height:.3f}", f"{(own.heading + float(step['turn'])) % 360:.1f}",
                               step["move"], step["for"], step["by"]])
            if job == "loader":
                right, low, high = BELTS[BELT_OF[first["needs"]]]
                loader = around[BELT_OF[first["needs"]]]
                ends = []
                for back, up in ((BELT_HALF, low), (-BELT_HALF, high)):
                    e, n = loader.at(back, right)
                    ends += [f"{e:.3f}", f"{n:.3f}", f"{loader.height + up:.3f}"]
                belts.append([name] + ends)
    write("crew", "The people who work at the gates", ["who", "person", "top", "bottom", "accent", "hair", "extra", "size", "pace", "ahead [s]"], crew)
    write("rounds", "Where each of them goes and what happens there", ["who", "east [m]", "north [m]", "height [m]", "heading [deg]", "move", "for [s]", "by"],
          rounds)
    write("belts", "Conveyor belts from the low end to the hold", ["who", "east [m]", "north [m]", "height [m]", "to east [m]", "to north [m]",
                                                                  "to height [m]"], belts)
    print(len(crew), "people,", len(rounds), "places,", len(belts), "belts")


def write(name, about, head, rows):
    with open(f"{REPO}/assets/people/{name}.tsv", "w") as file:
        print(f"# {about}. Made by tools/people/place_people.py; do not edit.", file=file)
        for row in [head] + rows:
            print(*row, sep="\t", file=file)


main()
