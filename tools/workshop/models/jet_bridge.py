"""An apron-drive jet bridge in parts that the game puts together: each gate has its own length, slope and angle.

Parts and where their origin lies (x right, y towards the aircraft, z up):
bridge_foot      the column's concrete foot, on the ground under the rotunda
bridge_rotunda   the round joint, at floor height in its middle; its column reaches 6.5 m down
bridge_walk      two metres of the fixed walkway, at floor height at its back end
bridge_post      the column below a long walkway, at floor height; its foot is the same as the rotunda's
bridge_tunnel_a, _b, _c   the telescoping tunnels from the inner to the outer one, at floor height in the middle of the back end
bridge_reach_a, _b, _c    the same for the stands that are farther away, with longer tunnels
bridge_lift      the frame that carries the outer tunnel, at floor height; its legs slide on the posts of the carriage
bridge_carriage  the posts and the beam on which the bridge rests, on the ground. It keeps the heading of the tunnels
bridge_bogie     what turns below that beam when the bridge steers: the axle with its motors and the hoop around it, on the ground
bridge_wheel     one of the two driven wheels, around its middle, with its outer face towards x
bridge_cab       the turning cab, at floor height above its pivot, looking along y at the aircraft
bridge_hood      the folding cover between the cab and the aircraft, from the cab's front and floor; drawn shorter along y it is folded. Its padded
                 edge follows the skin of the parked aircraft around the door, as data/aircraft_doors says where that is
bridge_landing   the platform with the service door: at floor height on the outer face of the tunnel's right wall, x points away from it
bridge_stairs    the flight, hung from the landing's back edge by its upper end, lying flat along -y; its wheels roll on the ground
The bridges at the satellite and of the new terminal hall are white, with smooth walls and thick loops of cable on their right side:
bridge_long_a, _b, _c   their tunnels
bridge_gallery   two metres of the closed walkway to the stands beyond the ends of the building
bridge_board     the black box over the cab that carries the gate's name on both sides, from the cab's roof up
"""
import sys
from pathlib import Path

from fittings import *  # noqa: F403
from bench import LineString, Model, Raw, np
from hold import Skin

sys.path.append(str(Path(__file__).resolve().parents[2] / "ground"))
import bridge_way  # noqa: E402

SKIN = (0.86, 0.87, 0.86)
FRAME = (0.50, 0.52, 0.54)
DARK = (0.10, 0.105, 0.11)
UNDER = (0.30, 0.31, 0.32)
SAFETY = (0.95, 0.60, 0.03)

WHITE = (0.90, 0.90, 0.88)

LENGTH, LONG = (kind[0] for kind in bridge_way.SETS)  # one tunnel, and one of the long bridges
WIDE = (1.86, 2.16, 2.46)
HIGH = (2.52, 2.76, 3.00)
SEAT = (0.0, -0.10, -0.20)  # how far the floor frame of each tunnel lies below the walking height


def build():
    return [foot(), rotunda(), curtain(), jamb(), walk(), post(), *(tunnel(k) for k in range(3)), *(tunnel(k, True) for k in range(3)), lift(), carriage(),
            bogie(), driven_wheel(), cab(), hood(), landing(), stairs(), *(tunnel(k, True, True) for k in range(3)), walk(True), board()]


def ribbed(length, high, pitch=0.20, deep=0.034, thick=0.004, crown=0.42):
    """A wall of folded sheet, standing: along y, up z, its ribs pointing to +x."""
    line, count = [], round(length / pitch)
    step = length / count
    flat, slope = step * crown, step * (0.5 - crown / 2) * 0.42
    y = 0.0
    line.append((0.0, 0.0))
    for k in range(count):
        a = k * step + (step - flat) / 2 - slope
        line += [(a, 0.0), (a + slope, deep), (a + slope + flat, deep), (a + 2 * slope + flat, 0.0)]
    line.append((length, 0.0))
    # laid as a band seen from above: x is the depth, y runs along
    path = LineString([(d, y) for y, d in line])
    return slab(path.buffer(thick / 2, cap_style="flat", join_style="mitre", mitre_limit=3), high, 0.0)


