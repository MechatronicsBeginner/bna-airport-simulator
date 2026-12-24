"""East of the wave roof: the office block on the garage, the garden between them, the hotel, and the garages with their white roofs."""
import numpy as np
from big import Big, joints, unit
from frame import (ACROSS, ALONG, ASPHALT, BLACK, CLEAR_GLASS, CONCRETE, DARK_GREY, GREEN_GLASS, GREY, GROUND, LAWN, LEAVES, LIGHT_GREY, PALE,
                   PLAZA, ROOF_WHITE, STEEL, TURN, WHITE, outline, own, patch, place)
from halls import plant
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

DECK = 1.31
LEVELS = (-16.4, -12.75, -9.25, -5.75, -2.25)  # floors of the garage under the office and the garden
WEST_GARAGE = patch(151.0, 12.0, 247.0, 131.5)
SHEETS = patch(247.0, 12.0, 359.5, 131.5)
OFFICE = patch(151.0, 80.5, 232.0, 122.7)
SPANDREL = (0.62, 0.61, 0.58)
SHEET_WHITE = (0.88, 0.88, 0.87)


def garage(m, shape, floors, top_floor, deep=9.0, color=SPANDREL):
    """Open parking decks: bands of concrete, columns behind them, and dark decks inside. `top_floor` is the height of the last band."""
    core = shape.buffer(-deep, join_style="mitre")
    inner = shape.buffer(-0.28, join_style="mitre")
    face = shape.buffer(-0.5, join_style="mitre")
    for z in [*floors[1:], top_floor]:
        m.round(shape, z - 0.55, z + 0.95, "concrete", color, joints(9.0), floor=z - 0.55, fine=4.5)
        m.round(inner, z, z + 0.95, "concrete", color, joints(9.0), inwards=True, fine=4.5)
        m.flat(shape.difference(inner), z + 0.95, "concrete", color, fine=9.0)
        m.flat(shape.difference(inner), z - 0.55, "concrete", color, down=True, fine=9.0)
        m.flat(inner.difference(core), z - 0.25, "concrete", (0.55, 0.54, 0.51), joints(9.0, 9.0), down=True, turn=TURN, fine=4.5)
    for z in floors:
        m.flat(shape.difference(core), z + 0.01, "concrete", (0.50, 0.49, 0.46), joints(9.0, 9.0), turn=TURN, fine=4.5)
    m.round(core, floors[0], top_floor, "dark", (0.16, 0.16, 0.16), fine=9.0)
    ring = face.exterior
    for d in np.arange(4.5, ring.length, 9.0):
        p, q = (np.array(ring.interpolate(t % ring.length).coords[0]) for t in (d, d + 0.5))
        m.block(p, unit(q - p), 0.7, 0.55, floors[0], top_floor, "concrete", color, bottom=False, fine=9.0)


def sheets(m, shape, low, high, steps, way=ALONG, color=SHEET_WHITE, drop=1.1):
    """White ribbed roofs in overlapping steps, each a little higher than the last, with a pale edge and purlins under them."""
    west, east = (f([own(*p)[0] if way is ALONG else own(*p)[1] for p in shape.exterior.coords]) for f in (min, max))
    edges = np.linspace(west, east, steps + 1)
    for k in range(steps):
        cut = patch(edges[k] - (0.6 if k else 0), -900, edges[k + 1], 900) if way is ALONG else patch(-900, edges[k] - (0.6 if k else 0), 900, edges[k + 1])
        z = low + (high - low) * k / max(steps - 1, 1)
        for part in getattr(shape.intersection(cut), "geoms", [shape.intersection(cut)]):
            if part.geom_type != "Polygon" or part.area < 4:
                continue
            m.flat(part, z, "seam", color, joints(0.6), turn=TURN + (0 if way is ACROSS else np.pi / 2), fine=9.0)
            m.round(part, z - 0.5, z, "paint", WHITE, fine=9.0)
            m.flat(part, z - 0.5, "paint", PALE, down=True, fine=6.0)
            ring = part.buffer(-1.2, join_style="mitre")
            for line in getattr(ring, "geoms", [ring]):
                if line.is_empty:
                    continue
                for d in np.arange(4.0, line.exterior.length, 9.0):
                    p = np.array(line.exterior.interpolate(d).coords[0])
                    m.block(p, way, 0.32, 0.32, z - drop - 4.0, z - 0.5, "paint", PALE, bottom=False, fine=9.0)


