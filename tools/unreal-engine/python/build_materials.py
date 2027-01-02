"""Lunden (#2282): build the hand-made surface materials that tools/unreal-engine/material-map.json lists.

Every entry under `materials` becomes one asset in /Game/Lunden/Materials/:
  - "graph": "constant"  a material with constant base colour, roughness and metallic (M_LundenWallPaint, M_LundenCollision);
  - "graph": "surface"   the plain opaque master M_LundenSurface (vector BaseColor, scalars Roughness and Metallic);
  - "graph": "tiled"     the procedural master M_LundenTiled: tiles, slabs, planks, boards, bricks and fine aggregate
                         drawn in UV metres by one Custom HLSL node (the export keeps the web's metre UVs, but its
                         canvas textures do not travel, so the pattern is rebuilt here from the web's sizes and colours);
  - "graph": "screen-wall" (#2443): the original screen-wall colour and scalar roughness maps on normalized UV0,
                         preserving the cream rail/end-post mask and horizontal-repeat/vertical-clamp wrapping;
  - "graph": "glass"     the translucent glazing master M_LundenGlass;
  - "graph": "grass"     the lawn master M_LundenGrass (#2308): src/grass.js's detail map rebuilt procedurally in UV
                         metres (a grey ground with short random blade strokes, tinted by the lawn's colour);
  - "graph": "gravel"    the gravel master M_LundenGravel (#2433): src/gravelsurface.js's stone map (exported, as
                         T_LundenGravelColour / T_LundenGravelSurface) in world-metre UVs times the colour and vertex colour;
  - "litter": <kind>     (#2433, grass and gravel) the fallen autumn leaves of src/leaflitter.js after the surface's own
                         colour, by MPC_LundenVegetation.Month, from the exported density map T_LundenLeafLitter
                         (ground_litter.py; the textures are imported from measurements.json before the masters);
  - "graph": "gltf-vertex-color"  (#2321) a copy of Interchange's glTF master `from` (M_Default, M_Unlit) whose `output`
                         (BaseColor, or EmissiveColor for the unlit master) is multiplied by the vertex colour: the
                         importer re-parents every vertex-coloured key's instance onto it (material-map.json `vertexColor`);
  - "graph": "baked-light"  (#2431) an unlit master for the stairwells' MeshBasicMaterial walls (src/core.js,
                         src/corehouse.js): the web bakes its hall lamps into the vertex colours and draws them unlit, so
                         the glazed entrances glow at night. Emissive = vertex colour x the display gain (river_material
                         .display_gain, 2^-EXPOSURE_BIAS) x `color` x (emergency + (1 - emergency) x PowerAvailable);
                         with `opacity` it is translucent (a transparent pane: colour x opacity over the scene).
                         Built under /Game/Lunden/Generated/ by import_world.py itself (no versioned asset, no LFS lock);
  - "graph": "gltf-surface-forward"  (#2440/#2459) a copy of Interchange's glTF master `from` using Surface
                         ForwardShading. The importer assigns it to the standard lit alpha-blended glTF instances
                         (material-map.json `gltfTranslucency`). Generated like the baked-light masters; the common
                         master's emissive adds the game's diffuse light (#2810, translucent_light.MASTERS);
  - "graph": "gltf-mirror-tint"  (#2490) a copy of Interchange's glTF master `from` for a tinted mirror's opaque tint
                         (`mirrorTint`: lit tint x alpha x the tint gain plus (1 - alpha) x the reflector colour x the reflected
                         room's level by MPC_LundenWeather.Daylight as emissive; Specular 0). #3111: with `Live` 1 (set by
                         BP_LundenMirror while this glass is the one in use) the emissive is (1 - alpha) x the live picture
                         (`Reflection`, as M_LundenMirror) under the web reflector's overlay colour. Generated like the forward copies;
  - "graph": "gltf-frost"  (#2792) a copy of Interchange's glTF master `from` (M_Default, or the project's vertex-colour
                         copy of it) with the #2610 frost step of kind `frost` (car, glass, wood) on its BaseColor and
                         Roughness and its Metallic lerped to 0 by the frost amount: the parked cars' paint and glass and the
                         benches, whose instances import_world.py re-parents onto it (`instanceOverrides`). Generated like the
                         forward copies;
  - "graph": "gltf-snowcap"  (#2783) a copy of a glTF master `from` with the thin snow cap (src/snowcap.js,
                         snow_cover.cap_hlsl) on its BaseColor and Roughness and its Metallic lerped to 0 by the cap amount:
                         sills, copings, cappings, rails and benches outdoors (material-map.json `instanceOverrides`). A
                         gltf-frost entry with `"snowCap": true` runs the cap before its frost step. Generated like the
                         forward copies;
  - "graph": "gltf-wet"  (#2798) a copy of a glTF master `from` with the web's rain on its BaseColor and Roughness
                         (python/wet_surface.py LundenWet, kind = the copy's scalar parameter WetKind, default `wet`) and the
                         sky on the wet film added to its emissive (LundenWetSky x the display gain). A gltf-frost entry
                         with `"wet": <kind>` runs the same step after its frost. import_world.py re-parents the listed
                         instances onto it and sets their WetKind (material-map.json `instanceOverrides.wetKinds`).
                         Generated like the forward copies;
  - "graph": "gltf-season-snow"  (#2963) a copy of a glTF master `from` whose BaseColor, vertex colour included, turns the
                         web's snow colour `snow` (ground) while snow lies (MPC_LundenVegetation.SnowLies): the web's
                         whole-material switch registerSnow without a ground class. Generated like the forward copies;
  - "graph": "gltf-unlit-label"  (#2435) a copy of Interchange's unlit glTF master `from` (M_Unlit) whose EmissiveColor is
                         multiplied by the display gain and (PowerCut + (1 - PowerCut) x PowerAvailable), PowerCut a scalar
                         parameter (default 1): the web's unlit signs and labels with their image (MeshBasicMaterial with a
                         map). import_world.py re-parents their instances onto it and sets PowerCut from the export
                         (material-map.json `unlitLabel`); generated like the baked-light masters;
  - "parent": <master>   a MaterialInstanceConstant with the entry's `params`; `"twoSided": true` overrides the master's
                         face setting (an open wire or strip seen from inside, #2395), and `"raster": "<reason>"` is
                         stamped as Lunden.Raster, which sends every imported mesh wearing it to the raster path
                         (prepare_nanite_materials.py: Nanite simplifies millimetre wires away, #2395).
Colours are sRGB hex as the web writes them (converted to linear). Opaque materials get the Nanite usage flag and
instances a persisted Nanite usage override, so prepare_nanite_materials.py finds nothing to change (#2276). Each asset
carries the entry's `source` and `assumption` as metadata tags Lunden.Source / Lunden.Assumption (plan-material's
*guess* markers stay attached to the material) and Lunden.SpecHash: an asset whose spec hash is unchanged is skipped,
so a second run writes nothing. --force rebuilds every asset in place (paths and references stay valid).

Build the season collection with build_seasons.py before rebuilding the lawn master.
Run headless (Windows checkout; take `git lfs lock` on each Materials/*.uasset it will write first):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_materials.py [--force | --check]
Logs LUNDEN_MATERIAL <path>: created|updated|kept and finally LUNDEN_MATERIALS_OK.
"""
import hashlib
import json
import os
from pathlib import Path
import sys

import unreal

sys.path.insert(0, str(Path(__file__).parent))
import asphalt_surface  # noqa: E402
import court_brick  # noqa: E402
import backdrop_material  # noqa: E402
import ground_litter  # noqa: E402
import river_material  # noqa: E402
import collection_ids  # noqa: E402
import snow_cover  # noqa: E402
import frost_cover  # noqa: E402
import wet_ground  # noqa: E402
import wet_surface  # noqa: E402  #2798
import screen_wall  # noqa: E402
import site_glass  # noqa: E402
import stair_daylight  # noqa: E402
import translucent_light  # noqa: E402  #2810
import mirror_glass  # noqa: E402  #3111: the live picture through a tinted mirror

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
NANITE = unreal.MaterialUsage.MATUSAGE_NANITE
CALENDAR = "/Game/Lunden/Seasons/MPC_LundenVegetation"

# One cell of a pattern in UV metres: Size = (w along U, h along V). Stagger shifts each column along V by a random
# share of a cell (parquet), Bond shifts each row along U (half bond), Joint is the joint width in metres. Returns
# linear colour (rgb) and roughness (a).
TILED_GRID = r"""
float2 S = max(Size.xy, float2(0.001, 0.001));
float2 p = UV / S;
float col = floor(p.x);
p.y += Stagger * frac(sin(col * 12.9898 + 1.7) * 43758.5453);
float row = floor(p.y);
p.x += Bond * row;
float2 cell = floor(p);
float2 f = frac(p);
float2 d = min(f, 1.0 - f) * S;
float edge = min(d.x, d.y);
float hj = Joint * 0.5;
float joint = Joint > 0.0 ? 1.0 - smoothstep(hj, hj + max(hj, 0.0006), edge) : 0.0;
"""
# A screen pixel covers an area of the web's running-bond texture. Integrate the periodic face width
# over that footprint for each of the two alternating rows. The complement is the mortar coverage.
# #2393: the web draws this brick from a canvas of a few hundred px per UV unit, whose 1.5-2 px joints the canvas
# box-filters and the GPU then magnifies bilinearly. Close up that blur (TexelBlur, in UV units) shows as soft joints
# that never reach the full mortar colour. Where the source texel is larger, keep #2393's calibrated box.
# At minification, approximate the bilinear tent for resolved joints and retain a box for unresolved joints (#2428).
# BedJoint, when > 0, is the bed joint along V (the web's canvases draw 1.5 px bed and 2 px head joints).
# FilterJoint (#2497) runs the same footprint filter for a running-bond surface that is not brick (the courtyard and
# patio paving, whose web canvas draws a 1 px joint at 160 px/m): point-sampled 8 mm joints under a 1-3 cm pixel
# footprint broke into regular dark dots. It leaves out the brick's clear-day AO (the daylight term uses FilterBrick only).
BRICK_FILTER = r"""
if (max(FilterBrick, FilterJoint) > 0.5) {
    // With magnification, keep the calibrated single-box blur. At minification,
    // combine the source and pixel widths and approximate the bilinear filter's tent.
    float2 pixel = fwidth(UV);
    float filterDistance = smoothstep(0.9, 1.8, max(pixel.x, pixel.y) / max(TexelBlur, 0.0001));
    float2 footprint = lerp(max(pixel, TexelBlur), sqrt(pixel * pixel + TexelBlur * TexelBlur), filterDistance) / S;
    float2 gap = saturate(float2(Joint, BedJoint > 0.0 ? BedJoint : Joint) / S);
    float4 span = max(float4(footprint.xx, 0.5 * footprint.yy), 0.0001);
    float4 faceWidth = float4(1.0 - gap.xx, 0.5 * (1.0 - gap.yy));
    float x = frac(UV.x / S.x);
    float y = frac(0.5 * UV.y / S.y);
    float4 center = float4(x, frac(x + Bond), y, frac(y + 0.5))
                  - float4(0.5 * gap.xx, 0.25 * gap.yy);
    float4 lo = center - 0.5 * span;
    float4 hi = center + 0.5 * span;
    float4 area = (floor(hi) - floor(lo)) * faceWidth
                + min(frac(hi), faceWidth) - min(frac(lo), faceWidth);
    float4 coverage = saturate(area / span);
    struct BrickTent {
        float4 cdf(float4 q) {
            float4 ramp = saturate(1.0 - abs(q));
            return lerp(0.5 * ramp * ramp, 1.0 - 0.5 * ramp * ramp, step(0.0, q));
        }
        float4 face(float4 c, float4 width, float4 support) {
            float4 total = 0.0;
            // The tent is used only with gap/support > .5; adjacent periods suffice.
            [unroll] for (int k = -1; k <= 1; ++k) {
                total += cdf((k + width - c) / (0.5 * support))
                       - cdf((k - c) / (0.5 * support));
            }
            return saturate(total);
        }
    };
    BrickTent brickTent;
    float2 jointPixels = gap / max(footprint, 0.0001);
    float4 resolved = smoothstep(0.5, 0.8, float4(jointPixels.xx, jointPixels.yy)) * filterDistance;
    coverage = lerp(coverage, brickTent.face(center, faceWidth, span), resolved);
    joint = saturate(1.0 - dot(coverage.xy, coverage.zw));
    float2 cells = pixel / S;
    float detail = 1.0 - smoothstep(0.5, 2.0, max(cells.x, cells.y));
    Variation *= detail;
    Grain *= detail;
    HueJitter *= detail;
    SaturationJitter *= detail;
    LightnessJitter *= detail;
}
"""
# #2428: shaded-brick comparison after #2424. Apply the clear-day calibration
# through material AO, which the shared diffuse pass already reads.
BRICK_DAYLIGHT = "float clearDaylight = saturate(Daylight) * (1.0 - saturate(Overcast));"
BRICK_DAY = "lerp(1.0, 0.84, saturate(FilterBrick) * clearDaylight)"  # guess from the locked day views
# Asphalt and paving kept the day term in their fingerprints even though they omit the AO
# node. Preserve that input for existing assets. Only the tiled master reads NightDiffuse.
BRICK_DAY_AO = f"{BRICK_DAYLIGHT}\nreturn {BRICK_DAY};"
BRICK_AO = f"""{BRICK_DAYLIGHT}
float dayAO = {BRICK_DAY};
return dayAO * lerp(1.0, NightDiffuse, saturate(Night));"""
BRICK_WEATHER = ("Daylight", "Overcast", "Night")


