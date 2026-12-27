"""Lines on the road beside bus 09, and the machines on the hall's roof."""
import numpy as np, json
exec(open("/tmp/work/v4/sat/station4.py").read().split("for SP in")[0])
for SP in (60,400):
    v=np.array(json.load(open(f"/tmp/work/v4/sat/cam_b5_{SP}.json"))["B2"])
    print("middle held to",SP,{n:[np.round(on(v,2,0,*q)[:2],2).tolist() for q in p] for n,p in {"line by the bus":[(600,968),(830,1035),(1160,1105)],"double line, near":[(150,1118),(470,1200)],"double line, far":[(150,1098),(470,1180)]}.items()})
