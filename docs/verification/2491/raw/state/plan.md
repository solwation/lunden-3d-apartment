# #2491: source diagnosis and one bounded rendered functional proof

Prepared only. **No native go or launch. Own fixture materialization and cheap preflight completed after Root approval.**
Worker windows_acceptance; Root integration/publication owner. Claim comment 7286863802.
Candidate checkout is detached 4a5d05b6c5c2b748a683483812b063397b29c300.
Native parent chain 2491→2242→none, complete issue/comments read. Priority low applies.

## Facts and remaining hypothesis

- Original rendered run 20261127T163725660683-3783147 genuinely failed: PIE started 16:44:34.594 / frame 758, clock at 16:44:37.246 / frame 809 had advanced 0.0 game minutes; AutomationFail/native255. Approximately 51 editor frames were not proof of simulation ticks.
- Separate fresh NullRHI run passed with world delta 2.012597 s / 20.125966 game minutes during 2.004579 s walltime, paused false, tick enabled, interval 0, dilations 1. Another combined build+test NullRHI invocation 20261127T185620252757-2733336 failed 0.0 with unchanged clock assertions; later fresh invocation191602242125-3186787 passed 20.08. Therefore this is not established as an RHI-only product defect.
- Exact UE 5.8.4 CL 58902052 installer source: AutomationScheduler registersSlate post-tick and next()'s generators there (unreal_pythonautomationtest.py). EditorEngine.cpp:2092 gates PIE processing on IsAllowingExpensiveTasks;2099 also checksWorld.ShouldTick;2169 performsWorld.Tick.
- ThrottleManager.cpp:40–45 implements expensive-task permission as `(ThrottleCount==0) || !GSlateAllowThrottling || DisableThrottleCount>0`. Slate.bAllowThrottling defaults 1. Setting 0 opens this gate independently of unknown request counts. This is a concrete mechanism, not an observation of old internal gate values.
- Current perennial_motion.py already saves/sets 0/restores this same CVar around offscreen PIE. test_lighting.py lacks that protection. Its Blueprint clock builder integrates actual TickDeltaSeconds×TimeScale; no source change is indicated by the passing fresh-process tests.
- Exact-source member SHA/CRC receipts are in engine-source/source-manifest.json. No patched engine, C++ probe, debugger or manualReceiveTick is proposed.

## Minimal candidate and setup-failure correction

Only tools/unreal-engine/tests/test_lighting.py changes. candidate.diff contains the complete reviewable 67-line diff. It adds scoped Slate save/set 0/readback/restore and additive before/after real-world clock observations. Original `while monotonic()-t0<2.0`, `TimeScale=600` and `if advanced<5` remain unchanged; all remaining lighting assertions/cases remain unchanged.

After Root identified the new setup failure path, all CVar setup, save isolation and request_begin_play now run inside the EXISTING latent generator's try/finally. Setup/readback occurs BEFORE isolate. saved_slot startsNone; if isolate/request fails, finally requestsEndPlay, waits via existing restore_after_play before restoring an actual isolated slot, then restoresCVar in outerfinally. If there was never a slot, no slot restore is attempted. This avoids a new isolated-save leak. Cleanup waits through the existing helper; its documented timeout/finally semantics remain unchanged, not a stronger new safety guarantee.

Readbacks/logs include previous/setup/restored throttle value. Observer persists worldtime/unpaused/realtime/delta, wallmonotonic, pause, actor tickenabled/interval, TimeScale, global/customdilation andHour before/after the original wait. Optional reflected `World.should_tick` and Slate manager queries preserve actual exceptions; absent getters are NOT observed gate values. Optional primarytick reflection errors likewise remain. No internal throttlecount or syntheticDelta claim.

## Three checks, one native invocation

