"""Builds the people of the game: one shared picture, one table of movements and one mesh for each person of cast.tsv.

    python make.py REPOSITORY HUMAN RECORDINGS GODOT [sheet] [moves] [NAME...]

HUMAN holds two folders of the MakeHuman project, released as CC0: `body` (makehuman/data of https://github.com/makehumancommunity/makehuman)
and `dress` (the full-size clothes, skins and hair of the Ubuntu package makehuman-data 1.1.1). RECORDINGS holds the .bvh files moves.py names.
Without names or steps everything is built.

A person has no bones in the game. Every corner knows up to four bones and how much it follows each; the shader reads from the table of
movements how those bones are turned and where they are. All men share one set of bones and all women another, so every mesh is first moved
onto the bones of the average person.
"""
import csv
import ctypes
import json
import subprocess
import sys
from pathlib import Path

import meshoptimizer
import numpy as np
from meshoptimizer import simplifier
from scipy.spatial.transform import Rotation

import human
import moves
import sheet
import wardrobe
from human import BONES, NUMBER

RATE = 15  # pictures a second in the table; the shader fills in between them
EXTRA = ["case", "rod", "phone"]  # bones for what a person carries; their size is zero while it is not there
WITH_EXTRA = len(BONES) + len(EXTRA)
HANDS = {"rest": (0.35, 0.45, 0.3), "grip": (1.0, 1.2, 0.7), "hold": (0.6, 0.7, 0.4)}
# How the hands move a bag, over a recording of somebody who only stands or walks: seconds, how much they follow, the middle between them
# (up and ahead, metres), how far the back leans forward (degrees). world/people/crew_view.gd lets the bag itself follow the same way.
BAG = {"take": [(0.0, 0, 1.00, 0.25, 0), (0.50, 1, 0.86, 0.62, 24), (0.70, 1, 0.86, 0.62, 24), (1.35, 1, 1.02, 0.36, -2), (1.6, 1, 1.02, 0.36, -2)],
       "carry": [(0.0, 1, 1.02, 0.36, -2)],
       "put": [(0.0, 1, 1.02, 0.36, -2), (0.65, 1, 0.92, 0.66, 16), (0.85, 1, 0.92, 0.66, 16), (1.35, 0, 1.00, 0.30, 2), (1.6, 0, 1.0, 0.25, 0)]}
APART = 0.21  # metres from the middle to each hand
KINDS = ["skin", "top", "bottom", "accent", "hair", "plain", "red", "black", "knit", "eye", "case", "scalp"]
CASE = np.array([0.36, 0.24, 0.56])  # metres: width between the hands, thickness, length
ROD = 0.41
RAYS = 64
SKIRTS = ("female_elegantsuit01",)
HAIRLINE = 3  # rows of faces
NEAR = 0.45  # metres: what is further away takes no light from a corner
SPREAD = 3.0  # metres of a person that the whole width of the shared picture would cover, about
FINE, FLAT = [0.0015, 0.003, 0.006, 0.012, 0.024], [0.05, 0.10]  # metres: errors of the simpler versions with picture, and of those without


# small on disk; on the chip it stays uncompressed, because blocks would eat the fine strands and seams
SETTINGS = """[remap]

importer="texture"
type="CompressedTexture2D"

[deps]

source_file="res://assets/people/sheet.png"

[params]

compress/mode=1
compress/lossy_quality=0.85
compress/normal_map=2
mipmaps/generate=true
mipmaps/limit=-1
roughness/mode=1
process/fix_alpha_border=false
detect_3d/compress_to=0
"""


def table(path):
    lines = [line for line in open(path) if line[0] != "#"]
    return list(csv.DictReader(lines, delimiter="\t"))


# ---- movements

def hand(body, move, side, along, palm):
    """Turns a hand so that the fingers point along `along` and the palm faces `palm`."""
    heads = body.heads()
    at = {b: heads[NUMBER[f"{b}.{side}"]] for b in ("wrist", "finger3-1", "finger2-1", "finger5-1")}
    rest = at["finger3-1"] - at["wrist"]
    down = np.cross(rest, at["finger2-1"] - at["finger5-1"]) * (1 if side == "L" else -1)
    turn = moves.frame(np.array(along, float), np.array(palm, float)) * moves.frame(rest, down).inv()
    many = Rotation.from_quat(np.repeat(turn.as_quat()[None], len(move), 0))
    move.turns[NUMBER[f"wrist.{side}"]] = many


