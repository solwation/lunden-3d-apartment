"""#2597: web | Unreal pairs per house (rows travel, car, cut) as JPEGs: montage.py <web dir> <unreal dir> <out dir>."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

web, unreal, out = (Path(a) for a in sys.argv[1:4])
for house in ("l", "a"):
    rows = [(Image.open(web / f"{house}-{v}-web.png").convert("RGB"), Image.open(unreal / f"{house}-{v}-unreal.png").convert("RGB"))
            for v in ("travel", "car", "cut")]
    w, h = 640, 360
    sheet = Image.new("RGB", (2 * w + 6, 3 * h + 12), "white")
    d = ImageDraw.Draw(sheet)
    for r, (a, b) in enumerate(rows):
        for c, im in enumerate((a, b)):
            sheet.paste(im.resize((w, h), Image.LANCZOS), (c * (w + 6), r * (h + 6)))
            d.text((c * (w + 6) + 8, r * (h + 6) + 6), ("webb", "Unreal")[c], fill=(255, 0, 255))
    sheet.save(out / f"hus-{house}-web-vs-unreal.jpg", quality=88)
    print(out / f"hus-{house}-web-vs-unreal.jpg")
