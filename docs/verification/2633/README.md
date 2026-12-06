# #2633: remote steps through building parts and an open door, web vs Windows

Unreal 5.8.4 editor PIE on OLW-B-W11 (Windows), offscreen with the device output muted
(`au.LinearGainScalarForFinalOutut=0`, see `docs/development/unreal.md`, "Listening without the speakers"), against
the web's own Web Audio graph (`sfx.playAt`, `occlusionFor`, `RoomReverb`) rendered offline in headless Chromium at
the same listener and source positions. Source: `main` at `d4f8ad21` plus this change; assets built with
`build_audio.py --component-only` (spec `1ac64b37…`), 2026-12-06 10:11Z.

```text
copy tools\unreal-engine\tests\test_peer_occlusion.py unreal\Lunden\Content\Python\
UnrealEditor-Cmd Lunden.uproject -EnablePlugins=PythonAutomationTest "-ExecCmds=Automation RunTests Editor.Python.Lunden.test_peer_occlusion; Quit" -unattended -RenderOffScreen -dpcvars=au.LinearGainScalarForFinalOutut=0 ...
tools/browsertest.sh node tools/unreal-engine/tests/peer-occlusion-browser.cjs <base URL> Saved/peer-occlusion/render-params.json Import/measurements.json <web dir>
python3 tools/unreal-engine/tests/peer-occlusion-compare.py Saved/peer-occlusion <web dir> comparison.json
python3 docs/verification/2633/scripts/plot.py comparison.json levels.png tails.png
```

## Cases

| Case | Listener → source (plan cm, storey) | Unreal parts | Web parts | Level Windows / web (dB) | Share > 1 kHz Windows / web |
|---|---|---|---|---|---|
| Wall | Bedroom 3 (100, 230) → bedroom 1 (360, 230), upper | wall | wall | −70.2 / −69.9 | 0.11 % / 0.02 % |
| Slab | Bedroom 2 (360, 960) upper → living room (260, 960) | floor | floor | −80.3 / −78.1 | 0.39 % / 0.01 % |
| Façade | Kitchen (250, 150) → pavement (250, −200) | facade | facade | −76.4 / −74.7 | 0.36 % / 0.23 % |
| Door closed | 1.05 m either side of `door_l0_x85_z305` | door | door | −67.8 / −66.4 | 0.18 % / 0.23 % |
| Door open | same | openDoor | openDoor | −63.2 / −61.6 | 0.21 % / 0.18 % |
| Door open, dry room | same, no room effect | openDoor | openDoor | −62.5 / −61.5 | 0.21 % / 0.18 % |

Level = RMS over the first 0.75 s from the onset, median of three takes. Closed vs open door: −4.6 dB in Windows,
−4.8 dB on the web. The open door's light filter (1.2 dB, 9 kHz) costs −0.6 dB against the dry take in Windows.
All parts match the web's. The levels lie 0.3–2.2 dB below the web's; the share above 1 kHz is small in both, and
higher in Windows because Unreal's source low-pass is one-pole (6 dB/octave) where the web uses a biquad (Q 0.7).

![Levels](levels.png)

## Room tail

Energy 0.30–0.65 s after the onset over the first 0.75 s (#2335's metric), the open-door step under each saved
`RE_Lunden*` effect. The takes run at a raised step volume so the 16-bit export resolves the tail; only their ratios
are compared. "Före" is the pre-#2633 setting (gain = `wet`, decay = `rt60`) in the same run.

| Zone | Web | Windows before | Windows after |
|---|---|---|---|
| soft | 0.0000 % | 1.1786 % | 0.0000 % |
| bright | 0.0123 % | 2.5147 % | 0.0107 % |
| concrete | 1.8520 % | 11.4558 % | 1.8341 % |
| courtyard | 0.0172 % | 2.6709 % | 0.0166 % |

The saved tails now lie within 0.6 dB of the web's. Unreal's plate reverb decays more slowly than the web's short
convolver rooms, so `bright` and `courtyard` start lower and end higher than the web around the matched window;
`soft` is nearly dry in both; `concrete` follows the web closely.

![Tails](tails.png)
