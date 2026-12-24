"""How people move: recordings of real people, fitted to the bones of our bodies.

The recordings are the motion capture library of Carnegie Mellon University (mocap.cs.cmu.edu, made with funding from NSF EIA-0196217),
which may be copied, changed and used without permission, in the .bvh form by Bruce Hahne. A public copy with one file for each recording:
https://github.com/una-dinosauria/cmu-mocap (data/SSS/SS_NN.bvh).

x points to the person's left, y up, z to the front, lengths in metres.
"""
import numpy as np
from scipy.spatial.transform import Rotation, Slerp

from human import BONES, NUMBER

# the recordings count in 1/0.45 inch
INCH = 0.0254 / 0.45
# the bones between two recorded joints take part of the turn of each: our bone, first joint, second joint, share of the second
FOLLOWS = [("root", "Hips", "Hips", 0), ("spine05", "Hips", "LowerBack", 0.5), ("spine04", "LowerBack", "LowerBack", 0),
           ("spine03", "LowerBack", "Spine", 0.7), ("spine02", "Spine", "Spine1", 0.6), ("spine01", "Spine1", "Spine1", 0),
           ("neck01", "Spine1", "Neck", 0.6), ("neck02", "Neck", "Neck1", 0.4), ("neck03", "Neck1", "Head", 0.3), ("head", "Head", "Head", 0)]
# limbs hang differently in the recordings' zero pose, so each of these bones is first turned to where the recorded one points
LIMBS = [("clavicle", "Shoulder", None), ("shoulder01", "Shoulder", None), ("upperarm01", "Arm", "lowerarm01"),
         ("upperarm02", "Arm", "lowerarm01"), ("lowerarm01", "ForeArm", "wrist"), ("wrist", "Hand", None), ("pelvis", "Hips", None),
         ("upperleg01", "UpLeg", "lowerleg01"), ("upperleg02", "UpLeg", "lowerleg01"), ("lowerleg01", "Leg", "foot"),
         ("lowerleg02", "Leg", "foot"), ("foot", "Foot", "toe2-1"), ("toe2-1", "ToeBase", None)]
STARTS = {"upperarm01": "upperarm01", "upperarm02": "upperarm01", "lowerarm01": "lowerarm01", "upperleg01": "upperleg01",
          "upperleg02": "upperleg01", "lowerleg01": "lowerleg01", "lowerleg02": "lowerleg01", "foot": "foot"}


class Recording:
    """One .bvh file: how every joint is turned in the room, picture by picture."""

    def __init__(self, path, first=0.0, last=None, rate=30.0):
        names, parents, offsets, channels, open_joints = [], [], [], [], []
        lines = iter(open(path))
        step = 0.0
        for line in lines:
            word = line.split()
            if word[0] in ("ROOT", "JOINT", "End"):
                names.append(word[1] if word[0] != "End" else names[-1] + "End")
                parents.append(open_joints[-1] if open_joints else -1)
                offsets.append([0.0, 0.0, 0.0])
                channels.append(0)
            elif word[0] == "{":
                open_joints.append(len(names) - 1)
            elif word[0] == "}":
                open_joints.pop()
            elif word[0] == "OFFSET":
                offsets[-1] = [float(x) for x in word[1:4]]
            elif word[0] == "CHANNELS":
                channels[-1] = int(word[1])
            elif word[0] == "Frame":
                step = float(word[2])
                break
        # the first picture only shows the T pose
        rows = np.array([[float(x) for x in line.split()] for line in lines if line.strip()])[1:]
        a, b = int(first / step), len(rows) if last is None else int(last / step)
        rows = rows[a:b:max(1, round(1 / rate / step))]
        self.step = step * max(1, round(1 / rate / step))
        self.offsets = np.array(offsets) * INCH
        self.joint = {n: i for i, n in enumerate(names)}
        self.place = rows[:, :3] * INCH
        self.turn = []
        at = 3
        for k, name in enumerate(names):
            own = Rotation.identity(len(rows))
            if channels[k]:
                own = Rotation.from_euler("ZYX", rows[:, at:at + 3], degrees=True)
                at += 3
            self.turn.append(own if parents[k] < 0 else self.turn[parents[k]] * own)


