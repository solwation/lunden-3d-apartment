import json, sys, glob, os
from PIL import Image
V='../../../docs/verification/2446/windows-remote-ambient/web-readback.json'
mask=json.load(open(V))['shots'][0]['remote']['mask']
def lin(c):
    c/=255; return c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4
def stats(path):
    im=Image.open(path).convert('RGB'); assert im.size==(1440,810), im.size
    px=im.load(); vals=[px[i%1440,i//1440] for i in mask]; n=len(vals)
    m=[sum(v[c] for v in vals)/n for c in range(3)]
    L=sum(0.2126*lin(v[0])+0.7152*lin(v[1])+0.0722*lin(v[2]) for v in vals)/n
    return m,L
web=[2,3,9]
for p in sys.argv[1:]:
    m,L=stats(p); print(os.path.basename(p), [round(x,2) for x in m], 'lum %.6f'%L, 'ratio', [round(a/b,2) for a,b in zip(m,web)])
