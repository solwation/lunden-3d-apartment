# #2827: the flashlight's left click with the gamepad (Unreal)

Run 2026-12-06 on SOLWATION-W11, Unreal 5.8.4, Windows worktree at `affe0759` plus this commit, export
`unreal-export-0a3ec7abb30f2d8d` (current for `affe0759` by `check-export.mjs`). `BPC_LundenHand` and
`WBP_LundenInventory` were rebuilt by `build_hand.py` on that base; `build_hand.py --check` passes.

The test is the flashlight section of `tools/unreal-engine/tests/test_gamepad_features.py`, PIE on `L_Lunden` in a
hidden editor with RHI (`-RenderOffScreen -ResX=1280 -ResY=720`, `LUNDEN_GAMEPAD_FEATURES=flashlight`), keys injected
with the console's `Input.+key`, result `LUNDEN_GAMEPAD_FEATURES_OK`; the read states are in `result.json`. The images
are the PIE viewport (`Shot showui`, cropped), at 23:00 so the beam shows.

| Step | Read state |
|---|---|
| E takes the lamp at the hall cabinet | held, lit |
| D-pad left (pad last) | mouse hint collapsed, "RT · Tänd / släck" shown |
| RT tapped | off |
| RT held 0.4 s (past the 0.2 s cooldown) and let go | on, toggled once, still in the hand |
| Left Shift (keyboard last) | "Vänsterklick · Tänd / släck" shown, RT hint collapsed |
| left mouse button | off (the mouse route is unchanged) |
| D-pad left, RT | RT hint again, on |

- `unreal-flashlight-pad.jpg`: the lit lamp in the hand, the beam on the hall wall, the hint "RT · Tänd / släck" above
  the inventory row after the pad was used.
- `unreal-flashlight-keyboard.jpg`: the same view after a keyboard key: "Vänsterklick · Tänd / släck".

Regression on the same build, all passed: `test_hand` (`LUNDEN_HAND_TEST_OK`), `test_flashlight` (left mouse toggle,
held click, cooldown, breaker fallback) and `test_gamepad_play` (`LUNDEN_GAMEPAD_PLAY_OK`). The whole
`test_gamepad_features` passed its flashlight section again, but its other five sections failed in this worktree
because its generated feature Blueprints (Lime, lounge TV, fishing, boule) were last built by `sync-import.ps1` at
`de35bd74`, before #2818 (for example `BP_LundenLime_C` has no `ShownPad`); this change touches none of them.
A real pad and a packaged client remain untested.
