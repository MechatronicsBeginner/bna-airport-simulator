"""Camera of picture 3: the bus's points may move a few centimetres, the building is level and upright within a degree."""
import numpy as np, json
from scipy.optimize import least_squares
exec(open("/tmp/work/v4/sat/cam_b4.py").read().split("def frame(t")[0].split("nu,nl=")[0])
nu,nl,n=len(ups),len(levels),len(P)
UP=[np.array([R(p) for p in v]) for v in ups.values()]; LV=[np.array([R(p) for p in v]) for v in levels.values()]
names=list(ups)
def split(w): return w[:9],w[9:9+2*n].reshape(-1,2),w[9+2*n:9+2*n+nu],w[9+2*n+nu:9+2*n+nu+nl],w[-4:]
def frame(t,y,z): return np.stack([t[0]+t[1]*y+t[3]*z, y-t[2]*z, z+t[2]*y],1)
def off(e0,e1,pts):
    d=(e1-e0)/np.linalg.norm(e1-e0); return ((pts-e0)@np.array([-d[1],d[0]]))/1.8
def res(w,PP,SP):
    v,d,u,l,t=split(w); out=[(proj(v,P+np.c_[np.zeros(n),d])-Q).ravel()/1.8/1.0,(d/np.array([0.03,0.03])).ravel()]
    e=proj(v,frame(t,np.repeat(u,2),np.tile([0.,3.],nu))).reshape(-1,2,2); out+= [off(a[0],a[1],p) for a,p in zip(e,UP)]
    e=proj(v,frame(t,np.tile([-10.,8.],nl),np.repeat(l,2))).reshape(-1,2,2); out+=[off(a[0],a[1],p) for a,p in zip(e,LV)]
    U=dict(zip(names,u)); a,b_,c,g=same[0]; out.append(np.array([((U[b_]-U[a])-(U[g]-U[c]))/0.03]))
    out.append(np.array([(v[7]-PP[0])/SP,(v[8]-PP[1])/SP,(t[0]+4.6)/0.5,t[1]/0.015,t[2]/0.012,t[3]/0.004,(l[5]-0.3)/0.2]))
    return np.concatenate(out)
def bus(q,pp): return (proj(np.r_[q,pp],P)-Q).ravel()/1.8
old=np.array(json.load(open("/tmp/work/v4/sat/cams.json"))["B"]); q=old[:7].copy(); q[1]=SEAM+q[1]*K
MID=np.array([459.,302.])
for k in np.linspace(0,1,9):
    pp=old[7:]+k*(MID-old[7:]); q=least_squares(bus,q,args=(pp,),x_scale=np.r_[1,1,1,.1,.1,.1,300],loss="soft_l1",max_nfev=100).x
for SP in (60,400):
    s=least_squares(res,np.r_[q,MID,np.zeros(2*n),[4.4,4.9,7.5,-4.3,-2.2,-.2,.3,-9.4],[2.5,1.75,1.0,2.6,1.2,.3],[-4.6,0,0,0]],args=(MID,SP),x_scale=np.r_[1,1,1,.1,.1,.1,300,100,100,np.full(2*n,.02),np.full(nu+nl,.1),.1,.01,.01,.01],loss="soft_l1",max_nfev=60)
    v,d,u,l,t=split(s.x)
    print("== middle held to",SP,"cost",round(s.cost,1),"camera",np.round(v,3).tolist()); print("wall x, yaw, slope, lean",np.round(t,4).tolist())
    print("bus points off",np.round(np.linalg.norm(proj(v,P+np.c_[np.zeros(n),d])-Q,axis=1)/1.8,1).tolist()); print("moved cm",np.round(d*100,0).astype(int).tolist())
    print({a:round(float(y),2) for a,y in zip(ups,u)}); print({a:round(float(z),2) for a,z in zip(levels,l)})
    json.dump({"B2":v.tolist(),"wall":t.tolist()},open(f"/tmp/work/v4/sat/cam_b5_{SP}.json","w"))
