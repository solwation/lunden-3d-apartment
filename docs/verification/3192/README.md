# #3192: the indoor cat's fade, ears and tail spring in Unreal

## The fade

`cat-fade-web.png` (the web at opacity 0.46), `cat-fade-unreal.png` and `cat-fade-unreal-crop.png` (Unreal halfway
through `CAT_LEAVE.fade`, the cat on the bed behind the door frame).

## The ears towards a sound and the tail's spring

Unreal: `tools/unreal-engine/tests/test_cat_life.py` (PIE on `L_Lunden`, the `floor-walk` cat sitting behind its door,
`run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_cat_life`). The photographs narrow the camera
to 12 degrees (ears) and 30 degrees (tail) from the player's spot about 85 cm away. Numbers in `cat-life-unreal.json`.

Web: `tools/unreal-engine/tests/cat-life-web.cjs` (the production puppet of `src/cat.js` with `src/catlife.js`, the
same Siamese cat, steps and turn). Numbers in `cat-life-web.json`.

| What | Web | Unreal |
|---|---|---|
| Ears at rest | `ears-rest-web.png` | `ears-rest-unreal.png` |
| Ears 0.5 s after a sound straight out of the head's +x side | `ears-turned-web.png` | `ears-turned-unreal.png` |
| Sitting, before the turn | `tail-sitting-rest-web.png` | `tail-sitting-rest-unreal.png` |
| Sitting, after 1.6 s at 90 deg/s | `tail-sitting-lag-web.png` | `tail-sitting-lag-unreal.png` |
| Standing, before the turn | `tail-standing-rest-web.png` | `tail-standing-rest-unreal.png` |
| Standing, after 1.6 s at 90 deg/s | `tail-standing-lag-web.png` | `tail-standing-lag-unreal.png` |

Compared numbers:

- ears (catlife `earYaw` of a sound at +pi/2): web `earCur` [0.21, 0.6]; Unreal `EarCurL/R` 0.21 and 0.6, each ear bone
  turned by that angle about the web's `ear.rotation.y` axis (axis dot 1.0) and its opening turned towards the sound
  (facing -0.001 -> 0.207 and 0.563);
- tail spring (`TailMotion.x` after 1.6 s at 90 deg/s): web 0.3451, Unreal 0.3451 (the settled value turn x follow is
  0.3456); stopped, it swings back (Unreal tip within 0.002 cm of the clip's after 2 s);
- the tail's rings: every ring is the clip's ring turned about the root by -bend x u^1.6 (worst ring 0.003 cm off);
  the sitting cat gets 0.35 of the bend, the standing cat all of it (`postBend`), as `src/cat.js` live.

The web's own `bend` also carries the calm mood's flicks and sway (rest bend -0.03 to -0.04), which in Unreal are already
in the clips; Unreal's `BendNow` is the spring's share only. See the *Unreal differences* in
[unreal.md](../../development/unreal.md#indoor-cat-2344-2655-2937-2956) ("Purring, small motions and the hurt cat").

Run on `7882568f8` + the #3192 change (2026-12-27): all the test's checks passed (`LUNDEN_CAT_LIFE_PIE_OK`). The
automation result was marked failed only by `BPC_LundenHand`'s `DrawerCache` runtime errors: this checkout's generated
secretary-drawer assets predate #3285 (not synced after the fast-forward); the run at `b48fd8be4` passed clean.