def office(m, rng):
    """Two storeys of dark green glass under a white roof, set back from the garage below."""
    floor, roof = DECK, 11.46
    shape = OFFICE
    m.round(shape, floor, floor + 0.9, "panel", DARK_GREY, joints(1.5))
    m.round(shape, floor + 0.9, floor + 4.55, "glazing", GREEN_GLASS, joints(1.5, 1.8), floor=floor)
    m.round(shape.buffer(0.25, join_style="mitre"), floor + 4.55, floor + 5.35, "panel", GREY, joints(3.0))
    m.flat(shape.buffer(0.25, join_style="mitre").difference(shape), floor + 5.35, "paint", GREY)
    m.flat(shape.buffer(0.25, join_style="mitre").difference(shape), floor + 4.55, "paint", GREY, down=True)
    m.round(shape, floor + 5.35, roof - 0.75, "glazing", GREEN_GLASS, joints(1.5, 1.8), floor=floor + 5.0)
    rim = shape.buffer(0.7, join_style="mitre")
    m.round(rim, roof - 0.75, roof + 0.35, "panel", WHITE, joints(3.0))
    m.flat(rim.difference(shape), roof - 0.75, "paint", WHITE, down=True)
    inner = shape.buffer(0.2, join_style="mitre")
    m.flat(rim.difference(inner), roof + 0.35, "paint", WHITE)
    m.round(inner, roof, roof + 0.35, "membrane", PALE, inwards=True)
    house = unary_union([patch(170.0, 95.0, 217.0, 108.5), patch(179.7, 81.0, 188.0, 95.5)])
    m.flat(inner.difference(house), roof, "membrane", ROOF_WHITE, joints(3.0, 12.0), turn=TURN, fine=6.0)
    m.prism(house, roof, 15.92, "panel", LIGHT_GREY, joints(1.5, 0.0), top=("membrane", ROOF_WHITE, joints(3.0, 12.0)), turn=TURN)
    for u in np.arange(174.0, 215.0, 5.0):
        for v, s in ((108.5, 1), (95.0, -1)):
            m.block(place(u, v + s * 0.03), ALONG, 1.9, 0.08, roof + 1.2, roof + 2.9, "dark", (0.12, 0.12, 0.13), bottom=False)
    plant(m, patch(190, 82, 230, 95), roof, rng, 4)
    for u in np.arange(152.5, 232, 9.0):  # columns in front of the glass
        for v in (80.3, 122.9):
            m.block(place(u, v), ALONG, 0.35, 0.35, floor, roof - 0.75, "paint", DARK_GREY, bottom=False)


