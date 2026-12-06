# #2651 verification: washing up by hand in Unreal (first slice)

Scope of this slice: the web's washing up by hand (`src/dishes.js` `wash`) and the saved cleanliness of the kitchen's
plates, drinking glasses and utensils, for the active local player. The dishwasher is #2892, the laundry #2891.

## Checks

- `node tools/unreal-engine/dishes-contract.mjs --check` and `node tools/unreal-engine/tasks-contract.mjs --check`.
- `build_dishes.py --check`, `build_tasks.py --check`, `build_hand.py --check` (the hand's build step still ends with
  exit 1 because of #2867; `LUNDEN_HAND_OK` and its check pass).
- `test_dishes` (PIE on `L_Lunden`, RHI, real E presses): see `result.json`.
- `tests/dishes-web.cjs` (the web half, offline): `web-summary.json`.

## Images

| file | shows |
|---|---|
| `web-plates-dirty.png`, `web-plates-washed.png` | web: the plates' cabinet open, plate 0 dirty, then washed |
| `web-glasses-dirty.png` | web: the glass cabinet open, glass 1 dirty |
| `plates-dirty.png`, `plates-washed.png` | Unreal: the top plate (slot 2) soiled, tinted brown, then taken, washed at the tap with E and put back |
| `glasses-dirty.png`, `glasses-after-restart.png` | Unreal: the open glass cabinet; the drinking glasses do not show in this scene capture (see below). The glass's saved dirty level and tint are checked by numbers in `result.json` |

## Visible differences (web vs Unreal)

- Dirt: the web draws smears, crumbs, a milk film or a cup ring (`lifemodels.js`); Unreal tints the thing darker.
- No scrub animation, hand reach or `sfx.handwash` in Unreal; no Swedish refusal texts.
- The drinking glasses are invisible in the Unreal glass-cabinet capture while the web shows three. It is not settled
  whether this is the capture (translucent glass in a SceneCapture2D) or the game; reported to the conductor.
- From these camera angles the web's dirt (smears on the bottom plate, the milk film in the glass) hardly shows.

## Result

`test_dishes` passed all 15 checks (`result.json`, LUNDEN_DISHES_TEST_OK, UE 5.8.4, source on top of 8f5c8340).
