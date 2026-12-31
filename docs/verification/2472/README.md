# CPU Automation startup wait acceptance (#2472)

The opt-in `--cpu-automation-wait SECONDS` implementation in
`9e0e3afa1a280821a3007f23e7844659c10b16c0` now has actual CPU-rendered Unreal 5.8.4
acceptance. No implementation change, new native invocation or repeated test suite
was needed: the published [#2469 native run](../2469/README.md) exercised the same
pre-Automation engine wait and preserved its effective config, raw log and results.

## Observed engine behavior

The effective per-run [LowEngine.ini](../2469/LowEngine.ini) contains only
`DefaultInteractiveFramerateWaitTime=30` in the AutomationTestSettings section.
It does not override `DefaultInteractiveFramerate` or its required duration.
The runner records `cpuAutomationWaitSeconds: 30` and passes the same INI to the
actual rendered editor.

| UTC event on 2026-11-30 | Actual native result |
| --- | --- |
| 16:40:21.184 | Wait starts with the unchanged requirement of at least 10 FPS |
| 16:40:51.245 | Engine gives up after its reported 30.00-second budget; current FPS is 6 |
| 16:40:59.797 | `Editor.Python.Lunden.test_viewport_resolution` starts |
| 16:41:57.399 | Automation test completes with `Success` |
| End of invocation | Native, runner and outer exits are all 0; 401.54 seconds total |

The timestamps span **30.061 seconds**, while the engine reports **30.00 seconds**
for its own wait budget. **The 10 FPS requirement was not met.** This setting limits
the extra wait before the test; it does not claim that low frame rate satisfies the
threshold or shorten the fixture's own assertion/deadline rules. The original issue's
600-second wait therefore no longer applies to an explicitly configured 30-second
CPU development invocation.

The ongoing PIE viewport was **705x464**. The later native screenshot redraws were
640x360 and 320x200, separately checked against their original PNG IHDR and engine
traces. Neither the reported 6 FPS nor the overall invocation duration is a 640x360
performance measurement. This is not a Windows/GPU benchmark, a door/full-apartment
verification or a claim of lower ongoing editor CPU cost.

## Source binding and honest failure results

[native-acceptance.json](native-acceptance.json) records the exact native log lines,
effective-config/raw-result hashes and current source base
`8a03a2fbabcf7f8af11903bb1af4645136a3dab2`. The current runner, native fixture and
regression-test file are byte-identical to the native-tested #2469 candidate. The
three CPU-wait config/argument-validation/result blocks are also AST-identical to
the original `9e0e3afa` implementation. The native-tested candidate's uncommitted
source hashes remain available in its original unchanged provenance record.

The already recorded **23 passing runner regressions** are reused, not rerun.
`test_cpu_automation_wait_reaches_editor_and_keeps_failed_report` launches an actual
subprocess which reads the effective INI, verifies the 30-second setting and CPU
opt-in, then emits a failed Automation report despite native exit 0. The runner must
return 1 and preserve `passed: false` with native `exitCode: 0`.
`test_external_cancellation_records_failure_and_releases_slot` verifies actual TERM
and INT results and slot cleanup. Other existing cases reject missing/failed/unrun
Automation reports and confirm the ordinary profile does not inject a wait override.

The [earlier issue comment](https://github.com/solwation/lunden-3d-apartment/issues/2472#issuecomment-7256963091)
records rejection of zero and wrong-mode CPU-wait arguments. Their validation code
is unchanged, as recorded in the AST binding. No additional invalid-flag test is
claimed here. The flag still requires rendered CPU-capable Automation tests; ordinary
GPU/Windows settings and the tests' functional/image assertions retain their values.

The small transient native fixture is relevant because this wait executes before
Automation dispatch and is independent of the later door assertions. Its test had
zero errors/warnings. Its startup AssetRegistry scan nevertheless logged **258**
errors for unused, unhydrated project LFS pointers; the preserved raw log and #2469
README disclose that limitation. This is not a clean full-project asset acceptance.

Raw evidence remains under [#2469](../2469/README.md), including its
[editor log](../2469/editor.log), [runner result](../2469/native-runner.json),
[outer result](../2469/native-outer.json), [Automation report](../2469/automation-index.json),
[regression log](../2469/runner-unit-final.log) and
[original candidate provenance](../2469/candidate-provenance.json). The original
[640x360 image](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2469/native-640x360.png) and
[320x200 image](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2469/native-320x200.png) are reused without copying or resampling.
They were already published and embedded on #2469. This acceptance concerns a
development time budget, not a new visual player result.

Only this README and its machine-readable receipt are added for #2472. No new code,
engine/asset/material changes, Shipping cook, player changelog, downstream port or
native job is needed. Root owns integration, publication and issue closure.

## Publication

Root independently matched the three input hashes, all raw receipt hashes, exact
native log lines and local links. The evidence was pushed in
`65d7aee2659d606fcd5075df040309ae8e723015` before
[completion comment 7285373599](https://github.com/solwation/lunden-3d-apartment/issues/2472#issuecomment-7285373599),
which embeds the already published, HTTPS/SHA-verified original #2469 images.
This documentation-only acceptance adds no new visual player result.
