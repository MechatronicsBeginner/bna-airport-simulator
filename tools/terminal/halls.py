"""The flat-roofed buildings around the wave roof: check-in halls, the arrivals building, the roots of the concourses."""
import json
import sys
from pathlib import Path

import numpy as np
from big import Big, joints, polygons, unit
from frame import (ACROSS, ALONG, CLEAR_GLASS, DARK_GREY, DEPARTURES, GREEN_GLASS, GREY, GROUND, LIGHT_GREY, PALE, RAMP, ROOF_BLACK, ROOF_WHITE,
                   TEAL, TERRACOTTA, TURN, WHITE, outline, patch, place)
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "ground"))
import concourse  # noqa: E402

# outline, height of the roof, foot, black or white roof; measured in the laser scan
BLOCKS = {
    "check_in_north": ("772.1,856.2 803.4,865.7 822.3,927.7 777.9,941.8 760.9,888.8 771.7,885.3 767.8,869.7", -1.29, GROUND, "white"),
    "check_in_south": ("809,680.5 806.8,690.5 835.2,699.5 831.5,712.6 857.6,720.6 860.4,703 868,694 879,685 892,673.5 907,660.2 895.2,648.5 "
                       "888.8,639.8 845.8,637 827.8,653.8 803,671.5", -1.27, GROUND, "white"),
    "arrivals_north": ("683.6,855.2 716.5,842.6 720.4,844.6 738.8,832.5 743,825.2 753.8,794.5 752.8,789.5 738.5,786 712.2,777.2 706.4,777.6", 3.38, RAMP, "white"),
    # the scan of 2022 shows only the north of this one, the FAA's chart of 2026 all of it
    "arrivals_south": ("748,645 727.8,718.4 758,727.2 773.2,731.6 776.4,716.4 778.8,707.2 780.2,693.8 765.5,673", 3.38, RAMP, "white"),
    "arrivals_middle": ("706.4,777.6 727.8,718.4 760,727.5 740,787", 2.6, RAMP, "white"),
    "centre_north": ("722.8,839.5 708.5,845.2 723.8,869 748.8,874.8 762,887.8 772.8,884.5 768.2,868 772.5,855.5 785.2,858.5 795.5,820.2 791.5,812 "
                     "752.5,821.8 744,819.8 738.8,832.5", -3.26, GROUND, "black"),
    "beside_north": ("744.8,819.8 756,825.8 769.5,822.6 792.5,814.5 793.8,810.5 769,802.2 751.5,797.5", 1.13, GROUND, "black"),
    "beside_south": ("779.2,732.5 815,743.5 814.2,738.5 803.2,718.5 792.5,708.8 779.5,708.8 775.2,718.2", 1.16, GROUND, "black"),
    "front_south": ("814.8,743.5 829,748 838.5,715 831.5,712.8 824.5,734.2 814.2,738.8", 0.10, GROUND, "white"),
    "front_north": ("785.2,858.5 797,847.8 805.8,823.5 806.5,815.2 794.2,810.5 795.5,820.2", 0.10, GROUND, "white"),
    "low_north": ("797,847.8 789.5,846 785.2,858.5 803.4,865.7 811,866.5 814.5,853.4 823.6,850.8 826.4,844 813,838.2 819,821.2 807.5,815", -1.29, GROUND, "black"),
    "low_south": ("829,748.2 840,751.2 846.5,732 861,735 863.8,724 857.6,720.6 838.5,715", -1.27, GROUND, "black"),
    "pavilion": ("713.2,888.2 718,898.2 737,904.5 742.2,904.8 752.2,900.2 748.2,885.8 722.2,879 713,883", -0.91, GROUND, "white"),
    "root_b": ("683.6,855.2 660.5,865.2 641.5,871 630,877.5 630,906.8 647.2,903.2 663.8,891 690,881.5 707.8,881.2 724.2,874.5 725.5,872.2 716.2,851 "
               "708.5,845.2", -4.06, RAMP, "black"),
    "root_c": ("778.8,707.2 792.5,708.8 803.2,718.5 814.2,738.8 824.5,734.2 835.2,700 806.8,690.5 809,681 796.8,664.8 803.5,658.2 788,633 778.8,637.5 "
               "745,585 748,580 707.8,580 706.8,593.2 717.2,609.2 722.5,606.2 736.2,627.5 731.2,632.5 738,641.5 745.5,641.5 765.5,673 780.2,693.8",
               -3.42, RAMP, "black"),
}
METAL = ("panel", GREY, joints(1.5, 0.9))
# the gates T1 to T6: their outer wall from north to south, how far the storey above it stands back, and where that storey begins
WEST_WALL = np.array([(682.5, 856.3), (748.0, 645.0)])
SET_BACK = 0.45
OVER_GATES = concourse.D_FLOOR + concourse.TOP - 0.15
ALONG_GATES = {"arrivals_north": [(683.6, 855.2), (706.4, 777.6)], "arrivals_middle": [(706.4, 777.6), (727.8, 718.4)],
               "arrivals_south": [(727.8, 718.4), (748.0, 645.0)]}


