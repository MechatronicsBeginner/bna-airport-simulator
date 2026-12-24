"""Puts the finished pieces of tools/workshop/models/bus_station.py together to the two stops of the bus to the satellite.

Run: python -I place_stations.py REPOSITORY
Reads data/airport/bus_stations.tsv (where the stops are) and bus_ramp.tsv (how high the raised lane lies).
Writes assets/buildings/stations.tsv, one piece a line. Pieces of a sloping road rise along their length. The leaves of sliding doors know
at which stop of the bus's round they open, and how far they slide.
"""
import json
import sys

import numpy as np

REPO = sys.argv[1]
WALL_TONE = (0.90, 0.885, 0.86, 0.22)
METAL = (0.9, 0.9, 0.9, 0.18)
# measures of the pieces
BAY, SECTION, WALL, EDGE, OVER, DOOR_TRACK = 4.6, 7.75, 7.0, 10.67, 11.15, 0.095
FLOOR, UPPER, LEVEL = 0.18, 1.335, 4.10
LEAF = 0.85
# along the satellite's wall: foot of the ramp up, platform from and to, foot of the ramp down
RAMP_UP, FIRST, LAST, RAMP_DOWN = 40.0, 95.0, 157.0, 215.0
OFF, ON = FIRST + 1.5 * SECTION, FIRST + 5.5 * SECTION


def table(path):
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/{path}") if not line.startswith("#")]
    names = [column.split(" [")[0] for column in lines[0]]
    return [dict(zip(names, line)) for line in lines[1:]]


def ground(east, north):
    grid = json.load(open(f"{REPO}/assets/ground/height_near.json"))
    heights = np.fromfile(f"{REPO}/assets/ground/height_near.r16", "<u2").reshape(grid["count"], -1)
    row, column = round((grid["north"] - north) / grid["step"]), round((east - grid["west"]) / grid["step"])
    return heights[row, column] * grid["scale"] + grid["offset"]


class Place:
    """Axes at a stop: x to the right of who looks out, y outwards."""

    def __init__(self, row):
        self.spot = np.array([float(row["east"]), float(row["north"])])
        self.height, self.heading = float(row["height"]), float(row["heading"])
        turn = np.radians(self.heading)
        self.out = np.array([np.sin(turn), np.cos(turn)])
        self.right = np.array([np.cos(turn), -np.sin(turn)])

    def at(self, x, y):
        return self.spot + self.right * x + self.out * y

    def put(self, piece, x=0.0, y=0.0, turn=0.0, up=0.0, stretch=1.0, rise=0.0, tone=METAL, stop="-", slide=0.0):
        east, north = self.at(x, y)
        rows.append((piece, f"{east:.3f}", f"{north:.3f}", f"{self.height + up:.3f}", f"{(self.heading + turn) % 360:.3f}", f"{stretch:.4f}", f"{rise:.5f}",
                     *(f"{c:.3f}" for c in tone), stop, f"{slide:.3f}"))


def doors(place, x, y, turn, up, stop):
    """Two openings beside each other. Each has two leaves that slide away from the middle, the inner one twice as far."""
    side = np.cos(np.radians(turn))
    for s in (-1, 1):
        for k, (middle, track) in enumerate(((1.765, 0.0), (0.915, 0.05))):
            place.put("stop_leaf", x + side * s * middle, y + side * (DOOR_TRACK + track), turn, up, stop=stop, slide=s * LEAF * (k + 1))


