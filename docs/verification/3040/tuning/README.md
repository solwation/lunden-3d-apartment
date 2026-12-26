# #3040 tuning: the e-scooter's hold-to-tune at the hatch and the tuned ride in Unreal

Unreal 5.8.4, `-WithRhi`, fixed 20 fps game time, 14:00 in June. `build_scooters.py` (with `build_yard_bicycle.py`,
whose shared ride gained the tuned profile terms) rebuilt `BP_LundenScooter`, `WBP_LundenSpeedo` and the new
`WBP_LundenTunePrompt`. The web pictures come from the web's own app: `tools/scooter2229browser.cjs` (the screwdriver at
a scooter's hatch, E held) and the same scooter tuned directly, mounted and shown at 41 km/h. The Unreal pictures are
the editor viewport with its HUD (`shot showui`), cropped; they are taken on the test deck of `test_scooter_motion.py`
high over the map (hence the grey decks and the editor's directional-light note), not at the web's pavement.

## Pictures

| Picture | What it shows |
|---|---|
| `pair-tune-prompt.jpg` | E held with the tool aimed at the hatch: the web's prompt under the crosshair with its teal fill (19 % on the web, 30 % in Unreal). In Unreal the tool is the basketball for the test (the screwdriver is not exported yet). |
| `pair-tuned-speedo.jpg` | Riding a tuned scooter: 41 km/h and "TRIMMAD · MAX 90" in the tuned colour. |

## Checks

- `test_scooter_motion` (PIE): [result.json](result.json) `tune`. With the tool in the hand, E at the hatch (127 cm
  from the eye) started the hold and not the mount; after 3 s held the progress was 2.95 s and the prompt said
  "Håll inne E för att trimma elsparkcykeln · 30 %" with the fill at 0.295; looking 100° away paused it (progress
  unchanged, prompt hidden); letting go ended the hold and kept the progress; held again it reached 10 s: tuned,
  `scooterTunes` 1, not mounted. E at the tuned hatch said "Den här elsparkcykeln är redan trimmad" and did not mount.
  Mounted, W from rest gave 1114 cm/s after 2.0 s (the web's 60 Hz fixture 1142.1 cm/s, the untuned cap 555.6) and the
  speedometer said 40 km/h and "TRIMMAD · MAX 90". The earlier parts of the test (eye, speedometer, take-off, slow
  motion, chase camera, statistics, restart) passed unchanged.
- `test_scooters` and `test_bicycle_motion` (#2703, #3033) after the change (the E pick is wider and the ride shared).
- `scooter-contract.mjs --check`, `tests/scooter-contract.test.mjs` and `tests/graph-literals.test.mjs`.

## Differences

- The prompt and the speedometer are drawn smaller in Unreal at this viewport (UMG's DPI scale, as noted for the
  speedometer in [../README.md](../README.md)).
- The mouse button does not hold the screwdriver in Unreal (it uses the thing in the hand); the web's desktop prompt
  says "E eller musknappen", Unreal's "E" (the pad: "X").
- The prompt shows while the hold runs, not already when the hatch is aimed at with the tool (the scooter only learns
  of the aim through E).
- The screwdriver itself (the hall's EL/C cabinet) is not in Unreal yet, so nothing in the game tunes a scooter until
  it is exported; the statistics row's " · N trimmade" is not ported either.