def arm(body, move, side, target, partly=None):
    """Brings a wrist to a place, or with `partly` = (places of the palm, shares) so far of the way there."""
    if partly is not None:
        target = partly[0] - np.array([0, 0, 0.085])
    moves.reach(body, move, (f"upperarm01.{side}", f"lowerarm01.{side}", f"wrist.{side}"), target, partly[1] if partly is not None else None)


def _reach(body, feet):
    """How high somebody holds a bag against a man of average height, whose head begins 1.58 m above the ground."""
    return (body.heads()[NUMBER["head"]][1] - feet_floor(feet)) / 1.58


def handle(body, feet, move, what):
    """Lets both hands take, carry or put down a bag."""
    when = np.arange(len(move)) * move.step
    keys = np.array(BAG[what], float)
    k = np.clip(np.searchsorted(keys[:, 0], when, side="right") - 1, 0, max(len(keys) - 2, 0))
    far = min(1, len(keys) - 1)
    t = np.clip((when - keys[k, 0]) / np.maximum(keys[k + far, 0] - keys[k, 0], 1e-6), 0, 1)
    now = keys[k] + (keys[k + far] - keys[k]) * (t * t * (3 - 2 * t))[:, None]
    lean = np.radians(now[:, 4])
    size = _reach(body, feet)
    for b, name in enumerate(BONES):
        part = {"root": 0.0, "spine05": 0.25, "spine04": 0.5, "spine03": 0.75, "head": 0.6}.get(name, 1.0)
        if not name.startswith(("pelvis", "upperleg", "lowerleg", "foot", "toe")):
            move.turns[b] = Rotation.from_rotvec(np.outer(lean * part, [1.0, 0, 0])) * move.turns[b]
    for side, s in (("L", 1), ("R", -1)):
        spot = np.stack([np.full(len(move), s * APART), now[:, 2] * size, now[:, 3]], 1)
        free = move.turns[NUMBER[f"wrist.{side}"]]
        arm(body, move, side, None, (spot, now[:, 1]))
        hand(body, move, side, (-s * 0.25, 0.10, 0.96), (-s * 0.95, 0.25, -0.2))
        move.turns[NUMBER[f"wrist.{side}"]] = moves.between(free, move.turns[NUMBER[f"wrist.{side}"]], now[:, 1:2])


