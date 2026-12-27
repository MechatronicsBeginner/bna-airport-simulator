"""Builds only the satellite, without light, into a scratch file, and draws it with Blender's quick renderer."""
import sys, time
sys.path.insert(0, "/home/user/wt/living/tools/terminal")
import numpy as np
t=time.time()
import satellite
from big import write
ms = satellite.models()
for m in ms:
    for p in m.parts: p.refine()
n = sum(len(p.faces) for m in ms for p in m.parts)
print("triangles", n, round(time.time()-t,1))
kinds = {}
for m in ms:
    for p in m.parts:
        k=(p.material,p.kind); kinds[k]=kinds.get(k,0)+len(p.faces)
print(sorted(kinds.items(), key=lambda x:-x[1])[:14])
print("written", write("/tmp/work/v4/sat/satellite.glb", ms), round(time.time()-t,1))
