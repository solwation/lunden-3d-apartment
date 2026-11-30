# Bounded private signal instance: no spontaneous 143 observed

This adds a short tracefs observation to the [unresolved #2473 diagnosis](../README.md).
The earlier diagnostic commit `dc8593a279374eab1cf239dc8f62a15e8e014452` and every
existing evidence file remain unchanged. **The original spontaneous 143 still has
no established signal sender, receiving process, cause or remedy.**

The observation shared #2470's already justified v3 run and started no native job.
Its owner reported native-wrapper outer exit 0 at 17:36:46 UTC. No ptrace, synthetic
case, retry, global tracing configuration, mount, installation, editor/shader
attachment or native deadline extension occurred.

## Actual scope and timing

Root approved the [fixed script](observe.py) and [plan](PLAN.md), then separately
bound the already running wrapper PID **493067**, startTicks string **1423677**,
`/usr/bin/python3.12` and full v3 argv. [Root-go](root-go.json) records the fresh
identity, source/config hashes and unchanged native deadline 17:42:18 UTC.
[Heartbeat comment 7286586402](https://github.com/solwation/lunden-3d-apartment/issues/2473#issuecomment-7286586402)
records activation under session `olw-win10-codex-20261130`.

The one new instance was:

```
/sys/kernel/tracing/instances/lunden-2473-olw-20261130-211447ad6acd4453
```

Its only event filters were read back exactly before enable:

```
signal_generate: pid == 579656 || pid == 493067
signal_deliver:  common_pid == 579656 || common_pid == 493067
```

PID 579656 was our own root observer. Wrapper and observer were the only permitted
receivers. Unknown senders were eligible only for numeric/comm metadata of these
matching events; no sender process was inspected. Editor 494209 and shader workers
were never receiver filters or attached processes. Only the newly created instance's
recording bits, two event filters and 64 KiB-per-CPU buffer were written. Global
tracing controls, `trace_options`, `options/*` and `current_tracer` were not changed.
Unsafe inherited options would have aborted before enable; actual defaults passed
the reviewed checks. [Configured](run-01/observer-configured.json) and
[enabled](run-01/observer-enabled.json) receipts retain formats, prior/new control
values, exact filter readbacks, identities and timestamps.

| Recorded boundary | Actual result |
| --- | --- |
| Enable | 2026-11-30 17:36:39.884584 UTC |
| Disable | 2026-11-30 17:36:46.703447 UTC |
| Enabled window | 6.818863 seconds |
| Linux-side observation WSL bridge | raw waitpid 0, CLD_EXITED, status 0 |
| Linux-side finalizer WSL bridge | raw waitpid 0, CLD_EXITED, status 0 |
| Outer tool session 82374 | exit 0 |
| Cancellation/error | none recorded |

The observer's combined reason string is `target-ended-or-500-second-bound`.
The actual window was under seven seconds, and the independently owned wrapper
finished at that time; the 500-second observation bound was not reached.
The hard outer watchdog was 600 seconds and did not fire. Raw bridge statuses
remain distinct from the status of Python inside Windows WSL, which a Linux
bridge result alone cannot establish.

## Empty window and precise limits

The original [filtered raw buffer](run-01/signal-events-observer.trace) is **516 bytes**,
SHA256 `203e7e198f976217232f7389feb8b94c9fed1c8123f9179dd304e7b622e90ed2`.
Its header reports **0 entries / 0 written**. All 16 per-CPU stats reported zero
buffer-loss counters. [Postflight](postflight.json) preserves the counters, timing,
raw wait results, source/config hashes and exact process checks.

There is **no positive signal-event sample** in this short window. Successful
creation, exact filter readback, enable and cleanup do not validate the event data
path through an observed event. An empty buffer proves neither absence outside
this window nor the cause of the earlier 143. No spontaneous 143 was reproduced,
and no known signal sender or fix can be inferred. Kernel filter evaluation also
has overhead; no zero-overhead or gameplay-performance claim is made.

This deliberately omitted the old inner tracer, so it did not recreate that
subprocess topology. No new image or player acceptance is claimed; #2470 owns its
separate native and visual results.

## Cleanup and integrity

[The root observer result](run-01/observe-result.json) records its own instance's
recording and event bits switched off, the raw buffer and per-CPU stats saved,
and `instanceRemoved: true`. [The separate finalizer](run-01/finalize-result.json)
returned 0 and found that exact instance already absent. [An independent root
read-only check](instance-absence.json) confirmed absence at 17:38:50 UTC.
The [user result](run-01/user-result.json) preserves both raw waitid/waitpid records.

Known owned processes **579646, 579650, 579656, 582062 and 582065** were all checked
absent, with no matching private observation command left. No native target or
process group was signalled. There were no deliberate cancellation signals in this
run; the expected own SIGTERM/SIGINT in the earlier nested-method abort remain a
separate historical observation.

The script stayed at SHA256
`e564fea969af597c9b39e5e2b793360b522f3c8069dbf291180cd093e27c1a53`, and config at
`57bf9a8659e424032b3139376ecdcde651438a2870072d6e9f866ba70cb4a577`.
[Copied-artifact hashes](copied-artifacts.json) bind every copied script, plan,
config and raw receipt to unchanged private originals. The new local `.gitattributes` preserves raw `.trace` bytes alongside inherited
log attributes.

The concrete next action is to capture the **next naturally required affected
outer chain**, with separately reviewed exact ownership and scope. Additional
blind controls, synthetic cases, editor starts or retries are not planned or
reserved. #2473 remains open and unresolved, ready for Root's publication and
backlog decision; this is neither a fix nor an `integration-ready` handoff.
