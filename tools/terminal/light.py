"""Works out how much light reaches every corner of the large shapes, against what the engine assumes there.

The engine lights everything in the shade as if it stood alone in an open field: the whole sky above, sunlit ground below. Under a roof
both are wrong. Here rays leave every corner. One that gets away brings the light of the sky, one that hits something brings what that
place throws back, which depends on its own sun, its own view of the sky, its colour and what it gets from its neighbours.
"""
import json
import struct
from multiprocessing import Pool

import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh

SUN_AZIMUTH, SUN_HEIGHT = np.radians(235.0), np.radians(47.86)  # view/airport_view.gd and data/skies.tsv, clouds_noon
SUN, SKY = 4.5 / np.pi, 0.48  # radiance that a white sheet facing the sun throws back, and that of the average sky, in the photo's units
FIELD = 0.20 * (SUN * np.sin(SUN_HEIGHT) + SKY)  # what the engine lets the ground throw back
TOWARDS_SUN = np.array([np.sin(SUN_AZIMUTH) * np.cos(SUN_HEIGHT), np.cos(SUN_AZIMUTH) * np.cos(SUN_HEIGHT), np.sin(SUN_HEIGHT)])
RAYS, FIRST_RAYS = 196, 36
BOUNCES = 2  # how often light goes on from surface to surface before the last look
LAMP = 2.4  # what a lamp shines with, as in big.gdshader
AWAY = 0.02
WORKERS = 4
KINDS = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}

_scene = None
_glow = None  # what each triangle throws back


def _directions(count):
    """Spread over a half sphere, denser towards its top, as light counts on a flat piece."""
    k = np.arange(count) + 0.5
    r, turn = np.sqrt(k / count), np.pi * (1 + 5 ** 0.5) * k
    return np.stack([r * np.cos(turn), r * np.sin(turn), np.sqrt(1 - r * r)], 1)


def _rays(points, normals, count):
    helper = np.where(np.abs(normals[:, 2:]) < 0.9, [[0.0, 0.0, 1.0]], [[1.0, 0.0, 0.0]])
    u = np.cross(normals, helper)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    v = np.cross(normals, u)
    d = _directions(count)
    ways = u[:, None] * d[None, :, :1] + v[:, None] * d[None, :, 1:2] + normals[:, None] * d[None, :, 2:]
    starts = np.repeat(points + normals * AWAY, count, 0)
    return starts.astype(np.float32), ways.reshape(-1, 3).astype(np.float32)


def _open(job):
    """For the triangles of the scene: the share of open sky, and whether the sun reaches them."""
    points, normals = job
    starts, ways = _rays(points, normals, FIRST_RAYS)
    hit = _scene.run(starts, ways).reshape(-1, FIRST_RAYS)
    up = ways[:, 2].reshape(-1, FIRST_RAYS) > 0
    sky = ((hit < 0) & up).mean(1)
    field = ((hit < 0) & ~up).mean(1)
    facing = normals @ TOWARDS_SUN
    seen = _scene.run((points + normals * AWAY).astype(np.float32), np.tile(TOWARDS_SUN, (len(points), 1)).astype(np.float32)) < 0
    return SUN * np.maximum(facing, 0) * seen + SKY * sky + FIELD * field


def _share(job):
    """For the triangles of the scene: what the surfaces around them throw at them."""
    points, normals = job
    starts, ways = _rays(points, normals, FIRST_RAYS)
    hit = _scene.run(starts, ways)
    return np.where(hit < 0, 0.0, _glow[np.maximum(hit, 0)]).reshape(-1, FIRST_RAYS).mean(1)


def _gather(job):
    points, normals = job
    starts, ways = _rays(points, normals, RAYS)
    hit = _scene.run(starts, ways)
    up = ways[:, 2] > 0
    alone = np.where(up, SKY, FIELD)
    true = np.where(hit < 0, alone, _glow[np.maximum(hit, 0)])
    return true.reshape(-1, RAYS).mean(1) / alone.reshape(-1, RAYS).mean(1)


def _shared(task, points, normals, step):
    jobs = [(points[k:k + step], normals[k:k + step]) for k in range(0, len(points), step)]
    with Pool(WORKERS) as pool:
        return np.concatenate(pool.map(task, jobs, 4))


