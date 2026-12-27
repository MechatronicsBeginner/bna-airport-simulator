"""Draws what years of use leave on concrete: a tile of spots, cracks, repairs and scuffs for all aprons, and the tracks and oil of a stand.

Run: python build_wear.py REPOSITORY
Writes to assets/ground: apron_wear.png (grey 128 = clean, darker = dirt, lighter = repairs; 4 slabs across and 5 along) and
stand_wear_0..2.png, bridge_wear.png (brown, with how much of it covers the ground in alpha). world/terrain shows them.
Places on a stand count from the wall and from the aircraft's middle line; those of the wheels are a 737's.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

OUT = Path(sys.argv[1]) / "assets/ground"
TILE, SIZE = 30.48, 2048  # metres and points of the apron's tile
SLAB_ACROSS, SLAB_ALONG = TILE / 4, TILE / 5
STAND = (-22.0, 22.0, 2.0, 54.0)  # left, right, near the wall, away from it
BRIDGE = (-5.0, 5.0, -3.0, 11.0)
POINTS = 1024
NOSE_WHEEL, MAIN_WHEELS, ENGINES, DRAIN, TAIL = 14.0, 29.8, 27.5, 33.0, 47.0
DIRT = (30, 26, 22)


def clouds(shape, size, rng, wrap=True):
    """Soft random blotches of about `size` points, mean 0 and spread 1."""
    field = gaussian_filter(rng.normal(size=shape), size, mode="wrap" if wrap else "reflect")
    return (field - field.mean()) / field.std()


def spots(shape, places, wrap):
    """Uneven round spots: column, row, radius in points and darkness each. Darker ones cover lighter ones."""
    out = np.zeros(shape, np.float32)
    rng = np.random.default_rng(5)
    for x, y, r, dark in places:
        n = int(np.ceil(r * 1.6)) + 2
        c, w = int(x), int(y)
        yy, xx = np.mgrid[-n:n + 1, -n:n + 1]
        turn = np.arctan2(yy, xx)
        edge = r * (1 + 0.16 * np.sin(2 * turn + rng.uniform(0, 6)) + 0.06 * np.sin(3 * turn + rng.uniform(0, 6)) + 0.05 * np.sin(7 * turn + rng.uniform(0, 6)))
        disc = dark * np.clip((edge - np.hypot(xx, yy)) / max(0.5 * r, 0.9) + 0.5, 0, 1)
        rows, columns = np.arange(w - n, w + n + 1), np.arange(c - n, c + n + 1)
        if wrap:
            rows, columns = rows % shape[0], columns % shape[1]
            inside = np.ix_(rows, columns)
        else:
            keep_r, keep_c = (rows >= 0) & (rows < shape[0]), (columns >= 0) & (columns < shape[1])
            rows, columns, disc = rows[keep_r], columns[keep_c], disc[np.ix_(keep_r, keep_c)]
            inside = np.ix_(rows, columns)
        out[inside] = np.maximum(out[inside], disc)
    return out


def apron():
    rng = np.random.default_rng(21)
    k = SIZE / TILE
    shape = (SIZE, SIZE)
    x, y = np.meshgrid((np.arange(SIZE) + 0.5) / k, (np.arange(SIZE) + 0.5) / k)
    tone = 1 + 0.035 * clouds(shape, 60, rng) + 0.025 * clouds(shape, 14, rng) + 0.02 * clouds(shape, 3, rng)
    # water and tyres carry dirt into the joints, whose edge is ragged
    away = np.minimum(np.minimum(x % SLAB_ACROSS, -x % SLAB_ACROSS), np.minimum(y % SLAB_ALONG, -y % SLAB_ALONG))
    ragged = away + 0.10 * clouds(shape, 8, rng) + 0.05 * clouds(shape, 2, rng)
    tone *= 1 - 0.10 * np.exp(-np.clip(ragged, 0, None) / 0.35) - 0.06 * np.exp(-np.clip(ragged, 0, None) / 0.07)
    # the edges of slabs break out here and there
    broken = np.clip(clouds(shape, 5, rng) - 1.9, 0, 1) * (away < 0.10)
    tone *= 1 - 0.55 * np.clip(broken * 3, 0, 1)
    # drops of oil and fuel, chewing gum, and a few big old stains
    drops = [(rng.uniform(0, SIZE), rng.uniform(0, SIZE), k * 10 ** rng.uniform(-1.9, -1.0), rng.uniform(0.08, 0.38)) for _ in range(520)]
    for _ in range(9):
        cx, cy = rng.uniform(0, SIZE, 2)
        drops += [(cx + rng.normal(0, 0.35 * k), cy + rng.normal(0, 0.35 * k), k * 10 ** rng.uniform(-1.8, -0.8), rng.uniform(0.15, 0.45)) for _ in range(26)]
    tone *= 1 - spots(shape, drops, True)
    stain = np.clip(clouds(shape, 26, rng) * 0.8 + clouds(shape, 7, rng) * 0.35 - 1.35, 0, 1)
    tone *= 1 - 0.26 * np.clip(stain * 1.6, 0, 1)
    # scuffs of turning tyres, and hairline cracks from joint to joint, drawn finer than the picture and wrapped around its edges
    fine = Image.new("L", (SIZE * 2, SIZE * 2), 0)
    pen = ImageDraw.Draw(fine)
    scuffs = Image.new("L", (SIZE, SIZE), 0)
    brush = ImageDraw.Draw(scuffs)

    def wrapped(draw, line, scale, fill, width):
        for dx in (-SIZE, 0, SIZE):
            for dy in (-SIZE, 0, SIZE):
                draw.line([((a + dx) * scale, (b + dy) * scale) for a, b in line], fill=fill, width=width, joint="curve")

    for _ in range(9):
        column, row = rng.integers(0, 4), rng.integers(0, 5)
        start = np.array([(column + rng.uniform(0.1, 0.9)) * SLAB_ACROSS, row * SLAB_ALONG])
        turn, line = rng.uniform(60, 120), [start * k]
        while start[1] < (row + 1) * SLAB_ALONG:
            turn += rng.normal(0, 14)
            turn = np.clip(turn, 40, 140)
            start = start + 0.16 * np.array([np.cos(np.radians(turn)), np.sin(np.radians(turn))])
            line.append(start * k)
        wrapped(pen, line, 2, 150, 1 if rng.random() < 0.6 else 2)
    for _ in range(22):
        centre, radius = rng.uniform(0, SIZE, 2), rng.uniform(3, 26) * k
        begin, long = rng.uniform(0, 360), rng.uniform(1.5, 7) * k / radius
        track = rng.choice([1.25, 1.9]) * k
        dark = int(rng.uniform(16, 60))
        for r in (radius, radius + track):
            line = [centre + r * np.array([np.cos(t), np.sin(t)]) for t in begin + np.linspace(0, long, 24)]
            wrapped(brush, line, 1, dark, int(rng.uniform(0.14, 0.26) * k))
    cracks = np.asarray(fine.resize((SIZE, SIZE), Image.BOX), np.float32) / 255
    rubber = gaussian_filter(np.asarray(scuffs, np.float32) / 255, 1.2, mode="wrap") * np.clip(0.8 + 0.35 * clouds(shape, 22, rng) + 0.22 * clouds(shape, 1.5, rng), 0, 1.6)
    tone *= (1 - 0.8 * cracks) * (1 - rubber)
    # repairs: a cut rectangle at a joint, filled with other concrete
    patches = Image.new("F", (SIZE, SIZE), 1.0)
    rims = Image.new("F", (SIZE, SIZE), 0.0)
    for _ in range(7):
        cx, cy = rng.integers(0, 4) * SLAB_ACROSS, rng.integers(0, 5) * SLAB_ALONG
        wide, long = rng.uniform(0.35, 1.5), rng.uniform(0.35, 1.8)
        x0 = cx + (0.03 if rng.random() < 0.5 else -0.03 - wide)
        y0 = cy + rng.uniform(0.03, SLAB_ALONG - long)
        box = [x0 % TILE * k, y0 % TILE * k, x0 % TILE * k + wide * k, y0 % TILE * k + long * k]
        if box[2] < SIZE and box[3] < SIZE:
            ImageDraw.Draw(patches).rectangle(box, fill=float(rng.choice([1.16, 1.10, 0.86])))
            ImageDraw.Draw(rims).rectangle(box, outline=1.0, width=2)
    fill = np.asarray(patches)
    tone = np.where(fill == 1.0, tone, fill * (1 + 0.03 * clouds(shape, 6, rng) - 0.05 * clouds(shape, 1.2, rng)))
    tone *= 1 - 0.45 * gaussian_filter(np.asarray(rims), 0.7)
    tone /= tone.mean()
    Image.fromarray(np.clip(np.round(tone * 128), 0, 255).astype(np.uint8)).save(OUT / "apron_wear.png")
    print("apron_wear.png", f"darkest {tone.min():.2f}, lightest {tone.max():.2f}, spread {tone.std():.3f}")


class Stand:
    """Collects layers of dirt; each covers a share of what is still clean."""

    def __init__(self, seed, area):
        self.rng = np.random.default_rng(seed)
        left, right, near, far = area
        self.area = area
        self.side, self.back = np.meshgrid(left + (np.arange(POINTS) + 0.5) / POINTS * (right - left), near + (np.arange(POINTS) + 0.5) / POINTS * (far - near))
        self.clean = np.ones((POINTS, POINTS))
        shape = self.clean.shape
        self.rough = np.clip(0.80 + 0.20 * clouds(shape, 1.1, self.rng, False) + 0.24 * clouds(shape, 7, self.rng, False), 0.05, 1.8)
        self.wide = np.clip(0.8 + 0.4 * clouds(shape, 30, self.rng, False), 0.1, 1.8)
        self.along = [np.clip(0.55 + 0.6 * gaussian_filter(self.rng.normal(size=shape), (26, 1.0)) * 11, 0, 1.6) for _ in range(3)]

    def lay(self, cover):
        self.clean *= 1 - np.clip(cover, 0, 0.92)

    def tyre(self, away, wide, dark, where=1.0, straight=False):
        """`away` is the distance to the middle of a track `wide` metres broad. Rubber smears along those that run straight away from the wall."""
        grain = self.along[self.rng.integers(3)] if straight else self.wide
        self.lay(dark * np.clip((wide / 2 - np.abs(away)) / 0.06 + 0.5, 0, 1) * grain * self.rough * where)

    def arc(self, dark, track, wide):
        """A pair of tracks along part of a circle."""
        rng = self.rng
        radius = rng.uniform(6, 22)
        centre = np.array([rng.uniform(*self.area[:2]), rng.uniform(*self.area[2:])]) + radius * np.array([rng.choice([-1, 1]), rng.uniform(-0.4, 0.4)])
        away, turn = np.hypot(self.side - centre[0], self.back - centre[1]), np.arctan2(self.back - centre[1], self.side - centre[0])
        middle, half = rng.uniform(-np.pi, np.pi), rng.uniform(2, 8) / radius
        off = np.abs((turn - middle + np.pi) % (2 * np.pi) - np.pi)
        where = np.clip((half - off) * radius / 1.5, 0, 1)
        for r in (radius, radius + track):
            self.tyre(away - r, wide, dark, where)

    def drips(self, side, back, spread_side, spread_back, count, small=0.02, large=0.13):
        left, right, near, far = self.area
        kx, ky = POINTS / (right - left), POINTS / (far - near)
        rng = self.rng
        places = [((side + rng.normal(0, spread_side) - left) * kx, (back + rng.normal(0, spread_back) - near) * ky,
                   kx * small * (large / small) ** rng.random(), rng.uniform(0.15, 0.6)) for _ in range(count)]
        self.lay(spots(self.clean.shape, places, False))

    def blotch(self, side, back, half_side, half_back, dark):
        self.lay(dark * np.exp(-((self.side - side) / half_side) ** 2 - ((self.back - back) / half_back) ** 2) * self.rough * self.wide)

    def save(self, name, colour=DIRT):
        left, right, near, far = self.area
        rim = np.minimum(np.minimum(self.side - left, right - self.side), np.minimum(self.back - near, far - self.back))
        cover = (1 - self.clean) * np.clip(rim / 2.5, 0, 1)
        out = np.empty((POINTS, POINTS, 4), np.uint8)
        out[..., :3], out[..., 3] = colour, np.round(cover * 255)
        Image.fromarray(out).save(OUT / name)
        print(name, f"mean cover {cover.mean():.3f}, most {cover.max():.2f}")


def stand(number):
    s = Stand(100 + number, STAND)
    rng, side, back = s.rng, s.side, s.back
    rolls = lambda from_: np.clip((back - from_) / 1.2, 0, 1)  # noqa: E731
    s.lay(0.10 * np.exp(-(side / 6.0) ** 2) * np.clip((back - 8) / 9, 0, 1) * s.wide)
    # every arrival rolls a little beside the last one; most are 737s, some are wider or narrower
    for gear, twin, wide, times, dark in ((2.86, 0.43, 0.36, 9, 0.085), (3.80, 0.46, 0.40, 4, 0.05), (2.60, 0.35, 0.30, 3, 0.05), (0.0, 0.19, 0.20, 9, 0.10)):
        for _ in range(times):
            shift, swing, wave = rng.normal(0, 0.16), rng.normal(0, 0.25), rng.uniform(30, 70)
            line = shift + swing * np.sin((back - NOSE_WHEEL) / wave * 2 * np.pi)
            stop = (NOSE_WHEEL if gear == 0 else MAIN_WHEELS) + rng.normal(0, 0.35)
            for middle in {-gear, gear}:
                for wheel in (-twin, twin):
                    s.tyre(side - middle - wheel - line, wide, dark, rolls(stop), True)
    s.blotch(0, NOSE_WHEEL + 0.6, 0.7, 1.6, 0.30)
    for x in (-2.86, 2.86):
        s.blotch(x, MAIN_WHEELS + 0.3, 0.95, 1.5, 0.30)
        s.drips(x, MAIN_WHEELS, 0.5, 0.8, 26)
    for x in (-5.0, 5.0):
        s.blotch(x, ENGINES, 1.0, 3.0, 0.17)
        s.drips(x, ENGINES + 1.0, 0.45, 1.9, 40)
    s.blotch(0.2, DRAIN, 0.5, 2.6, 0.22)
    s.drips(0.2, DRAIN, 0.35, 2.0, 26)
    s.blotch(0.0, TAIL, 0.8, 1.3, 0.22)
    s.drips(0.0, TAIL, 0.4, 0.7, 14)
    # tugs turn in front of the nose, loaders drive up to the holds, trains of carts pass on both sides
    for _ in range(9):
        s.arc(0.10, 1.9, 0.34)
    for _ in range(14):
        s.arc(0.07, 1.15, 0.20)
    for hold in (9.68 + 10.17, 9.68 + 26.67):
        for _ in range(7):
            shift = rng.normal(0, 0.35)
            for wheel in (-0.78, 0.78):
                s.tyre(back - hold - wheel - shift, 0.24, 0.08, np.clip((side - rng.uniform(2.6, 4.4)) / 0.8, 0, 1) * np.clip((17 - side) / 6, 0, 1))
        s.blotch(4.6, hold, 1.4, 1.1, 0.14)
    for lane, times in ((12.5, 12), (15.0, 5), (-13.0, 6)):
        for _ in range(times):
            line = rng.normal(0, 0.5) + rng.normal(0, 0.5) * np.sin(back / rng.uniform(18, 40) * 2 * np.pi)
            for wheel in (-0.62, 0.62):
                s.tyre(side - lane - wheel - line, 0.17, 0.06, 1.0, True)
    s.drips(0, 28, 11, 14, 420, 0.015, 0.09)
    s.save(f"stand_wear_{number}.png")


def bridge():
    """Under the driven wheels of a jet bridge, seen the way they roll to the aircraft: they come round a bend, then straight up to where they
    stop, at `back` 0, and are steered there on the spot before they leave."""
    s = Stand(200, BRIDGE)
    rng = s.rng
    for _ in range(18):
        bends, straight = rng.choice([-1, 1], p=[0.3, 0.7]) * rng.uniform(0.010, 0.030), rng.uniform(1.0, 2.5)
        line = rng.normal(0, 0.22) + rng.normal(0, 0.02) * s.back + bends * np.clip(s.back - straight, 0, None) ** 2
        where = np.clip((s.back - rng.normal(0, 0.25)) / 0.3, 0, 1)
        for wheel in (-0.83, 0.83):
            s.tyre(s.side - line - wheel, 0.38, 0.11, where)
    for _ in range(12):
        centre = rng.normal(0, 0.25, 2)
        away = np.hypot(s.side - centre[0], s.back - centre[1]) - 0.83
        middle = rng.choice([0.0, np.pi]) + rng.normal(0, 0.35)
        off = np.abs((np.arctan2(s.back - centre[1], s.side - centre[0]) - middle + np.pi) % (2 * np.pi) - np.pi)
        s.tyre(away, 0.38, 0.22, np.clip((rng.uniform(0.3, 1.0) - off) * 3, 0, 1))
    s.blotch(0, 0.3, 1.9, 1.6, 0.16)
    s.drips(0, 0, 0.9, 0.8, 90, 0.01, 0.10)
    s.save("bridge_wear.png")


if __name__ == "__main__":
    apron()
    for number in range(3):
        stand(number)
    bridge()
