import json, numpy as np
from scipy.optimize import least_squares
R='/home/user/wt/living/'
about=json.load(open(R+'assets/ground/height_near.json')); H=np.fromfile(R+'assets/ground/height_near.r16','<u2').reshape(about['count'],-1)*about['scale']+about['offset']
def ground(e,n):
    r=(about['north']-n)/about['step']; c=(e-about['west'])/about['step']
    return float(H[int(round(r)),int(round(c))])
def rot(yaw,pitch,roll):
    # forward, right, up of the camera in east, north, up
    f=np.array([np.sin(yaw)*np.cos(pitch),np.cos(yaw)*np.cos(pitch),np.sin(pitch)])
    r=np.array([np.cos(yaw),-np.sin(yaw),0.0]); u=np.cross(r,f)
    r2=r*np.cos(roll)+u*np.sin(roll); u2=-r*np.sin(roll)+u*np.cos(roll)
    return f,r2,u2
def project(p,X):
    f,r,u=rot(*p[3:6]); d=np.asarray(X,float)-p[:3]
    z=d@f
    return np.stack([p[7]+p[6]*(d@r)/z,p[8]-p[6]*(d@u)/z],-1)
picks=[ # image x, y, east, north, height or None for ground, 'r' for the satellite's roof
 (602.6,858.8,660.8,96.6,'r'),(716.1,833.8,677.0,112.9,'r'),(367.1,590.8,479.6,267.4,'r'),(447.1,578.8,494.3,283.6,'r'),
 (1545,537,830,372,2.0),
 (850,500,557,433,None),
]
if __name__=='__main__':
    def res(q,full=False):
        p=q[:9]; hr=q[9]
        X=[(e,n,(hr if h=='r' else ground(e,n) if h is None else h)) for _,_,e,n,h in picks]
        uv=project(p,X); d=uv-np.array([(a,b) for a,b,*_ in picks])
        if full: return d
        return np.r_[d.ravel()/1.0,(q[7]-1070)/150,(q[8]-600)/150,(hr+0)/3]
    best=None
    for yaw in (-10,0,10,20,30,40):
        for dist in (500,800,1200):
            y=np.radians(yaw)
            q0=np.r_[600-np.sin(y)*dist,200-np.cos(y)*dist,dist*0.5,y,np.radians(-27),0,2500,1070,600,0]
            s=least_squares(res,q0,loss='soft_l1',x_scale=[100,100,100,.1,.1,.1,300,50,50,1],max_nfev=2000)
            if best is None or s.cost<best.cost: best=s
    q=best.x; print('cost',best.cost); print('pos',np.round(q[:3],1),'yaw pitch roll',np.round(np.degrees(q[3:6]),2),'f',round(q[6],1),'pp',np.round(q[7:9],1),'roof',round(q[9],2))
    print(np.round(res(q,True),1))
    np.save('cam0.npy',q)