def between(a, b, share):
    """A turn that lies between two lists of turns."""
    return a * Rotation.from_rotvec((a.inv() * b).as_rotvec() * share)


def onto(a, b):
    """The shortest turn that brings direction a to direction b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    axis = np.cross(a, b)
    size = np.linalg.norm(axis)
    return Rotation.identity() if size < 1e-9 else Rotation.from_rotvec(axis / size * np.arctan2(size, a @ b))


def frame(front, side):
    """A turn whose first axis points along `front` and whose third lies closest to `side`."""
    x = front / np.linalg.norm(front)
    y = np.cross(side, x)
    y /= np.linalg.norm(y)
    return Rotation.from_matrix(np.stack([x, y, np.cross(x, y)], 1))


class Move:
    """Turns of all bones against the standing pose, and where the hips are, for every picture."""

    def __init__(self, turns, hips, step):
        self.turns, self.hips, self.step = turns, hips, step  # turns[bone] is a Rotation with one turn per picture

    def __len__(self):
        return len(self.hips)

    def cut(self, a, b):
        return Move([t[a:b] for t in self.turns], self.hips[a:b], self.step)


def fit(body, recording):
    """Puts a recording on a body."""
    heads = body.heads()
    at = {b: heads[NUMBER[b]] for b in BONES}
    turns = [None] * len(BONES)
    for bone, a, b, share in FOLLOWS:
        turns[NUMBER[bone]] = between(recording.turn[recording.joint[a]], recording.turn[recording.joint[b]], share)
    for side, long in (("L", "Left"), ("R", "Right")):
        out = np.array([1.0 if side == "L" else -1.0, 0, 0])
        for bone, joint, towards in LIMBS:
            name = joint if joint == "Hips" else long + joint
            align = Rotation.identity()
            if towards:
                here = at[f"{STARTS[bone]}.{side}"]
                child = {"Arm": "ForeArm", "ForeArm": "Hand", "UpLeg": "Leg", "Leg": "Foot", "Foot": "ToeBase"}[joint]
                align = onto(at[f"{towards}.{side}"] - here, recording.offsets[recording.joint[long + child]])
            if bone == "wrist":
                # in the zero pose of the recordings the palm looks down and the thumb to the front
                hand = frame(at[f"finger3-1.{side}"] - at[f"wrist.{side}"], at[f"finger2-1.{side}"] - at[f"finger5-1.{side}"])
                align = frame(out, np.array([0, 0, 1.0])) * hand.inv()
            turns[NUMBER[f"{bone}.{side}"]] = recording.turn[recording.joint[name]] * align
        # the lower half of the forearm turns half as far as the hand does
        arm, hand = turns[NUMBER[f"lowerarm01.{side}"]], turns[NUMBER[f"wrist.{side}"]]
        turns[NUMBER[f"lowerarm02.{side}"]] = _twist(arm, hand, at[f"wrist.{side}"] - at[f"lowerarm01.{side}"], 0.6)
        for f in range(1, 6):
            for k in range(1, 4):
                turns[NUMBER[f"finger{f}-{k}.{side}"]] = hand
    legs = sum(np.linalg.norm(recording.offsets[recording.joint[j]]) for j in ("LeftLeg", "LeftFoot"))
    own = np.linalg.norm(at["lowerleg01.L"] - at["upperleg01.L"]) + np.linalg.norm(at["foot.L"] - at["lowerleg01.L"])
    return Move(turns, recording.place * own / legs, recording.step)


def _twist(arm, hand, along, share):
    """The arm's turn plus a share of the hand's turn about the arm's own axis."""
    along = along / np.linalg.norm(along)
    q = (arm.inv() * hand).as_quat()
    angle = 2 * np.arctan2(q[:, :3] @ along, q[:, 3])
    angle = (angle + np.pi) % (2 * np.pi) - np.pi
    return arm * Rotation.from_rotvec(along * angle[:, None] * share)


