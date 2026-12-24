"""Splits the outside walls of concourses B and C into finished pieces from the workshop (tools/workshop/models/concourse.py).

The laser scan shows bays of 30 feet, a roof 28 feet above the ramp, and closed blocks as wide as a house where the jet bridges dock. An
aerial photo shows which bays have windows, on both sides of concourse B and on one wall of C. The other walls follow the same pattern.
Used by build_buildings.py, which writes the rows into assets/buildings/walls.tsv. Concourse D has its upper floor from tools/terminal and
only the ramp level in such pieces.
"""
import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from solid import polygons

# the middle of the map's outline of the terminal is drawn by tools/terminal, what lies outside of it are the concourses
HALL = Polygon([(690, 838), (722, 900), (745, 945), (790, 955), (835, 925), (900, 760), (915, 660), (880, 615),
                (800, 610), (770, 662), (728, 800)])
# the chart's west wall between concourses B and C lies further out than the map's outline
WEST_HALL = Polygon([(682.5, 856.3), (748.0, 645.0), (772, 662), (750, 760), (728, 858), (705, 868)])
HALL_ROOF = unary_union([HALL, WEST_HALL])
# the gates T1 to T6 along that west wall have walls like the concourses, up to the height of theirs
WEST_GATES = Polygon([(682.5, 856.3), (748.0, 645.0), (757.5, 648.0), (692.0, 859.3)])
# closed in autumn 2025 and taken down since; the new one opens in 2028
CONCOURSE_A = box(745, 900, 910, 1260)

BAY, SHORT = 9.144, 3.048
ROOF, TOP, UPPER_FLOOR = 8.65, 9.30, 4.10
# concourse C stands a little higher above the ramp
RISE_OF_C = 0.55
# blocks that stand out from the wall are closed from the ground up; at an outer corner a wall is closed this far as well
BLOCK, SIDE, CORNER = 20.0, 8.0, 5.2
LEAST_END = 1.2
PAINT = (0.90, 0.89, 0.865)
# concourse D: the ramp level's zero, and the floor of its lounges above that, where the jet bridges dock
D_FLOOR, D_DECK = -12.69, 4.4
# where the first corner of a wall is, the start of its first whole bay, and which bays have windows (W) or closed panels (P)
SEEN = [
    ((699.7, 876.2), 0.0, "WWWWW"), ((643.6, 900.1), 1.77, "PPPWW"), ((585.3, 925.5), 4.11, "PPWW"),
    ((529.9, 922.2), None, "WWWW"), ((583.2, 899.4), None, "WWW"), ((620.6, 884.0), 2.6, "WW"), ((651.1, 870.3), None, "WWWWW"),
    ((785.4, 633.3), 4.5, "WWPP"),
]
# seen on the roofs in the aerial photo: pale covers of the joints between two parts of the building, and skylights with the direction
# they run in: ten by five metres each, or round ones with their radius
JOINTS = [((600.6, 917.4), (593.1, 895.6)), ((668.3, 888.7), (660.0, 867.3)), ((748.0, 641.0), (770.0, 628.0))]
SKYLIGHTS = [((566.7, 919.2), (0.92, -0.39)), ((583.6, 911.9), (0.92, -0.39)), ((625.5, 893.5), (0.92, -0.39)), ((642.6, 886.7), (0.92, -0.39)),
             ((752.0, 622.0), (0.64, 0.77)), ((742.0, 607.0), (0.64, 0.77)), ((711.0, 560.0), (0.64, 0.77)), ((727.0, 453.0), (0.79, -0.61)),
             ((775.0, 411.0), (0.79, -0.61)), ((789.0, 399.0), (0.79, -0.61))]
DOMES = [((702.0, 544.0), 3.0), ((713.0, 465.0), 3.0), ((682.0, 501.0), 4.6)]
MEMBRANE = (0.27, 0.325, 0.33)
UNDER = ("bay_doors", "bay_store", "bay_hall", "bay_doors", "bay_plant", "bay_store", "bay_doors", "bay_hall")


