"""#2873: smoke and sizzle of the food on a burning kettle grill (the whole chicken, a caught fish, the sausages).

The web (read from its sources here; a change fails --check and the builds that use it):
  * src/chicken.js update: once the chicken is cooked on a burning grill (done && grilling) its smoke clock is set to
    CHICKEN.smokeSeconds and it sizzles (sfx.sizzle at the bird) every 0.6 + 0.3 random s; away from a heat (neither
    grilling nor roasting) the clock runs down, and back at home in the shut fridge it stops at once. While the clock runs
    and the bird is shown, 10 soft sprites (smokeTexture white 0.9 -> 0, colour 0xb9bcc0, normal blending) each with the
    phase ph = i / 10 run k = (t / 3 + ph) % 1 at the bird + (0.04 sin(9 (k + ph)), 0.12 + 0.75 k, 0.03 cos(7 (k + ph))) m,
    0.08 + 0.22 k m wide, opacity 0.6 fade sin(pi k) with fade = min(1, clock / 4). (In the shut oven the smoke stays
    inside: roasting sets no clock. A running kitchen hood pulls it in, #194, #2341: oven_hood.py.)
  * src/fishing.js CaughtFish.cookTick: a caught fish that has cooked more than a second sizzles at itself every
    0.7 + 0.4 random s while it cooks on a lit grill or in the pan on the lit hob (not in the oven). It has no smoke.
  * src/sausages.js update: while any sausage lies on a burning grill, one sizzle at that grill every 0.9 s. No smoke.
The sizzle is the hob's own sfx.sizzle (BP_LundenHob SizzleSound, hob_audio.py). Unreal draws the random intervals with
RandomFloat (only their statistics match).

The chicken's smoke is one mesh of tiny quads (SM_LundenChickenSmoke), laid out by its material's world position offset
as the kettle's own smoke (grill_effects.py, the same material builder): BP_LundenOven (build_oven.py) moves its
unattached actor to the bird each frame and writes the custom primitive data 0 = fade. The offsets are in the world's
axes, as the web's sprites are in the scene's. #2952: it is lit translucency with SMOKE_GLOW of its unlit colour as
emission, as the kettle's smoke. Custom data 1..4: the running hood draws it, and the intake from the mesh. Not ported: the
fridge's "door shut" condition (Unreal stops the smoke as soon as the bird is back at its home spot in the fridge).

Plain `python3 grill_food_effects.py --check` checks that the transcribed web bodies are unchanged (no editor needed).
"""
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grill_effects  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
FOLDER = grill_effects.FOLDER
MATERIAL = FOLDER + "/M_LundenChickenSmoke"
MESH = FOLDER + "/SM_LundenChickenSmoke"
REACH = 130.0  # cm: the smoke's reach from the bird (0.12 + 0.75 m up and 0.3 m wide at the top)
# (min, span) s: the web's sizzle intervals, min + span x Math.random()
CHICKEN_SIZZLE = (0.6, 0.3)
FISH_SIZZLE = (0.7, 0.4)
FISH_SIZZLE_AFTER = 1.0  # s of cooking (CaughtFish.cook > 1) before a fish sizzles
SAUSAGE_SIZZLE = 0.9
# The web bodies the numbers above and below are transcribed from (sha256 of the text, LF).
TRANSCRIBED = {
    "src/chicken.js smoke (constructor)": "13d49fd152b4da6dec47dd7605c254eca3fd074d0c24d78ef0e28f554a1626b7",
    "src/chicken.js smoke and sizzle (update)": "9e1a1b017e84edd4110eb6817ea663e84ca73fde2e18de761b3e8ff12c8a9df9",
    "src/fishing.js sizzle (cookTick)": "ce5341d2f86ca10201149dd9ee92ea8879e90de47df54b8c73629389e8f3b1c4",
    "src/sausages.js sizzle (update)": "cf5054fc6edd3be05a960daf016c9c74d2bb3835bdaaba7e59fcec19138e8ac4",
}


