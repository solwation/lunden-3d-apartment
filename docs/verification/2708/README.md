# #2708: the courtyard slide ride in Unreal

Web revision: `bef341a6d` (branch `issue-2708`; `src/slidemovement.js`, `COURTYARD.slide` unchanged on `origin/main` 96d70edb2).
Windows build: UE 5.8.4-58902052 editor PIE (`-WithRhi`, D3D11) on OLW-B-W11, stock `/Game/Lunden/Maps/L_Lunden`, 14:00 on 15 June, clear.

## Height-movement inventory (web)

| Mode | Web source | Route | Unreal |
|---|---|---|---|
| Slide ride: ladder, deck, chute, off | `src/slidemovement.js` (#1414), `src/courtyard.js` (#681), `COURTYARD.slide`, main.js `use` / `updateFocus` | the playground slide in the courtyard (web x -27.3, z 28.6) | ported here |
| Jetpack flight | `src/jetpack.js` (#359), `JETPACK` | from its hook in the garage; outdoors over roofs and the courtyard | not ported: its own issue |
| Spider suit: wall climb, web swing, fling | `src/spidersuit.js` (#597, #600, #636), `player.climb` / `swing` / `fling` | from the MALM drawer; the house facades | not ported: its own issue |
| Sliding down steep ground | `src/farwalk.js` `slopeAt` / `slideAt` (#1281), `WALK.maxSlope` | the Höje å valley slopes | not ported |

## Pictures (web left, Unreal right; same ride time)

| | Web | Unreal |
|---|---|---|
| At the ladder (the prompt) | ![](web-ladder.jpg) | ![](unreal-ladder.jpg) |
| On the deck, 1.8 s | ![](web-deck.jpg) | ![](unreal-deck.jpg) |
| In the chute, 2.2 s | ![](web-chute.jpg) | ![](unreal-chute.jpg) |
| Off at the end, looking back | ![](web-after.jpg) | ![](unreal-after.jpg) |

The web's pictures come from `tools/unreal-engine/tests/slide-web.cjs` (the page's own `use` → `SlideRide`); `web-slide.json`
has the eye and phase of each. At the ladder the web stands 1.4 m back and hides the prompt in touch mode; Unreal stands 0.6 m back.

## Checks

- `node tools/unreal-engine/slide-contract.mjs --check` and `node --test tools/unreal-engine/tests/slide-contract.test.mjs`: 4/4.
- `tests/test_slide_ride.py` (PIE `-WithRhi`), `unreal-result.json`: the prompt; E starts; the view east and 17.2 degrees down;
  eye and camera within 0.68 cm of the web's `slideSample` over 22 samples; phases approach, climb, sit, slide, runout,
  exit; off at the first exit spot; walking again with the standing eye and collision, W walks off; Space in the climb
  returns to the start; E from the chute side shows "Gå till stegen med tomma händer och utan annan utrustning".

## Mode changes tried

Walk → ride (E at the ladder), ride → walk at the end, ride → walk by Space cancel, a blocked start from the wrong side.
Not tried: C or pad cancel (same branch as Space), the start from the deck (in the contract, not in PIE).
