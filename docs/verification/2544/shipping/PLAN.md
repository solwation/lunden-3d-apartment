# One bounded stock Linux Shipping cook, #2544 — preparation only

No UAT/native, installation copy, test suite or repeated release --plan has run
from this preparation. Root's existing shipping-plan-receipt.json (tool 36503,
exit 0, fourteen zones) is reused. Root must fully review these private files
and issue a separate concrete go after the current images and source/world/
process guards are accepted. Nothing here changes versioned product code.

Source: ea071ffcc6458f2d77b6500f7547918eb6075144, Epic Linux 5.8.4,
app 0.3.5/content 25. New output must not exist:
`/mnt/d/LundenBuilds/linux-0.3.5-2544`.
The ordinary release-linux.py is imported from that exact clean source and its
main/normal import gate, stock Shipping arguments, runtime hash comparison,
archive check and build-info writer remain unchanged. The only decoration of
uat_arguments appends one argument:

```
-AdditionalCookerOptions=-corelimit=4
```

This limits the cook commandlet's reported CPU capacity. It does not change any
render setting, asset, installed engine/project configuration or OS affinity.
No DefEngineIni, low profile, NullRHI, software/CPU Vulkan, SM5 override or product
render flag is introduced. Diagnostic driver/SDL environment overrides are
rejected before UAT. All ordinary packaging/graphics arguments remain exactly
the stock list, checked before the unchanged runner launches it.

The exact archive members are bound by SHA and source line references in
engine-source-references.json. The installed AutomationUtils and Scripts DLLs
and Build.version match the same archive bytes. No Epic source files/excerpts
are copied or published. The source chain is:

- ProjectParams.cs reads AdditionalCookerOptions; CookCommand.Automation.cs
  appends that text to its normal commandlet parameters.
- CommandletUtils.cs passes the resulting parameters into the actual cook
  command, without requiring a product source change.
- FLinuxPlatformMisc inherits the Unix implementation. Both Unix physical and
  logical core counts apply the process command line's corelimit.
- ShaderCompiler.cpp receives those counts and, for <=4 logical cores, selects
  cores minus one, clamped to at least one. This low-core branch precedes the
  alternative buildmachine/memory-pressure path; ForceAllCores does not bypass
  the later low-core selection. The resulting limit is at most three workers.

Actual startup still must positively confirm the cook command contains the
argument, the logged logical core count is <=4, and logged local worker counts
are nonempty and <=3. The supervisor checks worker-count logs and live worker
PID counts every 10 seconds, and cancels its own wrapper if >3. Absence of an
actual readback is a failed final gate, not evidence that the option worked.
Other cook task parallelism also sees four cores, so this may cost time.
The historical #2534 cook used 13 workers and took 292.46 seconds; neither value
is reused as a guarantee for this new source/CPU configuration.

## Proposed commands and exact budgets

Working directory:
`/home/devcontainers/.local/state/lunden-codex-20261130/2544/shipping-prep`

After Root writes root-go.json with rootGo, renderedAcceptanceReviewed and
allowExactTessellationModeWorkaround all true, and binds the final input hashes:

```
python3 /home/devcontainers/wt/codex-2544-ea-linux/tools/unreal-engine/record-command.py --log /home/devcontainers/.local/state/lunden-codex-20261130/2544/shipping-prep/recorder-console.log --result /home/devcontainers/.local/state/lunden-codex-20261130/2544/shipping-prep/recorder-result.json --cwd /home/devcontainers/.local/state/lunden-codex-20261130/2544/shipping-prep -- python3 /home/devcontainers/.local/state/lunden-codex-20261130/2544/shipping-prep/supervise.py --execute-after-root-go
```

The supervisor invokes run-shipping.py --execute-after-root-go once. That
wrapper calls unchanged release.main with:

```
--engine-root /mnt/d/UnrealEngine/5.8.4 --output /mnt/d/LundenBuilds/linux-0.3.5-2544 --version 0.3.5 --content 25 --timeout 1170
```