def slats(radius, start, stop, high, pitch=0.075, deep=0.012):
    """A roll-up curtain of upright slats on a circle about z, from one angle to another in degrees."""
    count = max(2, round(math.radians(abs(stop - start)) * radius / pitch))
    outer = []
    for k in range(count):
        a, b = (math.radians(start + (stop - start) * (k + q) / count) for q in (0.06, 0.94))
        middle = (a + b) / 2
        outer += [(math.cos(a) * radius, math.sin(a) * radius), (math.cos(middle) * (radius + deep), math.sin(middle) * (radius + deep)),
                  (math.cos(b) * radius, math.sin(b) * radius)]
    a, b = math.radians(start), math.radians(stop)
    count = max(6, count // 3)
    inner = [(math.cos(b + (a - b) * k / count) * (radius - 0.02), math.sin(b + (a - b) * k / count) * (radius - 0.02)) for k in range(count + 1)]
    return slab(polygon(*outer, *inner).buffer(0), high, 0.0)


def ring(r0, r1, high, bevel=0.005, step=10.0):
    return slab(circle(0, 0, r1, step).difference(circle(0, 0, r0, step)), high, bevel, 2)


def square(size, tall=None):
    w, h = size / 2, (tall or size) / 2
    c = min(size, tall or size) * 0.12
    return [(w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c), (-w + c, -h)]


def foot():
    m = Model("bridge_foot", 512)
    m.add(slab(rounded(rectangle(-0.95, -0.95, 0.95, 0.95), 0.04), 0.32, 0.03, 2), "concrete", (0.62, 0.61, 0.58), at(0, 0, -0.10))
    m.add(slab(circle(0, 0, 0.72, 12), 0.035, 0.004, 1), "coat", FRAME, at(0, 0, 0.22))
    m.add(slab(circle(0, 0, 0.66, 12), 0.02, 0.004, 1), "concrete", (0.45, 0.45, 0.44), at(0, 0, 0.215))
    for k in range(12):
        t = k * math.tau / 12
        bolt(m, (math.cos(t) * 0.63, math.sin(t) * 0.63, 0.254), (0, 0, 1), 0.026, "steel", (0.35, 0.30, 0.27))
        m.add(turned([(0, 0.09), (0.013, 0.09, 0.003), (0.013, 0)], 8), "steel", (0.35, 0.30, 0.27), at(math.cos(t) * 0.63, math.sin(t) * 0.63, 0.254), density=0.4)
    rib = polygon((0.44, 0.0), (0.69, 0.0), (0.69, 0.03), (0.47, 0.34), (0.44, 0.34))
    m.add(slab(rib, 0.018, 0.003, 1), "coat", FRAME, copies=[at(0, 0, 0.254, (0, 0, 30 * k + 15)) @ at(0, 0.009, 0, (90, 0, 0)) for k in range(12)], density=0.7)
    for s in (-1, 1):
        for x, y in ((s * 1.45, 1.35), (s * 1.45, -1.35)):
            m.add(turned([(0, 1.02), (0.05, 1.01, 0.03), (0.084, 0.96, 0.05), (0.084, 0.0)], 18), "coat", SAFETY, at(x, y, 0))
            m.add(turned([(0.0855, 0.80), (0.0855, 0.70)], 18), "coat", (0.75, 0.05, 0.04), at(x, y, 0), density=0.6)
    return m


def rotunda():
    m = Model("bridge_rotunda", 2048)
    m.stands = False
    r = 1.95
    # the column with its flange, a junction box and conduits
    m.add(turned([(0.43, -6.5), (0.43, -0.62), (0.52, -0.55), (0.60, -0.42)], 32), "paint", SKIN)
    m.add(turned([(0.445, -4.12), (0.45, -4.10), (0.45, -4.02), (0.445, -4.0)], 32), "paint", SKIN)
    m.add(block(0.34, 0.16, 0.50, 0.012), "coat", (0.60, 0.61, 0.62), at(0.0, -0.50, -2.7))
    hinge(m, (0.165, -0.58, -2.55), (0, -1, 0), (0, 0, 1))
    hinge(m, (0.165, -0.58, -2.85), (0, -1, 0), (0, 0, 1))
    m.label("voltage", (0.0, -0.5815, -2.62), (0, -1, 0), 0.14)
    for x in (-0.10, 0.0):
        m.pipe("zinc", ZINC, [(x, -0.475, -6.5), (x, -0.475, -2.95)], 0.021, 8)
    for x in (-0.08, 0.08):
        m.pipe("zinc", ZINC, [(x, -0.475, -2.45), (x, -0.475, -0.75, 0.12), (x, -1.2, -0.62, 0.12), (x, -1.9, -0.62)], 0.021, 8)
    # floor: a ring beam with radial arms and a pan
    m.add(ring(r - 0.12, r, 0.36, 0.006), "coat", FRAME, at(0, 0, -0.40))
    m.add(slab(circle(0, 0, r - 0.10, 10), 0.02, 0.0), "coat", UNDER, at(0, 0, -0.10))
    arm = polygon((0.42, -0.62), (0.60, -0.62), (r - 0.10, -0.34), (r - 0.10, -0.08), (0.42, -0.08))
    m.add(slab(arm, 0.05, 0.004, 1), "coat", FRAME, copies=[at(0, 0, 0, (0, 0, 45 * k)) @ at(0, 0.025, 0, (90, 0, 0)) for k in range(8)])
    m.add(ring(0.42, 0.62, 0.05, 0.005), "coat", FRAME, at(0, 0, -0.65))
    m.add(ring(0.95, 1.05, 0.16, 0.004), "coat", UNDER, at(0, 0, -0.26))
    # roof with a drip edge; the curtains between the door frames are parts of their own, because every gate opens them elsewhere
    m.add(ring(r - 0.14, r + 0.03, 0.10, 0.008), "coat", FRAME, at(0, 0, -0.05))
    m.add(ring(r - 0.14, r + 0.03, 0.12, 0.008), "coat", FRAME, at(0, 0, 2.70))
    m.add(turned([(0, 3.20), (1.2, 3.14, 0.3), (r + 0.17, 2.96, 0.02), (r + 0.18, 2.90, 0.01), (r + 0.18, 2.80), (r + 0.165, 2.80), (r + 0.12, 2.86), (r - 0.1, 2.86)], 40),
          "paint", SKIN)
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        m.add(block(1.75, 0.035, 0.028, 0.006, 1), "paint", SKIN, at(math.cos(a) * 1.18, math.sin(a) * 1.18, 3.095, (0, 8.0, 22.5 + 45 * k)), density=0.6)
    m.add(turned([(0, 3.33), (0.17, 3.32, 0.03), (0.19, 3.18)], 20), "zinc", ZINC)
    for t in (90, 270):
        lamp(m, (math.cos(math.radians(t)) * (r + 0.12), math.sin(math.radians(t)) * (r + 0.12), 2.70), (0, math.sin(math.radians(t)), -0.7), 0.26, 0.14)
    return m


def post():
    """What carries a long walkway between the wall and the round joint: at floor height in its middle, the column reaches 6.5 m down."""
    m = Model("bridge_post", 512)
    m.stands = False
    m.add(turned([(0.27, -6.5), (0.27, -0.75), (0.34, -0.70), (0.34, -0.58)], 28), "paint", SKIN)
    m.box("coat", FRAME, -1.12, 1.12, -0.16, 0.16, -0.58, -0.25, 0.01)
    for s in (-1, 1):
        m.add(slab(polygon((s * 0.26, -0.58), (s * 0.95, -0.58), (s * 0.26, -1.15)), 0.02, 0.003, 1), "coat", FRAME, at(0, 0.01, 0, (90, 0, 0)))
    return m


TURN = 12  # degrees of a piece of curtain


def curtain():
    """A piece of the roll-up curtain around a rotunda, in front of its middle."""
    m = Model("bridge_curtain", 512)
    m.stands = False
    m.add(slats(1.91, 90 - TURN / 2 - 0.4, 90 + TURN / 2 + 0.4, 2.72), "paint", SKIN, at(0, 0, 0.02))
    return m


def jamb():
    """The post at the edge of a curtain, in front of the rotunda's middle."""
    m = Model("bridge_jamb", 512)
    m.stands = False
    m.add(block(0.14, 0.16, 2.78, 0.01), "coat", FRAME, at(0, 1.92, 1.38))
    m.add(block(0.05, 0.03, 2.70, 0.004), "rubber", BLACK, at(0, 2.012, 1.38))
    return m


def walk(smooth=False):
    """Two metres of the fixed walkway between building and rotunda."""
    m = Model("bridge_gallery" if smooth else "bridge_walk", 1024)
    m.stands = False
    long, w, h = 2.0, 2.30, 2.80
    for s in (-1, 1):
        if smooth:
            # sheets that meet in a narrow gap at the end of every piece
            m.box("paint", WHITE, s * (w / 2 - 0.045), s * (w / 2 + 0.005), 0.006, long - 0.006, 0.10, h - 0.12, 0.004)
            m.box("coat", DARK, s * (w / 2 - 0.06), s * (w / 2 - 0.01), 0, long, 0.10, h - 0.12, 0.0, density=0.3)
        else:
            wall = ribbed(long, h - 0.22)
            m.add(wall, "paint", SKIN, at(s * (w / 2 - 0.045), 0, 0.10) @ (bench.MIRROR if s < 0 else at()))
        m.box("coat", FRAME, s * (w / 2 - 0.10), s * (w / 2 + 0.03), 0, long, -0.24, 0.12, 0.006)
        m.box("coat", FRAME, s * (w / 2 - 0.10), s * (w / 2 + 0.03), 0, long, h - 0.14, h, 0.006)
    m.box("coat", UNDER, -w / 2 + 0.1, w / 2 - 0.1, 0, long, -0.05, -0.02, 0.0)
    for y in (0.35, 1.0, 1.65):
        m.box("coat", FRAME, -w / 2 + 0.1, w / 2 - 0.1, y - 0.04, y + 0.04, -0.20, -0.05, 0.003)
    m.box("paint", SKIN, -w / 2 - 0.07, w / 2 + 0.07, 0, long, h, h + 0.05, 0.004)
    m.box("paint", SKIN, -w / 2 - 0.07, w / 2 + 0.07, 0.98, 1.02, h + 0.045, h + 0.085, 0.006)
    m.pipe("zinc", ZINC, [(-0.3, 0, -0.235), (-0.3, long, -0.235)], 0.022, 8, caps=False)
    m.pipe("zinc", ZINC, [(-0.38, 0, -0.235), (-0.38, long, -0.235)], 0.022, 8, caps=False)
    m.pipe("steel", (0.32, 0.31, 0.30), [(0.35, 0, -0.26), (0.35, long, -0.26)], 0.045, 10, caps=False)
    return m


def tunnel(k, far=False, smooth=False):
    m = Model(("bridge_long_" if smooth else "bridge_reach_" if far else "bridge_tunnel_") + "abc"[k], 2048)
    m.stands = False
    w, h, base, long = WIDE[k], HIGH[k], SEAT[k], LONG if far else LENGTH
    skin = WHITE if smooth else SKIN
    half = w / 2
    with m.frame(at(0, 0, base)):
        for s in (-1, 1):
            mirror_ = bench.MIRROR if s < 0 else at()
            if smooth:
                m.box("paint", skin, s * (half - 0.05), s * (half - 0.012), 0.12, long - 0.12, 0.10, h - 0.20, 0.0)
            else:
                m.add(ribbed(long - 0.24, h - 0.30), "paint", skin, at(s * (half - 0.05), 0.12, 0.10) @ mirror_)
            # chords: a deep one below that carries the bridge, a light one above
            m.box("coat", FRAME, s * (half - 0.14), s * (half + 0.02), 0, long, -0.24, 0.12, 0.008)
            m.box("paint", skin, s * (half - 0.10), s * (half + 0.02), 0, long, h - 0.22, h - 0.04, 0.008)
            # seam covers where two sheets meet
            for y in [long * share for share in ((0.25, 0.5, 0.75) if far else (0.34, 0.67))]:
                m.box("paint", skin, s * (half - 0.018), s * (half + 0.0), y - 0.05, y + 0.05, 0.12, h - 0.22, 0.004)
                for z in (0.3, 0.9, 1.5, 2.1):
                    for d in (-0.03, 0.03):
                        bolt(m, (s * half, y + d, z), (s, 0, 0), 0.008)
        # floor from below: pan and cross members
        m.box("coat", UNDER, -half + 0.12, half - 0.12, 0, long, -0.06, -0.03, 0.0)
        count = round(long / 0.62)
        for i in range(count):
            y = long * (i + 0.5) / count
            m.box("coat", FRAME, -half + 0.13, half - 0.13, y - 0.035, y + 0.035, -0.21, -0.06, 0.003, segments=1)
        # roof with raised seams and an edge that drips
        m.box("paint", skin, -half - 0.05, half + 0.05, 0, long, h - 0.04, h + 0.012, 0.006)
        for i in range(1, round(long / 0.95)):
            m.box("paint", skin, -half - 0.05, half + 0.05, i * 0.95 - 0.018, i * 0.95 + 0.018, h + 0.010, h + 0.045, 0.006, segments=1)
        # the frames at both ends
        for y in (0.0, long - 0.13):
            shape = rectangle(-half - 0.045, -0.27, half + 0.045, h + 0.05).difference(rectangle(-half + 0.13, 0.0, half - 0.13, h - 0.20))
            m.add(slab(rounded(shape, 0.012), 0.13, 0.006, 2), "coat", FRAME, at(0, y + 0.13, 0, (90, 0, 0)))
        if k:
            # brushes that close the gap to the inner tunnel
            inner = rectangle(-WIDE[k - 1] / 2 - 0.02, 0.10, WIDE[k - 1] / 2 + 0.02, HIGH[k - 1] + 0.12)
            brush = rectangle(-half + 0.12, 0.0, half - 0.12, h - 0.18).difference(inner)
            m.add(slab(brush, 0.03, 0.004, 1), "rubber", DARK, at(0, -0.01, 0, (90, 0, 0)))
            for s in (-1, 1):
                # guide rollers in their housings
                for z in (-0.12, h - 0.13):
                    m.box("coat", SAFETY, s * (half + 0.045), s * (half + 0.12), -0.02, 0.16, z - 0.09, z + 0.09, 0.008)
                    m.add(turned([(0, 0.02), (0.045, 0.02, 0.004), (0.045, 0)], 14), "steel", STEEL, facing((s * (half + 0.12), 0.07, z), (s, 0, 0)), density=0.5)
        else:
            m.box("coat", DARK, -half + 0.13, half - 0.13, 0.004, 0.02, 0.0, h - 0.2, 0.0, density=0.3)
        # conduits under the right side, cables in a tray, drooping loops that let the tunnels slide
        for i, x in enumerate((0.42, 0.50, 0.58)):
            m.pipe("zinc", ZINC, [(x, 0.05, -0.235), (x, long - 0.05, -0.235)], 0.019, 8)
        m.box("zinc", ZINC, -half + 0.22, -half + 0.52, 0.02, long - 0.02, -0.262, -0.252, 0.0)
        for x in (-half + 0.215, -half + 0.525):
            m.box("zinc", ZINC, x - 0.004, x + 0.004, 0.02, long - 0.02, -0.262, -0.20, 0.0)
        for i in range(4):
            m.pipe("rubber", BLACK, [(-half + 0.28 + 0.06 * i, 0.02, -0.232), (-half + 0.28 + 0.06 * i, long - 0.02, -0.232)], 0.016, 6)
        if k and smooth:
            festoon(m, long, half, h)
        elif k:
            m.box("coat", FRAME, -half - 0.115, -half - 0.03, 0.30, long - 0.30, -0.13, -0.05, 0.004)
            loops = round(long / 1.09)
            for i in range(loops):
                a, b = 0.45 + (long - 1.0) * i / loops, 0.45 + (long - 1.0) * (i + 1) / loops
                low = -0.13 - 0.42 - 0.05 * ((i * 7) % 3)
                for j in range(3):
                    x = -half - 0.05 - 0.028 * j
                    pts = [(x, a + (b - a) * q / 10, -0.14 + (low - 0.02 * j + 0.14) * (1 - (2 * q / 10 - 1) ** 2)) for q in range(11)]
                    m.pipe("rubber", BLACK, pts, 0.011, 6, density=0.3)
                m.add(block(0.10, 0.05, 0.06, 0.006, 1), "zinc", ZINC, at(-half - 0.075, a, -0.15), density=0.5)
        # lamps along the lower chord and labels
        for y in (long * 0.25, long * 0.75):
            lamp(m, (half + 0.02, y, -0.05), (1, 0, -0.5), 0.22, 0.11)
        m.label("keep_clear", (half + 0.0215, long * 0.5, -0.07), (1, 0, 0), 0.62)
        m.label("keep_clear", (-half - 0.0215, long * 0.5, 0.04), (-1, 0, 0), 0.40)
        if k == 2:
            unit_under(m, long, half)
    return m


def festoon(m, long, half, high):
    """Thick black cables that hang in deep loops from a rail under the roof's edge, so that the tunnels can slide."""
    rail, loops = high - 0.42, 5
    m.box("zinc", ZINC, half + 0.03, half + 0.10, 0.30, long - 0.30, rail, rail + 0.07, 0.004)
    for i in range(loops):
        a, b = 0.45 + (long - 0.9) * i / loops, 0.45 + (long - 0.9) * (i + 1) / loops
        low = rail - 1.45 - 0.09 * ((i * 7) % 3)
        for j in range(2):
            x = half + 0.055 + 0.05 * j
            pts = [(x, a + (b - a) * q / 14, rail - 0.04 + (low - 0.05 * j - rail + 0.04) * (1 - abs(2 * q / 14 - 1) ** 2.4)) for q in range(15)]
            m.pipe("rubber", BLACK, pts, 0.026, 8, density=0.4)
        m.add(block(0.12, 0.09, 0.10, 0.008, 1), "zinc", ZINC, at(half + 0.08, a, rail - 0.03), density=0.5)


def unit_under(m, long, half):
    """The unit that heats and cools the parked aircraft, and the box that feeds it with current, hung under the outer tunnel."""
    y0, y1, z1, z0 = 2.10, 4.50, -0.34, -1.50
    for y in (y0 + 0.25, y1 - 0.25):
        for x in (-0.80, 0.80):
            m.box("coat", FRAME, x - 0.03, x + 0.03, y - 0.03, y + 0.03, z1 - 0.02, -0.18, 0.003)
    m.box("coat", (0.70, 0.71, 0.71), -0.95, 0.95, y0, y1, z0, z1, 0.02, 3)
    m.box("coat", FRAME, -0.99, 0.99, y0 - 0.02, y1 + 0.02, z0 - 0.10, z0 + 0.02, 0.008)
    for s in (-1, 1):
        for i in range(3):
            y = y0 + 0.40 + 0.80 * i
            door = rounded(rectangle(-0.375, -0.56, 0.375, 0.56), 0.02)
            m.add(slab(door, 0.018, 0.006, 2), "coat", (0.72, 0.73, 0.73), facing((s * 0.95, y, (z0 + z1) / 2), (s, 0, 0)))
            latch(m, (s * 0.968, y + 0.30, (z0 + z1) / 2), (s, 0, 0))
            if i != 1:
                louvres(m, (s * 0.968, y, (z0 + z1) / 2 + 0.18), (s, 0, 0), 0.52, 0.42, 9, "coat", (0.68, 0.69, 0.69))
        m.label("voltage", (s * 0.9695, y0 + 1.2, z1 - 0.42), (s, 0, 0), 0.20)
    for y in (y0 + 0.70, y1 - 0.70):
        fan(m, (0.0, y, z0 - 0.10), (0, 0, -1), 0.42)
    # the hose's outlet, with the yellow hose hung up behind it
    m.add(turned([(0.20, 0.0), (0.21, 0.02), (0.19, 0.03), (0.19, 0.22), (0.17, 0.22)], 24), "zinc", ZINC, facing((-0.55, y0, z0 + 0.45), (0, -1, 0)))
    coil(m, (-0.55, y0 - 0.20, z0 + 0.45), 0.175)
    m.box("coat", (0.62, 0.64, 0.66), -0.42, 0.42, 4.62, 5.30, -1.02, -0.34, 0.015, 2)
    mesh_grille(m, (0.0, 5.302, -0.70), (0, 1, 0), 0.60, 0.40)
    m.label("hz400", (0.4215, 4.96, -0.52), (1, 0, 0), 0.40)
    m.label("voltage", (0.4215, 4.96, -0.80), (1, 0, 0), 0.24)
    m.label("hz400", (-0.4215, 4.96, -0.52), (-1, 0, 0), 0.40)


def fan(m, where, way, radius):
    place = facing(where, way)
    m.add(turned([(radius - 0.02, 0.0), (radius - 0.02, 0.09), (radius + 0.01, 0.10, 0.004), (radius + 0.03, 0.0)], 28), "coat", FRAME, place)
    m.add(slab(circle(0, 0, radius, 15), 0.001, 0.0), "dark", SOOT, place)
    m.add(turned([(0, 0.07), (radius * 0.22, 0.06, 0.02), (radius * 0.24, 0.0)], 16), "plastic", BLACK, place)
    blade = slab(rounded(polygon((radius * 0.2, -0.04), (radius * 0.92, -0.09), (radius * 0.95, 0.07), (radius * 0.2, 0.04)), 0.01), 0.006, 0.0)
    m.add(blade, "plastic", BLACK, copies=[place @ at(0, 0, 0.03, (0, 0, 72 * k)) @ at(turn=(24, 0, 0)) for k in range(5)], density=0.5)
    for k in range(1, 5):
        rim = [(math.cos(t) * radius * k / 4.4, math.sin(t) * radius * k / 4.4, 0.095) for t in [i * math.tau / 20 for i in range(20)]]
        m.add(pipe(rim, 0.003, 4, closed=True), "zinc", ZINC, place, density=0.3)
    for k in range(4):
        a = k * math.pi / 4
        m.add(pipe([(math.cos(a) * radius, math.sin(a) * radius, 0.099), (-math.cos(a) * radius, -math.sin(a) * radius, 0.099)], 0.003, 4), "zinc", ZINC, place, density=0.3)


def coil(m, where, radius):
    """Yellow air hose hung up in a loop under the tunnel, with a strap at its loose end."""
    x, y, z = where
    line = bench._bends([(x, y, z), (x, y - 0.45, z - 0.02, 0.30), (x, y - 1.15, z - 0.36, 0.45), (x, y - 1.90, z - 0.12, 0.35), (x, y - 2.02, z + 0.62)], step=9)
    m.add(hose(line, radius), "cloth", (0.93, 0.62, 0.05), density=0.8)
    m.add(turned([(radius - 0.02, 0.0), (radius + 0.015, 0.01), (radius + 0.015, 0.12), (radius - 0.02, 0.13)], 20), "zinc", ZINC, at(x, y - 2.02, z + 0.58))
    m.box("vinyl", BLACK, x - radius - 0.012, x + radius + 0.012, y - 2.02 - radius - 0.012, y - 2.02 + radius + 0.012, z + 0.42, z + 0.47, 0.01, density=0.5)
    m.pipe("steel", STEEL, [(x, y - 2.02, z + 0.70), (x, y - 2.02, z + 0.95)], 0.012, 6)


def hose(line, radius, pitch=0.055, sides=18, depth=0.10):
    """An air hose with ribs, along a line that is already smooth."""
    line = np.asarray(line, float)
    gone = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    count = max(4, round(gone[-1] / pitch) * 2)
    at_ = np.linspace(0, gone[-1], count + 1)
    fine = np.stack([np.interp(at_, gone, line[:, k]) for k in range(3)], 1)
    made = pipe([tuple(p) for p in fine], radius, sides)
    rows = made.points.reshape(count + 1, sides, 3)
    middle = rows.mean(1, keepdims=True)
    size = np.where(np.arange(count + 1) % 2 == 0, 1.0, 1.0 - depth)[:, None, None]
    made.points = (middle + (rows - middle) * size).reshape(-1, 3)
    return made


LIFT_X = 1.50  # from the middle of the tunnel to a lifting column
BEACON = (0.075, 0.17)  # radius and height of the lamps that turn while the bridge drives


def lift():
    m = Model("bridge_lift", 1024)
    m.stands = False
    for s in (-1, 1):
        x = s * LIFT_X
        m.add(pipe([(x, 0, -0.90), (x, 0, 3.35)], 0, section=square(0.30, 0.34)), "paint", SKIN)
        m.box("coat", FRAME, x - 0.18, x + 0.18, -0.20, 0.20, -0.95, -0.86, 0.008)
        m.box("coat", FRAME, x - 0.19, x + 0.19, -0.21, 0.21, 3.33, 3.38, 0.008)
        # motor and gear on top, with a cover that opens
        m.add(turned([(0, 0.55), (0.11, 0.54, 0.03), (0.13, 0.48, 0.02), (0.13, 0.12), (0.16, 0.10), (0.16, 0.0)], 20), "coat", (0.20, 0.30, 0.45), at(x, 0.05, 3.38))
        for k in range(14):
            a = k * math.tau / 14
            m.add(block(0.030, 0.006, 0.30, 0.0), "coat", (0.20, 0.30, 0.45), at(x + math.cos(a) * 0.14, 0.05 + math.sin(a) * 0.14, 3.68, (0, 0, math.degrees(a))), density=0.4)
        m.add(block(0.14, 0.12, 0.16, 0.01), "zinc", ZINC, at(x + s * 0.16, -0.08, 3.50))
        m.pipe("rubber", BLACK, [(x + s * 0.16, -0.08, 3.42), (x + s * 0.21, -0.12, 3.20, 0.08), (x + s * 0.17, -0.12, 2.9), (x + s * 0.17, -0.12, 0.2)], 0.016, 8)
        for z in (2.7, 1.9, 1.1, 0.35):
            m.box("zinc", ZINC, x + s * 0.148, x + s * 0.195, -0.15, -0.09, z - 0.02, z + 0.02, 0.003, density=0.5)
        # brackets that clamp the column to the tunnel, bolted through
        for z in (-0.34, 2.62):
            m.box("coat", FRAME, s * 1.24, s * 1.36, -0.30, 0.30, z - 0.13, z + 0.13, 0.008)
            for y in (-0.24, 0.24):
                for d in (-0.07, 0.07):
                    bolt(m, (s * 1.36, y, z + d), (s, 0, 0), 0.016)
        m.label("tape_yellow", (x, -0.1715, -0.72), (0, -1, 0), 0.28)
        m.label("tape_yellow", (x, 0.1715, -0.72), (0, 1, 0), 0.28)
        m.label("stand_clear", (x + s * 0.1515, 0.05, -0.60), (s, 0, 0), 0.20)
        beacon(m, (x - s * 0.02, -0.12, 3.38), *BEACON)
    # the crossbeam under the tunnel and the light one over its roof
    for z0, z1, d in ((-0.80, -0.47, 0.15), (2.86, 3.02, 0.08)):
        m.box("coat", FRAME, -LIFT_X + 0.14, LIFT_X - 0.14, -d, d, z0, z1, 0.01)
    for s in (-1, 1):
        web = polygon((s * 1.35, -0.80), (s * 1.35, -0.93), (s * 1.15, -0.80))
        m.add(slab(web, 0.02, 0.003, 1), "coat", FRAME, at(0, 0.01, 0, (90, 0, 0)))
    return m


def carriage():
    """Origin on the ground below the pivot of the axle."""
    m = Model("bridge_carriage", 1024)
    # posts on which the columns slide, and the beam that joins them
    for s in (-1, 1):
        x = s * LIFT_X
        m.add(pipe([(x, 0, 1.47), (x, 0, 4.6)], 0, section=square(0.215, 0.245)), "steel", (0.42, 0.41, 0.40), density=0.7)
        m.box("coat", FRAME, x - 0.20, x + 0.20, -0.21, 0.21, 1.47, 1.51, 0.006)
        for a in (-0.15, 0.15):
            for b in (-0.16, 0.16):
                bolt(m, (x + a, b, 1.51), (0, 0, 1), 0.018)
        for y in (-0.03, 0.03):
            rib = polygon((x + s * 0.11, 1.51), (x + s * 0.19, 1.51), (x + s * 0.11, 1.60))
            m.add(slab(rib, 0.012, 0.0), "coat", FRAME, at(0, y + 0.006, 0, (90, 0, 0)), density=0.5)
    beam = polygon((-1.72, 1.47), (-1.72, 1.30), (-1.20, 1.18), (1.20, 1.18), (1.72, 1.30), (1.72, 1.47))
    m.add(slab(rounded(beam, 0.015), 0.36, 0.010, 2), "hazard", (1, 1, 1), at(0, 0.18, 0, (90, 0, 0)))
    m.add(turned([(0.24, 1.20), (0.24, 0.93, 0.02), (0.34, 0.90, 0.01), (0.34, 0.845), (0.0, 0.845)], 28), "steel", STEEL)
    m.label("keep_clear", (0, 0.1815, 1.33), (0, 1, 0), 0.60)
    m.label("keep_clear", (0, -0.1815, 1.33), (0, -1, 0), 0.60)
    m.box("coat", FRAME, 1.70, 1.92, -0.09, 0.09, 1.43, 1.47, 0.006)
    beacon(m, (1.83, 0.0, 1.47), *BEACON)
    return m


WHEEL, TRACK = 0.56, 0.83  # radius of a driven wheel, and from the pivot of the axle to its middle


def bogie():
    m = Model("bridge_bogie", 1024)
    m.add(turned([(0.36, 0.84), (0.36, 0.78), (0.0, 0.78)], 28), "steel", STEEL)
    m.add(turned([(0.0, 0.84), (0.36, 0.84)], 28), "steel", STEEL, density=0.4)
    m.box("coat", FRAME, -0.62, 0.62, -0.17, 0.17, 0.42, 0.79, 0.012)
    m.add(turned([(0, 0.98), (0.075, 0.97, 0.01), (0.075, -0.97, 0.01), (0, -0.98)], 16), "steel", STEEL, at(0, 0, 0.56, (0, 90, 0)))
    for s in (-1, 1):
        # each wheel has its own motor, which also steers
        m.add(turned([(0, 0.52), (0.10, 0.52, 0.02), (0.125, 0.47, 0.01), (0.125, 0.10), (0.15, 0.08), (0.15, 0.0)], 20), "coat", (0.20, 0.30, 0.45), at(s * 0.38, -0.17, 0.60, (90, 0, 0)))
        for k in range(12):
            a = k * math.tau / 12
            m.add(block(0.028, 0.006, 0.30, 0.0), "coat", (0.20, 0.30, 0.45), at(s * 0.38, -0.17, 0.60, (90, 0, 0)) @ at(math.cos(a) * 0.135, math.sin(a) * 0.135, 0.28, (0, 0, math.degrees(a))), density=0.4)
        m.pipe("rubber", BLACK, [(s * 0.38, -0.40, 0.74), (s * 0.38, -0.40, 0.90, 0.06), (s * 0.30, -0.10, 1.02)], 0.015, 8)
        m.add(slab(rounded(polygon((-0.50, 0.70), (-0.42, 1.12), (0.42, 1.12), (0.50, 0.70), (0.46, 0.70), (0.38, 1.085), (-0.38, 1.085), (-0.46, 0.70)), 0.02), 0.40, 0.004, 1), "coat", FRAME,
              seen(min(s * 0.63, s * 1.03)))
    # the hoop that stops the drive when something touches it
    loop = [(x, y, 0.27, 0.22) for x, y in ((1.32, 0.90), (-1.32, 0.90), (-1.32, -0.90), (1.32, -0.90))]
    m.pipe("coat", SAFETY, loop, 0.026, 10, closed=True, density=0.8)
    for s in (-1, 1):
        for y in (-0.55, 0.55):
            m.pipe("coat", FRAME, [(s * 0.55, y * 0.28, 0.50), (s * 0.55, y, 0.42, 0.06), (s * 0.55, y * 1.62, 0.28)], 0.014, 8)
    return m


def driven_wheel():
    m = Model("bridge_wheel", 1024)
    m.stands = False
    wheel(m, (0, 0, 0), WHEEL, 0.38, 0.62, 1, SAFETY, nuts=10, holes=5, dish=0.10, sides=40, grooves=0)
    # what the ground crew painted on, so that everybody sees from afar whether the bridge drives
    for k in range(4):
        turn = at(turn=(90 * k, 0, 0))
        m.add(slab(rounded(rectangle(-0.045, 0.375, 0.045, 0.475), 0.01), 0.004, 0.0), "coat", (0.88, 0.88, 0.86), turn @ facing((0.1895, 0, 0), (1, 0, 0)), density=0.6)
    return m


CAB_FRONT = 2.30
DOOR = 0.18  # the aircraft's door stands this far to the right of the cab's middle
HOOD = 1.32


def cab():
    m = Model("bridge_cab", 2048)
    m.stands = False
    high, half, r = 2.78, 1.72, 1.74
    # floor and its bumper, the ring it turns on, beams from below
    base = rounded(polygon((-half, 0.55), (-half, CAB_FRONT), (half, CAB_FRONT), (half, 0.55)).union(circle(0, 0, r, 10)), 0.02)
    m.add(slab(base, 0.16, 0.008, 2), "coat", FRAME, at(0, 0, -0.18))
    m.add(slab(base.buffer(-0.06), 0.012, 0.0), "rubber", (0.12, 0.12, 0.13), at(0, 0, -0.018))
    m.add(ring(1.10, 1.24, 0.14, 0.006), "steel", STEEL, at(0, 0, -0.32))
    m.add(ring(0.98, 1.34, 0.05, 0.005), "coat", UNDER, at(0, 0, -0.37))
    for x in (-1.25, -0.42, 0.42, 1.25):
        m.box("coat", FRAME, x - 0.05, x + 0.05, 0.6, CAB_FRONT - 0.04, -0.32, -0.18, 0.004)
    m.box("coat", FRAME, -half, half, CAB_FRONT - 0.10, CAB_FRONT, -0.34, -0.16, 0.006)
    m.box("coat", SAFETY, -half, half, CAB_FRONT, CAB_FRONT + 0.012, -0.16, -0.02, 0.003)
    lip = rectangle(DOOR - 1.22, CAB_FRONT, DOOR + 1.22, CAB_FRONT + 0.16)
    m.add(slab(lip, 0.05, 0.004, 1), "tread", (0.6, 0.6, 0.6), at(0, 0, -0.06))
    m.add(pipe([(DOOR - 1.24, CAB_FRONT + 0.215, -0.045), (DOOR + 1.24, CAB_FRONT + 0.215, -0.045)], 0, section=square(0.11, 0.13)), "rubber", BLACK)
    # the round back with its curtain, which rolls up as the cab turns
    m.add(slats(r - 0.05, 152, 388, high - 0.10), "paint", SKIN, at(0, 0, 0.0))
    m.add(ring(r - 0.14, r + 0.015, 0.10, 0.006), "coat", FRAME, at(0, 0, high - 0.11))
    # corner posts, sills and heads around the windows
    y0, y1 = 0.80, CAB_FRONT
    for s in (-1, 1):
        # closes the gap between the curtain's end and the corner post
        m.box("coat", FRAME, s * 1.44, s * 1.66, 0.72, 0.80, 0.0, high - 0.10, 0.004)
        for y in (y0, y1 - 0.06):
            m.box("paint", SKIN, s * half, s * (half - 0.10), y - 0.05, y + 0.06, 0.0, high, 0.012)
        wall = rectangle(y0, 0.0, y1, high)
        pane = rounded(rectangle(y0 + 0.16, 0.95, y1 - 0.16, 2.30), 0.05)
        m.add(slab(wall.difference(pane), 0.04, 0.005, 2), "paint", SKIN, seen(half - 0.04 if s > 0 else -half))
        m.add(slab(pane.buffer(0.02).difference(pane.buffer(-0.02)), 0.052, 0.006, 2), "rubber", BLACK, seen(s * half - (0.046 if s > 0 else 0.006)))
        m.add(slab(pane.buffer(-0.01), 0.008, 0.0), "coat", (0, 0, 0), seen(s * half - (0.024 if s > 0 else -0.016)), node="glass")
        for y in (y0 + 0.45, y1 - 0.40):
            m.box("paint", SKIN, s * (half - 0.002), s * (half + 0.010), y - 0.012, y + 0.012, 0.06, 0.88, 0.003)
    front = rectangle(-half, 0.0, half, high)
    opening = rounded(rectangle(DOOR - 1.02, -0.2, DOOR + 1.02, 2.30), 0.03)
    window = rounded(rectangle(-half + 0.13, 0.95, DOOR - 1.20, 2.30), 0.05)
    m.add(slab(front.difference(opening).difference(window), 0.05, 0.005, 2), "paint", SKIN, at(0, CAB_FRONT, 0, (90, 0, 0)))
    m.add(slab(window.buffer(0.02).difference(window.buffer(-0.02)), 0.062, 0.006, 2), "rubber", BLACK, at(0, CAB_FRONT + 0.006, 0, (90, 0, 0)))
    m.add(slab(window.buffer(-0.01), 0.008, 0.0), "coat", (0, 0, 0), at(0, CAB_FRONT - 0.02, 0, (90, 0, 0)), node="glass")
    # roof
    top = rounded(rectangle(-half - 0.08, 0.35, half + 0.08, CAB_FRONT + 0.14).union(circle(0, 0, r + 0.10, 10)), 0.05)
    m.add(slab(top, 0.13, 0.02, 3), "paint", SKIN, at(0, 0, high - 0.02))
    m.add(slab(top.buffer(-0.16), 0.03, 0.012, 2), "paint", SKIN, at(0, 0, high + 0.11))
    m.box("coat", (0.66, 0.67, 0.68), -0.55, 0.45, 0.4, 1.3, high + 0.13, high + 0.47, 0.03, 3)
    louvres(m, (-0.05, 1.302, high + 0.30), (0, 1, 0), 0.70, 0.20, 5, "coat", (0.60, 0.61, 0.62))
    for s in (-1, 1):
        lamp(m, (s * 1.45, CAB_FRONT + 0.14, high + 0.02), (0, 1, -0.45), 0.30, 0.16)
        lamp(m, (s * 1.35, CAB_FRONT - 0.02, -0.26), (0, 1, -0.6), 0.22, 0.12)
    beacon(m, (-1.45, 1.9, high + 0.11), *BEACON)
    inside(m, half, high)
    m.box("paint", (1, 1, 1), -half - 0.014, -half, y0 + 0.22, y1 - 0.22, 0.22, 0.84, 0.004)
    m.box("paint", (1, 1, 1), half, half + 0.014, y0 + 0.22, y1 - 0.22, 0.22, 0.84, 0.004)
    m.label("stand_clear", (-half + 0.36, CAB_FRONT + 0.0015, 0.62), (0, 1, 0), 0.24)
    m.label("tape_yellow", (-half + 0.36, CAB_FRONT + 0.0015, 0.06), (0, 1, 0), 0.60)
    return m


def inside(m, half, high):
    """What one sees through the windows: the driver's desk with its screen, the lit ceiling, handrails."""
    desk = polygon((1.62, 0.0), (2.18, 0.0), (2.18, 1.10), (1.92, 1.10), (1.62, 0.90))
    m.add(slab(rounded(desk, 0.01), 0.62, 0.008, 2), "coat", (0.55, 0.57, 0.60), seen(-half + 0.12))
    m.add(slab(rounded(rectangle(-0.17, -0.11, 0.17, 0.11), 0.01), 0.02, 0.004, 1), "screen", (0.10, 0.22, 0.34), facing((-half + 0.42, 1.75, 1.03), (0, -0.55, 0.83)))
    for k in range(6):
        m.add(turned([(0, 0.014), (0.016, 0.012, 0.004), (0.018, 0)], 10), "plastic", (RED, (0.05, 0.4, 0.1), YELLOW)[k % 3], facing((-half + 0.20 + 0.07 * k, 1.665, 0.93), (0, -0.55, 0.83)), density=0.5)
    m.pipe("plastic", BLACK, [(-half + 0.62, 1.70, 0.95), (-half + 0.62, 1.66, 1.09)], 0.014, 8)
    m.box("coat", (0.80, 0.80, 0.78), -half + 0.06, half - 0.06, 0.6, CAB_FRONT - 0.06, high - 0.09, high - 0.05, 0.0)
    for x in (-0.9, 0.0, 0.9):
        m.box("screen", (1.0, 0.97, 0.88), x - 0.12, x + 0.12, 0.8, 2.0, high - 0.10, high - 0.085, 0.0)
    m.pipe("alloy", (0.7, 0.7, 0.7), [(half - 0.12, 0.95, 0.95), (half - 0.12, 2.15, 0.95)], 0.02, 8)


class AtTheDoor:
    """The skin of the parked aircraft as the driver of the cab has it in front."""

    def __init__(self, aircraft="b738"):
        # an aircraft that points north with its nose wheel at zero
        self.cab, self.look, self.floor = bridge_way.docked(np.zeros(2), 0.0, aircraft)
        self.aside = bridge_way.right_of(self.look)
        door = {name: float(value) for name, value in bridge_way.table(f"data/aircraft_doors/{aircraft}.tsv")[0].items() if name != "door"}
        self.pitch, self.up, self.back = math.radians(door["pitch"]), door["zero_up"], door["zero_back"]
        self.scene = Skin(aircraft).scene

    def model(self, way, spot):
        """From east, north and up into the aircraft's own axes: a way, or a spot if `spot` is 1."""
        east, north, up = way[0], way[1] + self.back * spot, way[2] - self.up * spot
        c, s = math.cos(self.pitch), math.sin(self.pitch)
        return [east, up * c - north * s, -(north * c + up * s)]

    def skin(self, x, z):
        """How far ahead of the cab's middle the skin is, so far to the right and above the cab's floor."""
        begin = self.cab + self.aside * x + self.look
        start = self.model([begin[0], begin[1], self.floor + z], 1)
        way = self.model([self.look[0], self.look[1], 0.0], 0)
        far = self.scene.run(np.array([start], np.float32), np.array([way], np.float32), query="DISTANCE")[0]
        assert far < 5.0, f"the hood reaches past the aircraft at {x:.2f}, {z:.2f}"
        return 1.0 + float(far)


def arch(half, top, low, corner):
    """From the lower left over the top to the lower right, seen by the driver."""
    line = [(-half, z) for z in np.linspace(low, top - corner, 10)]
    line += [(-half + corner + math.cos(t) * corner, top - corner + math.sin(t) * corner) for t in np.radians(np.linspace(180, 90, 8))[1:]]
    line += [(x, top) for x in np.linspace(-half + corner, 0, 6)[1:]]
    return line + [(-x, z) for x, z in line[-2::-1]]


def hood():
    """The folding cover that closes the gap to the aircraft: cloth on frames, with a soft edge that lies on the skin all round the door."""
    m = Model("bridge_hood", 1024)
    m.stands = False
    front, folds, pad, pressed = CAB_FRONT + 0.012, 6, (0.075, 0.09), 0.025
    beside = AtTheDoor()
    back, rim = arch(HOOD + 0.02, 2.44, 0.0, 0.32), arch(HOOD - 0.07, 1.98, -0.05, 0.55)
    ahead = [beside.skin(DOOR + x, z) - front - pad[0] + pressed for x, z in rim]
    rows = []
    for i in range(folds * 2 + 1):
        t = i / (folds * 2)
        shrink = 0.0 if i % 2 == 0 else 0.10
        row = []
        for (x0, z0), (x1, z1), far in zip(back, rim, ahead):
            x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
            k = 1 - shrink / max(math.hypot(x, z - 0.9), 0.4)
            row.append((DOOR + x * k, far * t, 0.9 + (z - 0.9) * k))
        rows.append(row)
    n = len(back)
    grid = np.array(rows)
    inward = np.array([DOOR, 0, 1.1]) - grid
    inward[:, :, 1] = 0
    inward /= np.linalg.norm(inward, axis=2)[:, :, None]
    for flip, offset, color in ((False, 0.0, (0.085, 0.088, 0.096)), (True, 0.015, (0.20, 0.205, 0.215))):
        points = (grid + inward * offset).reshape(-1, 3)
        faces, pattern = [], []
        for i in range(len(rows) - 1):
            for k in range(n - 1):
                quad = [i * n + k, (i + 1) * n + k, (i + 1) * n + k + 1, i * n + k + 1]
                place = [(k * 0.2, i * 0.11), (k * 0.2, (i + 1) * 0.11), ((k + 1) * 0.2, (i + 1) * 0.11), ((k + 1) * 0.2, i * 0.11)]
                faces.append(quad[::-1] if flip else quad)
                pattern.append(place[::-1] if flip else place)
        m.add(Raw(points, faces, pattern), "cloth", color)
    # the padded edge, a little flat where it lies on the skin
    m.add(pipe([tuple(p) for p in grid[-1]], 0, section=[(math.cos(a) * pad[1], math.sin(a) * pad[0]) for a in np.linspace(0, math.tau, 14, endpoint=False)]),
          "vinyl", (0.13, 0.13, 0.14))
    for s, k in ((-1, 7), (1, n - 8)):
        x, deep = DOOR + s * (HOOD + 0.09), ahead[k]
        m.add(turned([(0, 0.05), (0.09, 0.05, 0.01), (0.09, -0.05, 0.01), (0, -0.05)], 16), "coat", FRAME, at(x - s * 0.03, 0.05, 0.62, (0, 90, 0)))
        # the arm that pushes the hood out
        a, b = (x, 0.05, 0.62), (x, deep * 0.94, 1.42)
        middle = tuple((p + q) / 2 for p, q in zip(a, b))
        m.pipe("coat", BLACK, [a, middle], 0.028, 10)
        m.pipe("chrome", (0.7, 0.7, 0.7), [middle, b], 0.014, 8)
    print("hood: the skin lies %.2f to %.2f m ahead of the cab's front" % (min(ahead), max(ahead)))
    return m


def landing():
    m = Model("bridge_landing", 1024)
    m.stands = False
    deep, back, front = 1.02, -0.62, 0.62
    m.box("tread", (0.55, 0.55, 0.55), 0.02, deep, back, front, -0.03, 0.0, 0.002)
    for y in (back, front - 0.05):
        m.box("coat", FRAME, 0.0, deep, y, y + 0.05, -0.16, -0.02, 0.004)
    m.box("coat", SAFETY, deep - 0.05, deep, back, front, -0.16, 0.10, 0.004)
    m.box("coat", SAFETY, 0.0, deep, front - 0.012, front, -0.02, 0.10, 0.002)
    for y in (back + 0.06, front - 0.06):
        m.pipe("coat", FRAME, [(0.0, y, -0.62), (0.80, y, -0.14)], 0, section=square(0.05), density=0.7)
    # rails on the outer and front side, a chain across the back
    for points in ([(deep - 0.03, back + 0.03, 0.0), (deep - 0.03, back + 0.03, 1.07, 0.08), (deep - 0.03, front - 0.03, 1.07, 0.08), (0.06, front - 0.03, 1.07, 0.08), (0.06, front - 0.03, 0.0)],
                   [(deep - 0.03, back + 0.03, 0.55), (deep - 0.03, front - 0.03, 0.55, 0.08), (0.06, front - 0.03, 0.55)]):
        m.pipe("coat", SAFETY, points, 0.021, 10)
    m.pipe("coat", SAFETY, [(deep - 0.03, front - 0.03, 0.0), (deep - 0.03, front - 0.03, 1.02)], 0.021, 10)
    m.pipe("coat", SAFETY, [(0.06, back + 0.03, 0.0), (0.06, back + 0.03, 1.07)], 0.021, 10)
    # the door in the tunnel's wall with a window, a lock and a lamp above
    frame = rectangle(-0.52, 0.0, 0.52, 2.16)
    leaf = rounded(rectangle(-0.45, 0.02, 0.45, 2.09), 0.01)
    pane = rounded(rectangle(-0.17, 1.30, 0.17, 1.86), 0.03)
    m.add(slab(frame.difference(leaf.buffer(0.006)), 0.05, 0.006, 2), "coat", FRAME, seen(0.0))
    m.add(slab(leaf.difference(pane), 0.03, 0.004, 2), "coat", (0.74, 0.75, 0.75), seen(0.008))
    m.add(slab(pane.buffer(0.015).difference(pane.buffer(-0.012)), 0.04, 0.004, 1), "rubber", BLACK, seen(0.008))
    m.add(slab(pane, 0.004, 0.0), "coat", (0, 0, 0), seen(0.022), node="glass")
    m.add(slab(pane.buffer(-0.002), 0.002, 0.0), "dark", SOOT, seen(0.004))
    m.add(slab(rounded(rectangle(-0.40, 0.06, 0.40, 0.34), 0.004), 0.003, 0.0), "alloy", (0.7, 0.7, 0.7), seen(0.038))
    m.pipe("chrome", (0.7, 0.7, 0.7), [(0.038, 0.36, 1.02), (0.085, 0.36, 1.02, 0.01), (0.085, 0.24, 1.02)], 0.010, 8)
    for z in (0.35, 1.05, 1.80):
        hinge(m, (0.038, -0.455, z), (1, 0, 0), (0, 0, 1), 0.11)
    m.box("plastic", (0.10, 0.10, 0.11), 0.0, 0.045, 0.56, 0.66, 1.10, 1.30, 0.008)
    m.box("coat", (0.74, 0.75, 0.75), 0.0, 0.62, -0.60, 0.60, 2.28, 2.32, 0.008)
    lamp(m, (0.30, 0.0, 2.28), (0, 0, -1), 0.26, 0.12, up=(0, 1, 0))
    m.label("staff_only", (0.0395, 0.0, 0.86), (1, 0, 0), 0.34)
    return m


STAIRS = 5.10
NOMINAL = 37.0


def stairs():
    m = Model("bridge_stairs", 1024)
    m.stands = False
    wide = 0.86
    for s in (-1, 1):
        shape = rounded(polygon((0.05, -0.13), (0.05, 0.07), (-STAIRS + 0.10, 0.07), (-STAIRS - 0.10, -0.04), (-STAIRS - 0.10, -0.13)), 0.01)
        m.add(slab(shape, 0.012, 0.003, 1), "coat", FRAME, seen(s * wide / 2 - (0.0 if s > 0 else 0.012)))
        for z in (-0.13, 0.058):
            m.box("coat", FRAME, s * wide / 2 + (0.010 if s > 0 else -0.045), s * wide / 2 + (0.045 if s > 0 else -0.010), -STAIRS, 0.05, z, z + 0.012, 0.0, density=0.6)
        # handrails: posts that stand upright when the flight hangs at its usual angle
        t = math.radians(NOMINAL)
        up = (math.sin(t), math.cos(t))
        x = s * (wide / 2 + 0.025)
        lean = lambda y, h: (x, y + up[0] * h, 0.05 + up[1] * h)  # noqa: E731
        top = [lean(-0.12, 0.0), lean(-0.12, 0.95) + (0.10,), lean(-STAIRS + 0.30, 0.95) + (0.12,), lean(-STAIRS + 0.05, 0.62) + (0.10,), lean(-STAIRS + 0.05, 0.0)]
        m.pipe("coat", SAFETY, top, 0.021, 10)
        m.pipe("coat", SAFETY, [lean(-0.12, 0.50), lean(-STAIRS + 0.06, 0.50)], 0.016, 8)
        for y in (-1.35, -2.6, -3.85):
            m.pipe("coat", SAFETY, [lean(y, 0.0), lean(y, 0.95)], 0.019, 8)
        wheel(m, (s * (wide / 2 + 0.09), -STAIRS, 0.0), 0.13, 0.05, 0.6, s, GREY, nuts=0, sides=20, grooves=0)
    m.pipe("steel", STEEL, [(-wide / 2 - 0.10, -STAIRS, 0.0), (wide / 2 + 0.10, -STAIRS, 0.0)], 0.016, 8)
    m.pipe("steel", STEEL, [(-wide / 2 - 0.03, 0.0, -0.03), (wide / 2 + 0.03, 0.0, -0.03)], 0.022, 10)
    count = 14
    step = merged(block(wide - 0.03, 0.26, 0.03, 0.002, 1), moved(block(wide - 0.03, 0.028, 0.045, 0.003, 1), at(0, -0.13, -0.004)))
    places = [at(0, -STAIRS * (k + 0.8) / (count + 0.6), -0.02, (NOMINAL, 0, 0)) for k in range(count)]
    m.add(step, "tread", (0.55, 0.55, 0.55), copies=places)
    m.add(block(wide - 0.03, 0.030, 0.004, 0.0), "coat", SAFETY, copies=[p @ at(0, -0.128, 0.0165) for p in places], density=0.6)
    return m


def board():
    """The lit box with the gate's name, on a post above the cab. The view writes the name on both long sides."""
    m = Model("bridge_board", 512)
    m.stands = False
    for x in (-0.28, 0.28):
        m.pipe("paint", WHITE, [(x, 0, 0), (x, 0, 0.42)], 0.045, 10)
    m.box("plastic", BLACK, -0.74, 0.74, -0.11, 0.11, 0.40, 1.24, 0.012)
    for s in (-1, 1):
        m.box("coat", (0.05, 0.05, 0.055), -0.70, 0.70, s * 0.105, s * 0.118, 0.44, 1.20, 0.004)
    m.pipe("rubber", BLACK, [(0.40, 0, 0.42), (0.40, 0, 0.20, 0.08), (0.62, 0, 0.06)], 0.015, 6)
    return m
