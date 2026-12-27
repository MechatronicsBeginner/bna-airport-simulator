"""Both bus pictures together: the left side of number 03 and the right side of number 09 are mirror pictures of each other.
Unknown: two cameras and the places of all marked points. Known: the bus is 2.69 m wide. y counts from the front seam of the driver's door."""
import numpy as np, json
from scipy.optimize import least_squares
H=1.345
def base(yaw,pitch,roll):
    f=np.array([np.cos(pitch)*np.sin(yaw),np.cos(pitch)*np.cos(yaw),np.sin(pitch)]); r=np.array([np.cos(yaw),-np.sin(yaw),0]); u=np.cross(r,f)
    c,s=np.cos(roll),np.sin(roll); return f,c*r+s*u,c*u-s*r
def proj(v,X):
    f,r,u=base(v[3],v[4],v[5]); d=X-v[:3]; w=d@f; return np.stack([v[7]+v[6]*(d@r)/w,v[8]-v[6]*(d@u)/w],1)
# name: (place in picture A on the left side, place in picture B on the right side, first guess y, z)
side={"front seam foot":((523,1084),(795,1062),0,.27),"front seam white":((513.7,789),(791,801),0,1.1),"pillar foot front":((506,509.5),(794,551),-.06,2.),"pillar foot rear":((536,512),(769,540),-.18,2.),
 "seam2 foot":((790.5,1004),(550,998),-1.13,.27),"seam2 white":((780,729.5),(555,722),-1.13,1.15),"seam2 line":((786,769),(549,752),-1.13,1.04),"seam2 roof":((753.7,309.5),(569,292),-1.13,2.7),
 "handle":((749.5,796),(587,787),-1,.95),"number":((559,819),(757,822),-.2,1.),"gutter rear":((818,474),(512,434),-1.4,2.15),"lamp":((698,345),(622,342),-.85,2.5),
 "seam3 top":((1005.5,353),(268,222),-2.6,2.7),"seam3 foot":((1019.4,669),(258,617),-2.6,1.2),"step top":((1147,675),(60,578),-3.2,1.2),"step foot":((1172,719),(22,625),-3.4,1.05),
 "window rear top":((736,501.5),(592,475),-1.,2.06),"window rear foot":((746,699),(588,692),-1.,1.32)}
# only in picture A
rear={"door1 front top":((1319.4,454.4),-5.2,2.4),"door1 front foot":((1337,857),-5.2,.3),"door1 rear top":((1445.5,464),-6.6,2.4),"door1 rear foot":((1457,826.7),-6.6,.3),
 "door2 front top":((1654.4,486),-9.7,2.4),"door2 front foot":((1666.7,772),-9.7,.3),"door2 rear top":((1717.8,491.7),-11.2,2.4),"door2 rear foot":((1727.8,754.4),-11.2,.3),"end white":((1748,650),-11.6,1.04),"end top":((1737,453),-11.6,2.7),
 "arch front foot":((943,960),-2.,.27),"arch rear foot":((1125,912),-3.3,.27),"arch top":((1065,741),-2.6,1.08),"white at door1":((1331,703),-5.2,1.04),"white at door2":((1662,662),-9.7,1.04),"white behind door1":((1457,685),-6.6,1.04)}
# (near in A, far in A, near in B, far in B), first guess X, y, z
both={"frame top":((333.7,816),(131,790),(950,835),(1352,700),.95,.25,.96),"frame foot":((301,924),(120.5,856),(992,916),(1350,789),.85,.27,.66),"joint top":((303,942.6),None,(986,934),(1356,804),.87,.27,.63),
 "joint foot":((287,1018),None,(1005,987),(1354,867),.9,.27,.42),"fog":((320.5,1057),None,(967,1028),(1366,884),1.03,.2,.33),"lip corner":((396,1094),None,(897,1066),None,1.12,.15,.25)}
