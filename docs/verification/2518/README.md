# Linux shader-worker reservation (#2518)

The explicit reservation now remains effective in the interactive Automation editor
as well as Python commandlets. UE 5.8.4 normally substitutes its percentage rule
above 12 logical CPUs outside commandlets. The opt-in per-run INI raises that
threshold while retaining both requested absolute reservations. Ordinary runs and
the installed game defaults are unchanged.

## Native result

Source: `acd19bf4feb6bc458dc53a3a737c19d7fed44b7e`; UE
`5.8.4-58902052+++UE5+Release-5.8`, Linux/WSL, software Vulkan/llvmpipe, SM5,
the runner's development `linux-low` profile. This is a small material fixture,
not a game viewport, Windows parity check or hardware performance measurement.

- New empty per-run DDC and Zen directories; the engine's bundled compressed cache
  remained available. Cache misses for the engine and fixture materials were compiled.
- 16 logical CPUs, reservation 13; the actual engine log says **3 local workers**.
- Native exit 0, runner exit 0 and recorded outer exit 0. Runtime 591.87 seconds
  (outer 592.52 seconds), no timeout or shader/Python errors.
- One Automation test succeeded, zero failed and zero unrun. Its only warning was
  the engine's timed-out external connectivity probe, not a material fallback.
- Minimum sampled WSL memory available: 23,785,144 KiB (about 22.7 GiB);
  sampled swap use remained zero. Samples are not a continuous peak measurement.
- The real LFS fixture material and the protected script/config inputs retained
  their SHA-256 hashes. The fixture is read-only.

![Cold Automation fixture: real dark LFS material beside the bright engine control](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2518/linux-fixture.png)

The two cubes and floor are visible at 640 × 360. The black background and dark
fixture material are intentional; there is no checkerboard fallback. The image
tests completion of a rendered cold start, not changes to the apartment's appearance.

## Evidence and limits

- [Native receipt](native-result.json), [outer receipt](outer-result.json),
  [Automation summary](automation-summary.json), [effective INI](effective-engine.ini)
  and [engine log excerpt](engine-log-excerpt.txt).
- [Summary](verification-summary.json), [memory samples](memory-samples.json) and
  [protected source/material hashes](source-manifest.json).
- All 18 existing Linux-runner regressions passed in 4.660 seconds on
  `bfb18d19cef845e849aa7a377981b7532f76d72d`; the runner and regression files are
  byte-identical in the native revision. These cover default configuration,
  explicit reservation, failure reporting, cancellation and descendant cleanup.
  The green checks were reused after unrelated rebasing.
- A concurrent NullRHI run exposed the separate Zen-port collision
  [#2528](https://github.com/solwation/lunden-3d-apartment/issues/2528). That run
  was stopped; this editor automatically recovered its own Zen service at
  13:43:20 UTC in 0.222 seconds and completed successfully. Further native runs
  are serialized pending the separate issue. No collision fix is included here.
- Earlier attempts are not successes: a Python cold run exceeded its 1200-second
  budget; a partial-cache attempt was deliberately stopped; the pre-reboot
  Automation launch failed before shader startup during host I/O failure.

## Reproduce

Stage [automation_capture.py](automation_capture.py) as
`unreal/Lunden/Content/Python/test_shader_reservation_capture.py` in an isolated
checkout, hydrate the LFS fixture and set `LUNDEN_SHADER_CAPTURE_OUTPUT` to a fresh
absolute directory. Run `tools/unreal-engine/run-linux.py` with a new `--data-dir`,
`--render --allow-cpu-device --shader-reserved-threads 13
--cpu-automation-wait 30 --timeout 3600`, and test filter
`Editor.Python.Lunden.test_shader_reservation_capture`. Use the normal editor-slot
and memory gates, and serialize native runs while #2528 remains unresolved.
Review the actual worker count, PNG and all result receipts; a timeout is failure.

On a host with more memory, choose a smaller reservation or omit the opt-in flag;
the requested value reserves logical threads, rather than specifying a worker count.
No player changelog, public-project port or web-to-Unreal transfer applies to this
original-only Linux verification tool change.

## Publication

Code and image evidence were published on `main` in
`bd3617442d529b6dc085a43b868ff88b4fd44ba5`. The
[Unreal export run](https://github.com/solwation/lunden-3d-apartment/actions/runs/46432605489)
passed. The image returned HTTPS 200 with the exact recorded SHA-256 before
being [embedded on the issue](https://github.com/solwation/lunden-3d-apartment/issues/2518#issuecomment-7280470481).
The closing commit adds only these delivery references.