def garden(m):
    """The plaza: pale paving, lawns with low walls, hedges, and two rows of white roofs over the way to the hotel."""
    ground = patch(151.0, 12.0, 247.0, 80.5)
    beds = [Polygon(place(200 + 15 * np.cos(t) * (1.15 + 0.15 * np.cos(3 * t)), 64.5 + 9 * np.sin(t))) for t in [np.linspace(0, 2 * np.pi, 40)[:-1]]]
    beds += [Polygon(place(173 + 9 * np.cos(t), 62 + 8.5 * np.sin(t))) for t in [np.linspace(0, 2 * np.pi, 30)[:-1]]]
    beds += [Polygon(place(229 + 11 * np.cos(t), 65 + 9.5 * np.sin(t))) for t in [np.linspace(0, 2 * np.pi, 30)[:-1]]]
    beds += [patch(158, 52, 192, 54.5), patch(200, 51, 240, 53), patch(160, 14, 200, 19), patch(206, 14, 243, 19)]
    beds = [b.intersection(ground.buffer(-1.0)) for b in beds]
    m.flat(ground.difference(unary_union(beds)), PLAZA, "pavers", (0.66, 0.62, 0.56), joints(0.6, 0.6), turn=TURN)
    for k, bed in enumerate(beds):
        m.round(bed, PLAZA, PLAZA + 0.45, "concrete", (0.72, 0.70, 0.66), joints(3.0), fine=4.0)
        ring = bed.difference(bed.buffer(-0.35))
        m.flat(ring, PLAZA + 0.45, "concrete", (0.72, 0.70, 0.66))
        m.flat(bed.buffer(-0.35), PLAZA + 0.40, "plants", LAWN if k < 3 else LEAVES, fine=2.0)
        if k >= 3 or bed.area < 60:
            hedge = bed.buffer(-0.7)
            m.prism(hedge, PLAZA + 0.4, PLAZA + 1.15, "plants", LEAVES, fine=1.5)
        else:
            shrub = bed.buffer(-1.0).difference(bed.buffer(-2.2))
            m.prism(shrub, PLAZA + 0.4, PLAZA + 1.0, "plants", LEAVES, fine=1.5)
    roof = patch(160.0, 27.0, 245.0, 48.5)
    slots = [patch(a, 34.5, b, 41.0) for a, b in ((171, 187), (191, 207), (211, 229), (232, 242))]
    whole = roof.difference(unary_union(slots))
    m.flat(whole, 7.54, "membrane", (0.86, 0.85, 0.82), joints(3.0), turn=TURN, fine=6.0)
    m.round(whole, 6.95, 7.54, "paint", WHITE, fine=4.0)
    m.flat(whole, 6.95, "panel", PALE, joints(1.8, 1.8), down=True, turn=TURN, fine=2.5)
    for u in np.arange(163.0, 244.0, 8.5):
        for v in (30.0, 45.5):
            m.bar(np.r_[place(u, v), PLAZA], np.r_[place(u, v), 6.95], 0.16, "paint", WHITE, 14, caps=False)
            m.grid([[np.r_[place(u + 4.25 + a, v + b), 6.93] for a in (-0.9, 0.9)] for b in (-0.12, 0.12)], "lamp", (1.0, 0.95, 0.85), down=True)
    for u in np.arange(166.0, 242.0, 12.0):  # benches
        for v in (25.0, 50.0):
            m.block(place(u, v), ALONG, 2.2, 0.55, PLAZA + 0.38, PLAZA + 0.46, "slats", (0.45, 0.33, 0.22))
            for a in (-0.8, 0.8):
                m.block(place(u + a, v), ACROSS, 0.45, 0.10, PLAZA, PLAZA + 0.38, "steel", STEEL, bottom=False)


