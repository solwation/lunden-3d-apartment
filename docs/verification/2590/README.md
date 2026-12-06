# Salmon hall wall at graphics level Lägsta (#2590)

OLW-B-W11, Windows 11, UE 5.8.4, 2026-12-06.

**Cause.** Lägsta is overall scalability 0. The engine's `BaseScalability.ini` `[ShadowQuality@0]` sets
`r.ShadowQuality=0` (no shadows at all) and `r.LightFunctionQuality=0`. Lunden's interiors are lit by the Sun through
real walls and roofs, so at level 0 the low December sun shone straight through the building onto every wall facing
it. The hall wall turned salmon (the sun's warm low colour) and the black picture brown. The night start of the signed
0.2.9 test client at 01:00 showed no salmon wall at either level, as expected with the sun down.

**Fix.** `unreal/Lunden/Config/DefaultScalability.ini` overrides four `[ShadowQuality@0]` values:
`r.ShadowQuality=1`, `r.LightFunctionQuality=1` (the stair lamps' generated occlusion masks, #2369/#2381),
`r.Shadow.CSM.MaxCascades=2` and `r.Shadow.MaxCSMResolution=1024` (the web's Lägsta keeps a 1024 sun shadow map).
With only `r.ShadowQuality=1` the engine's single 512 cascade still let sunlight through the upper bedroom wall
and onto the living-room wall (run 3, `cL0`: 4.8 and 3.7 mean RGB levels from level 2; two 1024 cascades: 3.1 and 1.9).

**Method.** `capture-2590.py` wraps `tools/unreal-engine/tests/capture_lighting.py` (UnrealEditor-Cmd, D3D12 SM6,
`-RenderOffScreen`, game exposure, 1280×720) and runs console commands before each shot. `scene-run4.json` has the cameras.
The date is 2 December 2026 at 14:00, clear, lamps off. The capture script uses cascaded shadow maps
(`r.Shadow.Virtual.Enable 0`), the worst case and the no-VSM fallback. The "after" and "level 2" images are run 4: the
project ini alone (`Scalability 0` / `Scalability 2`, no console overrides). The log read back `r.ShadowQuality` 1,
`r.LightFunctionQuality` 1, 2 cascades and 1024 at level 0, and 5, 1, 4 and 2048 at level 2. The "before" images are run 3 with the engine's values set
explicitly (`r.ShadowQuality 0`, `r.LightFunctionQuality 0`, one 512 cascade). No Shipping client was rebuilt.

**Images** (left: Lägsta before, middle: Lägsta after, right: level 2):

| View | Mean abs. RGB difference from level 2, before → after |
| --- | --- |
| `downstairs-day.png` (the issue's hall, picture on the right) | 10.3 → 0.8 |
| `living-room-day.png` | 8.1 → 3.1 |
| `upper-floor-day.png` | 8.7 → 2.5 |
| `start-day.png` (outdoors, street side) | 9.7 → 4.8 |

Hall wall crop (x 1000–1270, y 100–600) mean RGB: before 245/215/191, after 203/201/195, level 2 202.9/200.6/195.0.
Picture crop (x 800–880, y 280–520): before 102/76/52, after 45.3/43.9/42.8, level 2 45.5/44.2/43.2.

Evening shots (22:00, all lamps, hall and stairs) changed by 0.7 levels between the engine's level 0 and the fix, so
the light-function override has no measurable effect in these views.

**Remaining level-0 differences** (lower shadow quality, not leaks): softer, wider sun patches by the upper bedroom window;
blotchy shadows on the living-room cabinet doors; outdoors the tower's and houses' long street shadows are missing at
Lägsta (the engine's `r.Shadow.DistanceScale=0.6` and `r.Shadow.RadiusThreshold=0.06` stay; the web's Lägsta shadow box
is ±14 m around the player too).
