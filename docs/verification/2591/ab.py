import sys, numpy as np
from PIL import Image
S='/mnt/c/Users/olw/AppData/Local/Temp/L2591-1205/shots/'
BOX=(250,235,420,375)
for pre in sys.argv[1:]:
  for lvl in '023':
    for rhi in ('dx11','dx12'):
      try:
        a,b=[np.asarray(Image.open(f'{S}{pre}-l{lvl}-{rhi}-{r}.png').convert('RGB').crop(BOX),float) for r in 'ab']
      except FileNotFoundError: continue
      d=np.abs(a-b).max(2)
      print(f'{pre} l{lvl} {rhi}: pixels differing >24/255: {(d>24).mean()*100:.2f}%  mean|d| {d.mean():.2f}')
