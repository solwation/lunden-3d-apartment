# Prepared positive-control driver, not executed

`driver.py` is 98 lines and has only been syntax-compiled. `target.py`, PLAN.md,
the e564fea9 observer and all previous proof/2491 commits remain unchanged.
No target/observer/finalizer or trace instance has been started for this control.

The driver enters as root through one own WSL bridge. It directly owns target,
observer and the separate finalizer children and retains their raw waitid (WNOWAIT)
and waitpid statuses before setting Popen.returncode. It refuses an existing run-01.
Target and unchanged observer SHA are checked before any child start. The target
registers its handler before ready, waits at most 20 seconds, sends exactly one
SIGUSR1 to itself, writes its actual receipt and exits. It is not a 143 reproduction.

After target-ready, exact target PID/startTicks/exe/argv bind the new nonce/config.
The driver waits for actual observer-enabled metadata, binds that to the expected
observer identity and config SHA, and reads current controls only in this exact
own instance: tracing_on, both signal event enable/filter files, tracing_cpumask,
set_event_pid and set_event_notrace_pid. It requires enables1 and exact narrow
filter readbacks before writing send-approved. Missing optional controls remain
null; restrictive controls are recorded without changing them.

Budget starts in the outer caller BEFORE its own WSL bridge launch. Pass that
same-kernel monotonic timestamp as the final argument:

```
[WSL, '-u', 'root', '--', '/usr/bin/python3', DRIVER,
 '--execute-after-root-go', str(outer_start_monotonic)]
```

Root owns the outer bridge's launch/raw-wait receipt and must retain it too. Do not
use observe.py's launch mode (its own waiting budget is 540 seconds). The inner
driver requires less than 15 seconds already elapsed at entry, waits target-ready
until budget+5, observer enable until+10, target completion until+22 and observer
completion until+25. Cleanup always attempts a separate own-instance finalizer;
target stop is bounded to+27, finalizer wait to+45, remaining own child stop/reap
to+52. TERM/INT/HUP trigger finally; repeated cancellation signals during cleanup
are recorded without interrupting cleanup. A shared deadline/alarm at+60 covers
outer bridge startup, activity and finalization, not 60 seconds plus cleanup.

Concrete risks and limits:

- A kernel/API stall reaching the last-resort 60-second alarm yields an explicit
  hard-timeout/incomplete-cleanup partial, kills only unreaped direct own children
  and exits124. It cannot honestly certify finalizer completion or instance removal
  on that exceptional path. Normally the separate finalizer starts by27 seconds,
  giving substantial time before the hard bound. Root can recover the exact nonce
  from config.json/ownership intent if such a failure occurs; this driver never
  reports successful cleanup merely because it hit the bound.
- No-event buffers with an actual handler receipt mean the method remains
  unvalidated/limited. Success requires both known SIGUSR1 generate and deliver
  records tied to the target PID, plus handler count1, all child exits0 and own
  instance absence. A partial one-event sample is preserved without claiming both
  paths are validated. No retry is scheduled.
- The caller must provide monotonic time from this same WSL kernel and preserve
  the outer bridge receipt. A late bridge setup fails before releasing the signal;
  it does not get a fresh extra 60 seconds.
- Cleanup may deliberately TERM/KILL only the driver's own control children; those
  actions are separately logged and are not the known self-SIGUSR1 sample.
- Tracepoint availability/filter details and process timing are still empirical.
  This control validates that observation path only; it diagnoses neither the
  historical143 nor any editor/client behavior.