middle={"tab":((186,848),(1184,808),.35,.86),"frame tip":((183.7,923),(1182,884),.35,.62)}
hub=((1023,872),(252,835))
ns,nr,nb,nm=len(side),len(rear),len(both),len(middle)
SA,SB=np.array([a[0] for a in side.values()],float),np.array([a[1] for a in side.values()],float); RA=np.array([a[0] for a in rear.values()],float)
def unpack(w):
    a,b=w[:9],w[9:18]; k=18; S=w[k:k+2*ns].reshape(-1,2); k+=2*ns; T=w[k:k+2*nr].reshape(-1,2); k+=2*nr; F=w[k:k+3*nb].reshape(-1,3); k+=3*nb; M=w[k:k+2*nm].reshape(-1,2); k+=2*nm; return a,b,S,T,F,M,w[k:k+2]
def with_x(x,yz): return np.c_[np.full(len(yz),x),yz]
def res(w):
    a,b,S,T,F,M,h=unpack(w); out=[(proj(a,with_x(-H,S))-SA)*0.8,proj(b,with_x(H,S))-SB,(proj(a,with_x(-H,T))-RA)*0.8]
    for (n,q),p in zip(both.items(),F):
        for at,cam,sx,k in ((q[0],a,-1,.8),(q[1],a,1,.8),(q[2],b,1,1),(q[3],b,-1,1)):
            if at: out.append((proj(cam,np.array([[sx*p[0],p[1],p[2]]]))-at)*k)
    for q,p in zip(middle.values(),M): out+=[(proj(a,np.array([[0,*p]]))-q[0])*.8,proj(b,np.array([[0,*p]]))-q[1]]
    out+=[(proj(a,np.array([[-1.22,*h]]))-hub[0])*.8,proj(b,np.array([[1.22,*h]]))-hub[1]]
    # the skirt is straight: its corners have one height; the bus stands on the ground, so heights keep their zero through the doors' 0.27
    feet=[S[0,1],S[4,1],T[1,1]*0+T[10,1],T[11,1]]; out.append(np.array([[(f-0.27)*300 for f in feet[:2]],[(f-0.27)*300 for f in feet[2:]]]))
    out.append(np.array([[ (S[0,0])*1000, (S[4,0]-S[7,0])*300]]))
    return np.concatenate([o.ravel() for o in out])
g=np.concatenate([np.array([a[2:] for a in side.values()]).ravel(),np.array([a[1:] for a in rear.values()]).ravel(),np.array([a[4:] for a in both.values()]).ravel(),np.array([a[2:] for a in middle.values()]).ravel(),[-2.6,.47]])
best=None
for fa,da in ((2000,6.5),(2600,8)):
  for fb,db in ((4000,14),(8000,28)):
    ya,yb=2.47,4.0
    camA=[-H-5.0*da/6.5,-1+5*da/6.5,1.6,ya,0,-.04,fa,980,630]; f0=np.array([np.sin(yb),np.cos(yb)]); at=np.array([0.5,-0.8])-f0*db; camB=[at[0],at[1],2+.35*db,yb,-.33,0,fb,750,560]
    s=least_squares(res,np.r_[camA,camB,g],loss="soft_l1",f_scale=3,x_scale=np.r_[1,1,1,.1,.1,.1,200,200,200,1,1,1,.1,.1,.1,300,200,200,np.full(len(g),.1)],max_nfev=500)
    print(fa,fb,round(s.cost,1))
    if best is None or s.cost<best.cost: best=s
w=best.x; a,b,S,T,F,M,h=unpack(w)
print("A",np.round(a,2).tolist()); print("B",np.round(b,2).tolist())
ea,eb=np.linalg.norm(proj(a,with_x(-H,S))-SA,axis=1),np.linalg.norm(proj(b,with_x(H,S))-SB,axis=1); er=np.linalg.norm(proj(a,with_x(-H,T))-RA,axis=1)
for n,p,i,j in zip(side,S,ea,eb): print(f"  {n:20s} y {p[0]:7.3f} z {p[1]:6.3f}   off {i:.1f} {j:.1f}")
for n,p,i in zip(rear,T,er): print(f"  {n:20s} y {p[0]:7.3f} z {p[1]:6.3f}   off {i:.1f}")
for n,p in zip(both,F): print(f"  {n:20s} x {p[0]:.3f} y {p[1]:7.3f} z {p[2]:6.3f}")
for n,p in zip(middle,M): print(f"  {n:20s} y {p[0]:7.3f} z {p[1]:6.3f}")
print("  hub",np.round(h,3))
json.dump({"A":a.tolist(),"B":b.tolist()},open("/tmp/work/v4/sat/cams.json","w"))
