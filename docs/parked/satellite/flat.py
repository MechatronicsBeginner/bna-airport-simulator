import sys, numpy as np
from scipy import ndimage as nd
from PIL import Image, ImageDraw, ImageFont
from fit import H, about, rot
from fit4 import PAGE
q=np.load('/tmp/work/v4/sat/cam8.npy')
C=np.array([479.60,267.40]); T=np.radians(223.31); OUT=np.array([np.sin(T),np.cos(T)]); ALONG=-np.array([np.cos(T),-np.sin(T)])
def project(p,X):
    f,r,u=rot(*p[3:6]); d=np.asarray(X,float)-p[:3]; z=d@f
    return np.stack([p[7]+p[6]*(d@r)/z,p[8]-p[6]*(d@u)/z],-1)
im=np.asarray(Image.open('/mnt/project-files/reference/satellite-bus/picture-5.png').convert('RGB')).astype(np.float32)
f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
def view(name,s0,s1,y0,y1,z,k=6,grid=10,kx=None):
    """s to the right, y (outwards, south-west) downwards"""
    kx=kx or k
    s,y=np.meshgrid(np.arange(int((s1-s0)*kx))/kx+s0+.5/kx,np.arange(int((y1-y0)*k))/k+y0+.5/k)
    e=C[0]+ALONG[0]*s+OUT[0]*y; n=C[1]+ALONG[1]*s+OUT[1]*y
    g=nd.map_coordinates(H,[(about['north']-n)/about['step'],(e-about['west'])/about['step']],order=1) if z is None else np.full(e.shape,float(z))
    uv=project(q,np.stack([e.ravel(),n.ravel(),g.ravel()],-1)); x=np.where(uv[:,0]>1286.5,uv[:,0]+PAGE,uv[:,0])
    out=np.stack([nd.map_coordinates(im[...,c],[uv[:,1],x],order=1,mode='constant') for c in range(3)],-1).reshape(*e.shape,3)
    pic=Image.fromarray(np.clip(out,0,255).astype(np.uint8)); d=ImageDraw.Draw(pic)
    a=int(np.ceil(s0/grid)*grid)
    for v in range(a,int(s1),grid): d.line([((v-s0)*kx,0),((v-s0)*kx,pic.size[1])],fill=(255,0,255) if v%50==0 else (130,90,170)); d.text(((v-s0)*kx+2,2),str(v),fill=(255,0,255),font=f)
    a=int(np.ceil(y0/grid)*grid)
    for v in range(a,int(y1),grid): d.line([(0,(v-y0)*k),(pic.size[0],(v-y0)*k)],fill=(255,0,255) if v%50==0 else (130,90,170)); d.text((2,(v-y0)*k+2),str(v),fill=(255,0,255),font=f)
    pic.save(name); print(name,pic.size)
if __name__=='__main__':
    view('v_sw_ground_a.png',-60,140,-10,62,-11.7,k=14,kx=9,grid=5)
    view('v_sw_ground_b.png',120,320,-10,62,-11.7,k=14,kx=9,grid=5)
    view('v_sw_floor_a.png',-60,140,-10,40,-7.6,k=18,kx=9,grid=5)
    view('v_sw_floor_b.png',120,320,-10,40,-7.6,k=18,kx=9,grid=5)
