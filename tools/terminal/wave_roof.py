"""The wave roof with the great hall under it and the footbridge to the garage's plaza."""
import numpy as np
from big import Big, joints, unit
from frame import (ACROSS, ALONG, BLACK, CLEAR_GLASS, DARK_GREY, GREY, LAMP, LIGHT_GREY, PALE, PLAZA, ROOF_METAL, STEEL, STRUT, TEAL,
                   TURN, WHITE, WOOD, own, patch, place, spot)
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

RIDGE = PchipInterpolator(*np.array([
    (-44, 8.0), (-42, 8.8), (-38, 10.3), (-34, 11.2), (-30, 12.0), (-26, 12.4), (-22, 12.5), (-18, 12.5), (-14, 12.35), (-10, 12.0), (-6, 11.5),
    (-2, 10.9), (2, 10.3), (6, 9.95), (10, 9.7), (18, 9.5), (22, 9.4), (30, 9.35), (38, 9.5), (42, 9.7), (46, 10.1), (50, 10.4), (54, 10.7),
    (58, 11.2), (62, 11.5), (66, 11.9), (70, 12.2), (74, 12.6), (78, 13.1), (82, 13.4), (86, 13.7), (90, 14.1), (94, 14.4), (98, 14.8),
    (102, 15.1), (108, 15.4), (114, 15.4), (118, 15.3), (122, 15.1), (126, 14.8), (130, 14.1), (134, 13.6), (138, 13.1), (142, 12.7),
    (146, 12.5), (150, 12.1), (154, 11.3), (158, 11.1), (162, 11.3)], float).T)
WEST, EAST, MIDDLE, HALF = -44.0, 158.0, 38.0, 34.9
# metres from the middle line, and metres below the ridges
FIELD = [(0, 0.5), (6, 0.53), (12, 0.64), (17.3, 0.8)]
CREST = [(18.7, 0.0), (20, 0.1), (22, 0.5), (24, 1.0), (26, 1.5), (27.3, 1.82)]
BROW = [(28.8, 1.85), (30, 1.87), (32, 2.2), (33.5, 2.6), (HALF, 3.0)]
THICK = 3.7
LEVEL = 32.5  # the ceiling is flat out to here, then it slopes up to the edge
SKYLIGHTS = [(u, -18, 18) for u in (-34, -26, -19, -12, -5, 1, 34.5, 53.5, 59, 64.5)] + \
            [(u, a, b) for u in (95, 101, 107) for a, b in ((-16, -6.5), (-4.75, 4.75), (6.5, 16))] + \
            [(u, a, b) for u in (118.5, 124.5) for a, b in ((-16, -8), (8, 16))] + [(144.5, -16, -10.5), (144.5, 10.5, 16)]
RAISED = (128.0, 158.6, -9.0, 9.0, 13.4)  # the flat piece at the eastern end


def tip(half):
    """The corners at the eastern end reach further out than its middle."""
    return EAST + 3.6 * (np.abs(half) / HALF) ** 3


def drop(u):
    """How much of the slope towards the long edges is left: the eastern corners sweep up."""
    return np.interp(u, [118, 134, 150, 158, 161.6], [1.0, 0.76, 0.74, 0.2, 0.0])


def top(u, half):
    """Height of the roof."""
    half = np.abs(half)
    table = np.array(FIELD + [(17.4, 1.05), (18.6, 1.05)] + CREST + [(27.4, 2.2), (28.7, 2.2)] + BROW)
    below = np.interp(half, table[:, 0], table[:, 1])
    return RIDGE(u) - np.where(half > 18.7, below * drop(u), below)


def under(u, half):
    """Height of the ceiling. It thins out towards the eastern edge."""
    thick = np.interp(u, [WEST, 138, EAST, EAST + 3.6], [THICK, THICK, 0.5, 0.35])
    half = np.abs(half)
    edge = top(u, HALF) - 0.3
    flat = RIDGE(u) - thick
    return np.where(half <= LEVEL, flat, flat + (np.maximum(edge, flat) - flat) * (half - LEVEL) / (HALF - LEVEL))


def ceiling(east, north):
    u, v = own(east, north)
    return under(np.clip(u, WEST, EAST + 3.6), v - MIDDLE)


def _along(end, step=1.6):
    return np.linspace(WEST, end, round((EAST - WEST) / step) + 1)


