# #3063 verification: the star wands and their sparkles in Unreal

Unreal: `tools/unreal-engine/tests/test_wands.py` (PIE `-WithRhi`, fixed 20 fps) green (`result.json`). Web: the real page
with wand 0 taken and used once at the same eye (`web-state.json`; random seeded), 0.12 s on.

- `pair3063-magic.jpg`: Sovrum 3, eye (167.5, 285, 487) cm, looking 60° south of east, 5° down (left web, right Unreal).
  Wand 0 is in the hand, mid-wave, its 18 sparkles in its pink mixed with white flying up from the star, and six stars in
  the magic colours on the wall where the view points (by the headband) on both. Differences: the web's sparkles burn out
  nearly white, Unreal's stay pink and soft (#3247); the web's two magic butterflies are not ported (#3245); Unreal shows
  its hand holding the wand; the dark board with a figure in the web picture is an overlay of the capture, not in the room.
- `unreal-wand-target.jpg`: the landing, magic at the Nerf target from 3 m: it rose while the wand was held, the magic
  scored 20 and left its stars on the face (they go when it sinks).
- `result.json` `play`: `take` (the take pling, the target up), `magic` (one wave: 18 sparkles in the wand's colour with
  white, the pling's pitch in 1-1.6, one `magic` count, 6 star decals at 7 cm x 0.75-1.25 in the magic colours, the
  wave's k > 0), `cooldown` (a second click inside 0.25 s does nothing; the sparkles are gone after their life),
  `swing` (a fast look waves with 27 sparkles), `target` (20 points, its stars on the target), `back` (the put pling,
  the target down, its stars gone).
- Also green: `build_nerf.py`, `build_hand.py --check`, `export-nerf.mjs --check`, `tests/home-things-export.mjs` on the
  export, and a full `sync-import.ps1` of the export (37 of 37 checks).
