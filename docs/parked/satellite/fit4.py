import json, sys, numpy as np
from scipy import ndimage as nd
from scipy.optimize import least_squares
from PIL import Image, ImageDraw
from fit import project, ground, R, rot
s=2377/2000
PAGE=17.0
def show(uv):
    uv=np.array(uv,float).copy(); uv[...,0]=np.where(uv[...,0]>1286.5,uv[...,0]+PAGE,uv[...,0]); return uv
roof=[(602.6,858.8,660.8,96.6),(716.1,833.8,677.0,112.9),(367.1,590.8,479.6,267.4),(447.1,578.8,494.3,283.6)]
if __name__=='__main__':
    raw=np.load('orange.npy')
    area=Image.new('L',(raw.shape[1],raw.shape[0]),0); d=ImageDraw.Draw(area)
    for poly in ([(690,440),(900,440),(1080,560),(1080,708),(1000,682),(735,535)],[(925,900),(1080,790),(1080,812),(940,902),(855,942),(825,942)],
                 [(1097,560),(1250,610),(1480,520),(1530,440),(1675,440),(1675,520),(1460,608),(1290,700),(1262,706),(1190,700),(1190,725),(1097,808)]):
        d.polygon([(x*s,y*s) for x,y in poly],fill=255)
    mask=raw&(np.asarray(area)>0)
    # bring the two pages together
    m2=mask.copy(); m2[:,1287:]=False; right=mask[:,1303:]; m2[:,1286:1286+right.shape[1]]|=right
    D=nd.distance_transform_edt(~m2); W=np.argwhere(m2); print('line pixels',len(W))
    ways=json.load(open(R+'data/airport/taxiways.json'))['items']
    S=[]
    for it in ways:
        if it.get('name','') in ('L','T5','T3','T4','J','W1','W2','Y3'): continue
        p=np.array(it['points'],float).reshape(-1,2)
        for a,b in zip(p,p[1:]):
            n=max(1,int(np.hypot(*(b-a))/3))
            for t in np.arange(n)/n:
                e,no=a+(b-a)*t
                if 560<e<1000 and -30<no<480 and not (e<740 and no<150): S.append((e,no,ground(e,no)))
    S=np.array(S); area2=np.zeros_like(np.asarray(area)); a=np.asarray(area)>0; j=a.copy(); j[:,1287:]=False; r=a[:,1303:]; j[:,1286:1286+r.shape[1]]|=r
    def parts(q):
        uv=project(q[:9],S); ok=nd.map_coordinates(j.astype(np.uint8),[uv[:,1],uv[:,0]],order=0,mode='constant')>0
        return uv,ok,nd.map_coordinates(D,[uv[:,1],uv[:,0]],order=1,mode='nearest')
    from scipy.spatial import cKDTree
    def res(q,tight,wr):
        uv,ok,d=parts(q); d=np.where(ok,np.minimum(d,tight),tight*0.7)
        t=cKDTree(uv); back,_=t.query(W[::25][:,::-1]); back=np.minimum(back,tight)
        b=project(q[:9],[(e,n,q[9]) for *_,e,n in roof])-np.array([(x,y) for x,y,*_ in roof])
        return np.r_[d/3,back/3,b.ravel()*wr,(q[7]-1060)/300,(q[8]-640)/300,(q[9]-0.5)/2]
    P=[(1445-PAGE,703*s,841,147),(1150*s-PAGE,745*s,818,113)]
    best=None
    for f in (1500,2000,2700,3600):
        for start in ('cam1.npy','cam2.npy'):
            q=np.load(start)[:10]; k=f/q[6]; q[6]=f; fw,_,_=rot(*q[3:6]); target=q[:3]+fw*((ground(700,200)-q[2])/fw[2]); q[:3]=target-(target-q[:3])*k
            q[7:9]=(1060,640)
            # settle on rough points first
            rough=[(1262*s-PAGE,703*s,841,147),(1236*s-PAGE,632*s,833,196),(1112*s-PAGE,657*s,796,182),(1450*s-PAGE,598*s,882,203),(1151*s-PAGE,745*s,818,113),(850,500,557,433),(700,530,520,388)]
            def r0(q):
                a=project(q[:9],[(e,n,ground(e,n)) for *_,e,n in rough])-np.array([(x,y) for x,y,*_ in rough]); b=project(q[:9],[(e,n,q[9]) for *_,e,n in roof])-np.array([(x,y) for x,y,*_ in roof])
                return np.r_[a.ravel()/3,b.ravel()/3,(q[7]-1060)/100,(q[8]-640)/100,(q[9]-0.5)/2]
            r=least_squares(r0,q,x_scale=[100,100,100,.1,.1,.1,300,50,50,1],max_nfev=400); q=r.x
            for tight,wr in ((40,.3),(20,.2),(10,.1),(6,.1)):
                r=least_squares(res,q,args=(tight,wr),x_scale=[100,100,100,.1,.1,.1,300,50,50,1],diff_step=1e-6,max_nfev=60); q=r.x
            uv,ok,dd=parts(q); dd=dd[ok]
            print(f,start,'cost',round(r.cost,1),'median',round(np.median(dd),2),'share<3',round((dd<3).mean(),3),ok.sum(),'f',round(q[6]),'pp',np.round(q[7:9]),'pos',np.round(q[:3]),'ypr',np.round(np.degrees(q[3:6]),1),'roof',round(q[9],2),flush=True)
            if best is None or r.cost<best[0]: best=(r.cost,q)
    q=best[1]; np.save('cam4.npy',q)
    print('roof',np.round(project(q[:9],[(e,n,q[9]) for *_,e,n in roof])-np.array([(x,y) for x,y,*_ in roof]),1).tolist())
    im=Image.open('/mnt/project-files/reference/satellite-bus/picture-5.png').convert('RGB'); dr=ImageDraw.Draw(im)
    for it in ways:
        p=np.array(it['points'],float).reshape(-1,2); X=[]
        for a,b in zip(p,p[1:]):
            n=max(1,int(np.hypot(*(b-a))/5)); X+= [a+(b-a)*t for t in np.arange(n)/n]
        X=[(e,n,ground(e,n)) for e,n in X if 300<e<1300 and -150<n<1100]
        if len(X)>1: dr.line([tuple(v) for v in show(project(q[:9],X))],fill=(0,255,255),width=2)
    rc=project(q[:9],[(e,n,q[9]) for *_,e,n in roof]); dr.line([tuple(rc[i]) for i in [0,1,3,2,0]],fill=(255,0,0),width=2)
    im.crop((148,270,2000,1125)).save('overlay4.png')
