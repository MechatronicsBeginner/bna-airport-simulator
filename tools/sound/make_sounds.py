#!/usr/bin/env python3
"""Makes every sound of the game from noise and sine waves: assets/sound/*.wav.

Nothing is recorded, so nothing has to be licensed. Loops repeat without a seam, because their waves are put together
from frequencies that fit a whole number of times into the loop. All loops have the same loudness (RMS_LEVEL); how loud
they get in the game stands in data/sounds.tsv. Run: python3 tools/sound/make_sounds.py
"""
import struct
from pathlib import Path

import numpy as np

RATE = 44100
RMS_LEVEL = 0.1  # -20 dB
FOLDER = Path("assets/sound")

# The engine of the 737-800, a CFM56-7B: 24 fan blades, 5,175 turns a minute at 100 percent.
BLADES = 24
FULL_TURNS = 5175 / 60
# Runway grooves are cut 1.5 inches apart, concrete slabs are 25 feet long.
GROOVES = 0.0381
SLABS = 7.62

random = np.random.default_rng(20)


def noise(seconds, shape):
	"""Noise that repeats, with this amplitude at each frequency."""
	count = int(RATE * seconds)
	frequency = np.fft.rfftfreq(count, 1 / RATE)
	waves = (random.normal(size=frequency.size) + 1j * random.normal(size=frequency.size)) * shape(np.maximum(frequency, 0.01))
	waves[0] = 0
	out = np.fft.irfft(waves, count)
	return out / np.sqrt(np.mean(out**2))


def slow(seconds, low, high):
	"""A slow unsteady movement around zero, mostly between -2 and 2."""
	return noise(seconds, lambda f: ((f >= low) & (f <= high)).astype(float))


def hump(f, middle, octaves):
	return np.exp(-0.5 * (np.log2(f / middle) / octaves) ** 2)


def tone(seconds, frequency, wander=1.0, width=8.0, rough=0.5):
	"""A tone as air carries it: part steady with a wandering phase, part spread out by turbulence."""
	count = int(RATE * seconds)
	fitting = round(frequency * seconds) / seconds
	time = np.arange(count) / RATE
	steady = np.sqrt(2) * np.sin(2 * np.pi * fitting * time + wander * slow(seconds, 0.1, 2.5) + random.uniform(0, 6.28))
	spread = noise(seconds, lambda f: 1 / (1 + ((f - fitting) / width) ** 2))
	return (1 - rough) * steady + rough * spread


def whine(seconds=8.0, speed=0.55):
	"""Fan blades passing the stator, for two engines that never turn equally fast, which makes the sound beat."""
	out = np.zeros(int(RATE * seconds))
	for engine, share in ((1.0, 1.0), (1.0021, 0.85)):
		turns = FULL_TURNS * speed * engine
		for order, level in ((1, 1.0), (2, 0.5), (3, 0.22), (4, 0.1)):
			out += share * level * tone(seconds, turns * BLADES * order, 0.8 * order, 5.0 * order, 0.45)
		for side in (-3, -2, -1, 1, 2, 3):
			out += share * 0.1 / abs(side) * tone(seconds, turns * (BLADES + side), 1.0, 6.0, 0.6)
	return out * (1 + 0.12 * slow(seconds, 0.2, 1.5))


def buzz(seconds=8.0, speed=0.9):
	"""At high power the blade tips are faster than sound, and every small difference between blades becomes audible."""
	out = np.zeros(int(RATE * seconds))
	for engine in (1.0, 1.0017):
		turns = FULL_TURNS * speed * engine
		for order in range(2, 46):
			level = hump(turns * order, 900.0, 1.2) * random.lognormal(0.0, 0.6) * (1.6 if order % BLADES == 0 else 1.0)
			out += level * tone(seconds, turns * order, 0.5, 3.0, 0.3)
	return out


def fan_air(seconds=8.0):
	return noise(seconds, lambda f: hump(f, 2300.0, 1.15)) * (1 + 0.1 * slow(seconds, 0.3, 4.0))


def jet(seconds=8.0):
	body = noise(seconds, lambda f: (f / 140) / (1 + (f / 140) ** 2) ** 1.05)
	return body * (1 + 0.2 * slow(seconds, 0.5, 6.0))


def airframe(seconds=8.0):
	body = noise(seconds, lambda f: (f / 300) ** 0.8 / (1 + (f / 480) ** 2) ** 0.8)
	return body * (1 + 0.12 * slow(seconds, 0.4, 5.0))


def reverse(seconds=8.0):
	low = noise(seconds, lambda f: (f / 170) / (1 + (f / 170) ** 2) ** 0.95)
	high = noise(seconds, lambda f: hump(f, 1100.0, 1.3))
	torn = (1 + 0.3 * slow(seconds, 3.0, 28.0)) * (1 + 0.15 * slow(seconds, 0.4, 2.0))
	return (low + 0.55 * high) * torn


