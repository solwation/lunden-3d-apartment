# #2689: SYMFONISK music and room levels in Unreal

Branch `issue-2689`. Unreal 5.8.4, `run-tests.ps1 -WithRhi -WithSound`: the silent mixer, so the device output is
scaled to 0 and the test records only the speakers' own submix, `SM_LundenSonos`.

## Checks

- `node tools/unreal-engine/sonos-contract.mjs --check` is current. It covers 6 channels and 12 recordings, each checked
  against `music/CREDITS.md`, plus 3 speakers and 5 rooms.
- `build_sonos.py` (with `--check`) and `compose_world.py` (with `--check`) pass.
- `tests/test_sonos.py` passed. The results are in [unreal-result.json](unreal-result.json).
  - **Rules.** All 11 volume gains match the web (largest difference 2.8e-17). Every room factor in the five rooms
    (vardagsrum, kok, hall, sovrum-1, sovrum-2) matches the web's 0.09 / 0.45 / 1.
  - **Real input in the living room.**
    - E plays Morning Blue in all three speakers and opens the panel.
    - D switches to Jazz, and all three voices play Bossa Antigua.
    - The panel takes the walking keys: the player does not move.
    - S ×3 and then W ×6 set the volume to 2 and then 8. Each voice's level matches the web's gain × room factor.
    - E closes the panel, the music plays on, and the player is not seated on the sofa beside the speaker.
  - **Recorded volume step.** Volume 2 → 8: +16.9 dB recorded, against the web's 18.1 dB. The two 4 s windows contain
    different parts of the music.
  - **Level between rooms.** Sovrum 2 upstairs is 28.0 dB below the living room, against 22.5 dB from the web's
    summed speaker levels. Unreal spatialises each voice with its own panning and distance (#2952). The room factors
    themselves are equal to the web's.
  - **Pause.** Space pauses, and the recording is silent (−210 dB, all zeros).
- **Not tested here.** Restoring the saved playing state, channel and volume after a restart.

## Recordings and pictures

The recordings are 2 s mono excerpts at 24 kHz of the 4 s recorded takes:
[living room, volume 2](living-volume-2.wav), [living room, volume 8](living-volume-8.wav),
[Sovrum 2, volume 8](sovrum-2-volume-8.wav), [paused](paused.wav).

| | |
|---|---|
| ![](unreal-aim.jpg) The lamp speaker aimed at: "Spela musik · E" | ![](unreal-panel-jazz.jpg) The panel: Jazz, Bossa Antigua, volume 5 of 10 and the web's help line |
| ![](unreal-sovrum-2.jpg) Sovrum 2 upstairs while the music plays downstairs | |

The orange editor line about directional lights is #2754.

## Visible and audible differences

- **Panel.** The web shows ⏮ ⏭ ⏯ 🔉 🔊 buttons. Unreal shows the same channel, track, volume and help line, plus the
  word "spelar" or "pausad", operated with the keys (the pad uses the left stick, A and X).
- **Speaker status light.** The web turns it white while music plays; Unreal does not yet.
- **Lamp speaker.** The lamp keeps its own interaction prompt "E · Använd", and the same E press also lights the lamp. It needs an issue.
- **Level between rooms.** The room factors are the web's. The recorded difference is a few dB larger (Unreal's
  spatialisation, #2952).
