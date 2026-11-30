# Actual guarded contention during #2478

One probe ran while editor PID 2026047 and its own Zen PID 2046730 were alive.
The real log and exact Zen argv bind port 8558, data path
`/mnt/d/LundenLinux/release-2527-20261130/Zen` and `--owner-pid 2026047`.
The wrapper PID 2024898 held the canonical guard before its real PC slot.
The immutable world remains frozen a04; current-main world freshness is irrelevant
to this process exclusion check and is not claimed.

The second process called the byte-exact canonical main from b20f7940 with a
different data directory. Safety traps replaced only the PC slot/native launch
boundaries so a race could never start a second editor. Neither trap was reached.
Canonical main failed on the occupied guard, wrote its failed result, acquired no
slot and produced no editor log. The probe succeeded in 0.084042650 s with raw
waitid CLD_EXITED 0 and waitpid 0. There were no signals or cleanup actions.

Before/after exact wrapper/editor/Zen PID-startTicks/exe/argv, owner marker bytes
and PC slot owner were unchanged. This establishes prelaunch exclusion, not two
concurrent native editors or port isolation. The real first editor continued.
The first invocation was deliberately cancelled at its predeclared 600 s gate
because it had completed no PNG. The supervisor sent SIGTERM only to its own
wrapper at 19:02:35.904950 UTC. The canonical runner records `RunCancelled`, signal
15 and code 143; its private wrapper exited normally 143 (raw 36608), while the
supervisor and recorder exited normally 1 (supervisor raw 256). This is a known
planned cancellation, not an unexplained signal or a successful image test.

Cleanup finished at 19:02:48.921719 UTC, within the declared 30 s grace, without
wrapper SIGKILL or outstanding unreaped children. The canonical guard reports
acquired/released/cleanupConfirmed true and the real slot was removed. The private
Xvfb server, cookie and directory were removed. Root independently checked all nine
recorded wrapper/editor/Zen/helper identities at 19:03:45.705565 UTC: every PID was
absent, as were the guard and recorded slot. That read-only check sent no signals.
[Independent postflight](after-native-root-check.json),
[canonical result](first-run/canonical-result.json),
[private wrapper](first-run/native-outer.json),
[bounded supervisor](first-run/supervisor-result.json),
[outer recorder](first-run/recorder-result.json).

The 258 authored read-only files, 5315 generated/import files and 198 prepared
inputs passed their before/after guards. No image, fallback geometry comparison or
Nanite speed improvement is claimed. Native failure does not invalidate the
observed prelaunch exclusion or the verified cleanup after handled cancellation.

[Root receipt](actual-contention.json), [canonical-main failure](contention-one/contender-result.json),
[real Zen readiness](zen-ready-observation.json), [original console](actual-contention-console.log).
The owner marker is an initial ownership snapshot; its prelaunch cleanup field is
not a final cleanup observation while the native is still running.
[Manifest](manifest.json) binds all original raw copies. No extra editor or product
picture was started for this nonvisual tool acceptance.