The source-bound stock UAT command is written with both stock and actual argv
before launch. Native UAT has 1170 seconds, the outer supervisor a fixed
1200-second wall budget followed by at most 30 seconds finite cleanup, including
its last two seconds reserved for KILL/reap polling. The reused run-linux
supervision gives owned descendants two bounded ten-second shutdown windows.
The unchanged private X server has bounded 5-second TERM and 5-second KILL waits.
These are separate nested bounds, not a promise that all copying/hashing/receipt
filesystem work completes within 1200 seconds. No automatic extension or retry.
At 600 seconds the supervisor records log progress/resources for Root review;
that read-only review does not restart or extend the job.

## Preconditions and ownership

Preflight guard/resources functions are copied byte-identically from the
reviewed rendered-3 wrapper; memory_health.py and private-display.py are reused
byte-identically. They require clean exact source, all 259 authored package
bytes/exact read-only modes/link count one, and all 5334 current Generated/Import
files with exact file set and hashes. The 18-step current canonical result must
have passed. These checks happen again after the cook; no cache freshness is
inferred from a04 or an earlier release.

Fresh WSL samples at least 10 seconds apart require >=18 GiB available, stable
historical swap <=1 MiB, unchanged swap-out/stall totals and zero PSI averages.
The second actual sample is held fixed as the during-run baseline. Windows
requires >=10 GiB free; actual Linux/Windows native processes and every PC slot
must be absent before launch. The unchanged release.main acquires its actual
machine-wide Zen guard before its one PC slot. A narrow slot decorator verifies
that own guard, records its identity and refuses any other occupied slot.
There is no second acquisition or separate substitute Zen mechanism.

The cook runs on a private authenticated Xvfb so it never connects to the user's
visible desktop. No screenshots or display input are requested. Neither private
Xvfb nor corelimit changes the archived stock runtime's render profile.

The existing supervisor/memory/record-command models preserve actual raw
waitid/waitpid, wrapper/intended/caller status separately. The supervisor signals
only its retained unreaped wrapper child, never a global process/group. Native
cleanup remains the unchanged run-linux invocation/subreaper ownership. No
ptrace, tracefs, perf, global daemon changes or process-name kills are introduced.
Unknown cleanup stays red; retained actual Zen/slot state requires Root review,
never automatic stale-lock deletion. Independent final own-PID/path cleanup and
vendor/source/world guards remain mandatory after the process exits.

## Exact Tessellation copy-permission workaround

The old cook-postflight and mode receipt prove only the past run: vendor/stage/
archive bytes all SHA edc4f3b628a139c5e185bbaeca661c95c1f427368d3b92892c5cff36c56dd941;
vendor began and ended mode 555. Old requested temporary 755 appeared as 777 on
DrvFS. Its raw log records actual SafeCopyFile failures before that intervention.
This preparation has not changed any vendor mode or byte.

The new plan requires explicit Root permission for the same exact mode-only
workaround. Immediately before UAT, only after actual Zen and PC-slot acquisition,
verify that exact vendor path/inode/hash and mode 555, then request mode 755.
Record the actual mode and require unchanged bytes. In finally restore exact
original mode 555, with identity/hash/readback checks. Restore failure sets the
real Zen cleanup state false so the guard remains for manual review. No vendor
byte write, engine code change, staging dummy, copied file replacement, second
cook or orchestrator retry is present. Stock UAT's own internal copy behavior
remains unchanged; any failure/raw internal retries are preserved, not repaired
by this wrapper. Actual vendor, stage and archive SHA checks are mandatory.

## Acceptance and preparation limits

After this one job, require stock UAT exit 0, no normal release log errors,
source-bound build-info/runtime hashes, correct 0.3.5/content25 metadata, positive
<=3 worker/core readbacks, unchanged protected source/world packages, vendor
bytes/mode restored, all own native/Zen/slot/auth cleanup confirmed, and separate
raw caller/wrapper statuses. Failed/timeout/cancelled outcomes are preserved.
No package install, shader prewarm, rendered/UI repetition or protocol test
suite is part of this preparation. Only private Python AST parsing, unchanged
function/helper byte comparisons and archive/member SHA checks were performed.
The actual Shipping cook, archive and installed-update proof remain unexecuted.
