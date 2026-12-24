"""Works out a model's wear map with rays: how much daylight a spot gets, which edges rub, where dirt settles, how far rain runs down.

Run: python wear.py NUMBERS.npz OUT.png [SIZE] (make.py does it). The picture's channels:
red daylight, green rubbed edges, blue dirt in corners and near the ground, alpha distance below the upper edge (1 at the edge, 0 at 1.2 m).
"""
import multiprocessing
import sys

import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
from PIL import Image
from scipy import ndimage

RAYS = 96
# an edge counts as rubbed if the surface turns away within this many metres
EDGE = 0.012
CORNER = 0.16
RUN = 1.2
# light that reaches a spot after one more bounce, as a share of the light around it
BOUNCE = 0.35


def spots(mesh, size):
    """The place and direction of every picture point that a triangle covers."""
    place = np.zeros((size, size, 3), np.float32)
    way = np.zeros((size, size, 3), np.float32)
    seen = np.zeros((size, size), bool)
    uv = mesh["map"] * size - 0.5
    for t in mesh["triangles"][~mesh["shared"][mesh["triangles"][:, 0]]]:
        a, b, c = uv[t]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(area) < 1e-9:
            continue
        x0, y0 = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int), size - 1)
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        w1 = ((gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])) / area
        w2 = ((b[0] - a[0]) * (gy - a[1]) - (gx - a[0]) * (b[1] - a[1])) / area
        w0 = 1 - w1 - w2
        # thin faces must not fall between the points, so points up to half a step outside count too
        slack = 0.75 * np.linalg.norm([b - a, c - a, c - b], axis=1).max() / abs(area)
        inside = (w0 > -slack) & (w1 > -slack) & (w2 > -slack)
        if not inside.any():
            continue
        w = np.clip(np.stack([w0[inside], w1[inside], w2[inside]], 1), 0, 1)
        w /= w.sum(1)[:, None]
        gx, gy = gx[inside], gy[inside]
        new = ~seen[gy, gx] | (np.minimum(np.minimum(w0, w1), w2)[inside] > 0)
        place[gy[new], gx[new]] = w[new] @ mesh["position"][t]
        way[gy[new], gx[new]] = w[new] @ mesh["normal"][t]
        seen[gy[new], gx[new]] = True
    way /= np.maximum(np.linalg.norm(way, axis=2), 1e-9)[:, :, None]
    return place, way, seen


