"""Smooth ways for vehicles: corners become arcs, pieces of road join each other, and what is towed follows.

Points are east and north in metres. A way is a row of points about STEP apart.
"""
import numpy as np

STEP = 0.5


def lengths(way):
    """How far along the way every point lies."""
    return np.r_[0.0, np.cumsum(np.hypot(*np.diff(way, axis=0).T))]


def evened(way, step=STEP):
    """The same way with points at even distances."""
    keep = np.r_[True, np.hypot(*np.diff(way, axis=0).T) > 1e-6]
    way = way[keep]
    s = lengths(way)
    at = np.linspace(0.0, s[-1], max(int(round(s[-1] / step)), 1) + 1)
    return np.c_[np.interp(at, s, way[:, 0]), np.interp(at, s, way[:, 1])]


def rounded(corners, radii, step=STEP):
    """A way through corners, each cut off by an arc of its radius, or a smaller one where the sides are too short."""
    corners, out = np.asarray(corners, float), [np.asarray(corners[0], float)]
    for before, corner, after, radius in zip(corners[:-2], corners[1:-1], corners[2:], radii[1:-1]):
        u, v = corner - before, after - corner
        room = 0.499 * min(np.hypot(*u), np.hypot(*v))
        u, v = u / np.hypot(*u), v / np.hypot(*v)
        turn = np.arctan2(u[0] * v[1] - u[1] * v[0], u @ v)
        if abs(turn) < 1e-3 or radius <= 0:
            out.append(corner)
            continue
        cut = min(radius * np.tan(abs(turn) / 2), room)
        radius = cut / np.tan(abs(turn) / 2)
        left = np.array([-u[1], u[0]]) * np.sign(turn)
        middle = corner - u * cut + left * radius
        for part in np.linspace(0.0, abs(turn), max(int(radius * abs(turn) / step), 2) + 1):
            out.append(middle - left * radius * np.cos(part) + u * radius * np.sin(part))
    out.append(corners[-1])
    return evened(np.array(out), step)


def ahead(way):
    """The direction of travel at every point."""
    d = np.gradient(way, axis=0)
    return d / np.hypot(*d.T)[:, None]


def beside(way, shift):
    """A way that keeps a distance to the right of this one."""
    d = ahead(way)
    return evened(way + np.c_[d[:, 1], -d[:, 0]] * shift)


def nearest(way, point):
    """The number of the way's point that lies nearest to a place."""
    return int(np.argmin(np.hypot(*(way - np.asarray(point, float)).T)))


def link(a, b):
    """The bend from the end of one way into the beginning of the next."""
    p, q, u, v = a[-1], b[0], ahead(a[-3:])[-1], ahead(b[:3])[0]
    far = np.hypot(*(q - p))
    turn = np.arccos(np.clip(u @ v, -1.0, 1.0))
    reach = far * (2 / 3) / (1 + np.cos(turn / 2))  # the nearest thing to an arc
    t = np.linspace(0.0, 1.0, max(int(far / STEP) * 2, 4))[:, None]
    return ((1 - t) ** 3 * p + 3 * (1 - t) ** 2 * t * (p + u * reach) + 3 * (1 - t) * t * t * (q - v * reach) + t**3 * q)[1:-1]


def closed(pieces, soft=1.6):
    """One closed way of several pieces. Steering takes a moment, so bends begin and end gently. The first point does not come again at the end."""
    parts = []
    for this, following in zip(pieces, pieces[1:] + pieces[:1]):
        parts += [this, link(this, following)]
    way = evened(np.vstack(parts + [pieces[0][:1]]))[:-1]
    reach = np.arange(-int(4 * soft / STEP), int(4 * soft / STEP) + 1) * STEP
    weight = np.exp(-0.5 * (reach / soft) ** 2)
    weight /= weight.sum()
    long = np.vstack([way[-len(reach):], way, way[: len(reach)]])
    way = np.c_[np.convolve(long[:, 0], weight, "same"), np.convolve(long[:, 1], weight, "same")][len(reach):-len(reach)]
    return evened(np.vstack([way, way[:1]]))[:-1]


def bends(way):
    """How much a closed way turns at every point, in radians to the left for each metre."""
    d = way - np.roll(way, 1, axis=0)
    turn = np.arctan2(d[:, 1], d[:, 0])
    change = np.angle(np.exp(1j * (np.roll(turn, -1) - turn)))
    step = np.hypot(*d.T).mean()
    return (change + np.roll(change, 1) + np.roll(change, -1)) / 3 / step


def towed(way, reach):
    """Where the point `reach` metres behind goes that is towed along a closed way, and the direction in which it is pulled."""
    behind = way[-1] - ahead(way[-3:])[-1] * reach
    out = np.empty_like(way)
    for _ in range(2):  # the second time round it has forgotten where it began
        for i, front in enumerate(way):
            pull = front - behind
            behind = front - pull * (reach / np.hypot(*pull))
            out[i] = behind
    return out, (way - out) / reach


def turned(start, bends_, radius, step=STEP):
    """A way made of arcs and straight pieces. `start` is east, north and heading [rad]; each bend is (-1 left, 0 straight, 1 right; metres)."""
    out, (east, north, heading) = [np.array(start[:2], float)], start
    for side, long in bends_:
        for d in np.linspace(0.0, long, max(int(long / step), 1) + 1)[1:]:
            if side == 0:
                out.append(np.array([east + np.sin(heading) * d, north + np.cos(heading) * d]))
            else:
                now = heading + side * d / radius
                out.append(np.array([east + side * radius * (np.cos(heading) - np.cos(now)), north - side * radius * (np.sin(heading) - np.sin(now))]))
        (east, north), heading = out[-1], heading + side * long / radius
    return np.array(out)


def shortest(a, b, radius, step=STEP):
    """All ways of two arcs with a straight piece between them that lead from one place and heading [rad] to another, the shortest first."""
    found = []
    for first in (-1, 1):
        for last in (-1, 1):
            c = np.array(a[:2]) + np.array([np.cos(a[2]), -np.sin(a[2])]) * first * radius
            d = np.array(b[:2]) + np.array([np.cos(b[2]), -np.sin(b[2])]) * last * radius
            far, way = np.hypot(*(d - c)), np.arctan2(*(d - c))
            if first == last:
                heading, straight = way, far
            elif far >= 2 * radius:
                heading, straight = way + first * np.arcsin(2 * radius / far), np.sqrt(far**2 - 4 * radius**2)
            else:
                continue
            turns = [(first * (heading - a[2])) % (2 * np.pi), (last * (b[2] - heading)) % (2 * np.pi)]
            turns = [0.0 if turn > 2 * np.pi - 1e-6 else turn for turn in turns]
            found.append((sum(turns) * radius + straight, [(first, turns[0] * radius), (0, straight), (last, turns[1] * radius)]))
    return [turned(a, bends_, radius, step) for _, bends_ in sorted(found, key=lambda one: one[0])]
