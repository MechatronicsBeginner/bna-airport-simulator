"""Concourse D: the wing of 2020, its extension of 2025 and the round hall at its end.

The laser scan of 2022 shows the wing: a high roof over the gates, a lower strip with the machines behind it, and a block that is higher still.
The extension is newer than the scan, so it repeats the wing's section; the round hall follows the outline on the airport's map.
"""
import json

import halls  # noqa: I001  (tells Python where concourse.py lies)
import concourse as pier
import numpy as np
from big import Big, joints, polygons, unit
from frame import BLACK, CLEAR_GLASS, DARK_GREY, GREY, LIGHT_GREY, STEEL, WHITE, WOOD, terrain
from halls import HERE, plant
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

FLOOR = pier.D_FLOOR
DECK = FLOOR + pier.D_DECK
HIGH, LOW, BLOCK = FLOOR + 13.4, FLOOR + 10.4, FLOOR + 16.8  # roofs over the gates, over the strip behind them, over the blocks
BACK = [(911.5, 655.5), (974.1, 601.5)], [(1001.9, 576.9), (1031.6, 550.9)], [(1043.9, 510.9), (1112.0, 451.3), (1116.9, 396.4)], [(1113.7, 352.7), (1090.5, 270.5)]
STRIP = 9.8
BLOCKS = (Polygon([(952.7, 577.2), (978.0, 605.9), (1006.0, 581.5), (979.7, 553.0)]),
          Polygon([(1082.4, 394.2), (1122.3, 396.7), (1119.7, 350.7), (1082.4, 361.1)]))
ROUND, RADIUS = np.array([1067.0, 248.0]), 30.9
PANEL = (0.76, 0.77, 0.77)
ROOFING = (0.80, 0.80, 0.78)
EAVES = 1.6


def shape_of():
    """The outline of the whole concourse, with the round hall as a regular ring."""
    items = json.load(open(HERE.parents[1] / "data/airport/buildings.json"))["items"]
    newer = next(Polygon(np.array(item["points"]).reshape(-1, 2)).buffer(0) for item in items if item["id"] == "b3367")
    wing = next(p for p in halls.finished()[0] if pier.is_newest(p))
    round_ = Point(ROUND).buffer(RADIUS, quad_segs=10)
    whole = unary_union([wing.buffer(0.1, join_style="mitre"), newer.buffer(0.1, join_style="mitre"), round_])
    return max(polygons(whole.buffer(1.5, join_style="mitre").buffer(-1.6, join_style="mitre").simplify(0.12)), key=lambda p: p.area), round_


def towards_ramp(middle, out):
    """The gates lie on the south-west side of the wing and on the west side of the extension."""
    if np.hypot(*(middle - ROUND)) < RADIUS + 1.0:
        return False
    return out @ np.array([-0.66, -0.75]) > 0.5 if middle[1] > 505 else out[0] < -0.5


def docks():
    """Where the jet bridges meet the wall."""
    rows = [line.rstrip("\n").split("\t") for line in open(HERE.parents[1] / "assets/buildings/bridges.tsv") if not line.startswith("#")]
    return [np.array([float(row[1]), float(row[2])]) for row in rows[1:] if row[0].startswith("D")]


def parts(whole, round_):
    """Outline, height of the roof, and kind of every part with a roof of its own. None overlaps another."""
    blocks = [b.buffer(0.3, join_style="mitre").intersection(whole) for b in BLOCKS]
    taken = unary_union([*blocks, round_])
    strip = unary_union([LineString(line).buffer(STRIP, cap_style="flat", join_style="mitre") for line in BACK]).intersection(whole).difference(taken)
    strips = [p for p in polygons(strip.buffer(-0.3).buffer(0.3, join_style="mitre")) if p.area > 60]
    rest = whole.difference(unary_union([taken, *strips]))
    found = [(p, HIGH, "gates") for p in polygons(rest.buffer(-0.2).buffer(0.2, join_style="mitre")) if p.area > 40]
    return found + [(p, LOW, "strip") for p in strips] + [(max(polygons(b), key=lambda p: p.area), BLOCK, "block") for b in blocks] + [(round_, HIGH, "round")]


def edges(shape):
    ring = np.array(shape.exterior.coords)
    if not shape.exterior.is_ccw:
        ring = ring[::-1]
    for a, b in zip(ring[:-1], ring[1:]):
        if np.linalg.norm(b - a) > 0.3:
            yield a, b, unit(b - a), np.array([(b - a)[1], -(b - a)[0]]) / np.linalg.norm(b - a)


def band(point):
    """The lower edge of the wall above the ramp level, which follows the ramp."""
    return float(terrain(point)[0]) + 3.85