def record(body, feet, row, folder):
    """One row of moves.tsv on one body: the move, its speed over the ground, and the turns and places of what is carried."""
    move = moves.fit(body, moves.Recording(folder / f"{row['recording']}.bvh", float(row["from [s]"]), float(row["to [s]"]), rate=30))
    extra = row["with"].split()
    if row["lean [deg]"] != "-":
        moves.level(move, [("spine04", 0.3), ("spine03", 0.5), ("spine02", 0.8), ("spine01", 1)], np.radians(float(row["lean [deg]"])), 0.7)
    if row["look [deg]"] != "-":
        moves.level(move, [("neck01", 0.2), ("neck02", 0.4), ("neck03", 0.7), ("head", 1)], np.radians(float(row["look [deg]"])))
    speed = 0.0
    if row["kind"] == "walk":
        moves.ground(body, move, feet, False)
        move, speed = moves.stride(body, move, float(row["fade [s]"]))
    else:
        if row["kind"] == "seat":
            starts = moves.pose(body, move)
            move.hips[:, 1] -= np.median(np.minimum(feet.low(move, starts, "L"), feet.low(move, starts, "R")))
        else:
            moves.ground(body, move, feet, True)
        moves.face_front(move)
        if row["kind"] != "once":
            move = moves.loop(move, float(row["fade [s]"]))
    size = {name: np.zeros(len(move)) for name in EXTRA}
    turn = {name: Rotation.identity(len(move)) for name in EXTRA}
    place = {name: np.zeros((len(move), 3)) for name in EXTRA}
    grips = {"L": row["hands"], "R": row["hands"]}
    hips = move.hips
    if extra[0] in BAG:
        handle(body, feet, move, extra[0])
        grips = {"L": "rest", "R": "rest"}
    if extra[0] == "wheel":
        for side, s in (("L", 1), ("R", -1)):
            arm(body, move, side, hips * [0, 1, 0] + [s * 0.18, 0.16, hips[:, 2].mean() + 0.47])
            hand(body, move, side, (-s * 0.35, 0.55, 0.75), (-s * 0.75, -0.65, 0.1))
    if extra[0] == "phone":
        arm(body, move, "R", hips + [-0.10, 0.20, 0.27])
        hand(body, move, "R", (0.30, 0.75, 0.35), (0.25, 0.45, -0.85))
        grips["R"] = "hold"
    if extra[0] == "pull":
        arm(body, move, "R", hips * [0.4, 0.5, 0.0] + [-0.26, 0.5 * hips[:, 1].mean() - 0.11, -0.30])
        hand(body, move, "R", (0.0, -0.80, -0.55), (0.75, -0.2, 0.3))
        grips["R"] = "grip"
    if extra[0] == "case":
        # it stands upright to the right and does not sway with the person; the hand lies on its handle
        beside = np.array([-0.35, 0.03 + CASE[2] / 2, 0.10])
        grasp = beside + [0, CASE[2] / 2 + ROD, 0.038 - CASE[1] / 2]
        arm(body, move, "R", np.repeat([grasp + [0.01, 0.035, -0.085]], len(move), 0))
        hand(body, move, "R", (-0.05, -0.30, 0.95), (0.05, -0.95, -0.30))
        grips["R"] = "hold"
    for side in "LR":
        moves.curl(body, move, side, HANDS[grips[side]])
    starts = moves.pose(body, move)
    grip = {s: (starts[:, NUMBER[f"finger3-1.{s}"]] + starts[:, NUMBER[f"finger3-2.{s}"]]) / 2 for s in "LR"}
    if extra[0] == "phone":
        way = Rotation.from_matrix(np.stack([(0.95, -0.2, 0.2), np.cross((0.2, 0.5, -0.84), (0.95, -0.2, 0.2)), (0.2, 0.5, -0.84)], 1))
        way = Rotation.from_matrix(_square(way.as_matrix()))
        turn["phone"] = Rotation.from_quat(np.repeat(way.as_quat()[None], len(move), 0))
        place["phone"] = grip["R"] + way.apply([0, 0.03, 0.022])
        size["phone"][:] = 1
    if extra[0] == "pull":
        wheels = np.stack([grip["R"][:, 0], np.full(len(move), 0.03), grip["R"][:, 2] - 0.62], 1)
        along = grip["R"] - wheels
        along /= np.linalg.norm(along, axis=1)[:, None]
        side = np.repeat([[1.0, 0, 0]], len(move), 0)
        turn["case"] = turn["rod"] = Rotation.from_matrix(np.stack([side, np.cross(along, side), along], 2))
        place["case"] = place["rod"] = wheels + along * CASE[2] / 2
        size["case"][:] = size["rod"][:] = 1
    if extra[0] == "case":
        turn["case"] = turn["rod"] = Rotation.from_matrix(np.repeat([[[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]]], len(move), 0))
        place["case"] = place["rod"] = np.repeat([beside], len(move), 0)
        size["case"][:] = size["rod"][:] = 1
    if extra[0] == "bag":
        when = np.arange(len(move)) * move.step
        # the loop starts one fade later than the recording did
        a, b = (float(x) - 0.0 for x in extra[1:3])
        size["case"][(when >= a) & (when <= b)] = 1
        across = (grip["L"] - grip["R"]) * [1, 0.6, 1]
        across /= np.linalg.norm(across, axis=1)[:, None]
        front = np.cross(across, [0, 1.0, 0])
        front /= np.linalg.norm(front, axis=1)[:, None]
        turn["case"] = Rotation.from_matrix(np.stack([across, np.cross(front, across), front], 2))
        place["case"] = (grip["L"] + grip["R"]) / 2 + front * 0.13 + [0, -0.03, 0]
    return move, speed, [(turn[n], place[n], size[n]) for n in EXTRA]


def _square(m):
    """The nearest true turn to a matrix."""
    u, _, v = np.linalg.svd(m)
    return u @ np.diag([1, 1, np.linalg.det(u @ v)]) @ v


def feet_floor(feet):
    return feet.points["L"][0][1][1]


