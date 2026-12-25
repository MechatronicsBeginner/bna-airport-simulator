"""Builds the terminal, its curbs, the hotel, the garages and the satellite, with the light that reaches every corner.

Run: /tmp/venv_bpy/bin/python tools/terminal/make.py REPOSITORY [quick]
Writes assets/buildings/terminal.glb. Run it after tools/ground/build_buildings.py, whose buildings keep light away from these.
`quick` leaves the light out.
"""
import sys
import time

import concourse_a
import concourse_d
import front
import halls
import light
import numpy as np
import pike_mouth
import pike_rocks
import plaza
import satellite
import wave_roof
from big import write

# middles of the terminal and of the satellite, and the metres around each within which other buildings matter
NEIGHBOURS = (((850.0, 800.0), 700.0), ((570.0, 182.0), 350.0))


def main():
    repository, quick = sys.argv[1], "quick" in sys.argv[2:]
    started = time.time()
    parts = (wave_roof, halls, front, concourse_d, concourse_a, pike_mouth, pike_rocks, plaza, satellite)
    models = [model for part in parts for model in part.models()]
    for model in models:
        for part in model.parts:
            part.refine()
    print("triangles", {model.name: sum(len(p.faces) for p in model.parts) for model in models}, round(time.time() - started, 1), "s", flush=True)
    if not quick:
        around = light.read(f"{repository}/assets/buildings/buildings.glb")
        middle = around.mean(1)
        around = around[np.any([np.hypot(*(middle[:, :2] - spot).T) < reach for spot, reach in NEIGHBOURS], axis=0)]
        least, most = (pick([np.array(spot) + sign * reach for spot, reach in NEIGHBOURS], axis=0) for pick, sign in ((np.min, -1), (np.max, 1)))
        field = light.ground(repository, *least, *most)
        points, scene = light.spread(models, np.concatenate([around, field]), np.r_[np.full(len(around), 0.25), np.full(len(field), 0.20)])
        print("light at", points, "corners in a scene of", scene, "triangles", round(time.time() - started, 1), "s", flush=True)
    print("written", write(f"{repository}/assets/buildings/terminal.glb", models), "triangles", round(time.time() - started, 1), "s")


if __name__ == "__main__":
    main()
