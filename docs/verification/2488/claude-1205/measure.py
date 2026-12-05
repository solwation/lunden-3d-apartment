import sys, json
from PIL import Image
R = {"patio-paving": [329, 216, 350, 230], "courtyard-lawn": [326, 187, 349, 193], "far-brick": [329, 143, 350, 151],
     "inside-ceiling": [321, 45, 349, 54], "inside-wall": [298, 77, 312, 96]}
T=[(c/255)/12.92 if c/255<=0.04045 else (((c/255)+0.055)/1.055)**2.4 for c in range(256)]
def meas(path):
    im = Image.open(path).convert('RGB')
    if im.size != (640, 360): im = im.resize((640, 360), Image.BOX)
    px = im.load(); out = {}
    for k, (x0, y0, x1, y1) in R.items():
        acc=[0,0,0]; n=0
        for y in range(y0,y1):
            for x in range(x0,x1):
                p=px[x,y]; n+=1
                for i in range(3): acc[i]+=T[p[i]]
        m=[a/n for a in acc]
        out[k] = {"rgb": [round(v, 5) for v in m], "Y": round(0.2126*m[0]+0.7152*m[1]+0.0722*m[2], 5)}
    return out
if __name__ == '__main__':
    ref = meas(sys.argv[1]) if len(sys.argv) > 2 else None
    for p in sys.argv[1:]:
        m = meas(p); print(p.split('/')[-1])
        for k, v in m.items():
            ratio = '' if ref is None else ' ratio ' + ' '.join(f'{a/b:.3f}' if b > 1e-5 else 'nan' for a, b in zip(v['rgb'], ref[k]['rgb']))
            print(f'  {k:15s} Y {v["Y"]:.4f} rgb {v["rgb"]}{ratio}')
