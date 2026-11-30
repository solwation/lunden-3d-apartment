# #2473: known self-SIGUSR1 did not appear in the trace

**The observation method is not validated.** In exactly one Root-approved control,
owned target PID 1485557 sent SIGUSR1 only to itself. Its real Python handler
recorded signal 10 at **2026-11-30 18:24:04.325255 UTC**. Nevertheless the original
trace contains **zero event records**: 516 bytes, SHA-256
`203e7e198f976217232f7389feb8b94c9fed1c8123f9179dd304e7b622e90ed2`.
[Actual handler receipt](raw/run-01/handled.json),
[original trace](raw/run-01/trace/signal-events-observer.trace),
[summary](summary.json).

Before release, the exact target PID/startTicks/exe/argv, observer identity and
config were bound. Actual instance readbacks showed `tracing_on=1`, both signal event
enables `1`, cpumask `ffff`, empty set_event_pid/set_event_notrace_pid, and exact narrow
receiver filters for target 1485557 and own observer 1485558. Enable was recorded at
18:24:04.301043 UTC; release followed at 18:24:04.311802 UTC. No filter was broadened
and no global trace control, editor or ptrace was used.
[Pre-signal readback](raw/run-01/pre-signal-readback.json),
[observer enable receipt](raw/run-01/trace/observer-enabled.json).

| Control result | Raw result |
| --- | --- |
| Target / observer / separate finalizer | Each `waitidCode=1`, `waitidStatus=0`, `rawWaitpidStatus=0`, `returncode=0` |
| Handler | Exactly one own SIGUSR1 invocation |
| Trace path | Zero events despite the known delivered signal; methodValidated false |
| Outer WSL bridge | Normal exit 1: `waitidCode=1`, `waitidStatus=1`, `rawWaitpidStatus=256` |
| Total outer elapsed | 0.907225419 seconds, within the shared 60-second budget |
| Cleanup | No deliberate cleanup signals, no unreaped children, exact own instance absent |

The bridge's exit 1 truthfully reports the failed method-validation condition;
none of the three control children failed or was terminated. No cancellation,
extra signal, retry or native test was performed. Raw waits and partial files are
preserved in [driver result](raw/run-01/driver-result.json) and
[outer result](raw/outer-result.json).

Independent read-only postflight at **18:25:31.739775 UTC** inspected only the 11
documented own PIDs and the two exact own instance paths, all absent.
[Independent postflight](raw/postflight-independent.json).

**An empty historical buffer cannot prove signal absence. The historical outer 143
cause remains unknown.** This known delivered signal missing from the trace is a
concrete method limitation, not a diagnosis or fix of #2473. The earlier
[clock observation](../clock2491-observer/README.md) must be read with that limit.
No inference about editor/client correctness follows from this control.

Driver/target sources, original plan/review, Root-go comment and all raw artifacts
are preserved byte-exact under raw/. Observer SHA remains
`e564fea969af597c9b39e5e2b793360b522f3c8069dbf291180cd093e27c1a53`; driver SHA
`bd4523d8b33ab084db438f54ed0abc90fc89a22f154a790ccee34dc4f3780deb`, target SHA
`97eb0ae83cb3324ecce66c48558d21a7ad670955c5af607ccbfb8af4eb1f3cdf`.
[manifest.json](manifest.json) binds the copies. Root owns review and publication;
no commit or push was performed by this documentation helper.
