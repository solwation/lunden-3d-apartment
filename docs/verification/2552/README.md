# Reaped process race in the export CI tests (#2552)

The tracking issue correctly recorded a failure followed by recovery. These were
two attempts of the same [Actions run](https://github.com/solwation/lunden-3d-apartment/actions/runs/46525012090),
both at `f124c937f18da7749c88f8d2180af44fd41393a3`; the reporter did not
contradict itself within one attempt.

- Attempt 1 (22:14:15–22:15:38 UTC, 2026-11-30) failed its tool-test step.
  `test_killed_supervisor_leaves_guard_and_blocks_stale_recovery` reached its
  final child check, but `/proc/<pid>/stat` disappeared between `exists()` and
  `read_text()`. Reading raised `ProcessLookupError` (ESRCH). The 27-test Python
  suite therefore had one error; the 11 Node tests passed.
- Attempt 2 (22:17:22–22:18:38 UTC) succeeded without a source change: all 27
  Python and 11 Node tests passed. The reporter then posted its green comment.
  This recovery alone did not remove the test race.

The test helper now reads the process state once. `FileNotFoundError` and
`ProcessLookupError` mean the process was reaped; `Z` remains acceptable because
PID 1 can reap an orphan later. Running/sleeping states remain failures, and
permission or other unexpected read errors propagate. Both identical test-only
`exists()`/read checks use this helper. The production runner, its cleanup,
Zen guard, export workflow and reporter are unchanged.

Three focused CPU tests passed in 0.443 s: deterministic disappeared/read/live/
permission cases, the originally failing killed-supervisor sequence, and the
other affected resistant-worker cleanup sequence. These use owned Python fixture
children, with no Unreal editor or game. No broad suite or CI retry was run for
this investigation. Existing negative and green CI logs and API responses are
preserved byte for byte beside this file; local output is `focused-tests.log`.
`source-binding.json` records that the affected test, runner, workflow and
reporter on reviewed main `62efb44b` match their original CI source bytes before
this test-only correction. `manifest.json` binds all evidence files.

This changes original-only Unreal tooling tests. It changes no browser or
installed application behavior, so no public port, app release or new result
image is required. Root owns integration and closure; the historical green
attempt is not claimed as CI evidence for this new patch.