def rows_of(body, feet, row, folder):
    """The part of the table that one move of one body fills: rows x bones x 2 x 4 in Godot's directions, and the speed."""
    move, speed, carried = record(body, feet, row, folder)
    starts, heads, floor = moves.pose(body, move), body.heads(), feet_floor(feet)
    long = len(move) * move.step
    count = max(2, round(long * RATE))
    at = np.arange(count) / count * len(move)
    first, second = np.floor(at).astype(int), (np.floor(at).astype(int) + 1) % len(move)
    share = at - np.floor(at)
    out = np.zeros((count, WITH_EXTRA, 2, 4))
    for b in range(WITH_EXTRA):
        if b < len(BONES):
            turns, size = move.turns[b], np.ones(len(move))
            # corners count their height from the floor, as the moves do
            place = starts[:, b] - turns.apply(np.repeat(heads[b][None] - [0, floor, 0], len(move), 0))
        else:
            turns, place, size = carried[b - len(BONES)]
        q = turns.as_quat()
        one, two = q[first], q[second]
        two = np.where((one * two).sum(1, keepdims=True) < 0, -two, two)
        q = one + (two - one) * share[:, None]
        q /= np.linalg.norm(q, axis=1)[:, None]
        for k in range(1, count):
            if q[k] @ q[k - 1] < 0:
                q[k] = -q[k]
        p = place[first] + (place[second] - place[first]) * share[:, None]
        out[:, b, 0] = q * [-1, 1, -1, 1]
        out[:, b, 1, :3] = p * [-1, 1, -1]
        out[:, b, 1, 3] = size[np.round(at).astype(int) % len(move)]
    return out, long, speed


# ---- what a person carries

