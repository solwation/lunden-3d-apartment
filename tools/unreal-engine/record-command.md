# Record a Linux command's status (#2503)

`record-command.py` is an opt-in observer around one command, such as the Linux
Unreal runner. It records that direct command's status. The native Unreal result,
this wrapper's actual exit, and the outer terminal/tool status remain separate.
It does not change `run-linux.py`, Windows/product settings, process groups,
signal forwarding, time limits or engine cleanup.

Choose fresh log/result names in an existing private Linux directory:

```sh
python3 tools/unreal-engine/record-command.py \
  --cwd /absolute/project/checkout \
  --log /private/run-unique/outer.log \
  --result /private/run-unique/outer.json \
  -- python3 tools/unreal-engine/run-linux.py \
    --engine-root /absolute/UnrealEngine/5.8.4 \
    --data-dir /private/linux-data --timeout 600 python /absolute/check.py
```

The recorder reserves fresh paths and publishes a flushed incomplete receipt
before launch. Updates use a temporary file and atomic replacement, with file and
directory fsync. Initial publication uses a same-directory hard link to avoid
replacing an existing attempt. Existing log/result paths are rejected. Use a
filesystem supporting these Linux operations; setup failure starts no command.
It adds no timeout or descendant cleanup: a runner's own bounds and ownership
remain in charge. The log contains the command's original stdout/stderr.

The receipt contains the exact requested command, wrapper/direct-child Linux
identity (PID/startTicks, parent, process group, session, executable and argv),
and raw `waitid` plus `waitpid` status when the direct child was actually observed
and reaped. `actualChildExitCode` follows Python's convention: nonnegative normal
exit, or negative signal number. `completed` describes completed observation of
the direct command, not overall Unreal acceptance. `wrapperIntendedExitCode` is
an intended ordinary wrapper exit; it cannot measure its own eventual kernel
exit. `callerToolExitCode` is always null because an inner process cannot observe
that outer boundary.

| Direct child | Raw waitpid | `actualChildExitCode` | Intended ordinary wrapper exit |
| --- | --- | --- | --- |
| exits 0 | 0 | 0 | 0 |
| exits 7 | 1792 | 7 | 7 |
| exits 143 | 36608, normal exit | 143 | 143 |
| killed by SIGTERM | 15, signalled | -15 | 143 |

The two 143 cases are distinguishable in the raw receipt. They must not be
collapsed into success or treated as proof that this wrapper received a signal.
The native runner may also return 1 after native exit 0 when its log/report
checks fail; always inspect the native runner result separately.

On SIGTERM/SIGINT, the recorder makes a best-effort atomic interrupted receipt,
restores default handling, and sends **only itself** the same signal. It never
signals its child or process group and never takes over their cleanup. The first
incoming signal's sender remains unknown. The final self-signal is a deliberate
rethrow preserving kernel signal termination, not a discovered external sender.
A child not yet observed has null wait/exit fields; it may continue running under
its existing owner. Previously observed child status is retained. A late wrapper
signal can therefore coexist with a correctly recorded child 0. SIGKILL, I/O
failure, a second signal, or termination outside this process can leave only an
earlier incomplete receipt. Absence of a signal receipt proves no signal absence.

This closes a persistence/interpretation gap in the old private `run-recorded.py`.
It does **not** fix or identify the historical outer 143 cause. The outer tool can
still report 143 after child 0; never rewrite that result as 0. #2473 remains an
independent unresolved signal-cause investigation. Its positive control delivered
an own SIGUSR1 but recorded zero trace events: that tracefs method is not validated,
and empty historical buffers cannot establish absence of signals.

Verification: three short process groups in `tests/test_record_command.py`,
covering 0/7 and fresh-path rejection, normal 143 versus child self-SIGTERM, and
an exact own-wrapper SIGTERM with unknown child status. Only the test harness
briefly enables its own per-process subreaper and restores it, to reap the short
self-finishing orphan after deliberately stopping the wrapper. The production
observer never does this. No Unreal, attach, trace or global configuration change
is required. [Source-bound results](../../docs/verification/2503/README.md).
