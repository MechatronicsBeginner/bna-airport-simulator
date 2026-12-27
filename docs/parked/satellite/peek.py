"""Quick look at GLB files with ray casting. peek.py OUT.png WIDTHxHEIGHT "s,y,h,s,y,h,LENS" FILE [FILE...]   eyes in the satellite's axes (s along, y out), heights in metres"""
import json, struct, sys
import numpy as np
from PIL import Image
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
sys.path.insert(0, "/home/user/wt/living/tools/terminal")
C=np.array([479.60,267.40]);A=np.array([0.72765,-0.68595]);O=np.array([-0.68595,-0.72765])
KT={5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}
def read(path):
    data=open(path,"rb").read(); size=struct.unpack("<I",data[12:16])[0]
    doc,blob=json.loads(data[20:20+size]),data[28+size:]
    def arr(i,w):
        a=doc["accessors"][i];v=doc["bufferViews"][a["bufferView"]]
        return np.frombuffer(blob,KT[a["componentType"]],a["count"]*w,v.get("byteOffset",0)+a.get("byteOffset",0)).reshape(-1,w)
    T,K=[],[]
    for node in doc["nodes"]:
        if "mesh" not in node: continue
        off=np.array(node.get("translation",(0,0,0.0)))
        for part in doc["meshes"][node["mesh"]]["primitives"]:
            P=arr(part["attributes"]["POSITION"],3)+off; F=arr(part["indices"],1).reshape(-1,3)
            if "COLOR_0" in part["attributes"]:
                acc=doc["accessors"][part["attributes"]["COLOR_0"]]; w=4 if acc["type"]=="VEC4" else 3
                col=arr(part["attributes"]["COLOR_0"],w)[:,:3].astype(float)
                if col.max()>1.5: col/=255 if acc["componentType"]==5121 else 65535
            else: col=np.full((len(P),3),0.6)
            T.append(np.stack([P[:,0],-P[:,2],P[:,1]],1)[F]); K.append(col[F].mean(1))
    return np.concatenate(T),np.concatenate(K)
def ground():
    from frame import terrain
    e,n=np.arange(330,900,3.0),np.arange(-120,470,3.0)
    ee,nn=np.meshgrid(e,n); z=terrain(np.c_[ee.ravel(),nn.ravel()]).reshape(ee.shape)
    p=np.stack([ee,nn,z],-1);a,b,c,d=p[:-1,:-1],p[:-1,1:],p[1:,1:],p[1:,:-1]
    t=np.concatenate([np.stack((a,b,c),2).reshape(-1,3,3),np.stack((a,c,d),2).reshape(-1,3,3)])
    return t,np.tile((0.50,0.50,0.40),(len(t),1))
def main():
    out,size,eyes=sys.argv[1:4]; W,H=map(int,size.split("x"))
    parts=[read(p) for p in sys.argv[4:]]+[ground()]
    T=np.concatenate([p[0] for p in parts]).astype(np.float32); K=np.concatenate([p[1] for p in parts])
    scene=rtcore_scene.EmbreeScene(); TriangleMesh(scene,T)
    N=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-9)
    az,el=np.radians(235),np.radians(47.9); S=np.array([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)])
    for number,eye in enumerate(eyes.split(";")):
        v=list(map(float,eye.split(",")))
        p=np.r_[C+v[0]*A+v[1]*O,v[2]]; q=np.r_[C+v[3]*A+v[4]*O,v[5]]
        f=(q-p)/np.linalg.norm(q-p); r=np.cross(f,[0,0,1.0]); r/=np.linalg.norm(r); u=np.cross(r,f)
        h=np.tan(np.radians(v[6])/2)
        x,y=np.meshgrid((np.arange(W)+0.5)/W*2-1,1-(np.arange(H)+0.5)/H*2)
        D=(f+x[...,None]*h*W/H*r+y[...,None]*h*u).reshape(-1,3); D/=np.linalg.norm(D,axis=1,keepdims=True)
        o=np.tile(p,(len(D),1)).astype(np.float32); d=D.astype(np.float32)
        hit=scene.run(o,d); far=scene.run(o,d,query="DISTANCE")
        ok=hit>=0; n=N[np.maximum(hit,0)]; back=(n*D).sum(1)>0
        P=p+D*far[:,None]; n2=np.where(back[:,None],-n,n)
        sh=scene.run((P+n2*0.03).astype(np.float32),np.tile(S,(len(P),1)).astype(np.float32))<0
        lam=np.maximum(n2@S,0)*sh
        col=(K[np.maximum(hit,0)]**2.2)*(0.95*lam+0.32+0.12*n2[:,2])[:,None]
        col=np.where(back[:,None],col*np.array([1.0,0.35,0.9]),col)   # back faces show pink
        col=np.where(ok[:,None],col,(0.45,0.60,0.85))
        im=(np.clip(col,0,1)**(1/2.2)*255).astype(np.uint8).reshape(H,W,3)
        name=out if ";" not in eyes else out.replace(".png",f"_{number}.png")
        Image.fromarray(im).save(name); print(name)
main()
