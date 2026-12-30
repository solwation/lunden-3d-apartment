"""#2993, #2999: compare the joint probes corresponding to the matched captures.

python3 compare-social-poses.py <web screenshot directory> <Saved/AvatarLifeCapture>
"""
import json
import math
from pathlib import Path
import sys


def compare(web, unreal):
    def pair(name):
        return [json.loads((folder / f"{prefix}-{name}.json").read_text(encoding="utf-8"))
                for folder, prefix in ((web, "web"), (unreal, "unreal"))]

    def angle(a, b):
        cosine = sum(x*y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b))
        return math.degrees(math.acos(max(-1, min(1, cosine))))

    still, standing = pair("standing")
    wave, waving = pair("wave")
    hug, hugging = pair("hug")
    depth = still["shoulderL"][1] - still["shoulderR"][1]
    # Compare direction AND roll. A straight wrist alone could face the wrong way.
    checks = {
        "finger axis (degrees)": (angle(wave["fingers"], waving["fingers"]), 4),
        "palm normal (degrees)": (angle(wave["palm"], waving["palm"]), 4),
        "wrist (cm)": (math.dist(wave["handR"], waving["handR"]), 4),
        "shoulder depth difference (cm)": (max(abs(v - depth) for v in standing["shoulderDepth"]), 1),
        "neck gap (cm)": (abs(hug["neckGap"] - hugging["neckGap"]), 2),
        "head gap (cm)": (abs(hug["headGap"] - hugging["headGap"]), 2),
    }
    for key, (error, limit) in checks.items():
        print(f"{key}: difference {error:.3f} (limit {limit})")
    return all(error <= limit for error, limit in checks.values())


if __name__ == "__main__":
    raise SystemExit(0 if compare(*map(Path, sys.argv[1:])) else 1)
