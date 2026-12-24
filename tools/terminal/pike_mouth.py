"""The two mouths of Murfreesboro Pike's tunnel under runway 2C/20C: parapet, bridge beams, middle pier, and at the eastern mouth the two tall
blocks with their louvres and roller doors.

Sizes and places come from two street pictures of November 2025 and the laser scan (docs/bna-measurements.md). They show the eastern mouth
only; the western one repeats its beams and its pier. tools/ground/build_tunnel.py builds everything inside, and gives the axes: `s` runs
east-south-east along the road, `t` to the right of it.
"""
import sys
from types import SimpleNamespace

import numpy as np
from big import Big, joints, unit
from frame import BLACK, DARK_GREY, GREY, terrain

sys.path.append(__file__.rsplit("/", 2)[0] + "/ground")
from build_tunnel import Tunnel  # noqa: E402

TUNNEL = Tunnel(SimpleNamespace(at=lambda p: terrain(p.reshape(-1, 2)).reshape(p.shape[:-1])))
CORNER, ALONG, ACROSS = TUNNEL.CORNER, TUNNEL.ALONG, TUNNEL.ACROSS
WEST, EAST, HALF = TUNNEL.FIRST, TUNNEL.LAST, TUNNEL.HALF
WALL, RIM, BEAM = (0.76, 0.74, 0.69), (0.82, 0.81, 0.77), (0.70, 0.69, 0.65)
LOUVRE, DOOR, STAIN = (0.52, 0.51, 0.47), (0.66, 0.65, 0.60), (0.36, 0.24, 0.17)
FLOOR = 0.13  # of the sidewalk above the road


spot, road = TUNNEL.place_each, TUNNEL.road


def aside(e, n):
    """How far to the right of the road's axis a place lies."""
    return (np.stack([np.asarray(e, float), np.asarray(n, float)], -1) - CORNER) @ ACROSS


def pierced(m, a, b, low, high, openings, kind, color, size, deep=0.24):
    """A wall from a to b, seen from the right of the way, with openings (from, to, low, high; metres along it) and their inner faces."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    way, length = unit(b - a), float(np.linalg.norm(b - a))
    back = np.array([-way[1], way[0]]) * deep
    along = sorted({0.0, length, *[min(max(d, 0.0), length) for o in openings for d in o[:2]]})
    up = sorted({low, high, *[z for o in openings for z in o[2:]]})
    for d0, d1 in zip(along[:-1], along[1:]):
        for z0, z1 in zip(up[:-1], up[1:]):
            middle, height = (d0 + d1) / 2, (z0 + z1) / 2
            if any(o[0] < middle < o[1] and o[2] < height < o[3] for o in openings):
                continue
            m.wall([a + way * d0, a + way * d1], z0, z1, kind, color, size, start=d0, floor=low)
    for d0, d1, z0, z1 in openings:
        p, q = a + way * d0, a + way * d1
        m.wall([p, p + back], z0, z1, kind, color)
        m.wall([q + back, q], z0, z1, kind, color)
        for z, down in ((z0, False), (z1, True)):
            m.grid([[(*p, z), (*q, z)], [(*(p + back), z), (*(q + back), z)]], kind, color, down=down)
    return way, back


def louvre(m, a, way, d0, d1, z0, z1, back):
    """Slanting blades in a frame, with a post in the middle, and rust that runs down below it."""
    out = -unit(back)
    m.wall([a + way * d0 + back, a + way * d1 + back], z0, z1, "dark", BLACK)
    for z in np.arange(z0 + 0.05, z1 - 0.06, 0.125):
        inner, outer = back * 0.75, back * 0.12
        rows = [[(*(a + way * d + shift), h) for d in (d0, d1)] for shift, h in ((inner, z + 0.115), (outer, z))]
        m.grid(rows, "steel", LOUVRE)
        lip = [[(*(a + way * d + outer), h) for d in (d0, d1)] for h in (z - 0.028, z)]
        points = np.array(lip)
        normals = np.broadcast_to(np.array([*out, 0.0]), points.shape).reshape(-1, 3)
        m.add(points.reshape(-1, 3), normals, points.reshape(-1, 3)[:, :2], [[0, 1, 3], [0, 3, 2]], "paint", LOUVRE)
    middle = a + way * (d0 + d1) / 2
    m.block(middle + back * 0.35, way, 0.10, 0.20, z0, z1, "paint", LOUVRE, bottom=False)


def roller(m, a, way, d0, d1, z0, z1, back):
    """A door of narrow steel slats."""
    p, q = a + way * d0 + back * 0.7, a + way * d1 + back * 0.7
    out = -unit(back)
    levels = np.arange(z0, z1, 0.055)
    bulge = np.where(np.arange(len(levels)) % 2, 0.018, 0.0)
    m.grid([[(*(end + out * b), z) for end in (q, p)] for z, b in zip(levels[::-1], bulge[::-1])], "paint", DOOR, fine=9.0, towards=out)
    for d in (d0 + 0.07, d1 - 0.07):
        m.block(a + way * d + back * 0.55, way, 0.14, 0.10, z0, z1, "steel", GREY, bottom=False)


def steel_door(m, a, way, d0, d1, z0, z1, back):
    out = -unit(back)
    middle, wide = a + way * (d0 + d1) / 2, d1 - d0
    m.block(middle + back * 0.55, way, wide, 0.06, z0, z1, "paint", DOOR, bottom=False)
    m.block(middle + back * 0.50, way, wide - 0.12, 0.07, z0 + 0.02, z1 - 0.06, "paint", (0.70, 0.69, 0.64), bottom=False)
    m.block(middle + back * 0.3 + way * (wide / 2 - 0.14), way, 0.05, 0.12, z0 + 1.0, z0 + 1.14, "steel", GREY)
    # a lamp over the door, its pipe and its switch box
    m.bar((*(middle + way * (wide / 2 + 0.25) + out * 0.05), z0 + 1.2), (*(middle + way * (wide / 2 + 0.25) + out * 0.05), z1 + 0.35), 0.022, "steel", GREY, 8)
    m.block(middle + way * (wide / 2 + 0.25) + out * 0.07, way, 0.16, 0.12, z0 + 1.0, z0 + 1.25, "paint", GREY)
    m.block(middle + out * 0.10, way, 0.34, 0.20, z1 + 0.28, z1 + 0.46, "paint", DARK_GREY)
    m.block(middle + out * 0.12, way, 0.26, 0.16, z1 + 0.255, z1 + 0.28, "lamp", (0.95, 0.80, 0.52))


def coping(m, path, low, high, reach=0.07):
    """A pale rim along the top of a wall; the path has the wall's outside on its right."""
    m.sweep(np.array([(*p, low) for p in path]), np.array([(reach, 0.0), (reach, high - low), (-0.42, high - low), (-0.42, 0.0)]), "concrete", RIM, smooth=False)