# #2427: HueJitter, SaturationJitter and LightnessJitter are the full ranges of the web canvases' per-brick
# THREE.Color.offsetHSL((rand - 0.5) * range, ...) (src/exterior.js brickTexture, src/surroundings.js facadeTexture and
# brickCourses). three.js offsets the HSL of the linear (working-space) colour, and the face colour is linear here too,
# so each cell draws from the same distribution as the canvas's bricks (its linear mean stays the face colour). The
# block runs after the face line of TILED_FINISH (tiled_code), so the other materials' spec hashes stay unchanged.
TILED_FACE = "float3 face = Color.rgb * saturate(1.0 + Variation * (h * 2.0 - 1.0));\n"
TILED_HSL = r"""if (HueJitter + SaturationJitter + LightnessJitter > 0.0) {
    float mx = max(face.r, max(face.g, face.b));
    float mn = min(face.r, min(face.g, face.b));
    float dc = mx - mn;
    float hl = 0.5 * (mx + mn);
    float hs = dc > 0.0 ? (hl <= 0.5 ? dc / (mx + mn) : dc / (2.0 - mx - mn)) : 0.0;
    float hh = 0.0;
    if (dc > 0.0) {
        if (mx == face.r) hh = (face.g - face.b) / dc + (face.g < face.b ? 6.0 : 0.0);
        else if (mx == face.g) hh = (face.b - face.r) / dc + 2.0;
        else hh = (face.r - face.g) / dc + 4.0;
        hh /= 6.0;
    }
    float3 jit = frac(sin(float3(dot(cell, float2(269.5, 183.3)), dot(cell, float2(419.2, 371.9)), dot(cell, float2(61.7, 97.3)))) * 43758.5453) - 0.5;
    hh = frac(hh + HueJitter * jit.x);
    hs = saturate(hs + SaturationJitter * jit.y);
    hl = saturate(hl + LightnessJitter * jit.z);
    float hi = hl <= 0.5 ? hl * (1.0 + hs) : hl + hs - hl * hs;
    float lo = 2.0 * hl - hi;
    float3 t = frac(hh + float3(1.0 / 3.0, 0.0, -1.0 / 3.0));
    float3 rise = lo + (hi - lo) * 6.0 * t;
    float3 fall = lo + (hi - lo) * 6.0 * (2.0 / 3.0 - t);
    face = lerp(lerp(lerp(rise, hi, step(1.0 / 6.0, t)), fall, step(0.5, t)), lo, step(2.0 / 3.0, t));
}
"""
# #3096: the roofs' seam (src/roofsurface.js roofMapPixels). The web's roof has no bump map: what reads as a raised seam between
# the strips is three texels of the colour map, a shadow (-56 of 206), a light lip (+32) and a faint back (-14), that the graphics card
# blends into each other. SeamTexels is the map's texels per UV unit (ROOF_SURFACE.size); 0 leaves the seam out. A pixel wider than
# a texel spreads each of the three over itself, so a far roof keeps the seam's mean and does not flicker.
TILED_SEAM = r"""if (SeamTexels > 0.0) {
    float strip = S.x * SeamTexels;
    float3 off = frac(UV.x / S.x) * strip - float3(0.5, 1.5, -0.5);
    off = abs(off - strip * round(off / strip));
    float reach = max(1.0, fwidth(UV.x) * SeamTexels);
    float grey = 1.0 + dot(saturate(1.0 - off / reach) / reach, float3(-56.0, 32.0, -14.0)) / 206.0;
    face *= pow(max(grey, 0.0), 2.2);
}
"""
TILED_FINISH = r"""float h = frac(sin(dot(cell, float2(127.1, 311.7))) * 43758.5453);
float3 face = Color.rgb * saturate(1.0 + Variation * (h * 2.0 - 1.0));
float g = sin(UV.x * 210.0 + sin(UV.y * 6.0 + h * 40.0) * 2.0 + h * 17.0);
face *= 1.0 + Grain * g;
return float4(lerp(face, JointColor.rgb, joint), lerp(Roughness, JointRoughness, joint));
"""
# #2308: src/grass.js grassTexture in UV metres (the lawns keep the web's metre UVs, grassUV). The ground is grey
# Ground.x - noise * Ground.y (sRGB levels); blade strokes, one per Cell (m) with a random angle, length within
# BladeLength (m) and grey within BladeRange, StrokeWidth (m) wide; blue is tinted by StrawTint / BladeTint as on the
# canvas. The map multiplies the lawn's Color (and the vertex colour by VertexColorWeight), as three.js multiplies
# map and colour. Strokes fade into their mean where a cell spans less than about two pixels (no shimmer far away).
# Soft drier / lusher patches as src/grassdetail.js applyGrassPatches: a value-noise field (PatchCells lattices per Tile
# m, equal weights) times PatchContrast, shaped s * |s|^0.3, multiplies the linear colour by 1 + dry * Dry - lush * Lush.
# Tussocks as GRASS.tufts: TuftCount per Tile, one per cell at a random place with a radius within TuftRadius (m), each a
# soft dark base (TuftShade) as the canvas's radial gradient (its blades are left to the stroke layer).
GRASS_HLSL = r"""
float2 cellSize = float2(Cell, Cell);
float2 base = floor(UV / cellSize);
float fw = max(length(ddx(UV)), length(ddy(UV)));
float blade = 0.0, bladeV = 0.0;
for (int i = -1; i <= 1; i++) {
  for (int j = -1; j <= 1; j++) {
    float2 c = base + float2(i, j);
    float3 h = frac(sin(float3(dot(c, float2(127.1, 311.7)), dot(c, float2(269.5, 183.3)), dot(c, float2(419.2, 371.9)))) * 43758.5453);
    float2 a = (c + h.xy) * cellSize;
    float ang = h.z * 6.2831853;
    float len = lerp(BladeLength.x, BladeLength.y, frac(h.x * 7.13 + h.y * 3.17));
    float2 b = a + float2(cos(ang), sin(ang)) * len;
    float2 pa = UV - a, ba = b - a;
    float t = saturate(dot(pa, ba) / max(dot(ba, ba), 1e-8));
    float d = length(pa - ba * t);
    float w = 1.0 - smoothstep(StrokeWidth * 0.5, StrokeWidth * 0.5 + fw, d);
    if (w > blade) { blade = w; bladeV = lerp(BladeRange.x, BladeRange.y, frac(h.y * 13.7 + h.z * 5.3)); }
  }
}
float n = frac(sin(dot(floor(UV / (StrokeWidth * 1.4)), float2(12.9898, 78.233))) * 43758.5453);
float groundV = Ground.x - n * Ground.y;
float meanGround = Ground.x - 0.5 * Ground.y;
float nearW = saturate(1.0 - fw / (Cell * 0.5));
float3 groundRGB = lerp(meanGround, groundV, nearW) * float3(1.0, 1.0, StrawTint);
float3 bladeRGB = bladeV * float3(1.0, 1.0, BladeTint);
float3 srgb = lerp(groundRGB, bladeRGB, blade * nearW);
float3 lin = pow(saturate(srgb), 2.2);
float field = 0.0;
for (int k = 0; k < 2; k++) {
  float cells = k == 0 ? PatchCells.x : PatchCells.y;
  float2 q = UV / Tile * cells;
  float2 q0 = floor(q), qf = frac(q);
  float2 e = qf * qf * (3.0 - 2.0 * qf);
  float o = k * 17.0;
  float v00 = frac(sin(dot(q0 + o, float2(127.1, 311.7))) * 43758.5453) * 2.0 - 1.0;
  float v10 = frac(sin(dot(q0 + float2(1, 0) + o, float2(127.1, 311.7))) * 43758.5453) * 2.0 - 1.0;
  float v01 = frac(sin(dot(q0 + float2(0, 1) + o, float2(127.1, 311.7))) * 43758.5453) * 2.0 - 1.0;
  float v11 = frac(sin(dot(q0 + float2(1, 1) + o, float2(127.1, 311.7))) * 43758.5453) * 2.0 - 1.0;
  field += 0.5 * lerp(lerp(v00, v10, e.x), lerp(v01, v11, e.x), e.y);
}
float tc = Tile / sqrt(max(TuftCount, 1.0));
float2 tb = floor(UV / tc);
float shade = 0.0;
for (int ti = -1; ti <= 1; ti++) {
  for (int tj = -1; tj <= 1; tj++) {
    float2 c = tb + float2(ti, tj);
    float3 h = frac(sin(float3(dot(c, float2(41.3, 289.1)), dot(c, float2(173.9, 61.7)), dot(c, float2(97.4, 223.3)))) * 43758.5453);
    float r = lerp(TuftRadius.x, TuftRadius.y, h.z) * 0.8;
    float d = length(UV - (c + h.xy) * tc);
    shade = max(shade, TuftShade * (1.0 - smoothstep(0.0, r, d)));
  }
}
lin *= pow(1.0 - shade, 2.2);
float sp = clamp(field * PatchContrast, -1.0, 1.0);
sp = sp * pow(abs(sp), 0.3);
lin *= 1.0 + max(0.0, -sp) * Dry.rgb - max(0.0, sp) * Lush.rgb;
float3 vc = lerp(float3(1.0, 1.0, 1.0), VertexColor.rgb, VertexColorWeight);
// src/grass.js grassMaterial: the summer lawn/roadside tint grades towards GRASS.autumn in linear space.
const float autumnMix[12] = { AUTUMN_MIX };
float3 lawn = lerp(Color.rgb, Autumn.rgb, autumnMix[clamp((int)round(Month), 1, 12) - 1]);
float3 litRGB = lin * lawn * vc;
// #2441: src/grass.js grassMaterial's river-bed variant (the site terrain): the export's COLOR_0 red is 1 - bedMud
// (src/surroundings.js), so the mud / sand tone MUSSELS.bed with its broad lighter / darker patches replaces the lawn
// where the terrain dips under Höje å's water line, interpolated up the bank as on the web; no leaves on the mud.
float grassBed = BedWeight * saturate(1.0 - VertexColor.r);
if (grassBed > 0.0) {
  float bedTone = 0.88 + 0.12 * sin(UV.x * 2.9 + sin(UV.y * 1.7)) * sin(UV.y * 3.3 - UV.x * 0.6);
  litRGB = lerp(litRGB, BedColor.rgb * bedTone, grassBed);
}
float litRough = Roughness;
"""
GRASS_SCALARS = {"Cell": 0.0334, "StrokeWidth": 0.0044, "StrawTint": 0.94, "BladeTint": 0.91, "VertexColorWeight": 0.0,
                 "Roughness": 1.0, "Tile": 1.6, "PatchContrast": 1.5, "TuftCount": 22.0, "TuftShade": 0.14, "BedWeight": 0.0}
GRASS_VECTORS = {"Color": "#609548", "Ground": (0.957, 0.094, 0.0), "BladeRange": (0.745, 0.957, 0.0),
                 "BladeLength": (0.0125, 0.0438, 0.0), "PatchCells": (8.0, 17.0, 0.0), "Dry": (0.26, 0.17, 0.02),
                 "Lush": (0.19, 0.09, 0.22), "TuftRadius": (0.044, 0.0875, 0.0), "BedColor": "#74664b"}
TILED_SCALARS = {"Joint": 0.003, "Bond": 0.0, "Stagger": 0.0, "Variation": 0.0, "Grain": 0.0, "Roughness": 0.8,
                 "JointRoughness": 0.95, "FilterBrick": 0.0, "FilterJoint": 0.0, "BedJoint": 0.0, "TexelBlur": 0.0, "HueJitter": 0.0,
                 "SaturationJitter": 0.0, "LightnessJitter": 0.0, "SeamTexels": 0.0}
TILED_VECTORS = {"Size": (0.2, 0.2, 0.0), "Color": "#ffffff", "JointColor": "#b9bbbb"}


def repo_root():
    return os.path.normpath(os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "..", ".."))


def linear(hex_text):
    """An sRGB hex colour (as the web writes it) as a linear colour."""
    v = hex_text.lstrip("#")

    def lin(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return unreal.LinearColor(lin(v[0:2]), lin(v[2:4]), lin(v[4:6]), 1.0)


def vector(value):
    if isinstance(value, str):
        return linear(value)
    x, y, z = (list(value) + [0.0, 0.0, 0.0])[:3]
    return unreal.LinearColor(float(x), float(y), float(z), 0.0)


def collection_reads(spec):
    """#2408: {collection: parameter names} the entry's graph reads through CollectionParameter expressions."""
    frost = frost_cover.NAMES if spec.get("graph") in frost_cover.MASTERS else ()  # #2610
    if spec.get("graph") == GLTF_FROST:  # #2792 (#2783: and the cap's cover; #2798: and the rain)
        return {CALENDAR: frost_cover.NAMES + (snow_cover.NAMES if spec.get("snowGround")
                                               else snow_cover.NAMES[:1] if spec.get("snowCap") else ()),
                **({river_material.WEATHER: wet_surface.WEATHER_NAMES} if spec.get("wet") else {})}
    if spec.get("graph") == GLTF_CAP:  # #2783 (#2798: and the rain)
        return {CALENDAR: snow_cover.NAMES[:1], **({river_material.WEATHER: wet_surface.WEATHER_NAMES} if spec.get("wet") else {})}
    if spec.get("graph") == GLTF_WET:  # #2798
        return {CALENDAR: ("SnowCover",), river_material.WEATHER: wet_surface.WEATHER_NAMES}
    if spec.get("graph") == GLTF_SNOW:  # #2963
        return {CALENDAR: (SNOW_LIES,)}
    if spec.get("graph") == backdrop_material.GRAPH and backdrop_material.snows(spec):  # #2331: the roofs' snow switch
        return {CALENDAR: (SNOW_LIES,)}
    if spec.get("graph") == "grass":
        return {CALENDAR: ("Month",) + snow_cover.NAMES + frost}
    if spec.get("graph") == "gravel":  # #2611: the wet step reads the weather collection too
        return {CALENDAR: ("Month",) + snow_cover.NAMES, river_material.WEATHER: wet_ground.WEATHER_NAMES}
    if spec.get("graph") == "tiled":
        weather = wet_ground.WEATHER_NAMES
        if not baked_surface(spec):
            weather = BRICK_WEATHER + tuple(n for n in weather if n not in BRICK_WEATHER)
        return {river_material.WEATHER: weather,
                CALENDAR: ("Month",) + snow_cover.NAMES + frost}
    if spec.get("graph") == "river":
        return river_material.reads(spec)
    if spec.get("graph") == site_glass.GRAPH:
        return {river_material.WEATHER: ("Night",)}
    if spec.get("graph") == "glass":
        return {river_material.WEATHER: EVENING_READS}  # #2488
    if spec.get("graph") == GLTF_FORWARD and ("opacityScale" in spec or "translucentLight" in spec):
        reads = ("Daylight",) if "opacityScale" in spec else ()
        if "translucentLight" in spec:  # #2810: the game's diffuse light, as M_LundenWindowDaylight's
            reads = tuple(dict.fromkeys(reads + tuple(translucent_light.COLLECTION.values())))
        return {river_material.WEATHER: reads}
    if spec.get("graph") == GLTF_MIRROR_TINT:
        return {river_material.WEATHER: ("Daylight",)}
    if spec.get("graph") == BAKED:
        names = ("PowerAvailable",)
        if spec.get("stairDaylight"):
            names += stair_daylight.PARAMETERS
        return {river_material.WEATHER: names}
    return {}


def baked_surface(spec):
    """The module that draws a tiled master from the web's own baked texture, or None (the procedural tiles)."""
    return asphalt_surface if spec.get("asphalt") else court_brick if spec.get("courtBrick") else None


def spec_hash(path, spec):
    parts = [path, spec, TILED_GRID + TILED_FINISH] + ([GRASS_HLSL] if spec.get("graph") == "grass" else [])  # other hashes unchanged
    if baked_surface(spec) is court_brick:
        parts.extend([court_brick.base_code(), {k: v[1] for k, v in court_brick.texture_specs().items()}])
    if spec.get("asphalt"):
        parts.extend([asphalt_surface.base_code(), {k: v[1] for k, v in asphalt_surface.texture_specs().items()}])
    if spec.get("graph") == screen_wall.GRAPH:
        parts.extend([screen_wall.hashes(), Path(screen_wall.__file__).read_text(encoding="utf-8")])
    if spec.get("graph") == "glass":
        # #2388: invalidate only the glazing master, leaving the material map/import fingerprint intact.
        parts.append({"glassLightingMode": "TLM_SURFACE_PER_PIXEL_LIGHTING"})
        parts.append({"evening": EVENING, "hlsl": EVENING_HLSL})  # #2488
    if spec.get("litter"):  # #2433: the litter / gravel code generators (the numbers are in spec["ground"])
        parts.append(Path(ground_litter.__file__).read_text(encoding="utf-8").replace("\r\n", "\n"))
    if spec.get("graph") == site_glass.GRAPH:
        parts.extend([site_glass.shader(spec), Path(site_glass.__file__).read_text(encoding="utf-8")])
    if spec.get("graph") == "river":
        parts.append(Path(river_material.__file__).read_text(encoding="utf-8"))
        parts.append(river_material.display_gain())  # #2410: follows build_lighting.EXPOSURE_BIAS
    if spec.get("graph") == "tiled":
        parts.extend((BRICK_FILTER, BRICK_DAY_AO if baked_surface(spec) else BRICK_AO, TILED_HSL, TILED_SEAM))
    if spec.get("graph") in snow_cover.MASTER_HOLD:  # #2609: the snow step after the ground code
        parts.append({"snow": snow_cover.hlsl(), "hold": snow_cover.MASTER_HOLD[spec["graph"]]})
    if spec.get("graph") in frost_cover.MASTERS:  # #2610: the frost step after the snow step
        parts.append({"frost": frost_cover.hlsl(), "kind": frost_cover.MASTERS[spec["graph"]]})
    if spec.get("graph") in wet_ground.MASTER_KIND:  # #2611: the wet step and its sky reflection last
        parts.append({"wet": wet_ground.hlsl(), "sky": wet_ground.sky_hlsl(), "kind": wet_ground.MASTER_KIND[spec["graph"]],
                      "gain": river_material.display_gain(), "ripple": wet_ground.ripple_node_hlsl()})  # #2799
    if spec.get("graph") == backdrop_material.GRAPH:
        parts.extend([backdrop_material.canvas_hash(spec), Path(backdrop_material.__file__).read_text(encoding="utf-8")])
        if backdrop_material.snows(spec):
            parts.append({"snowRoof": snow_cover.PARAMS["roof"]})  # #2331
    if spec.get("graph") == BAKED:
        parts.append(river_material.display_gain())  # follows build_lighting.EXPOSURE_BIAS, as the river (#2410)
        if spec.get("stairDaylight"):
            parts.append(stair_daylight.hlsl(spec["stairDaylight"]))
            parts.append(stair_daylight.detail_hlsl(spec["stairDaylight"]))  # #2521 (the texture by its hash in the spec)
    if spec.get("graph") == GLTF_STRAND:
        parts.extend([unreal.SystemLibrary.get_engine_version(), screen_strand_hlsl(spec["screenStrand"])])
    if spec.get("graph") == GLTF_FROST:  # #2792: the frost step of the copy's kind
        parts.extend([unreal.SystemLibrary.get_engine_version(), gltf_frost_hlsl(), {"roughnessMask": "a"}])  # #2783: alpha only
    if spec.get("graph") == GLTF_FROST and spec.get("snowGround"):  # #2784: the ground snow step of the class
        parts.append({"snowGround": snow_cover.hlsl(spec["snowGround"])})
    if spec.get("graph") in (GLTF_FROST, GLTF_CAP) and (spec.get("snowCap") or spec.get("graph") == GLTF_CAP):  # #2783
        parts.extend([unreal.SystemLibrary.get_engine_version(), snow_cover.cap_hlsl()])
    if spec.get("graph") == GLTF_SNOW:
        parts.extend([unreal.SystemLibrary.get_engine_version(), snow_cover.PARAMS[spec["snow"]]])
    if spec.get("graph") in (GLTF_FROST, GLTF_CAP, GLTF_WET) and spec.get("wet"):  # #2798: the rain step and its sky
        parts.extend([unreal.SystemLibrary.get_engine_version(), {"wet": wet_surface.hlsl(), "sky": wet_surface.sky_hlsl(),
                                                                  "gain": river_material.display_gain()}])
    if spec.get("graph") in (GLTF_VC, GLTF_LABEL, GLTF_FORWARD, GLTF_MIRROR_TINT):  # a copy of an engine material: a new engine version rebuilds it
        parts.append(unreal.SystemLibrary.get_engine_version())
    if spec.get("graph") == GLTF_LABEL:
        parts.append(river_material.display_gain())  # #2435: follows build_lighting.EXPOSURE_BIAS
    if spec.get("graph") == GLTF_FORWARD and "opacityScale" in spec:
        parts.append(gltf_opacity_hlsl(spec["opacityScale"]))
    if spec.get("graph") == GLTF_FORWARD and "crystalEdge" in spec:
        parts.append(crystal_edge_hlsl(spec["crystalEdge"]))  # #3146
    if spec.get("graph") == GLTF_FORWARD and "translucentLight" in spec:
        parts.append(translucent_light.code(spec["translucentLight"]))  # #2810
    if spec.get("graph") == GLTF_MIRROR_TINT:
        parts.append(mirror_tint_hlsl(spec["mirrorTint"]))  # follows build_lighting.EXPOSURE_BIAS through the display gain
    reads = collection_reads(spec)
    if reads:  # #2408: a collection rebuilt with new parameter GUIDs rebuilds its readers, and --check fails until then
        parts.append({"collectionIds": collection_ids.ids(reads)})
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- graphs
def scalar_param(m, name, value, x, y):
    e = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", float(value))
    return e


def vector_param(m, name, value, x, y):
    e = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", vector(value))
    return e


def constant_graph(m, spec):
    base = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 0)
    base.set_editor_property("constant", linear(spec["baseColor"]))
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for prop, key, y in ((unreal.MaterialProperty.MP_ROUGHNESS, "roughness", 200), (unreal.MaterialProperty.MP_METALLIC, "metallic", 300)):
        c = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, y)
        c.set_editor_property("r", float(spec[key]))
        mel.connect_material_property(c, "", prop)


