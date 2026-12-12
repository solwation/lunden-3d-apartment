# #2714: Nerf blasters, darts and the Nerf target (Unreal)

Source: branch `issue-2714` on `522ca2478` (see the commits that add this file); web export and contract from the same
revision. Built in the Windows clone `L2671-1209` with UE 5.8.4 (`nerf-result.json` `engine`), the ordinary `L_Lunden`
map in PIE with `-WithRhi`. Web half: the real game page (`?test=lazy`, 13:00, June, clear) in headless Chromium at the
camera of each Unreal picture.

## Pictures (Unreal left, web right; the same camera)

| Unreal | Web |
|---|---|
| ![](unreal-board.jpg) | ![](web-board.jpg) |
| ![](unreal-hit.jpg) | ![](web-hit.jpg) |
| ![](unreal-reset.jpg) | ![](web-reset.jpg) |
| ![](unreal-back.jpg) | ![](web-back.jpg) |
| ![](unreal-splat.jpg) | |

- `board`: the pegboard in Sovrum 2 with the three blasters (`furn_nerf_blaster_0..2`, exported from the web's own
  `Blaster` classes) before taking one.
- `hit`: 4 m in front of the target on the lawn, blaster 0 in the hand, right after a dart hit the face: the target has
  risen, the score board shows "Poäng" and "Bästa skott". The web picture replays the hit with `Target.hit` at a point
  projected from the Unreal dart, so its ring and score (12) differ from the Unreal shot (8); the scoring itself is
  checked against the web's own `Target.points` in the fixtures below.
- `reset`: after E on the target: "Poäng: 0", "Bästa skott: 0".
- `back`: blaster 0 hung back on the pegboard (its home pose), the target sunk out of sight.
- `splat`: a dart sent at the score board beside the target stops there with the splat sound and drops (Unreal only;
  the web would also leave a paint splash, which is not ported).

## Checks

- Contract: `THREE_DIR=… node tools/unreal-engine/export-nerf.mjs --check` is current; `build_nerf.py` checks the
  transcribed web bodies' SHA-256 (`stepNerf`, `nerfFloor`, `Darts.*`, `Blaster.onUse`, `Target.*`, `sfx.nerf`,
  `sfx.pling`, `sfx.splat`).
- PIE `tools/unreal-engine/tests/test_nerf.py` (`-WithRhi`) passed (`nerf-result.json`):
  - `Target.points`: all 28 web cases (7 spots x 1, 3, 5 and 10 m) give the web's points.
  - `stepNerf`: three web flights at 20 ms steps within 0.003 cm of the web (42, 43 and 13 steps; the range end at
    25 m and the floor).
  - E takes blaster 0 from the pegboard; the target rises (K 1.0) while it is held.
  - A left click 4 m in front fires one dart that scores (ring x distance bonus): "🎯 +8" on the badge, "Poäng: 8" and
    "Bästa skott: 8" on the board; a second shot in the same frame (inside the 0.35 s cooldown) fires nothing and
    keeps the blaster in the hand.
  - A shot at the score board splats (Splats +1, no score); E on the target clears the score with the click.
  - E on the pegboard spot hangs the blaster back at its home pose; the target sinks (K 0).
  - One injected console click was not seen by the game and was sent again (`injectedClickRetries`: 1); see the
    report.
- Builders: `import_world.py --zones l1007` with the new export, then the derived builders, `build_nerf.py`
  (`LUNDEN_NERF_OK parts=26 blasters=3`) and `build_hand.py` (`LUNDEN_HAND_OK`).

## Visible differences

- The splash mark where a dart lands, and the lightsaber on the pegboard: not ported yet (child issues of #2714).
- The held blaster: Unreal shows the orange pistol from the web's held pose; the web picture shows the held model dark.
- The web HUD (clock, score, hotbar) is not part of the Unreal pictures (the viewport capture leaves the UI out).
