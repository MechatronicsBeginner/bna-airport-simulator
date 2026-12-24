"""The fine surface patterns that all finished models share, as pictures that repeat without a seam.

Run: python patterns.py REPOSITORY writes assets/kit/detail.png (one square per material below each other, half a metre wide: red and green
slope, blue roughness, alpha shade) and assets/kit/grime.png (two metres wide: red patches, green chips, blue streaks, alpha scratches).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

SIDE = 512
METRE = SIDE / 0.5
rng = np.random.default_rng(41)


def noise(size, power, low=1, high=None, stretch=(1.0, 1.0)):
    """Random clouds from 0 to 1 whose waves run from `low` to `high` a picture."""
    fy = np.fft.fftfreq(size)[:, None] * size * stretch[0]
    fx = np.fft.rfftfreq(size)[None, :] * size * stretch[1]
    f = np.hypot(fy, fx)
    keep = (f >= low) & (f <= (high or size))
    wave = np.where(keep, np.maximum(f, 1e-6) ** -power, 0)
    made = np.fft.irfft2(np.fft.rfft2(rng.standard_normal((size, size))) * wave, (size, size))
    ranks = np.argsort(np.argsort(made, axis=None)).reshape(made.shape)
    return ranks / (size * size - 1)


def soft(picture, radius):
    return ndimage.gaussian_filter(picture, radius, mode="wrap")


def tile(height, rough, shade, strength=1.0):
    """`height` in millimetres."""
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / 2 / (1000 / METRE) * strength
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / 2 / (1000 / METRE) * strength
    # the picture's rows run down while the pattern's second axis runs up
    normal = np.stack([-dx, dy, np.ones_like(dx)], 2)
    normal /= np.linalg.norm(normal, axis=2)[:, :, None]
    return np.stack([normal[:, :, 0] * 0.5 + 0.5, normal[:, :, 1] * 0.5 + 0.5, np.clip(rough, 0, 1), np.clip(shade, 0, 1)], 2)


def scratches(size, count, length, dark=1.0):
    big = Image.new("L", (size * 2, size * 2), 0)
    pen = ImageDraw.Draw(big)
    for _ in range(count):
        x, y = rng.random(2) * size + size / 2
        turn, far = rng.random() * np.pi, rng.exponential(length)
        bend = rng.normal(0, far * 0.05, 2)
        a, b = (x - np.cos(turn) * far, y - np.sin(turn) * far), (x + np.cos(turn) * far, y + np.sin(turn) * far)
        pen.line([a, (x + bend[0], y + bend[1]), b], fill=int(255 * dark * rng.uniform(0.3, 1)), width=1)
    p = np.asarray(big, float) / 255
    out = np.zeros((size, size))
    for i in range(2):
        for k in range(2):
            out = np.maximum(out, np.roll(p[i * size:(i + 1) * size, k * size:(k + 1) * size], 0))
    return out


def paint():
    return tile(soft(noise(SIDE, 0.6, 20, 160), 1.0) * 0.05, 0.5 + 0.10 * (noise(SIDE, 1.2, 2, 60) - 0.5), np.full((SIDE, SIDE), 1.0))


def steel():
    marks = scratches(SIDE, 700, 40)
    cloud = noise(SIDE, 1.4, 2)
    return tile(soft(-marks, 0.6) * 0.06 + soft(noise(SIDE, 1.0, 6), 1.0) * 0.08, 0.5 + 0.35 * (cloud - 0.5) - marks * 0.2, 0.72 + 0.28 * cloud)


def zinc():
    # the crystals of hot-dip galvanising: cells a centimetre or two wide, each shining its own way
    count = 900
    spots = rng.random((count, 2)) * SIDE
    all_spots = np.concatenate([spots + (i * SIDE, k * SIDE) for i in (-1, 0, 1) for k in (-1, 0, 1)])
    from scipy.spatial import cKDTree
    gy, gx = np.mgrid[0:SIDE, 0:SIDE]
    warp = np.stack([soft(rng.standard_normal((SIDE, SIDE)), 5) * 60, soft(rng.standard_normal((SIDE, SIDE)), 5) * 60], 2)
    _, cell = cKDTree(all_spots).query(np.stack([gy, gx], 2) + warp)
    own = rng.random(count)[cell % count]
    return tile(noise(SIDE, 1.2, 8) * 0.03, 0.42 + 0.22 * own, 0.80 + 0.20 * own)


def rubber():
    grain = noise(SIDE, 0.4, 40)
    return tile(soft(grain, 0.7) * 0.10, 0.80 + 0.2 * (noise(SIDE, 1.2, 2) - 0.5), 0.80 + 0.20 * noise(SIDE, 1.3, 2))


def vinyl():
    ridges = np.abs(noise(SIDE, 0.8, 24, 90) - 0.5) * 2
    return tile(-np.exp(-(ridges / 0.10) ** 2) * 0.16, 0.45 + 0.25 * (noise(SIDE, 1.2, 2, 40) - 0.5), 1.0 - 0.12 * np.exp(-(ridges / 0.10) ** 2))


def tread():
    """Raised lens shapes, each turned a quarter against its neighbours."""
    pitch = SIDE / 16
    gy, gx = np.mgrid[0:SIDE, 0:SIDE].astype(float)
    height = np.zeros((SIDE, SIDE))
    for i in range(17):
        for k in range(17):
            cy, cx = i * pitch, k * pitch
            turn = np.pi / 4 if (i + k) % 2 else -np.pi / 4
            for oy in (-SIDE, 0, SIDE):
                for ox in (-SIDE, 0, SIDE):
                    y, x = gy - cy - oy, gx - cx - ox
                    if abs(oy) + abs(ox) and not (np.abs(y).min() < 20 and np.abs(x).min() < 20):
                        continue
                    a, b = x * np.cos(turn) + y * np.sin(turn), -x * np.sin(turn) + y * np.cos(turn)
                    height = np.maximum(height, np.clip(1 - (a / 13.5) ** 2 - (np.abs(b) / 4.6) ** 1.6, 0, 1) ** 0.6)
    return tile(soft(height, 0.8) * 1.3, 0.50 - 0.22 * height + 0.2 * (noise(SIDE, 1.3, 2) - 0.5), 0.62 + 0.38 * height)


def cloth():
    gy, gx = np.mgrid[0:SIDE, 0:SIDE]
    step = SIDE / 128
    weave = np.where((np.floor(gx / step) + np.floor(gy / step)) % 2 == 0, np.abs(np.sin(gx / step * np.pi)), np.abs(np.sin(gy / step * np.pi)))
    folds = noise(SIDE, 1.8, 1, 8)
    return tile(soft(weave, 0.5) * 0.12 + folds * 1.2, 0.75 + 0.1 * (noise(SIDE, 1, 3) - 0.5), 0.86 + 0.14 * weave)


def concrete():
    pores = soft((noise(SIDE, 0.2, 30) > 0.985).astype(float), 0.8)
    cloud = noise(SIDE, 1.3, 1)
    return tile(noise(SIDE, 0.9, 10) * 0.35 - pores * 1.2, 0.85 + 0.1 * (cloud - 0.5), np.clip(0.80 + 0.2 * cloud - pores * 0.5, 0, 1))


LAYERS = [paint, steel, zinc, rubber, vinyl, tread, cloth, concrete]


def grime(size=1024):
    patches = 0.65 * noise(size, 1.6, 1, 200) + 0.35 * noise(size, 1.0, 10)
    chips = np.maximum(noise(size, 1.1, 8, 300), noise(size, 0.9, 40) * 0.96)
    streaks = 0.6 * noise(size, 1.2, 3, 400, (14.0, 1.0)) + 0.4 * noise(size, 0.8, 20, 500, (30.0, 1.0))
    marks = soft(scratches(size, 900, 60), 0.5)
    even = lambda p: np.argsort(np.argsort(p, axis=None)).reshape(p.shape) / (p.size - 1)  # noqa: E731
    return np.stack([even(patches), even(chips), even(streaks), np.clip(marks * 1.4, 0, 1)], 2)


def main():
    folder = Path(sys.argv[1]) / "assets/kit"
    folder.mkdir(parents=True, exist_ok=True)
    save = lambda p, name: Image.fromarray((np.clip(p, 0, 1) * 255 + 0.5).astype(np.uint8)).save(folder / name)  # noqa: E731
    save(np.concatenate([layer() for layer in LAYERS]), "detail.png")
    save(grime(), "grime.png")


main()
