# #2530 · Spatial storage sounds

The storage actors use the source drawer slide and the open/close cupboard sounds.
The one-shots play at the moving leaf's current pivot on a real state change through
the project's Effects mix. A flap uses the same pair as a hinged door, as on the web.

The test loaded the composed map from disk and played the existing interaction events
in hidden D3D12 PIE with the Unreal audio mixer running. It checked all 73 storage
sound assignments and recorded one real drawer, hinge and flap. The engine's
reported listener position was verified before recording at 0.60 m and 3.60 m.
Each recording soloed its expected wave. The capture process disabled editor focus
attenuation while keeping the project's SoundMix and its Effects override active.

Across the six opening/closing pairs, 3.60 m reduced the peak by about 7.6 dB.
An immediately repeated open request produced one state change and one sound.
A separate repeated request after the first sound produced digital silence in all
three recordings. At 10% Effects, the drawer's peak was 10% of the full-volume
reference. At zero Effects, the six attempts advanced the actor state and the mixer
returned no audio data, accounting for the Automation warnings. The process exited 0.

[WAV comparison](storage-comparison.wav) uses the two front channels of the captured
eight-channel PCM without gain changes. [Capture data](capture.json) lists each
segment start, the original WAV hashes and metrics, and the measured actors.