def glass_wall(m, a, b, roof, start, low, solid):
    """Panes from the lounge's floor to the eaves, with slender posts, a sun blade, and panels where the jet bridges dock."""
    way, length = unit(b - a), float(np.linalg.norm(b - a))
    out = np.array([way[1], -way[0]])
    sill, head = DECK + 0.35, roof - 0.95
    m.wall([a, b], lambda e, n: low if low is not None else np.array([band(p) for p in np.stack([np.atleast_1d(e), np.atleast_1d(n)], -1)]), sill,
           "panel", PANEL, joints(3.048, 0.0), fine=3.0)
    m.wall([a, b], sill, head, "tall" if roof == BLOCK else "gates", CLEAR_GLASS, joints(1.524, 2.35), start=start, floor=DECK, fine=3.0)
    for d in np.arange(0.0 if start == 0.0 else (-start) % 9.144, length, 9.144):
        p = a + way * d + out * 0.16
        m.block(p, way, 0.34, 0.62, sill - 0.3, head + 0.05, "paint", WHITE, bottom=True, fine=4.0)
    if length > 6.0:
        m.block((a + b) / 2 + out * 0.42, way, length, 0.62, DECK + 3.55, DECK + 3.63, "paint", LIGHT_GREY, fine=6.0)
    for dock in solid:
        d = (dock - a) @ way
        if abs((dock - a) @ out) < 1.5 and -1.0 < d < length + 1.0:
            p, q = a + way * max(d - 2.7, 0.0) + out * 0.10, a + way * min(d + 2.7, length) + out * 0.10
            m.wall([p, q], sill - 0.1, DECK + 3.55, "panel", PANEL, joints(1.8, 0.0), fine=3.0)


def back_wall(m, a, b, roof, low):
    """Panels with one ribbon of glass, towards the terminal's roads."""
    high = roof + (1.1 if roof == LOW else 0.0)
    m.wall([a, b], low, DECK + 1.0, "panel", PANEL, joints(3.048, 0.0), fine=3.0)
    m.wall([a, b], DECK + 1.0, DECK + 3.4, "glazing", CLEAR_GLASS, joints(1.524, 1.2), fine=3.0)
    m.wall([a, b], DECK + 3.4, high, "panel", PANEL, joints(3.048, 1.6), fine=3.0)


def roof_of(m, shape, whole, higher, roof, eaves):
    """A flat roof with a white rim that reaches over the walls, and boards under it."""
    rim = unary_union([shape, shape.buffer(eaves, join_style="mitre").difference(whole)]).buffer(0.02).difference(higher)
    rim = max(polygons(rim), key=lambda p: p.area)
    m.round(rim, roof - 0.62, roof + 0.12, "panel", WHITE, joints(3.048, 0.0), fine=3.0)
    m.flat(rim, roof, "membrane", ROOFING, joints(3.0, 12.0), turn=np.radians(-41.5), fine=5.0)
    m.flat(rim.difference(whole.buffer(-0.4)), roof - 0.62, "slats", WOOD, down=True, turn=np.radians(-41.5), fine=2.0)
    m.round(rim.buffer(-0.35, join_style="mitre"), roof, roof + 0.12, "paint", WHITE, inwards=True, fine=6.0)
    m.flat(rim.difference(rim.buffer(-0.35, join_style="mitre")), roof + 0.12, "paint", WHITE, fine=6.0)