def hotel(m, rng):
    """The slab with its grid of windows, glass at both ends, the dark stairs, white houses on the roof, and the dark base."""
    south, north, west, east = -21.8, 0.0, 157.5, 226.4
    low, high, base = 12.6, 38.0, 12.3
    slab = patch(west, south, east, north)
    m.flat(slab.buffer(-0.4, join_style="mitre"), high - 0.5, "membrane", (0.70, 0.69, 0.66), joints(3.0, 12.0), turn=TURN, fine=6.0)
    m.round(slab.buffer(-0.4, join_style="mitre"), high - 0.5, high + 0.45, "membrane", PALE, inwards=True)
    m.flat(slab.difference(slab.buffer(-0.4, join_style="mitre")), high + 0.45, "paint", WHITE)
    grid_west, grid_east, bays, rows = 169.2, 217.0, 12, 8
    for v, s in ((north, 1), (south, -1)):
        line = lambda a, b, out=0.0, v=v, s=s: place(np.array([a, b])[::-s], np.full(2, v + s * out))  # noqa: E731
        m.wall(line(west, east), high - 0.9, high + 0.45, "panel", WHITE, joints(4.0))
        m.wall(line(west, east), low, 13.6, "panel", BLACK, joints(2.0))
        # the white grid stands a hand in front of its windows
        wide, tall = (grid_east - grid_west) / bays, (high - 0.9 - 13.6) / rows
        for k in range(rows):
            z = 13.6 + tall * k
            m.wall(line(grid_west, grid_east), z, z + 0.55, "panel", WHITE, joints(4.0))
            m.wall(line(grid_west, grid_east), z + 2.35, z + tall, "panel", WHITE, joints(4.0))
            m.wall(line(grid_west, grid_east, -0.35), z + 0.55, z + 2.35, "glazing", (0.55, 0.68, 0.75), joints(1.3), floor=z)
            m.grid(np.array([np.c_[line(grid_west, grid_east, -d), [z + 0.55] * 2] for d in (0.0, 0.35)]), "paint", WHITE, fine=4.0)
            m.grid(np.array([np.c_[line(grid_west, grid_east, -d), [z + 2.35] * 2] for d in (0.0, 0.35)]), "paint", WHITE, down=True, fine=4.0)
            for b in range(bays + 1):
                u = grid_west + wide * b
                a, c = (u, u + 0.7) if b == 0 else (u - 0.7, u) if b == bays else (u - 0.7, u + 0.7)
                m.wall(line(a, c), z + 0.55, z + 2.35, "panel", WHITE)
                for edge, way in ((a, 1), (c, -1)):
                    if grid_west < edge < grid_east:
                        ends = place(np.full(2, edge), np.array([v, v - s * 0.35])[::way * s])
                        m.wall(ends, z + 0.55, z + 2.35, "paint", WHITE)
        for a, b, whites in ((west, grid_west, (161.0, 163.4, 165.8)), (grid_east, east, (219.0, 221.2))):
            for k in range(rows):
                z = 13.6 + tall * k
                m.wall(line(a, b, -0.35), z, z + 0.45, "panel", BLACK, joints(1.5))
                m.wall(line(a, b, -0.35), z + 0.45, z + tall, "glazing", (0.45, 0.58, 0.66), joints(1.5), floor=z)
            for u in whites:
                m.block(place(u, v - s * 0.1), ALONG, 0.55, 0.7, 13.6, high - 0.9, "panel", WHITE)
            m.wall(line(b - 0.3, b) if a == west else line(a, a + 0.3), 13.6, high - 0.9, "panel", WHITE)
    # the two short sides
    for u, s in ((west, -1), (east, 1)):
        line = lambda a, b, out=0.0, u=u, s=s: place(np.full(2, u + s * out), np.array([a, b])[::s])  # noqa: E731
        m.wall(line(south, north), high - 0.9, high + 0.45, "panel", WHITE, joints(4.0))
        m.wall(line(south, north), low, 13.6, "panel", BLACK, joints(2.0))
        for k in range(rows):
            z = 13.6 + 2.8125 * k
            m.wall(line(south, north, -0.1), z, z + 0.45, "panel", BLACK, joints(1.5))
            m.wall(line(south, north, -0.1), z + 0.45, z + 2.8125, "glazing", (0.45, 0.58, 0.66), joints(1.5), floor=z)
        if s > 0:
            m.wall(line(north - 5.2, north, 0.06), 13.6, high - 0.9, "panel", WHITE, joints(5.2, 2.8))
    m.prism(patch(222.6, -21.9, 227.2, -14.0), GROUND, 43.4, "panel", DARK_GREY, joints(2.3, 1.4), top=("membrane", WHITE), turn=TURN)
    # on the roof: the bar with its glass front under a wide white roof, and the houses for the machines
    m.prism(patch(181.0, -17.5, 211.0, -6.0), high - 0.5, 43.2, "panel", WHITE, joints(3.0, 1.5), top=("membrane", WHITE, joints(3.0)), turn=TURN)
    m.prism(patch(196.0, -19.0, 207.0, -12.0), 43.2, 44.6, "panel", WHITE, joints(3.0), top=("membrane", WHITE, joints(3.0)), turn=TURN)
    m.round(patch(159.0, -20.5, 180.0, -1.0), high, 42.5, "glazing", GREEN_GLASS, joints(2.0, 0.0), floor=high)
    m.prism(patch(155.6, -22.6, 181.5, 0.9), 42.5, 43.4, "paint", WHITE, top=("membrane", WHITE, joints(3.0)), bottom=True, turn=TURN)
    m.prism(patch(181.5, -8.0, 190.0, 0.4), 41.6, 42.1, "paint", WHITE, bottom=True, turn=TURN)
    plant(m, patch(183, -17, 210, -7), 43.2, rng, 3)
    plant(m, patch(196, -20, 222, -2), high - 0.5, rng, 3)
    # base: lobby and ballrooms behind dark panels, the drive with its flat roofs on the side of the garden
    foot = patch(149.2, -29.4, 231.5, -1.6)
    m.round(foot, 5.6, base + 0.5, "panel", DARK_GREY, joints(3.0, 1.4))
    m.round(foot, GROUND, 5.6, "glazing", (0.50, 0.58, 0.60), joints(1.5, 2.2), floor=PLAZA - 2.0 - 4.6 * 4)
    m.flat(foot, base, "membrane", ROOF_WHITE, joints(3.0, 12.0), turn=TURN, fine=6.0)
    for a, b in ((187.0, 214.0), (168.0, 182.0)):
        m.prism(patch(a, -1.6, b, 5.4), 8.6, 10.0, "panel", GREY, joints(3.0, 1.4), top=("membrane", ROOF_WHITE, joints(3.0)), bottom=True, turn=TURN)
        for u in np.linspace(a + 0.6, b - 0.6, 4):
            m.block(place(u, 4.7), ALONG, 0.7, 0.7, -2.0, 8.6, "panel", GREY, joints(0.0, 1.4), bottom=False)
    drive = patch(149.0, 0.0, 247.0, 12.0)
    m.flat(unary_union([drive, patch(157.0, -1.6, 247.0, 0.0)]), -2.0, "asphalt", ASPHALT, turn=TURN)
    m.flat(drive, -2.9, "concrete", CONCRETE, joints(6.0, 6.0), down=True, turn=TURN)
    m.wall(place(np.full(2, 149.0), np.array([12.0, 0.0])), -2.9, -1.0, "concrete", CONCRETE, joints(3.0))
    m.wall(place(np.full(2, 149.25), np.array([0.0, 12.0])), -2.0, -1.0, "concrete", CONCRETE, joints(3.0))
    m.flat(patch(149.0, 0.0, 149.25, 12.0), -1.0, "concrete", CONCRETE)
    m.wall(place(np.array([247.0, 149.0]), np.array([12.0, 12.0])), -2.0, PLAZA + 1.0, "concrete", CONCRETE, joints(3.0))
    m.prism(patch(164.5, -55.5, 236.5, -29.4), GROUND, 9.4, "panel", DARK_GREY, joints(3.0, 1.4), top=("membrane", ROOF_WHITE, joints(3.0, 12.0)), turn=TURN)
    m.prism(patch(232.0, -14.0, 246.0, 2.5), GROUND, 5.4, "panel", DARK_GREY, joints(3.0, 1.4), top=("membrane", ROOF_WHITE, joints(3.0)), turn=TURN)
    plant(m, patch(166, -54, 235, -31), 9.4, rng, 9)
    podium(m)


