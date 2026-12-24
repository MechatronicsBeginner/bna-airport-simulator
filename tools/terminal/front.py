"""In front of the terminal: the departures road on its columns, the arrivals road under it, their islands, canopies, railings and doors."""
import curbs
import halls
import numpy as np
from big import Big, joints, polygons, unit
from curbs import EDGE, FIRST, ISLAND, KERB, NORTH_END, SECOND, SOUTH_END, WALK, bent, lower, upper
from frame import (ACROSS, ALONG, ASPHALT, BLACK, CLEAR_GLASS, CONCRETE, DARK_GREY, GREY, GROUND, LAMP, LIGHT_GREY, PALE, STEEL, TEAL, TERRACOTTA,
                   TURN, WHITE, YELLOW, outline, own, patch, place)
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

SLAB, BEAM = 1.15, 0.95  # of the deck, and the beams under it
CANOPY, ISLAND_CANOPY = -2.64, -2.77
PAVED = (0.58, 0.56, 0.52)
BLUE = (0.03, 0.12, 0.30)
LOW_ROOF = ("911.4,722.4 894.3,777.6 888.3,775.8 908.2,712.9 917.6,707.2 936.9,706.3 933.1,709.9 932.5,711.9 919.2,712.8 911.5,717.4 910,721.9")


def raised(height, by):
    return lambda e, n: height(np.stack([e, n], -1)) + by


def smooth(shape, by=1.5):
    """Round corners."""
    return shape.buffer(-by).buffer(2 * by).buffer(-by)


def strip(outer, inner, south, north):
    """Between two lines that run along the outer edge of the departures road."""
    return Polygon(np.concatenate([bent(outer, south, north), bent(inner, south, north)[::-1]])).buffer(0)


def pavements():
    """Outlines of the upper level: everything, the pavement at the doors, the island, and the roadway between them."""
    shapes, _, _ = halls.outlines()
    houses = unary_union([s for name, s in shapes.items() if not name.startswith(("root", "arrivals"))])
    deck = max(polygons(curbs.UPPER.difference(houses.buffer(0.02, join_style="mitre"))), key=lambda p: p.area)
    beside = LineString([(832, 908), (827.5, 890), (827, 866), (825, 853)]).buffer(1.0)
    walk = unary_union([patch(60, -34, FIRST, 112), curbs.UPPER.difference(LineString(curbs.OUTER).buffer(17.6)), beside]).intersection(deck)
    ends = unary_union([patch(20, 60, 160, 189), patch(40, -84, 160, 60)])
    walk = smooth(max(polygons(walk.intersection(ends)), key=lambda p: p.area)).intersection(deck)
    island = smooth(strip(EDGE - SECOND, EDGE - ISLAND, SOUTH_END, NORTH_END))
    return deck, walk, island, deck.difference(unary_union([walk, island]))


def kerbed(m, shape, height, kind, color, size, edge=(0.70, 0.69, 0.66), inside=None):
    """A pavement that stands a hand above the road. The kerb is drawn only where the road lies beside it."""
    m.flat(shape, raised(height, KERB), kind, color, size, turn=TURN, fine=2.5)
    for part in polygons(shape):
        for ring in [part.exterior, *part.interiors]:
            line = np.array(ring.coords)
            if not ring.is_ccw:
                line = line[::-1]
            for a, b in zip(line[:-1], line[1:]):
                if inside is None or inside.buffer(0.1).contains(Point((a + b) / 2)):
                    m.wall([a, b], raised(height, -0.02), raised(height, KERB), "paint", edge, fine=4.0)
    m.flat(shape.difference(shape.buffer(-0.16)), raised(height, KERB + 0.012), "paint", edge, fine=4.0)


