import sys
from PIL import Image, ImageDraw, ImageFont
out, *pairs = sys.argv[1:]
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 15)
def L(p):
    im = Image.open(p).convert("RGB"); return im.resize((640, 360), Image.LANCZOS) if im.size != (640, 360) else im
items = [(pairs[i], L(pairs[i + 1])) for i in range(0, len(pairs), 2)]
W = Image.new("RGB", (640 * len(items), 660))
for i, (t, im) in enumerate(items):
    W.paste(im, (i * 640, 0)); d = ImageDraw.Draw(W)
    d.rectangle([i * 640 + 390, 80, i * 640 + 639, 229], outline=(255, 255, 0)); d.rectangle([i * 640 + 280, 230, i * 640 + 639, 359], outline=(0, 255, 255))
    W.paste(im.crop((390, 80, 640, 230)).resize((500, 300), Image.NEAREST), (i * 640 + 70, 360))
    tw = d.textlength(t, font=F); d.rectangle([i * 640, 0, i * 640 + tw + 8, 20], fill=(0, 0, 0)); d.text((i * 640 + 4, 2), t, fill=(255, 255, 0), font=F)
W.save(out, quality=90)