def curl(body, move, side, bend, thumb=0.3):
    """Closes a hand: `bend` is the turn of each finger joint in radians, from the knuckle to the tip."""
    heads = body.heads()
    at = {b: heads[NUMBER[b]] for b in BONES}
    hand = move.turns[NUMBER[f"wrist.{side}"]]
    across = at[f"finger2-1.{side}"] - at[f"finger5-1.{side}"]
    along = at[f"finger3-1.{side}"] - at[f"wrist.{side}"]
    down = np.cross(along, across) * (1 if side == "L" else -1)
    down /= np.linalg.norm(down)
    across = np.cross(along, down)
    across /= np.linalg.norm(across)
    for f in range(2, 6):
        angle = 0.0
        for k in range(1, 4):
            angle += bend[k - 1] * (0.9 + 0.08 * (f - 2))
            move.turns[NUMBER[f"finger{f}-{k}.{side}"]] = hand * Rotation.from_rotvec(across * angle)
    rib = at[f"finger1-2.{side}"] - at[f"finger1-1.{side}"]
    axis = np.cross(rib, along / np.linalg.norm(along) + 0.7 * down)
    axis /= np.linalg.norm(axis)
    for k in range(1, 4):
        move.turns[NUMBER[f"finger1-{k}.{side}"]] = hand * Rotation.from_rotvec(axis * thumb * (0.7 + 0.3 * k))


def pose(body, move):
    """Where every bone starts in every picture: pictures x bones x 3."""
    heads, parent = body.heads(), body.data.parent
    out = np.zeros((len(move), len(BONES), 3))
    for b in range(len(BONES)):
        p = parent[b]
        if p < 0:
            out[:, b] = move.hips
        else:
            out[:, b] = out[:, p] + move.turns[p].apply(heads[b] - heads[p])
    return out


def bend(body, move, places, weights, picture, starts=None):
    """The corners of a part in one picture of a move."""
    heads = body.heads()
    starts = pose(body, move)[picture] if starts is None else starts[picture]
    out = np.zeros_like(places)
    for b in range(len(BONES)):
        w = weights[:, b]
        on = w > 0
        if on.any():
            out[on] += w[on, None] * (move.turns[b][picture].apply(places[on] - heads[b]) + starts[b])
    return out


