"""#2478: compare the legacy (all Generated) and scoped Nanite-off capture PNGs of one probe, view by view.

    python3 compare_images.py <before dir> <after dir> [<result.json>]

Reports exact decoded RGBA equality, differing pixel count and maximum channel difference. No tolerance is applied.
"""
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageChops


def compare(a_path, b_path):
    a, b = Image.open(a_path).convert("RGBA"), Image.open(b_path).convert("RGBA")
    row = {"name": a_path.stem, "size": list(a.size), "sizeMatch": a.size == b.size,
           "sha256Before": hashlib.sha256(a_path.read_bytes()).hexdigest(),
           "sha256After": hashlib.sha256(b_path.read_bytes()).hexdigest()}
    if a.size != b.size:
        return {**row, "identical": False}
    diff = ImageChops.difference(a, b)
    bands = diff.split()
    mask = bands[0]
    for band in bands[1:]:
        mask = ImageChops.lighter(mask, band)
    hist = mask.histogram()
    differing = sum(hist[1:])
    row.update(identical=a.tobytes() == b.tobytes(), differingPixels=differing,
               differingFraction=differing / (a.size[0] * a.size[1]),
               maxChannelDiff=max(i for i, n in enumerate(hist) if n) if differing else 0)
    return row


def main(before, after, out=None):
    before, after = Path(before), Path(after)
    rows = [compare(p, after / p.name) for p in sorted(before.glob("*.png"))]
    missing = sorted({p.name for p in after.glob("*.png")} ^ {p.name for p in before.glob("*.png")})
    result = {"views": rows, "unmatchedFiles": missing,
              "allIdentical": bool(rows) and not missing and all(r["identical"] for r in rows)}
    text = json.dumps(result, indent=2) + "\n"
    if out:
        Path(out).write_text(text)
    print(text)
    return 0 if result["allIdentical"] else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
