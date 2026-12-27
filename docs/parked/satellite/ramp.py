import numpy as np
from scipy import ndimage as nd
from flat import project,q,im,C,ALONG,OUT,PAGE,rot
def en(s,y): return C[0]+ALONG[0]*s+OUT[0]*y, C[1]+ALONG[1]*s+OUT[1]*y
def pix(s,y,z):
    e,n=en(np.asarray(s,float),np.asarray(y,float)); uv=project(q,np.stack(np.broadcast_arrays(e,n,z),-1)); x=np.where(uv[...,0]>1286.5,uv[...,0]+PAGE,uv[...,0]); return x,uv[...,1]
def ray(s,y,z):
    """direction of the ray through the spot, in s,y,z, from the camera"""
    e,n=en(s,y); d=np.array([e,n,z])-q[:3]; return np.array([d[:2]@ALONG,d[:2]@OUT,d[2]])
cam=np.array([(q[:2]-C)@ALONG,(q[:2]-C)@OUT,q[2]]); print('camera s,y,z',cam)
def on_wall(s,y,z,Y):
    d=ray(s,y,z); t=(Y-cam[1])/d[1]; return cam+d*t
grey=im.mean(-1)
if __name__=='__main__':
    print('s_app  y_app dark -> s z on the plane y=Y0')
    for name,lo,hi,Y0,ss in (('outer inner-foot',16.8,20.6,None,range(-8,272,8)),):
        got=[]
        for s in ss:
            ys=np.arange(lo,hi,.05); x,v=pix(np.full(len(ys),s),ys,-7.6); g=nd.map_coordinates(grey,[v,x],order=1)
            k=g.argmin(); got.append((s,ys[k],g[k]))
        flat=np.median([y for s,y,g in got if 85<s<150]); print(name,'flat y',flat)
        for s,y,g in got:
            p=on_wall(s,y,-7.6,flat); print(f'{s:5d} {y:6.2f} {g:5.0f} -> s {p[0]:7.2f} z {p[2]:7.2f}')
