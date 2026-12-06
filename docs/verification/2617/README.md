# #2617: the gamepad in the menu, at rest, at the power cabinet and when measuring (Unreal)

Run 2026-12-06 on OLW-B-W11, Unreal 5.8.4, Windows clone at `ca06dc01` plus this commit. The test is
`tools/unreal-engine/tests/test_gamepad_play.py`. It ran as PIE on `L_Lunden` in a hidden editor with RHI
(`-RenderOffScreen -ResX=1280 -ResY=720`, Automation `Editor.Python.Lunden.test_gamepad_play`), with result
`LUNDEN_GAMEPAD_PLAY_OK`. The numbers are in `result.json`. The images are the PIE viewport (`Shot showui`, cropped). The
orange text in them is the editor's PIE warning about multiple directional lights, and is not part of the game.

Before the test, `build_gamepad.py --check` failed with stored signature `3b223cb5…` against expected `821ed7c5…`
(`player_parts.py` changed in `f31b616d`). `build_gamepad.py` rebuilt `BPC_LundenGamepad`, and `--check` then passed
(`LUNDEN_GAMEPAD_OK`). `test_gamepad` (#2334) passed with the rebuilt component.

| Part | Keys | Result |
|---|---|---|
| Rest | X on a sofa spot, then A, and again X, then B | sat on spot 0 both times; after A and after B `Spot` -1, walking, peak upward speed 0, no fall, no crouch |
| Power cabinet | X, X, hold X 2 s, release, hold until repaired, hold 0.35 s more, release | opened; tripped (BUZZ then OFF); progress 2.15 s while held; unchanged after release; repaired (ON), still ON while held on and after release |
| Map | D-pad up twice | minimap on, then off |
| Measuring | D-pad right, RT, RT, D-pad right | measuring on, points 1 and 2 (132.1 cm apart), measuring off |
| Menu | Start, D-pad down, A, D-pad down ×3, A ×2, D-pad down ×2, D-pad right, A, D-pad right ×2, A, B, Start | menu opens with focus on Fortsätt; D-pad reaches Inställningar; A opens settings with focus on Grafiknivå; D-pad reaches Visa bildfrekvens; A toggles it (and back); D-pad reaches the mouse slider; D-pad right does nothing until A takes the slider, then it steps +0.10; B goes back to the main page with focus on Inställningar; Start resumes play (not paused) |

How the keys are injected:

- **Game keys:** the console's `Input.+key`, as in `test_gamepad`.
- **Menu keys:** they go through Slate. A `WidgetInteractionComponent`'s `PressKey` calls
  `FSlateApplication::ProcessKeyDownEvent` as a virtual Slate user, so Slate's navigation, the button's accept, the
  slider's controller lock and the menu's `OnKeyDown` (B, Start) handle them. The virtual user is not user 0, so after
  each page change the test first checks that the menu gave user 0 keyboard focus to the expected widget, then moves
  the virtual user's focus there.
- **Held X:** the console reports a held key as just pressed on every frame. `BPC_LundenGamepad.Press` would then restart
  its 1 ms `UseDoor` timer each frame, so the timer never fires while X is held, and fires once on release. A real pad
  reports just-pressed on the first frame only. The test therefore taps X for one frame and then holds it, and on
  release it clears that pending timer, which a pad never sets.

Not tested: a real pad, and a packaged Windows build. C: had 17–33 GB free during the session, too little for a full
cook, and the published client is Shipping, without a console or Python for injection.

Images:

- `unreal-rest-seated-after-x.jpg`: seated on the sofa after X.
- `unreal-power-repair-held-x.jpg`: repairing with X held.
- `unreal-map-dpad-up.jpg`: the minimap after D-pad up.
- `unreal-measure-two-points-rt.jpg`: two measuring points placed with RT.
- `unreal-menu-main-dpad-on-settings.jpg`: pause menu, D-pad focus on Inställningar.
- `unreal-menu-settings-slider-stepped.jpg`: settings, the mouse slider taken with A and stepped to 1.10×.

Visible differences and observations:

- The prompts name keyboard keys while you play with a pad: "E · Använd", "Håll E för att laga" and "Q avslutar".
- A button with pad focus only gets a thin dark outline (Inställningar in the menu image).