def tall_block(m, side):
    """A block beside the eastern mouth: louvres under the roof, a roller door towards the road, a steel door in its front."""
    south = side > 0
    front, outer = (321.8, 25.8) if south else (322.7, -26.8)
    inner = side * HALF
    foot, top = -14.6, -4.85
    walk = float(road(316.0, HALF)) + FLOOR
    if south:
        path = [(EAST - 0.3, inner), (front, inner), (front, outer), (EAST - 0.3, outer)]
        inner_open = [(308.4, 312.1, -6.8, -5.35), (312.9, 316.6, -6.8, -5.35), (317.4, 321.1, -6.8, -5.35)]
        doors, front_open, door = (313.1, 316.5), [(18.0, 21.1), (22.1, 25.3)], (18.2, 19.1)
    else:
        path = [(EAST - 0.3, inner), (front, inner), (front, outer), (EAST - 0.3, outer)]
        inner_open = [(309.8, 313.2, -6.95, -5.35), (314.0, 317.6, -6.95, -5.35), (318.3, 321.9, -6.95, -5.35)]
        doors, front_open, door = (314.6, 317.5), [(-21.0, -17.9), (-25.05, -21.95)], (-19.1, -18.1)
    corners = [spot(*p) for p in path]
    # the road's side: its way runs so that the road lies on its right
    a, b = (corners[1], corners[0]) if south else (corners[0], corners[1])
    begin = front if south else EAST - 0.3
    turn = -1.0 if south else 1.0
    along = lambda s0, s1: tuple(sorted(((s0 - begin) * turn, (s1 - begin) * turn)))  # noqa: E731
    holes = [(*along(o[0], o[1]), o[2], o[3]) for o in inner_open]
    gate = (*along(*doors), walk, -10.2)
    way, back = pierced(m, a, b, foot, top, holes + [gate], "concrete", WALL, joints(0.0, 0.0))
    for hole in holes:
        louvre(m, a, way, hole[0], hole[1], hole[2], hole[3], back)
    roller(m, a, way, *gate, back)
    # the front, which looks along the road to the east
    p, q = (corners[2], corners[1]) if south else (corners[1], corners[2])
    start = outer if south else inner
    across = lambda t0, t1: tuple(sorted((abs(t0 - start), abs(t1 - start))))  # noqa: E731
    holes = [(*across(*o), -6.9, -5.35) for o in front_open]
    entry = (*across(*door), float(road(front, side * 18.6)) + FLOOR, -11.5)
    way, back = pierced(m, p, q, foot, top, holes + [entry], "concrete", WALL, joints(0.0, 0.0))
    for hole in holes:
        louvre(m, p, way, *hole, back)
    steel_door(m, p, way, *entry, back)
    # the side away from the road, the back above the tunnel's roof, the roof and its rim
    far = [corners[3], corners[2]] if south else [corners[2], corners[3]]
    m.wall(far, foot, top, "concrete", WALL)
    end = [corners[0], corners[3]] if south else [corners[3], corners[0]]
    m.wall(end, -8.5, top, "concrete", WALL)
    order = [corners[2], corners[1], corners[0]] if south else [corners[0], corners[1], corners[2]]
    coping(m, order, top, top + 0.20)
    coping(m, far, top, top + 0.20)
    coping(m, end, top, top + 0.20)
    m.grid([[(*corners[0], top + 0.05), (*corners[1], top + 0.05)], [(*corners[3], top + 0.05), (*corners[2], top + 0.05)]], "membrane", (0.62, 0.61, 0.58), joints(3.0, 9.0),
           down=False)
    # rust below the louvres, and a pipe from the roof
    pipe = spot(front + 0.07, side * 21.6)
    m.bar((*pipe, -13.6), (*pipe, top), 0.055, "steel", (0.62, 0.61, 0.57), 10)


