# #2696 Unreal: several fish species, catches and release in Höje å

PIE `Editor.Python.Lunden.test_river_fishing` with `-WithRhi` (UE 5.8.4, L_Lunden), real E and mouse input, the sky
clock stopped so the river fish of #2664 hold still. [result.json](result.json).

Source measurements: `tools/unreal-engine/fishing-contract.json` (`node tools/unreal-engine/fishing-contract.mjs --check`)
runs the web's own `Fishing.appetite()`, `fishSpec`, `catchCm` and river frame; `node --test
tools/unreal-engine/river-fishing-export.test.mjs` (5/5) checks the export against them.

| Check | Web rule | Unreal |
|---|---|---|
| Under the bridge | no fish within 10 m: no bite, hint after 45 s | nearest fish 35 m, weight 0, "Inga fiskar i närheten – prova ett annat ställe" |
| Perch (fish 0), float 3.5 m away | 1.2 × (1 − 3.5/10) = 0.78, hazard 0.039/s | 0.78, 0.039/s |
| Roach (fish 4) | 1.4 × 0.65 = 0.91 | 0.91 |
| Pike (fish 2) | 0.6 × 0.65 = 0.39 | 0.39 |
| Missed bite | window 1.6 s, the fish shy 25 s | 1.69 s, shy 25 s, no bite while shy |
| Caught lengths | catchCm(id, 0): 23, 14, 55 cm | 23, 14, 55 cm, each species' own model at that length |
| Reach | more than 22 m from the float reels in | "Linan vevades in" |
| Rod lying away | back under the bridge after 240 s | back under the bridge |

| Picture | What it shows |
|---|---|
| ![](unreal-bridge-no-fish.png) | The float under the road bridge: no fish near, the idle hint. |
| ![](unreal-catch-perch.png) | A perch, 23 cm, in the hand: "Du fick en abborre, 23 cm!" and "E Släpp tillbaka i ån" while looking at the water. |
| ![](unreal-catch-roach.png) | A roach, 14 cm (put down on the bank and taken again in the test). |
| ![](unreal-catch-pike.png) | A pike, 55 cm. |
| ![](unreal-released.png) | The pike released: "Du släppte tillbaka en gädda i ån."; the fish swims on. |

No web pictures: the web's catches need the room's fish at the same moment and a long random wait; the comparison is the
contract's numbers above. Release is an Unreal addition the issue asks for (the web keeps every catch). The web's rod has
no bait (its only bait is the swimmer's mussel lure, #2965). The orange on-screen warning about directional lights is the
editor's own message, tracked in #2754.
