"""#3096: the courtyard's brick paving as the web draws it (tools/unreal-engine/export-court-brick.mjs bakes its canvas)."""
import hashlib
from pathlib import Path

import unreal as u

import ground_litter

SOURCE = Path(__file__).resolve().parents[1] / "court-brick" / "Colour.png"
TEXTURES = {"PaverColour": ground_litter.FOLDER + "/T_LundenCourtBrick"}
PARAMETERS = {"Roughness": 0.9}


def texture_specs():
    data = SOURCE.read_bytes()
    return {TEXTURES["PaverColour"]: (data, hashlib.sha256(data).hexdigest(), True, False, True, u.TextureCompressionSettings.TC_EDITOR_ICON)}


def base_code():
    return "return float4(Texture2DSample(PaverColour, PaverColourSampler, UV).rgb, Roughness);"