def _strip(m, halves, below, side, kind, color, size):
    """A long strip of the roof between two distances from the middle line."""
    rows = []
    for half, lower in zip(halves, below):
        u = _along(tip(half))
        rows.append(spot(u, np.full(len(u), MIDDLE + side * half), RIDGE(u) - lower * (drop(u) if half > 18 else 1.0)))
    u = _along(EAST)
    girth = np.r_[0, np.cumsum(np.hypot(np.diff(halves), np.diff(below)))]
    uv = np.stack(np.meshgrid(u, girth), -1)
    m.grid(np.array(rows), kind, color, size, fine=9.0, uv=uv)


def roof():
    m = Big("wave_roof")
    seam = joints(0.5)
    field = sorted({(-h, b) for h, b in FIELD} | set(FIELD))
    _strip(m, [h for h, _ in field], [b for _, b in field], 1, "seam", ROOF_METAL, seam)
    for side in (-1, 1):
        # a gutter, the ridge, a second gutter, and the brow down to the edge
        for halves, below, color in (((17.3, 17.4, 18.6, 18.7), (0.8, 1.05, 1.05, 0.0), (0.30, 0.31, 0.32)),
                                     ((27.3, 27.4, 28.7, 28.8), (1.82, 2.2, 2.2, 1.85), (0.16, 0.16, 0.17))):
            for k in range(3):
                _strip(m, halves[k:k + 2], below[k:k + 2], side, "paint", color, 0)
        for table in (CREST, BROW):
            _strip(m, [h for h, _ in table], [b for _, b in table], side, "seam", ROOF_METAL, seam)
        # the lip along the edge, and the band under it that holds the lamps
        u = _along(tip(HALF))
        edge = place(u, np.full(len(u), MIDDLE + side * HALF))
        way = slice(None) if side < 0 else slice(None, None, -1)
        m.wall(edge[way], lambda e, n: ceiling(e, n), lambda e, n: top(own(e, n)[0], HALF), "paint", WHITE, fine=6.0)
    for half in np.linspace(-HALF, HALF, 24)[:-1]:
        ends = [half, half + 2 * HALF / 23]
        m.wall(place(tip(np.array(ends)), MIDDLE + np.array(ends)), lambda e, n: ceiling(e, n) - 0.02,
               lambda e, n: top(np.minimum(own(e, n)[0], 161.6), own(e, n)[1] - MIDDLE), "paint", WHITE, fine=6.0)
    west = place(np.full(24, WEST), np.linspace(MIDDLE + HALF, MIDDLE - HALF, 24))
    m.wall(west, ceiling, lambda e, n: top(WEST, own(e, n)[1] - MIDDLE), "panel", LIGHT_GREY, joints(3.0, 1.2), fine=6.0)
    _on_top(m)
    return m


