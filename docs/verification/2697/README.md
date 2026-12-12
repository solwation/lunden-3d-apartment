# #2697 Unreal: keep, store and cook your own catch

PIE `Editor.Python.Lunden.test_river_catch` with `-WithRhi` (UE 5.8.4, L_Lunden), real E, F1–F6 and mouse input.
[result.json](result.json) has the 24 checks, all green, and the save before and after the restart.
`test_river_fishing` (#2696) runs on the hand-based catch too: landed into the hand, put down and taken, released.

Source measurements: `tools/unreal-engine/fishing-contract.json` `keep` (`node tools/unreal-engine/fishing-contract.mjs --check`)
builds real web `CaughtFish` objects and reads their `paint()` colour, roughness and metalness at cook 0/8/16/29/42 for every
species, the bite shortening, the pan's `cookRate('caughtFish', 'pan')` and the save entry `keep.js` writes.
`node --test tools/unreal-engine/river-fishing-export.test.mjs` (6/6) checks the export against them.

| Check | Web rule | Unreal |
|---|---|---|
| Landing | the fish goes to the hand as a `CaughtFish` with species and length | roach 14 cm, perch 23 cm: species model, length scale, raw white, roughness 0.45 / metal 0.1 |
| Store and take out | pocketable (🐟) | F-key to another place hides it in the inventory, its own key takes it out |
| Put down | ordinary put down | the perch on the worktop beside the hob |
| Reopen, same profile | `keep.js` saves sp, cm, raw, ck, b and pose | after a PIE restart: the same species, length, cook, bites and identity; the roach in its place, the perch where it lay |
| Raw bite | "Fisken är rå – grilla eller stek den först" | the same, no bite taken |
| Into the pan | `fryCatch`: an unbitten catch at the pan on the hob | E on the pan lays it in; it rides with the pan |
| Cooking rate | 1.25 per s in the pan | 1.26–1.34 per s (2 s sampled at 2–3 fps) |
| Colour at cook ≈ 19 | `paint()` golden → char × skin / lum, roughness 0.7, metal 0 | linear (0.6151, 0.2537, 0.0618) against (0.6151, 0.2537, 0.0618); 0.7 / 0 |
| Busy pan | "Stekpannan är upptagen" | the same for the perch while the roach fries |
| Out of the pan | stops cooking | the same |
| Eating | four bites, each shortening it, the last eats it | the same; the catch is free again |

| Picture | What it shows |
|---|---|
| ![](unreal-kept-roach-in-hand.png) | The roach just landed, in the hand by the river (night). |
| ![](unreal-kept-perch-on-worktop.png) | The perch put down on the kitchen worktop. |
| ![](unreal-roach-frying.png) | The roach in the pan on the hob, starting to brown; the perch on the worktop. |
| ![](unreal-roach-fried.png) | The roach fried golden brown. |

The pictures are taken at the game's clock (night, the kitchen lamps off) to keep the run short: the colours are proved by
the parameter checks above rather than by the image. Deviations, documented in `docs/development/unreal.md`: the identity
is a serial number per profile (the web's 32-hex drop id serves the shared drop journal, not ported); every catch is held
at the pose of a 30 cm fish; grills and the oven are not ported (#2873, #2872), so the pan is the only cooker; catches are
not shared with other players. Release into the river is the #2696 Unreal addition. No web pictures: the comparison is the
contract's numbers.
