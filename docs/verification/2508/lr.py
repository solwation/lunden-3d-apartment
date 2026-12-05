import sys, json, numpy as np
from PIL import Image
CROPS={"table-top":(95,275,195,298),"sofa-chaise":(10,290,60,320),"sofa-back":(160,225,200,240),"curtain-left":(70,90,105,240),
 "curtain-centre":(280,90,310,240),"curtain-right":(395,90,425,230),"cabinet-upper":(445,90,525,150),"cabinet-lower":(445,210,520,290),"floor":(300,300,420,350)}
def load(p):
    im=Image.open(p).convert("RGB")
    if im.size!=(640,360): im=im.resize((640,360),Image.LANCZOS)
    a=np.asarray(im,float)/255; return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
out={}
for v in ("living-room-day","living-room-evening"):
    w=load(f"{sys.argv[1]}/{v}-on.png"); out[v]={}
    for run in sys.argv[3:]:
        u=load(f"{sys.argv[2]}/{run}/{v}.png"); out[v][run]={}
        for k,(x0,y0,x1,y1) in CROPS.items():
            r=u[y0:y1,x0:x1].reshape(-1,3).mean(0)/w[y0:y1,x0:x1].reshape(-1,3).mean(0)
            out[v][run][k]=[round(float(x),3) for x in r]
    for k in CROPS: print(v,f"{k:15s}",*[out[v][r][k] for r in sys.argv[3:]])
json.dump({"crops":CROPS,"ratios":out},open("score-lr.json","w"),indent=1)
