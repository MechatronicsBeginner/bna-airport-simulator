"""Puts the finished pieces of tools/workshop/models/bus_station.py together to the two stops of the bus to the satellite.

Run: python -I place_stations.py REPOSITORY
Reads data/airport/bus_stations.tsv (where the stops are). The raised road at the satellite belongs to the building there
(tools/terminal/satellite.py). Writes assets/buildings/stations.tsv, one piece a line. The leaves of sliding doors know at which stop of
the bus's round they open, and how far they slide.
"""
import json
import sys

import numpy as np

REPO = sys.argv[1]
WALL_TONE = (0.90, 0.885, 0.86, 0.22)
METAL = (0.9, 0.9, 0.9, 0.18)
BUS_PAINT = (0.86, 0.87, 0.87, 0.12)
# measures of the pieces
BAY, SECTION, WALL, EDGE, OVER, DOOR_TRACK = 4.6, 7.75, 7.0, 10.67, 11.15, 0.095
FLOOR, UPPER, LEVEL = 0.18, 1.335, 4.10
LEAF = 0.85
# along the satellite's wall: where the middle of a bus stands that lets people out, and in; seats; where buses wait and which way they look
OFF, ON = 117.4, 151.4
DOORS_BEHIND = 2.01  # the middle between the two doors of a bus lies so far behind its own middle
SEATS = (128.0, 134.4, 140.8)
CANOPY, FASCIA = 5.705, 3.785
PARKED = ((-48.2, -0.1), (-40.8, 0.6), (-49.5, -12.1), (-45.6, -15.7))
PARKED_WAY = 184.3
BUS_TAIL = 6.19


def table(path):
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/{path}") if not line.startswith("#")]
    names = [column.split(" [")[0] for column in lines[0]]
    return [dict(zip(names, line)) for line in lines[1:]]


def ground(east, north):
    grid = json.load(open(f"{REPO}/assets/ground/height_near.json"))
    heights = np.fromfile(f"{REPO}/assets/ground/height_near.r16", "<u2").reshape(grid["count"], -1)
    row, column = (grid["north"] - north) / grid["step"], (east - grid["west"]) / grid["step"]
    j, i = int(row), int(column)
    around = heights[j: j + 2, i: i + 2] * grid["scale"] + grid["offset"]
    return float(np.array([j + 1 - row, row - j]) @ around @ np.array([i + 1 - column, column - i]))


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

    def put(self, piece, x=0.0, y=0.0, turn=0.0, up=0.0, stretch=1.0, tone=METAL, stop="-", slide=0.0):
        east, north = self.at(x, y)
        rows.append((piece, f"{east:.3f}", f"{north:.3f}", f"{self.height + up:.3f}", f"{(self.heading + turn) % 360:.3f}", f"{stretch:.4f}",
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
    """Places along the wall count the way the buses go, which is to the left of who looks out. The platform is this place's zero height."""
    for s, name, stop in ((OFF, "stop_sign_on", "off_satellite"), (ON, "stop_sign_off", "on_satellite")):
        across = DOORS_BEHIND - s
        place.put("dock_door", across, up=-LEVEL, tone=WALL_TONE)
        doors(place, across, 0.20, 0.0, 0.0, stop)
        place.put(name, across, CANOPY, up=FASCIA)
    for s in SEATS:
        place.put("stop_bench", -s, 0.95)
    # the buses that nobody drives stand beside the ramp, each with a charger at its tail
    turn = PARKED_WAY - place.heading
    way = np.radians(turn)
    for s, y in PARKED:
        middle = np.array([-s, y])
        charger = middle - np.array([np.sin(way), np.cos(way)]) * (BUS_TAIL + 1.0)
        place.put("cobus", *middle, turn, ground(*place.at(*middle)) - place.height, tone=BUS_PAINT)
        place.put("dock_charger", *charger, turn, ground(*place.at(*charger)) - place.height)


rows = []
places = {row["place"]: Place(row) for row in table("data/airport/bus_stations.tsv")}
hall(places["hall"])
places["walkway"].put("stop_bridge", up=UPPER, tone=WALL_TONE)
lobby(places["lobby"])
satellite(places["satellite"])
with open(f"{REPO}/assets/buildings/stations.tsv", "w") as file:
    file.write("# The pieces of the two bus stops. A piece is drawn `stretch` times as long as it was made.\n"
               "# Leaves of doors slide along their x while a bus stands at that stop. Made by tools/ground/place_stations.py; do not edit.\n")
    file.write("piece\teast [m]\tnorth [m]\theight [m]\theading [deg]\tstretch [-]\tred [-]\tgreen [-]\tblue [-]\tage [-]\tstop\tslide [m]\n")
    file.writelines("\t".join(row) + "\n" for row in rows)
print(len(rows), "pieces")