def hall(place):
    first, last = -3.5 * BAY, 3.5 * BAY
    for turn, stop, sign in ((0.0, "on_main", "stop_sign_on"), (180.0, "off_main", "stop_sign_off")):
        side = 1 if turn == 0.0 else -1
        for k in range(-3, 4):
            place.put("stop_glass" if k else "stop_door", k * BAY, 0.0, turn, tone=WALL_TONE)
        doors(place, 0.0, side * WALL, turn, FLOOR, stop)
        place.put(sign, 0.0, side * OVER, turn, 4.03)
        place.put("stop_cap", last + 0.05, 0.0, turn)
        for x in (-9.2, -4.6):
            place.put("stop_bench", x, side * 3.1, turn, FLOOR)
        # what closes the ground floor under the upper room
        for k in range(2):
            place.put("stop_low", last + 3.85 * (k + 0.5), side * WALL, turn, stretch=3.85 / BAY, tone=WALL_TONE)
        for k in range(4):
            place.put("stop_upper", 6.9 + 4.225 * (k + 0.5), side * WALL, turn, UPPER, 4.225 / BAY)
    place.put("stop_end", first, 0.0, -90.0)
    for k in range(3):
        place.put("stop_low_door" if k == 1 else "stop_low", 23.8, (k - 1) * 14 / 3, 90.0, stretch=14 / 3 / BAY, tone=WALL_TONE)
        place.put("stop_upper", 23.8, (k - 1) * 14 / 3, 90.0, UPPER, 14 / 3 / BAY)
        place.put("stop_upper", 6.9, (k - 1) * 14 / 3, -90.0, UPPER, 14 / 3 / BAY)
    place.put("stop_tower", 15.35, 0.0, 0.0, UPPER)
    place.put("stop_stairs", 3.9, -1.0, 0.0, FLOOR)


def lobby(place):
    place.put("stop_lobby", up=UPPER, tone=WALL_TONE)
    for x in (-2.1, 2.1):
        place.put("stop_upper", x, 5.4, 0.0, UPPER, 4.2 / BAY)
    for s in (-1, 1):
        place.put("stop_upper", s * 4.2, 2.7, s * 90.0, UPPER, 5.4 / BAY)


def satellite(place):
    """Places along the wall count the way the buses go, which is to the left of who looks out."""
    count = round((LAST - FIRST) / SECTION)
    for k in range(count):
        s = FIRST + SECTION * (k + 0.5)
        place.put("dock_deck", -s, tone=WALL_TONE)
        place.put("dock_canopy", -s)
        busy = abs(s - OFF) < 1 or abs(s - ON) < 1
        place.put("dock_door" if busy else "dock_front", -s, up=FLOOR - LEVEL, tone=WALL_TONE)
    for start, stop in ((RAMP_UP, FIRST), (RAMP_DOWN, LAST)):
        foot = ground(*place.at(-start, 8.0)) - place.height
        parts = round(abs(stop - start) / SECTION)
        for k in range(parts):
            share = (k + 0.5) / parts
            place.put("dock_ramp", -(start + (stop - start) * share), up=foot * (1 - share), stretch=abs(stop - start) / parts / SECTION,
                      rise=foot / (stop - start), tone=WALL_TONE)
    place.put("dock_end", -FIRST, 2.92, 90.0, tone=WALL_TONE)
    place.put("dock_end", -LAST, 2.92, -90.0, tone=WALL_TONE)
    for s, name, stop in ((OFF, "stop_sign_on", "off_satellite"), (ON, "stop_sign_off", "on_satellite")):
        doors(place, -s, 0.20, 0.0, FLOOR, stop)
        place.put(name, -s, 8.41, up=4.68)
    middle = (OFF + ON) / 2
    for y in (2.1, 5.2):
        place.put("dock_queue", -middle, y - 0.2, 90.0, FLOOR)
    for s in (middle - 5.2, middle + 5.2, LAST - 4.0):
        place.put("stop_bench", -s, 0.95, up=FLOOR)
    for s in (104.0, 117.0, 130.0, 143.0):
        place.put("dock_charger", -s, 13.15, 180.0)


rows = []
places = {row["place"]: Place(row) for row in table("data/airport/bus_stations.tsv")}
hall(places["hall"])
places["walkway"].put("stop_bridge", up=UPPER, tone=WALL_TONE)
lobby(places["lobby"])
satellite(places["satellite"])
with open(f"{REPO}/assets/buildings/stations.tsv", "w") as file:
    file.write("# The pieces of the two bus stops. A piece is drawn `stretch` times as long as it was made and climbs `rise` metres a metre along its own x.\n"
               "# Leaves of doors slide along their x while a bus stands at that stop. Made by tools/ground/place_stations.py; do not edit.\n")
    file.write("piece\teast [m]\tnorth [m]\theight [m]\theading [deg]\tstretch [-]\trise [-]\tred [-]\tgreen [-]\tblue [-]\tage [-]\tstop\tslide [m]\n")
    file.writelines("\t".join(row) + "\n" for row in rows)
print(len(rows), "pieces")
