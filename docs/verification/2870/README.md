# #2870: the right stick's vertical look

In the packaged Shipping client 0.2.16, a real XInput pad (#2815, `packaged-right-stick-pitch.jpg`) looked down when the
right stick was pushed up. `sThumbRY` is positive for up, but the engine's XInput path gives `Gamepad_RightY` < 0 for it.
The left stick, read through the same `Stick()` function, walked forward as expected, so only the pitch had the wrong
sign. `build_gamepad.py` now takes the pitch with the opposite sign (`PITCH_SIGN = -1`).

`test_gamepad` used to inject `Gamepad_RightY +1` as "up", which is what a real pad gives for *down*, so it passed with
the inverted look. It now injects `-1` for up.

## Checks (Windows, UE 5.8.4, hidden editor, 2026-12-06)

| Check | Result |
|---|---|
| `test_gamepad` with the corrected test and the old `BPC_LundenGamepad` | fails as it should: up → pitch −42.4°, down → +42.2° (`test_gamepad-before.json`) |
| `build_gamepad.py`, then `build_gamepad.py --check` | `LUNDEN_GAMEPAD_OK` both times |
| `test_gamepad` with the rebuilt component | `LUNDEN_GAMEPAD_TEST_OK`: up → +43.2°, down → −43.1°, yaw ±63°, walking, run, jump, crouch, X door, Start menu unchanged (`test_gamepad-after.json`) |

No result image: the change is the direction of the look, which the test measures in degrees. The packaged client
was not rebuilt. The component is a Blueprint whose cooked bytecode Shipping runs unchanged, and #2815 measured the
raw sign in Shipping, so the fix carries over. The next release's packaged pad run confirms it:
`tools/unreal-engine/tests/packaged-gamepad/run.sh <archive>/Windows sticks sticks.steps 432.33 1049.5 95.85 -21 90`
(shot 04 should look up, shot 05 down).

The web has no look-inversion setting. Unreal's "Invertera musens höjdled" stays mouse-only, as its label says.