def pieces(outline):
    """The concourses in the map's outline of the terminal, without the one that was taken down, and the gates along the west wall."""
    found = polygons(unary_union([outline.buffer(0), WEST_HALL]).difference(HALL_ROOF))
    # without the slivers where two outlines nearly touch
    found = [q for p in found for q in polygons(p.buffer(-0.2, join_style="mitre").buffer(0.2, join_style="mitre"))]
    found = [p for p in found if p.area > 60 and not CONCOURSE_A.contains(p.centroid)]
    return [*found, max(polygons(WEST_GATES.difference(unary_union(found))), key=lambda p: p.area)]


def inside(shape):
    """What hides the walls of one of these pieces: the rest of the terminal."""
    return unary_union([HALL_ROOF, WEST_GATES]).difference(shape.buffer(0.01))


def corners(shape):
    """The outline without corners that hardly turn, counterclockwise."""
    ring = np.array(shape.exterior.coords[:-1])
    if not shape.exterior.is_ccw:
        ring = ring[::-1]
    while True:
        before, after = ring - np.roll(ring, 1, 0), np.roll(ring, -1, 0) - ring
        long = np.minimum(np.linalg.norm(before, axis=1), np.linalg.norm(after, axis=1))
        turn = np.abs(before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0]) / np.maximum(
            np.linalg.norm(before, axis=1) * np.linalg.norm(after, axis=1), 1e-9)
        weak = np.where((turn < 0.10) | (long < 0.4))[0]
        if len(weak) == 0 or len(ring) < 5:
            return ring
        ring = np.delete(ring, weak[turn[weak].argmin()], 0)


def walls(shape, hidden):
    """Every wall with its first corner, direction, length and what its two corners are: 1 points outwards, -1 inwards."""
    ring = corners(shape)
    step = np.roll(ring, -1, 0) - ring
    before = np.roll(step, 1, 0)
    kind = np.where(before[:, 0] * step[:, 1] - before[:, 1] * step[:, 0] > 0, 1, -1)
    for i in range(len(ring)):
        length = float(np.linalg.norm(step[i]))
        if hidden.distance(Point(ring[i] + step[i] / 2)) < 0.4:
            continue
        yield ring[i], step[i] / length, length, int(kind[i]), int(kind[(i + 1) % len(ring)])


def is_block(length, first, last):
    return first == 1 and last == 1 and length < BLOCK


def fronts(shape, hidden):
    """Both corners of every block front, where the jet bridges dock."""
    return [(at, at + way * length) for at, way, length, first, last in walls(shape, hidden) if is_block(length, first, last)]


