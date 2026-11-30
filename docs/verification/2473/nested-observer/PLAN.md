# Proposed nested observation; not executed

This is instrumentation of the next separately approved #2470 run, not an extra editor start or a synthetic third control. A fresh config must first bind the Root-confirmed wrapper PID, startTicks, exact executable and complete argv. The template has no target and rootGo=false. Every layer rechecks that identity immediately before starting its own tracer. Do not run the template.

Exact outer launch (only after separate Root approval):

```
/usr/bin/timeout --foreground --signal=TERM --kill-after=5s 895s /usr/bin/python3 /home/devcontainers/.local/state/lunden-codex-20261130/2473/nested-observer/launch.py /home/devcontainers/.local/state/lunden-codex-20261130/2473/nested-observer/target-config.json --execute-after-root-go
```

The user launcher starts:

```
/mnt/c/Windows/System32/wsl.exe -u root -- /usr/bin/python3 /home/devcontainers/.local/state/lunden-codex-20261130/2473/nested-observer/root-gate.py /home/devcontainers/.local/state/lunden-codex-20261130/2473/nested-observer/target-config.json --execute-after-root-go
```

The root gate starts this outer tracer as parent of our new observer:

```
<private-strace> -ttt -ff -I 2 -e trace=clone,clone3,fork,vfork,execve,execveat,exit,exit_group,wait4,waitid,kill,tgkill,tkill,pidfd_send_signal -e signal=all -o <new-output>/observer-chain.strace /usr/bin/python3 <this-dir>/observer.py <target-config.json> --execute-after-root-go
```

The observer starts this inner tracer, without -f:

```
<private-strace> -ttt -e trace=kill,tgkill,tkill,pidfd_send_signal -e signal=all -o <new-output>/target-signals.strace -p <exact-confirmed-wrapper-PID>
```

`<private-strace>` is the already provenance-verified Ubuntu binary at ../strace-package/root/usr/bin/strace. No package installation, policy change, environment dump, file/network/pipe IO trace, syscall injection, target signal, editor attach or shader attach occurs. execve records only our own newly launched command arguments; environment values are not expanded (no -v/--no-abbrev). Raw output files are never edited. Only this new output directory is exported to UID 1000 at the end.

Scope and ptrace nesting:

- The outer -ff follows only fork/vfork/clone descendants of the observer it launches: expected processes are that observer Python and its newly launched inner strace. The native wrapper already exists independently. It is attached by the inner tracer; an attach is not a fork. Its children and threads are not followed by the inner command.
- The inner strace is both a tracee of the outer strace and tracer of a different process. Neither tracer claims a second attachment to the same tracee. Runtime failure of this nesting is a recorded method failure, not justification for a broader attach or a global ptrace change.
- Each observer-chain.strace.PID file enumerates one actually followed process. Those PIDs are compared with own persisted observer/inner identities, with fork/exec lines retained for independent review. The gate watches these own output PIDs and snapshots their exact identity. The expected native wrapper PID must never occur in outer filenames. Unexpected PIDs or a target match fail the scope check; none is relabelled as acceptable.
- The outer observer and inner tracer will incur ptrace pauses at selected syscalls/signals. The wrapper main thread incurs the inner trace's pauses. The editor and shaders are not traced. This is a separate instrumentation limit on #2470 evidence; no claim of zero overhead or of a new #2473 target failure follows from a healthy run.

Budget and cleanup:

- Inner observation: at most 820 seconds, then SIGINT to its own tracer PID only, with 5 seconds for detach and 5 seconds for an own-tracer-only forced stop.
- Root gate: at most 840 seconds waiting for the owned outer strace, then the same 5+5 own-process cleanup. A surviving orphan inner tracer is identified by PID/startTicks/exe/complete exact argv recorded from our own child/fork evidence, then only that owned tracer receives SIGINT and, if needed, SIGKILL after 5 seconds; another 5 seconds are bounded for disappearance. A missing/mismatched identity is reported and never guessed.
- User launcher: at most 880 seconds waiting for its own wsl.exe bridge, followed by 5+5 seconds of signals to that owned bridge only. Independent timeout uses --foreground (no process-group delivery) at 895 seconds and force-stops only this driver after another 5 seconds. These are observation processes, never the native target or its group.
- The root gate runs its outer strace in a separate session; the inner tracer also has a separate session. No killpg or negative PID signal is used. No --kill-on-exit is used. Outer -I 2 is explicit because strace's default with -o FILE PROG otherwise blocks fatal interrupts.
- If a control supervisor is abruptly killed, surviving observation process identities remain in early receipts and fork logs. We verify only those exact owned processes after completion. External SIGKILL can prevent any process's own final receipt; raw trace and outer wait records must remain distinguishable from such a missing receipt.

Raw outcomes:

The user launcher persists raw waitid+waitpid for the Linux-side wsl.exe child. The root gate persists the same for the outer strace. The traced observer persists the same for the inner strace. The observer's own exit/signal is also present in the outer per-PID raw trace; per the installed strace manual, command-mode strace mirrors its command's exit or signal. Signal records contain kernel siginfo sender PID/UID/code where available. No extra sender process or other-session commandline is read without permission.

Attached strace exiting 0 does not establish target success (already demonstrated by target exit 7). The new wrapper's actual native/runner/outer statuses remain owned by #2470. Windows-internal WSL Python status cannot be inferred merely from a Linux wsl.exe normalized 143. A successful observed run still does not close #2473.

Primary local evidence: the already verified official Ubuntu strace 6.8 package manual, lines 415–449 (-f/-ff), 458–485 (interruptibility), and 1732–1758 (command status versus attach-only status). GNU timeout --help documents --foreground and --kill-after. No execution or attach has occurred for this plan.