def finished():
    """The concourses that stand already, with their own walls (tools/ground/concourse.py), and the outline of the whole terminal on the map."""
    items = json.load(open(HERE.parents[1] / "data/airport/buildings.json"))["items"]
    outline_ = next(Polygon(np.array(item["points"]).reshape(-1, 2)).buffer(0) for item in items if item["id"] == "b3104")
    return concourse.pieces(outline_), outline_


def _shape(text):
    shape = outline(text).buffer(0)
    return max(polygons(shape), key=lambda p: p.area)


def body(m, shape, foot, roof, roof_look, wall=METAL, rim=0.55, color=None):
    """Walls, a rim with a pale cap, and a roof inside it."""
    kind, paint, size = wall
    m.round(shape, foot, roof + rim, kind, paint, size, floor=foot)
    inner = shape.buffer(-0.45, join_style="mitre")
    m.flat(shape.difference(inner), roof + rim, "paint", PALE if roof_look == "white" else LIGHT_GREY)
    m.round(inner, roof, roof + rim, "membrane", PALE, joints(3.0), inwards=True)
    if roof_look == "white":
        # light metal border, then the sheets
        field = inner.buffer(-1.6, join_style="mitre")
        m.flat(inner.difference(field), roof, "membrane", WHITE, joints(3.0), turn=TURN)
        m.flat(field, roof, "membrane", color or ROOF_WHITE, joints(3.0, 12.0), turn=TURN, fine=6.0)
    else:
        m.flat(inner, roof, "membrane", color or ROOF_BLACK, joints(3.0, 12.0), turn=TURN, fine=6.0)


def plant(m, shape, roof, rng, count):
    """Machines on a roof: air handlers on frames, exhaust hoods, pipes on blocks."""
    inside = shape.buffer(-4.0)
    if inside.is_empty:
        return
    west, south, east, north = inside.bounds
    done = []
    for _ in range(count * 12):
        p = rng.uniform((west, south), (east, north))
        if len(done) >= count or not inside.contains(LineString([p, p + 0.1])) or any(np.hypot(*(p - q)) < 7 for q in done):
            continue
        done.append(p)
        if rng.random() < 0.55:
            long, wide, high = rng.uniform(2.4, 5.2), rng.uniform(1.6, 2.3), rng.uniform(1.3, 2.1)
            m.block(p, ALONG, long, wide, roof + 0.35, roof + 0.35 + high, "panel", LIGHT_GREY, joints(1.2, 0.0))
            for a in (-0.4, 0.4):
                m.block(p + ALONG * long * a, ACROSS, wide, 0.2, roof, roof + 0.35, "paint", DARK_GREY, bottom=False)
            m.turned(p + ALONG * long * 0.22, [(0.55, roof + 0.35 + high), (0.55, roof + 0.55 + high), (0.05, roof + 0.55 + high)], "dark", (0.1, 0.1, 0.1), 14)
        else:
            m.turned(p, [(0.35, roof), (0.35, roof + 0.7), (0.6, roof + 0.75), (0.6, roof + 1.1), (0.02, roof + 1.25)], "paint", GREY, 12)


