# Park bush in the garage box, Unreal vs web (#2516)

All views are 1440 × 810 and use the #2449 camera poses ([web](web-views.json), [Unreal](unreal-scene.json)), clear
weather and 21 June 2026 at 14:00 with the lamps off. Web: `tools/unreal-engine/capture-web-views.cjs` at Ultra with
time frozen. Unreal "before/after": `tests/capture_vegetation.py` (commandlet, the game's locked exposure, CSM instead
of VSM, [metadata](unreal-capture.json)). Unreal "game view": an ordinary PIE game viewport at graphics profile Hög
(virtual shadow maps on, [metadata](unreal-game-capture.json)). The crops and the L* method are the same as in
[#2449](../2449/README.md). [Measurements](comparison.json).

## What the bush is

The bush is courtyard perennial no. 6 (`courtyard-shrubs`, `MI_LundenPerennial`, child of the leaf master
`M_LundenFoliage`). It stands under the crowns of the two park trees.

## Change: radial normal on both card faces

`src/foliage.js` keeps a card's radial normal on its back face (`faceDirection = 1.0`). Unreal flips a tangent-space
normal on the back face of a two-sided material (`MaterialTemplate.ush`, `TwoSidedSign`), so back-facing cards turned
dark. The leaf master now uses an unflipped world-space normal (`VertexNormalWS`). `build_vegetation.py` rebuilt only
`M_LundenFoliage`. `build_vegetation.py --check` passes (`LUNDEN_VEGETATION_CHECK_OK`).

| Crop | Web | Unreal before | Unreal after | Unreal game view after |
| --- | ---: | ---: | ---: | ---: |
| Bush core, mean L* | 71.9 | 54.6 | 54.7 | 55.3 |
| Bush core, mean sRGB | 126/194/105 | 81/146/73 | 81/146/73 | 86/147/74 |
| Neighbouring grass, mean L* | 45.7 | 49.0 | 48.9 | 47.8 |
| Courtyard crown, green-pixel L* | 56.0 | 51.4 (−8.1%) | 57.1 (+2.0%) | 57.2 (+2.2%) |
| Courtyard crown, green-pixel HSL saturation | 0.272 | 0.342 (×1.26) | 0.284 (×1.04) | 0.281 (×1.03) |

The change brings the courtyard crowns close to the web. The bush does not change because its visible cards face
the camera.

![Bush crops](park-bush.jpg)

![Courtyard crown crops](courtyard-crown.jpg)

## Remaining cause: the web's foliage receives no shadows

The diagnostic game views switch off shadow casting in memory, one mesh group at a time:

| Game view, Hög | Bush L* | Grass L* |
| --- | ---: | ---: |
| ordinary | 55.3 | 47.8 |
| the perennials cast no shadows | 55.3 | 47.7 |
| the tree crowns cast no shadows | 67.6 | 65.9 |
| commandlet, all dynamic shadows off | 77.2 | 70.4 |

The bush is not darkened by its own shadow. It stands in the shadow of the tree crowns above it. On the web, the leaf
meshes in `surroundings.js` (`tree-crowns`) and `courtyard.js` (`courtyard-shrubs`) set only `castShadow`. Those meshes therefore receive
no shadows and stay sunlit under a crown. Unreal has no per-primitive switch that stops an opaque or masked surface
from receiving shadows. Matching the web's 72 L* would need a separate unshadowed sun light for foliage, for example
on its own lighting channel. That change affects the whole lighting setup and is not part of this issue.

![Full view, web and Unreal game view](park-full.jpg)