def round_hall(m, whole):
    """The hall at the end: glass all round under a flat disc, and a second, smaller disc over a dark ring of glass."""
    ring = np.linspace(0, 2 * np.pi, 97)
    circle = np.stack([np.cos(ring), np.sin(ring)], 1)
    roof = HIGH
    for outer, inner, z, thick in ((RADIUS + 3.4, 17.6, roof, 0.9), (20.4, 0.0, roof + 3.3, 0.8)):
        profile = [(outer, z - thick * 0.45), (outer, z - 0.12), (outer - 0.12, z)]
        m.turned(ROUND, profile, "paint", WHITE, 96)
        for a, b in ((outer - 0.12, inner),):
            shape = Point(ROUND).buffer(a, quad_segs=24)
            m.flat(shape.difference(Point(ROUND).buffer(b, quad_segs=24)) if b else shape, z, "membrane", ROOFING, joints(3.0, 9.0), fine=4.0)
        under = Point(ROUND).buffer(outer, quad_segs=24).difference(Point(ROUND).buffer(max(inner, 1.0) - 0.6, quad_segs=24))
        m.flat(under.difference(whole.buffer(-1.0)) if inner else under, z - thick * 0.45, "slats", WOOD, down=True, fine=2.0)
        # grooves of a record: low rings on the disc
        for r in np.arange(inner + 2.2, outer - 1.0, 2.2):
            m.turned(ROUND, [(r + 0.09, z), (r + 0.09, z + 0.07), (r - 0.09, z + 0.07), (r - 0.09, z)], "paint", GREY, 96, fine=8.0)
    m.wall((ROUND + circle * 17.6), roof, roof + 2.9, "glazing", (0.45, 0.50, 0.52), joints(1.15, 2.9), floor=roof - 2.0, fine=3.0)
    m.turned(ROUND, [(2.6, roof + 3.3), (2.6, roof + 3.9), (0.02, roof + 4.5)], "skylight", (0.10, 0.29, 0.33), 32)
    # a terrace outside, on the side away from the gates
    t = np.linspace(np.radians(-75), np.radians(35), 45)
    way = np.stack([np.cos(t), np.sin(t)], 1)
    inner, outer = ROUND + way * (RADIUS - 0.2), ROUND + way * (RADIUS + 5.2)
    m.flat(Polygon(np.concatenate([outer, inner[::-1]])), DECK, "pavers", (0.62, 0.60, 0.56), joints(0.9, 0.9), fine=2.5)
    m.flat(Polygon(np.concatenate([outer, inner[::-1]])), DECK - 0.5, "panel", LIGHT_GREY, joints(3.0, 3.0), down=True, fine=2.5)
    m.wall(outer, DECK - 0.5, DECK + 0.12, "paint", WHITE, fine=3.0)
    m.wall(outer - way * 0.1, DECK + 0.12, DECK + 1.1, "paint", (0.75, 0.86, 0.86), material="glass", fine=9.0)
    rail = outer - way * 0.1
    for p, q in zip(rail[:-1], rail[1:]):
        m.bar((*p, DECK + 1.14), (*q, DECK + 1.14), 0.03, "steel", STEEL, 6, caps=False)
    for p in rail[::3]:
        m.block(p, (1.0, 0.0), 0.06, 0.06, DECK + 0.1, DECK + 1.12, "paint", DARK_GREY, bottom=False)
    for p in (ROUND + way * (RADIUS + 4.4))[4::9]:
        m.turned(p, [(0.35, float(terrain(p)[0]) - 0.3), (0.35, DECK - 0.5)], "concrete", (0.68, 0.67, 0.64), 18)


def models():
    rng = np.random.default_rng(29)
    m = Big("concourse_d")
    whole, round_ = shape_of()
    hidden = pier.inside(whole)
    rows, plain = pier.ramp_level(whole, hidden, towards_ramp, lambda p: float(terrain(p)[0]), np.random.default_rng(4))
    for a, b in plain:
        foot = min(float(terrain(p)[0]) for p in (a, (a + b) / 2, b)) - 0.6
        m.wall([a, b], foot, DECK + 0.35, "panel", (0.60, 0.61, 0.61), joints(3.048, 1.4), fine=3.0)
        way = unit(b - a)
        out = np.array([way[1], -way[0]])
        for d in np.arange(4.0, np.linalg.norm(b - a) - 3.0, 18.0):
            p = a + way * d
            z = float(terrain(p + out)[0])
            m.block(p + out * 0.04, way, 1.2, 0.1, z, z + 2.2, "paint", DARK_GREY, bottom=False)
            m.block(p + out * 0.25, way, 0.5, 0.35, z + 2.7, z + 2.95, "paint", BLACK)
    for part in pier.shell(whole, rows):
        m.round(part, FLOOR - 1.6, DECK - 0.1, "dark", (0.13, 0.13, 0.14), fine=6.0)
    pieces, solid = parts(whole, round_), docks()
    start = 0.0
    for number, (shape, roof, kind) in enumerate(pieces):
        higher = unary_union([other for other, z, _ in pieces if z > roof + 0.1 or (z == roof and other is not shape)] or [Polygon()])
        if kind != "round":
            roof_of(m, shape, whole, higher, roof, 0.25 if kind == "strip" else EAVES + (0.6 if kind == "block" else 0.0))
            plant(m, shape, roof, rng, int(shape.area / (90 if kind == "strip" else 420)))
        for a, b, way, out in edges(shape):
            middle = (a + b) / 2
            if hidden.distance(Point(middle)) < 0.4:
                continue
            if whole.buffer(-0.7).contains(Point(middle + out * 0.4)):  # towards another part of the building
                if roof > LOW + 0.1 and kind != "round":
                    m.wall([a, b], LOW, roof - 0.6, "glazing" if kind == "gates" else "panel", CLEAR_GLASS if kind == "gates" else PANEL,
                           joints(1.524, 1.2), floor=LOW, fine=3.0)
                continue
            under = whole.exterior.distance(Point(middle)) < 0.5 and towards_ramp(middle, out)
            low = None if under else DECK + 0.3
            if kind == "strip" or (kind == "block" and not towards_ramp(middle, out)):
                back_wall(m, a, b, roof, DECK + 0.3)
            else:
                glass_wall(m, a, b, roof, start, low, solid)
                start += float(np.linalg.norm(b - a))
    round_hall(m, whole)
    return [m]


__all__ = ["models", "shape_of", "towards_ramp"]