def _box(low, high, bone):
    """A box with slightly rounded edges on one bone."""
    low, high = np.array(low, float), np.array(high, float)
    r = min(0.02, (high - low).min() * 0.3)
    p, faces = [], []
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for end in (0, 1):
            first = len(p)
            for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                c = np.zeros(3)
                c[axis] = high[axis] if end else low[axis]
                c[u] = high[u] - r if a else low[u] + r
                c[v] = high[v] - r if b else low[v] + r
                p.append(c)
            faces.append([first, first + 1, first + 2, first + 3] if end else [first + 3, first + 2, first + 1, first])
    p = np.array(p)
    # the strips along the edges and the triangles at the corners join the six plates
    middle = (low + high) / 2
    key = {tuple((c > middle).astype(int)) + (i // 8,): i for i, c in enumerate(p)}
    for axis in range(3):
        u, v = (axis + 1) % 3, (axis + 2) % 3
        for a in (0, 1):
            for b in (0, 1):
                def spot(end, plate):
                    s = [0, 0, 0]
                    s[axis], s[u], s[v] = end, a, b
                    return key[tuple(s) + (plate,)]
                f = [spot(0, u), spot(1, u), spot(1, v), spot(0, v)]
                faces.append(f if a != b else f[::-1])
    for s in np.ndindex(2, 2, 2):
        f = [key[s + (0,)], key[s + (1,)], key[s + (2,)]]
        faces.append(f if sum(s) % 2 else f[::-1])
    w = np.zeros((len(p), WITH_EXTRA))
    w[:, bone] = 1
    return human.Part(p, w, faces, np.full((1, 2), 0.5), [[0] * len(f) for f in faces])


def carried():
    """Case, its rod and a phone, each around its own zero point. Yields part and kind."""
    x, y, z = CASE / 2
    case, rod, phone = len(BONES), len(BONES) + 1, len(BONES) + 2
    yield _box((-x, -y, -z), (x, y, z), case), "case"
    for k in (-0.6, -0.2, 0.2, 0.6):
        yield _box((k * x - 0.022, -y - 0.006, -z * 0.92), (k * x + 0.022, y + 0.006, z * 0.92), case), "case"
    yield _box((-0.06, -0.012, z), (0.06, 0.012, z + 0.03), case), "black"
    for s in (-1, 1):
        yield _box((s * (x - 0.03) - 0.018, -y - 0.012, -z - 0.03), (s * (x - 0.03) + 0.018, -y + 0.04, -z + 0.03), case), "black"
        yield _box((s * 0.075 - 0.007, y - 0.045, z - 0.02), (s * 0.075 + 0.007, y - 0.03, z + ROD - 0.01), rod), "black"
    yield _box((-0.085, y - 0.052, z + ROD - 0.02), (0.085, y - 0.024, z + ROD + 0.01), rod), "black"
    yield _box((-0.037, -0.075, -0.004), (0.037, 0.075, 0.004), phone), "black"


# ---- one person

class Skeletons:
    """The average man and the average woman, whose bones everybody shares."""

    def __init__(self, data):
        self.body = {sex: human.Body(data, sex) for sex in ("male", "female")}
        self.heads = {sex: b.heads() for sex, b in self.body.items()}
        self.feet = {}
        for sex, b in self.body.items():
            shoe = human.worn(b, "clothes", "shoes02")[0]
            self.feet[sex] = moves.Feet(b, shoe.places[:, 1].min())


def person(data, picture, bones, row):
    """All corners and triangles of one person: {"body": ..., "hair": ...}."""
    race = {k: float(row[k]) for k in ("caucasian", "asian", "african") if float(row[k])}
    body = human.Body(data, row["sex"], float(row["age"]), race, float(row["muscle"]), float(row["weight"]))
    gear = row["gear"].split()
    clothes, covered = human.worn(body, "clothes", row["clothes"])
    shoes, more = human.worn(body, "clothes", row["shoes"])
    skin = human.skin(body, covered | more)
    # the inside of the mouth and the hollows behind the eyes never show
    skin = skin.only([i for i, m in enumerate(skin.face_maps) if picture.islands[m[0]] not in (1, 3, 6)])
    dye = sheet.dyes(row["clothes"], clothes)
    marked = {id(f): k for f, k in zip(clothes.faces, dye)}
    parts = []
    hat = wardrobe.hat(body) if "hat" in gear else None
    if "vest" in gear:
        vest = wardrobe.vest(body, [clothes, skin])
        clothes = wardrobe.under(vest, clothes)
        parts.append((vest, picture.cell("vest", vest.maps), ["accent"] * len(vest.faces), "body"))
        # the vest has the accent colour, so the shirt goes with the trousers
        marked = {k: "bottom" if v == "accent" else v for k, v in marked.items()}
    parts.append((clothes, picture.cell(row["clothes"], clothes.maps), [marked[id(f)] for f in clothes.faces], "body"))
    a, b, c, d = sheet.SOCKS[row["shoes"]]
    inside = (shoes.maps > (a, b)).all(1) & (shoes.maps < (c, d)).all(1)
    sock = np.array([inside[m].any() for m in shoes.face_maps])
    high = np.array([shoes.places[f][:, 1].max() for f in shoes.faces]) - shoes.places[:, 1].min()
    bare = row["clothes"] in SKIRTS
    # under trousers a long sock would only poke through
    worn = np.flatnonzero(~sock | (high < 0.13) | bare)
    shoes = shoes.only(worn)
    parts.append((shoes, picture.cell(row["shoes"], shoes.maps), ["black" if sock[i] or bare and high[i] > 0.10 else "plain" for i in worn], "body"))
    eye = human.worn(body, "eyes", "low-poly")[0]
    parts.append((eye, picture.cell(row["eyes"], eye.maps), ["eye"] * len(eye.faces), "body"))
    kinds = ["skin"] * len(skin.faces)
    if bare:
        # it is winter: dark tights
        legs = wardrobe.share(data.weights, "upperleg", "lowerleg", "foot", "toe")
        kinds = ["black" if legs[f].mean() > 0.5 else k for f, k in zip(skin.faces, kinds)]
    if "gloves" in gear:
        hands = wardrobe.share(data.weights, "wrist", "finger")
        kinds = ["black" if hands[f].mean() > 0.6 else k for f, k in zip(skin.faces, kinds)]
    skin.places = _tucked(skin, clothes)
    middle = np.array([skin.places[f].mean(0) for f in skin.faces])
    way = wardrobe.normals(skin.places, skin.faces)
    way = np.array([way[f].mean(0) for f in skin.faces])
    head = np.array([data.weights[f, NUMBER["head"]].min() > 0.5 for f in skin.faces])
    if hat is not None:
        cap = wardrobe.Hull([hat])
        inside = head & (cap.above(middle, way, 0.04) > 0.001) & (cap.above(middle - [0, 0.03, 0], way, 0.04) > 0.001)
        chosen = np.flatnonzero(~inside)
        skin, kinds = skin.only(chosen), [kinds[i] for i in chosen]
        parts.append((hat, picture.cell("knit", hat.maps), ["knit"] * len(hat.faces), "body"))
    elif row["hair"] != "-":
        hair = human.worn(body, "hair", row["hair"])[0]
        parts.append((hair, picture.cell(row["hair"], hair.maps), ["hair"] * len(hair.faces), "hair"))
        below = head & (wardrobe.Hull([hair]).above(middle, way, 0.05) > 0.001)
        # the skin near the hairline shows between the strands
        for _ in range(HAIRLINE):
            open_ = np.zeros(len(skin.places), bool)
            open_[np.unique(np.concatenate([np.array(f) for f, b in zip(skin.faces, below) if not b]))] = True
            below &= ~np.array([open_[f].any() for f in skin.faces])
        kinds = ["scalp" if b and k == "skin" else k for b, k in zip(below, kinds)]
    parts.append((skin, picture.skin(row["skin"], data.maps), kinds, "body"))
    brows = human.worn(body, "eyebrows", row["brows"])[0]
    parts.append((brows, picture.cell(row["brows"], brows.maps), ["hair"] * len(brows.faces), "hair"))
    if "muffs" in gear:
        over = hat.top if hat is not None else 0.012 if row["hair"] != "-" else 0.0
        muffs = wardrobe.muffs(body, over)
        parts.append((muffs, None, ["red"] * muffs.cups + ["black"] * (len(muffs.faces) - muffs.cups), "body"))
    fix, floor = bones.heads[row["sex"]] - body.heads(), feet_floor(bones.feet[row["sex"]])
    for part, *_ in parts:
        part.weights = np.pad(part.weights, ((0, 0), (0, len(EXTRA))))
        part.places = part.places + part.weights[:, :len(BONES)] @ fix - [0, floor, 0]
    lift = -shoes.places[:, 1].min()
    for part, kind in carried():
        if "bag" in gear or "case" in gear:
            parts.append((part, None, ["black" if "bag" in gear and kind == "case" else kind] * len(part.faces), "body"))
    out = {surface: _corners([p[:3] for p in parts if p[3] == surface]) for surface in ("body", "hair")}
    _shade(out)
    return out, lift


def _tucked(skin, clothes, gap=0.008):
    """Skin right under a cloth moves in a little, so that it cannot poke through."""
    out = wardrobe.normals(skin.places, skin.faces)
    high = wardrobe.Hull([clothes]).above(skin.places - out * 0.012, out, 0.045)
    return skin.places - out * np.where(high > 0, np.maximum(gap + 0.012 - high, 0), 0)[:, None]


def _corners(parts):
    """Joins parts into lists of corners and triangles."""
    rows = {k: [] for k in ("place", "normal", "map", "bone", "share", "kind")}
    lists, first = [], 0
    for part, maps, kinds in parts:
        normal = wardrobe.normals(part.places, part.faces)
        own = part.weights.any(1)
        corner, triangle = {}, []
        for f, m, kind in zip(part.faces, part.face_maps, kinds):
            k = KINDS.index(kind)
            c = [corner.setdefault((a, b if maps is not None else 0, k), len(corner)) for a, b in zip(f, m)]
            triangle.append(c[:3])
            if len(c) == 4:
                triangle.append([c[0], c[2], c[3]])
        keys = np.array(list(corner))
        order = np.argsort(-part.weights[keys[:, 0]], axis=1)[:, :4]
        share = np.take_along_axis(part.weights[keys[:, 0]], order, 1)
        assert own[keys[:, 0]].all()
        rows["place"].append(part.places[keys[:, 0]])
        rows["normal"].append(normal[keys[:, 0]])
        rows["map"].append(maps[keys[:, 1]] if maps is not None else np.full((len(keys), 2), 0.5))
        rows["bone"].append(order)
        rows["share"].append(share / share.sum(1, keepdims=True))
        rows["kind"].append(keys[:, 2])
        lists.append(np.array(triangle) + first)
        first += len(keys)
    out = {k: np.concatenate(v) for k, v in rows.items()}
    out["triangles"] = np.concatenate(lists)
    t = out["triangles"]
    a, b, c = (out["place"][t[:, k]] for k in range(3))
    out["triangles"] = t[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-10]
    return out


def _shade(surfaces):
    """How much of the sky around every corner is free, seen in the standing pose. What is carried stays out of it."""
    from embreex import rtcore_scene
    from embreex.mesh_construction import TriangleMesh
    scene = rtcore_scene.EmbreeScene()
    solid = []
    for s in surfaces.values():
        t = s["triangles"][s["bone"][s["triangles"][:, 0], 0] < len(BONES)]
        solid.append(s["place"][t])
    keep = TriangleMesh(scene, np.concatenate(solid).astype(np.float32))
    turn = np.random.default_rng(3)
    for name, s in surfaces.items():
        n = s["normal"]
        side = np.cross(n, np.where(np.abs(n[:, :1]) < 0.7, [[1.0, 0, 0]], [[0, 1.0, 0]]))
        side /= np.maximum(np.linalg.norm(side, axis=1), 1e-9)[:, None]
        other = np.cross(n, side)
        free = np.zeros(len(n))
        for k in range(RAYS):
            r, a = np.sqrt((k + turn.random(len(n))) / RAYS), 2 * np.pi * (k * 0.618034 + turn.random(len(n)) * 0.1)
            way = side * (r * np.cos(a))[:, None] + other * (r * np.sin(a))[:, None] + n * np.sqrt(np.maximum(1 - r * r, 0))[:, None]
            far = scene.run((s["place"] + n * 0.004).astype(np.float32), way.astype(np.float32), query="DISTANCE")
            free += np.clip(far / NEAR, 0, 1) ** 0.5
        s["shade"] = np.where(s["bone"][:, 0] < len(BONES), free / RAYS, 1.0)
        if name == "hair":
            s["shade"] = 0.35 + 0.65 * s["shade"]
    del keep


# the Python wrapper forgets to say what this function takes, and then cannot hand over a plain number
_WITH_LOOK = simplifier.lib.meshopt_simplifyWithAttributes
_WITH_LOOK.restype = ctypes.c_size_t
_WITH_LOOK.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p,
                       ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float, ctypes.c_uint,
                       ctypes.c_void_p]


def simpler(s, name):
    """Adds the far versions to a surface. Returns lists of triangles with their errors."""
    t, p = s["triangles"].astype(np.uint32), s["place"].astype(np.float32)
    levels, last = [], len(t)
    # a picture that slides over the face shows more than a face that is a little flatter
    head = (s["share"] * (s["bone"] == NUMBER["head"])).sum(1, keepdims=True)
    current = t
    for error in FINE:
        room = np.zeros(current.size, np.uint32)
        look = np.concatenate([s["normal"] * 0.25 * error, s["map"] * SPREAD * (1 + head), (np.eye(len(KINDS)) * 2.0 * error)[s["kind"]][:, :8],
                               s["place"] * 2 * head], 1).astype(np.float32)
        count = simplifier.simplify_with_attributes(room, current.ravel(), p, look, np.ones(look.shape[1], np.float32), target_index_count=0,
                                                    target_error=error, options=meshoptimizer.SIMPLIFY_ERROR_ABSOLUTE)
        left = room[:count].reshape(-1, 3)
        if len(left) > last * 0.8 or not len(left):
            continue
        current, last = left, len(left)
        levels.append((error, left.astype(np.int64)))
    # from far away a person is a few flat colours
    place, weld = np.unique(np.round(p, 4), axis=0, return_inverse=True)
    weld = weld.ravel()
    source = np.zeros(len(place), int)
    source[weld] = np.arange(len(p))
    near = levels[-1][1] if levels else s["triangles"]
    for error in FLAT:
        w = weld[near].astype(np.uint32)
        w = w[(w[:, 0] != w[:, 1]) & (w[:, 1] != w[:, 2]) & (w[:, 0] != w[:, 2])]
        room = np.zeros(w.size, np.uint32)
        count = meshoptimizer.simplify_sloppy(room, w.ravel(), place.astype(np.float32), target_index_count=0, target_error=error / np.ptp(place, axis=0).max())
        left = room[:count].reshape(-1, 3).astype(int)
        if len(left) > last * 0.8 or not len(left):
            continue
        last = len(left)
        c = source[left]
        kind = s["kind"][c]
        most = np.where(kind[:, 1] == kind[:, 2], kind[:, 1], kind[:, 0])
        keys = np.stack([c.ravel(), np.repeat(most, 3)], 1)
        keys, back = np.unique(keys, axis=0, return_inverse=True)
        first = len(s["place"])
        maps = s["map"].copy()
        for k in ("place", "normal", "bone", "share", "shade"):
            s[k] = np.concatenate([s[k], s[k][keys[:, 0]]])
        plain = np.array([_typical(s, maps, k) for k in keys[:, 1]])
        s["map"] = np.concatenate([s["map"], plain])
        s["kind"] = np.concatenate([s["kind"], keys[:, 1]])
        levels.append((error, back.reshape(-1, 3) + first))
    return levels


def _typical(s, maps, kind):
    """One spot on the picture that stands for a whole kind."""
    if "typical" not in s:
        s["typical"] = {}
    if kind not in s["typical"]:
        on = np.flatnonzero(s["kind"][:len(maps)] == kind)
        middle = np.median(maps[on], 0)
        s["typical"][kind] = maps[on[np.argmin(np.linalg.norm(maps[on] - middle, axis=1))]]
    return s["typical"][kind]


def write(target, surfaces, woman):
    """One line of JSON and then plain numbers, for people.gd."""
    head, chunks, said = [], [], []
    for name, s in surfaces.items():
        lists = [s["triangles"]]
        levels = simpler(s, name)
        lists += [t for _, t in levels]
        share = np.floor(s["share"] * 255).astype(int)
        share[:, 0] += 255 - share.sum(1)
        bone = s["bone"] + (WITH_EXTRA if woman else 0)
        color = np.stack([s["shade"], np.zeros(len(s["shade"])), np.zeros(len(s["shade"])), (s["kind"] + 0.5) / 255], 1)
        head.append({"name": name, "corners": len(s["place"]), "triangles": [len(t) for t in lists], "errors": [e for e, _ in levels]})
        for x in (s["place"] * [-1, 1, -1], s["normal"] * [-1, 1, -1], s["map"], color):
            chunks.append(x.astype("<f4").tobytes())
        chunks += [bone.astype(np.uint8).tobytes(), share.astype(np.uint8).tobytes()]
        # Godot counts corners the other way round
        chunks += [t[:, ::-1].astype("<i4").tobytes() for t in lists]
        said.append(name + " " + " ".join([str(len(lists[0]))] + [f"{len(t)}@{e * 1000:g}" for e, t in levels]))
    with open(target, "wb") as file:
        file.write(json.dumps(head).encode() + b"\n" + b"".join(chunks))
    return " | ".join(said)


def main():
    repository, source, recordings, godot = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    asked = sys.argv[5:]
    here, assets, out = repository / "tools/people", repository / "assets/people", repository / "tools/people/out"
    assets.mkdir(parents=True, exist_ok=True)
    out.mkdir(exist_ok=True)
    (out / ".gdignore").touch()
    data = human.Data(source)
    picture, bones, cast = sheet.Sheet(data), Skeletons(data), table(here / "cast.tsv")
    if not asked or "sheet" in asked:
        clothes = {n: human.worn(bones.body["male"], "clothes", n)[0] for n in sheet.CLOTHES}
        picture.draw(clothes).save(assets / "sheet.png")
        if not (assets / "sheet.png.import").exists():
            (assets / "sheet.png.import").write_text(SETTINGS)
    if not asked or "moves" in asked:
        first, blocks = 0, []
        lines = ["# Where each movement lies in moves.res. Made by tools/people/make.py; do not edit.",
                 "move\tfirst row\trows\tlong [s]\tspeed man [m/s]\tspeed woman [m/s]"]
        for row in table(here / "moves.tsv"):
            man, long, speed = rows_of(bones.body["male"], bones.feet["male"], row, recordings)
            woman, _, her = rows_of(bones.body["female"], bones.feet["female"], row, recordings)
            blocks.append(np.concatenate([man, woman], 1))
            lines.append(f"{row['move']}\t{first}\t{len(man)}\t{long:.4f}\t{speed:.3f}\t{her:.3f}")
            first += len(man)
        rows = np.concatenate(blocks)
        rows.reshape(len(rows), -1, 4).astype("<f2").tofile(out / "moves.bin")
        (assets / "moves.tsv").write_text("\n".join(lines) + "\n")
        lines = ["# Where the middle between the hands is while they move a bag. Made by tools/people/make.py; do not edit.",
                 "sex\tmove\tat [s]\tup [m]\tahead [m]"]
        for sex, body in bones.body.items():
            lines += [f"{sex}\t{what}\t{at}\t{up * _reach(body, bones.feet[sex]):.3f}\t{ahead}" for what, keys in BAG.items() for at, _, up, ahead, _ in keys]
        (assets / "hands.tsv").write_text("\n".join(lines) + "\n")
        print("moves", rows.shape)
    names = [n for n in asked if n not in ("sheet", "moves")] or ([] if asked else [r["name"] for r in cast])
    sizes = {}
    if (assets / "people.tsv").exists():
        sizes = {line.split("\t")[0]: line for line in (assets / "people.tsv").read_text().splitlines()[2:]}
    for row in cast:
        if row["name"] in names:
            surfaces, lift = person(data, picture, bones, row)
            print(row["name"], write(out / f"{row['name']}.person", surfaces, row["sex"] == "female"), flush=True)
            sizes[row["name"]] = f"{row['name']}\t{row['sex']}\t{lift:.4f}\t{surfaces['body']['place'][:, 1].max():.3f}"
    head = ["# The people that make.py built. lift: how far the soles would sink into the ground. Made by tools/people/make.py; do not edit.",
            "person\tsex\tlift [m]\theight [m]"]
    (assets / "people.tsv").write_text("\n".join(head + [sizes[r["name"]] for r in cast if r["name"] in sizes]) + "\n")
    steps = (["moves"] if not asked or "moves" in asked else []) + names
    if steps:
        subprocess.run([godot, "--headless", "--path", str(repository), "--script", "res://tools/people/people.gd", "--", *steps], check=True,
                       stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
