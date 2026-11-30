# #2503: persistent command receipts, not a historical 143 fix

The new opt-in [record-command.py](../../../tools/unreal-engine/record-command.py)
records the direct command's kernel wait separately from its own intended exit
and the caller/tool boundary. It writes an incomplete receipt before launch and
atomically replaces it with flushed terminal or best-effort interrupted metadata.
[Usage and exact limits](../../../tools/unreal-engine/record-command.md).
No existing runner, engine, Windows setting, signal forwarding or child-cleanup
policy changes. The wrapper never signals its child or process group.

The historical [#2442 native result](../2442/native-result-v1.json) was successful,
but the [tool returned 143](../2442/outer-tool-status.json) and no outer receipt was
written. [#2388's outer receipt](../2388/opacity/outer.json) recorded child 0 before
[the tool returned 143](../2388/opacity/outer-tool-status.json). These remain
separate facts. The [retained private helper](retained-legacy-run-recorded.py)
only wrote after `subprocess.run`, leaving no start/interrupted record. Its current
copy is preserved byte-exact; [source binding](source-binding.json) explicitly
does not claim an unavailable historical wrapper SHA.

The replacement records exact own/direct-child identity, raw waitid/waitpid,
actual signed child code, an intended ordinary wrapper exit, and a permanently
unknown caller-tool code. TERM/INT writes a best-effort receipt then restores
default and sends only the same signal to itself. Incoming sender remains unknown;
the final self-rethrow is deliberate. An unobserved child remains null, never 0.
It may continue under its original owner. A previously recorded child 0 is not
changed into a claim that the wrapper or outer tool exited 0.

## Three targeted process groups

[Tests](../../../tools/unreal-engine/tests/test_record_command.py) ran once with a
shared 27-second timeout plus 3-second kill grace. Actual duration: **1.407 s**,
three groups passed, no Unreal/trace/ptrace/package or global setting involved.
[Original test log](process-checks.log), [receipts/raw waits](process-checks.json),
[actual tool completion 0](outer-tool-status.json).

| Control | Actual direct-child raw status | Wrapper observed by harness |
| --- | --- | --- |
| Normal exit 0 / 7 | 0 / 1792, CLD_EXITED | normal 0 / 7 |
| Normal exit 143 | 36608, CLD_EXITED, child code 143 | normal 143 |
| Child self-SIGTERM | 15, CLD_KILLED, child code -15 | normal 143 |
| Own wrapper receives controlled SIGTERM | child's code/waits remain null in receipt | raw 15, CLD_KILLED, code -15 |

The last control's one-second child self-finished 0 and was reaped by the test
harness; the recorder did not signal it. Only that harness temporarily enabled its
own per-process child-subreaper and restored the previous value, allowing exact
orphan reaping. The three groups also verify rejection of a repeated result/log
path without replacing the original receipt. All ten recorded wrapper/child PIDs
were checked gone by the tests and [independent read-only postflight](postflight.json).
The repeat-path helper itself was synchronously reaped by `subprocess.run`.

## Actual use in the independently necessary #2478 invocation

The published recorder ran unchanged around that invocation's finite supervisor,
not directly around the editor. [Source/receipt binding](actual-use-binding.json)
links eight original files already published with [the failed native experiment](../2478/attempt-2/README.md).
The [recorder receipt](../2478/attempt-2/recorder-result.json) persisted child identity,
CLD_EXITED 1 / raw 256, actual child 1 and intended recorder exit 1. Its own
`callerToolExitCode` remains null; the [separate actual tool completion](../2478/attempt-2/outer-tool-status.json)
reports 1. The 613.497 s includes the supervisor's bounded cleanup. No additional
editor or diagnostic run was started.

The enclosing image experiment was cancelled at its predeclared 600 s no-image
gate. Its supervisor deliberately sent TERM only to its own private wrapper,
which exited **normally 143 / raw 36608**. The canonical runner records
`RunCancelled`, signal 15 and code 143; that cancellation path does not retain the
editor's raw kernel wait. Those are different observations, not interchangeable
143 values. No completed PNG or native image acceptance is claimed. All nine
recorded processes and owned slot/Zen/display paths were independently absent
after cleanup, with protected input bytes unchanged.

This confirms the new persistence/interpretation utility in a real nonzero native
workflow. The source-bound short controls separately cover child 0/7, normal 143,
signalled child and interrupted wrapper. Root reviewed the actual receipt chain,
all linked raw hashes and unchanged tested/used implementation. This accepts the
status-preservation correction for #2503; it does not identify or fix #2473's
historical unknown signal cause.

## Remaining limits

This delivers usable persistence and unambiguous interpretation of the observed
process boundary. It proves no sender or historical receiving process and does
not make the outer tool reliable. It cannot observe its own final kernel wait or
its caller's wait; it adds no timeout or descendant-cleanup takeover. Hard kill,
I/O failure, a second signal, or a signal outside the wrapper may leave only the
incomplete receipt. Missing metadata is not evidence of success or signal absence.

[#2473](https://github.com/solwation/lunden-3d-apartment/issues/2473) remains open.
Its [positive SIGUSR1 control](../2473/positive-control/README.md) delivered a known
signal but captured zero events, so that tracefs method is **not validated**;
earlier empty buffers cannot establish absence of signals. This work neither
repeats that method nor starts another engine for diagnostic bookkeeping.

Base source: `43f0438e06a47af91bc6cf7d548c1d74aa467d5c`; exact tested script hashes
and historical evidence hashes are in source-binding.json. [Artifact hashes](manifest.json)
bind all new evidence except the manifest itself. No prior evidence was modified.
This original-only Unreal development utility has no public app transfer or
meaningful player image. Root owns review/integration/publication. No historical
cause resolution or reliable outer-tool behavior is claimed.

[Completion comment posted before the closing push](https://github.com/solwation/lunden-3d-apartment/issues/2503#issuecomment-7289014028).
