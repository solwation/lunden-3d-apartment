# Proposed private signal-event instance; not executed

Purpose: observe signals to the newly launched WSL-root observer that waits for the already justified #2470 v3 wrapper. This does not start an editor, reproduce a synthetic case or attach a tracer. The script intentionally contains no ptrace/strace path. An inner -p attach is outside this plan and would require separate review.

Files: one short Python script, observe.py, and a config template. The target is currently null, rootGo=false, includeWrapperSignals=false. A future final config must bind Root's exact already-started outer-wrapper PID/startTicks/exe/argv, source hashes, unique instance name and output directory. Root gives separate go after that binding. The final worker launch must preserve these reviewed script bytes.

Exact proposed launch after approval:

```
/usr/bin/timeout --foreground --signal=TERM --kill-after=10s 590s /usr/bin/python3 /home/devcontainers/.local/state/lunden-codex-20261130/2473/instance-observer/observe.py launch /home/devcontainers/.local/state/lunden-codex-20261130/2473/instance-observer/config.json --execute-after-root-go
```

The user layer runs, as a structured argv list:

```
/mnt/c/Windows/System32/wsl.exe -u root -- /usr/bin/python3 /home/devcontainers/.local/state/lunden-codex-20261130/2473/instance-observer/observe.py observe /home/devcontainers/.local/state/lunden-codex-20261130/2473/instance-observer/config.json --execute-after-root-go
```

Its finally path runs the same list with mode `finalize`. The fresh root finalizer is solely for closing and removing this exact observation's unique instance, including when the original root observer died before its finally. It does not mount, enable a second instance, trace a process or launch Unreal.

## Exact event scope

Instance path is fixed by the prepared template:

```
/sys/kernel/tracing/instances/lunden-2473-olw-20261130-211447ad6acd4453
```

Creation refuses an existing path. No other instance directory, global tracing_on, global event filter, trace_options, options/*, current_tracer or global trace buffer is written. An ownership intent binds this name, config SHA, root observer's exact PID/startTicks/exe/argv, and absence before creation; the created inode is saved immediately afterward. The unique prefix/name is never reused.

The default approved candidate set contains only the new root observer's PID R:

```
signal_generate/filter: pid == R
signal_deliver/filter:  common_pid == R
```

If Root explicitly approves includeWrapperSignals=true at final binding, only the separately pinned wrapper PID W is added: `pid == R || pid == W`, and `common_pid == R || common_pid == W`. No editor, shader, child process, process group or unknown sender PID is added. The template defaults false. PID fields filter a main thread, not every thread of a process group.

Only signal_generate and signal_deliver are enabled. Unknown senders contribute only the numeric/comm signal metadata already present in these matching events. No unknown sender process is opened, attached, inspected or followed. Before reading exe/argv for a known PID, /proc startTicks must still match; PID reuse ends the known identity check. PID event filters themselves cannot encode startTicks, so a filter is not a permanent ownership claim.

The root observer checks its per-instance event formats and writes both exact filters before enabling either event. Readback must match each expression exactly apart from whitespace. Unsupported fields or readbacks abort and clean up; there is no broader fallback.

## State and cleanup

All writes are under the unique new instance: tracing_on=0, events/enable=0, buffer_size_kb=64; the two filters; clearing its own new buffer; the two event enable bits; then tracing_on=1. Each write records its previous value, new value and UTC. Formats, configured state, enabled state, identities, cancellation and final state are separate persistent receipts.

The kernel documentation warns that trace_options may affect other instances. Therefore this script NEVER changes trace_options, options/* or current_tracer, even through the new path. It only reads its new instance's options: enabled stacktrace/userstacktrace, trace_printk_dest or copy_trace_marker cause an abort; absent context-info also aborts. If current_tracer exists, it must already be nop; if absent the instance is event-only. Unsupported or unsafe defaults are a method limit, not permission to change global options.

On TERM/INT/HUP or completion, the root finally turns off this instance's recording and both events, copies its filtered buffer byte-for-byte to a new raw file, records per-CPU buffer loss/stats, then removes the instance. No trace_pipe, global trace, other instance, other filter contents or saved commandline cache is read. Root exports only this run's private artifact files to UID 1000.

The user launcher also runs the separate root finalizer after every observed bridge outcome. If the exact owned root observer still lives, the finalizer first records its deliberate TERM and waits five seconds; if necessary it records a deliberate KILL to only that own observer and waits another five. It never signals the native wrapper or a group. A changed owner identity or instance inode is a method failure. If the creator died between mkdir and saving its inode, only the previously absent unique instance name in this run's SHA-bound ownership intent is eligible for cleanup; no pre-existing instance is eligible. Buffers from observer and finalizer have separate filenames and are not overwritten.

The observer monitors for at most 500 seconds. User bridge wait is at most 540 seconds plus 5+5 seconds own-bridge cleanup; finalizer wait is at most 25 seconds plus 5+5 own-finalizer-bridge cleanup. The independent foreground timeout sends TERM only to this user driver at 590 seconds and force-stops only it after another ten: hard outer bound 600 seconds, never group delivery. The root finally and the separately invoked finalizer cover catchable cancellation and a killed root observer. Simultaneous SIGKILL/host loss of every cleanup layer cannot run userspace finally code; exact ownership intent remains for explicit recovery. No absolute cleanup guarantee across host termination is claimed.

## Evidence and method limits

Linux-side wsl.exe raw waitid+waitpid is saved before normalization. The root observer writes its own status/cancellation/cleanup receipt. If it dies before that receipt, the surviving filtered instance can retain kernel signal generation/delivery, which the root finalizer harvests. The Linux wsl.exe raw status alone still does not establish Windows-internal Python status. Deliberate finalizer TERM/KILL actions have explicit markers and cannot be called spontaneous 143. User cancellation records a signal number and time, not a sender; an outer watchdog timeout remains a timeout rather than proof of a spontaneous signal source.

This is an untested capture method until the one authorized native opportunity. It omits the old inner tracer and therefore does not reproduce that exact subprocess topology. No clean result, empty filtered buffer or successful cleanup would establish the missing #2473 sender/cause/fix. Buffer loss also limits absence claims. Kernel event callbacks evaluate filters outside the recording set, so no zero-overhead claim is made, although there are no ptrace stops. No global policy/ptrace change, installation, mount, BPF, synthetic target or extra native invocation is involved.

Primary sources: [kernel instances documentation](https://docs.kernel.org/trace/ftrace.html#instances) describes separate instance buffers/events and warns about shared trace_options. [Kernel event filtering](https://docs.kernel.org/trace/events.html#event-filtering) describes event-field filters and formats. Our earlier read-only tracefs receipts establish the local signal field names and root permissions; per-instance availability is checked only after the separately approved unique creation. Failure never falls back to the global instance.
