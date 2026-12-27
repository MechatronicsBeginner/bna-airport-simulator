from ramp import *
from PIL import Image, ImageDraw
dx,dy=4.75,-0.5
def axes(e,n,h):
    t=np.radians(h); return np.array([e,n]),np.array([np.cos(t),-np.sin(t)]),np.array([np.sin(t),np.cos(t)])
def px(ax,x,y,z):
    p=ax[0]+ax[1]*x+ax[2]*y; w=project(q,np.array([[p[0],p[1],-13.03+z]]))[0]; return (w[0]+PAGE if w[0]>1286.5 else w[0])+dx,w[1]+dy
hall,walk,lob=axes(671.22,594.17,16.55),axes(701.20,597.55,329.70),axes(711.13,600.45,302.40)
x0,y0,x1,y1=1190,375,1400,440; K=8
b=Image.open('/mnt/project-files/reference/satellite-bus/picture-5.png').convert('RGB').crop((x0,y0,x1,y1)).resize(((x1-x0)*K,(y1-y0)*K),Image.LANCZOS); b2=b.copy(); d=ImageDraw.Draw(b)
def line(ps,c): d.line([((p[0]-x0)*K,(p[1]-y0)*K) for p in ps],fill=c,width=1)
def solid(ax,xa,xb,ya,yb,za,zb,c):
    for z in (za,zb): line([px(ax,x,y,z) for x,y in ((xa,ya),(xb,ya),(xb,yb),(xa,yb),(xa,ya))],c)
    for x,y in ((xa,ya),(xb,ya),(xb,yb),(xa,yb)): line([px(ax,x,y,za),px(ax,x,y,zb)],c)
solid(hall,-16.1,6.9,-7,7,4.3,6.0,(0,255,0)); solid(hall,-16.1,23.8,-11.15,-7,3.75,4.28,(0,255,255)); solid(hall,11.3,23.8,-7,7,4.6,7.5,(255,255,0))
solid(walk,-9.5,9.5,-2.62,2.62,4.8,8.6,(255,0,255)); solid(lob,-4.2,4.2,0,5.4,4.3,9.4,(255,120,0))
c=Image.new("RGB",(b.width,b.height*2)); c.paste(b2,(0,0)); c.paste(b,(0,b.height)); c.save("hall_marked3.png"); print(c.size)
