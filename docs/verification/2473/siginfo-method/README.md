# #2473: validated signal metadata on one new own outer wrapper

This replaces the previously unvalidated tracefs observation method for one
explicitly owned process boundary. It identifies no historical 143 sender/cause
and closes no issue. No Unreal process started for these method controls.

[The C source](raw/watch.c) opens a fresh mode-600 raw receipt before launching
its one direct child. It records own/child PID and raw child wait. SA_SIGINFO on
its own TERM/INT records the incoming signal, sender PID/UID/code and monotonic
time. The handler uses only POSIX async-signal-safe getpid/clock_gettime/write/
fsync/kill. SA_RESETHAND restores default; the same signal is sent **only to self**
and delivered after the handler returns. No child/group signal, process-group
change, tracefs, ptrace, external-process handler or cleanup takeover is added.
A raw event is ten local little-endian int64 fields (80 bytes), bound by the
copied decoder/source and each file's hash. A short write is incomplete evidence.

## Positive controls, one run

[Actual control result](raw/control-result.json): **0.488153 s**, outer tool exit 0.
The [control source](raw/control.py) launches only its own short-lived processes.

| Control | Recorded child / wrapper outcome |
| --- | --- |
| Own normal child 0 | direct child raw 0; externally reaped wrapper raw 0 |
| Own normal child 7 | direct child raw 1792; externally reaped wrapper raw 1792 |
| Known test-parent sends TERM to exact owned wrapper | original sender PID/UID and SI_USER match the parent; wrapper actually terminates with kernel SIGTERM/raw 15; unobserved child status stays -1 in the raw signal event |

The interrupted wrapper did not signal its child. That 0.4-second child finished
itself 0 and was reaped by the control's temporary **own-process** subreaper;
its prior value was restored. [Independent read-only postflight](raw/control-postflight.json)
found all seven documented control processes absent without further signals.
[Decoded original controls](raw/control-decoded.json) were checked offline against
the raw normal-0/normal-7/known-parent-term files. No process control was repeated
for decoder verification. Only TERM was positively exercised; no INT run is claimed.

[Strict compile receipt](raw/compile.json) pins the final source and used binary.
Wall/extra warnings are errors. An earlier pre-control compile rejected a discarded
write return; the final source handles short writes before the single positive
control run. That initial compiler failure is disclosed in the preserved method
note; no original subprocess log for that first compiler invocation is claimed.
The compiled executable remains private; its SHA is retained, no opaque executable
is committed. Source/binary did not change after the positive control.

## Necessary native observation and limits

The method was approved only around the recorder of the independently necessary
#2544 canonical import, with the same fixed 1470 s engine / 1500 s supervisor +
30 s cleanup budget. Its first harness invocation hit a CLI argument error before
any editor; the separate corrected canonical-2 invocation started at 19:30:35 UTC.
The actual native observation ended after its declared resource rule triggered:
524 KiB global swap with 23.337 GiB available, at 19:34:35 UTC. Its supervisor
sent planned TERM only to its own inner wrapper, which exited normally 143/raw
36608. Cleanup finished at 19:34:47 UTC, total 252.079 s. This is a known planned
cancellation, not a spontaneous historical 143 reproduction. The fixed rule's
wording is preserved; that tiny swap value does not establish memory exhaustion.
The canonical import did not complete and no successful sync stamp was written.

[Actual native watch events](raw/canonical2-decoded.json) contain start, child and
raw direct-recorder wait **256 / normal child 1**, with no incoming signal record
on the watch itself. [Recorder](raw/canonical2-recorder-result.json) independently
observed supervisor child 1/raw 256; [supervisor](raw/canonical2-supervisor-result.json)
observed the inner wrapper's normal 143. The [external tool](raw/canonical2-outer-tool-status.json)
reported 1. This is not a raw kernel wait of the watch itself: that stays unknown.
[Exact start identities](raw/canonical2-native-start-identities.json),
[bounded result](raw/canonical2-exit-summary.json) and
[independent cleanup](raw/canonical2-native-final-cleanup.json) retain the chain.
All nine recorded own processes and the owned slot/Zen paths were absent; all
139 prepared inputs and 258 authored read locks/bytes passed their postguards.

The preceding [CLI-only invocation](raw/canonical1-decoded.json) also recorded
child 1/raw 256 and no incoming watch event, with tool 1 documented in its
[preserved external completion summary](raw/canonical1-preflight-failure-summary.json).
It started no editor because its private argv combined NullRHI with a render-only
option. The CLI watch PID is in raw events, but its startTicks were not captured
before that short process ended; no complete identity binding is invented for it.
Both original receipt sets are preserved unchanged. Neither invocation is an
extra editor for signal diagnosis, an image/import success or a 143 cause fix.

This wrapper instruments **only itself**. It cannot observe every other receiver,
its own eventual kernel wait or its caller's wait. A normal direct-child wait is
not a native/editor result. The decoder deliberately leaves ownFinalKernelWait
and callerToolExit null; external control/tool records remain separate. Sender
PID/UID/code alone does not establish an executable identity or motive, and the
explicit self-rethrow is not an external sender. A late incoming signal may
coexist with an already recorded child 0. Hard kill, I/O failure or further
signals can leave incomplete metadata. No incoming event never proves absence
of a signal or reliability of the outer tool.

The [earlier positive tracefs control](../positive-control/README.md) remains
**invalid as an observation method**: it received SIGUSR1 but recorded zero
events. New SA_SIGINFO control success does not retroactively validate old empty
buffers. Historical 143 cause and #2473 acceptance are still unresolved. This
original-only nonvisual diagnostic needs no product image, player changelog,
public transfer or application release.

[Manifest](manifest.json) binds all 33 byte-exact private originals and the new
publication files except the manifest itself. Root owns integration/publication.
