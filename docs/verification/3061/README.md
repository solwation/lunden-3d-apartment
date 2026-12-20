# #3061 verification: the Nerf darts' paint splashes in Unreal

Unreal: `tools/unreal-engine/tests/test_nerf.py` (PIE `-WithRhi`, fixed 20 fps) green (`result.json`, `play`). Web:
`docs/verification/3061/web-state.json`, the real page at the same pose, blaster 0's colour and muzzle side.

- `pair3061-paint.jpg` and `pair3061-paint-close.jpg`: Sovrum 2, eye (371, 906, 487) cm, looking east 12° down, one dart
  from blaster 0 (left web, right Unreal). Both paint an orange splash (`0xff7a1a`) on the wall under the poster: web at
  (555, 924, 443) cm, Unreal at (555, 924, 436) cm, about 16 cm across (`MARKS.kinds.splash.size` 0.14 m × 0.75–1.25).
  The web picture was fired straight from the page's dart pool, so it shows no blaster in the hand and the spent dart
  lies on the floor in view.
- `result.json` `play`: `paint` (one decal, the blaster's linear colour, size in range, where the dart met the wall),
  `hit` (the face's 6 cm target splash, checked in the test), `board paint` (this run's dart passed the board's edge and
  painted the slatted fence behind it; a dart that meets the board paints on the target), `put back` (no target splash
  left once it has sunk; the wall's splashes remain).
- Pose note: a dart at the poster's edge (pitch +1°) gets a splash in Unreal and none on the web (`Marks.fits`
  refuses an overhang); this is documented in `docs/development/unreal.md`.