def annexes(m):
    """Low rooms in front of the tall blocks, and a transformer box on the north side."""
    for s0, s1, t0, t1, top in ((321.8, 328.4, 21.0, 28.4, -10.2), (322.7, 328.0, -27.5, -21.5, -10.2)):
        middle = spot((s0 + s1) / 2, (t0 + t1) / 2)
        m.block(middle, ALONG, s1 - s0, t1 - t0, -14.8, top, "concrete", WALL, joints(0.0, 0.0), bottom=False)
        m.block(middle, ALONG, s1 - s0 + 0.16, t1 - t0 + 0.16, top, top + 0.16, "concrete", RIM)
        side = 1 if t0 > 0 else -1
        near = t0 if side > 0 else t1
        door = spot(s1 - 2.4, near - side * 0.03)
        m.block(door, ALONG, 1.0, 0.08, -13.95, -11.85, "paint", DOOR)
        lamp = spot(s1 - 2.4, near - side * 0.12)
        m.block(lamp, ALONG, 0.5, 0.22, -11.45, -11.28, "paint", DARK_GREY)
        m.block(lamp, ALONG, 0.42, 0.18, -11.48, -11.45, "lamp", (0.95, 0.80, 0.52))
    box = spot(325.0, -20.6)
    m.block(box, ALONG, 1.9, 1.3, -14.1, -12.25, "paint", (0.33, 0.31, 0.27))
    m.block(box, ALONG, 2.0, 1.4, -12.25, -12.17, "paint", (0.28, 0.26, 0.23))


