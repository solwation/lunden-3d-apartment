# #2815: the gamepad in the packaged Windows build (0.2.16)

Run 2026-12-06 on OLW-B-W11 against the built release archive of **Lunden 0.2.16** (#2825, commit `9f7c7c4a`,
content 18, `UnrealGame-Win64-Shipping.exe` SHA-256 `e083ad2f…62195953` as in its `build-info.json`). The release
contains #2617's gamepad assets (`8e11be40`) and #2816's pad prompts. No gamepad asset has changed on `main` since.

## How a pad got into a Shipping client without a driver

There is no physical pad on this PC, and no virtual-pad driver was installed. The Shipping client has no console or Python.

- UE 5.8.4 reads pads through XInput here: the GameInput plugins are off (`EnabledByDefault: false`), and the executable
  **delay-loads `XINPUT1_4.dll`** and imports only `XInputGetState` and `XInputSetState` (parsed from its delay-import
  table). Windows looks for a delay-loaded DLL in the executable's folder before System32, and `xinput1_4.dll` is not a
  KnownDLL.
- `tools/unreal-engine/tests/packaged-gamepad/xinput1_4.c` is a stand-in DLL with no imports. It reports pad 0 as
  connected and copies an `XINPUT_STATE` from its exported `LundenPadBlock`. It is built in WSL with gcc (`ms_abi`) and
  GNU ld's PE32+ target (`build-dll.sh`), since this PC has no MSVC. `run.sh` puts it only next to a **test copy** of the
  archive (`L2815-1206-run\game`). The release archive and installed games are untouched.