def _on_top(m):
    """Skylights, exhaust hoods, the walkway for the roofers and the flat raised piece."""
    for u, a, b in SKYLIGHTS:
        v = np.linspace(a, b, max(2, round((b - a) / 3)))
        low = top(u, v)
        outline = np.concatenate([place(np.full(len(v), u - 1.0), MIDDLE + v), place(np.full(len(v), u + 1.0), MIDDLE + v)[::-1]])
        height = PchipInterpolator(v, low + 0.35)
        level = lambda e, n, h=height, lo=a, hi=b: h(np.clip(own(e, n)[1] - MIDDLE, lo, hi))  # noqa: E731
        m.wall(outline[::-1], lambda e, n: level(e, n) - 0.8, level, "paint", LIGHT_GREY, closed=True, fine=6.0)
        m.flat(patch(u - 1.0, MIDDLE + a, u + 1.0, MIDDLE + b), lambda e, n: level(e, n) + 0.01, "skylight", TEAL, joints(1.2, 0), turn=TURN + np.pi / 2,
               fine=6.0)
    middle = place(74.0, MIDDLE)
    m.turned(middle, [(3.7, RIDGE(74.0) - 0.9), (3.7, RIDGE(74.0) + 0.1), (3.45, RIDGE(74.0) + 0.16)], "paint", LIGHT_GREY, 40)
    m.turned(middle, [(3.45, RIDGE(74.0) + 0.16), (0.01, RIDGE(74.0) + 0.5)], "skylight", (0.05, 0.20, 0.42), 40)
    for u, v in ((-13, 20), (-13, 41), (39, 20), (38, 41), (65.5, 20), (65, 41)):
        base = top(u, v - MIDDLE)
        m.block(place(u, v), ALONG, 1.7, 1.5, base - 0.3, base + 0.5, "paint", PALE)
        m.turned(place(u, v), [(0.55, base + 0.5), (0.55, base + 1.4), (0.85, base + 1.5), (0.85, base + 2.0), (0.3, base + 2.3), (0.01, base + 2.3)],
                 "paint", DARK_GREY, 14)
    for half in (-18.5, 18.5):  # beside the gutters
        u = _along(EAST - 26, 3.0)
        rows = [spot(u, np.full(len(u), MIDDLE + h), top(u, half * 0.9) + 0.06) for h in (half * 0.9 - 0.35, half * 0.9 + 0.35)]
        m.grid(np.array(rows), "membrane", WHITE, joints(1.5), fine=9.0)
    for u in (46.0, 71.0, 116.0, 122.0):
        h = np.linspace(-16.4, 16.4, 12)
        rows = [spot(np.full(12, x), MIDDLE + h, top(x, h) + 0.06) for x in (u - 0.35, u + 0.35)]
        m.grid(np.array(rows), "membrane", WHITE, joints(1.5), fine=9.0)
    u0, u1, v0, v1, high = RAISED
    for v, way in ((v0, 1), (v1, -1)):
        u = np.linspace(u0, u1, 12)[::way]
        m.wall(place(u, np.full(12, MIDDLE + v)), lambda e, n: top(np.minimum(own(e, n)[0], EAST), v0) - 0.05,
               lambda e, n: np.maximum(high, top(np.minimum(own(e, n)[0], EAST), v0)), "panel", ROOF_METAL, joints(3.0))
    m.flat(patch(u0, MIDDLE + v0, u1, MIDDLE + v1).difference(patch(130, MIDDLE - 1.75, 152, MIDDLE + 1.75)), high, "seam", ROOF_METAL, joints(0.5),
           turn=TURN, fine=6.0)
    m.round(patch(130, MIDDLE - 1.75, 152, MIDDLE + 1.75), high - 0.1, high + 0.4, "paint", LIGHT_GREY)
    m.flat(patch(130, MIDDLE - 1.75, 152, MIDDLE + 1.75), high + 0.4, "skylight", TEAL, joints(1.6, 1.8), turn=TURN)


def soffit():
    """The ceiling: narrow boards that look like wood, wells of the skylights, a coffer over the bridge, lamps along the edges."""
    m = Big("wave_ceiling")
    u = np.linspace(-HALF, HALF, 24)
    whole = unary_union([patch(WEST, MIDDLE - LEVEL, 118, MIDDLE + LEVEL)] +
                        [patch(118, MIDDLE + a, tip(max(abs(a), abs(b))), MIDDLE + b) for a, b in zip(u[:-1], u[1:]) if max(abs(a), abs(b)) <= HALF + 1])
    whole = whole.intersection(patch(WEST, MIDDLE - LEVEL, 170, MIDDLE + LEVEL)).buffer(0.01, join_style="mitre").buffer(-0.01, join_style="mitre")
    wells = [patch(x - 0.8, MIDDLE + a + 0.4, x + 0.8, MIDDLE + b - 0.4) for x, a, b in SKYLIGHTS if x != 144.5]
    coffer = patch(RAISED[0], MIDDLE - 7.6, 170, MIDDLE + 7.6)
    m.flat(whole.difference(unary_union(wells + [coffer])), ceiling, "slats", WOOD, down=True, turn=TURN + np.pi / 2, fine=2.6)
    for well in wells:
        m.round(well, lambda e, n: ceiling(e, n), lambda e, n: ceiling(e, n) + 1.5, "paint", WHITE, inwards=True, fine=2.0)
        m.flat(well, lambda e, n: ceiling(e, n) + 1.5, "lamp", (0.30, 0.36, 0.38), down=True)
    # the coffer rises towards the east between two white side walls, with light in its edges
    high = lambda e, n: np.interp(own(e, n)[0], [RAISED[0], EAST + 0.6], [float(under(RAISED[0], 0)), 12.9])  # noqa: E731
    inside = patch(RAISED[0], MIDDLE - 7.6, EAST + 0.5, MIDDLE + 7.6)
    hole = patch(147, MIDDLE - 1.9, 150.8, MIDDLE + 1.9)
    m.flat(inside.difference(hole), high, "slats", WOOD, down=True, turn=TURN + np.pi / 2, fine=2.6)
    m.round(hole, high, lambda e, n: high(e, n) + 0.6, "paint", WHITE, inwards=True)
    m.flat(hole, lambda e, n: high(e, n) + 0.6, "lamp", (0.32, 0.38, 0.40), down=True)
    for side in (-1, 1):
        line = place(np.linspace(RAISED[0], EAST + 0.5, 12)[::side], np.full(12, MIDDLE + side * 7.6))
        m.wall(line[::-1], ceiling, high, "paint", WHITE)
        glow = np.linspace(RAISED[0] + 1, EAST - 0.5, 10)
        rows = [np.c_[place(glow, np.full(10, MIDDLE + side * h)), high(*place(glow, np.full(10, MIDDLE + side * h)).T) - 0.04] for h in (7.15, 7.5)]
        m.grid(np.array(rows), "lamp", (0.62, 0.50, 0.33), down=True)
        # the sloping band under the long edges
        halves = np.linspace(LEVEL, HALF, 4)
        x = _along(EAST + 0.8, 1.2)
        rows = [spot(x, np.full(len(x), MIDDLE + side * h), under(x, h)) for h in halves]
        m.grid(np.array(rows), "panel", PALE, joints(2.4), down=True, fine=6.0)
        for x in np.arange(WEST + 1.4, EAST - 0.8, 2.41):
            h0, h1 = LEVEL + 0.75, LEVEL + 1.75
            rows = [[np.r_[place(x + s, MIDDLE + side * h), under(x + s, h) - 0.03] for s in (-0.72, 0.72)] for h in (h0, h1)]
            m.grid(np.array(rows), "lamp", LAMP, down=True)
    return m


