"""#2460: source emissive radiance at the game's locked exposure, independent of Unreal.

Always derive from the source descriptor, never multiply an existing imported override:
Interchange may already have folded intensity into the factor or its separate strength.
Curtains and Basic/unlit labels have their own graphs/controllers and are not entries here.
"""
import ast
import hashlib
import math
import re
import struct
from pathlib import Path

from river_material import display_gain


def signature():
    """Conversion inputs, shared byte-for-byte with check-import.mjs; independent of Unreal."""
    folder = Path(__file__).parent
    lines = []
    for name in ("emissive_import.py", "river_material.py"):
        digest = hashlib.sha256((folder / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        lines.append(f"{digest}  tools/unreal-engine/python/{name}\n")
    tree = ast.parse((folder / "build_lighting.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "EXPOSURE_BIAS" for t in node.targets):
            bias = float(ast.literal_eval(node.value))
            if not math.isfinite(bias):
                raise ValueError("Invalid locked exposure")
            lines.append("exposureBiasFloat64BE=" + struct.pack(">d", bias).hex() + "\n")
            return hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    raise ValueError("Missing locked exposure")


def values(materials):
    result = {}
    gain = display_gain()
    for key, row in materials.items():
        colour = row.get("emissive")
        if not colour or row.get("unlit"):
            continue
        if not isinstance(colour, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", colour):
            raise ValueError(f"{key}: invalid source emissive colour {colour!r}")
        intensity = row.get("emissiveIntensity")
        if (isinstance(intensity, bool) or not isinstance(intensity, (int, float))
                or not math.isfinite(intensity) or intensity < 0):
            raise ValueError(f"{key}: missing or invalid source emissiveIntensity")
        def linear(text):
            value = int(text, 16) / 255
            return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        scale = intensity * gain
        result[key] = tuple(linear(colour[i:i + 2]) * scale for i in (1, 3, 5))
    return result
