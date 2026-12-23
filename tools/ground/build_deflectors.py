"""Builds BNA's three jet blast deflectors: ribbed steel, curved upward, on frames.

Lines and cross-sections were measured in the laser scan of 2022. That they are galvanised steel is an assumption.

Run after build_height.py: python build_deflectors.py GROUND_FOLDER REPOSITORY
Writes assets/ground/deflectors.glb.
"""
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/hangar")
import meshes  # noqa: E402
from build_tunnel import fence  # noqa: E402
from masonry import CONCRETE, RIBBED, STEEL, Frame, Survey, block  # noqa: E402

PANEL = 3.05  # metres, one steel panel, with a frame behind each joint
LOW = [(3.5, 0.4), (2.5, 1.2), (1.5, 2.4), (0.5, 4.1), (-0.2, 4.2)]
HIGH = [(3.5, 0.4), (2.5, 1.2), (1.5, 2.4), (0.5, 4.1), (-0.5, 6.2), (-1.5, 7.8), (-2.5, 8.9), (-3.5, 9.9), (-4.4, 10.4)]
PAD = [(1.0, 0.1), (0.75, 0.7), (0.4, 1.5), (0.0, 2.3), (-0.45, 3.1), (-1.0, 3.9)]
SOUTH = [(2.0, 0.3), (1.2, 0.9), (0.8, 1.5), (0.2, 2.2), (-0.2, 3.6), (-0.8, 4.2)]
# the line (east, north), whether the runway lies on its left or right, and which cross-section (metres towards the runway,
# metres above the ground) holds from which distance along the line on
DEFLECTORS = {
    "runway_13_above_i40": dict(line=[(-1657, 1910), (-1599, 1971)], side=1, sections=[(0.0, LOW), (27.0, HIGH), (62.0, LOW)]),
    "pad_h6_at_20l": dict(line=[(1423, 857), (1427, 877), (1433, 905), (1441, 935), (1451, 958), (1464, 1000), (1474, 1030), (1483, 1052), (1493, 1063),
                                (1504, 1073), (1520, 1103), (1540, 1136)], side=1, sections=[(0.0, PAD)], fence=5.5),
    "runway_31_beside_donelson": dict(line=[(954, -533), (988, -497), (988, -479)], side=-1, sections=[(0.0, SOUTH)]),
}


def beam(part, a, b, thick):
    """A steel member between two points (east, north, up)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    along = (b - a) / np.linalg.norm(b - a)
    side = np.cross(along, [0.0, 0.0, 1.0])
    side = side / np.linalg.norm(side) if np.linalg.norm(side) > 1e-3 else np.array([1.0, 0.0, 0.0])
    up = np.cross(side, along)
    ring = [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
    for (p, q), (r, s) in zip(ring[:-1], ring[1:]):
        corners = np.array([[end + (side * x + up * y) * thick / 2 for x, y in ((p, q), (r, s))] for end in (a, b)])
        middle = side * (p + r) / 2 + up * (q + s) / 2
        grid = np.stack([-corners[..., 1], corners[..., 2], -corners[..., 0]], -1)
        seen = np.array([-middle[1], middle[2], -middle[0]])
        part.grid("concrete", grid, uv=np.broadcast_to([1.0, STEEL], (2, 2, 2)), flip=np.cross(grid[1, 0] - grid[0, 0], grid[0, 1] - grid[0, 0]) @ seen < 0)


def build(name, about, survey):
    line = np.array(about["line"], float)
    middle = line.mean(0)
    part = meshes.Part(name, (-middle[1], 0, -middle[0]))
    run = 0.0
    for a, b in zip(line[:-1], line[1:]):
        length = np.hypot(*(b - a))
        along = (b - a) / length
        # to the right of the line, or to the left: towards the runway
        towards = np.array([along[1], -along[0]]) * about["side"]
        frame = Frame(a, along, towards)
        ends = np.linspace(0, length, max(1, int(round(length / PANEL))) + 1)
        ground = survey.at(frame.place(ends, np.array(0.0)))
        for s0, s1, z0, z1 in zip(ends[:-1], ends[1:], ground[:-1], ground[1:]):
            section = np.array([shape for start, shape in about["sections"] if start <= run + (s0 + s1) / 2][-1], float)
            across, up = section[:, 0], section[:, 1]
            s = np.array([[s0 + 0.02], [s1 - 0.02]])
            flat = frame.CORNER + s[..., None] * along + across[None, :, None] * towards
            height = np.array([[z0], [z1]]) + up[None]
            grid = np.stack([-flat[..., 1], height, -flat[..., 0]], -1)
            seen = np.array([-towards[1], 0.4, -towards[0]])
            face = np.cross(grid[1, 0] - grid[0, 0], grid[0, 1] - grid[0, 0]) @ seen < 0
            # both sides of the sheet are seen
            for flip, back in ((face, 0.0), (not face, 0.05)):
                # the ribs are counted along the line
                along_line = np.broadcast_to(run + s, grid.shape[:2])
                part.grid("concrete", grid - seen * [1, 0, 1] * back, uv=np.stack([along_line, np.full(grid.shape[:2], RIBBED)], -1), flip=flip)
            block(part, frame, s0, s1, across[0] - 0.5, across[0] + 0.5, lambda q, t: z0 + (z1 - z0) * (q - s0) / (s1 - s0) - 0.5,
                  lambda q, t: z0 + (z1 - z0) * (q - s0) / (s1 - s0) + 0.12, CONCRETE, 1.0)
            place = lambda d, h: np.r_[frame.place(np.array(s0), np.array(d)), z0 + h]  # noqa: E731
            foot = across[-1] - 0.42 * up[-1]
            half = len(section) // 2
            for p, q in ((place(across[-1] - 0.06, up[-1]), place(foot, 0.0)), (place(across[half] - 0.06, up[half]), place(foot, 0.0)),
                         (place(across[0], 0.15), place(foot, 0.1)), (place(across[half] - 0.06, up[half]), place(across[-1] - 0.06, up[-1]))):
                beam(part, p, q, 0.16 if up[-1] < 5 else 0.24)
        run += length
    if "fence" in about:
        # parallel to the deflector on the side away from the runway
        ahead = np.gradient(line, axis=0)
        ahead /= np.linalg.norm(ahead, axis=1)[:, None]
        away = line - np.c_[ahead[:, 1], -ahead[:, 0]] * about["side"] * about["fence"]
        fence(part, away, survey.at(away), 2.5)
    return part


def main():
    ground, repository = sys.argv[1], sys.argv[2]
    survey = Survey(ground)
    parts = [build(name, about, survey) for name, about in DEFLECTORS.items()]
    print(meshes.write_glb(f"{repository}/assets/ground/deflectors.glb", parts, {}), "triangles")


if __name__ == "__main__":
    main()