BRIDGE_DECK = PchipInterpolator([60, 87, 92, 112, 138, 150, 158, 170], [0.4, 0.4, 0.42, 0.8, 1.14, 1.16, PLAZA, PLAZA])
LOWER = (105.0, 117.1, 128.9, 139.3, 147.5)
UPPER = (99.0, 111.2, 122.9, 133.0, 142.8)


def deck_edge(u, side):
    """The bridge widens towards the plaza."""
    return np.interp(u, [87, 103, 134, 170], [33.0, 33.0, 29.5, 27.5] if side < 0 else [43.0, 43.0, 45.0, 46.5])


def bridge():
    """Deck, glass railing, the pairs of leaning struts that carry it from the roof, and the round columns."""
    m = Big("footbridge")
    x = np.linspace(87, 160, 30)
    south, north = place(x, deck_edge(x, -1)), place(x, deck_edge(x, 1))
    level = lambda e, n: BRIDGE_DECK(own(e, n)[0])  # noqa: E731
    plan = Polygon(np.concatenate([south, north[::-1]]))
    m.flat(plan, level, "concrete", (0.70, 0.68, 0.65), joints(6.0, 5.0), turn=TURN, fine=2.0)
    m.flat(plan, lambda e, n: level(e, n) - 0.95, "panel", LIGHT_GREY, joints(3.0, 1.5), down=True, turn=TURN, fine=2.5)
    for line in (south, north[::-1]):
        m.wall(line, lambda e, n: level(e, n) - 0.95, lambda e, n: level(e, n) + 0.12, "panel", LIGHT_GREY, joints(3.0), fine=2.5)
        inner = np.array(LineString(line).parallel_offset(0.12, "left").coords)
        m.wall(inner[::-1], level, lambda e, n: level(e, n) + 0.12, "paint", LIGHT_GREY, fine=2.5)
        run = LineString(line)
        rail = [np.array(run.interpolate(d).coords[0]) for d in np.arange(0, run.length, 1.52)]
        # panes with a gap between them, a handrail on brackets inside
        for a, b in zip(rail[:-1], rail[1:]):
            way = unit(b - a)
            a, b = a + way * 0.012, b - way * 0.012
            z = [float(level(*np.array([p]).T)[0]) for p in (a, b)]
            for way_round in (1, -1):
                ends = np.array([a, b])[::way_round]
                m.wall(ends, lambda e, n, z=z: np.mean(z) + 0.06, lambda e, n, z=z: np.mean(z) + 1.12, "paint", (0.55, 0.75, 0.72), material="glass")
        side = np.array([-(line[1] - line[0])[1], (line[1] - line[0])[0]])
        side = unit(side)
        hand = np.array(rail) + side * 0.16
        spots = np.c_[hand, [float(level(*np.array([p]).T)[0]) + 0.92 for p in hand]]
        for a, b in zip(spots[:-1], spots[1:]):
            m.bar(a, b, 0.024, "steel", STEEL, 8, caps=False)
    for side in (-1, 1):
        for k, foot in enumerate(LOWER):
            low = np.r_[place(foot, deck_edge(foot, side) + side * 0.28), BRIDGE_DECK(foot) - 0.35]
            heads = [UPPER[k]] + ([UPPER[k + 1]] if k + 1 < len(UPPER) else [])
            for head in heads:
                h = 30.0 if side < 0 else 46.0
                high = np.r_[place(head, h), under(head, h - MIDDLE) + 0.1]
                _strut(m, low, high)
    for v in (27.0, 49.0):
        foot = place(135.0, v)
        ceil = float(under(135.0, v - MIDDLE))
        m.turned(foot, [(0.98, -16.4), (0.98, -11.6), (0.775, -11.45), (0.775, ceil)], "steel", (0.50, 0.49, 0.47), 28)
        for z in (-6.0, -1.0, 4.0, 9.0):
            m.turned(foot, [(0.779, z), (0.779, z + 0.03)], "dark", BLACK, 28)
    return m