def surface_graph(m, spec):
    mel.connect_material_property(vector_param(m, "BaseColor", "#ffffff", -400, 0), "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(scalar_param(m, "Roughness", 0.8, -400, 200), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(scalar_param(m, "Metallic", 0.0, -400, 300), "", unreal.MaterialProperty.MP_METALLIC)


def tiled_code(spec):
    if TILED_FACE not in TILED_FINISH:
        raise RuntimeError("TILED_FINISH lost its face line")
    code = (TILED_GRID + BRICK_FILTER + TILED_FINISH.replace(TILED_FACE, TILED_FACE + TILED_HSL + TILED_SEAM)).strip()
    if baked_surface(spec):
        code = baked_surface(spec).base_code()
    body, result = code.rsplit("return ", 1)
    data = ground_data(spec)
    kind = spec["litter"]
    # Reuse the web-derived scatter shader with an instance share. Its existing
    # grass and gravel callers still bake their constant shares.
    litter = ground_litter.litter_code(data, kind).split("\n", 1)[1]
    strength = f"litMonths[litM] * {ground_litter.number(data['leafLitter']['kinds'][kind])};"
    if litter.count(strength) != 1:
        raise RuntimeError("The leaf-litter density expression changed")
    return (body + "float4 tiledBase = " + result
            + "\nif (LitterShare <= 0.0) return tiledBase;"
            + "\nfloat3 litRGB = tiledBase.rgb;\nfloat litRough = tiledBase.a;\n"
            + litter.replace(strength, "litMonths[litM] * LitterShare;"))


def tiled_graph(m, spec):
    custom = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -500, 0)
    asphalt = spec.get("asphalt")
    baked = baked_surface(spec)
    vectors = {} if baked else TILED_VECTORS
    defaults = baked.PARAMETERS if baked else TILED_SCALARS
    textures = ground_textures(spec)
    names = ["UV", *(["RoadFrame"] if asphalt else []), "Month", "LitterShare", *vectors, *defaults, *GROUND_PINS, *textures]
    inputs = []
    for name in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        inputs.append(ci)
    custom.set_editor_property("inputs", inputs)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "LundenTiled")
    custom.set_editor_property("code", tiled_code(spec))
    uv = mel.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -900, -200)
    if not mel.connect_material_expressions(uv, "", custom, "UV"):
        raise RuntimeError("could not connect UV")
    if asphalt:  # #2868: the lane frame (src/streetwear.js roadFrame)
        frame = mel.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -900, -130)
        frame.set_editor_property("coordinate_index", 1)
        if not mel.connect_material_expressions(frame, "", custom, "RoadFrame"):
            raise RuntimeError("could not connect the road's lane frame")
    y = 0
    for name, value in vectors.items():
        if not mel.connect_material_expressions(vector_param(m, name, value, -900, y), "", custom, name):
            raise RuntimeError("could not connect " + name)
        y += 150
    scalars = {name: scalar_param(m, name, value, -900, y + 100 * i)
               for i, (name, value) in enumerate(defaults.items())}
    for name, node in scalars.items():
        if not mel.connect_material_expressions(node, "", custom, name):
            raise RuntimeError("could not connect " + name)
    share = scalar_param(m, "LitterShare", 0.0, -900, -310)
    if not mel.connect_material_expressions(share, "", custom, "LitterShare"):
        raise RuntimeError("could not connect the tiled litter share")
    calendar = eal.load_asset(CALENDAR)
    if not calendar:
        raise RuntimeError("Build the seasons calendar before rebuilding the tiled master")
    month = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -900, -580)
    month.set_editor_property("collection", calendar)
    month.set_editor_property("parameter_name", "Month")
    if not mel.connect_material_expressions(month, "", custom, "Month"):
        raise RuntimeError("could not connect the tiled litter month")
    ground_pins(m, custom, textures)
    if not baked:
        brick_ao(m, scalars["FilterBrick"])
    tiled_outputs(m, custom)


def brick_ao(m, filter_brick):
    weather = eal.load_asset(river_material.WEATHER)
    if not weather:
        raise RuntimeError("Run build_lighting.py before rebuilding the tiled master")
    ao = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -500, 300)
    pins = []
    for name in ("FilterBrick", "NightDiffuse", *BRICK_WEATHER):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    ao.set_editor_property("inputs", pins)
    ao.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    ao.set_editor_property("description", "LundenBrickAmbientOcclusion")
    ao.set_editor_property("code", BRICK_AO)
    if not mel.connect_material_expressions(filter_brick, "", ao, "FilterBrick"):
        raise RuntimeError("could not connect brick AO filter")
    gain = scalar_param(m, "NightDiffuse", 1.0, -1200, -630)
    if not mel.connect_material_expressions(gain, "", ao, "NightDiffuse"):
        raise RuntimeError("could not connect night diffuse response")
    for i, name in enumerate(BRICK_WEATHER):
        param = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -900, -450 + i * 100)
        param.set_editor_property("collection", weather)
        param.set_editor_property("parameter_name", name)
        if not mel.connect_material_expressions(param, "", ao, name):
            raise RuntimeError("could not connect brick AO " + name)
    if not mel.connect_material_property(ao, "", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION):
        raise RuntimeError("could not connect brick ambient occlusion")


def tiled_outputs(m, custom):
    rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, -250, 0)
    for c, on in (("r", True), ("g", True), ("b", True), ("a", False)):
        rgb.set_editor_property(c, on)
    rough = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, -250, 200)
    for c, on in (("r", False), ("g", False), ("b", False), ("a", True)):
        rough.set_editor_property(c, on)
    rgb_src = wet_step(m, frost_step(m, snow_step(m, custom, "tiled"), "tiled"), "tiled")
    mel.connect_material_expressions(rgb_src, "", rgb, "")
    mel.connect_material_expressions(rgb_src, "", rough, "")
    mel.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -250, 350)
    metal.set_editor_property("r", 0.0)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)


def ground_data(spec):
    if "ground" not in spec:
        raise RuntimeError("build_materials.main injects measurements.json's leaf-litter data before building " + spec.get("graph", "?"))
    return spec["ground"]


def grass_code(spec):
    code = GRASS_HLSL.strip().replace("AUTUMN_MIX", ", ".join(map(str, spec["autumnMix"])))
    litter = ground_litter.litter_code(ground_data(spec), spec["litter"])
    # #2441: no leaves on the river bed's mud (src/grass.js passes leafLitter the mask '1.0 - grassBed'); spliced in here so
    # ground_litter.py, part of every litter master's spec hash, and with it the gravel masters stay unchanged
    density = "litC = Texture2DSampleLevel(LitterMap, LitterMapSampler, litUV, 0.0).r"
    if litter.count(density) != 1:
        raise RuntimeError("ground_litter.litter_code changed: update the river-bed mask in build_materials.grass_code")
    return code + "\n" + litter.replace(density, density + " * (1.0 - grassBed)")


def gravel_code(spec):
    return ground_litter.gravel_code(ground_data(spec)) + "\n" + ground_litter.litter_code(ground_data(spec), spec["litter"])


GROUND_CODE = {"grass": grass_code, "gravel": gravel_code, "tiled": tiled_code}
GROUND_TEXTURES = {"grass": {"LitterMap": ground_litter.LITTER}, "tiled": {"LitterMap": ground_litter.LITTER},
                   "gravel": {"LitterMap": ground_litter.LITTER, "GravelColour": ground_litter.GRAVEL_COLOUR,
                              "GravelSurface": ground_litter.GRAVEL_SURFACE}}


def ground_textures(spec):
    textures = GROUND_TEXTURES[spec["graph"]]
    return {**textures, **baked_surface(spec).TEXTURES} if baked_surface(spec) else textures


def seasonal_ground(material, spec):
    """The saved base-colour path reads the current code, calendar and litter textures (and the #2609 snow step)."""
    shader = ground_shader(material)
    if shader is None:
        return False
    if shader.get_editor_property("code").splitlines() != GROUND_CODE[spec["graph"]](spec).splitlines():
        return False
    pins = dict(zip(mel.get_material_expression_input_names(shader), mel.get_inputs_for_material_expression(material, shader)))
    for name, path in ground_textures(spec).items():
        tex = pins.get(name)
        if not isinstance(tex, unreal.MaterialExpressionTextureObject) or not tex.get_editor_property("texture") \
                or tex.get_editor_property("texture").get_path_name().split(".")[0] != path:
            return False
    if not isinstance(pins.get("WorldCm"), unreal.MaterialExpressionWorldPosition) \
            or not isinstance(pins.get("Normal"), unreal.MaterialExpressionVertexNormalWS):
        return False
    month = pins.get("Month")
    calendar = eal.load_asset(CALENDAR)
    if not (calendar is not None and isinstance(month, unreal.MaterialExpressionCollectionParameter)
            and month.get_editor_property("collection") == calendar
            and str(month.get_editor_property("parameter_name")) == "Month"):
        return False
    if spec["graph"] == "tiled":
        share = pins.get("LitterShare")
        return (isinstance(share, unreal.MaterialExpressionScalarParameter)
                and str(share.get_editor_property("parameter_name")) == "LitterShare"
                and share.get_editor_property("default_value") == 0.0)
    return spec["graph"] != "grass" or seasonal_grass(material, spec)


def seasonal_grass(material, spec):
    """Check the saved base-colour path. UE resolves the collection parameter's GUID to its name on load."""
    shader = ground_shader(material)
    if shader is None:
        return False
    if shader.get_editor_property("code").splitlines() != grass_code(spec).splitlines():
        return False
    pins = dict(zip(mel.get_material_expression_input_names(shader), mel.get_inputs_for_material_expression(material, shader)))
    month, autumn = pins.get("Month"), pins.get("Autumn")
    calendar = eal.load_asset(CALENDAR)
    return (calendar is not None and isinstance(month, unreal.MaterialExpressionCollectionParameter)
            and month.get_editor_property("collection") == calendar
            and str(month.get_editor_property("parameter_name")) == "Month"
            and isinstance(autumn, unreal.MaterialExpressionVectorParameter)
            and str(autumn.get_editor_property("parameter_name")) == "Autumn")


GROUND_PINS = ["WorldCm", "Normal"]


def snow_step(m, custom, graph):
    """#2609: the LundenSnow Custom node (python/snow_cover.py) between a ground master's own node and its outputs."""
    snow = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -350, 500)
    pins = []
    for name in snow_cover.INPUTS:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    snow.set_editor_property("inputs", pins)
    snow.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    snow.set_editor_property("description", snow_cover.DESCRIPTION)
    snow.set_editor_property("code", snow_cover.hlsl())
    calendar = eal.load_asset(CALENDAR)
    sources = {"Base": custom,
               "WorldCm": mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -700, 600),
               "Normal": mel.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -700, 660),
               "SnowHold": scalar_param(m, "SnowHold", snow_cover.MASTER_HOLD[graph], -700, 900),
               "SnowRoof": scalar_param(m, "SnowRoof", 0.0, -700, 1000),
               "SnowCap": scalar_param(m, "SnowCap", 0.0, -700, 1200),  # #2783: the thin cap instead (brick copings, sills)
               "SnowWhole": scalar_param(m, "SnowWhole", 0.0, -700, 1300),  # #2784: the whole-material switch to the ground snow
               "ShelterMap": mel.create_material_expression(m, unreal.MaterialExpressionTextureObject, -700, 1100)}  # #2782
    shelter = eal.load_asset(snow_cover.SHELTER)
    if not isinstance(shelter, unreal.Texture2D):
        raise RuntimeError(f"{snow_cover.SHELTER} is missing: build_materials.main imports it from measurements.json first")
    sources["ShelterMap"].set_editor_property("texture", shelter)
    sources["ShelterMap"].set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    for i, name in enumerate(snow_cover.NAMES):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -700, 720 + 90 * i)
        node.set_editor_property("collection", calendar)
        node.set_editor_property("parameter_name", name)
        sources[name] = node
    for name, node in sources.items():
        if not mel.connect_material_expressions(node, "", snow, name):
            raise RuntimeError("could not connect the snow step's " + name)
    return snow


def frost_step(m, snow, graph):
    """#2610: the LundenFrost Custom node (python/frost_cover.py) after the snow step; Kind 1 grass, 2 roof (tiled: SnowRoof × 2)."""
    frost = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -200, 500)
    pins = []
    for name in frost_cover.INPUTS:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    frost.set_editor_property("inputs", pins)
    frost.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    frost.set_editor_property("description", frost_cover.DESCRIPTION)
    frost.set_editor_property("code", frost_cover.hlsl())
    snow_pins = dict(zip(mel.get_material_expression_input_names(snow), mel.get_inputs_for_material_expression(m, snow)))
    if frost_cover.MASTERS[graph] == "roof":
        kind = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -400, 1100)
        kind.set_editor_property("const_b", 2.0)
        mel.connect_material_expressions(snow_pins["SnowRoof"], "", kind, "A")
    else:
        kind = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 1100)
        kind.set_editor_property("r", float(frost_cover.KINDS.index(frost_cover.MASTERS[graph]) + 1))
    cover = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -400, 1200)
    cover.set_editor_property("collection", eal.load_asset(CALENDAR))
    cover.set_editor_property("parameter_name", frost_cover.NAMES[0])
    sources = {"Base": snow, "WorldCm": snow_pins["WorldCm"], "Normal": snow_pins["Normal"], "FrostCover": cover, "Kind": kind}
    for name, node in sources.items():
        if not mel.connect_material_expressions(node, "", frost, name):
            raise RuntimeError("could not connect the frost step's " + name)
    return frost


def frost_ok(material, frost):
    """The saved LundenFrost node: current code, the collection's FrostCover and a kind; returns its snow node or None."""
    if frost.get_editor_property("code").splitlines() != frost_cover.hlsl().splitlines():
        return None
    pins = dict(zip(mel.get_material_expression_input_names(frost), mel.get_inputs_for_material_expression(material, frost)))
    cover = pins.get("FrostCover")
    if not (isinstance(cover, unreal.MaterialExpressionCollectionParameter) and cover.get_editor_property("collection") == eal.load_asset(CALENDAR)
            and str(cover.get_editor_property("parameter_name")) == frost_cover.NAMES[0]):
        return None
    if not isinstance(pins.get("Kind"), (unreal.MaterialExpressionConstant, unreal.MaterialExpressionMultiply)):
        return None
    snow = pins.get("Base")
    return snow if isinstance(snow, unreal.MaterialExpressionCustom) else None


