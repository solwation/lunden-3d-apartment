# #3242 — Shared Nerf target relocation in Unreal

Verified in Unreal Engine 5.8.4 PIE (`-WithRhi`) via `tools/unreal-engine/tests/test_nerf_shared_target.py`:

- **Offline single-player:** `AdvanceTarget` accumulates points and moves locally via `ChooseSpot` after 50 points (`TVersion 0 -> 1`, `Moves = 1`, `TargetHitsSent = 0`).
- **Welcome row (silent placement, lower version):** Incoming `tg 1 0 -4 64 1.2 15 1` places the target silently at `(-4, 64)` (`rot = 1.2`, `TPoints = 15`, `TVersion = 0`, `Pending = False`, `K = 1.0`, `QuietPlaces = 1`) without sinking.
- **Connected hit:** `AdvanceTarget(40, ...)` writes `shared\ttg\t40\t0` to `game-*.csv` instead of moving locally (`TargetHitsSent = 1`, `Pending = False`).
- **Same-version update:** Incoming `tg 1 0 -4 64 1.2 40 0` updates `TPoints` to `40` without moving.
- **Higher-version move:** Incoming `tg 1 1 2 70 -0.75 0 0` sinks and rises the target at `(2, 70)`, `rot = -0.75` (`root = [200, 7000, -300]` cm).
- **Stale version ignored:** Incoming `tg 1 0 -40 64 0.5 25 0` (lower non-welcome `v`) is ignored.
- **Reconnect welcome:** Incoming `tg 2 0 12.45 25.7 -2.268928 0 1` resets `TVersion = 0` and places silently back at home (`QuietPlaces = 2`).

![Nerf target moved to the shared room spot (2, 70) in Unreal PIE](shared-target-moved.png)
