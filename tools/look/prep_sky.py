# takes the sun out of a photographed sky (a lamp in the scene replaces it) and measures its strength and colour
import sys,json,numpy as np
sys.path.insert(0,'/tmp/work/ph')
src=sys.argv[1]; dst=sys.argv[2]
def read_hdr(p):
    d=open(p,'rb').read(); i=d.index(b'\n\n')+2; j=d.index(b'\n',i); s=d[i:j].split(); h,w=int(s[1]),int(s[3]); b=np.frombuffer(d,np.uint8,offset=j+1).tolist() if False else memoryview(d)[j+1:]; out=np.zeros((h,w,4),np.uint8); k=0
    for y in range(h):
        k+=4
        for c in range(4):
            x=0
            while x<w:
                n=b[k]; k+=1
                if n>128: out[y,x:x+n-128,c]=b[k]; k+=1; x+=n-128
                else: out[y,x:x+n,c]=np.frombuffer(b[k:k+n],np.uint8); k+=n; x+=n
    return out
q=read_hdr(src); e=np.ldexp(1.0,q[...,3].astype(int)-136).astype(np.float32)[...,None]; a=q[...,:3]*e; h,w=a.shape[:2]
th=(np.arange(h)+.5)/h*np.pi; L=a@np.array([.2126,.7152,.0722],np.float32); y,x=np.unravel_index(L.argmax(),L.shape); el=90-(y+.5)*180/h; az=(x+.5)*360/w
phi=(np.arange(w)+.5)/w*2*np.pi; s=np.array([np.sin(th[y])*np.cos(phi[x]),np.cos(th[y]),np.sin(th[y])*np.sin(phi[x])]); dot=(np.sin(th)[:,None]*np.cos(phi)*s[0]+np.cos(th)[:,None]*s[1]+np.sin(th)[:,None]*np.sin(phi)*s[2]); ang=np.degrees(np.arccos(np.clip(dot,-1,1)))
ring=np.median(a[(ang>3.0)&(ang<4.0)],axis=0); dO=((np.pi/h)*(2*np.pi/w)*np.sin(th))[:,None,None]; m=ang<3.0
sun=(np.maximum(a-ring,0)*dO)[m].sum(0); cap=ring*3.0; soft=np.minimum(a,cap); a=np.where(m[...,None],soft,a)
sky=(a*np.maximum(np.cos(th),0)[:,None,None]*dO).sum((0,1)); hor=a[(np.abs(90-np.degrees(th))<3)&(th<np.pi/2)].mean((0,1))
m=a.max(-1); ex=np.ceil(np.log2(np.maximum(m,1e-9))).astype(int); out=np.zeros((h,w,4),np.uint8); out[...,:3]=np.clip(np.ldexp(a,(8-ex)[...,None]),0,255); out[...,3]=np.where(m>1e-9,ex+128,0)
open(dst,'wb').write(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n'%(h,w)+out.tobytes())
info=dict(sun_elevation=round(float(el),2),sun_column=round(float(az),2),sun=[round(float(v),3) for v in sun],sky=[round(float(v),3) for v in sky],horizon=[round(float(v),3) for v in hor]); json.dump(info,open(dst+'.json','w')); print(info)