def _strut(m, low, high):
    """A tube that thins at both ends into a flat plate with a pin."""
    way = unit(high - low)
    a, b = low + way * 0.9, high - way * 0.9
    m.bar(low + way * 0.55, a, 0.10, "paint", STRUT, 14, 0.20, caps=False)
    m.bar(a, b, 0.20, "paint", STRUT, 18, caps=False)
    m.bar(b, high - way * 0.55, 0.20, "paint", STRUT, 14, 0.10, caps=False)
    flat = unit(np.r_[way[:2], 0.0])
    for end, sign in ((low, 1), (high, -1)):
        m.bar(end - way * sign * 0.2, end + way * sign * 0.7, 0.085, "paint", STRUT, 8)
        across = np.cross(way, [0, 0, 1.0])
        across = unit(np.cross(across, way)) if np.linalg.norm(across) < 1e-3 else unit(across)
        m.bar(end + way * sign * 0.05 - across * 0.2, end + way * sign * 0.05 + across * 0.2, 0.07, "steel", STEEL, 10)
    return flat


GLASS_FOOT, HALL_FLOOR = 5.2, 0.4


def hall():
    """What stands under the roof: glass on both sides and at the front, the floor behind it, big columns, the entrance from the bridge."""
    m = Big("great_hall")
    sides = ((10.0, 1), (66.0, -1))
    for v, way in sides:
        # blank wall over the inner roofs, then glass above a dark band
        m.wall(place(np.array([WEST + 3, 18.0])[::way], np.array([v, v])), 0.8, ceiling, "panel", GREY, joints(3.0, 1.2))
        m.wall(place(np.array([18.0, 80.0])[::way], np.array([v, v])), -0.2, GLASS_FOOT, "panel", DARK_GREY, joints(3.0, 1.3))
        m.wall(place(np.array([18.0, 80.0])[::-way], np.array([v, v])), HALL_FLOOR, GLASS_FOOT, "panel", PALE, joints(3.0, 1.3))
        _curtain(m, place(np.array([18.0, 80.0])[::way], np.array([v, v])), GLASS_FOOT)
    m.wall(place(np.array([WEST + 3, WEST + 3]), np.array([66.0, 10.0])), 2.6, ceiling, "glazing", CLEAR_GLASS, joints(1.5, 1.9))
    front = [(80.0, 10.0), (80.0, 22.0), (87.0, 22.0), (87.0, 33.0)], [(87.0, 43.0), (87.0, 54.0), (80.0, 54.0), (80.0, 66.0)]
    for line in front:
        u, v = np.array(line).T
        _curtain(m, place(u, v), HALL_FLOOR)
    _curtain(m, place(np.array([87.0, 87.0]), np.array([33.0, 43.0])), 4.6)
    _entrance(m)
    floor = unary_union([patch(WEST + 3, 10, 80, 66), patch(80, 22, 87, 54)])
    m.flat(floor, HALL_FLOOR, "pavers", (0.60, 0.58, 0.54), joints(1.2, 1.2), turn=TURN, fine=2.5)
    m.flat(patch(80, 22, 87, 54), HALL_FLOOR - 0.9, "panel", LIGHT_GREY, joints(3.0, 1.5), down=True, turn=TURN)
    m.wall(place(np.array([80, 87.0, 87.0, 80]), np.array([22, 22, 54.0, 54])), HALL_FLOOR - 0.9, HALL_FLOOR, "panel", LIGHT_GREY, joints(3.0))
    # the back of the hall, seen through the glass: warm boards, a white balcony, screens
    m.wall(place(np.array([20.0, 20.0]), np.array([10.0, 66.0])), HALL_FLOOR, ceiling, "slats", WOOD, fine=2.5)
    for u in (32.0, 50.0, 68.0):
        for v in (19.0, 57.0):
            m.turned(place(u, v), [(0.62, HALL_FLOOR), (0.62, float(under(u, v - MIDDLE)))], "steel", STEEL, 24)
    for u in np.arange(24.0, 78.0, 6.0):
        for v in (27.0, 38.0, 49.0):
            h = float(under(u, v - MIDDLE)) - 0.05
            m.grid([[spot(u + a, v + b, h) for a in (-0.12, 0.12)] for b in (-3.6, 3.6)], "lamp", LAMP, down=True)
    for v in (24.0, 45.0):  # screens with the flights
        m.block(place(58.0, v + 3), ACROSS, 5.0, 0.3, 2.8, 4.6, "dark", BLACK)
        m.wall(place(np.array([58.17, 58.17]), np.array([v + 0.7, v + 5.3])), 2.95, 4.45, "lamp", (0.10, 0.16, 0.28))
    m.wall(place(np.array([64.0, 64.0]), np.array([10.0, 66.0])), HALL_FLOOR, HALL_FLOOR + 1.05, "paint", WHITE)
    m.wall(place(np.array([63.8, 63.8]), np.array([66.0, 10.0])), HALL_FLOOR, HALL_FLOOR + 1.05, "paint", WHITE)
    m.flat(patch(63.8, 10, 64.0, 66), HALL_FLOOR + 1.05, "paint", WHITE)
    return m


