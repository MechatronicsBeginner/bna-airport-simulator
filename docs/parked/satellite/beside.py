"""The drawing and the picture above each other. beside.py A|B DRAWING OUT"""
import sys
from PIL import Image
src={"A":"/tmp/work/v4/sat/p6_bus03.png","B":"/tmp/work/v4/sat/bus_b.png"}[sys.argv[1]]
a=Image.open(sys.argv[2]).convert("RGB"); b=Image.open(src).convert("RGB").resize(a.size)
k=0.62; a=a.resize((int(a.width*k),int(a.height*k))); b=b.resize(a.size); o=Image.new("RGB",(a.width*2+6,a.height)); o.paste(a,(0,0)); o.paste(b,(a.width+6,0)); o.save(sys.argv[3],quality=88)