def _read(rel):
    return (REPO / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def bodies():
    body = grill_effects._body
    chicken, fishing, sausages = _read("src/chicken.js"), _read("src/fishing.js"), _read("src/sausages.js")
    return {
        "src/chicken.js smoke (constructor)": body(chicken, "    const mat = new THREE.SpriteMaterial({ map: smokeTexture()",
                                                  "      return s;\n    });\n", "the chicken's smoke sprites"),
        "src/chicken.js smoke and sizzle (update)": body(chicken, "      if (this.done && grilling) {",
                                                        "s.material.opacity = 0.6 * fade * Math.sin(Math.PI * k);\n",
                                                        "the chicken's smoke and sizzle"),
        "src/fishing.js sizzle (cookTick)": body(fishing, "    if (this.cook > 1 && h.kind !== 'oven'",
                                                 "this.sizzleT = 0.7 + Math.random() * 0.4; }\n", "the caught fish's sizzle"),
        "src/sausages.js sizzle (update)": body(sausages, "    if (sizzling && (this.sizzle -= dt) <= 0)",
                                                "this.sizzle = 0.9; }\n", "the sausages' sizzle"),
    }


def digests():
    return {name: hashlib.sha256(text.encode()).hexdigest() for name, text in bodies().items()}


def stale():
    have = digests()
    return [name for name, want in TRANSCRIBED.items() if have[name] != want]


def smoke_seconds():
    """CHICKEN.smokeSeconds (src/config.js): how long the smoke lingers after the grill."""
    found = re.search(r"export const CHICKEN = \{[^\n]*?\bsmokeSeconds: ([\d.]+)", _read("src/config.js"))
    if not found:
        raise RuntimeError("grill_food_effects: CHICKEN.smokeSeconds not found in src/config.js")
    return float(found.group(1))


def spec():
    """The web's numbers (cm, s): part of BP_LundenOven's signature (this file is one of its sources) and the assets' stamp."""
    count = re.search(r"this\.smoke = \[\.\.\.Array\((\d+)\)\]", _read("src/chicken.js"))
    if not count:
        raise RuntimeError("grill_food_effects: the chicken's smoke count not found in src/chicken.js")
    return {
        "smoke": {"count": int(count.group(1)), "period": 3.0, "wobble": [4.0, 3.0], "base": 12.0, "rise": 75.0,
                  "size": [8.0, 22.0], "drawnSize": 12.0, "opacity": 0.6, "centre": 0.9, "colour": 0xb9bcc0, "glow": grill_effects.SMOKE_GLOW,
                  "seconds": smoke_seconds(), "fade": 4.0},
        "sizzle": {"chicken": CHICKEN_SIZZLE, "fish": FISH_SIZZLE, "fishAfter": FISH_SIZZLE_AFTER, "sausage": SAUSAGE_SIZZLE},
        "reach": REACH,
    }


# the web's offset: x sin(9 (k + ph)) 4 cm, z up 12 + 75 k cm, the other side cos(7 (k + ph)) 3 cm
SMOKE_CENTRE = grill_effects.SMOKE_CORE + r"""
float3 at = float3(sin((p + ph) * 9.0) * WobbleX, cos((p + ph) * 7.0) * WobbleY, Base + Rise * p);
return lerp(at, float3(InX, InY, InZ), Drawn * p * p);
"""
# #2341: a running kitchen hood pulls the smoke up and in, thinner (src/chicken.js `drawn`: 0.08 + 0.12 k m, not 0.22 k)
SMOKE_SIZE = grill_effects.SMOKE_CORE.replace("Size1 * p", "lerp(Size1, DrawnSize1, Drawn) * p")


def _key():
    return hashlib.sha256((Path(__file__).read_text(encoding="utf-8").replace("\r\n", "\n") +
                           json.dumps(spec(), sort_keys=True)).encode()).hexdigest()


def build_assets():
    """M_/SM_LundenChickenSmoke; returns the mesh."""
    if stale():
        raise RuntimeError("grill_food_effects: the web's food smoke or sizzle changed (" + ", ".join(stale()) +
                           "); transcribe it again and update TRANSCRIBED")
    from coffee_steam import _mesh
    sm = spec()["smoke"]
    key = _key()
    pins = {"K": ("data", 0), "Count": ("const", sm["count"]), "Period": ("const", sm["period"]),
            "WobbleX": ("const", sm["wobble"][0]), "WobbleY": ("const", sm["wobble"][1]), "Base": ("const", sm["base"]),
            "Rise": ("const", sm["rise"]), "Size0": ("const", sm["size"][0]), "Size1": ("const", sm["size"][1]),
            "Opacity": ("const", sm["opacity"]), "Centre": ("const", sm["centre"]),
            "DrawnSize1": ("const", sm["drawnSize"]), "Drawn": ("data", 1),
            "InX": ("data", 2), "InY": ("data", 3), "InZ": ("data", 4)}
    mat = grill_effects._material(MATERIAL, key, "Lunden chicken smoke (chicken.js update)", SMOKE_CENTRE,
                                  SMOKE_SIZE, pins, True, sm["colour"], sm["glow"],
                                  alpha_code=grill_effects.SMOKE_OPACITY)
    # symmetric: the shader's ObjectPositionWS is the bounds' centre, so it stays the mesh's pivot (the bird) only so
    return _mesh(MESH, key, grill_effects._quads(sm["count"]), mat, ((REACH,) * 3, (REACH,) * 3))


if __name__ == "__main__" and "--check" in sys.argv:
    gone = stale()
    if gone:
        print("grill_food_effects: transcribe again:", ", ".join(gone), json.dumps(digests(), indent=1))
        sys.exit(1)
    print("grill_food_effects: web bodies unchanged", json.dumps(spec()))