def spread(models, around, albedo_around):
    """Fills in the light of every part. `around` are triangles that keep light away and throw some back, but are not drawn here."""
    global _scene, _glow
    corners, albedo, shine = [around], [albedo_around], [np.zeros(len(around))]
    for model in models:
        for part in model.parts:
            if part.material == "big":
                lamp = part.kind == "lamp"
                tone = (np.clip(part.color, 0, 1) ** 2.2)[part.faces].mean((1, 2))
                corners.append(part.points[part.faces])
                albedo.append(np.zeros(len(tone)) if lamp else tone)
                shine.append(tone * LAMP if lamp else np.zeros(len(tone)))
    corners, albedo, shine = np.concatenate(corners).astype(np.float32), np.concatenate(albedo), np.concatenate(shine)
    _scene = rtcore_scene.EmbreeScene()
    TriangleMesh(_scene, corners)
    # the first ray makes the scene ready, which has to happen before the work is shared out
    _scene.run(np.zeros((1, 3), np.float32), np.array([[0, 0, 1]], np.float32))
    normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]).astype(float)
    long = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.where(long > 1e-9, normals / np.maximum(long, 1e-9), [[0.0, 0.0, 1.0]])
    middles = corners.mean(1).astype(float)
    received = _shared(_open, middles, normals, 4000)
    _glow = received * albedo + shine
    for _ in range(BOUNCES):
        _glow = (received + _shared(_share, middles, normals, 4000)) * albedo + shine
    parts = [part for model in models for part in model.parts]
    points = np.concatenate([_inside(part) for part in parts])
    light = _shared(_gather, points, np.concatenate([part.normals for part in parts]), 1500)
    first = 0
    for part in parts:
        part.light = np.minimum(_calm(part, light[first:first + len(part.points)]), 1.0)
        first += len(part.points)
    return len(points), len(corners)


def _inside(part):
    """The corners, moved a little towards the middle of their faces, so that no ray starts inside the next wall."""
    middle = part.points[part.faces].mean(1)
    total, count = np.zeros_like(part.points), np.zeros(len(part.points))
    for k in range(3):
        np.add.at(total, part.faces[:, k], middle)
        np.add.at(count, part.faces[:, k], 1)
    way = total / np.maximum(count, 1)[:, None] - part.points
    long = np.linalg.norm(way, axis=1, keepdims=True)
    return part.points + way * np.minimum(0.25, 0.12 / np.maximum(long, 1e-6))


def _calm(part, light):
    """Each corner takes a little from its neighbours."""
    total, count = light * 2.0, np.full(len(light), 2.0)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        for x, y in ((a, b), (b, a)):
            np.add.at(total, part.faces[:, x], light[part.faces[:, y]])
            np.add.at(count, part.faces[:, x], 1.0)
    return total / count


def read(path, without=()):
    """All triangles of a GLB file in metres east, north and up, without the nodes of these names."""
    data = open(path, "rb").read()
    size = struct.unpack("<I", data[12:16])[0]
    doc, blob = json.loads(data[20:20 + size]), data[20 + size + 8:]
    found = []
    for node in doc["nodes"]:
        if "mesh" not in node or node["name"] in without:
            continue
        for part in doc["meshes"][node["mesh"]]["primitives"]:
            arrays = []
            for index, width in ((part["attributes"]["POSITION"], 3), (part["indices"], 1)):
                accessor = doc["accessors"][index]
                view = doc["bufferViews"][accessor["bufferView"]]
                arrays.append(np.frombuffer(blob, KINDS[accessor["componentType"]], accessor["count"] * width,
                                            view.get("byteOffset", 0) + accessor.get("byteOffset", 0)).reshape(-1, width))
            points = np.stack([arrays[0][:, 0], -arrays[0][:, 2], arrays[0][:, 1]], 1)
            found.append(points[arrays[1][:, 0]].reshape(-1, 3, 3))
    return np.concatenate(found)


def ground(repository, west, south, east, north, step=4.0):
    """The bare ground of the game as triangles."""
    near = json.load(open(f"{repository}/assets/ground/height_near.json"))
    heights = np.fromfile(f"{repository}/assets/ground/height_near.r16", "<u2").reshape(near["count"], -1) * near["scale"] + near["offset"]
    e, n = np.arange(west, east, step), np.arange(south, north, step)
    rows = np.round((near["north"] - n) / near["step"]).astype(int)
    columns = np.round((e - near["west"]) / near["step"]).astype(int)
    points = np.stack([*np.meshgrid(e, n), heights[np.ix_(rows, columns)]], -1)
    a, b, c, d = points[:-1, :-1], points[:-1, 1:], points[1:, 1:], points[1:, :-1]
    return np.concatenate([np.stack((a, b, c), 2).reshape(-1, 3, 3), np.stack((a, c, d), 2).reshape(-1, 3, 3)])
