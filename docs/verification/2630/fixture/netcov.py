import sys
from PIL import Image, ImageFilter
B=(585,236,634,256)  # inside the far goal (960x540), frame bars excluded
def lum(p): return 0.2126*p[0]+0.7152*p[1]+0.0722*p[2]
for f in sys.argv[1:]:
    im=Image.open(f).convert('RGB')
    if im.size!=(960,540): im=im.resize((960,540),Image.LANCZOS)
    bg=im.filter(ImageFilter.MedianFilter(7))
    v=[abs(lum(im.getpixel((x,y)))-lum(bg.getpixel((x,y)))) for y in range(B[1],B[3]) for x in range(B[0],B[2])]
    print(f.split('/')[-1], round(sum(v)/len(v),3))
