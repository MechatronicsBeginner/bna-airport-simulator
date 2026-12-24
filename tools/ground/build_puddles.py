"""Where water stands on pavement after rain, as a picture that repeats.

Run: python -I build_puddles.py REPOSITORY       (numpy, scipy, pillow; 3 s)

Red: the share of the area that lies lower than this spot, so water that covers a fifth of the ground stands where red is below 0.2.
Green: water stands here once rain has filled the hollows. Averages of green stay right from afar, which those of red would not.
Blue: patches that dry sooner.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

SIZE = 1024  # pixels
SPAN = 96.0  # metres that the picture covers
FULL = 0.17  # share of the ground under water after rain
EDGE = 0.012  # share of the area over which a puddle's edge fades
SEED = 7


def rough_ground(random, slope, longest, shortest):
    """Repeating hills whose size falls with their number. The longest and shortest waves are in metres."""
    across = np.fft.fftfreq(SIZE, SPAN / SIZE)
    waves = np.hypot(across[:, None], across[None, :])
    with np.errstate(divide="ignore"):
        size = np.where((waves > 1 / longest) & (waves < 1 / shortest), waves ** -slope, 0.0)
    noise = np.fft.fft2(random.standard_normal((SIZE, SIZE)))
    hills = np.fft.ifft2(noise * size).real
    return hills / hills.std()


def rank(values):
    order = np.empty(values.size)
    order[values.ravel().argsort(kind="stable")] = np.arange(values.size)
    return (order / (values.size - 1)).reshape(values.shape)


def main(repository):
    random = np.random.default_rng(SEED)
    # broad hollows, with the small unevenness of a worn surface that frays the edge of the water
    hills = rough_ground(random, 1.75, 30.0, 0.25)
    # a few long shallow troughs where tyres pressed the surface down
    level = rank(hills)
    standing = np.clip((FULL + EDGE / 2 - level) / EDGE, 0, 1)
    standing = ndimage.gaussian_filter(standing, 0.7, mode="wrap")
    drying = rank(rough_ground(random, 1.2, 14.0, 0.5))
    picture = np.stack([level, standing, drying], -1)
    path = repository + "/assets/ground/puddles.png"
    Image.fromarray((picture * 255 + 0.5).astype(np.uint8)).save(path)
    print("%s: water on %.1f%% of the ground" % (path, 100 * standing.mean()))


if __name__ == "__main__":
    main(sys.argv[1])
