# #2954 verification: the squirrels' tail, head, paws and smooth clip changes in Unreal

Unreal pictures from `tools/unreal-engine/tests/test_squirrel_motion.py` (PIE in `L_Lunden`, RHI): a shared `sq` row puts
"Vitsvansen" on the court in front of the player start, standing still, eating, running and climbing. The climbing picture
is `test_squirrels.py`'s scene `2-climbing` (the baked day on its trunk, with the new layer). No web half: the web's
own pictures of the same life are #2128's.

| Picture | What it shows |
|---|---|
| `1-still-a.jpg`, `1-still-b.jpg` | The same still squirrel 0.7 s apart: the head has jerked to another look and the tail's S-wave has moved |
| `2-eating.jpg` | Eating: the forearms folded up to the mouth (`eatPaws`), after the 0.15 s cross-fade from idle |
| `3-running.jpg` | Running at rate 2: the hop's bounce and the tail swinging against it |
| `4-climbing.jpg` | Climbing the trunk on its baked day through the look's AnimBlueprint |

## Checks

| Check | Result |
|---|---|
| `test_squirrel_motion.py` | 10/10 (`unreal-result.json`): the look's AnimBlueprint, the body `HAUNCH` (6.5 cm) ahead of the haunch, the tail waves (tip moves ~5 cm) and the head jerks (~60°, 11 jerks in 9 s) while still, the flick shows, idle to eat fades over 11 frames at 0.1 × time (largest step 1.1 of 9.8 cm), the paws come to the mouth (6 cm, above the elbow), the run bounces and wobbles, the tail waves on a climb |
| `test_squirrels.py` | passed: the baked day's key, place, clip and clip time (now the controller's `ClipTimes`) for a joining player, the next loop, the drey, snow |
| `test_squirrel_share.py` | passed: the shared follow's clip and rate through `PlayClip` |
| `test_squirrel_scare.py` | passed: the scare's flight, climb, cling and return through `PlayClip` |
