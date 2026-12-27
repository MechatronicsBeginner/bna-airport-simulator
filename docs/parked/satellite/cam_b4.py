"""Camera of picture 3 again, with the building's own straight lines: upright edges, level rails, equal bays."""
import numpy as np, json, sys
from scipy.optimize import least_squares
src=open("/tmp/work/v4/sat/bundle.py").read().split("g=np.concatenate")[0]
exec(src)
old=np.array(json.load(open("/tmp/work/v4/sat/cams.json"))["B"])
SEAM,K=5.525,1.01
# solve the bus's points once with the old cameras to have them in metres
A0=np.array(json.load(open("/tmp/work/v4/sat/cams.json"))["A"])
def tri(pa,pb):
    def f(q): return np.r_[(proj(A0,np.array([[-H,*q]]))-pa)[0]*.8,(proj(old,np.array([[H,*q]]))-pb)[0]]
    return least_squares(f,[-1.,1.]).x
P=[(H,*tri(*v[:2])) for v in side.values()]; Q=[v[1] for v in side.values()]
P=np.array(P); Q=np.array(Q,float)
R0=lambda p:((p[0]-945)*1.8,(p[1]-520)*1.8)
P=np.c_[P[:,0],SEAM+P[:,1]*K,P[:,2]]
more=[((1.345,-3.82,1.05),(236,692)),((1.345,-3.82,.27),(237.5,816)),((1.345,-.20,1.05),(615.5,787)),((1.345,-.20,.27),(616,912)),((1.345,1.20,1.05),(790,831)),((1.345,1.20,.27),(790,958)),((1.34,-.20,2.25),(620,581)),((1.34,1.20,2.25),(791,621)),((1.345,-3.82,2.25),(235.5,488))]
P=np.r_[P,np.array([m[0] for m in more])]; Q=np.r_[Q,np.array([R0(m[1]) for m in more])]
R=lambda p:np.array([(p[0]-945)*1.8,(p[1]-520)*1.8])
# upright edges on the wall: (name, [(px,py)...])
ups={"pillar3 left":[(1822,500),(1821.5,600),(1822,890)],"jamb right":[(1899,480),(1897,600),(1891,890)],"mullion right":[(2243,560),(2240,700),(2231.5,880)],
 "jamb left bay":[(804,255),(804,370)],"mullion left bay":[(1020.5,300),(1019.5,420)],"end left bay":[(1249,345),(1249,440)],"door2 left":[(1307,350),(1306,480)],"door1 left":[(297,125),(296.5,205)]}
# level lines on the wall, lines of one name have one height
levels={"rail1":[(806,317),(1020,365),(1240,412),(1900,548),(2060,583),(2200,611)],"rail2":[(1897,664),(2060,704),(2240,746)],"rail3":[(1897,786),(2060,829),(2235,872)],
 "panel edge":[(300,205),(512,251),(742,301),(1310,428),(1560,478),(1822,533)],"door rail":[(1700,717),(1808,740)],"glass foot":[(1893,893),(2250,985)]}
same=[("door1 left","jamb left bay","door2 left","jamb right")]   # door bay with its pillar: equal widths
nu,nl=len(ups),len(levels)
def unpack2(w): return w[:9],np.zeros((len(P),2)),w[9:9+nu],w[9+nu:9+nu+nl],w[-4:]
def frame(t,y,z):
    """a place on the wall (y along, z up, in the building's own level frame) in the bus's axes; t = wall x, yaw, slope along, lean"""
    y=np.asarray(y,float); z=np.asarray(z,float)
    return np.stack([t[0]+t[1]*y+t[3]*z, y-t[2]*z, z+t[2]*y],1)