def parapet(m, line, height, deep, inwards=False, face=("concrete", (0.74, 0.72, 0.68))):
    """A concrete wall along an edge with a thick steel handrail on posts. The way runs with the open side on its right."""
    line = np.asarray(line, float)
    path = np.c_[line, height(line)]
    m.sweep(path, [(-0.32, -0.1), (0.0, -deep), (0.0, 0.92), (-0.04, 0.96), (-0.28, 0.96), (-0.32, 0.92)], *face, joints(6.0), fine=4.0)
    run = LineString(line)
    spots = np.array([run.interpolate(d).coords[0] for d in np.arange(0.4, run.length, 2.4)])
    ways = unit(np.gradient(spots, axis=0))
    inner = spots - np.stack([ways[:, 1], -ways[:, 0]], 1) * 0.16
    tops = height(inner) + 1.24
    for a, b, za, zb in zip(inner[:-1], inner[1:], tops[:-1], tops[1:]):
        m.bar(np.r_[a, za], np.r_[b, zb], 0.055, "steel", STEEL, 10, caps=False)
    for p, z in zip(inner, tops):
        m.bar(np.r_[p, z - 0.30], np.r_[p, z], 0.025, "steel", STEEL, 6, caps=False)


def canopy(m, shape, z, columns, thick=0.42, edge=None):
    """A thin light roof with rounded edges. Bright lamps sit in a row along its rim, as in the night photo."""
    for part in polygons(shape):
        ring = part.exterior.simplify(0.05)
        line = np.array(ring.coords[:-1]) if ring.is_ccw else np.array(ring.coords[:-1])[::-1]
        inner = part.buffer(-0.35, join_style="mitre")
        bevel = part.buffer(-0.12, join_style="mitre")
        m.round(part, z - thick * 0.72, z - 0.07, "paint", WHITE, fine=3.0)
        m.flat(part.difference(bevel), z - 0.03, "paint", WHITE, fine=4.0)
        m.flat(bevel, z, "membrane", (0.80, 0.80, 0.78), joints(3.0), turn=TURN, fine=5.0)
        m.flat(part.difference(inner), z - thick * 0.72, "paint", WHITE, down=True, fine=3.0)
        m.round(inner, z - thick, z - thick * 0.72, "paint", WHITE, inwards=False, fine=3.0)
        m.flat(inner, z - thick, "panel", (0.86, 0.86, 0.84), joints(1.83, 1.83), down=True, turn=TURN, fine=2.0)
        rim = LineString(np.vstack([line, line[:1]]))
        for d in np.arange(0.9, rim.length, 1.83):
            p, q = (np.array(rim.interpolate(x).coords[0]) for x in (d - 0.42, d + 0.42))
            middle = (p + q) / 2
            if edge is not None and edge.distance(Point(middle)) > 0.6:
                continue
            way = unit(q - p)
            into = np.array([-way[1], way[0]])
            corners = [middle + way * a + into * b for a, b in ((-0.42, 0.55), (0.42, 0.55), (0.42, 0.90), (-0.42, 0.90))]
            m.flat(Polygon(corners), z - thick - 0.012, "lamp", LAMP, down=True)
    for foot in columns:
        low = float(upper(foot)[0]) + KERB
        m.turned(foot, [(0.42, low), (0.42, low + 0.95), (0.36, low + 1.02), (0.21, low + 1.02), (0.21, z - thick - 0.25), (0.30, z - thick)], "paint", WHITE, 22)


