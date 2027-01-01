"""#3530: the rules and shader code of Foundry's shared person (tools/unreal-engine/avatar-person.mjs, avatar-person.json), without Unreal:
which morph targets a look's fields give, and the skin's colour as Foundry paints it (src/realism-foundry-3d/people.js).
Imported by build_avatar_person.py and tests/avatar_person_test.py."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "avatar-person.json"


def load():
    return json.loads(DATA.read_text(encoding="utf-8"))


def figure_of(gender, child):
    return "child" if child else "woman" if gender == 1 else "man"


def weights(figure, fields, middle=4):
    """{morph: weight} for `fields` (height in cm, bodyBuild 0..8, years, the face sliders 0..8, noseForm): avatar-person-rules.mjs weightsOf."""
    out = {}
    for axis in figure["axes"]:
        at = axis["at"]
        v = min(at[-1]["v"], max(at[0]["v"], fields[axis["field"]]))
        for low, high in zip(at, at[1:]):
            if low["v"] <= v <= high["v"]:
                t = (v - low["v"]) / (high["v"] - low["v"])
                if low["morph"] and t < 1:
                    out[low["morph"]] = 1 - t
                if high["morph"] and t > 0:
                    out[high["morph"]] = t
                break
    for corner in figure["corners"]:
        a, b = (out.get(m, 0) for m in corner["of"])
        if a and b:
            out[corner["name"]] = a * b
    for slider in figure["sliders"]:
        v = fields.get(slider["field"], middle) - middle
        name = slider["min"] if v < 0 else slider["max"]
        if v and name:
            out[name] = abs(v) / middle
    nose = figure["noseForms"][fields.get("noseForm", 0)]
    if nose:
        out[nose] = 1
    return out


def skin_hlsl():
    """UV1 = (shade, flush), Picture = T_LundenPersonSkin_* (alpha: 1 less the painted brow's cover), Skin and Brow linear (avatar-person.json palette)."""
    return """float fade = 1.0 - 0.45 * dot(Skin.rgb, float3(0.21, 0.72, 0.07));
float3 tone = Skin.rgb * UV1.x * float3(1.0 + 0.05 * UV1.y, 1.0 - 1.3 * UV1.y * fade, 1.0 - 0.64 * UV1.y * fade);
float3 brow = min(1.25, Brow.rgb / max(Skin.rgb, 0.001));
return tone * Picture.rgb * lerp(float3(1.0, 1.0, 1.0), brow, 1.0 - Picture.a);"""


def eyes_hlsl():
    """UV1 and UV2.x = the fixed part of the colour, UV2.y = the iris's share."""
    return """return (float3(UV1.x, UV1.y, UV2.x) + UV2.y * Iris.rgb) * Picture.rgb;"""


def plain_hlsl():
    return """return float3(UV1.x, UV1.y, UV2.x);"""
