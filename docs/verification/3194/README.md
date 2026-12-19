# #3194 verification: the mallards change clips smoothly in Unreal

Unreal pictures from `tools/unreal-engine/tests/test_river_ducks.py` (PIE in `L_Lunden`, RHI). A fade is motion, so the
pictures only show that the clips and the sleep pose still play through the new AnimBlueprint; the fade itself is in the
numbers below.

| Picture | What it shows |
|---|---|
| `dabble.jpg` | The female joined mid-dabble at the hour's clip time, head under and tail up |
| `sleep-0.jpg` | The female on her roost before dawn once the sleep pose has eased in (neck tucked) |
| `takeoff.jpg` | The take-off clip from its start after a run at the bird |

## Checks

| Check | Result |
|---|---|
| `test_river_ducks.py` | passed (`unreal-result.json`): every scene through `ABP_LundenRiverDuck_<zone>` at the hour's clip time (the controller's `ClipTimes`); the stroke-to-eat fade in slow motion moves the head over 11 frames and about 0.18 s (largest step 0.43 of 2.0 cm); the sleep pose eases out at 1.8/s (0.95, 0.80, 0.70, 0.63, 0.58 over 0.3 s); the stroke's bob, the wake, calls, greeting and take-off as before |
| `test_duck_feed.py` | passed: the eat clip through `ShowClip`, back to the day |
| `test_duck_lure.py` | passed: the lure's gaits, the roosting bird woken by bread and asleep again |
| `build_hand.py --check` | LUNDEN_HAND_OK (the hand calls `Feed` on the rebuilt controller) |