def dress(shape, floor, rise, hidden, ground, rng):
    """Rows for walls.tsv: piece, east, north, height, heading in degrees, stretch, red, green, blue, age."""
    rows = []

    def put(piece, at, way, middle, wide, own, height):
        spot = at + way * middle
        heading = np.degrees(np.arctan2(way[1], -way[0])) % 360
        tone = rng.uniform(0.965, 1.0)
        rows.append((piece, *spot, height, heading, wide / own, *(c * tone for c in PAINT), rng.uniform(0.30, 0.60)))

    def closed(at, way, start, end, door):
        """Closed wall from the ground up, in pieces of about ten feet."""
        count = max(1, round((end - start) / SHORT))
        wide = (end - start) / count
        for k in range(count):
            here = door and k == min(1, count - 1) and wide > 2.4
            put("wall_door" if here else "wall_full", at, way, start + wide * (k + 0.5), wide, SHORT, floor + rise)

    for at, way, length, first, last in walls(shape, hidden):
        out = np.array([way[1], -way[0]])
        low = CORNER if first == 1 else 0.0
        high = length - (CORNER if last == 1 else 0.0)
        seen = next(((offset, bays) for spot, offset, bays in SEEN if np.linalg.norm(at - spot) < 2.0), None)
        if is_block(length, first, last) or length < SIDE or high - low < BAY + 2 * LEAST_END:
            closed(at, way, 0.0, length, is_block(length, first, last) and length > 7.0)
            continue
        count = int((high - low - 2 * LEAST_END) // BAY)
        begin = low + (high - low - count * BAY) / 2
        if seen:
            bays = seen[1][:count] if seen[0] is None else seen[1]
            if seen[0] is None:
                begin = low + (high - low - len(bays) * BAY) / 2
            else:
                begin = seen[0]
        else:
            # windows stand in groups of two or three
            bays, group = "", int(rng.integers(1, 4))
            while len(bays) < count:
                bays += "W" * group + "P"
                group = int(rng.integers(2, 4))
            bays = bays[:count]
        for start, end in ((0.0, low), (high, length)):
            if end - start > 0.1:
                closed(at, way, start, end, False)
        close = begin + len(bays) * BAY
        for start, end, piece in ((low, begin, "bay_last"), (close, high, "bay_first")):
            if end - start < 0.05:
                continue
            count = max(1, round((end - start) / SHORT))
            for k in range(count):
                wide = (end - start) / count
                put("wall_end", at, way, start + wide * (k + 0.5), wide, SHORT, floor + rise)
            middle = (start + end) / 2
            put(piece, at, way, middle, end - start, SHORT, ground(at + way * middle + out * 0.5))
        turn = int(rng.integers(len(UNDER)))
        for k, bay in enumerate(bays):
            middle = begin + BAY * (k + 0.5)
            put("wall_window" if bay == "W" else "wall_panel", at, way, middle, BAY, BAY, floor + rise)
            put(UNDER[(turn + k) % len(UNDER)], at, way, middle, BAY, BAY, ground(at + way * middle + out * 0.5))
    return rows


def is_newest(shape):
    """Concourse D begins south-east of the hall."""
    return shape.centroid.x > 880 and shape.centroid.y < 700


def ramp_level(shape, hidden, towards_ramp, ground, rng):
    """The ramp level of concourse D: rows for walls.tsv, and the stretches with a plain wall instead, each as its two ends."""
    rows, plain = [], []
    for at, way, length, _, _ in walls(shape, hidden):
        out = np.array([way[1], -way[0]])
        count = int((length - 2 * LEAST_END) // BAY) if towards_ramp(at + way * length / 2, out) else 0
        if count < 2:
            plain.append((at, at + way * length))
            continue
        begin = (length - count * BAY) / 2
        turn = int(rng.integers(len(UNDER)))
        parts = [("bay_last", 0.0, begin), ("bay_first", length - begin, length)]
        parts += [(UNDER[(turn + k) % len(UNDER)], begin + k * BAY, begin + (k + 1) * BAY) for k in range(count)]
        for piece, start, end in parts:
            spot = at + way * (start + end) / 2
            tone = rng.uniform(0.965, 1.0)
            own = BAY if end - start > SHORT * 2 else SHORT
            heading = np.degrees(np.arctan2(way[1], -way[0])) % 360
            rows.append((piece, *spot, ground(spot + out * 0.5), heading, (end - start) / own, *(c * tone for c in PAINT), rng.uniform(0.25, 0.5)))
    return rows, plain


def shell(shape, rows):
    """What closes the building behind its pieces: the middle of the ramp level, set back behind the bays and round the baggage halls."""
    core = shape.buffer(-4.75, join_style="mitre")
    for row in rows:
        if row[0] == "bay_hall":
            turn = np.radians(row[4])
            out, side = np.array([np.sin(turn), np.cos(turn)]), np.array([np.cos(turn), -np.sin(turn)])
            middle = np.array(row[1:3])
            core = core.difference(Polygon([middle + side * a - out * b for a, b in ((-3.75, 4.0), (3.75, 4.0), (3.75, 10.8), (-3.75, 10.8))]))
    return [part for part in polygons(core) if part.area > 1.0]
