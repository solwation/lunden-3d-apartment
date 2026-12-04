# L1007 staircase contrast in Windows Unreal

The shaft wall and the tops of the stair treads now receive less unoccluded diffuse window fill as daylight fades. The material uses the inward-facing stair wall and three tread flights from the web staircase topology. It returns to full receiver lighting under daytime conditions. The risers and adjacent hall retain their existing lighting. Lamp masks, direct lighting, and the time and exposure controls stay in their normal paths.

## Matched captures

All views use the original #2369 poses at 640 × 360 and a vertical field of view of 72°. The evening shots use 21 June 2026 at 22:00 in clear weather, with the regular lamps on. The daytime controls use 14:00 with the lamps off. Unreal captures use the regular game viewport in L_Lunden under stock UE 5.8.4 with D3D12, Hög, and Virtual Shadow Maps. The camera, synthetic save, live clock, and all 28 observed light-function bindings were checked in game. The current web staircase image matches the earlier reference byte for byte.

## Cause and scope

Disabling window diffuse fill for one diagnostic frame lowered mean linear sRGB luminance on the treads from 0.04805 to 0.00919. Turning off the room lamps alone left the shaft at 0.06983, while removing window diffuse fill lowered its luminance in the receiver isolation pass. The material adjustment is limited to the hemisphere term at the receiver planes. The receiver gains ramp during twilight and reach a minimum of 0.55 on the shaft face and 0.58 on the tread tops. Source Ambient is disabled in this configuration. Light colour temperature is tracked separately in #2384.

The two authored packages are the regenerated window daylight material and the sky Blueprint that holds the canonical lighting spec. The scoped spec comparison verified exactly three changed inputs, namely the window builder, the optional stair receiver metadata, and the resulting window shader. Older exports without receiver metadata keep the previous shader bytes. The other 293 authored files and all 29 generated lighting packages were checked against their pre-bake hashes.

## Saved-package verification

| L1007 measurement | Stock Unreal / web | Saved Unreal / web |
| --- | ---: | ---: |
| Shaft wall | 2.577 | 1.034 |
| Tread tops | 1.697 | 0.979 |
| Risers | 1.238 | 1.238 |
| Hall door | 0.869 | 0.869 |
| Staircase full frame | 0.920 | 0.897 |
| Living room, day | 0.991 | 0.999 |
| Living room, evening | 0.995 | 0.992 |
| Upper floor, evening | 0.916 | 0.916 |

These ratios use mean linear sRGB luminance in the registered #2369 crops. Both target areas and all four full frames meet the accepted 0.80–1.25 range. The 14:00 staircase control moved by −0.027% over the full frame. Its largest registered crop change was 0.22%. The matched lamps-on and lamps-off views retained a 0.529 luminance difference at the hall door and a 0.024 difference at the risers. The table uses the newly reloaded production material. A separate stock → candidate → stock test restored the original crop luminance to within 0.00019.

A cold stock `build_lighting.py --check` passed all 28 staircase light functions. The ordinary stock build reused the lighting assets and level without saving. The subsequent hidden gameplay fixture passed and saved six original viewport screenshots. The four matched views above have unedited source images here. The exact capture settings and measurements are in [capture.json](capture.json) and [luminance.json](luminance.json).
