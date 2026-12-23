#!/usr/bin/env python3
"""Draws assets/effects/puff_noise.png: soft cloud patterns that repeat without a seam, for smoke and spray.

Red and green hold two patterns that have nothing to do with each other. Run: python3 tools/look/make_puffs.py
"""
import numpy as np
from PIL import Image

SIZE = 256
# how fast fine detail gets weaker: 2 is billowy, 1 is grainy
FALL = 1.9


def pattern(random: np.random.Generator) -> np.ndarray:
	steps = np.fft.fftfreq(SIZE) * SIZE
	distance = np.hypot(*np.meshgrid(steps, steps))
	distance[0, 0] = 1.0
	waves = distance ** -FALL * np.exp(2j * np.pi * random.random((SIZE, SIZE)))
	waves[distance < 2.0] = 0.0
	field = np.fft.ifft2(waves).real
	low, high = np.percentile(field, [1, 99])
	return np.clip((field - low) / (high - low), 0.0, 1.0)


def main() -> None:
	random = np.random.default_rng(737)
	picture = np.zeros((SIZE, SIZE, 3), np.uint8)
	for channel in (0, 1):
		picture[..., channel] = np.round(pattern(random) * 255.0)
	Image.fromarray(picture).save("assets/effects/puff_noise.png")


if __name__ == "__main__":
	main()