def side(shape, near, far):
    """The stretch of an outline between the corners nearest to two places, going round counterclockwise."""
    ring = np.array(shape.exterior.coords[:-1]) if shape.exterior.is_ccw else np.array(shape.exterior.coords[:-1])[::-1]
    a, b = (int(np.argmin(np.hypot(*(ring - np.array(p)).T))) for p in (near, far))
    return ring[a:b + 1] if a <= b else np.concatenate([ring[a:], ring[:b + 1]])


def glass_front(m, line, low, high, posts=1.5, rows=1.45, out=0.12):
    """Green glass in front of a wall, with dark posts that stand out from it."""
    line = np.asarray(line, float)
    ways = unit(np.diff(line, axis=0))
    outs = np.stack([ways[:, 1], -ways[:, 0]], 1)
    for a, b, way, o in zip(line[:-1], line[1:], ways, outs):
        long = float(np.linalg.norm(b - a))
        m.wall([a + o * out, b + o * out], low, high, "glazing", GREEN_GLASS, joints(posts, rows))
        for k in range(int(long / 6.0) + 1):
            m.block(a + way * min(k * 6.0 + 0.05, long) + o * (out + 0.06), way, 0.10, 0.22, low, high, "paint", (0.13, 0.14, 0.15))
        middle = (a + b) / 2 + o * (out / 2 + 0.05)
        for z in (low - 0.12, high):
            m.block(middle, way, long + 0.2, out + 0.18, z, z + 0.14, "paint", LIGHT_GREY)


def over_gates(m, shape, roof):
    """The upper storey above the gates T1 to T6. Passengers from abroad walk along its ribbon of glass to the border control."""
    way = unit(WEST_WALL[1] - WEST_WALL[0])
    out = np.array([way[1], -way[0]])
    ring = np.array(shape.exterior.coords) if shape.exterior.is_ccw else np.array(shape.exterior.coords)[::-1]
    for a, b in zip(ring[:-1], ring[1:]):
        long = float(np.linalg.norm(b - a))
        if long < 4.0 or abs((a - WEST_WALL[0]) @ out + SET_BACK) > 0.1 or abs((b - WEST_WALL[0]) @ out + SET_BACK) > 0.1:
            continue
        low, high = roof - 4.3, roof - 1.5
        p, q = a + unit(b - a) * 1.5 + out * 0.10, b - unit(b - a) * 1.5 + out * 0.10
        m.wall([p, q], low, high, "glazing", CLEAR_GLASS, joints(1.524, 1.4), fine=3.0)
        for z in (low - 0.14, high):
            m.block((p + q) / 2, unit(q - p), long - 2.7, 0.34, z, z + 0.14, "paint", WHITE)
        for d in np.arange(0.0, long - 3.0, 9.144):
            m.block(p + unit(q - p) * d, unit(q - p), 0.22, 0.30, low, high, "paint", WHITE)


def outlines():
    """The final outline of every block, and what stands around them already. A higher roof wins where two outlines touch."""
    shapes = {name: _shape(row[0]) for name, row in BLOCKS.items()}
    # the walls at the gates T1 to T6 end below the arrivals building's roof, so its walls go on above them
    *piers, west_gates = finished()[0]
    taken = list(piers)
    for name in sorted(BLOCKS, key=lambda name: -BLOCKS[name][1]):
        shape = shapes[name].difference(unary_union([s.buffer(0.02, join_style="mitre") for s in taken]))
        if name in ALONG_GATES:
            # the scan's outlines run up to three metres beside the wall, so they are drawn out to one straight line
            line = unit(WEST_WALL[1] - WEST_WALL[0])
            back = np.array([-line[1], line[0]])
            start = WEST_WALL[0] + back * SET_BACK
            a, b = (start + line * ((np.array(corner) - start) @ line) for corner in ALONG_GATES[name])
            shape = unary_union([shape, Polygon([a, b, b + back * 6.0, a + back * 6.0])])
            shape = shape.intersection(Polygon([a - line * 30, b + line * 30, b + line * 30 + back * 200, a - line * 30 + back * 200]))
        shapes[name] = max(polygons(shape), key=lambda p: p.area)
        taken.append(shapes[name])
    return shapes, taken, west_gates