def rolling(seconds=6.096, speed=50.0):
	"""Tyres on grooved concrete at 50 m/s. The loop holds a whole number of slabs."""
	count = int(RATE * seconds)
	body = noise(seconds, lambda f: (f / 60) / (1 + (f / 75) ** 2) ** 1.1)
	time = np.arange(count) / RATE
	since_joint = (time * speed / SLABS) % 1.0 * SLABS / speed
	knock = np.exp(-since_joint / 0.018) * noise(seconds, lambda f: hump(f, 120.0, 0.9))
	hum = tone(seconds, speed / GROOVES, 2.0, 22.0, 0.75) + 0.3 * tone(seconds, 2 * speed / GROOVES, 2.0, 40.0, 0.8)
	return body + 0.9 * knock + 0.16 * hum + 0.12 * noise(seconds, lambda f: hump(f, 1500.0, 1.2))


def skid(seconds=2.0):
	out = 0.45 * noise(seconds, lambda f: hump(f, 1900.0, 1.0))
	for frequency, level in ((870, 0.7), (1240, 1.0), (1730, 0.7), (2480, 0.45), (3300, 0.2)):
		out += level * tone(seconds, frequency, 2.0, 45.0, 0.7)
	return out * (1 + 0.35 * slow(seconds, 30.0, 90.0))


def breeze(seconds=14.0):
	body = noise(seconds, lambda f: (f / 60) / (1 + (f / 60) ** 2) / (1 + (f / 420) ** 2) ** 0.6)
	return body * np.clip(1 + 0.22 * slow(seconds, 0.07, 0.6), 0.3, None)


def slipstream(seconds=8.0):
	body = noise(seconds, lambda f: (f / 180) / (1 + (f / 300) ** 2) ** 0.85)
	return body * (1 + 0.18 * slow(seconds, 1.0, 9.0))


def bell(seconds=3.0, strikes=39):
	"""The bell under the cab of a jet bridge: a little hammer that an electromagnet drives against a steel gong of 6 inches."""
	count = int(RATE * seconds)
	time = np.arange(count) / RATE
	out = np.zeros(count)
	# a gong's overtones do not fit together like those of a string, and the high ones die away first
	partials = [(round(f * seconds) / seconds, level, fade) for f, level, fade in (
		(1130, 1.0, 0.42), (1137, 0.6, 0.40), (2610, 0.75, 0.28), (4480, 0.5, 0.16), (6700, 0.3, 0.09), (9200, 0.16, 0.05))]
	for strike in range(strikes):
		begin = (strike + random.uniform(-0.05, 0.05)) / strikes * seconds
		since = (time - begin) % seconds
		force = random.uniform(0.75, 1.0)
		for frequency, level, fade in partials:
			out += force * level * np.sin(2 * np.pi * frequency * since) * np.exp(-since / fade)
		# the hammer's own knock
		out += 0.5 * force * np.exp(-since / 0.0012) * np.sin(2 * np.pi * 3300 * since)
	return out


def thump(seconds=0.9):
	"""The legs and the airframe take the load. Played once."""
	time = np.arange(int(RATE * seconds)) / RATE
	out = np.sin(2 * np.pi * 47 * time) * np.exp(-time / 0.11) + 0.5 * np.sin(2 * np.pi * 83 * time + 0.7) * np.exp(-time / 0.07)
	out += 0.35 * noise(seconds, lambda f: hump(f, 160.0, 1.0)) * np.exp(-time / 0.09)
	out += 0.10 * noise(seconds, lambda f: hump(f, 900.0, 0.9)) * np.exp(-time / 0.05)
	return out * np.minimum(time / 0.004, 1.0) * np.clip((seconds - time) / 0.1, 0, 1)


def write(name, sound, loops=True):
	"""A 16-bit WAV file. The `smpl` part tells Godot where the loop begins and ends."""
	level = RMS_LEVEL / np.sqrt(np.mean(sound**2)) if loops else 0.7 / np.max(np.abs(sound))
	samples = np.clip(sound * level, -0.99, 0.99)
	data = (samples * 32767).astype("<i2").tobytes()
	parts = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16)
	if loops:
		parts += b"smpl" + struct.pack("<I15I", 60, 0, 0, 1000000000 // RATE, 60, 0, 0, 0, 1, 0, 0, 0, 0, sound.size - 1, 0, 0)
	parts += b"data" + struct.pack("<I", len(data)) + data
	FOLDER.mkdir(parents=True, exist_ok=True)
	(FOLDER / f"{name}.wav").write_bytes(b"RIFF" + struct.pack("<I", 4 + len(parts)) + b"WAVE" + parts)
	print(f"{name}: {sound.size / RATE:.2f} s, highest {np.max(np.abs(samples)):.2f}")


def main():
	for make in (whine, buzz, fan_air, jet, airframe, reverse, rolling, skid, breeze, slipstream):
		write(make.__name__, make())
	write("thump", thump(), loops=False)
	# last, because the noise of the others would change if it took its random numbers before them
	write("bell", bell())


if __name__ == "__main__":
	main()