def wet_step(m, before, graph):
    """#2611: the LundenWet Custom node (python/wet_ground.py) after the snow / frost step, and LundenWetSky × the display gain
    on the emissive colour. Returns the wet node (rgb + roughness)."""
    weather, calendar = eal.load_asset(river_material.WEATHER), eal.load_asset(CALENDAR)
    if not weather or not calendar:
        raise RuntimeError("Run build_lighting.py and build_seasons.py before building the wet step")

    def custom(description, code, names, out, y):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -100, y)
        pins = []
        for name in names:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        node.set_editor_property("inputs", pins)
        node.set_editor_property("output_type", out)
        node.set_editor_property("description", description)
        node.set_editor_property("code", code)
        return node

    def param(collection, name, y):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -500, y)
        node.set_editor_property("collection", collection)
        node.set_editor_property("parameter_name", name)
        return node

    wet = custom(wet_ground.DESCRIPTION, wet_ground.hlsl(), wet_ground.INPUTS, unreal.CustomMaterialOutputType.CMOT_FLOAT4, 700)
    sky = custom(wet_ground.SKY_DESCRIPTION, wet_ground.sky_hlsl(), wet_ground.SKY_INPUTS, unreal.CustomMaterialOutputType.CMOT_FLOAT3, 1000)
    # #2799: the rain rings and splashes bend the normal: the material's (lit) and the one LundenWetSky reflects the sky in
    ripple = custom(wet_ground.RIPPLE_DESCRIPTION, wet_ground.ripple_node_hlsl(), wet_ground.RIPPLE_INPUTS,
                    unreal.CustomMaterialOutputType.CMOT_FLOAT3, 1300)
    sources = {"Base": before,
               "WorldCm": mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -500, 1400),
               "Normal": mel.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -500, 1460),
               "WetKind": scalar_param(m, "WetKind", wet_ground.MASTER_KIND[graph], -500, 1520),
               "SnowCover": param(calendar, "SnowCover", 1600),
               "EyeVector": mel.create_material_expression(m, unreal.MaterialExpressionCameraVectorWS, -500, 1680),
               "EyeCm": mel.create_material_expression(m, unreal.MaterialExpressionCameraPositionWS, -500, 2160)}
    # #2799: the rain rings' clock, real seconds wrapped as the web's uWetTime (RAIN_RIPPLES.wrap)
    clock = mel.create_material_expression(m, unreal.MaterialExpressionTime, -500, 2240)
    clock.set_editor_property("override_period", True)
    clock.set_editor_property("period", float(wet_ground.RIPPLES["wrap"]))
    sources["RainTime"] = clock
    for i, name in enumerate(("Wet", "WetPool", "SunDir", "Overcast", "Ripple")):
        sources[name] = param(weather, name, 1760 + 80 * i)
    sources["Bent"] = ripple
    for node, names in ((wet, wet_ground.INPUTS), (sky, wet_ground.SKY_INPUTS), (ripple, wet_ground.RIPPLE_INPUTS)):
        for name in names:
            if not mel.connect_material_expressions(sources[name], "", node, name):
                raise RuntimeError("could not connect the wet step's " + name)
    tangent = mel.create_material_expression(m, unreal.MaterialExpressionTransform, 150, 1300)
    tangent.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    tangent.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    if not mel.connect_material_expressions(ripple, "", tangent, "") \
            or not mel.connect_material_property(tangent, "", unreal.MaterialProperty.MP_NORMAL):
        raise RuntimeError("could not connect the rain rings' normal")
    shown = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, 150, 1000)
    shown.set_editor_property("const_b", river_material.display_gain())
    if not mel.connect_material_expressions(sky, "", shown, "A") \
            or not mel.connect_material_property(shown, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("could not connect the wet sky reflection")
    return wet


def wet_ok(material, wet):
    """The saved LundenWet node: current code, its collection inputs and the sky reflection on the emissive; returns the step
    before it or None."""
    if wet.get_editor_property("code").splitlines() != wet_ground.hlsl().splitlines():
        return None
    pins = dict(zip(mel.get_material_expression_input_names(wet), mel.get_inputs_for_material_expression(material, wet)))
    for name, path in (("Wet", river_material.WEATHER), ("WetPool", river_material.WEATHER), ("SnowCover", CALENDAR)):
        node = pins.get(name)
        if not (isinstance(node, unreal.MaterialExpressionCollectionParameter) and node.get_editor_property("collection") == eal.load_asset(path)
                and str(node.get_editor_property("parameter_name")) == name):
            return None
    if not isinstance(pins.get("WetKind"), unreal.MaterialExpressionScalarParameter):
        return None
    shown = mel.get_material_property_input_node(material, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    sky = (mel.get_inputs_for_material_expression(material, shown) or [None])[0] if isinstance(shown, unreal.MaterialExpressionMultiply) else None
    if not isinstance(sky, unreal.MaterialExpressionCustom) or sky.get_editor_property("code").splitlines() != wet_ground.sky_hlsl().splitlines() \
            or abs(shown.get_editor_property("const_b") - river_material.display_gain()) > 1e-4 * river_material.display_gain():
        return None
    tangent = mel.get_material_property_input_node(material, unreal.MaterialProperty.MP_NORMAL)  # #2799: the rain rings
    ripple = (mel.get_inputs_for_material_expression(material, tangent) or [None])[0] if isinstance(tangent, unreal.MaterialExpressionTransform) else None
    if not isinstance(ripple, unreal.MaterialExpressionCustom) or ripple.get_editor_property("code").splitlines() != wet_ground.ripple_node_hlsl().splitlines():
        return None
    before = pins.get("Base")
    return before if isinstance(before, unreal.MaterialExpressionCustom) else None


def ground_shader(material):
    """The ground master's own Custom node behind its base colour (through the #2609 snow step and, on grass and tiled,
    the #2610 frost step), or None."""
    rgb = mel.get_material_property_input_node(material, unreal.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(rgb, unreal.MaterialExpressionComponentMask):
        return None
    sources = mel.get_inputs_for_material_expression(material, rgb)
    if len(sources) != 1 or not isinstance(sources[0], unreal.MaterialExpressionCustom):
        return None
    snow = sources[0]
    if snow.get_editor_property("description") == wet_ground.DESCRIPTION:  # #2611
        snow = wet_ok(material, snow)
        if snow is None:
            return None
    if snow.get_editor_property("description") == frost_cover.DESCRIPTION:
        snow = frost_ok(material, snow)
        if snow is None:
            return None
    if snow.get_editor_property("description") != snow_cover.DESCRIPTION \
            or snow.get_editor_property("code").splitlines() != snow_cover.hlsl().splitlines():
        return None
    pins = dict(zip(mel.get_material_expression_input_names(snow), mel.get_inputs_for_material_expression(material, snow)))
    calendar = eal.load_asset(CALENDAR)
    for name in snow_cover.NAMES:
        node = pins.get(name)
        if not (isinstance(node, unreal.MaterialExpressionCollectionParameter) and node.get_editor_property("collection") == calendar
                and str(node.get_editor_property("parameter_name")) == name):
            return None
    for name in ("SnowHold", "SnowRoof", "SnowCap", "SnowWhole"):
        if not isinstance(pins.get(name), unreal.MaterialExpressionScalarParameter):
            return None
    tex = pins.get("ShelterMap")  # #2782
    if not isinstance(tex, unreal.MaterialExpressionTextureObject) or not tex.get_editor_property("texture") \
            or tex.get_editor_property("texture").get_path_name().split(".")[0] != snow_cover.SHELTER:
        return None
    base = pins.get("Base")
    return base if isinstance(base, unreal.MaterialExpressionCustom) else None


def ground_pins(m, custom, textures):
    """#2433: the litter step's inputs: world position, vertex normal and the texture objects (Month is wired by the graph)."""
    pos = mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -900, -700)
    normal = mel.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -900, -640)
    if not mel.connect_material_expressions(pos, "", custom, "WorldCm") or not mel.connect_material_expressions(normal, "", custom, "Normal"):
        raise RuntimeError("could not connect WorldCm / Normal")
    y = -1000
    for name, path in textures.items():
        tex = eal.load_asset(path)
        if not isinstance(tex, unreal.Texture2D):
            raise RuntimeError(f"{path} is missing: build_materials.main imports it from measurements.json first")
        obj = mel.create_material_expression(m, unreal.MaterialExpressionTextureObject, -900, y)
        obj.set_editor_property("texture", tex)
        if name == "AggregateSurface":
            obj.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        if not mel.connect_material_expressions(obj, "", custom, name):
            raise RuntimeError("could not connect " + name)
        y += 100


GRAVEL_SCALARS = {"VertexColorWeight": 0.0}
GRAVEL_VECTORS = {"Color": "#cfc6b2"}


def gravel_graph(m, spec):
    """#2433: src/gravelsurface.js gravelMaterial (stone map, colour / mean, vertex colour, broad tone) plus the leaf litter."""
    custom = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -500, 0)
    names = ["UV", "VertexColor", "Month"] + list(GRAVEL_VECTORS) + list(GRAVEL_SCALARS) + GROUND_PINS + list(GROUND_TEXTURES["gravel"])
    inputs = []
    for name in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        inputs.append(ci)
    custom.set_editor_property("inputs", inputs)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "LundenGravel")
    custom.set_editor_property("code", gravel_code(spec))
    calendar = eal.load_asset(CALENDAR)
    if not calendar:
        raise RuntimeError("Run build_seasons.py before building the gravel master")
    month = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -900, -500)
    month.set_editor_property("collection", calendar)
    month.set_editor_property("parameter_name", "Month")
    uv = mel.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -900, -300)
    vc = mel.create_material_expression(m, unreal.MaterialExpressionVertexColor, -900, -200)
    for src, pin in ((month, "Month"), (uv, "UV"), (vc, "VertexColor")):
        if not mel.connect_material_expressions(src, "", custom, pin):
            raise RuntimeError("could not connect " + pin)
    ground_pins(m, custom, GROUND_TEXTURES["gravel"])
    y = 0
    for name, value in GRAVEL_VECTORS.items():
        if not mel.connect_material_expressions(vector_param(m, name, value, -900, y), "", custom, name):
            raise RuntimeError("could not connect " + name)
        y += 150
    for name, value in GRAVEL_SCALARS.items():
        if not mel.connect_material_expressions(scalar_param(m, name, value, -900, y), "", custom, name):
            raise RuntimeError("could not connect " + name)
        y += 100
    rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, -250, 0)
    for c, on in (("r", True), ("g", True), ("b", True), ("a", False)):
        rgb.set_editor_property(c, on)
    rough = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, -250, 200)
    for c, on in (("r", False), ("g", False), ("b", False), ("a", True)):
        rough.set_editor_property(c, on)
    rgb_src = wet_step(m, snow_step(m, custom, "gravel"), "gravel")
    mel.connect_material_expressions(rgb_src, "", rgb, "")
    mel.connect_material_expressions(rgb_src, "", rough, "")
    mel.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -250, 350)
    metal.set_editor_property("r", 0.0)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)


def grass_graph(m, spec):
    custom = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -500, 0)
    names = ["UV", "VertexColor", "Month", "Autumn"] + list(GRASS_VECTORS) + list(GRASS_SCALARS) + GROUND_PINS + list(GROUND_TEXTURES["grass"])
    inputs = []
    for name in names:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        inputs.append(ci)
    custom.set_editor_property("inputs", inputs)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "LundenGrass")
    custom.set_editor_property("code", grass_code(spec))
    calendar = eal.load_asset(CALENDAR)
    if not calendar:
        raise RuntimeError("Run build_seasons.py before building the seasonal grass master")
    month = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -900, -500)
    month.set_editor_property("collection", calendar)
    month.set_editor_property("parameter_name", "Month")
    autumn = vector_param(m, "Autumn", spec["autumn"], -900, -430)
    if not mel.connect_material_expressions(month, "", custom, "Month") or not mel.connect_material_expressions(autumn, "", custom, "Autumn"):
        raise RuntimeError("Could not connect the grass month and autumn tint")
    ground_pins(m, custom, GROUND_TEXTURES["grass"])
    uv = mel.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -900, -300)
    vc = mel.create_material_expression(m, unreal.MaterialExpressionVertexColor, -900, -200)
    if not mel.connect_material_expressions(uv, "", custom, "UV") or not mel.connect_material_expressions(vc, "", custom, "VertexColor"):
        raise RuntimeError("could not connect UV / VertexColor")
    y = 0
    for name, value in GRASS_VECTORS.items():
        if not mel.connect_material_expressions(vector_param(m, name, value, -900, y), "", custom, name):
            raise RuntimeError("could not connect " + name)
        y += 150
    for name, value in GRASS_SCALARS.items():
        if not mel.connect_material_expressions(scalar_param(m, name, value, -900, y), "", custom, name):
            raise RuntimeError("could not connect " + name)
        y += 100
    rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, -250, 0)
    for c, on in (("r", True), ("g", True), ("b", True), ("a", False)):
        rgb.set_editor_property(c, on)
    rough = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, -250, 200)
    for c, on in (("r", False), ("g", False), ("b", False), ("a", True)):
        rough.set_editor_property(c, on)
    rgb_src = frost_step(m, snow_step(m, custom, "grass"), "grass")
    mel.connect_material_expressions(rgb_src, "", rgb, "")
    mel.connect_material_expressions(rgb_src, "", rough, "")
    mel.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -250, 350)
    metal.set_editor_property("r", 0.0)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)


# #2488: the web glazing's evening layer (src/roomprobe.js windowReflect, src/config.js ROOM_PROBE.window): by night the
# glass gains body (opacity .1 -> .34) and shows the lit room. On the web that room light is the room probe's diffuse
# irradiance x gain 3 (docs/verification/2488/claude-1205); here a constant `glow` (emissive, *guess*). Its colour is
# neutral: the web's measured veil is near neutral (R:G:B .84:1:.90 over paving, lawn and brick); that exact colour left the
# brick grey (R = G) and the first green-heavy (1.3, 1.5, 1.1) an olive cast (docs/verification/2488/product). Its level
# is the one that brought the living-room crops nearest the web at 22:00 in the game's locked exposure. `edge`: the sky value (DuskLight = Daylight x (1 - 0.6
# overcast), as the web probe's sky) where night starts to show; `unlit`: the share that stays when the visitor's room is
# dark (BP_LundenWindowMirror writes custom primitive data 0 = 1 on the L1007 panes). Only while the camera is inside
# Hus L (MPC_LundenWeather Box0): the web leaves the glass as it is outdoors (#2388).
EVENING = {"opacity": 0.34, "edge": (0.06, 0.4), "unlit": 0.3, "glow": (1.2, 1.2, 1.2)}
EVENING_READS = ("DuskLight", "Box0Min", "Box0Max")
EVENING_HLSL = f"""if (Sky < 0.0) return 0.0;
float t = saturate((Sky - {EVENING['edge'][0]}) / ({EVENING['edge'][1]} - {EVENING['edge'][0]}));
float night = 1.0 - t * t * (3.0 - 2.0 * t);
float3 c = Cam;
bool inside = all(c >= BoxMin.xyz) && all(c <= BoxMax.xyz);
return inside ? night * lerp(1.0, {EVENING['unlit']}, saturate(RoomDark)) : 0.0;"""
EVENING_OPACITY = "Lunden evening glass opacity (#2488)"


def glass_graph(m, spec):
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    # #2388: the web glazing is a surface; keep its tint/alpha/PBR and use per-pixel surface lighting.
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    mel.connect_material_property(vector_param(m, "BaseColor", "#a9cce3", -400, 0), "", unreal.MaterialProperty.MP_BASE_COLOR)
    opacity = scalar_param(m, "Opacity", 0.1, -700, 150)
    mel.connect_material_property(scalar_param(m, "Roughness", 0.02, -400, 250), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(scalar_param(m, "Specular", 0.5, -400, 350), "", unreal.MaterialProperty.MP_SPECULAR)
    weather = eal.load_asset(river_material.WEATHER)
    if not weather:
        raise RuntimeError("The glass master's evening layer needs MPC_LundenWeather (run build_lighting.py)")

    def custom(code, inputs, desc, x, y):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, x, y)
        node.set_editor_property("code", code)
        node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
        node.set_editor_property("description", desc)
        pins = []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        node.set_editor_property("inputs", pins)
        return node

    def wire(source, target, name):
        if not mel.connect_material_expressions(source, "", target, name):
            raise RuntimeError(f"Glass master: could not connect the evening input {name}")

    strength = custom(EVENING_HLSL, ("Sky", "Cam", "BoxMin", "BoxMax", "RoomDark"), "Lunden evening glass strength (#2488)", -700, 500)
    for i, (name, pin) in enumerate((("DuskLight", "Sky"), ("Box0Min", "BoxMin"), ("Box0Max", "BoxMax"))):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -1000, 450 + 100 * i)
        node.set_editor_property("collection", weather)
        node.set_editor_property("parameter_name", name)
        wire(node, strength, pin)
    wire(mel.create_material_expression(m, unreal.MaterialExpressionCameraPositionWS, -1000, 750), strength, "Cam")
    # custom primitive data, not a third collection: a material may read only two (M_PatioGlass also reads its own)
    dark = scalar_param(m, "RoomDark", 0.0, -1000, 850)
    dark.set_editor_property("use_custom_primitive_data", True)
    dark.set_editor_property("primitive_data_index", 0)
    wire(dark, strength, "RoomDark")
    blend = custom(f"return lerp(Opacity, {EVENING['opacity']}, S);", ("Opacity", "S"), EVENING_OPACITY, -350, 150)
    wire(opacity, blend, "Opacity")
    wire(strength, blend, "S")
    mel.connect_material_property(blend, "", unreal.MaterialProperty.MP_OPACITY)
    glow = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -350, 600)
    wire(vector_param(m, "EveningGlow", list(EVENING["glow"]), -700, 700), glow, "A")
    wire(strength, glow, "B")
    mel.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)


GLTF_VC = "gltf-vertex-color"
BAKED = "baked-light"  # #2431: generated at import time (prepare_generated_materials), so it lives under Generated/
GLTF_FORWARD = "gltf-surface-forward"  # #2440: Interchange's master with ForwardShading translucency, generated at import
GLTF_MIRROR_TINT = "gltf-mirror-tint"  # #2490: a mirror's opaque tint over the web's planar reflector, generated at import
GLTF_STRAND = "gltf-screen-strand"  # #2630: thin strands (the goal nets) at least about a pixel wide, generated at import
GLTF_FROST = "gltf-frost"  # #2792: Interchange's master (or its vertex-colour copy) with the frost step, generated at import
SNOW_LIES = snow_cover.NAMES[1]
GLTF_CAP = "gltf-snowcap"  # #2783: a glTF master copy with the thin snow cap, generated at import
GLTF_SNOW = "gltf-season-snow"  # #2963: a glTF master copy that turns all snow while snow lies, generated at import
GLTF_WET = "gltf-wet"  # #2798: a glTF master copy with the web's rain (wet film, beads, sky on the film), generated at import
GLTF_LABEL = "gltf-unlit-label"  # #2435: Interchange's unlit master x display gain x power, also generated at import time
POWER_CUT = "PowerCut"  # #2435: the share of an unlit label's colour a power cut leaves (the instance's scalar parameter)
VC_OUTPUTS = {"BaseColor": unreal.MaterialProperty.MP_BASE_COLOR, "EmissiveColor": unreal.MaterialProperty.MP_EMISSIVE_COLOR}


def glass_ok(material):
    """Reject the old volume-lit master, or one without the evening layer (#2488), even if an asset retains a current
    metadata stamp."""
    opacity = mel.get_material_property_input_node(material, unreal.MaterialProperty.MP_OPACITY) if isinstance(material, unreal.Material) else None
    return (isinstance(material, unreal.Material)
            and material.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_TRANSLUCENT
            and material.get_editor_property("translucency_lighting_mode")
            == unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING
            and isinstance(opacity, unreal.MaterialExpressionCustom)
            and opacity.get_editor_property("description") == EVENING_OPACITY)


def build_gltf_vertex_color(path, spec, existing):
    """#2321: duplicate Interchange's glTF master and multiply its colour output by the vertex colour. A copy keeps every
    parameter name, so an imported instance keeps its values when the importer re-parents it here. An existing asset
    is deleted first (only the importer's generated instances reference it; a changed spec changes the map hash, which
    re-imports them)."""
    folder, name = path.rsplit("/", 1)
    if ("translucentLight" in spec and isinstance(existing, unreal.Material)
            and gltf_forward_ok(existing, {k: v for k, v in spec.items() if k != "translucentLight"})):
        # #2810: an otherwise current copy gets (or updates) its diffuse light in place, so the imported instances
        # that already use it keep their parent (deleting a referenced master would leave them without one)
        translucent_light.update(existing, spec["translucentLight"], eal.load_asset(river_material.WEATHER),
                                 eal.load_asset(translucent_light.bwl.CUBE))
        mel.recompile_material(existing)
        return existing
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source = eal.load_asset(spec["from"])
    if not isinstance(source, unreal.Material):
        raise RuntimeError(f"{path}: source master {spec['from']} does not exist")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it (is it locked with git lfs lock and writable?)")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    prop = VC_OUTPUTS[spec["output"]]
    node = mel.get_material_property_input_node(m, prop)
    out = mel.get_material_property_input_node_output_name(m, prop)
    if node is None:
        raise RuntimeError(f"{path}: {spec['from']} has nothing on {spec['output']}")
    vc = mel.create_material_expression(m, unreal.MaterialExpressionVertexColor, node.get_editor_property("material_expression_editor_x") - 250,
                                        node.get_editor_property("material_expression_editor_y") + 250)
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, node.get_editor_property("material_expression_editor_x") + 300,
                                         node.get_editor_property("material_expression_editor_y"))
    if not (mel.connect_material_expressions(node, out, mul, "A") and mel.connect_material_expressions(vc, "", mul, "B")
            and mel.connect_material_property(mul, "", prop)):
        raise RuntimeError(f"{path}: could not multiply {spec['output']} by the vertex colour")
    mel.set_base_material_usage(m, NANITE, True)
    mel.recompile_material(m)
    return m


def build_gltf_forward(path, spec, existing):
    """#2440: duplicate Interchange's glTF master with Surface ForwardShading translucency (TLM_SURFACE_PER_PIXEL_LIGHTING).
    Interchange's masters light a translucent instance from the translucency volume (TLM_SURFACE), which lit the patio
    beer at about 0.3 of an opaque surface and gave its 24 % glass a blue sky veil. The copy keeps every parameter name,
    so a re-parented instance keeps its values. An existing asset is deleted first, as for the vertex-colour copies."""
    folder, name = path.rsplit("/", 1)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source = eal.load_asset(spec["from"])
    if not isinstance(source, unreal.Material):
        raise RuntimeError(f"{path}: source master {spec['from']} does not exist")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    if "opacityScale" in spec:
        scale_gltf_opacity(m, spec["opacityScale"])
    if "crystalEdge" in spec:  # #3146: before the diffuse light, which then reads the shaded colour
        crystal_edge(m, spec["crystalEdge"])
    if "translucentLight" in spec:  # #2810: the hemisphere and window light the post process gives opaque pixels
        cube = eal.load_asset(translucent_light.bwl.CUBE)
        weather = eal.load_asset(river_material.WEATHER)
        if cube is None or weather is None:
            raise RuntimeError(f"{path}: the translucent diffuse light needs T_LundenHemisphere and MPC_LundenWeather (build_lighting.py)")
        translucent_light.build(m, spec["translucentLight"], weather, cube)
    mel.set_base_material_usage(m, NANITE, True)
    mel.recompile_material(m)
    return m


