"""Takes the sun out of a photographed sky, because a lamp replaces it in the game, and measures how strong it was.

Run: python prep_sky.py SKY.hdr OUT.hdr      (Radiance files as Poly Haven offers them, which are CC0)
It prints the numbers for data/skies.tsv: where the sun stood, and its light, in the units of the photo.
"""
import sys

import numpy as np

SUN = 3.0  # degrees around the brightest point that count as the sun and its glare
RING = 4.0  # the sky just outside of it, which replaces the glare
GLOW = 3.0  # the bright patch that stays is at most this many times brighter than the ring


def read(path):
    """A run-length coded Radiance picture as linear light, rows from the zenith down."""
    data = open(path, "rb").read()
    start = data.index(b"\n\n") + 2
    end = data.index(b"\n", start)
    size = data[start:end].split()
    height, width = int(size[1]), int(size[3])
    body = memoryview(data)[end + 1:]
    raw = np.zeros((height, width, 4), np.uint8)
    at = 0
    for y in range(height):
        at += 4
        for channel in range(4):
            x = 0
            while x < width:
                count = body[at]
                at += 1
                if count > 128:
                    raw[y, x:x + count - 128, channel] = body[at]
                    at += 1
                    x += count - 128
                else:
                    raw[y, x:x + count, channel] = np.frombuffer(body[at:at + count], np.uint8)
                    at += count
                    x += count
    return raw[..., :3] * np.ldexp(1.0, raw[..., 3].astype(int) - 136).astype(np.float32)[..., None]


def write(path, light):
    """Without run-length coding, which Godot reads as well."""
    height, width = light.shape[:2]
    top = light.max(-1)
    power = np.ceil(np.log2(np.maximum(top, 1e-9))).astype(int)
    raw = np.zeros((height, width, 4), np.uint8)
    raw[..., :3] = np.clip(np.ldexp(light, (8 - power)[..., None]), 0, 255)
    raw[..., 3] = np.where(top > 1e-9, power + 128, 0)
    with open(path, "wb") as file:
        file.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n" % (height, width) + raw.tobytes())


def main(source, target):
    light = read(source)
    height, width = light.shape[:2]
    down = (np.arange(height) + 0.5) / height * np.pi  # angle from the zenith
    around = (np.arange(width) + 0.5) / width * 2 * np.pi
    brightness = light @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    row, column = np.unravel_index(brightness.argmax(), brightness.shape)
    # angle between every pixel and the sun
    across = np.sin(down[row]) * np.sin(down)[:, None] * np.cos(around - around[column])
    angle = np.degrees(np.arccos(np.clip(across + np.cos(down[row]) * np.cos(down)[:, None], -1, 1)))
    ring = np.median(light[(angle > SUN) & (angle < RING)], axis=0)
    solid = (np.pi / height * 2 * np.pi / width * np.sin(down))[:, None, None]  # steradians a pixel
    inside = angle < SUN
    sun = (np.maximum(light - ring, 0) * solid)[inside].sum(0)
    light = np.where(inside[..., None], np.minimum(light, ring * GLOW), light)
    horizon = light[(np.abs(90 - np.degrees(down)) < 3) & (down < np.pi / 2)].mean((0, 1))
    write(target, light)
    numbers = [np.degrees(around[column]), 90 - np.degrees(down[row]), *sun, *horizon]
    print("sun_column sun_height sun_red sun_green sun_blue haze_red haze_green haze_blue")
    print("\t".join(["%.2f" % n for n in numbers[:2]] + ["%.3f" % n for n in numbers[2:]]))


if __name__ == "__main__":
    main(*sys.argv[1:3])
