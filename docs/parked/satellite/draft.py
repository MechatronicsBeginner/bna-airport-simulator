"""Builds a workshop model without its wear map, to look at its shape. draft.py FILE PART..."""
import importlib, sys, time
sys.path[:0]=["/home/user/wt/living/tools/workshop","/home/user/wt/living/tools/workshop/models"]
import bench, numpy as np
from pathlib import Path
t=time.time(); bench.fresh(); built=importlib.import_module(sys.argv[1]).build()
for m in built if isinstance(built,list) else [built]:
    if len(sys.argv)>2 and m.name not in sys.argv[2:]: continue
    nodes=m.finish(); nodes.pop(bench.AROUND,None)
    bench.write(Path("/tmp/work/v4/sat")/f"{m.name}.glb",{m.name:nodes})
    low=np.min([d["position"].min(0) for d in nodes.values()],0); high=np.max([d["position"].max(0) for d in nodes.values()],0)
    print(m.name, sum(len(d["triangles"]) for d in nodes.values()), "triangles", np.round(low,3), np.round(high,3), round(time.time()-t,1),"s", {k:len(d["triangles"]) for k,d in nodes.items()})
