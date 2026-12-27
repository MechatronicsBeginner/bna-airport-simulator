import numpy as np, json
def base(yaw,pitch,roll):
    f=np.array([np.cos(pitch)*np.sin(yaw),np.cos(pitch)*np.cos(yaw),np.sin(pitch)]); r=np.array([np.cos(yaw),-np.sin(yaw),0]); u=np.cross(r,f)
    c,s=np.cos(roll),np.sin(roll); return f,c*r+s*u,c*u-s*r
def proj(v,X):
    X=np.atleast_2d(np.array(X,float)); f,r,u=base(v[3],v[4],v[5]); d=X-v[:3]; w=d@f; return np.stack([v[7]+v[6]*(d@r)/w,v[8]-v[6]*(d@u)/w],1)
def on(v,axis,val,px,py):
    f,r,u=base(v[3],v[4],v[5]); d=f+(px-v[7])/v[6]*r-(py-v[8])/v[6]*u; t=(val-v[axis])/d[axis]; return v[:3]+t*d
C={k:np.array(v) for k,v in json.load(open("/tmp/work/v4/sat/cams.json")).items()}
# the bus's own numbers: y of the front seam, and the small stretch that makes its length 11.99 m
SEAM,K=5.525,1.01
def own(p): return np.round([p[0],SEAM+p[1]*K,p[2]],2).tolist()
def back(y): return (y-SEAM)/K
if __name__=="__main__":
    a,b=C["A"],C["B"]
    print("rear wheel at y -2.455: hub, foot, rear edge",np.round(proj(a,[(-1.2,back(-2.455),.47),(-1.3,back(-2.455),0),(-1.3,back(-2.455-.47),.25)]),0).tolist(),"seen: rear edge about (1597,803), dark tyre 1560..1600, 790..830")
    print("front wheel: rim ellipse",[own(on(a,0,-1.25,*q)) for q in ((976,872),(1069,872),(1023,802),(1023,945))],"tyre foot",own(on(a,0,-1.25,1005,995)))
    print("arch", [own(on(a,0,-1.345,*q)) for q in ((943,960),(1125,912),(1065,741),(960,830),(1105,800))])
