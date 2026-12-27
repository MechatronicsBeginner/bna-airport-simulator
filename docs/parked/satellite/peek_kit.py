"""Quick look at a workshop model with ray casting. peek_kit.py OUT.png WIDTHxHEIGHT "x,y,z,x,y,z,LENS;..." FILE [version]
Eyes in the model's axes: x right, y forward, z up. Pink: back faces."""
import json, struct, sys
import numpy as np
from PIL import Image
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
KT={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}
out,size,eyes,path=sys.argv[1:5]; version=int(sys.argv[5]) if len(sys.argv)>5 else 1
W,H=map(int,size.split("x"))
data=open(path,"rb").read(); n0=struct.unpack("<I",data[12:16])[0]
doc,blob=json.loads(data[20:20+n0]),data[28+n0:]
def arr(i):
    a=doc["accessors"][i];v=doc["bufferViews"][a["bufferView"]]
    w={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[a["type"]]
    x=np.frombuffer(blob,KT[a["componentType"]],a["count"]*w,v.get("byteOffset",0)+a.get("byteOffset",0)).reshape(-1,w)
    return x,a
sets={}
for node in doc["nodes"]:
    if "mesh" not in node: continue
    for part in doc["meshes"][node["mesh"]]["primitives"]:
        at=part["attributes"]
        P,_=arr(at["POSITION"]); F=arr(part["indices"])[0].reshape(-1,3).astype(int)
        T=np.stack([P[:,0],-P[:,2],P[:,1]],1)[F]
        C,a=arr(at["COLOR_0"]); C=C.astype(float)/{5121:255,5123:65535,5126:1}[a["componentType"]]
        uv={k:arr(v)[0] for k,v in at.items() if k.startswith("TEXCOORD")}
        name=doc["materials"][part["material"]]["name"]
        sets.setdefault(name,[]).append((T,C[F],{k:v[F] for k,v in uv.items()}))
print({k:sum(len(t[0]) for t in v) for k,v in sets.items()})
sheet=np.asarray(Image.open("/home/user/wt/living/assets/kit/labels.png").convert("RGBA")).astype(float)/255
def make(names):
    parts=[p for n in names for p in sets.get(n,[])]
    if not parts: return None
    T=np.concatenate([p[0] for p in parts]).astype(np.float32); s=rtcore_scene.EmbreeScene(); TriangleMesh(s,T)
    return s,T,np.concatenate([p[1] for p in parts]),parts
solid=make([k for k in sets if k not in("glass","label")]); glass=make(["glass"]); label=make(["label"])
S=np.array([-0.55,0.45,0.70]); S/=np.linalg.norm(S)
def normal(T): N=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
Ns,Ng=normal(solid[1]),normal(glass[1]) if glass else None
def shade(o,d):
    hit=solid[0].run(o,d); far=solid[0].run(o,d,query="DISTANCE"); ok=hit>=0
    n=Ns[np.maximum(hit,0)]; back=(n*d).sum(1)>0; n2=np.where(back[:,None],-n,n); P=o+d*far[:,None]
    lit=solid[0].run((P+n2*0.004).astype(np.float32),np.tile(S,(len(P),1)).astype(np.float32))<0
    base=solid[2][np.maximum(hit,0)].mean(1)[:,:3]
    if label:
        lh=label[0].run(o,d); lf=label[0].run(o,d,query="DISTANCE"); near=(lh>=0)&(lf<far+1e-4)
        i=np.nonzero(near)[0]
        if len(i):
            T=label[1][lh[i]]; Q=o[i]+d[i]*lf[i,None]
            v0,v1,v2=T[:,1]-T[:,0],T[:,2]-T[:,0],Q-T[:,0]
            d00,d01,d11,d20,d21=(v0*v0).sum(1),(v0*v1).sum(1),(v1*v1).sum(1),(v2*v0).sum(1),(v2*v1).sum(1)
            den=d00*d11-d01*d01; b=(d11*d20-d01*d21)/den; c=(d00*d21-d01*d20)/den; a=1-b-c
            uv=np.concatenate([p[2]["TEXCOORD_1"] for p in label[3]])[lh[i]]
            col=label[2][lh[i]].mean(1); count=np.maximum(np.floor(col[:,0]*255+0.01),1); step=np.floor(col[:,1]*255+0.01)
            q=(uv*np.stack([a,b,c],1)[...,None]).sum(1); q[:,1]+=np.where(count>1,step*(version%count)/2048,0)
            tex=sheet[np.clip((q[:,1]*2048).astype(int),0,2047),np.clip((q[:,0]*2048).astype(int),0,2047)]
            base=base.copy(); base[i]=(base[i]*(1-tex[:,3:])+(tex[:,:3]**2.2)*tex[:,3:]); back=back.copy(); back[i[tex[:,3]>0.5]]=False
    lam=np.maximum(n2@S,0)*lit
    col=base*(1.05*lam+0.42+0.14*n2[:,2])[:,None]
    col=np.where(back[:,None],col*0.4+np.array([0.5,0.05,0.4])*0.6,col)
    g=np.where(d[:,2]<0,-(o[:,2])/np.minimum(d[:,2],-1e-6),1e9)
    sky=np.where((d[:,2]<0)[:,None],np.array([0.22,0.22,0.21]),np.array([0.30,0.45,0.70])*(1-0.4*np.clip(d[:,2:3],0,1)))
    return np.where((ok&(far<g))[:,None],col,sky),np.where(ok,far,1e9)
CAMS=json.load(open("/tmp/work/v4/sat/cams.json")); SIZES={"A":(1946,1290),"B":(1500,1123)}
for number,eye in enumerate(eyes.split(";")):
  if eye in CAMS:
    v=CAMS[eye]; yaw,pitch,roll=v[3:6]; w,h0=SIZES[eye]
    f=np.array([np.cos(pitch)*np.sin(yaw),np.cos(pitch)*np.cos(yaw),np.sin(pitch)]); r=np.array([np.cos(yaw),-np.sin(yaw),0]); u=np.cross(r,f); c_,s_=np.cos(roll),np.sin(roll); r,u=c_*r+s_*u,c_*u-s_*r
    p=np.array([v[0],5.525+v[1]*1.01,v[2]]); W,H=(w*3//4,h0*3//4)
    x,y=np.meshgrid((np.arange(W)+0.5)/W*w,(np.arange(H)+0.5)/H*h0); D=(f+((x-v[7])/v[6])[...,None]*r-((y-v[8])/v[6])[...,None]*u).reshape(-1,3)*(np.array([1,1.01,1]) if eye in CAMS else 1)
  else:
    v=np.array(list(map(float,eye.split(",")))); p,q=v[:3],v[3:6]
    W,H=map(int,size.split("x")); f=(q-p)/np.linalg.norm(q-p); up=np.array([0,0,1.0]) if abs(f[2])<0.98 else np.array([0,1.0,0]); r=np.cross(f,up); r/=np.linalg.norm(r); u=np.cross(r,f); h=np.tan(np.radians(v[6])/2)
    x,y=np.meshgrid((np.arange(W)+0.5)/W*2-1,1-(np.arange(H)+0.5)/H*2)
    D=(f+x[...,None]*h*W/H*r+y[...,None]*h*u).reshape(-1,3)*(np.array([1,1.01,1]) if eye in CAMS else 1)
  if True:
    D=D/np.linalg.norm(D,axis=1,keepdims=True); o=np.tile(p,(len(D),1)).astype(np.float32); d=D.astype(np.float32); col,far=shade(o,d)
    if glass:
        gh=glass[0].run(o,d); gf=glass[0].run(o,d,query="DISTANCE"); on=(gh>=0)&(gf<far)
        n=Ng[np.maximum(gh,0)]; n=np.where(((n*d).sum(1)>0)[:,None],-n,n); m=d-2*(d*n).sum(1)[:,None]*n
        sky=np.where((m[:,2]<0)[:,None],np.array([0.2,0.2,0.19]),np.array([0.42,0.56,0.75]))
        fres=0.05+0.95*(1-np.abs((n*d).sum(1)))**5
        col=np.where(on[:,None],col*0.42*(1-fres[:,None])+sky*fres[:,None],col)
    im=(np.clip(col,0,1)**(1/2.2)*255).astype(np.uint8).reshape(H,W,3)
    name=out if ";" not in eyes else out.replace(".png",f"_{number}.png"); Image.fromarray(im).save(name); print(name)