def gltf_opacity_hlsl(profile):
    return f'return ImportedOpacity * lerp({profile["dark"]:g}, {profile["daylight"]:g}, saturate(Daylight));'


def scale_gltf_opacity(m, profile):
    """#2454: adjust the pane's imported opacity across the existing sky's daylight transition."""
    weather = eal.load_asset(river_material.WEATHER)
    prop = unreal.MaterialProperty.MP_OPACITY
    source = mel.get_material_property_input_node(m, prop)
    output = mel.get_material_property_input_node_output_name(m, prop)
    if weather is None or source is None:
        raise RuntimeError(f"{m.get_path_name()}: opacity adjustment needs the glTF opacity and MPC_LundenWeather")
    x = source.get_editor_property("material_expression_editor_x")
    y = source.get_editor_property("material_expression_editor_y")
    daylight = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x - 100, y + 250)
    daylight.set_editor_property("collection", weather)
    daylight.set_editor_property("parameter_name", "Daylight")
    opacity = mel.create_material_expression(m, unreal.MaterialExpressionCustom, x + 350, y)
    pins = []
    for name in ("ImportedOpacity", "Daylight"):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    opacity.set_editor_property("inputs", pins)
    opacity.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    opacity.set_editor_property("description", "Portico glass opacity")
    opacity.set_editor_property("code", gltf_opacity_hlsl(profile))
    for node, source_pin, target_pin in ((source, output, "ImportedOpacity"), (daylight, "", "Daylight")):
        if not mel.connect_material_expressions(node, source_pin, opacity, target_pin):
            raise RuntimeError(f"{m.get_path_name()}: could not connect {source_pin!r} to {target_pin}")
    if not mel.connect_material_property(opacity, "", prop):
        raise RuntimeError(f"{m.get_path_name()}: could not connect daylight-scaled glTF opacity")


CRYSTAL_EDGE = ("Crystal edge opacity", "Crystal edge colour")


def crystal_edge_hlsl(edge):
    """#3146: thin clear glass (the web's crystal glasses, opacity 0.23-0.25 over a near-white colour) seen where its
    surface turns away from the eye. The web draws each glass double-sided at that opacity, so its lit colour, a little
    darker than the lit cabinet behind it, piles up into grey outlines where the walls are seen edge-on. Unreal lights
    the same colour like the white back wall (#2811) and the glass all but vanished. Here a Fresnel-like weight
    F = (1 - |N.V|)^exponent raises the opacity towards `opacity` and dims the colour towards `shade` x the colour, as
    real glass shows its rim and silhouette (reflection and refraction of the darker room)."""
    weight = f'pow(1.0 - saturate(abs(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector)))), {edge["exponent"]:g})'
    return {"opacity": f'return lerp(Imported, {edge["opacity"]:g}, {weight});',
            "colour": f'return Imported * lerp(1.0, {edge["shade"]:g}, {weight});'}


def crystal_edge(m, edge):
    """#3146: rewire the copy's Opacity and BaseColor through crystal_edge_hlsl."""
    code = crystal_edge_hlsl(edge)
    P = unreal.MaterialProperty
    for (prop, key, kind), description in zip(((P.MP_OPACITY, "opacity", unreal.CustomMaterialOutputType.CMOT_FLOAT1),
                                               (P.MP_BASE_COLOR, "colour", unreal.CustomMaterialOutputType.CMOT_FLOAT3)),
                                              CRYSTAL_EDGE):
        source = mel.get_material_property_input_node(m, prop)
        output = mel.get_material_property_input_node_output_name(m, prop)
        if source is None:
            raise RuntimeError(f"{m.get_path_name()}: the crystal edge needs the glTF {key}")
        node = mel.create_material_expression(m, unreal.MaterialExpressionCustom,
                                              source.get_editor_property("material_expression_editor_x") + 350,
                                              source.get_editor_property("material_expression_editor_y") + 120)
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", "Imported")
        node.set_editor_property("inputs", [pin])
        node.set_editor_property("output_type", kind)
        node.set_editor_property("description", description)
        node.set_editor_property("code", code[key])
        if not (mel.connect_material_expressions(source, output, node, "Imported") and mel.connect_material_property(node, "", prop)):
            raise RuntimeError(f"{m.get_path_name()}: could not connect the crystal edge {key}")


def crystal_edge_ok(m, edge):
    code = crystal_edge_hlsl(edge)
    P = unreal.MaterialProperty
    for prop, key, description in ((P.MP_OPACITY, "opacity", CRYSTAL_EDGE[0]), (P.MP_BASE_COLOR, "colour", CRYSTAL_EDGE[1])):
        node = mel.get_material_property_input_node(m, prop)
        if (not isinstance(node, unreal.MaterialExpressionCustom) or node.get_editor_property("description") != description
                or node.get_editor_property("code") != code[key]):
            return False
    return True


def gltf_forward_ok(m, spec):
    if (not isinstance(m, unreal.Material) or m.get_editor_property("translucency_lighting_mode")
            != unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING):
        return False
    if "crystalEdge" in spec and not crystal_edge_ok(m, spec["crystalEdge"]):
        return False
    if "translucentLight" in spec and not translucent_light.wired(m, spec["translucentLight"]):
        return False
    profile = spec.get("opacityScale")
    if profile is None:
        return True
    opacity = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_OPACITY)
    if (not isinstance(opacity, unreal.MaterialExpressionCustom)
            or opacity.get_editor_property("code") != gltf_opacity_hlsl(profile)):
        return False
    inputs = mel.get_inputs_for_material_expression(m, opacity)
    return len(inputs) == 2 and any(
        isinstance(node, unreal.MaterialExpressionCollectionParameter)
        and str(node.get_editor_property("parameter_name")) == "Daylight"
        and node.get_editor_property("collection") == eal.load_asset(river_material.WEATHER) for node in inputs)


# #3111: the web reflector's own colour over SKOGSGRÄNSEN's picture (src/config.js SKOGSGRANSEN.reflect, keycabinet.js
# addReflector color). A constant here rather than in material-map.json's mirrorTint: a material-map change re-imports
# every zone (import_world.py stamps its hash), and its #2490 entry describes the still half of this graph.
MIRROR_TINT_OVERLAY = "#d6c2b6"


def mirror_tint_hlsl(profile):
    """#2490: Base / Emissive of a tinted mirror. The web draws the tint (texture alpha a) over its Reflector, an unlit
    picture of the room overlaid with the reflector colour; the tint stays opaque: lit tint x a x lerp(tintNight, tintDay,
    Daylight), plus (1 - a) x the reflected picture. #3111: while BP_LundenMirror's capture serves this glass (`Live` 1)
    that picture is the live one (`Shown`, the capture's displayed colour, as M_LundenMirror reads it) with the web's
    blendOverlay of the reflector colour (MIRROR_TINT_OVERLAY, src/reflections.js addReflector, on the linear picture), taken back to
    scene light (mirror_glass.SCENE_HLSL) and the inverse exposure; otherwise (#2490) a still stand-in: the reflected
    picture's colour x its level (web units, lerp(reflectNight, reflectDay, Daylight)) x the display gain. Specular 0: no
    lamp lobe or Lumen reflection on the tint."""
    c = linear(profile["reflect"])
    r, g, b = c.r, c.g, c.b
    o = linear(MIRROR_TINT_OVERLAY)
    gain = river_material.display_gain()
    decode = "float3 color = lerp(pow((v + 0.055) / 1.055, 2.4), v / 12.92, float3(v <= 0.04045));\n"
    scene = mirror_glass.SCENE_HLSL
    if decode not in scene or "\nreturn " not in scene:
        raise RuntimeError("mirror_glass.SCENE_HLSL changed shape: update mirror_tint_hlsl")
    overlay = (f"const float3 Overlay = float3({o.r:.5f}, {o.g:.5f}, {o.b:.5f});\n"
               "color = lerp(2 * color * Overlay, 1 - 2 * (1 - color) * (1 - Overlay), float3(color >= 0.5));\n")
    head, tail = scene.split("\nreturn ", 1)
    live = head.replace(decode, decode + overlay) + "\nfloat3 picture = " + tail.strip().rstrip(";") + ";\n"
    still = (f'float3 still = (1 - Alpha) * float3({r:.5f}, {g:.5f}, {b:.5f}) * {gain:.5f} * '
             f'lerp({profile["reflectNight"]:g}, {profile["reflectDay"]:g}, saturate(Daylight));\n')
    return {"base": f'return Alpha * Imported * lerp({profile["tintNight"]:g}, {profile["tintDay"]:g}, saturate(Daylight));',
            "emit": still + "if (Live < 0.5) return still;" + live + "return (1 - Alpha) * picture * Inverse;"}


MIRROR_TINT_PINS = {"base": ("Alpha", "Imported", "Daylight"), "emit": ("Alpha", "Daylight", "Live", "Shown", "Inverse")}


def mirror_tint(m, profile):
    """#2490: rewire a copy of the glTF master's BaseColor, EmissiveColor and Specular (see mirror_tint_hlsl); #3111: the
    `Live` switch and the `Reflection` picture at the mirrored screen position (as M_LundenMirror)."""
    weather = eal.load_asset(river_material.WEATHER)
    P = unreal.MaterialProperty
    colour, colour_out = mel.get_material_property_input_node(m, P.MP_BASE_COLOR), mel.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
    alpha, alpha_out = mel.get_material_property_input_node(m, P.MP_OPACITY), mel.get_material_property_input_node_output_name(m, P.MP_OPACITY)
    if weather is None or colour is None or alpha is None:
        raise RuntimeError(f"{m.get_path_name()}: the mirror tint needs the glTF colour and alpha and MPC_LundenWeather")
    code = mirror_tint_hlsl(profile)
    daylight = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, 0, 1000)
    daylight.set_editor_property("collection", weather)
    daylight.set_editor_property("parameter_name", "Daylight")
    nodes = {}
    for key, y in (("base", 600), ("emit", 800)):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, 300, y)
        inputs = []
        for name in MIRROR_TINT_PINS[key]:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            inputs.append(pin)
        node.set_editor_property("inputs", inputs)
        node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
        node.set_editor_property("description", f"Mirror tint {key}")
        node.set_editor_property("code", code[key])
        nodes[key] = node
    zero = mel.create_material_expression(m, unreal.MaterialExpressionConstant, 300, 1000)
    live = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -300, 1100)
    live.set_editor_property("parameter_name", "Live")
    live.set_editor_property("default_value", 0.0)
    screen = mel.create_material_expression(m, unreal.MaterialExpressionScreenPosition, -900, 1250)
    flip = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -650, 1250)
    flip.set_editor_property("code", "return float2(1.0 - UV.x, UV.y);")  # the reflected camera's picture, mirrored
    flip.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    uv = unreal.CustomInput()
    uv.set_editor_property("input_name", "UV")
    flip.set_editor_property("inputs", [uv])
    picture = mel.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -400, 1250)
    picture.set_editor_property("parameter_name", "Reflection")
    picture.set_editor_property("texture", eal.load_asset("/Engine/EngineResources/DefaultTexture"))
    inverse = mel.create_material_expression(m, unreal.MaterialExpressionEyeAdaptationInverse, -150, 1450)
    links = ((alpha, alpha_out, nodes["base"], "Alpha"), (colour, colour_out, nodes["base"], "Imported"),
             (daylight, "", nodes["base"], "Daylight"), (alpha, alpha_out, nodes["emit"], "Alpha"),
             (daylight, "", nodes["emit"], "Daylight"), (live, "", nodes["emit"], "Live"),
             (screen, "ViewportUV", flip, "UV"), (flip, "", picture, "UVs"), (picture, "RGB", nodes["emit"], "Shown"),
             (inverse, "", nodes["emit"], "Inverse"))
    if not (all(mel.connect_material_expressions(*link) for link in links)
            and mel.connect_material_property(nodes["base"], "", P.MP_BASE_COLOR)
            and mel.connect_material_property(nodes["emit"], "", P.MP_EMISSIVE_COLOR)
            and mel.connect_material_property(zero, "", P.MP_SPECULAR)):
        raise RuntimeError(f"{m.get_path_name()}: could not wire the mirror tint")


def build_gltf_mirror_tint(path, spec, existing):
    """#2490: duplicate Interchange's glTF master (parameter names kept, as build_gltf_forward) with the mirror tint."""
    folder, name = path.rsplit("/", 1)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source = eal.load_asset(spec["from"])
    if not isinstance(source, unreal.Material):
        raise RuntimeError(f"{path}: source master {spec['from']} does not exist")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    mirror_tint(m, spec["mirrorTint"])
    mel.set_base_material_usage(m, NANITE, True)
    mel.recompile_material(m)
    return m


def mirror_tint_ok(m, spec):
    if not isinstance(m, unreal.Material):
        return False
    P, code = unreal.MaterialProperty, mirror_tint_hlsl(spec["mirrorTint"])
    for prop, key in ((P.MP_BASE_COLOR, "base"), (P.MP_EMISSIVE_COLOR, "emit")):
        node = mel.get_material_property_input_node(m, prop)
        if not isinstance(node, unreal.MaterialExpressionCustom) or node.get_editor_property("code") != code[key]:
            return False
    specular = mel.get_material_property_input_node(m, P.MP_SPECULAR)
    return isinstance(specular, unreal.MaterialExpressionConstant) and specular.get_editor_property("r") == 0


def gltf_frost_hlsl():
    """#2792: the LundenFrost code of the gltf-frost copies (kinds car, glass, wood; with the FrostA amount output)."""
    return frost_cover.hlsl(frost_cover.GLTF_KINDS, amount=True)


def gltf_frost(m, kind):
    """#2792: put the LundenFrost step (python/frost_cover.py) between a glTF master copy's colour / roughness and its outputs:
    Base = (BaseColor.rgb, Roughness), out .rgb -> BaseColor, .a -> Roughness, Metallic x (1 - FrostA) (the web mixes the
    metalness to 0 under the film). Kind is a constant (frost_cover.GLTF_KINDS index + 1)."""
    P = unreal.MaterialProperty
    colour, colour_out = mel.get_material_property_input_node(m, P.MP_BASE_COLOR), mel.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
    rough, rough_out = mel.get_material_property_input_node(m, P.MP_ROUGHNESS), mel.get_material_property_input_node_output_name(m, P.MP_ROUGHNESS)
    metal, metal_out = mel.get_material_property_input_node(m, P.MP_METALLIC), mel.get_material_property_input_node_output_name(m, P.MP_METALLIC)
    calendar = eal.load_asset(CALENDAR)
    if colour is None or rough is None or metal is None or calendar is None:
        raise RuntimeError(f"{m.get_path_name()}: the frost step needs the glTF colour, roughness, metallic and {CALENDAR}")
    x = 600
    rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x, 400)
    for c in ("r", "g", "b"):
        rgb.set_editor_property(c, True)
    base = mel.create_material_expression(m, unreal.MaterialExpressionAppendVector, x + 150, 450)
    node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, x + 350, 500)
    pins = []
    for name in frost_cover.INPUTS:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    amount = unreal.CustomOutput()
    amount.set_editor_property("output_name", frost_cover.AMOUNT)
    amount.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    node.set_editor_property("additional_outputs", [amount])
    node.set_editor_property("description", frost_cover.DESCRIPTION)
    node.set_editor_property("code", gltf_frost_hlsl())
    world = mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, x, 600)
    normal = mel.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, x, 660)
    cover = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x, 720)
    cover.set_editor_property("collection", calendar)
    cover.set_editor_property("parameter_name", frost_cover.NAMES[0])
    k = mel.create_material_expression(m, unreal.MaterialExpressionConstant, x, 800)
    k.set_editor_property("r", float(frost_cover.GLTF_KINDS.index(kind) + 1))
    out_rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x + 600, 450)
    for c in ("r", "g", "b"):
        out_rgb.set_editor_property(c, True)
    out_a = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x + 600, 550)
    for c, on in (("r", False), ("g", False), ("b", False), ("a", True)):  # #2783: a new mask starts with R and G on
        out_a.set_editor_property(c, on)
    bare = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, x + 600, 650)
    bare.set_editor_property("const_b", 0.0)
    links = ((colour, colour_out, rgb, ""), (rgb, "", base, "A"), (rough, rough_out, base, "B"), (base, "", node, "Base"),
             (world, "", node, "WorldCm"), (normal, "", node, "Normal"), (cover, "", node, "FrostCover"), (k, "", node, "Kind"),
             (node, "", out_rgb, ""), (node, "", out_a, ""), (metal, metal_out, bare, "A"), (node, frost_cover.AMOUNT, bare, "Alpha"))
    for link in links:
        if not mel.connect_material_expressions(*link):
            raise RuntimeError(f"{m.get_path_name()}: could not wire the frost step ({link[3] or 'input'} of {link[2].get_class().get_name()})")
    if not (mel.connect_material_property(out_rgb, "", P.MP_BASE_COLOR) and mel.connect_material_property(out_a, "", P.MP_ROUGHNESS)
            and mel.connect_material_property(bare, "", P.MP_METALLIC)):
        raise RuntimeError(f"{m.get_path_name()}: could not connect the frost step to BaseColor, Roughness and Metallic")


