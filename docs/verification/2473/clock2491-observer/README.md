# #2473: observation around the necessary #2491 clock proof

The separate, necessary rendered #2491 test completed successfully. This observer
watched only its exact Python wrapper main-thread receiver PID 1063655 and the
own root observer PID 1080409. It never traced the editor or shader workers and
used no ptrace. The original reviewed observer remains byte-identical at SHA-256
`e564fea969af597c9b39e5e2b793360b522f3c8069dbf291180cd093e27c1a53`.

Actual enable period was **18:03:02.231152–18:06:38.525219 UTC** on 2026-11-30,
216.294067 seconds. The original trace is **516 bytes, zero events**, SHA-256
`203e7e198f976217232f7389feb8b94c9fed1c8123f9179dd304e7b622e90ed2`.
All 16 CPU loss counters were recorded as zero. Bridge, finalizer and tool exits
were zero; no observation cancellation or target/group signals were sent.
[Original postflight](postflight.json), [original trace](run-01/signal-events-observer.trace).

**This empty buffer does not establish that signals were absent.** The later
[known self-signal control](../positive-control/README.md) recorded a real SIGUSR1
handler invocation but still produced an empty buffer with the same observation
method. The signal data path therefore remains unvalidated/limited. Neither this
zero-exit context nor the positive-control attempt reproduces, diagnoses or fixes
the historical outer 143. Its cause remains **unknown**. The filtered main-thread
receivers also do not cover the whole outer infrastructure.

The exact own instance was removed and all documented own processes ended.
A new independent read-only check at **18:25:31.739775 UTC** inspected only the
11 documented own PIDs and the exact two own instance paths: all were absent.
[Independent postflight](postflight-independent.json). No new native or test was
run for this documentation check.

All previously copied raw files and the earlier copied-artifacts.json remain
unchanged. [manifest.json](manifest.json) records the complete folder's bytes;
.gitattributes preserves raw JSON/Python/log/trace bytes across platforms.
This is additional method evidence for the still-open #2473, not a root-cause or
fix claim. Root owns review/publication; no further unchanged-method retry is planned.
