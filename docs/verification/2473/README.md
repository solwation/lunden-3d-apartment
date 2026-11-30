# Unresolved outer exit 143: bounded diagnosis (#2473)

**The sender, receiving process and cause of the spontaneous outer 143 remain
unknown. No fix or closure acceptance is claimed.** This checkpoint records a
source review, a new failure of our observation chain, two plain Python controls,
and one cancelled nested tracing attempt. No additional Unreal invocation was
started for #2473, and no runner, engine, asset or product behavior was changed.

## Historical source binding

[Source binding](source-binding.json) compares six supervision functions in
`tools/unreal-engine/run-linux.py` at the first documented post-#2471 source
`53ad36797de7750ee9c71ffe95279fa944cf0b2c` and this worker's pinned base
`add4f260f5cfacd7f0ce61bb603183fa561ea496`. `cancellation_signals`, `write_result`,
`child_pids`, `owner_managed_service`, `stop_children` and `run_process` have
identical canonical ASTs. [The read-only reproduction](verify-source-binding.py)
uses the committed revisions, not a moving branch. This establishes no later
change in those functions that could be called a fix for these observations.

The [#2471 reproduced cleanup failure](../2471/README.md) was a different, earlier
case: an orphan forwarded a cleanup signal to its new parent. Its fix predates
#2473. Later evidence includes [#2428's native/runner 0 with outer 143](../2428/outer-status.json)
and [#2409's native kernel exit 0](../2409/kernel-exit-observation-v6.json) with
[an incomplete runner result](../2409/runner-result-incomplete-v6.json).
[The issue discussion](https://github.com/solwation/lunden-3d-apartment/issues/2473)
also records Chromium cases, so UnrealTraceServer is not established as a shared
cause. Its previously examined `Signalling parent` path used SIGUSR1, not proof
of a SIGTERM sender. [Source diagnosis](source-diagnosis.json) preserves these limits.

A normalized **143** alone does not distinguish a process terminated by SIGTERM
from a program returning exit status 143. The affected historical outer boundaries
lack the kernel wait status and signal siginfo needed to make that distinction.

## First observer: target 0, observation outer 143

The approved signal-only attach observed the independently running #2470 wrapper
PID 3957620/startTicks 1195358. Its [raw trace](first-observer/owned-wrapper-signals.strace)
contains an outbound `kill(3958747, SIGTERM)` at 17:03:49.135625 UTC and target exit
0 at 17:03:57.637785 UTC. The #2470 owner bound PID 3958747 to that run's private
Xvfb and its planned cleanup; its own native/runner/outer outcomes were all 0.
The owner-reported identity and cleanup receipt paths remain in the
[observation record](first-observer/trace-outer-observation.json).

Our separate observation tool session **27393 returned normalized 143**, the
supervisor disappeared, and `owned-wrapper-trace.json` was never produced. Its
root-owned raw trace and stderr remained unchanged. This is a new failure of the
observation's outer chain, not a failed #2470 target. The observer was not itself
signal-traced, so receiver, sender, raw termination status and reason remain unknown.
[Launch](first-observer/trace-launch.json),
[positive attachment](first-observer/trace-attach-confirmed.json),
[exact target relationships](first-observer/target-process-relations.json) and the
[actual supervisor script](first-observer/trace-owned-wrapper.py) are preserved.

The trace covered only that target's main thread after attach. A lack of selected
incoming signals there says nothing about parents, other threads, the observer,
or time outside attachment. Ptrace pauses affect the wrapper thread; no editor or
shader process was attached.

## Two plain Python controls

Two approved controls used eight-second, user-owned sleeping Python targets and
the same private root/WSL/strace supervisor topology. No signals were injected
into targets. [Evaluation](control/evaluated-result.json) checks their planned
exit values explicitly; driver exit 0 is not treated as proof of target success.

| Case | Target raw waitpid / waitid | Linux WSL bridge | Observer final receipt |
| --- | --- | --- | --- |
| Planned normal 0 | 0 / CLD_EXITED, status 0 | exited 0 | present |
| Planned child error 7 | 1792 / CLD_EXITED, status 7 | exited 0 | present |

Both targets matched their expected status. Both attached tracers returned 0;
the [second raw trace](control/child-error-7/owned-wrapper-signals.strace) still
correctly records target exit 7. **An attach-only tracer's exit 0 does not establish
the target's exit 0.** The two controls completed in 16.164 seconds, within the
common 90-second budget. Exact owned target, bridge, observer and tracer processes
were checked gone. All scripts and each case's raw wait results are retained under
[control](control/control-result.json).

These controls did not reproduce the observation-chain 143. Their Linux raw wait
information covers the Linux-side `wsl.exe` bridge, not a retrospective kernel
wait status for Python inside the failed Windows WSL invocation.

## Nested tracing attempt: method failure and planned cancellation

One further observation shared #2470's separately justified warm follow-up;
it added no engine start. [The reviewed plan](nested-observer/PLAN.md),
[fixed file hashes](nested-observer/prepared-files.json) and
[exact target binding](nested-observer/target-binding.json) are archived.
The target was wrapper 225625/startTicks 1339637; editor 226767 already existed
before our observer started and was never attached.

The outer `strace -ff` launched only our observer and followed its new descendants.
The inner tracer positively attached only to the existing wrapper, without `-f`.
However, the inner strace also forked two self-test children. Outer trace files
therefore covered **249177, 249197, 249204 and 249206**, exceeding the approved
expected pair (observer and inner tracer). The inner trace records its own
`kill(249204, SIGKILL)`; the other self-test exited 1. Its stderr reports
`test_ptrace_get_syscall_info: PTRACE_TRACEME: Operation not permitted`.
These extra processes are retained as a **method failure**, not reclassified into
a successful scope check. No broader attach or retry followed.

The [method receipt](nested-observer/method-failure.json), all four raw outer PID
files, stderr and [postflight](nested-observer/postflight.json) preserve the result.
The outer inner-tracer log contains 19,264 SIGCHLD records, largely the nested
tracer's ptrace-stop notifications. This adds instrumentation overhead to the
wrapper; it is not a gameplay performance measurement. The target's signal log is
empty for this short observation window, not evidence about its entire run.

Root approved immediate, exact-identity cancellation of **our root gate** at
17:20:32.078168 UTC. [The cancellation request](nested-observer/root-gate-cancellation-request.json)
records the known sender and target. This deliberately generated control sequence
must be distinguished from a spontaneous 143:

| Boundary | Actual preserved outcome |
| --- | --- |
| Owned root gate 249173 | caught our deliberate SIGTERM 15 |
| Owned outer tracer 249174 | raw waitpid 2, CLD_KILLED, SIGINT 2 from planned cleanup |
| Owned inner tracer 249197 | raw waitpid 2, CLD_KILLED, SIGINT 2 from planned cleanup |
| Linux WSL bridge 249164 | raw waitpid 256, CLD_EXITED, exit 1 (method/scope failure) |
| Outer tool session 1922 | exit 1 |

[Root-gate result](nested-observer/run-01/root-gate-result.json),
[observer result](nested-observer/run-01/observer-result.json) and
[user result](nested-observer/user-result.json) are complete. The detached observer
wrote its own final receipt; a raw wait status for its later exit is unavailable
after outer detachment. No native target or process group was signalled. All eight
known owned observation/bridge/self-test PIDs were checked gone; the live native
wrapper had **TracerPid 0**. The postflight also confirms the target never appeared
in outer followed-PID files and all reviewed source/config hashes remained fixed.

## Read-only tracefs feasibility

A final authorized availability check found tracefs already mounted at
`/sys/kernel/tracing`. Root can read both `signal_generate` and `signal_deliver`
formats. The `instances` directory exists and contained **zero instances**.
[Root metadata and formats](tracefs/tracefs-availability-root.json),
[user permissions](tracefs/tracefs-availability-user.json) and the
[read-only inspection script](tracefs/inspect-tracefs.py) are retained.

`signal_generate` exposes `common_pid` plus `sig`, `errno`, `code`, `comm`, `pid`,
`group` and `result`. `signal_deliver` exposes `common_pid`, signal/code and handler
metadata. These support considering a future private instance with event-field PID
filters: generation's target `pid` differs from the current task `common_pid`;
delivery has no separate target `pid` field. No filter semantics or collection were
tested. No instance was created, no mount/enable/filter was written, no existing
filter content or event data was read, and no BPF package was installed. Any future
collection requires its own exact scope and approval; none is reserved here.

## Integrity and remaining acceptance

[Copied-artifact hashes](copied-artifacts.json) map every copied raw/script/receipt
back to its private original with identical bytes. Local attributes disable text
conversion/diffs for raw logs and trace files. Scripts are archived evidence tied
to completed PID/config values, not reusable authorization to attach again. The
private official Ubuntu strace package provenance is preserved; no Epic engine
source files are included. The entire product checkout outside this new evidence
directory remains unchanged.

There is no demonstrated signal sender, receiving process or causal fix for the
spontaneous 143. Closing #2473 would require that missing causal evidence and a
verified remedy. This checkpoint is an unresolved diagnosis for Root's review and
queue decision, with no `Fixes` or `integration-ready` claim. No product change or
shared implementation improvement was produced for downstream porting.
