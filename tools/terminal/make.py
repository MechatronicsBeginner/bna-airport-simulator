"""Builds the terminal, its curbs, the hotel and the garages, with the light that reaches every corner.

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
import wave_roof
from big import write

NEIGHBOURS = 700.0  # metres around the middle of the terminal within which other buildings matter


def main():
    repository, quick = sys.argv[1], "quick" in sys.argv[2:]
    started = time.time()
    models = wave_roof.models() + halls.models() + front.models() + concourse_d.models() + concourse_a.models() + pike_mouth.models() + pike_rocks.models() + plaza.models()
    for model in models:
        for part in model.parts:
            part.refine()
    print("triangles", {model.name: sum(len(p.faces) for p in model.parts) for model in models}, round(time.time() - started, 1), "s", flush=True)
    if not quick:
        around = light.read(f"{repository}/assets/buildings/buildings.glb")
        middle = around.mean(1)
        around = around[np.hypot(middle[:, 0] - 850, middle[:, 1] - 800) < NEIGHBOURS]
        field = light.ground(repository, 850 - NEIGHBOURS, 800 - NEIGHBOURS, 850 + NEIGHBOURS, 800 + NEIGHBOURS)
        points, scene = light.spread(models, np.concatenate([around, field]), np.r_[np.full(len(around), 0.25), np.full(len(field), 0.20)])
        print("light at", points, "corners in a scene of", scene, "triangles", round(time.time() - started, 1), "s", flush=True)
    print("written", write(f"{repository}/assets/buildings/terminal.glb", models), "triangles", round(time.time() - started, 1), "s")


if __name__ == "__main__":
    main()