def _frames(n):
    side = np.where(np.abs(n[:, 2:3]) < 0.9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
    x = np.cross(side, n)
    x /= np.linalg.norm(x, axis=1)[:, None]
    return x, np.cross(n, x)


def _directions(rng, count, n, x, y):
    """One ray for each spot, more often straight out than along the surface, as daylight counts."""
    u, v = rng.random((2, count))
    r, t = np.sqrt(u), 2 * np.pi * v
    return n * np.sqrt(1 - u)[:, None] + x * (r * np.cos(t))[:, None] + y * (r * np.sin(t))[:, None]


def _work(job):
    points, triangles, flats, p, n, seed, ground = job
    rng = np.random.default_rng(seed)
    scene = rtcore_scene.EmbreeScene()
    TriangleMesh(scene, points.astype(np.float32), triangles.astype(np.int32))
    x, y = _frames(n)
    count = len(p)
    light, corner, edge = np.zeros(count), np.zeros(count), np.zeros(count)
    start = (p + n * 0.0015).astype(np.float32)
    under = (p - n * 0.0015).astype(np.float32)
    for _ in range(RAYS):
        way = _directions(rng, count, n, x, y).astype(np.float32)
        far = scene.run(start, way, query="DISTANCE")
        free = far > 1e6
        if ground is not None:
            # the ground under the model lies in its shade, so it sends up little light
            down = way[:, 2] < -1e-3
            hit = start + way * (start[:, 2:3] / np.maximum(-way[:, 2:3], 1e-3))
            shade = down & (hit[:, 0] > ground[0]) & (hit[:, 0] < ground[2]) & (hit[:, 1] > ground[1]) & (hit[:, 1] < ground[3])
            light += free & ~shade
        else:
            light += free
        corner += np.clip(1 - far / CORNER, 0, 1)
    for _ in range(RAYS // 3):
        way = -_directions(rng, count, n, x, y).astype(np.float32)
        hits = scene.run(under, way, dists=np.full(count, EDGE, np.float32), query="INTERSECT")
        found = np.nonzero(hits >= 0)[0]
        # the back of a thin sheet is no edge
        turned = np.einsum("ij,ij->i", flats[hits[found]], n[found])
        edge[found[np.abs(turned) < 0.75]] += 1
    up = np.tile(np.array([[0, 0, 1]], np.float32), (count, 1))
    # just below a wall's surface, the way up ends where the wall does
    run = scene.run((p - n * 0.003).astype(np.float32), up, query="DISTANCE")
    upright = np.clip(1.4 - np.abs(n[:, 2]) * 2.2, 0, 1)
    return light / RAYS, corner / RAYS, edge / (RAYS // 3), np.where(run < RUN, (1 - run / RUN) * upright, 0.0)


def _even(value, p, wheels):
    """Wheels turn, but the shade of the arch around them does not. So a wheel's rings get the same light on all sides, and only small parts
    such as bolts keep their own shade."""
    for x, y, z, radius, width in wheels:
        across, up = p[:, 1] - y, p[:, 2] - z
        away = np.hypot(across, up)
        own = np.nonzero((away < radius * 1.01) & (np.abs(p[:, 0] - x) < width * 0.51))[0]
        turn = np.arctan2(up[own], across[own])
        ring = (away[own] / 0.02).astype(int) * 1000 + np.floor((p[own, 0] - x) / 0.03).astype(int)
        order = np.argsort(ring, kind="stable")
        for few in np.split(order, np.nonzero(np.diff(ring[order]))[0] + 1):
            if len(few) < 40:
                continue
            waves = np.stack([np.ones(len(few))] + [wave(k * turn[few]) for k in (1, 2, 3) for wave in (np.cos, np.sin)], 1)
            smooth = waves @ np.linalg.lstsq(waves, value[own[few]], rcond=None)[0]
            value[own[few]] += smooth.mean() - smooth
    return value


def bake(body, others, size, stands=True, wheels=()):
    place, way, seen = spots(body, size)
    points = np.concatenate([body["position"]] + [o["position"] for o in others])
    parts, first = [], 0
    for m in [body] + others:
        parts.append(m["triangles"] + first)
        first += len(m["position"])
    triangles = np.concatenate(parts)
    a, b, c = points[triangles[:, 0]], points[triangles[:, 1]], points[triangles[:, 2]]
    flats = np.cross(b - a, c - a)
    flats /= np.maximum(np.linalg.norm(flats, axis=1), 1e-12)[:, None]
    ground = None
    if stands:
        low, high = points.min(0), points.max(0)
        ground = (low[0] - 0.1, low[1] - 0.1, high[0] + 0.1, high[1] + 0.1)
    rows, columns = np.nonzero(seen)
    p, n = place[rows, columns].astype(float), way[rows, columns].astype(float)
    cores = multiprocessing.cpu_count()
    cuts = np.array_split(np.arange(len(p)), cores * 6)
    jobs = [(points, triangles, flats, p[c], n[c], i, ground) for i, c in enumerate(cuts)]
    with multiprocessing.get_context("fork").Pool(cores) as pool:
        light, corner, edge, run = (np.concatenate(x) for x in zip(*pool.map(_work, jobs)))
    # daylight is never quite shut out: what lies around a dark corner is lit and sends some light in
    light = light / (1 - BOUNCE * (1 - light))
    height = np.maximum(p[:, 2], 0.0)  # pieces of buildings go on below the ground
    dirt = np.clip(corner * 1.5, 0, 1)
    if stands:
        dirt = np.clip(dirt + 0.55 * np.exp(-height / 0.35) * np.clip(1.2 - np.abs(n[:, 2]), 0, 1), 0, 1)
    light, dirt = _even(light, p, wheels), _even(dirt, p, wheels)
    out = np.zeros((size, size, 4), np.float32)
    for k, channel in enumerate((light, np.clip(edge * 1.8, 0, 1), dirt, run)):
        out[rows, columns, k] = channel
    # rays are few, so each piece is smoothed a little, never across its border
    weight = ndimage.gaussian_filter(seen.astype(np.float32), 0.8)
    for k in range(3):
        soft = ndimage.gaussian_filter(out[:, :, k] * seen, 0.8) / np.maximum(weight, 1e-6)
        out[:, :, k] = np.where(seen, soft, 0)
    nearest = ndimage.distance_transform_edt(~seen, return_distances=False, return_indices=True)
    out = out[nearest[0], nearest[1]]
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), seen.mean()


def main():
    data = np.load(sys.argv[1])
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 1024
    names = sorted({k.split(":")[0] for k in data.files})
    meshes = {n: {k.split(":")[1]: data[k] for k in data.files if k.startswith(n + ":")} for n in names}
    body = meshes.pop("body")
    # daylight comes in through the panes
    others = [m for n, m in meshes.items() if n not in ("label", "glass")]
    picture, used = bake(body, others, size, bool(data["body:stands"]), data["body:wheels"])
    Image.fromarray(picture[::-1]).save(sys.argv[2])
    print("wear map", size, "covers", round(float(used) * 100), "%")


if __name__ == "__main__":
    main()