def res2(w,full=False):
    v,d,u,l,t=unpack2(w); out=[(proj(v,P+np.c_[np.zeros(len(P)),d])-Q).ravel()/2.0,(d/0.02).ravel()]
    for (n,pts),y in zip(ups.items(),u):
        # distance of the seen points from the drawn edge
        e=proj(v,frame(t,[y,y],[0.0,3.0])); dirn=(e[1]-e[0])/np.linalg.norm(e[1]-e[0]); nrm=np.array([-dirn[1],dirn[0]])
        out.append(np.array([(R(p)-e[0])@nrm for p in pts])/1.8)
    for (n,pts),z in zip(levels.items(),l):
        e=proj(v,frame(t,[-10.,8.],[z,z])); dirn=(e[1]-e[0])/np.linalg.norm(e[1]-e[0]); nrm=np.array([-dirn[1],dirn[0]])
        out.append(np.array([(R(p)-e[0])@nrm for p in pts])/1.8)
    names=list(ups); U={n:y for n,y in zip(names,u)}
    for a,b_,c,e in same: out.append(np.array([((U[b_]-U[a])-(U[e]-U[c]))/0.02]))
    out.append(np.array([(v[7]-459)/270,(v[8]-302)/270,t[1]/0.012,t[2]/0.012,t[3]/0.006]))
    return np.concatenate(out)

# the bus alone first: the middle of the photo wanders step by step from the old place to the middle of the picture
def bus(q,pp): return (proj(np.r_[q,pp],P)-Q).ravel()/1.8
q=old[:7].copy(); q[1]=SEAM+q[1]*K; trail=[]
for k in np.linspace(0,1,9):
    pp=old[7:]+k*(np.array([459,302])-old[7:])
    r=least_squares(bus,q,args=(pp,),x_scale=np.r_[1,1,1,.1,.1,.1,300],loss="soft_l1",max_nfev=200); q=r.x; trail.append((round(float(k),2),round(float(np.sqrt(np.mean(bus(q,pp)**2))),2)))
print("bus alone, middle moving:",trail); print("then camera",np.round(q,3).tolist())
best=None
for w0 in (-4.2,-4.6,-5.2):
    s=least_squares(res2,np.r_[q,459,302,[4.4,4.9,7.5,-4.3,-2.2,-.2,.3,-9.4],[2.5,1.75,1.0,2.6,1.2,.3],[w0,0,0,0]],x_scale=np.r_[1,1,1,.1,.1,.1,300,100,100,np.full(nu+nl,.1),.1,.01,.01,.01],loss="soft_l1",max_nfev=200)
    print(w0,round(s.cost,1),np.round(s.x[:9],3).tolist(),np.round(s.x[-4:],4).tolist())
    if best is None or s.cost<best.cost: best=s
v,d,u,l,t=unpack2(best.x)
print("bus points off (px of the picture)",np.round(np.linalg.norm(proj(v,P+np.c_[np.zeros(len(P)),d])-Q,axis=1)/1.8,1).tolist(),"moved",np.round(np.abs(d).max(),3))
print({n:round(float(y),2) for n,y in zip(ups,u)}); print({n:round(float(z),2) for n,z in zip(levels,l)})
json.dump({"B2":v.tolist(),"wall":t.tolist()},open("/tmp/work/v4/sat/cam_b4.json","w"))

for n,p,e in zip(list(side)+['more']*len(more),P,np.linalg.norm(proj(v,P)-Q,axis=1)/1.8): print("   ",n,np.round(p,2).tolist(),round(float(e),1),end=";")
print()
for (n,pts),y in zip(ups.items(),u):
    e=proj(v,frame(t,[y,y],[0.0,3.0])); dirn=(e[1]-e[0])/np.linalg.norm(e[1]-e[0]); nrm=np.array([-dirn[1],dirn[0]]); print("  ",n,[round(float((R(p)-e[0])@nrm/1.8),1) for p in pts],end=";")
for (n,pts),z in zip(levels.items(),l):
    e=proj(v,frame(t,[-10.,8.],[z,z])); dirn=(e[1]-e[0])/np.linalg.norm(e[1]-e[0]); nrm=np.array([-dirn[1],dirn[0]]); print("  ",n,[round(float((R(p)-e[0])@nrm/1.8),1) for p in pts],end=";")
print()