- `PadShot.cs` (after #2591's `GameShot.cs`) starts the game on a private Win32 desktop, so nothing appears on the
  user's screen. It checks that the game loaded the stand-in from the copy's folder (the log line `xinput1_4.dll
  loaded from …\L2815-1206-run\game\…`). It then follows a step file, writes the pad state into the game process with
  `WriteProcessMemory`, and captures the window with `PrintWindow`.
- The game polled the stand-in about 400 times a second, as the `stats` lines show (16 660 calls by the first step in
  run 1). Everything after the DLL is the real engine path: XInput, then `FXInputInterface`, then Slate, then the
  player's input, `BPC_LundenGamepad`, the mapping contexts and the menu's `OnKeyDown`.
- Test-only settings (the `-UserDir`'s `Engine.ini`): `Slate.RequireFocusForGamepadInput=0`, because a window on a
  private desktop never gets focus (#2632 saw the same), and `XInput.ForceControllerStateUpdate=1`. The synthetic save is #2591's test
  profile, placed with `place_save.py` (`PlaceLocation`, `PlaceRotation`). The game ran with `-LundenNoStartMenu -NoSound
  -windowed -ResX=1280 -ResY=720 -dx12` and graphics level 2.

## Runs

| Run | Placement | Steps | Log |
|---|---|---|---|
| 1 `sofa` | 120 cm in front of the sofa's sit spot, `[432.33, 1049.5, 95.85]` cm, pitch −21°, yaw 90° | `sofa.steps` | `logs/sofa.log` |
| 2 `power` | 95 cm in front of the power cabinet, `[125.48, 66.49, 95.85]` cm, pitch −10°, yaw 180° | `power.steps` | `logs/power.log` |
| 3 `sticks` | as run 1 | `sticks.steps` | `logs/sticks.log` |

## Results

| Part | Keys | Result in the packaged client |
|---|---|---|
| Rest | X on the sofa, A; X, B (run 3) | X sat down (view from the sofa). A stood up. In run 3, B stood up. In run 1, the second X found nothing, because standing up turns you away from the sofa, so B was repeated in run 3. |
| Power cabinet | X, X, hold X 2 s, let go, hold X to the end, let go | X opened the door. The prompt changed from "E · Använd" to "X · Använd" after the first pad press (#2816). X tripped the breaker and the lights went out, showing "Håll X för att laga · 0%". After a 2.35 s hold it showed 7%, and it stayed at 7% after letting go (paused). Holding again reached 57% after 15 s, the power came back while X was still held, and it stayed on after release. The repair is 30 s in all. |
| Map | D-pad up twice | The minimap turned on, then off. |
| Measuring | D-pad right, RT, RT, D-pad right | Measuring turned on with the pad prompt "Tryck RT på första mätpunkten · Styrkors höger avslutar". Two points were placed, labelled "1.60 m · Styrkors höger avslutar". Measuring then turned off. |
| Sticks | left stick back 1.2 s / forward 0.8 s, right stick right | The player walked back and forward and turned right. |
| Menu | Start, D-pad down, A, D-pad down ×5, D-pad right, A, D-pad right ×2, A, B, Start | Start opened the pause menu with focus on Fortsätt. D-pad down moved to Inställningar, and A opened the settings with focus on Grafiknivå. In run 1, A toggled "Visa bildfrekvens" off and on. Five D-pad downs reached the mouse slider, where D-pad right did nothing until A took the slider. Then each D-pad right stepped it: 1.00× to 1.05× to 1.10×. B went back to the pause page and Start resumed play. |

**Finding: the right stick's vertical look is inverted with a real XInput pad.** Pushing the stick up for 0.3 s
looked down. Pushing it down for 0.6 s then looked up, to the ceiling (`packaged-right-stick-pitch.jpg`). XInput's
`sThumbRY` is positive for up. #2334's PIE test injects `Gamepad_RightY +1` with the console and expects the pitch to
go up, so the PIE injection and the real XInput path disagree. In run 1 the measuring points therefore landed on the
ceiling. Handed to the conductor as a bug.

Observation: in run 1, one of two D-pad downs given 0.7 s after an A press in the settings did not move the focus. Run
3, with 0.6 s between presses and no A just before, moved one row per press. This was not repeated.

## Not tested

- A physical pad: its own HID/XInput driver stack, rumble (the game never called `XInputSetState`), hot-plugging, and
  pads that GameInput would report.
- The window with real focus. The test settings let Slate take pad input while unfocused.
- Whether A also jumped or B also crouched while standing up. Only screenshots exist in Shipping. #2617's PIE test
  measured this.
- The start menu (`-LundenNoStartMenu`) and the signed installed client through `Lunden.exe`. The archive's executable
  is byte-identical to the signed one (SHA-256 above).

## Images

- `packaged-rest-seated-after-x.jpg`, `packaged-rest-stood-up-after-a.jpg`, `packaged-rest-seated-again-x.jpg`,
  `packaged-rest-stood-up-after-b.jpg`: rest.
- `packaged-power-opened-x.jpg`, `packaged-power-outage-hold-x-prompt.jpg`, `packaged-power-released-paused-7pct.jpg`,
  `packaged-power-held-x-57pct.jpg`, `packaged-power-repaired-after-release.jpg`: the power cabinet.
- `packaged-map-dpad-up.jpg`, `packaged-measure-on-dpad-right.jpg`, `packaged-measure-two-points-rt.jpg`: map and measuring.
- `packaged-menu-dpad-on-settings.jpg`, `packaged-settings-a-toggled-fps.jpg`, `packaged-settings-dpad-on-slider.jpg`,
  `packaged-settings-a-takes-slider.jpg`, `packaged-settings-slider-110.jpg`, `packaged-menu-back-b.jpg`,
  `packaged-resumed-start.jpg`: the menu.
- `packaged-right-stick-pitch.jpg`: the inverted vertical look.

## Rerun

```text
tools/unreal-engine/tests/packaged-gamepad/run.sh <archive>/Windows sofa sofa.steps 432.33 1049.5 95.85 -21 90
tools/unreal-engine/tests/packaged-gamepad/run.sh <archive>/Windows power power.steps 125.48 66.49 95.85 -10 180
tools/unreal-engine/tests/packaged-gamepad/run.sh <archive>/Windows sticks sticks.steps 432.33 1049.5 95.85 -21 90
```

Each run takes the session's editor slot, needs at least 8 GB of free Windows memory and 15 GB free on C:, and takes
about 1.5 min. The stand-in DLL in these runs had SHA-256 `c33cfdcd…a83bae`. `build-dll.sh` now omits the PE timestamp,
so it gives the same bytes on every build (`4f9a7858…1247c`).
