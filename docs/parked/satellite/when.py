"""Where every bus is at a second after the start: s, y at the satellite, or the stop."""
import json, sys, csv
import numpy as np
R="/home/user/wt/living/"
about=json.load(open(R+"assets/vehicles/rounds.json")); b=about["rounds"]["bus"]; tick=about["tick"]
way=np.array(b["places"]).reshape(-1,3); come=np.array(b["come"]); T=float(b["time"]); L=b["long"]
rows=[l.rstrip("\n").split("\t") for l in open(R+"assets/vehicles/movers.tsv") if l[0]!="#"]; head=[h.split(" [")[0] for h in rows[0]]
starts=[float(dict(zip(head,r))["start"]) for r in rows[1:] if dict(zip(head,r))["units"]=="cobus"]
print("halts",[(h["what"],round(h["from"],1),round(h["to"],1)) for h in b["halts"]],"starts",starts)
C=np.array([479.60,267.40]);A=np.array([0.72765,-0.68595]);O=np.array([-0.68595,-0.72765])
def at(now):
    out=[]
    for s in starts:
        c=(now-s)%T; m=np.interp(c,np.arange(len(come)+1)*tick,np.r_[come,come[0]+L])%L
        k=int(m/L*len(way))%len(way); p=way[k]; d=p[:2]-C; stop=[h["what"] for h in b["halts"] if h["from"]<c<h["to"]]
        out.append((round(float(d@A),1),round(float(d@O),1),round(float(p[2]),2),stop[0] if stop else "", round(c)))
    return out
if __name__=="__main__":
    for now in map(float,sys.argv[1:]): print(now,at(now))
