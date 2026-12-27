import numpy as np, json
exec(open("/tmp/work/v4/sat/bundle.py").read().split("# name:")[0])
def on(v,axis,val,px,py):
    f,r,u=base(v[3],v[4],v[5]); px=(px-945)*1.8; py=(py-520)*1.8
    d=f+(px-v[7])/v[6]*r-(py-v[8])/v[6]*u; t=(val-v[axis])/d[axis]; return v[:3]+t*d
for SP in (60,400):
    c=json.load(open(f"/tmp/work/v4/sat/cam_b5_{SP}.json")); v=np.array(c["B2"]); W=c["wall"]; sl=W[2]
    # heights are given in the building's own level frame: take the slope along the wall out again
    def T(title,axis,val,pts):
        out=[]
        for q in pts:
            p=on(v,axis,val,*q); out.append([round(float(p[0]),2),round(float(p[1]),2),round(float(p[2]-sl*(p[1]-3)),2)])
        print(f"  {title:42s}",out)
    print("middle held to",SP,"wall",round(W[0],2),"heights are level with y 3 on the road")
    w=W[0]+W[3]*2
    T("leaf foot on z 0",2,0,[(1700,897),(1795,917)])
    T("leaf foot at the wall",0,w,[(1700,897),(1795,917)])
    T("leaf: glass top, rail, glass foot",0,w,[(1700,597),(1700,717),(1700,737),(1700,848)])
    T("leaf: stile, frame",0,w,[(1672,700),(1700,700),(1808,700),(1822,700)])
    T("opening's top",0,w,[(1480,524),(1670,568)])
    T("panel joints above the doors",0,w,[(1562,450),(520,230)])
    T("white device, loudspeaker",0,w,[(1262,428),(1262,448),(1822,490),(1870,490),(1822,558)])
    T("canopy: membrane's end at the wall",0,W[0]+W[3]*4,[(1100,65),(1450,147),(1820,218),(2200,297)])
    T("flashing's top",0,W[0]+W[3]*4,[(1250,75),(1560,130),(1880,197),(2245,270)])
    T("upper wall's level joint; upright joints",0,W[0]+W[3]*5,[(1900,65),(2230,130),(1250,70),(1560,100),(1885,150),(2250,200)])
    for z in (3.6,4.0,4.4):
        T(f"front edge's upper line at z {z}",2,z,[(1000,197),(1300,253),(1700,345),(2100,430)])
        T(f"front edge's lowest line at z {z}",2,z,[(1000,257),(1250,309),(1600,384),(2060,482)])
    T("kerb stripe z 0",2,0,[(1690,1030),(1900,1080)]); T("bollards z 0",2,0,[(1809,1027),(2004,1075),(2205,1123)])
    T("railing feet z 0",2,0,[(1770,990),(1930,1028),(2085,1065),(2240,1103)])
    T("roof drains at z 4.4",2,4.4,[(2075,305),(2195,325)])