def portal(m, face, out):
    """What spans the road: a parapet, below it the outermost bridge beam, the pier in the middle with its crash barrier. `out` is 1 at the
    eastern mouth, -1 at the western."""
    top = lambda t: TUNNEL.parapet(face, t)  # noqa: E731
    foot = lambda t: TUNNEL.ceiling(face, t)  # noqa: E731
    web = lambda t: foot(t) + 1.47 - 0.15 * np.abs(t) / HALF  # noqa: E731
    under = lambda t: -6.45 - 0.35 * np.abs(t) / HALF if out > 0 else web(t) + 0.12  # noqa: E731
    ts = np.linspace(HALF, -HALF, 23) * out  # so that the outside lies on the right of the way
    at = lambda reach, height: [(*spot(face + out * reach, t), float(height(t))) for t in ts]  # noqa: E731
    faces = [(0.38, top, 0.38, under), (0.38, under, 0.10, under), (0.10, under, 0.10, web), (0.10, web, 0.30, lambda t: web(t) - 0.09), (0.30, lambda t: web(t) - 0.09, 0.30, lambda t: web(t) - 0.24),
             (0.30, lambda t: web(t) - 0.24, 0.12, lambda t: web(t) - 0.36), (0.12, lambda t: web(t) - 0.36, 0.12, lambda t: foot(t) + 0.42), (0.12, lambda t: foot(t) + 0.42, 0.34, lambda t: foot(t) + 0.24),
             (0.34, lambda t: foot(t) + 0.24, 0.34, foot), (0.34, foot, -0.7, foot)]
    for k, (r0, h0, r1, h1) in enumerate(faces):
        upper, lower = np.array(at(r0, h0)), np.array(at(r1, h1))
        points = np.stack([upper, lower])
        slope = np.array([*(ALONG * out), 0.0]) * float(np.mean(upper[:, 2] - lower[:, 2])) + np.array([0, 0, 1.0]) * (r1 - r0)
        normal = unit(slope)
        n = len(ts)
        faces_ = [t for j in range(n - 1) for t in ([j, n + j, j + 1], [j + 1, n + j, n + j + 1])]
        uv = np.stack([np.broadcast_to(ts * out, (2, n)), points[..., 2]], -1).reshape(-1, 2)
        m.add(points.reshape(-1, 3), np.broadcast_to(normal, (2 * n, 3)), uv, faces_, "concrete", WALL if k == 0 else BEAM, joints(11.4 if k == 0 else 0.0, 0.0))
    # top of the parapet with a pale rim, its back, and the bearing ledge on both abutments
    m.sweep(np.array(at(0.38, lambda t: top(t) - 0.02)), np.array([(0.05, 0.0), (0.05, 0.17), (-0.50, 0.17), (-0.50, 0.0)]), "concrete", RIM)
    rear = [spot(face + out * -0.10, t) for t in ts[::-1]]
    m.wall(rear, lambda e, n: terrain(np.stack([e, n], -1)) - 0.5, lambda e, n: top(aside(e, n)), "concrete", WALL)
    for t in (-HALF + 0.35, HALF - 0.35):
        m.block(spot(face - out * 0.25, t), ALONG, 1.1, 0.7, float(road(face, HALF)), float(foot(HALF)) + 0.02, "concrete", BEAM, bottom=False)
    # the pier: a wall with a wider head
    base = float(road(face, 0.0))
    middle = -0.22
    m.block(spot(face - out * 0.55, middle), ALONG, 1.75, 0.86, base - 0.3, float(foot(0.0)) - 0.42, "concrete", BEAM, bottom=False)
    m.block(spot(face - out * 0.55, middle), ALONG, 1.95, 1.30, float(foot(0.0)) - 0.42, float(foot(0.0)) + 0.02, "concrete", BEAM)
    barrier(m, face, out, middle, base)


def barrier(m, face, out, middle, base):
    """Steel rails that keep cars off the pier, with a striped nose."""
    start, end = face + out * 0.5, face + out * 6.2
    wave = np.array([(0.0, 0.42), (0.055, 0.47), (0.055, 0.53), (0.0, 0.575), (0.0, 0.615), (0.055, 0.66), (0.055, 0.72), (0.0, 0.77)])
    for side in (-1, 1):
        near, far = middle + side * 0.52, middle + side * 0.30
        path = [(*spot(start, near), base), (*spot((start + end) / 2, near), base), (*spot(end, far), base)]
        if side * out < 0:
            path = path[::-1]
        m.sweep(np.array(path), wave, "steel", (0.62, 0.63, 0.63), open_profile=True, caps=False)
        for s in np.linspace(start + 0.3, end - 0.4, 5):
            t = np.interp(abs(s - face), [abs(start - face), abs((start + end) / 2 - face), abs(end - face)], [near, near, far]) - side * 0.10
            m.block(spot(s, t), ALONG, 0.10, 0.15, base - 0.1, base + 0.80, "paint", (0.38, 0.30, 0.22))
    nose = spot(end + out * 0.05, middle)
    way = ACROSS if out < 0 else -ACROSS  # its face looks along the road, away from the tunnel
    m.block(nose - ALONG * out * 0.12, way, 0.62, 0.22, base + 0.25, base + 0.85, "paint", (0.90, 0.66, 0.06))
    for k in range(3):  # black bars that slant
        d, z0, z1 = -0.31 + 0.22 * k, base + 0.25, base + 0.85
        a = [(*(nose + way * min(max(x, -0.31), 0.31)), z) for x, z in ((d, z0), (d + 0.11, z0), (d + 0.33, z1), (d + 0.22, z1))]
        points = np.array(a)
        m.add(points, np.broadcast_to([*(ALONG * out), 0.0], (4, 3)), points[:, :2], [[0, 1, 2], [0, 2, 3]], "paint", BLACK)
    m.block(spot((start + end) / 2, middle), ALONG, end - start if out > 0 else start - end, 1.3, base - 0.1, base + 0.14, "concrete", (0.58, 0.57, 0.53))


def models():
    m = Big("pike_mouths")
    portal(m, EAST, 1.0)
    portal(m, WEST, -1.0)
    for side in (-1, 1):
        tall_block(m, side)
    annexes(m)
    return [m]


__all__ = ["models"]
