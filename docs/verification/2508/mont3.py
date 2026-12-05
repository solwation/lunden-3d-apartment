import sys
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 15)
out, *pairs = sys.argv[1:]
items = [(pairs[i], pairs[i + 1]) for i in range(0, len(pairs), 2)]
W = Image.new("RGB", (640 * len(items), 360))
for i, (t, p) in enumerate(items):
    im = Image.open(p).convert("RGB")
    if im.size != (640, 360): im = im.resize((640, 360), Image.LANCZOS)
    W.paste(im, (i * 640, 0)); d = ImageDraw.Draw(W); tw = d.textlength(t, font=F)
    d.rectangle([i * 640, 0, i * 640 + tw + 8, 20], fill=(0, 0, 0)); d.text((i * 640 + 4, 2), t, fill=(255, 255, 0), font=F)
W.save(out, quality=88)
