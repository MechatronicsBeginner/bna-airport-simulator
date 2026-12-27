"""gridcrop.py x0 y0 x1 y1 SCALE STEP OUT: a piece of picture 3 with lines at picture pixels"""
import sys
from PIL import Image, ImageDraw, ImageFont
x0,y0,x1,y1=map(int,sys.argv[1:5]); k=float(sys.argv[5]); step=int(sys.argv[6])
a=Image.open("/mnt/project-files/reference/satellite-bus/picture-3.png").convert("RGB").crop((x0,y0,x1,y1))
a=a.resize((int(a.width*k),int(a.height*k)),Image.LANCZOS)
d=ImageDraw.Draw(a); f=ImageFont.load_default(13)
for x in range((x0//step+1)*step,x1,step):
    X=(x-x0)*k; d.line((X,0,X,a.height),fill=(255,0,255) if x%(step*2)==0 else (0,200,255),width=1); d.text((X+2,2),str(x),fill=(255,0,0),font=f)
for y in range((y0//step+1)*step,y1,step):
    Y=(y-y0)*k; d.line((0,Y,a.width,Y),fill=(255,0,255) if y%(step*2)==0 else (0,200,255),width=1); d.text((2,Y+1),str(y),fill=(255,0,0),font=f)
a.save(sys.argv[7],quality=92); print(a.size)