def _curtain(m, line, foot):
    """Clear panes between dark posts, up to the ceiling."""
    line = np.asarray(line, float)
    m.wall(line, foot, ceiling, "paint", (0.5, 0.7, 0.7), material="glass", fine=8.0)
    for a, b in zip(line[:-1], line[1:]):
        way, long = unit(b - a), float(np.linalg.norm(b - a))
        count = max(1, round(long / 1.52))
        out = np.array([way[1], -way[0]])
        for k in range(count + 1):
            p = a + way * long * k / count
            high = float(ceiling(*p))
            heavy = k % 4 == 0
            m.block(p - out * 0.06, way, 0.10 if heavy else 0.065, 0.26 if heavy else 0.18, foot, high, "paint", BLACK, bottom=False, fine=5.0)
        top_here = min(float(ceiling(*a)), float(ceiling(*b)))
        for z in np.arange(foot, top_here + 3.0, 1.52):
            ends = [(a, b)]
            if z > top_here - 0.05:
                continue
            for p, q in ends:
                m.block((p + q) / 2 - out * 0.05, way, long, 0.13, z - 0.03, z + 0.03, "paint", BLACK, fine=6.0)


def _entrance(m):
    """Grey frame with the airport's name over sliding doors."""
    face = 87.0
    m.block(place(face - 0.6, 38.0), ACROSS, 10.0, 1.8, 3.05, 4.6, "panel", GREY, joints(2.0, 0.8))
    m.sign("airport", place(face + 0.31, 38.0), ACROSS, 8.6, 3.82)
    for v in (33.5, 42.5):
        m.block(place(face - 0.6, v), ACROSS, 1.0, 1.8, HALL_FLOOR, 3.05, "panel", GREY, joints(2.0, 0.8))
    for v in np.arange(34.0, 42.1, 1.0):
        m.block(place(face - 0.5, v), ACROSS, 0.06, 0.08, HALL_FLOOR, 3.05, "paint", STEEL, bottom=False)
    m.block(place(face - 0.5, 38.0), ACROSS, 8.0, 0.09, 2.72, 2.80, "paint", STEEL)
    m.wall(place(np.array([face - 0.5] * 2), np.array([34.0, 42.0])), HALL_FLOOR, 3.05, "paint", (0.6, 0.75, 0.75), material="glass")


def models():
    return [roof(), soffit(), bridge(), hall()]