def podium(m):
    """Between the hotel and the curbs: terraces and the wall of upright metal fins."""
    m.prism(patch(145.5, -27.0, 157.0, 0.0), GROUND, -2.0, "concrete", CONCRETE, joints(3.0, 1.2), top=("concrete", CONCRETE, joints(3.0, 3.0)), turn=TURN)
    m.prism(patch(145.5, -45.0, 164.5, -27.0), GROUND, 0.0, "concrete", CONCRETE, joints(3.0, 1.2), top=("concrete", CONCRETE, joints(3.0, 3.0)), turn=TURN)
    for a, b in ((-45.0, -27.0), (-27.0, 0.0)):
        for low, high in ((-10.4, -8.0), (-8.0, -5.3), (-5.0, -2.2)):
            m.wall(place(np.full(2, 145.2), np.array([b, a])), low, high, "fins", (0.46, 0.46, 0.45), joints(0.3), fine=3.0)
        m.wall(place(np.full(2, 145.35), np.array([b, a])), -10.6, -2.0, "dark", (0.20, 0.20, 0.20), fine=6.0)
    rail = [np.r_[place(146.0, v), 1.05 if v < -27 else -0.95] for v in np.arange(-45.0, 0.1, 1.5)]
    for a, b in zip(rail[:-1], rail[1:]):
        if abs(a[2] - b[2]) < 0.1:
            m.bar(a, b, 0.03, "steel", STEEL, 8, caps=False)
        m.bar(a - [0, 0, 1.05], a, 0.02, "steel", STEEL, 6, caps=False)


