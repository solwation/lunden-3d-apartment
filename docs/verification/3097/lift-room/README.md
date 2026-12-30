# Lift motor reverb in the car (#3097, #2790)

The earlier comparison for #2598 used a dry web reference. Here both listeners are at the centre of the
Hus L car facing the doors, on the ground floor in the concrete stairwell zone. Chromium renders the
game's own room bus offline. Unreal Engine 5.8.4 on Windows plays the imported lift voices through the
live room mixer in PIE. Its output to the speakers is muted. The comparison measures decay, not perceived
loudness, motion or the acoustics of every landing.

## Reproduce

1. Rebuild the interaction assets and compose the game map with the changed `lift_audio.py`.
   Copy `tools/unreal-engine/tests/test_lift_room.py` to `unreal/Lunden/Content/Python`. Run
   `tools/unreal-engine/run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_lift_room`.
   Use the resulting `unreal/Lunden/Saved/LiftRoom2790` directory as `$out` below.
2. Serve the checkout on port 8000, with Three.js available under `node_modules`. Run
   `bash tools/browsertest.sh node tools/unreal-engine/tests/lift-room-browser.cjs http://localhost:8000 "$out"`.
3. Run `python3 tools/unreal-engine/tests/lift-room-compare.py "$out"`. The [results](results.json)
   include the two room takes and dry controls for each effect. The extra baseline uses the pre-change
   Unreal attenuation settings on the same pair of motor voices, in the same editor session.

Each 10 ms window sums the energy of all output channels. Zero dB in the graph is each take's own peak
window. The time origin is the first 1 ms window within 30 dB of that take's peak 1 ms window. Mixer
buffering and frame timing introduce some jitter. The motor ramps up for 0.6 s, starts fading after 1 s
and nominally stops at 1.5 s. The late level is the loudest 10 ms window 100–550 ms after that stop.
Unreal test gains of 16 for the motor and 4 for one-shots keep the tails above the 16-bit noise floor.
They apply equally to both takes and are restored on exit. Never compare the absolute dBFS between platforms.

## Windows mixer result, 2026-12-30

![Recorded motor decay, old and new Unreal settings and the web](motor.png)

| Measurement | Previous Unreal | Updated Unreal | Web |
| --- | ---: | ---: | ---: |
| Last window at or above −40 dB | 2.43 s | 1.40 s | 1.47 s |
| Late motor level relative to peak | −27.0 dB | −47.4 dB | below −70 dB |
| Motor peak across channels | −27.5 dBFS | −27.7 dBFS | — |

The change cuts the late motor return by 20.4 dB. The web drives the motor straight into the master.
Unreal keeps a small return for the stairwell. This is a fixed-position playback probe, not the ride:
the drive voices start on spawn, so attack and fade timing should not be inferred from this graph.
The recorded click, slide and up-chime late levels stayed below the web's corresponding room levels
(−35.1 vs −28.3, −28.6 vs −25.1 and −32.8 vs −31.9 dB). Those sources retain the original attenuation.

The Windows mixer used eight channels at 48 kHz, Chromium two at 48 kHz. The graph clips values below
−70 dB. The independent dry Windows recordings stop producing buffers with the voice. Unavailable dry
tail measurements are null. Both motor room takes include the full analysis window. The automation
passed with Windows device format and network warnings. No speaker listening test or packaged build.
