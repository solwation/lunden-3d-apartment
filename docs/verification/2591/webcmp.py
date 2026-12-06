import sys, numpy as np
from PIL import Image
def lin(a): a=a/255.; return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
def copper(im, box):
    a=np.asarray(im.crop(box),float); r,g,b=a[...,0],a[...,1],a[...,2]
    m=(r-b>40)&(r>g)  # orange copper pixels, excludes wall/sky/greenery
    L=lin(a[m]); return m.sum(), L.mean(0), (L@[.2126,.7152,.0722]).mean()
web=Image.open(sys.argv[1]).convert('RGB')
n,c,y=copper(web,(110,100,200,170)); print('web',n,np.round(c,4),round(y,4))
for p in sys.argv[2:]:
    g=Image.open(p).convert('RGB').crop((8,31,1288,751)).resize((640,360),Image.LANCZOS)
    n2,c2,y2=copper(g,(110,330-360+100+0,200,170+20) if False else (110,100,200,190))
    print(p.split('/')[-1],n2,np.round(c2,4),round(y2,4),'Y ratio',round(y2/y,3),'RGB ratio',np.round(c2/c,3))