TRIANGLE = "906,965 917.5,931 918.8,918 914.8,917.8 905.8,926.2 896.2,929.8 884.8,929.8 874,929 884,961.5"
# the rental cars' garage beside it, with its white roofs; the northern part is an open deck
RENTAL = ("884,961.5 906,965 919.4,923.9 1056.4,967.2 1058,969.8 1072.7,964.2 1092.3,1025.3 1076.2,1030.8 1103.8,1114.8 1098.9,1133.6 "
          "948,1090 936.1,1104 923.1,1053 913.4,1056.4")
OPEN_DECK = "948,1090 1098.9,1133.6 1068.5,1139.3 1031.3,1262.4 997.5,1252.8 992.2,1269.1 977.7,1265.3 959.3,1202.5 982.6,1126.3 969.5,1123.5 968,1104"


# heights of the two decks that are open to the sky
NORTH_DECK, SOUTH_DECK = -10.7, 8.5
SOUTH = "1057.6,619.1 1124.6,640.2 1120.5,653.2 1125,654.8 1090.7,764.2 933.7,714.9 932.5,711.9 934.2,708.7 1034.3,625.9 1044.3,620.8 1054.1,618.8"


TOWERS = (Point(946.0, 1125.0).buffer(21.0), Point(948.5, 705.0).buffer(15.7))  # with the ways up


def garages(m):
    garage(m, WEST_GARAGE, LEVELS, DECK)
    m.flat(WEST_GARAGE.difference(unary_union([OFFICE, patch(151.0, 12.0, 247.0, 80.5)])), DECK, "concrete", CONCRETE, joints(6.0, 6.0), turn=TURN)
    # plants in long boxes along the edge of the terrace
    for a, b in ((156, 176), (180, 200), (204, 224)):
        m.prism(patch(a, 128.0, b, 129.8), DECK, DECK + 1.5, "plants", LEAVES, fine=1.5)
    garage(m, SHEETS, (*LEVELS, DECK), 4.9)
    sheets(m, SHEETS.buffer(0.6, join_style="mitre"), 8.9, 10.3, 7)
    rental = outline(RENTAL).buffer(0)
    garage(m, rental, (-16.4,), -10.0, deep=16.0)
    sheets(m, rental, -3.0, -2.8, 9, ACROSS, drop=3.0)
    triangle = outline(TRIANGLE).buffer(0)
    lights = [place(140.0 + 5.4 * k, 196.0 - 5.2 * k) for k in range(3)]
    holes = [Polygon([p + ALONG * a + ACROSS * b for a, b in ((-2.6, -2.2), (0.2, -3.6), (2.6, 4.6), (-0.2, 6.0))]) for p in lights]
    inside = [h for h in holes if triangle.contains(h)]
    m.flat(triangle.difference(unary_union(inside)) if inside else triangle, -0.34, "membrane", WHITE, joints(3.0, 9.0), turn=TURN, fine=6.0)
    for h in inside:
        m.round(h, -0.5, -0.05, "paint", LIGHT_GREY)
        m.flat(h, -0.05, "skylight", (0.05, 0.16, 0.34), joints(1.2, 1.2), turn=TURN)
    m.round(triangle, -1.5, -0.34, "paint", WHITE)
    m.flat(triangle, -1.5, "panel", PALE, joints(2.4, 2.4), down=True, turn=TURN)
    m.round(triangle.buffer(-6.0), GROUND, -1.5, "glazing", CLEAR_GLASS, joints(1.5, 2.3), floor=GROUND)
    deck = outline(OPEN_DECK).buffer(0)
    garage(m, deck, (-16.4,), NORTH_DECK)
    m.flat(deck.buffer(-0.28), NORTH_DECK + 0.01, "concrete", CONCRETE, joints(9.0, 9.0), turn=TURN, fine=6.0)
    ramp_tower(m, np.array([946.0, 1125.0]), 21.0, 5.5, GROUND, -7.4)
    south = outline(SOUTH).buffer(0)
    garage(m, south, tuple(np.linspace(GROUND, SOUTH_DECK, 8)[:-1]), SOUTH_DECK)
    m.flat(south.buffer(-0.28), SOUTH_DECK + 0.01, "concrete", (0.66, 0.63, 0.57), joints(9.0, 9.0), turn=TURN, fine=6.0)
    corner = np.array([948.5, 705.0])
    ramp_tower(m, corner, 15.7, 6.0, GROUND, SOUTH_DECK)
    m.prism(Point(corner).buffer(16.0, quad_segs=16), 10.9, 11.6, "concrete", SPANDREL, joints(6.0), top=("concrete", CONCRETE, joints(6.0, 6.0)), bottom=True)


