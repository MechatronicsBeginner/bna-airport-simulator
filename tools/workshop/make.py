"""Makes finished models and their wear maps.

Run: /tmp/venv_bpy/bin/python tools/workshop/make.py REPOSITORY MODEL...
Each MODEL is a file in models/ with a function `build()` that returns one bench.Model or several.
MODEL:PART,PART makes only these of the several. With --wheels it only notes again where the wheels are (a second).
Writes tools/workshop/out/NAME.glb and assets/kit/NAME_wear.png; pack.py then makes assets/kit/NAME.res of the first. The labels' sheet is
written by labels.py.
"""
import importlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "models")]
import bench  # noqa: E402
import numpy as np  # noqa: E402


def main():
    folder = Path(sys.argv[1]) / "assets/kit"
    folder.mkdir(parents=True, exist_ok=True)
    only_wheels = "--wheels" in sys.argv
    for wish in [w for w in sys.argv[2:] if w != "--wheels"]:
        name, _, parts = wish.partition(":")
        bench.fresh()
        began = time.time()
        built = importlib.import_module(name).build()
        for model in built if isinstance(built, list) else [built]:
            if parts and model.name not in parts.split(","):
                continue
            wheels = [{"middle": w[:3], "radius": w[3], "width": w[4]} for w in model.wheels]
            (HERE / "out" / f"{model.name}.wheels.json").write_text(json.dumps({"steers": model.steers, "wheels": wheels}))
            if only_wheels:
                continue
            nodes = model.finish()
            count = sum(len(d["triangles"]) for d in nodes.values())
            around = nodes.pop(bench.AROUND, None)
            bench.write(HERE / "out" / f"{model.name}.glb", {model.name: nodes})
            with tempfile.NamedTemporaryFile(suffix=".npz") as numbers:
                known = nodes | ({bench.AROUND: around} if around else {})
                flat = {f"{n}:{k}": v for n, d in known.items() for k, v in d.items()}
                turning = np.array([[*w["middle"], w["radius"], w["width"]] for w in wheels]).reshape(-1, 5)
                np.savez(numbers, **flat, **{"body:stands": np.array(getattr(model, "stands", True)), "body:wheels": turning})
                numbers.flush()
                subprocess.run([sys.executable, "-I", str(HERE / "wear.py"), numbers.name, str(folder / f"{model.name}_wear.png"), str(model.size)],
                               check=True)
            low = np.min([d["position"].min(0) for d in nodes.values()], 0)
            high = np.max([d["position"].max(0) for d in nodes.values()], 0)
            print(f"{model.name}: {count} triangles, {len(model.parts)} parts, size {np.round(high - low, 2)}, {time.time() - began:.0f} s", flush=True)


main()
