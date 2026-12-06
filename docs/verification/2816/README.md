# #2816: the prompts name the keys of the last input device (Unreal)

Run 2026-12-06 on OLW-B-W11, Unreal 5.8.4, Windows clone at `8e11be40` plus this commit. The test is
`tools/unreal-engine/tests/test_gamepad_prompts.py`, PIE on `L_Lunden` in a hidden editor with RHI
(`-RenderOffScreen -ResX=1280 -ResY=720`, Automation `Editor.Python.Lunden.test_gamepad_prompts`), result
`LUNDEN_GAMEPAD_PROMPTS_OK`; the read texts are in `result.json`. The images are the PIE viewport (`Shot showui`,
cropped). The orange text is the editor's PIE warning about multiple directional lights, not part of the game.

How it works: `BPC_LundenGamepad.Device` (build_gamepad.py) tags the component `Lunden.Pad` after a pad button or a stick
past the dead zone, and drops the tag after a bound keyboard key, a mouse button or mouse movement. The HUD and
`BP_LundenPower` read the tag through a guarded `PadActive` function.

| Prompt | Keyboard | Pad |
|---|---|---|
| Use (`WBP_LundenHud`) | E · Använd | X · Använd |
| Fuse box repair (`BP_LundenPower`) | Håll E för att laga · 0% | Håll X för att laga · 0% |
| Measuring, first point | Klicka på första mätpunkten · Q avslutar | Tryck RT på första mätpunkten · Styrkors höger avslutar |
| Measuring, second point | Klicka på andra mätpunkten · Q avslutar | Tryck RT på andra mätpunkten · Styrkors höger avslutar |
| Measuring, done | 1,32 m · Q avslutar | 1,32 m · Styrkors höger avslutar |

Each prompt was read with the keyboard, after a pad key (the unbound D-pad left, or X / D-pad right / RT) and again after
a keyboard key (Left Shift, left click). Measuring switches while it is open, since its readout is re-read every frame.
The pad's prompt stayed after 1 s without input, so a still mouse does not switch back. Mouse movement cannot be
injected here and is untested.

Other checks: `build_gamepad.py --check`, `build_ui.py --check` and `build_interaction.py --check` passed in one fresh
session (exit 0); `test_gamepad_play` (#2617) still passes (`LUNDEN_GAMEPAD_PLAY_OK`).

Not changed (no pad binding, so the keyboard prompt is what works): football, boule, fishing, the lounge TV, the blocks
game, the torch's left click and the shared furnishing notices.

Images: `unreal-use-prompt-{pad,keyboard}.jpg`, `unreal-power-repair-{pad,keyboard}.jpg` (the repair text above the
cabinet), `unreal-measure-{pad,keyboard}.jpg`.