def models():
    rng = np.random.default_rng(17)
    m = Big("halls")
    shapes, taken, west_gates = outlines()
    for name in sorted(BLOCKS, key=lambda name: -BLOCKS[name][1]):
        _, roof, foot, look = BLOCKS[name]
        gates = name.startswith("arrivals")
        body(m, shapes[name], OVER_GATES if gates else foot, roof, look)
        if gates:
            over_gates(m, shapes[name], roof)
            for part in polygons(shapes[name].difference(west_gates.buffer(0.1))):
                m.round(part, foot, OVER_GATES, *METAL, floor=foot)
        plant(m, shapes[name], roof, rng, max(1, int(shapes[name].area / 420)))
    # low roofs close what the scan's outlines leave open between them
    inner = unary_union([finished()[1], concourse.WEST_HALL]).intersection(concourse.HALL_ROOF)
    gaps = inner.difference(unary_union([s.buffer(0.35, join_style="mitre") for s in taken] + [patch(-44, 8, 87, 68), concourse.CONCOURSE_A, west_gates]))
    for part in polygons(gaps.buffer(-0.6, join_style="mitre").buffer(0.6, join_style="mitre")):
        if part.area > 6:
            body(m, part, RAMP, -4.4, "black")
    # green glass round the corner to the garage; the fronts at the curb stand in front.py
    north = shapes["check_in_north"]
    corner = side(north, (822.3, 927.7), (777.9, 941.8))
    glass_front(m, [corner[0], corner[0] + unit(corner[-1] - corner[0]) * 29.0], -9.4, -2.3)
    glass_front(m, side(shapes["check_in_south"], (895.2, 648.5), (907, 660.2)), -9.4, -2.3)
    # rows of teal skylights and domes over the roots of the concourses
    for u, v in ((-31.0, 118.0), (-46.0, 124.0), (-25.0, -36.0), (-40.0, -84.0), (-44.0, -104.0)):
        ridge(m, place(u, v), ACROSS if v < 0 else ALONG, 8.5, 4.2, -4.06 if v > 0 else -3.42)
    dome(m, place(-35.0, 104.0), 3.2, -4.06)
    dome(m, place(1.0, -26.0), 3.2, -3.42)
    return [m]


def ridge(m, middle, way, long, wide, roof):
    """A skylight like a small glass house."""
    way = unit(way)
    out = np.array([-way[1], way[0]])
    m.block(middle, way, long + 0.3, wide + 0.3, roof, roof + 0.45, "paint", LIGHT_GREY, bottom=False)
    ends = [middle - way * long / 2, middle + way * long / 2]
    for s in (-1, 1):
        rows = [[np.r_[p + out * s * wide / 2, roof + 0.45] for p in ends], [np.r_[p, roof + 1.75] for p in ends]]
        m.grid(np.array(rows), "skylight", TEAL, joints(1.2), fine=6.0)
    for p, turn in ((ends[0], -1), (ends[1], 1)):
        a, b = p + out * wide / 2 * turn, p - out * wide / 2 * turn
        m.add([(*b, roof + 0.45), (*a, roof + 0.45), (*p, roof + 1.75)], [(*(way * turn), 0.0)] * 3, [(0, 0), (wide, 0), (wide / 2, 1.3)], [(0, 1, 2)],
              "skylight", TEAL, joints(1.2))


def dome(m, middle, radius, roof):
    turn = np.linspace(0, np.pi / 2, 7)
    m.turned(middle, [(radius + 0.2, roof), (radius + 0.2, roof + 0.5), (radius, roof + 0.5)], "paint", LIGHT_GREY, 32)
    m.turned(middle, [(radius * np.cos(t), roof + 0.5 + radius * 0.55 * np.sin(t)) for t in turn[:-1]] + [(0.02, roof + 0.5 + radius * 0.55)], "skylight", TEAL, 32)


__all__ = ["BLOCKS", "Polygon", "body", "glass_front", "models", "patch", "plant", "side"]