def smooth(rows, width):
    """A running average over `width` pictures, rows along the first axis."""
    width = max(1, int(width) | 1)
    if width == 1:
        return rows.copy()
    pad = np.concatenate([np.repeat(rows[:1], width // 2, 0), rows, np.repeat(rows[-1:], width // 2, 0)])
    total = np.cumsum(np.concatenate([np.zeros_like(pad[:1]), pad]), 0)
    return (total[width:] - total[:-width]) / width


def heading(turns, front=(0.0, 0.0, 1.0)):
    """Which way a bone looks around the vertical axis, in radians from the front to the person's left."""
    out = turns.apply(front)
    return np.arctan2(out[:, 0], out[:, 2])


def around(angle):
    return Rotation.from_rotvec(np.stack([np.zeros_like(angle), angle, np.zeros_like(angle)], -1))


def level(move, bones, pitch, share=1.0):
    """Takes the average pitch and roll out of a bone and gives it this pitch instead (radians, up is positive).

    The markers never sat exactly alike on the people who were recorded, so many of them seem to look at their feet all the time.
    """
    last = NUMBER[bones[-1][0]]
    yaw = around(heading(move.turns[last]))
    rest = (yaw.inv() * move.turns[last]).mean()
    fix = (rest.inv() * Rotation.from_euler("x", -pitch)).as_rotvec() * share
    for bone, part in bones:
        move.turns[NUMBER[bone]] = move.turns[NUMBER[bone]] * Rotation.from_rotvec(fix * part)


def reach(body, move, bones, target, share=None):
    """Bends a limb of two long bones so that its end comes to `target` (pictures x 3). `bones` names upper, lower and end."""
    heads = body.heads()
    upper, lower, end = (NUMBER[b] for b in bones)
    starts = pose(body, move)
    a, b, c = starts[:, upper], starts[:, lower], starts[:, end]
    if share is not None:
        target = c + (target - c) * share[:, None]
    long1, long2 = np.linalg.norm(heads[lower] - heads[upper]), np.linalg.norm(heads[end] - heads[lower])
    way = target - a
    far = np.linalg.norm(way, axis=1)
    reachable = np.clip(far, abs(long1 - long2) + 1e-3, (long1 + long2) * 0.9995)
    way /= np.maximum(far, 1e-9)[:, None]
    along = (long1 ** 2 - long2 ** 2 + reachable ** 2) / (2 * reachable)
    # the joint stays on the side where it is now
    aside = b - a
    aside -= way * (aside * way).sum(1, keepdims=True)
    aside /= np.maximum(np.linalg.norm(aside, axis=1), 1e-9)[:, None]
    joint = a + way * along[:, None] + aside * np.sqrt(np.maximum(long1 ** 2 - along ** 2, 0))[:, None]
    tip = a + way * reachable[:, None]
    first, second = _each_onto(b - a, joint - a), _each_onto(c - b, tip - joint)
    side = bones[0][-1]
    pairs = ("upperarm01", "upperarm02"), ("lowerarm01", "lowerarm02")
    if bones[0].startswith("upperleg"):
        pairs = ("upperleg01", "upperleg02"), ("lowerleg01", "lowerleg02")
    for names, turn in zip(pairs, (first, second)):
        for name in names:
            move.turns[NUMBER[f"{name}.{side}"]] = turn * move.turns[NUMBER[f"{name}.{side}"]]


def _each_onto(a, b):
    a = a / np.maximum(np.linalg.norm(a, axis=1), 1e-9)[:, None]
    b = b / np.maximum(np.linalg.norm(b, axis=1), 1e-9)[:, None]
    axis = np.cross(a, b)
    size = np.linalg.norm(axis, axis=1)
    angle = np.arctan2(size, (a * b).sum(1))
    return Rotation.from_rotvec(axis / np.maximum(size, 1e-9)[:, None] * angle[:, None])


class Feet:
    """Where the soles are under the ankles, from the shoes a body wears."""

    def __init__(self, body, sole):
        heads = body.heads()
        self.points = {}
        for side in "LR":
            foot, toe = heads[NUMBER[f"foot.{side}"]], heads[NUMBER[f"toe2-1.{side}"]]
            self.points[side] = [("foot", np.array([foot[0], sole, foot[2] - 0.06])), ("foot", np.array([toe[0] - 0.03, sole, toe[2]])),
                                 ("foot", np.array([toe[0] + 0.03, sole, toe[2]])), ("toe2-1", np.array([toe[0], sole, toe[2] + 0.07]))]
        self.up = heads[NUMBER["foot.L"]][1] - sole
        self.heads = heads

    def low(self, move, starts, side):
        """How high the lowest point of a sole is, for every picture."""
        found = []
        for bone, point in self.points[side]:
            b = NUMBER[f"{bone}.{side}"]
            found.append((move.turns[b].apply(point - self.heads[b]) + starts[:, b])[:, 1])
        return np.min(found, 0)


def ground(body, move, feet, plant=True):
    """Puts the soles on the floor. With `plant` a foot that rests stays flat and exactly where it is."""
    starts = pose(body, move)
    low = {side: feet.low(move, starts, side) for side in "LR"}
    window = int(0.35 / move.step)
    move.hips[:, 1] -= smooth(np.minimum(low["L"], low["R"]), window)
    if not plant:
        starts = pose(body, move)
        move.hips[:, 1] -= np.minimum(feet.low(move, starts, "L"), feet.low(move, starts, "R"))
        return
    starts = pose(body, move)
    for side in "LR":
        ankle = NUMBER[f"foot.{side}"]
        place = starts[:, ankle]
        speed = np.linalg.norm(np.gradient(smooth(place[:, ::2], window // 2), move.step, axis=0), axis=1)
        rests = (speed < 0.16) & (feet.low(move, starts, side) < 0.05)
        target, flat = place.copy(), heading(move.turns[ankle], move_front(body, side))
        edges = np.flatnonzero(np.diff(np.concatenate([[0], rests.astype(int), [0]])))
        for a, b in zip(edges[::2], edges[1::2]):
            if (b - a) * move.step < 0.25:
                rests[a:b] = False
                continue
            target[a:b, 0], target[a:b, 2] = np.median(place[a:b, 0]), np.median(place[a:b, 2])
            flat[a:b] = np.angle(np.exp(1j * flat[a:b]).mean())
        target[:, 1] = np.where(rests, feet.up, target[:, 1])
        share = smooth(rests.astype(float), window)
        move.turns[ankle] = between(move.turns[ankle], around(flat), share[:, None])
        toe = NUMBER[f"toe2-1.{side}"]
        move.turns[toe] = between(move.turns[toe], around(flat), share[:, None])
        reach(body, move, (f"upperleg01.{side}", f"lowerleg01.{side}", f"foot.{side}"), target, share)


def move_front(body, side):
    """The direction a foot points to in the standing pose, level."""
    heads = body.heads()
    way = heads[NUMBER[f"toe2-1.{side}"]] - heads[NUMBER[f"foot.{side}"]]
    return np.array([0.0, 0.0, 1.0]) if abs(way[0]) < 0.05 else np.array([way[0], 0, way[2]])


def face_front(move, share=1.0):
    """Turns and moves everything so that the person starts at zero and looks to the front on average."""
    yaw = np.angle(np.exp(1j * heading(move.turns[0])).mean())
    back = Rotation.from_euler("y", -yaw * share)
    move.turns = [back * t for t in move.turns]
    middle = np.array([move.hips[:, 0].mean(), 0, move.hips[:, 2].mean()])
    move.hips = back.apply(move.hips - middle)


def loop(move, fade):
    """Fades the end into the start, so that the move can run forever."""
    n, b = len(move), max(1, int(round(fade / move.step)))
    share = (np.arange(1, b + 1) / (b + 1))
    share = share * share * (3 - 2 * share)
    turns = []
    for t in move.turns:
        mixed = between(t[n - b:n], t[:b], share[:, None])
        turns.append(Rotation.concatenate([t[b:n - b], mixed]))
    hips = np.concatenate([move.hips[b:n - b], move.hips[n - b:n] * (1 - share[:, None]) + move.hips[:b] * share[:, None]])
    return Move(turns, hips, move.step)


def stride(body, move, fade=0.14):
    """Cuts one full step cycle out of a walk and keeps it on the spot. Returns the move and its speed in metres per second."""
    going = move.hips[-1] - move.hips[0]
    yaw = np.arctan2(going[0], going[2])
    back = Rotation.from_euler("y", -yaw)
    move = Move([back * t for t in move.turns], back.apply(move.hips - move.hips[0] * [1, 0, 1]), move.step)
    look = np.concatenate([move.turns[NUMBER[b]].as_matrix().reshape(len(move), -1) for b in
                           ("upperleg01.L", "upperleg01.R", "lowerleg01.L", "lowerleg01.R", "upperarm01.L", "upperarm01.R")], 1)
    b = max(1, int(round(fade / move.step)))
    best = None
    for start in range(0, len(move)):
        for long in range(int(0.85 / move.step), int(1.45 / move.step)):
            if start + long + b > len(move):
                break
            off = np.abs(look[start:start + b] - look[start + long:start + long + b]).mean()
            if best is None or off < best[0]:
                best = off, start, long
    if best is None:
        raise ValueError("no full step in this recording")
    _, start, long = best
    part = move.cut(start, start + long + b)
    speed = (part.hips[long, 2] - part.hips[0, 2]) / (long * move.step)
    when = np.arange(len(part)) * move.step
    part.hips = part.hips - np.stack([np.interp(when, [0, long * move.step], [part.hips[0, 0], part.hips[long, 0]]), 0 * when,
                                      part.hips[0, 2] + speed * when], 1)
    done = loop(part, fade)
    done.hips[:, 0] -= done.hips[:, 0].mean()
    done.hips[:, 2] -= done.hips[:, 2].mean()
    return done, speed
