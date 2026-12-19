# #3228 verification: the swim clips' retarget (another swimmer lies prone, the stroke's hands sweep out)

The cause was in the retarget. The retargeter measured each source bone against `IK_LundenWeb`'s rest, and that rest
faces the other way. The Mannequin's pelvis and spine came out turned half a turn, while the arms and legs kept their
global directions. So the swimmer lay on its back with its shoulders swapped, and the hands crossed.

The fix is in `swim-pose.mjs`. It exports every bone as its web rotation followed by half a turn round the vertical in the
bone's own frame. All six swim clips are retargeted again with `build_avatar_rig.py --swim-only --retarget`.

Retargeted `AS_LundenSwimKick` 0.3 s in: `hand_l` is at x = +50 and `hand_r` at x = -50. The upper arms are back on their
own sides (`upperarm_l` x = +19, as in the Mannequin's rest), and the spine is prone again (roll +90 like the rest; it was
-90 before). The crawl's hands are at ±23 cm (the web has ±25 cm), and the sculling at ±60 cm (the web has 0.6 m).

| File | What it shows |
|---|---|
| `stroke-web-before-after.jpg` | 0.25 s into one stroke: the web, then Unreal before this change (#3036's run), then Unreal now |
| `unreal-sees-web-stroke.jpg` | the whole Unreal view of the stroke |
| `unreal-sees-web-diving.jpg` | the diver close up under the water: prone, the mask's glass forward and its strap round the head |

Checks, all passed (PIE `-WithRhi`, `-FixedFps 20`):
- `tests/test_peer_swim_stroke.py`: 0.25 s into the stroke the hands on the look's Figure are 96.7 cm apart (the web has
  98 cm), and the crawl's widest is 48.0 cm (the web has 50 cm). These two are now checks (over 80 cm and under 65 cm);
  in #3036 they were only recorded, at 10.9 cm and 33.9 cm. Every other check in the test also passes.
- `tests/test_peer_swim.py` (#2707): all seven checks pass. The water lines did not change, because the figure in the world
  is the same.
- `node --test tools/unreal-engine/tests/swim-pose.test.mjs`: 4/4.
- `build_avatar_rig.py --check`: OK.

`unreal-result.json` holds every check and sample.
