"""People built from the free MakeHuman body: a build, clothes that fit it, and the bones that move it.

HUMAN is a folder with two public copies of the MakeHuman assets, which their makers gave away without conditions (CC0). This file only
reads the data; it shares no code with the MakeHuman program.

    HUMAN/body      makehuman/data of https://github.com/makehumancommunity/makehuman (body, shapes, bones)
    HUMAN/dress     usr/share/makehuman/data of makehuman-data_1.1.1-1.2_all.deb, http://old-releases.ubuntu.com/ubuntu/pool/universe/
                    m/makehuman/ (skins, clothes, hair and eyes in full size)

Lengths are metres; x points to the person's left, y up and z to the front.
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

UNIT = 0.1  # the body counts in decimetres
AGES = {"young": 25.0, "old": 90.0}

# Bones the game moves. The finer ones of the free rig (face, toes, breast, palm) follow the bone behind the arrow.
SIDE = ["clavicle", "shoulder01", "upperarm01", "upperarm02", "lowerarm01", "lowerarm02", "wrist"] + [
    f"finger{f}-{k}" for f in range(1, 6) for k in range(1, 4)]
LEG = ["pelvis", "upperleg01", "upperleg02", "lowerleg01", "lowerleg02", "foot", "toe2-1"]
SPINE = ["root", "spine05", "spine04", "spine03", "spine02", "spine01", "neck01", "neck02", "neck03", "head"]
BONES = SPINE + [f"{b}.{s}" for s in "LR" for b in LEG + SIDE]
NUMBER = {b: i for i, b in enumerate(BONES)}


class Data:
    """The files of the free body, read once."""

    def __init__(self, folder):
        self.body, self.dress = Path(folder) / "body", Path(folder) / "dress"
        places, maps, self.faces, self.face_maps = [], [], [], []
        group = ""
        for line in open(self.body / "3dobjs/base.obj"):
            kind, *rest = line.split() or [""]
            if kind == "v":
                places.append([float(x) for x in rest[:3]])
            elif kind == "vt":
                maps.append([float(x) for x in rest[:2]])
            elif kind == "g":
                group = rest[0]
            elif kind == "f" and group == "body":
                corner = [q.split("/") for q in rest]
                self.faces.append([int(q[0]) - 1 for q in corner])
                self.face_maps.append([int(q[1]) - 1 for q in corner])
        self.places, self.maps = np.array(places), np.array(maps)
        rig = json.loads((self.body / "rigs/default.mhskel").read_text())
        self.joints = rig["joints"]
        self.rig = rig["bones"]
        self.parent = [self._kept(self.rig[b]["parent"]) for b in BONES]
        self.weights = np.zeros((len(places), len(BONES)))
        for bone, rows in json.loads((self.body / "rigs/default_weights.mhw").read_text())["weights"].items():
            at = self._kept(bone)
            index = np.array([r[0] for r in rows], int)
            np.add.at(self.weights[:, max(at, 0)], index, [r[1] for r in rows])
        self.weights /= self.weights.sum(1, keepdims=True)

    def _kept(self, bone):
        """The number of the nearest bone up the tree that the game moves."""
        while bone is not None:
            if bone in NUMBER:
                return NUMBER[bone]
            if bone.startswith("toe"):
                side = bone[-1]
                return NUMBER[f"toe2-1.{side}"] if bone[3] != "2" or bone.startswith("toe2-1") is False else NUMBER[f"foot.{side}"]
            bone = self.rig[bone]["parent"]
        return -1

    @lru_cache(maxsize=None)
    def target(self, name):
        """How far one shape moves every corner."""
        moved = np.zeros_like(self.places)
        file = self.body / "targets" / f"{name}.target"
        # some average shapes have no file, because they are what the plain body already is
        rows = [r.split() for r in open(file) if r.strip() and r[0] != "#"] if file.exists() else []
        if rows:
            moved[[int(r[0]) for r in rows]] = [[float(x) for x in r[1:4]] for r in rows]
        return moved

    @lru_cache(maxsize=None)
    def item(self, kind, name, folder=None):
        """How a piece of clothing hangs on the body, from its .mhclo file, and its shape from the .npz file beside it."""
        place = self.dress / kind / (folder or name)
        out = {"refs": [], "share": [], "off": [], "scale": [None] * 3, "hidden": np.zeros(len(self.places), bool)}
        part = ""
        for line in open(place / f"{name}.mhclo", errors="replace"):
            word = line.split()
            if not word or word[0][0] == "#":
                continue
            if word[0] in ("verts", "delete_verts"):
                part = word[0]
            elif word[0][1:] == "_scale":
                out["scale"]["xyz".index(word[0][0])] = (int(word[1]), int(word[2]), float(word[3]))
            elif part == "verts" and (word[0].isdigit()):
                if len(word) == 1:
                    word = word * 3 + ["1", "0", "0", "0", "0", "0"]
                out["refs"].append([int(x) for x in word[:3]])
                out["share"].append([float(x) for x in word[3:6]])
                out["off"].append([float(x) for x in word[6:9]])
            elif part == "delete_verts":
                numbers = line.replace("-", " - ").split()
                at = 0
                while at < len(numbers):
                    first = last = int(numbers[at])
                    if at + 2 < len(numbers) and numbers[at + 1] == "-":
                        last = int(numbers[at + 2])
                        at += 2
                    out["hidden"][first:last + 1] = True
                    at += 1
        shape = np.load(place / f"{name}.npz", allow_pickle=False)
        out["refs"], out["share"], out["off"] = (np.array(out[k]) for k in ("refs", "share", "off"))
        out["faces"] = [_corners(f) for f in shape["fvert"].astype(int).tolist()]
        out["face_maps"] = [m[:len(f)] for m, f in zip(shape["fuvs"].astype(int).tolist(), out["faces"])]
        out["maps"] = shape["texco"].astype(float)
        out["folder"] = place
        return out


def _corners(face):
    """A triangle is stored as four numbers, the last one a repetition."""
    return face[:3] if face[3] in face[:3] else face


def _halves(value, low, middle, high):
    """A slider from 0 to 1 as shares of its three measured shapes."""
    if value < 0.5:
        return {low: 1 - 2 * value, middle: 2 * value}
    return {middle: 2 - 2 * value, high: 2 * value - 1}


class Body:
    """One build of the body. Sliders run from 0 to 1, 0.5 is the average person; `extra` adds single shapes by name."""

    def __init__(self, data, sex, age=30, race=None, muscle=0.5, weight=0.5, height=0.5, extra=None):
        self.data = data
        old = np.clip((age - AGES["young"]) / (AGES["old"] - AGES["young"]), 0, 1)
        places = data.places.copy()
        for when, much in (("young", 1 - old), ("old", old)):
            if much == 0:
                continue
            for people, share in (race or {"caucasian": 1.0}).items():
                places += much * share * data.target(f"macrodetails/{people}-{sex}-{when}")
            for m, ms in _halves(muscle, "minmuscle", "averagemuscle", "maxmuscle").items():
                for w, ws in _halves(weight, "minweight", "averageweight", "maxweight").items():
                    part = much * ms * ws
                    if part == 0:
                        continue
                    places += part * data.target(f"macrodetails/universal-{sex}-{when}-{m}-{w}")
                    for h, hs in _halves(height, "minheight", "", "maxheight").items():
                        if h and hs:
                            places += part * hs * data.target(f"macrodetails/height/{sex}-{when}-{m}-{w}-{h}")
                    if sex == "female":
                        places += part * data.target(f"breast/{sex}-{when}-{m}-{w}-averagecup-averagefirmness")
        for name, much in (extra or {}).items():
            places += much * data.target(name)
        self.places = places * UNIT

    def joint(self, name):
        return self.places[self.data.joints[name]].mean(0)

    def heads(self):
        """Where every bone starts, in the order of BONES."""
        return np.array([self.joint(self.data.rig[b]["head"]) for b in BONES])

    def tail(self, bone):
        return self.joint(self.data.rig[bone]["tail"])


class Part:
    """A piece of a person: corners with their bones, faces, and where these lie on their picture."""

    def __init__(self, places, weights, faces, maps, face_maps):
        self.places, self.weights, self.faces, self.maps, self.face_maps = places, weights, faces, maps, face_maps

    def only(self, chosen):
        """The same part with some of its faces."""
        return Part(self.places, self.weights, [self.faces[i] for i in chosen], self.maps, [self.face_maps[i] for i in chosen])


def skin(body, hidden=None):
    """The bare body without the corners that clothes cover."""
    data = body.data
    keep = np.ones(len(body.places), bool) if hidden is None else ~hidden
    whole = Part(body.places, data.weights, data.faces, data.maps, data.face_maps)
    return whole.only([i for i, f in enumerate(data.faces) if keep[f].all()])


def worn(body, kind, name, folder=None):
    """A piece of clothing, hair or an eye, fitted to the body. Returns the part and the corners of the body it covers."""
    data = body.data
    item = data.item(kind, name, folder)
    refs, share = item["refs"], item["share"]
    # what stands off the skin grows with the body
    grow = np.array([UNIT if s is None else np.abs(body.places[s[0], k] - body.places[s[1], k]) / s[2] for k, s in enumerate(item["scale"])])
    places = (body.places[refs] * share[:, :, None]).sum(1) + item["off"] * grow
    weights = (data.weights[refs] * np.clip(share, 0, 1)[:, :, None]).sum(1)
    weights /= weights.sum(1, keepdims=True)
    return Part(places, weights, item["faces"], item["maps"], item["face_maps"]), item["hidden"]
