"""eyes= for field.tscn from places at the satellite. eyes.py "NAME:s,y,h,s,y,h,LENS;..." """
import sys
C=(479.60,267.40);A=(0.72765,-0.68595);O=(-0.68595,-0.72765)
def w(s,y,h): return f"{C[0]+s*A[0]+y*O[0]:.2f},{h:.2f},{C[1]+s*A[1]+y*O[1]:.2f}"
out=[]
for one in sys.argv[1].split(";"):
    name,rest=one.split(":"); v=[float(x) for x in rest.split(",")]; out.append(f"{name}:{w(*v[:3])},{w(*v[3:6])},{v[6]:g}")
print(";".join(out))