def doors(m, a, b, foot, head, height, wide, boards):
    """The wall behind a pavement, which lies on the right of the way from a to b: orange-brown panels, glass doors in grey frames, and blue
    boards with these words above every second door."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way, length = unit(b - a), float(np.linalg.norm(b - a))
    out = np.array([way[1], -way[0]])
    m.wall([a, b], foot - 0.3, head, "brick", TERRACOTTA, joints(1.22, 0.41), fine=2.0)
    count = max(1, int(length / (wide + 3.6)))
    for k in range(count):
        middle = a + way * (k + 0.5) * length / count
        half = way * wide / 2
        m.wall([middle - half + out * 0.10, middle + half + out * 0.10], foot, foot + height, "glazing", CLEAR_GLASS, joints(0.9, height), floor=foot, fine=2.0)
        for d in np.linspace(-wide / 2, wide / 2, round(wide / 0.9) + 1):
            m.block(middle + way * d + out * 0.13, way, 0.09, 0.16, foot, foot + height, "steel", STEEL, bottom=False, fine=4.0)
        m.block(middle + out * 0.16, way, wide + 0.3, 0.26, foot + height, foot + height + 0.28, "paint", GREY)
        if k % 2 or not boards:  # a glass roof over the doors
            m.block(middle + out * 1.0, way, wide + 0.8, 1.7, foot + height + 0.36, foot + height + 0.44, "paint", LIGHT_GREY)
        else:
            name = boards[(k // 2) % len(boards)]
            broad = 4.6 if name in ("south", "north") else 3.4
            m.block(middle + out * 0.22, way, broad + 0.12, 0.18, foot + height + 0.50, foot + height + 1.08, "paint", BLUE)
            m.sign(name, middle + out * 0.325, way, broad, foot + height + 0.79)


def below(m, deck):
    """Beams, columns and lamps under the departures road."""
    under = lambda e, n: upper(np.stack([e, n], -1)) - SLAB  # noqa: E731
    m.flat(deck, under, "concrete", (0.62, 0.61, 0.58), joints(3.0, 12.0), down=True, turn=TURN, fine=2.5)
    rows = np.arange(-42.0, 112.0, 11.6)
    spots = [(u, v) for v in rows for u in (79.5, 91.5, 107.3, 119.0)]
    for v in rows:
        line = LineString(place(np.array([70.0, 125.0]), np.array([v, v]))).intersection(deck.buffer(-0.6))
        for part in getattr(line, "geoms", [line]):
            if part.length > 6:
                a, b = np.array(part.coords[0]), np.array(part.coords[-1])
                z = float(upper((a + b) / 2)[0]) - SLAB
                m.block((a + b) / 2, ALONG, part.length, 1.25, z - BEAM, z + 0.02, "concrete", (0.64, 0.63, 0.60), joints(4.0), fine=2.5)
    feet = [place(u, v) for u, v in spots]
    for offset in (3.2, 10.4):
        line = LineString(curbs.OUTER).parallel_offset(offset, "right", join_style="mitre")
        for d in np.arange(6.0, line.length, 13.0):
            p = np.array(line.interpolate(d).coords[0])
            if not -47 < own(*p)[1] < 113:
                feet.append(p)
    for foot in feet:
        low, high = float(lower(foot)[0]), float(upper(foot)[0]) - SLAB
        if not deck.buffer(-0.7).contains(Point(foot)) or high - low < 1.6:
            continue
        straight = -47 < own(*foot)[1] < 113
        m.turned(foot, [(0.80, low - 0.1), (0.80, low + 0.9), (0.50, low + 1.0), (0.50, high - (BEAM if straight else 0.0))], "concrete", (0.70, 0.69, 0.66), 20)
    for v in rows[:-1] + 5.8:
        for u in np.arange(78.0, 121.0, 6.0):
            p = place(u, v)
            if deck.buffer(-1.0).contains(Point(p)):
                z = float(upper(p)[0]) - SLAB - 0.02
                m.flat(Polygon([p + ALONG * a + ACROSS * b for a, b in ((-0.18, -0.7), (0.18, -0.7), (0.18, 0.7), (-0.18, 0.7))]), z, "lamp", LAMP, down=True)


def dashes(m, line, height, gap=6.0, long=3.0, wide=0.15, color=WHITE):
    line = LineString(line)
    for d in np.arange(2.0, line.length - long, gap + long):
        a, b = (np.array(line.interpolate(x).coords[0]) for x in (d, d + long))
        way = unit(b - a)
        side = np.array([-way[1], way[0]]) * wide / 2
        m.flat(Polygon([a - side, b - side, b + side, a + side]), raised(height, 0.012), "paint", color)


def crossing(m, u0, u1, v, height):
    """White bars across a roadway."""
    for u in np.arange(u0 + 0.5, u1 - 0.3, 1.2):
        m.flat(patch(u, v - 1.8, u + 0.6, v + 1.8), raised(height, 0.012), "paint", WHITE)


def departures(m):
    deck, walk, island, road = pavements()
    m.flat(road, raised(upper, 0.0), "concrete", PAVED, joints(4.5, 6.0), turn=TURN, fine=2.5)
    kerbed(m, walk, upper, "pavers", (0.66, 0.64, 0.60), joints(1.2, 1.2), inside=deck)
    kerbed(m, island, upper, "concrete", (0.72, 0.70, 0.66), joints(1.5, 1.5))
    below(m, deck)
    parapet(m, curbs.OUTER[::-1], upper, SLAB + 0.35)
    parapet(m, curbs.INNER[:8], upper, SLAB + 0.35)
    parapet(m, curbs.INNER[23:], upper, SLAB + 0.35)
    south, north = bent(EDGE - ISLAND + 0.6, SOUTH_END - 0.5, 3.0), bent(EDGE - ISLAND + 0.6, 80.0, NORTH_END + 0.5)
    for part in (south, north):
        a, b = own(*part[0])[1], own(*part[-1])[1]
        middle = LineString(bent((2 * EDGE - ISLAND - SECOND) / 2, a, b))
        columns = [np.array(middle.interpolate(d).coords[0]) for d in np.linspace(3.0, middle.length - 3.0, max(int(middle.length / 8.5), 2) + 1)]
        canopy(m, smooth(strip(EDGE - SECOND - 0.6, EDGE - ISLAND + 0.6, a, b), 0.8), ISLAND_CANOPY, columns)
    shapes, _, _ = halls.outlines()
    houses = unary_union(list(shapes.values())).buffer(0.05, join_style="mitre")
    inner = curbs.UPPER.difference(LineString(curbs.OUTER).buffer(17.0))
    for span in (patch(60, -84, 104, -30.0), patch(20, 105, 104, 189)):
        shape = max(polygons(inner.intersection(span).difference(houses).buffer(-1.0).buffer(1.0)), key=lambda p: p.area)
        edge = LineString(curbs.OUTER).parallel_offset(17.0, "right", join_style="mitre")
        line = LineString(curbs.OUTER).parallel_offset(18.6, "right", join_style="mitre").intersection(shape.buffer(-1.0))
        line = max(getattr(line, "geoms", [line]), key=lambda g: g.length)
        canopy(m, shape, CANOPY, [np.array(line.interpolate(d).coords[0]) for d in np.linspace(1.5, line.length - 1.5, max(int(line.length / 8.5), 2) + 1)], edge=edge)
    foot = float(upper(place(80.0, 30.0))[0]) + KERB
    doors(m, place(WALK + 0.9, -14.0), place(WALK + 0.9, 87.0), foot, -0.6, 2.75, 5.4, ("departures", "gates"))
    out = 0.06  # in front of the halls' own walls
    for (a, b), words in zip(curbs.SOUTH_HALL + curbs.NORTH_HALL, (("south",), ("south",), ("south",), ("departures",), ("south",), ("north", "departures"))):
        way = unit(np.subtract(b, a))
        aside = np.array([way[1], -way[0]]) * out
        doors(m, a + aside, b + aside, foot if a[1] > 690 else float(upper(a)[0]) + KERB, -2.3, 2.75, 7.2, words)
    dashes(m, bent(EDGE - 93.8, -70, 150), upper)
    dashes(m, bent(EDGE - 99.2, -70, 150), upper)
    dashes(m, bent(EDGE - 115.6, -70, 150), upper)
    for v in curbs.UPPER_CROSSINGS:
        crossing(m, FIRST, ISLAND, v, upper)
        crossing(m, SECOND, EDGE - 0.4, v, upper)


def arrivals(m):
    """The lower road: three rows of islands with yellow kerbs, a wall towards the lowest road, and doors to the baggage hall."""
    shapes, _, _ = halls.outlines()
    houses = unary_union(list(shapes.values()))
    area = max(polygons(curbs.LOWER.difference(houses)), key=lambda p: p.area)
    islands = [patch(74.0, -30.0, curbs.LOWER_WALK, 100.0)]
    islands += [smooth(patch(u - curbs.LOWER_EDGE, v0, u + curbs.LOWER_EDGE, v1), 0.8) for u in curbs.LOWER_ISLANDS for v0, v1 in ((-40.0, 8.0), (12.0, 64.0), (68.0, 108.0))]
    islands += [smooth(patch(117.9, v0, 123.4, v1), 1.4) for v0, v1 in ((-52.0, 14.0), (20.0, 70.0), (76.0, 112.0))]
    islands = [i.intersection(area) for i in islands]
    m.flat(area.difference(unary_union(islands)), raised(lower, 0.0), "asphalt", ASPHALT, turn=TURN, fine=2.5)
    for island in islands:
        kerbed(m, island, lower, "concrete", (0.68, 0.66, 0.62), joints(1.5, 1.5), edge=YELLOW)
    m.wall(curbs.EAST[::-1], GROUND - 0.4, raised(lower, 0.0), "concrete", CONCRETE, joints(6.0, 1.2), fine=4.0)
    parapet(m, curbs.EAST[::-1], lower, 0.4)
    foot = float(lower(place(80.0, 30.0))[0]) + KERB
    doors(m, place(WALK + 0.9, -14.0), place(WALK + 0.9, 87.0), foot, -9.0, 2.6, 5.4, ("claim", "arrivals"))
    for u in (97.0, 101.6, 113.6, 127.2):
        dashes(m, place(np.full(12, u), np.linspace(-44.0, 108.0, 12)), lower)
    for v in curbs.LOWER_CROSSINGS:
        crossing(m, curbs.LOWER_WALK, 118.0, v, lower)


def beside_the_road(m):
    """The low roof with its ridge of teal glass between the arrivals road and the garage, and the glass stairs."""
    roof = -12.0
    shape = outline(LOW_ROOF).buffer(0)
    m.round(shape, GROUND - 0.3, roof + 0.25, "panel", PALE, joints(1.5, 1.4), fine=3.0)
    m.flat(shape, roof, "membrane", (0.30, 0.30, 0.31), joints(3.0, 9.0), turn=TURN)
    m.round(shape.buffer(-0.3, join_style="mitre"), roof, roof + 0.25, "paint", PALE, inwards=True)
    m.flat(shape.difference(shape.buffer(-0.3, join_style="mitre")), roof + 0.25, "paint", PALE)
    a, b = np.array([891.9, 774.6]), np.array([909.0, 719.5])
    halls.ridge(m, (a + b) / 2, b - a, float(np.linalg.norm(b - a)) - 3.0, 2.6, roof)
    # stairs from the arrivals road up to the plaza
    u0, u1, v0, v1, low, high = 138.9, 143.4, -27.0, -18.0, -12.5, 1.6
    tower = patch(u0, v0, u1, v1)
    m.round(tower, low, high, "paint", (0.6, 0.78, 0.76), material="glass", fine=8.0)
    m.prism(patch(u0 - 0.25, v0 - 0.25, u1 + 0.25, v1 + 0.25), high, high + 0.35, "paint", WHITE, bottom=True, turn=TURN)
    for z in np.arange(low, high + 0.1, 2.35):
        for v in (v0, v1):
            m.block(place((u0 + u1) / 2, v), ALONG, u1 - u0, 0.10, z - 0.05, z + 0.05, "paint", DARK_GREY)
        for u in (u0, u1):
            m.block(place(u, (v0 + v1) / 2), ACROSS, v1 - v0, 0.10, z - 0.05, z + 0.05, "paint", DARK_GREY)
    for u in (u0, u1):
        for v in np.linspace(v0, v1, 7):
            m.block(place(u, v), ACROSS, 0.09, 0.14, low, high, "paint", DARK_GREY, bottom=False)
    for v in (v0, v1):
        for u in np.linspace(u0, u1, 4):
            m.block(place(u, v), ALONG, 0.09, 0.14, low, high, "paint", DARK_GREY, bottom=False)
    steps, z = 13, low
    for flight in range(6):
        out = flight % 2 == 0
        u = u0 + 1.2 if out else u1 - 1.2
        for k in range(steps):
            v = v0 + 1.7 + (k if out else steps - 1 - k) * 0.42
            m.block(place(u, v), ALONG, 1.9, 0.42, z + 0.02, z + 0.18, "concrete", (0.70, 0.69, 0.67), fine=4.0)
            z += 2.32 / steps
        m.block(place((u0 + u1) / 2, v1 - 1.2 if out else v0 + 0.9), ALONG, 4.0, 1.6, z - 0.02, z + 0.14, "concrete", (0.70, 0.69, 0.67), fine=4.0)


def models():
    top, bottom = Big("departures"), Big("arrivals")
    departures(top)
    arrivals(bottom)
    beside_the_road(bottom)
    return [top, bottom]


__all__ = ["BLACK", "TEAL", "models"]