def gltf_cap(m):
    """#2783: put the LundenSnowCap step (snow_cover.cap_hlsl) between a glTF master copy's colour / roughness / metallic and
    its outputs, as gltf_frost does with the frost step: Metallic x (1 - CapA). A later gltf_frost reads its outputs."""
    P = unreal.MaterialProperty
    colour, colour_out = mel.get_material_property_input_node(m, P.MP_BASE_COLOR), mel.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
    rough, rough_out = mel.get_material_property_input_node(m, P.MP_ROUGHNESS), mel.get_material_property_input_node_output_name(m, P.MP_ROUGHNESS)
    metal, metal_out = mel.get_material_property_input_node(m, P.MP_METALLIC), mel.get_material_property_input_node_output_name(m, P.MP_METALLIC)
    calendar = eal.load_asset(CALENDAR)
    if colour is None or rough is None or metal is None or calendar is None:
        raise RuntimeError(f"{m.get_path_name()}: the snow cap needs the glTF colour, roughness, metallic and {CALENDAR}")
    x = 300
    rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x, 900)
    for c in ("r", "g", "b"):
        rgb.set_editor_property(c, True)
    base = mel.create_material_expression(m, unreal.MaterialExpressionAppendVector, x + 150, 950)
    node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, x + 350, 1000)
    pins = []
    for name in snow_cover.CAP_INPUTS:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    amount = unreal.CustomOutput()
    amount.set_editor_property("output_name", snow_cover.CAP_AMOUNT)
    amount.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    node.set_editor_property("additional_outputs", [amount])
    node.set_editor_property("description", snow_cover.CAP_DESCRIPTION)
    node.set_editor_property("code", snow_cover.cap_hlsl())
    world = mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, x, 1100)
    normal = mel.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, x, 1160)
    cover = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x, 1220)
    cover.set_editor_property("collection", calendar)
    cover.set_editor_property("parameter_name", snow_cover.NAMES[0])
    out_rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x + 600, 950)
    for c in ("r", "g", "b"):
        out_rgb.set_editor_property(c, True)
    out_a = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x + 600, 1050)
    for c, on in (("r", False), ("g", False), ("b", False), ("a", True)):  # a new mask starts with R and G on
        out_a.set_editor_property(c, on)
    bare = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, x + 600, 1150)
    bare.set_editor_property("const_b", 0.0)
    links = ((colour, colour_out, rgb, ""), (rgb, "", base, "A"), (rough, rough_out, base, "B"), (base, "", node, "Base"),
             (world, "", node, "WorldCm"), (normal, "", node, "Normal"), (cover, "", node, "SnowCover"),
             (node, "", out_rgb, ""), (node, "", out_a, ""), (metal, metal_out, bare, "A"), (node, snow_cover.CAP_AMOUNT, bare, "Alpha"))
    for link in links:
        if not mel.connect_material_expressions(*link):
            raise RuntimeError(f"{m.get_path_name()}: could not wire the snow cap ({link[3] or 'input'} of {link[2].get_class().get_name()})")
    if not (mel.connect_material_property(out_rgb, "", P.MP_BASE_COLOR) and mel.connect_material_property(out_a, "", P.MP_ROUGHNESS)
            and mel.connect_material_property(bare, "", P.MP_METALLIC)):
        raise RuntimeError(f"{m.get_path_name()}: could not connect the snow cap to BaseColor, Roughness and Metallic")


def gltf_snow_ground(m, cls):
    """#2784: put the LundenSnow ground step of class `cls` (snow_cover.hlsl(cls): the hold SNOW_COVER.hold[cls], its slope
    range upBy, the shelter map) between a glTF master copy's colour / roughness and its outputs; the web's snowGround(m,
    'car') on the parked cars' paint. Metallic stays the copy's own (the web's step leaves it)."""
    P = unreal.MaterialProperty
    colour, colour_out = mel.get_material_property_input_node(m, P.MP_BASE_COLOR), mel.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
    rough, rough_out = mel.get_material_property_input_node(m, P.MP_ROUGHNESS), mel.get_material_property_input_node_output_name(m, P.MP_ROUGHNESS)
    calendar, shelter = eal.load_asset(CALENDAR), eal.load_asset(snow_cover.SHELTER)
    if colour is None or rough is None or calendar is None or not isinstance(shelter, unreal.Texture2D):
        raise RuntimeError(f"{m.get_path_name()}: the snow step needs the glTF colour, roughness, {CALENDAR} and {snow_cover.SHELTER}")
    x = 0
    rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x, 1400)
    for c in ("r", "g", "b"):
        rgb.set_editor_property(c, True)
    base = mel.create_material_expression(m, unreal.MaterialExpressionAppendVector, x + 150, 1450)
    node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, x + 350, 1500)
    pins = []
    for name in snow_cover.INPUTS:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    node.set_editor_property("description", snow_cover.DESCRIPTION)
    node.set_editor_property("code", snow_cover.hlsl(cls))
    sources = {"WorldCm": mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, x, 1600),
               "Normal": mel.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, x, 1660),
               "ShelterMap": mel.create_material_expression(m, unreal.MaterialExpressionTextureObject, x, 1720)}
    sources["ShelterMap"].set_editor_property("texture", shelter)
    sources["ShelterMap"].set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    for i, (name, value) in enumerate((("SnowHold", float(snow_cover.PARAMS["hold"][cls])), ("SnowRoof", 0.0), ("SnowCap", 0.0), ("SnowWhole", 0.0))):
        k = mel.create_material_expression(m, unreal.MaterialExpressionConstant, x, 1800 + 60 * i)
        k.set_editor_property("r", value)
        sources[name] = k
    for i, name in enumerate(snow_cover.NAMES):
        c = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x, 2100 + 60 * i)
        c.set_editor_property("collection", calendar)
        c.set_editor_property("parameter_name", name)
        sources[name] = c
    out_rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x + 600, 1450)
    for c in ("r", "g", "b"):
        out_rgb.set_editor_property(c, True)
    out_a = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x + 600, 1550)
    for c, on in (("r", False), ("g", False), ("b", False), ("a", True)):
        out_a.set_editor_property(c, on)
    links = [(colour, colour_out, rgb, ""), (rgb, "", base, "A"), (rough, rough_out, base, "B"), (base, "", node, "Base"),
             (node, "", out_rgb, ""), (node, "", out_a, "")] + [(v, "", node, k) for k, v in sources.items()]
    for link in links:
        if not mel.connect_material_expressions(*link):
            raise RuntimeError(f"{m.get_path_name()}: could not wire the snow step ({link[3] or 'input'} of {link[2].get_class().get_name()})")
    if not (mel.connect_material_property(out_rgb, "", P.MP_BASE_COLOR) and mel.connect_material_property(out_a, "", P.MP_ROUGHNESS)):
        raise RuntimeError(f"{m.get_path_name()}: could not connect the snow step to BaseColor and Roughness")


def behind_base(m, node):
    """The Custom node feeding another Custom node's Base through its append(rgb mask, roughness), or None."""
    pins = dict(zip(mel.get_material_expression_input_names(node), mel.get_inputs_for_material_expression(m, node)))
    append = pins.get("Base")
    inner = next(iter(mel.get_inputs_for_material_expression(m, append)), None) if isinstance(append, unreal.MaterialExpressionAppendVector) else None
    while isinstance(inner, unreal.MaterialExpressionComponentMask):  # the step's own rgb mask, then the earlier step's output mask
        inner = next(iter(mel.get_inputs_for_material_expression(m, inner)), None)
    return inner if isinstance(inner, unreal.MaterialExpressionCustom) else None


def gltf_cap_node(m, mask):
    """The LundenSnowCap node behind a BaseColor component mask with the current code, or None (#2783)."""
    node = next(iter(mel.get_inputs_for_material_expression(m, mask)), None) if isinstance(mask, unreal.MaterialExpressionComponentMask) else None
    if not isinstance(node, unreal.MaterialExpressionCustom) or node.get_editor_property("description") != snow_cover.CAP_DESCRIPTION \
            or node.get_editor_property("code") != snow_cover.cap_hlsl():
        return None
    pins = dict(zip(mel.get_material_expression_input_names(node), mel.get_inputs_for_material_expression(m, node)))
    cover = pins.get("SnowCover")
    ok = (isinstance(cover, unreal.MaterialExpressionCollectionParameter) and cover.get_editor_property("collection") == eal.load_asset(CALENDAR)
          and str(cover.get_editor_property("parameter_name")) == snow_cover.NAMES[0])
    return node if ok else None


def build_gltf_cap(path, spec, existing):
    """#2783: duplicate the glTF master `from` (parameter names kept, as build_gltf_frost) with the thin snow cap."""
    folder, name = path.rsplit("/", 1)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source = eal.load_asset(spec["from"])
    if not isinstance(source, unreal.Material):
        raise RuntimeError(f"{path}: source master {spec['from']} does not exist")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    gltf_cap(m)
    if spec.get("wet"):  # #2798: the rain after the cap (the web's wetSurface(snowCap(...)))
        gltf_wet(m, spec["wet"])
    mel.set_base_material_usage(m, NANITE, True)
    errors = list(mel.recompile_material(m) or [])
    if errors:
        raise RuntimeError(f"{path}: material compile failed: {errors}")
    return m


def gltf_cap_ok(m, spec):
    """The saved copy: BaseColor straight from the current snow cap step, Metallic through its lerp."""
    if not isinstance(m, unreal.Material):
        return False
    P = unreal.MaterialProperty
    mask = mel.get_material_property_input_node(m, P.MP_BASE_COLOR)
    if spec.get("wet"):  # #2798: the rain step sits between the cap and the outputs
        if not gltf_wet_ok(m, spec):
            return False
        mask = gltf_wet_inner(m)
    return (gltf_cap_node(m, mask) is not None
            and isinstance(mel.get_material_property_input_node(m, P.MP_METALLIC), unreal.MaterialExpressionLinearInterpolate))


def build_gltf_frost(path, spec, existing):
    """#2792: duplicate the glTF master `from` (parameter names kept, as build_gltf_forward) with the frost step of `frost`."""
    folder, name = path.rsplit("/", 1)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source = eal.load_asset(spec["from"])
    if not isinstance(source, unreal.Material):
        raise RuntimeError(f"{path}: source master {spec['from']} does not exist")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    if spec.get("snowGround"):  # #2784: the web's snowGround(m, 'car') before its frost
        gltf_snow_ground(m, spec["snowGround"])
    if spec.get("snowCap"):  # #2783: the cap first, the frost on top (the web's chain)
        gltf_cap(m)
    gltf_frost(m, spec["frost"])
    if spec.get("wet"):  # #2798: the rain after the frost, as the ground masters
        gltf_wet(m, spec["wet"])
    mel.set_base_material_usage(m, NANITE, True)
    errors = list(mel.recompile_material(m) or [])
    if errors:
        raise RuntimeError(f"{path}: material compile failed: {errors}")
    return m


def gltf_frost_ok(m, spec):
    """The saved copy: BaseColor from the frost step with the current code, its Kind and the collection's FrostCover."""
    if not isinstance(m, unreal.Material):
        return False
    P = unreal.MaterialProperty
    mask = mel.get_material_property_input_node(m, P.MP_BASE_COLOR)
    if spec.get("wet"):  # #2798: the rain step sits between the frost step and the outputs
        if not gltf_wet_ok(m, spec):
            return False
        mask = gltf_wet_inner(m)
    if not isinstance(mask, unreal.MaterialExpressionComponentMask):
        return False
    node = next(iter(mel.get_inputs_for_material_expression(m, mask)), None)
    if not isinstance(node, unreal.MaterialExpressionCustom) or node.get_editor_property("code") != gltf_frost_hlsl():
        return False
    pins = dict(zip(mel.get_material_expression_input_names(node), mel.get_inputs_for_material_expression(m, node)))
    kind, cover = pins.get("Kind"), pins.get("FrostCover")
    inner = behind_base(m, node)
    if spec.get("snowCap"):  # #2783: Base = append(rgb mask of the cap's output, ...)
        if inner is None or inner.get_editor_property("description") != snow_cover.CAP_DESCRIPTION \
                or inner.get_editor_property("code") != snow_cover.cap_hlsl():
            return False
        inner = behind_base(m, inner)
    if spec.get("snowGround"):  # #2784: the ground snow step of its class behind the cap / frost
        if inner is None or inner.get_editor_property("description") != snow_cover.DESCRIPTION \
                or inner.get_editor_property("code") != snow_cover.hlsl(spec["snowGround"]):
            return False
    return (isinstance(kind, unreal.MaterialExpressionConstant)
            and kind.get_editor_property("r") == float(frost_cover.GLTF_KINDS.index(spec["frost"]) + 1)
            and isinstance(cover, unreal.MaterialExpressionCollectionParameter)
            and cover.get_editor_property("collection") == eal.load_asset(CALENDAR)
            and str(cover.get_editor_property("parameter_name")) == frost_cover.NAMES[0]
            and isinstance(mel.get_material_property_input_node(m, P.MP_METALLIC), unreal.MaterialExpressionLinearInterpolate))


def gltf_wet(m, kind):
    """#2798: put the LundenWet step (python/wet_surface.py) between a glTF master copy's colour / roughness and its outputs:
    Base = (BaseColor.rgb, Roughness), out .rgb -> BaseColor, .a -> Roughness; and LundenWetSky x the display gain added to its
    emissive. WetKind is a scalar parameter (default `kind`), so one copy serves instances of several kinds."""
    P = unreal.MaterialProperty
    colour, colour_out = mel.get_material_property_input_node(m, P.MP_BASE_COLOR), mel.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
    rough, rough_out = mel.get_material_property_input_node(m, P.MP_ROUGHNESS), mel.get_material_property_input_node_output_name(m, P.MP_ROUGHNESS)
    glow, glow_out = mel.get_material_property_input_node(m, P.MP_EMISSIVE_COLOR), mel.get_material_property_input_node_output_name(m, P.MP_EMISSIVE_COLOR)
    weather, calendar = eal.load_asset(river_material.WEATHER), eal.load_asset(CALENDAR)
    if colour is None or rough is None or weather is None or calendar is None:
        raise RuntimeError(f"{m.get_path_name()}: the wet step needs the glTF colour, roughness, {river_material.WEATHER} and {CALENDAR}")
    x = 1300

    def custom(description, code, names, out, y):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, x + 350, y)
        pins = []
        for name in names:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        node.set_editor_property("inputs", pins)
        node.set_editor_property("output_type", out)
        node.set_editor_property("description", description)
        node.set_editor_property("code", code)
        return node

    def mask(y, channels):
        node = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x + 600, y)
        for c in ("r", "g", "b", "a"):  # (a new mask starts with R and G on)
            node.set_editor_property(c, c in channels)
        return node

    rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, x, 400)
    for c in ("r", "g", "b", "a"):
        rgb.set_editor_property(c, c != "a")
    base = mel.create_material_expression(m, unreal.MaterialExpressionAppendVector, x + 150, 450)
    wet = custom(wet_surface.DESCRIPTION, wet_surface.hlsl(), wet_surface.INPUTS, unreal.CustomMaterialOutputType.CMOT_FLOAT4, 500)
    sky = custom(wet_surface.SKY_DESCRIPTION, wet_surface.sky_hlsl(), wet_surface.SKY_INPUTS, unreal.CustomMaterialOutputType.CMOT_FLOAT3, 800)
    sources = {"WorldCm": mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, x, 600),
               "Normal": mel.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, x, 660),
               "WetKind": scalar_param(m, wet_surface.PARAMETER, wet_surface.kind_index(kind), x, 720),
               "EyeVector": mel.create_material_expression(m, unreal.MaterialExpressionCameraVectorWS, x, 1100)}
    for i, (collection, name) in enumerate([(calendar, "SnowCover")] + [(weather, n) for n in wet_surface.WEATHER_NAMES]):
        node = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x, 780 + 60 * i)
        node.set_editor_property("collection", collection)
        node.set_editor_property("parameter_name", name)
        sources[name] = node
    out_rgb, out_a = mask(450, "rgb"), mask(550, "a")
    shown = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, x + 600, 800)
    shown.set_editor_property("const_b", river_material.display_gain())
    links = [(colour, colour_out, rgb, ""), (rgb, "", base, "A"), (rough, rough_out, base, "B"), (base, "", wet, "Base"),
             (wet, "", out_rgb, ""), (wet, "", out_a, ""), (sky, "", shown, "A")]
    links += [(sources[name], "", wet, name) for name in wet_surface.INPUTS[1:]]
    links += [(sources[name], "", sky, name) for name in wet_surface.SKY_INPUTS]
    for link in links:
        if not mel.connect_material_expressions(*link):
            raise RuntimeError(f"{m.get_path_name()}: could not wire the wet step ({link[3] or 'input'} of {link[2].get_class().get_name()})")
    emissive = shown
    if glow is not None:  # (the copy's own emissive stays: the sky on the film adds to it)
        emissive = mel.create_material_expression(m, unreal.MaterialExpressionAdd, x + 800, 800)
        if not (mel.connect_material_expressions(glow, glow_out, emissive, "A") and mel.connect_material_expressions(shown, "", emissive, "B")):
            raise RuntimeError(f"{m.get_path_name()}: could not add the wet sky to the emissive")
    if not (mel.connect_material_property(out_rgb, "", P.MP_BASE_COLOR) and mel.connect_material_property(out_a, "", P.MP_ROUGHNESS)
            and mel.connect_material_property(emissive, "", P.MP_EMISSIVE_COLOR)):
        raise RuntimeError(f"{m.get_path_name()}: could not connect the wet step to BaseColor, Roughness and EmissiveColor")


def gltf_wet_node(m):
    """The LundenWet node behind a copy's BaseColor mask, or None."""
    mask = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    node = next(iter(mel.get_inputs_for_material_expression(m, mask)), None) if isinstance(mask, unreal.MaterialExpressionComponentMask) else None
    return node if isinstance(node, unreal.MaterialExpressionCustom) and node.get_editor_property("description") == wet_surface.DESCRIPTION else None


def gltf_wet_inner(m):
    """#2798: the node that fed BaseColor before the wet step (behind its Base append's rgb mask): the frost or snow cap step's
    output mask on those copies."""
    node = gltf_wet_node(m)
    pins = dict(zip(mel.get_material_expression_input_names(node), mel.get_inputs_for_material_expression(m, node))) if node else {}
    append = pins.get("Base")
    rgb = next(iter(mel.get_inputs_for_material_expression(m, append)), None) if isinstance(append, unreal.MaterialExpressionAppendVector) else None
    return next(iter(mel.get_inputs_for_material_expression(m, rgb)), None) if isinstance(rgb, unreal.MaterialExpressionComponentMask) else None


