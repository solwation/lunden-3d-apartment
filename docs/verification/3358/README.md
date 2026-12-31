# Repeated static meshes in the Unreal import (#3358)

Windows 11, Unreal 5.8.4, D3D12, RTX 3080, i9-10900K. Same warm editor project for both runs.
Its local export manifest records e0e6daa834dc5b060e2cd86fb57a73ce0a0bfcc3 with sourceDirty true
and sourceHash d5ca1e06092839abe28217d227bfff23bd02bcb2bc22ce5e642f434c28d41f15.
The test applies the #3358 importer diff to this snapshot to keep unrelated glass and label changes
out of the comparison. This is a focused PIE test, not a clean release build.

Run `Editor.Python.Lunden.test_measure_frame_cost` with RHI, `instances` in
`Saved/Perf3317/mode.txt` and a different label per run. Each camera has an unobstructed capture
and a second capture with `stat unit` and `stat scenerendering`. The courtyard uses the #2279 camera. Mesh draw calls and RenderViewFamily (inclusive average)
come from the overlay. RHI draws are the median of three 90-frame CSV medians and include editor
work. The editor reports 0.00 ms for Draw and about 0.001 ms for CSV RenderThreadTime.
For a separate estimate of busy time, subtract CPU Stall – Wait For Event from the RenderThread
row of each 45-frame `stat dumpave` block. This estimate includes other activity and varies
with system load.

## Result: not adopted

Order: separate, instances (overnight apart), then separate, instances, separate, instances directly after each
other on 31 December with about 16 GiB of free Windows memory before each start. Raw values: `measurements.json`.
The candidate replaced 209 actors in L1007 and Hus L with 73 components, plus the street lamp shells.

| View | Round | Render thread busy, separate / instances (ms) | RHI draws | GPU (ms) |
| --- | --- | --- | --- | --- |
| Living room | 1 | 9.67 / 9.62 | 2713 / 2714 | 17.1 / 15.9 |
| Living room | 2 | 8.73 / 7.69 | 2719 / 2713 | 9.7 / 14.7 |
| Living room | 3 | 9.79 / 8.07 | 2713 / 2713 | 10.3 / 14.7 |
| Courtyard | 1 | 9.14 / 7.76 | 2796 / 2799 | 17.6 / 16.0 |
| Courtyard | 2 | 8.70 / 10.58 | 2793 / 2796 | 10.2 / 18.1 |
| Courtyard | 3 | 9.05 / 10.45 | 2794 / 2794 | 9.5 / 17.1 |

The draw calls do not change. The likely reason is that the engine already merges matching draws of separate
static actors (not isolated here). The render thread is faster in the living room, slower in the courtyard in two
of three rounds, and the GPU is slower in both back-to-back rounds. Why the GPU time differs is not known. The
acceptance (lower render thread time in both views) is not met, so the importer keeps one actor per node. Import,
interaction and compose checks passed with the candidate. The lighting check failed on this older editor project's
stale lighting build. The facade check did not run after that.

`structure-instances.patch` holds the candidate (importer, stamp, selection rules, tests) against `main` at f54052c64.
The images are from round 3.
