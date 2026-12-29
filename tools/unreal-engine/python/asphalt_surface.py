"""#2843: source aggregate for asphalt and repair patches before litter, frost, snow and rain."""
import hashlib
import json
from pathlib import Path

import unreal as u

import ground_litter

SOURCE = Path(__file__).resolve().parents[1] / "asphalt-textures"
PROFILE = json.loads((SOURCE / "profile.json").read_text(encoding="utf-8"))
TEXTURES = {"AggregateColour": ground_litter.FOLDER + "/T_LundenAsphaltColour",
            "AggregateSurface": ground_litter.FOLDER + "/T_LundenAsphaltSurface"}


def texture_specs():
    specs = {}
    for pin, path in TEXTURES.items():
        colour = pin == "AggregateColour"
        data = (SOURCE / ("Colour.png" if colour else "Surface.png")).read_bytes()
        # The source PNGs are checked pixel-for-pixel by export-asphalt-textures.mjs --check.
        # Colour quantization in a 4x4 compression block is visible at this scale. Keep both maps' source precision.
        compression = u.TextureCompressionSettings.TC_EDITOR_ICON
        specs[path] = (data, hashlib.sha256(data).hexdigest(), colour, False, True, compression)
    return specs


def base_code():
    p = PROFILE
    x, y, z, w = p["broadScale"]
    return f"""float2 uv = UV / {p['tile']};
float3 stones = Texture2DSample(AggregateColour, AggregateColourSampler, uv).rgb;
float roughness = Texture2DSample(AggregateSurface, AggregateSurfaceSampler, uv).g;
float broad = sin(dot(UV, float2({x}, {y}))) * sin(dot(UV, float2({z}, {w})) + 1.7);
float tone = lerp(1.0 + {p['broadStrength']} * broad, {p['patchTone']}, AsphaltPatch);
return float4(stones * tone, roughness * lerp(1.0, {p['patchRoughness']}, AsphaltPatch));"""