def gltf_wet_ok(m, spec):
    """The saved copy: BaseColor from the current wet step, its WetKind parameter's default the entry's kind, its collection
    inputs, and the current sky step x the display gain on the emissive."""
    if not isinstance(m, unreal.Material):
        return False
    node = gltf_wet_node(m)
    if node is None or node.get_editor_property("code").splitlines() != wet_surface.hlsl().splitlines():
        return False
    pins = dict(zip(mel.get_material_expression_input_names(node), mel.get_inputs_for_material_expression(m, node)))
    kind = pins.get("WetKind")
    if not (isinstance(kind, unreal.MaterialExpressionScalarParameter) and str(kind.get_editor_property("parameter_name")) == wet_surface.PARAMETER
            and kind.get_editor_property("default_value") == wet_surface.kind_index(spec["wet"])):
        return False
    for name, path in (("Wet", river_material.WEATHER), ("WetPool", river_material.WEATHER), ("SnowCover", CALENDAR)):
        p = pins.get(name)
        if not (isinstance(p, unreal.MaterialExpressionCollectionParameter) and p.get_editor_property("collection") == eal.load_asset(path)
                and str(p.get_editor_property("parameter_name")) == name):
            return False
    glow = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    shown = glow if isinstance(glow, unreal.MaterialExpressionMultiply) else (
        (mel.get_inputs_for_material_expression(m, glow) or [None, None])[-1] if isinstance(glow, unreal.MaterialExpressionAdd) else None)
    if not isinstance(shown, unreal.MaterialExpressionMultiply) \
            or abs(shown.get_editor_property("const_b") - river_material.display_gain()) > 1e-4 * river_material.display_gain():
        return False
    sky = (mel.get_inputs_for_material_expression(m, shown) or [None])[0]
    return isinstance(sky, unreal.MaterialExpressionCustom) and sky.get_editor_property("code").splitlines() == wet_surface.sky_hlsl().splitlines()


def build_gltf_wet(path, spec, existing):
    """#2798: duplicate the glTF master `from` (parameter names kept, as build_gltf_frost) with the wet step of `wet`."""
    folder, name = path.rsplit("/", 1)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source = eal.load_asset(spec["from"])
    if not isinstance(source, unreal.Material):
        raise RuntimeError(f"{path}: source master {spec['from']} does not exist")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    gltf_wet(m, spec["wet"])
    mel.set_base_material_usage(m, NANITE, True)
    errors = list(mel.recompile_material(m) or [])
    if errors:
        raise RuntimeError(f"{path}: material compile failed: {errors}")
    return m


def build_gltf_snow(path, spec, existing):
    """#2963: duplicate the glTF master `from` (parameter names kept, as build_gltf_frost); its BaseColor is lerped to the web's
    snow colour by SnowLies (0 or 1)."""
    P = unreal.MaterialProperty
    folder, name = path.rsplit("/", 1)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source, calendar = eal.load_asset(spec["from"]), eal.load_asset(CALENDAR)
    if not isinstance(source, unreal.Material) or calendar is None:
        raise RuntimeError(f"{path}: needs the source master {spec['from']} and {CALENDAR}")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    colour, colour_out = mel.get_material_property_input_node(m, P.MP_BASE_COLOR), mel.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
    if colour is None:
        raise RuntimeError(f"{path}: the source master has no BaseColor input")
    rgb = mel.create_material_expression(m, unreal.MaterialExpressionComponentMask, 600, 400)
    for c in ("r", "g", "b"):
        rgb.set_editor_property(c, True)
    snow = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, 600, 500)
    snow.set_editor_property("constant", unreal.LinearColor(*snow_cover.linear(snow_cover.PARAMS[spec["snow"]]), 1.0))
    lies = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, 600, 600)
    lies.set_editor_property("collection", calendar)
    lies.set_editor_property("parameter_name", SNOW_LIES)
    mix = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, 800, 450)
    for link in ((colour, colour_out, rgb, ""), (rgb, "", mix, "A"), (snow, "", mix, "B"), (lies, "", mix, "Alpha")):
        if not mel.connect_material_expressions(*link):
            raise RuntimeError(f"{path}: could not wire the season snow ({link[3] or 'input'})")
    if not mel.connect_material_property(mix, "", P.MP_BASE_COLOR):
        raise RuntimeError(f"{path}: could not connect the season snow to BaseColor")
    mel.set_base_material_usage(m, NANITE, True)
    errors = list(mel.recompile_material(m) or [])
    if errors:
        raise RuntimeError(f"{path}: material compile failed: {errors}")
    return m


def gltf_snow_ok(m, spec):
    """The saved copy: BaseColor lerped to the spec's current snow colour by the season collection's SnowLies."""
    if not isinstance(m, unreal.Material):
        return False
    mix = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(mix, unreal.MaterialExpressionLinearInterpolate):
        return False
    pins = dict(zip(mel.get_material_expression_input_names(mix), mel.get_inputs_for_material_expression(m, mix)))
    snow, lies = pins.get("B"), pins.get("Alpha")
    if not (isinstance(snow, unreal.MaterialExpressionConstant3Vector) and isinstance(lies, unreal.MaterialExpressionCollectionParameter)):
        return False
    c = snow.get_editor_property("constant")
    want = snow_cover.linear(snow_cover.PARAMS[spec["snow"]])
    return (all(abs(a - b) < 1e-4 for a, b in zip((c.r, c.g, c.b), want))
            and lies.get_editor_property("collection") == eal.load_asset(CALENDAR)
            and str(lies.get_editor_property("parameter_name")) == SNOW_LIES)


def screen_strand_hlsl(profile):
    """#2630: World Position Offset of a thin strand mesh. The web draws the goal nets as 1-pixel GL lines (LineSegments)
    and the export turns each into a 6 mm, four-sided tube; from the touchline a tube is a tenth of a pixel wide and the
    net all but vanished. The offset moves each vertex out along its normal until the tube's radius is `pixels` screen
    pixels (a four-sided tube shows about 1.8 x its radius), never less than its own radius, so it is unchanged up close.
    D is the camera minus the vertex position (cm), N the vertex normal. View.ViewToClip[1][1] is 1 / tan(vertical half
    field of view), so one pixel at distance d covers 2 d / (ViewToClip[1][1] x view height) cm."""
    return (f'float px = 2.0 * length(D) / (View.ViewToClip[1][1] * View.ViewSizeAndInvSize.y);\n'
            f'return N * max(0.0, {profile["pixels"]:g} * px - {profile["radiusCm"]:g});')


def screen_strand(m, profile):
    """#2630: wire screen_strand_hlsl into a copy of the glTF master's World Position Offset."""
    P = unreal.MaterialProperty
    cam = mel.create_material_expression(m, unreal.MaterialExpressionCameraPositionWS, -600, 1400)
    pos = mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -600, 1500)
    pos.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    diff = mel.create_material_expression(m, unreal.MaterialExpressionSubtract, -400, 1450)
    normal = mel.create_material_expression(m, unreal.MaterialExpressionVertexNormalWS, -400, 1600)
    node = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -200, 1450)
    pins = []
    for name in ("D", "N"):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property("description", "Screen strand width")
    node.set_editor_property("code", screen_strand_hlsl(profile))
    links = ((cam, "", diff, "A"), (pos, "", diff, "B"), (diff, "", node, "D"), (normal, "", node, "N"))
    if not (all(mel.connect_material_expressions(*link) for link in links)
            and mel.connect_material_property(node, "", P.MP_WORLD_POSITION_OFFSET)):
        raise RuntimeError(f"{m.get_path_name()}: could not wire the screen strand offset")
    m.set_editor_property("max_world_position_offset_displacement", float(profile["maxOffsetCm"]))


def build_gltf_screen_strand(path, spec, existing):
    """#2630: duplicate Interchange's glTF master (parameter names kept, as build_gltf_forward) with the strand offset."""
    folder, name = path.rsplit("/", 1)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source = eal.load_asset(spec["from"])
    if not isinstance(source, unreal.Material):
        raise RuntimeError(f"{path}: source master {spec['from']} does not exist")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    screen_strand(m, spec["screenStrand"])
    mel.set_base_material_usage(m, NANITE, True)
    mel.recompile_material(m)
    return m


def screen_strand_ok(m, spec):
    if not isinstance(m, unreal.Material):
        return False
    node = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    return (isinstance(node, unreal.MaterialExpressionCustom)
            and node.get_editor_property("code") == screen_strand_hlsl(spec["screenStrand"])
            and m.get_editor_property("max_world_position_offset_displacement") == float(spec["screenStrand"]["maxOffsetCm"]))


def build_gltf_unlit_label(path, spec, existing):
    """#2435: the web's unlit signs and labels (MeshBasicMaterial with a colour map) keep their image on Interchange's
    unlit master (KHR_materials_unlit, the base colour texture times the factor and vertex colour as EmissiveColor). three
    shows that colour C at its exposure and the game's locked exposure is that exposure x 2^EXPOSURE_BIAS, so a copy of the
    master multiplies EmissiveColor by C's display gain (2^-EXPOSURE_BIAS, as the stairwells' baked light, #2431) and by
    the power supply: PowerCut + (1 - PowerCut) x MPC_LundenWeather.PowerAvailable, PowerCut being what a power cut leaves
    on the web (an instance parameter, default 1: unchanged). A copy keeps every parameter name, so an imported instance
    keeps its texture and values when the importer re-parents it here."""
    weather = eal.load_asset(river_material.WEATHER)
    if weather is None:
        raise RuntimeError("Run build_lighting.py before building the unlit label master (it reads MPC_LundenWeather)")
    folder, name = path.rsplit("/", 1)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([spec["from"].rsplit("/", 1)[0]], True)
    source = eal.load_asset(spec["from"])
    if not isinstance(source, unreal.Material):
        raise RuntimeError(f"{path}: source master {spec['from']} does not exist")
    if existing is not None and not eal.delete_asset(path):
        raise RuntimeError(f"could not delete {path} to rebuild it")
    m = unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, source)
    if m is None:
        raise RuntimeError(f"could not duplicate {spec['from']} to {path}")
    prop = unreal.MaterialProperty.MP_EMISSIVE_COLOR
    node = mel.get_material_property_input_node(m, prop)
    out = mel.get_material_property_input_node_output_name(m, prop)
    if node is None:
        raise RuntimeError(f"{path}: {spec['from']} has nothing on EmissiveColor")
    x, y = node.get_editor_property("material_expression_editor_x"), node.get_editor_property("material_expression_editor_y")
    power = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, x - 500, y + 300)
    power.set_editor_property("collection", weather)
    power.set_editor_property("parameter_name", "PowerAvailable")
    cut = scalar_param(m, POWER_CUT, 1.0, x - 500, y + 450)
    supply = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, x - 250, y + 350)
    supply.set_editor_property("const_b", 1.0)
    gain = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, x, y + 350)
    gain.set_editor_property("const_b", river_material.display_gain())
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, x + 300, y)
    if not (mel.connect_material_expressions(cut, "", supply, "A") and mel.connect_material_expressions(power, "", supply, "Alpha")
            and mel.connect_material_expressions(supply, "", gain, "A")
            and mel.connect_material_expressions(node, out, mul, "A") and mel.connect_material_expressions(gain, "", mul, "B")
            and mel.connect_material_property(mul, "", prop)):
        raise RuntimeError(f"{path}: could not multiply EmissiveColor by the display gain and power")
    mel.set_base_material_usage(m, NANITE, True)
    mel.recompile_material(m)
    return m


def unlit_label_ok(m):
    """--check (#2435): unlit, EmissiveColor a Multiply whose other input carries the display gain x power supply, and the
    PowerCut parameter the importer sets."""
    node = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    if (m.get_editor_property("shading_model") != unreal.MaterialShadingModel.MSM_UNLIT
            or not isinstance(node, unreal.MaterialExpressionMultiply)
            or POWER_CUT not in {str(n) for n in mel.get_scalar_parameter_names(m)}):
        return False
    gain = [i for i in mel.get_inputs_for_material_expression(m, node) if isinstance(i, unreal.MaterialExpressionMultiply)]
    return any(abs(g.get_editor_property("const_b") - river_material.display_gain()) < 1e-6 for g in gain)


def stair_daylight_vertex(m, vc, weather, data):
    """Blend before vertex interpolation, then let the existing graph apply power and exposure."""
    uv = mel.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -1150, -430)
    custom = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -770, -420)
    interpolator = mel.create_material_expression(m, unreal.MaterialExpressionVertexInterpolator, -420, -420)
    sources = {"BakedRGB": vc, "DayUV": uv}
    for i, name in enumerate(stair_daylight.PARAMETERS):
        param = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -1150, -300 + i * 90)
        param.set_editor_property("collection", weather)
        param.set_editor_property("parameter_name", name)
        sources[name] = param
    pins = []
    for name in sources:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "Stairwell daylight")
    custom.set_editor_property("code", stair_daylight.hlsl(data))
    if not all(mel.connect_material_expressions(node, "", custom, pin) for pin, node in sources.items()):
        raise RuntimeError("could not wire the stair daylight shader")
    if not mel.connect_material_expressions(custom, "", interpolator, ""):
        raise RuntimeError("could not wire the stair daylight vertex interpolator")
    return interpolator


def stair_detail_pixel(m, color, data):
    """#2521: the web's fragment detail on the interpolated stairwell colour (pixel stage)."""
    texture = eal.load_asset(stair_daylight.TEXTURE)
    if not isinstance(texture, unreal.Texture2D):
        raise RuntimeError(f"Import {stair_daylight.TEXTURE} before building the stairwell daylight master")
    position = mel.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -700, -620)
    uv = mel.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -700, -540)
    tex = mel.create_material_expression(m, unreal.MaterialExpressionTextureObject, -700, -760)
    tex.set_editor_property("texture", texture)
    tex.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    custom = mel.create_material_expression(m, unreal.MaterialExpressionCustom, -300, -560)
    sources = {"Color": color, "WorldCm": position, "SetUV": uv, "Detail": tex}
    pins = []
    for name in sources:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "Stairwell detail")
    custom.set_editor_property("code", stair_daylight.detail_hlsl(data))
    if not all(mel.connect_material_expressions(node, "", custom, pin) for pin, node in sources.items()):
        raise RuntimeError("could not wire the stairwell detail shader")
    return custom


def baked_light_graph(m, spec):
    """#2431: the web's unlit, lamp-baked stairwell surfaces. three.js shows a MeshBasicMaterial colour C at its exposure
    and the game's locked exposure is that exposure x 2^EXPOSURE_BIAS, so C x 2^-EXPOSURE_BIAS renders the web's picture
    at any hour (#2396's probe, #2410's river). The web dims the bake to POWER.emergency in a power cut (setPower)."""
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", bool(spec.get("twoSided")))
    if spec.get("opacity") is not None:  # a transparent MeshBasicMaterial pane: colour x opacity over the scene, as three blends it
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        alpha = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 350)
        alpha.set_editor_property("r", float(spec["opacity"]))
        if not mel.connect_material_property(alpha, "", unreal.MaterialProperty.MP_OPACITY):
            raise RuntimeError("could not connect the baked-light opacity")
    weather = eal.load_asset(river_material.WEATHER)
    if weather is None:
        raise RuntimeError("Run build_lighting.py before building the baked-light master (it reads MPC_LundenWeather)")
    vc = mel.create_material_expression(m, unreal.MaterialExpressionVertexColor, -700, -100)
    data = spec.get("stairDaylight")
    color = stair_detail_pixel(m, stair_daylight_vertex(m, vc, weather, data), data) if data else vc
    power = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -900, 150)
    power.set_editor_property("collection", weather)
    power.set_editor_property("parameter_name", "PowerAvailable")
    supply = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -650, 150)
    supply.set_editor_property("const_a", float(spec["emergency"]))
    supply.set_editor_property("const_b", 1.0)
    tint = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -650, 300)
    tint.set_editor_property("constant", linear(spec.get("color", "#ffffff")))
    gain = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -500, 300)
    gain.set_editor_property("const_b", river_material.display_gain())
    level = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -400, 150)
    out = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -200, 0)
    if not (mel.connect_material_expressions(power, "", supply, "Alpha") and mel.connect_material_expressions(supply, "", level, "A")
            and mel.connect_material_expressions(tint, "", gain, "A") and mel.connect_material_expressions(gain, "", level, "B")
            and mel.connect_material_expressions(color, "", out, "A") and mel.connect_material_expressions(level, "", out, "B")
            and mel.connect_material_property(out, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError("could not wire the baked-light master")


def baked_light_ok(m, spec):
    """--check: unlit, the face and blend settings of the spec, and the emissive output multiplied by the vertex colour."""
    blend = unreal.BlendMode.BLEND_TRANSLUCENT if spec.get("opacity") is not None else unreal.BlendMode.BLEND_OPAQUE
    return (m.get_editor_property("shading_model") == unreal.MaterialShadingModel.MSM_UNLIT
            and m.get_editor_property("blend_mode") == blend
            and bool(m.get_editor_property("two_sided")) == bool(spec.get("twoSided"))
            and baked_light_color_ok(m, spec.get("stairDaylight")))


def baked_light_color_ok(m, data):
    prop = unreal.MaterialProperty.MP_EMISSIVE_COLOR
    if not data:
        return uses_vertex_color(m, prop)
    node = mel.get_material_property_input_node(m, prop)
    if not isinstance(node, unreal.MaterialExpressionMultiply):
        return False
    details = [item for item in mel.get_inputs_for_material_expression(m, node)
               if isinstance(item, unreal.MaterialExpressionCustom)]
    if len(details) != 1 or details[0].get_editor_property("code") != stair_daylight.detail_hlsl(data):
        return False
    pins = dict(zip(mel.get_material_expression_input_names(details[0]), mel.get_inputs_for_material_expression(m, details[0])))
    tex = pins.get("Detail")
    if (not isinstance(pins.get("WorldCm"), unreal.MaterialExpressionWorldPosition)
            or not isinstance(pins.get("SetUV"), unreal.MaterialExpressionTextureCoordinate)
            or not isinstance(tex, unreal.MaterialExpressionTextureObject) or not tex.get_editor_property("texture")
            or tex.get_editor_property("texture").get_path_name().split(".")[0] != stair_daylight.TEXTURE):
        return False
    interpolators = [pins.get("Color")]
    if not isinstance(interpolators[0], unreal.MaterialExpressionVertexInterpolator):
        return False
    inputs = mel.get_inputs_for_material_expression(m, interpolators[0])
    return (len(inputs) == 1 and isinstance(inputs[0], unreal.MaterialExpressionCustom)
            and inputs[0].get_editor_property("code") == stair_daylight.hlsl(data))


def uses_vertex_color(m, prop):
    """True when the expression on `prop` is a Multiply with a VertexColor input (what build_gltf_vertex_color makes)."""
    node = mel.get_material_property_input_node(m, prop)
    return isinstance(node, unreal.MaterialExpressionMultiply) and any(
        isinstance(i, unreal.MaterialExpressionVertexColor) for i in mel.get_inputs_for_material_expression(m, node))


GRAPHS = {"river": river_material.build, "constant": constant_graph, "surface": surface_graph, "tiled": tiled_graph, "glass": glass_graph,
          "grass": grass_graph, "gravel": gravel_graph, BAKED: baked_light_graph, screen_wall.GRAPH: screen_wall.build}


# ---------------------------------------------------------------- assets
def stamp(asset, path, spec):
    eal.set_metadata_tag(asset, "Lunden.Source", spec.get("source") or "")
    eal.set_metadata_tag(asset, "Lunden.Assumption", spec.get("assumption") or "none")
    eal.set_metadata_tag(asset, "Lunden.SpecHash", spec_hash(path, spec))
    eal.set_metadata_tag(asset, "Lunden.Builder", "tools/unreal-engine/python/build_materials.py (#2282)")
    if spec.get("raster"):
        eal.set_metadata_tag(asset, "Lunden.Raster", spec["raster"])
    elif eal.get_metadata_tag(asset, "Lunden.Raster"):
        eal.remove_metadata_tag(asset, "Lunden.Raster")


def build_master(path, spec, existing):
    if spec["graph"] in ("grass", "gravel") and not eal.load_asset(CALENDAR):
        raise RuntimeError("Run build_seasons.py before rebuilding the grass material")
    folder, name = path.rsplit("/", 1)
    if existing is None:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())
    else:
        m = existing
        collection_ids.clear_graph(m)  # #2408: no orphaned collection expression survives a rebuild
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    if spec.get("graph") == backdrop_material.GRAPH:
        backdrop_material.build(m, spec, vector_param, scalar_param)
    elif spec.get("graph") == site_glass.GRAPH:
        site_glass.build(m, spec, linear)
    else:
        GRAPHS[spec.get("graph", "constant")](m, spec)
    if spec.get("graph") != "glass" and spec.get("opacity") is None:  # translucent: the raster path (#2276)
        mel.set_base_material_usage(m, NANITE, True)
    errors = list(mel.recompile_material(m))
    if spec.get("graph") in (site_glass.GRAPH, "tiled") and errors:
        raise RuntimeError(f"{path}: material compile failed: {errors}")
    return m


def build_instance(path, spec, existing):
    folder, name = path.rsplit("/", 1)
    if existing is None:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.MaterialInstanceConstant,
                                                                      unreal.MaterialInstanceConstantFactoryNew())
    else:
        mi = existing
        mel.clear_all_material_instance_parameters(mi)
    parent = eal.load_asset(spec["parent"])
    if parent is None:
        raise RuntimeError(f"{path}: parent {spec['parent']} does not exist")
    mel.set_material_instance_parent(mi, parent)
    # The parameter structs are written directly: in a commandlet a master built in the same run does not yet expose
    # its parameter names to MaterialEditingLibrary's setters (they returned False until the next editor start).
    # tests/test_materials.py checks the names against each master statically, --check against the saved assets.
    scalars, vectors = [], []
    for key, value in spec.get("params", {}).items():
        info = unreal.MaterialParameterInfo()
        info.set_editor_property("name", key)
        if isinstance(value, (str, list)):
            v = unreal.VectorParameterValue()
            v.set_editor_property("parameter_info", info)
            v.set_editor_property("parameter_value", vector(value))
            vectors.append(v)
        else:
            v = unreal.ScalarParameterValue()
            v.set_editor_property("parameter_info", info)
            v.set_editor_property("parameter_value", float(value))
            scalars.append(v)
    mi.set_editor_property("scalar_parameter_values", scalars)
    mi.set_editor_property("vector_parameter_values", vectors)
    overrides = mi.get_editor_property("base_property_overrides")
    overrides.set_editor_property("override_two_sided", bool(spec.get("twoSided")))
    overrides.set_editor_property("two_sided", bool(spec.get("twoSided")))
    mi.set_editor_property("base_property_overrides", overrides)
    if parent.get_blend_mode() in (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED):
        mel.set_material_usage_override(mi, NANITE, True, True)
    mel.update_material_instance(mi)
    return mi