1. Cheap preflight: diff/compile, unchanged original wait/assertions, candidateSHA and source hashes. Verify actual identical authored 258-package and Generated+Import 5315-file sets/hashes before/after, including unexpected additions. Fresh ownership, Windows/Linux native process/exe/PID, PCslot and memory gates immediately before launch. No native yet; compile/diffchecks pass.
2. One warm rendered canonical Editor.Python.Lunden.test_lighting with candidate source staged byte-exact as Content/Python/test_lighting.py. No synthetic baseline fail, no buildprefix, extra native case, retry or suite. Require genuine AutomationSuccess, native/runner/outer 0, actual worldtime advance, required before/after getters, unchanged>=5min assertion and actual CVar restore readback. Preserve all raw outputs even on failure. No screenshots required: the change is test harness synchronization, not a visual product result.
3. Existing check-sun.mjs on that actual Saved/lighting-result.json. Use byte-bound frozen checker/source (identical to currentmain relevant inputs) and readonly existing node dependencies; no install. Preserve stdout/stderr/exit. No new test mirroring the implementation.

## Source, storage, isolation and bounded cost

Materialized own native checkout `/home/devcontainers/wt/codex-2491-frozen`, frozen a04d9cdefd9ca370f8314a712ffed885f82189c4; Root has retained existing 2470-frozen only as copy source. No mutation of that old fixture. Materialized one independent copy from local exact authoredLFS objects and the preserved 2534cache: approximately 843 MiB, 258 authored / 5,315 cache files. No networkhydration, import, cook, shadercoldstart or geometry/material edit intended. Use the existing warm /mnt/d/LundenLinux/release-2527-20261130 DDC/Zen under the PCslot. New outputrun has separate PID/time identity.

Relevant canonical test SHA 09fbe5c8d5ea1805b3f471d0011de832bf818be1a95b01d4e134757930fb1185, builder, savehelper and all 10 Lighting git entries are byteidentical betweena04 andcurrentmain; relevant-source-equality.json records the comparison. Checker/daycycle/moon/config/cloudshadow/coordinate sources also match and are pinned in candidate. The full Generated world cache remains frozen a04, NOT fresh current main. The proof is scoped to the real unchanged lighting functional contract plus this harness fix; no full R1/world freshness claim.

Private authenticated Xvfb 1920×1200 + RenderOffscreen, one editor, at most 3 shader workers (`--shader-reserved-threads13` on 16 logical cores). No userdesktop/windowfocus/globalinput. WSL >=18 GiB available, swap used 0, Windows >=10 GiB free; reject any native/process/PCslot collision. One warm run expected 3–6 min, native hard 600 s; keep existing internal latent 300 s (no extension). Copies/hashes should cost under 1 min; check-sun under 30 s. No new start on failure. Gate, candidate, wrapper/nativeIDs/startTicks, native/rawfunctional receipts and cleanup outcomes retained.

Planned invocation after separate Rootgo:

```
python3 /home/devcontainers/.local/state/lunden-codex-20261130/2491/run-clock-probe.py --execute-after-root-go
```

The wrapper reads native-candidate.json and validates all file hashes before it can launch. It selects exact engine `/mnt/d/UnrealEngine/5.8.4`, staged candidate test, AA0linux-low profile and warmdata. Root must review the wrapper/observerdiff and authorize materialization/native. No game product/client changes, apprelease or public downstreamport are needed for this original testharness scope.

## Materialization and dependency preflight completed

materialization.json records all 258 actual authored hashes matching both the preserved inventory AND the stored Git LFS pointer OIDs. Relevant-source-equality.json alone proves pointer/source equality, not asset hydration; the actual-byte receipt is separate. Exact 5,315 cache file sets and hashes pass, Saved was not copied, and the own frozen git tree is clean. Initial copied-file stat metadata was refreshed in the private index without changing its tree, as recorded in materialization-index-refresh.json.

node-dependency-preflight.json records Node v22.20.0 and Three0.170.0 (revision170), matching original a04 export.html version pin. The own node_modules symlink targets preserved /home/devcontainers/kvarteret-lunden/node_modules. That dependency source has a clean package-lock blob on public revision b49e917a3cde44de131583530a72f2561822490c; original repo itself has no tracked package lock. All checker static imports resolved successfully without install/network. Actual package/module/Node binary SHA are pinned in the wrapper candidate and rechecked before native. This is not a fresh npm tarball-integrity verification claim.

600 seconds bounds the native editor process only. Display startup, guards, checker (separate30-second limit), capture of receipts and normal cleanup are additional outer work, explicitly not a total600-second wall-time guarantee. No native start has occurred.