def ramp_tower(m, middle, radius, eye, foot, top):
    """The round towers in which cars drive up: a coil of concrete bands around an open middle."""
    turns = (top - foot) / 3.6
    steps = int(turns * 48)
    for r, inwards in ((radius, False), (eye, True)):
        t = np.linspace(0, 2 * np.pi * turns, steps + 1)
        ring = np.stack([np.cos(t), np.sin(t)], 1)
        z = foot + 3.6 * t / (2 * np.pi)
        for low, high, way in ((-0.4, 0.95, 1), ):
            rows = np.array([np.c_[middle + ring * r, np.minimum(z + h, top + 0.95)] for h in (low, high)])
            normals = np.concatenate([np.c_[ring * (-1 if inwards else 1), np.zeros(len(t))]] * 2)
            uv = np.concatenate([np.stack([t * r, np.full(len(t), h)], 1) for h in (low, high)])
            k, n = np.arange(steps), steps + 1
            m.add(rows.reshape(-1, 3), normals, uv, np.concatenate([np.stack((k, k + 1, k + 1 + n), 1), np.stack((k, k + 1 + n, k + n), 1)]),
                  "concrete", SPANDREL, joints(6.0))
            other = np.array([np.c_[middle + ring * (r - (0.25 if not inwards else -0.25)), np.minimum(z + h, top + 0.95)] for h in (0.0, high)])
            m.add(other.reshape(-1, 3), -normals, uv, np.concatenate([np.stack((k, k + 1, k + 1 + n), 1), np.stack((k, k + 1 + n, k + n), 1)]),
                  "concrete", SPANDREL, joints(6.0))
    t = np.linspace(0, 2 * np.pi * turns, steps + 1)
    ring = np.stack([np.cos(t), np.sin(t)], 1)
    z = np.minimum(foot + 3.6 * t / (2 * np.pi), top)
    for lift, down in ((0.0, False), (-0.35, True)):
        rows = np.array([np.c_[middle + ring * r, z + lift] for r in np.linspace(eye, radius, 4)])
        m.grid(rows, "concrete", CONCRETE, joints(6.0, 5.0), down=down)
    for a in np.linspace(0, 2 * np.pi, 17)[:-1]:
        p = middle + np.array([np.cos(a), np.sin(a)]) * (radius - 0.8)
        m.block(p, (np.cos(a), np.sin(a)), 0.9, 0.5, foot, top, "concrete", SPANDREL, bottom=False, fine=9.0)


def models():
    rng = np.random.default_rng(31)
    blocks, houses, parks = Big("office"), Big("hotel"), Big("garages")
    office(blocks, rng)
    garden(blocks)
    hotel(houses, rng)
    garages(parks)
    return [blocks, houses, parks]


__all__ = ["LineString", "Point", "models"]
