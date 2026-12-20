# #3064 verification: the lightsaber on the Nerf pegboard, in Unreal

Unreal: `tools/unreal-engine/tests/test_saber.py` (PIE `-WithRhi`, fixed 20 fps) green (`result.json`, `play`).
Contract: `node --test tools/unreal-engine/tests/saber-contract.test.mjs` green (`saber-contract.mjs --check`).
Web: the real page (`?shot&quality=4&res=full&time=13&weather=clear&freeze&at=3.762,9.40,90,6.7,3.25`) with `__app.saber`
taken, its glow set to the colour Unreal drew and its model turned to the swing's pose, from the Unreal capture's eye
(3.762, 4.87, 9.40) m and field of view (90° across). Left web, right Unreal.

- `pair3064-hooks.jpg`: the saber on its two hooks at the top of the pegboard, no blade. The board's tint differs (#3248);
  the hilt reads lighter in Unreal (its metal reflects the bright room, #2952).
- `pair3064-held.jpg`: E took it: the hand round the ridged grip, the blade at full length in SABER.colors' green
  (`result.json` take: blade 1, colour 0x44ff66). Unreal lifts the core and the glow so they read as light under the
  tonemapper (#2952).
- `pair3064-swing.jpg`: a click mid-swing (Saber.tick's arc; the web at k 0.52, Unreal captured a moment later in the same
  swing), the hand on the hilt. `result.json` click: one swing at k 0.5 (the middle whoosh), a second click inside the
  0.3 s cooldown taken but no swing, the arm moved with the hilt; settled: back at the held pose, arm too. Fast look:
  a 40° turn in one frame swings it at k 1.
- `pair3064-back.jpg`: E at its home hung it back: out of the hand, at its home pose, the blade gone (`result.json`
  hang back).