def check(table):
    """--check: every listed asset exists with its current spec hash, source/assumption metadata and the Nanite usage
    the cooked game needs; writes nothing."""
    problems = []
    for path, spec in sorted(table["materials"].items()):
        asset = eal.load_asset(path) if eal.does_asset_exist(path) else None
        if asset is None:
            problems.append(f"{path}: missing")
            continue
        if eal.get_metadata_tag(asset, "Lunden.SpecHash") != spec_hash(path, spec):
            problems.append(f"{path}: stale (spec hash {eal.get_metadata_tag(asset, 'Lunden.SpecHash')} != {spec_hash(path, spec)})")
        if not eal.get_metadata_tag(asset, "Lunden.Assumption") or not eal.get_metadata_tag(asset, "Lunden.Source"):
            problems.append(f"{path}: no Lunden.Source/Lunden.Assumption metadata")
        if asset.get_blend_mode() in (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED):
            usage = mel.has_material_usage(asset, NANITE)
            if isinstance(asset, unreal.MaterialInstanceConstant):
                usage = usage and mel.has_material_usage_override(asset, NANITE)
            if not usage:
                problems.append(f"{path}: no persisted Nanite usage")
        if spec.get("graph") in GROUND_CODE and not seasonal_ground(asset, spec):
            problems.append(f"{path}: incorrect seasonal {spec['graph']} code, or disconnected Month/Autumn/litter inputs (#2433)")
        if spec.get("graph") == backdrop_material.GRAPH and not backdrop_material.check(asset, spec, uses_vertex_color):
            problems.append(f"{path}: incorrect backdrop texture, vertex-colour wiring, or face settings")
        if spec.get("graph") == screen_wall.GRAPH and not screen_wall.check(asset):
            problems.append(f"{path}: incorrect screen-wall texture, roughness or UV wrapping")
        if spec.get("graph") == site_glass.GRAPH and not site_glass.check(asset, spec, uses_vertex_color):
            problems.append(f"{path}: incorrect reflection shader, vertex tint, or raster setting")
        if spec.get("graph") == "river":
            problems.extend(f"{path}: {error}" for error in river_material.check(asset, spec))
        if isinstance(asset, unreal.Material):
            problems.extend(f"{path}: {error} (its collection was rebuilt; run build_materials.py)"
                            for error in collection_ids.unresolved(asset))
        if spec.get("graph") == BAKED and not baked_light_ok(asset, spec):
            problems.append(f"{path}: incorrect unlit settings or baked vertex-colour wiring")
        if spec.get("graph") == "glass" and not glass_ok(asset):
            problems.append(f"{path}: glazing is not translucent Surface ForwardShading")
        if spec.get("graph") == GLTF_FORWARD and not gltf_forward_ok(asset, spec):
            problems.append(f"{path}: incorrect Surface ForwardShading or daylight opacity wiring")
        if spec.get("graph") == GLTF_MIRROR_TINT and not mirror_tint_ok(asset, spec):
            problems.append(f"{path}: incorrect mirror tint colour, emissive or specular wiring")
        if spec.get("graph") == GLTF_FROST and not gltf_frost_ok(asset, spec):
            problems.append(f"{path}: BaseColor / Roughness / Metallic not through the current frost step of {spec.get('frost')}")
        if spec.get("graph") == GLTF_CAP and not gltf_cap_ok(asset, spec):
            problems.append(f"{path}: BaseColor / Roughness / Metallic not through the current snow cap step")
        if spec.get("graph") == GLTF_WET and not gltf_wet_ok(asset, spec):
            problems.append(f"{path}: BaseColor / Roughness / EmissiveColor not through the current wet step of {spec.get('wet')}")
        if spec.get("graph") == GLTF_SNOW and not gltf_snow_ok(asset, spec):
            problems.append(f"{path}: BaseColor not lerped to the snow colour by {SNOW_LIES}")
        if spec.get("graph") == GLTF_STRAND and not screen_strand_ok(asset, spec):
            problems.append(f"{path}: incorrect screen strand World Position Offset")
        if spec.get("graph") == GLTF_LABEL and not unlit_label_ok(asset):
            problems.append(f"{path}: not unlit, or EmissiveColor not multiplied by the display gain and {POWER_CUT} supply")
        if spec.get("graph") == GLTF_VC and not uses_vertex_color(asset, VC_OUTPUTS[spec["output"]]):
            problems.append(f"{path}: {spec['output']} is not multiplied by the vertex colour")
        if "parent" in spec:
            parent = eal.load_asset(spec["parent"])
            names = {str(n) for n in mel.get_vector_parameter_names(parent)} | {str(n) for n in mel.get_scalar_parameter_names(parent)}
            params = spec.get("params", {})
            if spec["parent"] == "/Game/Lunden/Materials/M_LundenTiled":
                # All other tiled instances must keep the original night response.
                params = {"NightDiffuse": 1.0, **params}
            missing = sorted(set(params) - names)
            if missing:
                problems.append(f"{path}: parent has no parameter(s) {missing}")
            for key, value in params.items():
                got = (mel.get_material_instance_vector_parameter_value(asset, key) if isinstance(value, (str, list))
                       else mel.get_material_instance_scalar_parameter_value(asset, key))
                want = vector(value) if isinstance(value, (str, list)) else float(value)
                if isinstance(value, (str, list)):
                    off = max(abs(got.r - want.r), abs(got.g - want.g), abs(got.b - want.b))
                else:
                    off = abs(got - want)
                if off > 1e-4:
                    problems.append(f"{path}: {key} is {got}, spec {want}")
            faces = asset.get_editor_property("base_property_overrides")
            two_sided = faces.get_editor_property("override_two_sided") and faces.get_editor_property("two_sided")
            if bool(spec.get("twoSided")) != two_sided:
                problems.append(f"{path}: two-sided override is {two_sided}, spec {bool(spec.get('twoSided'))}")
        if eal.get_metadata_tag(asset, "Lunden.Raster") != (spec.get("raster") or ""):
            problems.append(f"{path}: Lunden.Raster is {eal.get_metadata_tag(asset, 'Lunden.Raster')!r}, spec {spec.get('raster')!r}")
        unreal.log(f"LUNDEN_MATERIAL_CHECK {path}: assumption = {eal.get_metadata_tag(asset, 'Lunden.Assumption')}")
    for p in problems:
        unreal.log_error("LUNDEN_MATERIAL_CHECK " + p)
    if problems:
        raise RuntimeError(f"{len(problems)} material problems")
    unreal.log(f"LUNDEN_MATERIALS_CHECK_OK {len(table['materials'])} materials")


def build_entries(materials, force=False):
    entries = sorted(materials.items(), key=lambda kv: ("parent" in kv[1], kv[0]))  # masters first
    made = kept = 0
    for path, spec in entries:
        existing = eal.load_asset(path) if eal.does_asset_exist(path) else None
        want = spec_hash(path, spec)
        if (existing is not None and not force and eal.get_metadata_tag(existing, "Lunden.SpecHash") == want
                and (spec.get("graph") not in GROUND_CODE or seasonal_ground(existing, spec))
                and (spec.get("graph") != backdrop_material.GRAPH or backdrop_material.check(existing, spec, uses_vertex_color))
                and (spec.get("graph") != screen_wall.GRAPH or screen_wall.check(existing))
                and (spec.get("graph") != site_glass.GRAPH or site_glass.check(existing, spec, uses_vertex_color))
                and (spec.get("graph") != BAKED or baked_light_ok(existing, spec))
                and (spec.get("graph") != GLTF_LABEL or unlit_label_ok(existing))
                and (spec.get("graph") != GLTF_FORWARD or gltf_forward_ok(existing, spec))
                and (spec.get("graph") != GLTF_MIRROR_TINT or mirror_tint_ok(existing, spec))
                and (spec.get("graph") != GLTF_STRAND or screen_strand_ok(existing, spec))
                and (spec.get("graph") != GLTF_FROST or gltf_frost_ok(existing, spec))
                and (spec.get("graph") != GLTF_SNOW or gltf_snow_ok(existing, spec))
                and (spec.get("graph") != GLTF_CAP or gltf_cap_ok(existing, spec))
                and (spec.get("graph") != GLTF_WET or gltf_wet_ok(existing, spec))
                and (spec.get("graph") != "glass" or glass_ok(existing))
                and not (isinstance(existing, unreal.Material) and collection_ids.unresolved(existing))):
            unreal.log(f"LUNDEN_MATERIAL {path}: kept (spec {want})")
            kept += 1
            continue
        build = (build_instance if "parent" in spec else build_gltf_vertex_color if spec.get("graph") == GLTF_VC
                 else build_gltf_unlit_label if spec.get("graph") == GLTF_LABEL
                 else build_gltf_forward if spec.get("graph") == GLTF_FORWARD
                 else build_gltf_mirror_tint if spec.get("graph") == GLTF_MIRROR_TINT
                 else build_gltf_frost if spec.get("graph") == GLTF_FROST
                 else build_gltf_snow if spec.get("graph") == GLTF_SNOW
                 else build_gltf_cap if spec.get("graph") == GLTF_CAP
                 else build_gltf_wet if spec.get("graph") == GLTF_WET
                 else build_gltf_screen_strand if spec.get("graph") == GLTF_STRAND else build_master)
        asset = build(path, spec, existing)
        stamp(asset, path, spec)
        if not eal.save_loaded_asset(asset, only_if_is_dirty=False):
            raise RuntimeError(f"could not save {path} (is it locked with git lfs lock and writable?)")
        made += 1
        unreal.log(f"LUNDEN_MATERIAL {path}: {'updated' if existing else 'created'} (spec {want})")
    unreal.log(f"LUNDEN_MATERIALS_OK {made} written, {kept} kept")


def set_river_data(materials, surface):
    for spec in materials.values():
        if spec.get("graph") == "river":
            spec["river"] = surface


def prepare_landscape_materials(table, check_only, river_surface):
    """Build or check the generated backdrop and water masters shared by fond and omgivning."""
    materials = table["materials"]
    masters = {path for path, spec in materials.items() if spec.get("graph") == backdrop_material.GRAPH}
    subset = {path: spec for path, spec in materials.items() if path in masters or spec.get("parent") in masters}
    if river_surface:  # Older zone GLBs use plain glTF water and have no river frame.
        subset.update((path, spec) for path, spec in materials.items() if spec.get("graph") == "river")
        set_river_data(subset, river_surface)
    if check_only:
        check({"materials": subset})
    else:
        build_entries(subset)


def prepare_generated_materials(table, check_only):
    """Build or check the generated masters before the zone rules load their material assets.

    The screen-wall master is the parent of the versioned MI_LundenScreenWall instance (#2506).
    These masters live under /Game/Lunden/Generated/ (Git-ignored). The importer makes them on
    each machine and keeps already current assets.
    """
    graphs = (BAKED, GLTF_LABEL, GLTF_FORWARD, GLTF_MIRROR_TINT, GLTF_STRAND, GLTF_FROST, GLTF_SNOW, GLTF_CAP, GLTF_WET, screen_wall.GRAPH)
    subset = {path: spec for path, spec in table["materials"].items()
              if spec.get("graph") in graphs or (spec.get("graph") == site_glass.GRAPH and "siteGlass" in spec)}
    if not subset:
        return
    if check_only:
        check({"materials": subset})
    else:
        build_entries(subset)


def set_translucent_light(materials, measurements):
    """#2810: the export's window light data for the common translucent glTF master (its spec hash follows it). Set here
    rather than in material-map.json, whose hash is part of every zone's import stamp."""
    data = measurements.get("site", {}).get("windowDaylight")
    for path in translucent_light.MASTERS:
        if data is None:
            raise RuntimeError("Re-export the world: the translucent glTF master needs site.windowDaylight (#2810)")
        materials[path]["translucentLight"] = data


def set_ground_data(materials, measurements):
    """#2433: the leaf-litter and gravel numbers of the export for every entry with `litter` (its spec hash follows them)."""
    data = ground_litter.spec_data(measurements)
    for spec in materials.values():
        if spec.get("litter"):
            spec["ground"] = {"leafLitter": data["leafLitter"]} if spec.get("graph") == "tiled" else data


def main(argv):
    with open(os.path.join(repo_root(), "tools", "unreal-engine", "material-map.json"), encoding="utf-8") as f:
        table = json.load(f)
    with open(os.path.join(repo_root(), "unreal", "Lunden", "Import", "measurements.json"), encoding="utf-8") as f:
        measurements = json.load(f)
    # #2565. Limit the night calibration to the Å-husen instance. Like the lighting
    # inputs below this only affects its spec hash, leaving zone import keys intact.
    brick = table["materials"]["/Game/Lunden/Materials/MI_LundenFacadeBrickAHus"]
    brick["params"]["NightDiffuse"] = 0.65
    brick["assumption"] += ". Night diffuse gain 0.65 (guess from the November A and C comparisons, #2565)"
    surface = measurements["site"].get("riverSurface")
    if not surface:
        raise RuntimeError("Re-export the world to include the river surface measurements")
    set_river_data(table["materials"], surface)
    set_ground_data(table["materials"], measurements)
    set_translucent_light(table["materials"], measurements)
    site_glass.set_source(table["materials"], measurements)
    snow_cover.ensure_collection("--check" in argv)  # #2609: SnowCover / SnowLies on the season collection
    frost_cover.ensure_collection("--check" in argv)  # #2610: FrostCover on the season collection
    textures = {**ground_litter.texture_specs(measurements), **snow_cover.texture_specs(measurements),
                **asphalt_surface.texture_specs(), **court_brick.texture_specs()}
    if "--check" in argv:
        problems = ground_litter.check_textures(measurements, textures)
        for p in problems:
            unreal.log_error("LUNDEN_MATERIAL_CHECK " + p)
        if problems:
            raise RuntimeError(f"{len(problems)} ground texture problems")
        return check(table)
    scratch = os.path.join(repo_root(), "unreal", "Lunden", "Saved", "ground-textures")
    for path, what in ground_litter.build_textures(measurements, scratch, textures).items():
        unreal.log(f"LUNDEN_MATERIAL {path}: {what}")
    build_entries(table["materials"], "--force" in argv)


if __name__ == "__main__":
    main(sys.argv[1:])
