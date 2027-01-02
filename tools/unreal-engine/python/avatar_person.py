"""#3530: the rules and shader code of Foundry's shared person (tools/unreal-engine/avatar-person.mjs, avatar-person.json, and what it wears:
avatar-person-pieces.mjs, avatar-person-pieces.json), without Unreal: which morph targets, pieces and colours a look's fields give, and the
skin's colour as Foundry paints it (src/realism-foundry-3d/people.js).
Imported by build_avatar_person.py and tests/avatar_person_test.py."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "avatar-person.json"
PIECES = DATA.with_name("avatar-person-pieces.json")


def load(path=DATA):
    return json.loads(path.read_text(encoding="utf-8"))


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


def fits(boxes, fields):
    """As BPC_LundenLook ChoosePieces reads the earlier figure's pieces: one box of field values holds."""
    return any(all(fields[k] in values for k, values in box.items()) for box in boxes)


def mix(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


def wear(bodies, data, fields):
    """What a look gives (avatar-person-rules.mjs wear): {figure, lacks} for one that keeps the earlier figure, else {figure, pieces, morphs,
    rise, skin, eyes, cloth, hair} with the parameters of M_LundenPersonSkin, M_LundenPersonEyes, M_LundenLook and M_LundenHair."""
    figure = figure_of(fields["gender"], fields["child"])
    lacks = [r["name"] for r in data["lacks"] if fits(r["any"], fields) or r.get("over") and fields["child"] and fields["height"] > r["over"]]
    if lacks:
        return {"figure": figure, "lacks": lacks}
    body, palette = bodies["figures"][figure], bodies["palette"]
    meshes = {(p["kind"], p["name"]): p["mesh"] for p in data["pieces"] if p["figure"] == figure}
    worn = [w for w in data["wears"] if fits(w["any"], fields) and (w["kind"], w["name"]) in meshes]
    morphs = weights({**body, "sliders": body["sliders"] + data["sliders"]}, fields)
    morphs.update({m: 1 for w in worn for m in w.get("morphs", ())})
    paint, child = data["makeup"], fields["child"]
    mascara = 0 if child else paint["mascara"][fields["eyeMakeup"]]
    if mascara:
        morphs["mascara"] = 1
    socks = fields["socks"] if any(w["kind"] == "socks" for w in worn) else 0
    stubble = not fields["child"] and fields["beardCut"] == 1
    beard = next((w["name"] for w in worn if w["kind"] == "beard"), "stubble" if stubble else "none")
    grey = 0 if fields["child"] else fields["grey"] / data["greySteps"]
    young, old = data["old"]
    t = min(1, max(0, (fields["years"] - young) / (old - young)))
    brow, chin, hair, skin = (palette[k][fields[f]] for k, f in (("brow", "brows"), ("brow", "beard"), ("brow", "hair"), ("skin", "skin")))
    silver = data["silver"]["picture"]
    return {"figure": figure, "pieces": [meshes[w["kind"], w["name"]] for w in worn], "morphs": morphs,
            "rise": body["rise"]["base"] + sum(w * body["rise"].get(m, 0) for m, w in morphs.items()),
            "skin": {"Skin": skin, "Brow": mix(brow, silver, 0.8 * grey), "Beard": mix(chin, silver, 0.8 * grey), "BeardPaint": data["beardPaint"][beard],
                     "Old": 0 if fields["child"] else t * t * (3 - 2 * t), "Marks": [int(fields["freckles"] == k) for k in (1, 2, 3)] + [fields["marks"]],
                     "Lips": paint["lips"][0 if child else fields["lipstick"]],
                     "Makeup": [0, 0, 0, 0] if child else [int(fields["lipstick"] > 0), paint["liner"][fields["eyeMakeup"]], paint["blush"][fields["blush"]], mascara]},
            "cloth": {"Leather": data["sockColours"][socks]},
            "eyes": {"Iris": palette["iris"][fields["eyes"]]}, "hair": {"Hair": hair, "Brow": brow, "Beard": chin, "Skin": skin, "Grey": grey ** 1.4}}


def skin_hlsl():
    """UV1 = (shade, flush). Picture = T_LundenPersonSkin_* (alpha: 1 less the painted brow's cover) and OldPicture the same at 90. BeardMask
    (T_LundenPersonBeard) times BeardPaint is the painted beard's cover. MarksMask (T_LundenPersonMarks) times Marks is how dark freckles and moles
    are, at half a step of e, with the tints of skin-map.js. MakeupMask (T_LundenPersonMakeup) times Makeup: a lipstick of the colour Lips, which
    keeps the lips' furrows (the picture's red), the liner, the blush and the mascara. Skin, Brow, Beard and Lips are linear (wear())."""
    return """float fade = 1.0 - 0.45 * dot(Skin.rgb, float3(0.21, 0.72, 0.07));
float3 tone = Skin.rgb * UV1.x * float3(1.0 + 0.05 * UV1.y, 1.0 - 1.3 * UV1.y * fade, 1.0 - 0.64 * UV1.y * fade);
float4 pic = lerp(Picture, OldPicture, saturate(Old));
float3 under = max(Skin.rgb, 0.001), brow = min(1.25, Brow.rgb / under), beard = min(1.25, Beard.rgb / under);
float4 grown = float4(BeardMask.rgb, 1.275 * (1.0 - BeardMask.a)) * BeardPaint; // (the fourth channel: 255 less 200 times its value)
float chin = max(max(grown.x, grown.y), max(grown.z, grown.w));
float3 speck = exp(-0.5 * (dot(MarksMask.rgb, Marks.rgb) * float3(0.775, 1.615, 1.892) + 1.275 * (1.0 - MarksMask.a) * Marks.a * float3(0.875, 1.395, 1.54)));
float4 made = float4(MakeupMask.rgb, 1.275 * (1.0 - MakeupMask.a)) * Makeup;
float3 face = lerp(pic.rgb, pic.r * Lips.rgb / under, made.x) * (1.0 - made.y) * (1.0 - made.w) * (1.0 + made.z * float3(0.04, -0.3, -0.21));
return tone * face * speck * lerp(float3(1.0, 1.0, 1.0), brow, 1.0 - pic.a) * lerp(float3(1.0, 1.0, 1.0), beard, saturate(chin));"""


def relief_hlsl():
    """The skin's normal map, young to old."""
    return "return normalize(lerp(Relief, OldRelief, saturate(Old)));"


def eyes_hlsl():
    """UV1 and UV2.x = the fixed part of the colour, UV2.y = the iris's share."""
    return """return (float3(UV1.x, UV1.y, UV2.x) + UV2.y * Iris.rgb) * Picture.rgb;"""


def plain_hlsl():
    return """return float3(UV1.x, UV1.y, UV2.x);"""
