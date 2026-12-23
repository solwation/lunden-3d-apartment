# #2965 — the weekly shark in Höje å (Unreal)

`tests/test_river_shark.py` (PIE, `-WithRhi`, L_Lunden), pictures 640 × 400:

- `unreal-shark-fin-winter.jpg` — 2026-11-13 10:26 (window 1, 700 s in), from the water ahead of the shark: the fin with its
  base under the surface, the body under the water (the fish's under-water material), the wake's V and two rings.
- `unreal-shark-fin-summer.jpg` — 2027-05-31 12:37 (window 30, 150 s in, summer time), the same view.
- `unreal-shark-skeleton.jpg` — the launcher's `rf-landed … bones` row: the skeleton (shark.glb `Shark_skeleton`) on the bank.

Checks (all passed): the fin within 5 cm of the web's `sharkAt` (measured 0.23–0.26 cm) in two winter instants and one
summer instant, base under and tip over the water line, the water surface over the bed at the fin, the body under the
water, the heading within the fin's sway, wake and a ring shown; no shark three hours before the window; with an injected
caught row the carcass at the landing pose and no swimming shark, then the skeleton, then neither once the row is gone.
`node tools/unreal-engine/river-shark-test.mjs`: the Blueprint's arithmetic on the exported numbers against `sharkAt` in
every seventh of the 522 windows (300 instants, worst 0.34 cm, 0.083°).
