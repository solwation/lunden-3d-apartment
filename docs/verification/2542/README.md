# #2542: capture-light role guard candidate

This correction fixes the capture tool's obsolete two-directional-component assumption. It does not change product lighting, assets, materials or geometry. **The actual Unreal map prefix passed; the planned Pilot acceptance remains pending.** Worker: `windows_acceptance`; integration/publication: Root, orchestra `olw-win10-codex-20261130`.

## Cause and correction

The [preserved #2478 failure](../2478/native-attempt-1/images/comparison-result.json) used helper source `4a5d05b6c5c2b748a683483812b063397b29c300` and historical world `a04d9cdefd9ca370f8314a712ffed885f82189c4`. It recorded three visible, positive-intensity directional components (`Sun`, `Moon`, `SunAtmosphere`), one sky light and no foreign component owners. That call occurred **before** `MapLight.use(day)`. The unchanged `UpdateSky` source assigns Sun and SunAtmosphere the same positive solar intensity; that source observation is not another post-use native reproduction.

`build_lighting.py` introduced SunAtmosphere in `d60dc374d` (#2398). Its role has zero diffuse/specular/indirect/volumetric contribution, no translucent/GI/reflection lighting, no shadow flags and no lighting channels. The new guard reads the actual properties using the same contract as canonical `test_lighting.sun_roles`. The CPU test independently reads [published real-component values](../2398/linux-split/canonical-lighting-result.json) and checks the canonical function's property dictionary, rather than using the guard's constants as its only fixture.

The guard binds exact owner/component UObjects for Sun, Moon, SunAtmosphere and SkyLight. Component names identify roles **on the selected authored sky only**; actor presentation labels do not authorize emitters. It rejects foreign owners, extra or duplicated components on the selected sky, renamed/missing roles, unexpected component owners and any unsafe atmosphere-only property/channel. It preserves the existing visible-and-positive-intensity rule for inactive foreign components. Pilot_L1007 retains exactly its Sun owner/component and Sky owner/component, with no atmosphere exception.

The `directional` field remains the honest total, including SunAtmosphere. `surfaceDirectional` and `atmosphereDirectional` separately identify the bound roles; `roles` records actual UObject paths and `atmosphereRole` records actual property readbacks. These are role-based inventory counts, not a measurement of rendered illumination. The pre-use overlap fixture returns **3 total / 2 surface / 1 atmosphere**, not a generic raised maximum. Existing day/evening `use` calls and loaded-world checks remain in place.

## Cheap checks and preserved failure

[Exact commands, source hashes and exit codes](checks.json) accompany byte-preserved stdout/stderr under `cpu/`:

| Check | Result |
| --- | --- |
| `capture-light.test.py -v` | 10 focused cases passed, 0.009 s; includes subcases for every atmosphere property/channel, same-label foreign lights, duplicates, missing roles and Pilot day/evening |
| Existing `capture-world.test.py -v` | **2/3 passed**, 0.058 s; unchanged seasonal mock failed on `TagValue != ApplySeason` |
| Python compile of the three changed Python files | exit 0 |
| `git diff --check` | exit 0 |

This is not an all-green suite claim. The existing seasonal test still models the old `ApplySeason` call, while unchanged `capture_world.py` from `d9c2f67b2` calls `TagValue`/`InSeason`/`DuringHours`. Both files are byte-identical to base `43f0438e06a47af91bc6cf7d548c1d74aa467d5c`; the failure occurs before this light guard. It is independently recorded as [#2545](https://github.com/solwation/lunden-3d-apartment/issues/2545), with no claim or side fix here. No repeat run was used to hide that failure.

## Initial grouped native plan

This was the proposed plan before Root approved #2478 attempt 2. The actual result below supersedes its pending-start status; its unexecuted Pilot phase is not accepted retrospectively.

Reuse the next independently necessary #2478 process after Root reviews its combined plan. Pin this candidate's actual capture helper/test hashes and the chosen world/cache manifest. If the existing a04 cache is used, label it **frozen historical world**, never fresh current-main canonical import. Keep authored byte/file-set/mode guards and the exact Generated/Import file set/hashes. Root's #2528 PC-wide Zen guard must protect the same invocation. Fresh memory/process/PC-slot gates, three shader workers and private authenticated Xvfb/RenderOffscreen remain required.

1. In the already-loaded L_Lunden, record pre-use and actual day/evening role/property counts with exact component paths. Restore the planned #2478 day settings before any A/B image. No synthetic tick, arbitrary intensity override or product save is needed.
2. In that same unsaved editor world, create an owned positive-intensity foreign directional and sky light with matching presentation labels, one at a time, and require rejection; destroy only those owned actors in `finally`. The existing CPU cases cover duplicate components and every unsafe atmosphere flag. If native duplicate-component validation is added, its exact API and cleanup must be reviewed first.
3. After #2478's last image/inventory, load Pilot_L1007 once, run its existing day/evening path and record exact one-Sun/one-Sky bindings. Discard the unsaved map. Existing loaded-vegetation negative acceptance may run at this final stage if it is included explicitly; never unload vegetation before #2478 images.

Estimated extra cost after the map is already loaded: seconds for in-memory role/readback/foreign-owner checks, plus approximately 20–60 s for a single Pilot load/setup, depending on warm asset/shader state. The prior process spent 266 s reaching Python and 16.55 s loading the composed map, so avoiding another editor start dominates this estimate. It is an estimate, not a promised deadline: Root should pin one finite combined timeout and all cleanup behavior before go. No second editor, extra image suite or standalone acceptance boot is proposed. The existing canonical `check_capture_light.py` is an alternative complete two-map check, but running it as a separate process would repeat startup cost unnecessarily.

## Actual map prefix, #2478 attempt 2

The single grouped invocation used published helper source `b20f794017bf68f7fd866572ed0cc7bb39cee275` and the same frozen historical a04 world. [Exact prepared inputs](native-prefix-attempt-2/prepared-files.json), [contract](native-prefix-attempt-2/capture-contract.json), [start identities](native-prefix-attempt-2/native-start-identities.json) and [private helper](native-prefix-attempt-2/guard_acceptance.py) bind the run. The native guard SHA-256 was `d9456ada0190443782f81cb563344cc93273da7cd925d17756eb3811eb503996`; the reviewed hook SHA-256 was `341f68f56c33853b3aa0d6ee77387e7126423049266459e060f2e943e044e352`. The runtime import receipt requires the actual capture_light, capture_pilot and capture_world files under the pinned SOURCE, not the analysis worktree.

[Original guard readbacks](native-prefix-attempt-2/guard-acceptance-2542.json) record `map-before-A` from **18:54:51.894477 to 18:54:53.275883 UTC, 2026-11-30**, lasting **1.381392 s**. This measures the Python CPU/enqueue interval, not completion of queued render-thread work or sky recaptures. No cause of the later first-image wait is established. Each expected component's owner path equals its actual UObject owner. Atmosphere-only property/channel readbacks passed unchanged in each map state.

| Actual state | Total directional | Surface role | Atmosphere role | Sky | Sun / Moon / SunAtmosphere intensity |
| --- | ---: | ---: | ---: | ---: | --- |
| Pre-use authored state | 3 | 2 | 1 | 1 | 10 / 10 / 10 |
| Normal day, 14:00 | 2 | 1 | 1 | 1 | 20 / 0 / 20 |
| Normal evening, 22:00 | 1 | 1 | 0 | 1 | 0 / 0.990947783 / 0 |
| Restored contract day, 14:00 | 2 | 1 | 1 | 1 | 20 / 0 / 20 |

Both independently spawned positive-intensity foreign lights used the exact presentation label `Lunden Sky`. The directional and sky cases were rejected with their own `extra components` error. Both exact actors were destroyed in their individual `finally` blocks (`destroyReturned=true`, `absentFromWorld=true`). The final day restore read back 2026-06-21 at 14:00, `UseClock=false`, `TimeScale=0`, and Rain/Snow/Wet/CloudOffsetX/CloudOffsetY all zero. `beforeACompleted=true` and `mapDayRestored=true` are actual passed-prefix results.

## Interrupted enclosing render; Pilot not reached

The [last native progress](native-prefix-attempt-2/progress.json) remained in the first fruit-bowl A render, with **zero PNGs and zero SetNaniteSettings calls**. The enclosing supervisor applied its declared **600 s no-completed-original-image gate**, within the reviewed 900 s wall budget; there was no extension or retry. This was not a light-guard failure or a completed #2478 comparison. No image, rendered-lighting parity, Nanite geometry acceptance or performance improvement is inferred from this run.

The raw distinctions in [exit-summary.json](native-prefix-attempt-2/exit-summary.json), [supervisor-result.json](native-prefix-attempt-2/supervisor-result.json), [runner-result.json](native-prefix-attempt-2/runner-result.json) and [recorder-result.json](native-prefix-attempt-2/recorder-result.json) are preserved:

- Supervisor requested SIGTERM only for its owned wrapper at 19:02:35.904950 UTC for the explicit no-image gate. Its raw child wait reports **normal exit 143** (`waitpid` status 36608), not a signalled wrapper exit.
- The canonical result reports exit 143, `signal=15`, `error=RunCancelled`, `timedOut=false`, `passed=false`, and 607.42 s. The outer receipt reports exit 143 and `signal=null`.
- Supervisor and recorder finished with normal exit **1**; the recorder's raw child wait has status 256. Recorded elapsed time was 613.496791 s including cleanup. These layered codes are not normalized into a single outcome.

The map prefix's JSON intentionally remains **`completed=false`, `afterBCompleted=false`**. B images, post-B geometry inventory and the Pilot hook were never reached. CPU Pilot checks and historical #2306 receipts do not substitute for this missing actual candidate check. The vegetation negative was explicitly omitted, not passed. The cancelled Python fixture did not produce its planned final comparison receipt; no successful map-discard finally is claimed. [Outer cleanup/guards](native-prefix-attempt-2/native-outer.json) nevertheless confirm the private display/auth removal, slot release, Zen-lock release and unchanged 258 read-only authored files plus all 5,315 cache files/prepared inputs. The supervisor records no outstanding unreaped child and cleanup confirmed.

[The native-prefix raw manifest](native-prefix-attempt-2/raw-manifest.json) binds byte-exact copies of the helper, contract, inputs, runtime readbacks, raw console, progress and terminal receipts. No original receipt was edited to mark the unexecuted tail green. The initial CPU receipts above also remain unchanged.

## Remaining Pilot check, no extra editor proposed

After Root reviews the next already necessary release **editor/commandlet verification stage**, append one Pilot load **after** its required map/image/geometry checks and after any PIE world has ended. Import the same published, hash-pinned capture_light/capture_pilot helpers; load `/Game/Lunden/Maps/Pilot_L1007`, call real `light_for`, and for normal day/evening call `use` and `count_lights`. Record actual owner/component paths, visibility/intensity and counts **1 total / 1 surface / 0 atmosphere / 1 sky**. Discard the unsaved map in that fixture's `finally`. No image, gameplay tick or product save is needed. A new process must report its own Pilot-only result; it must not fabricate `beforeACompleted` to reuse this attempt's after-B gate.

Budget the estimated 20–60 s Pilot setup within that existing run's reviewed finite deadline. If no suitable necessary editor stage exists, leave this acceptance open; a packaged Shipping client or a cook alone cannot execute this editor-world helper. No extra editor, retry, extension or new native work is authorized here.

This original-only Unreal capture-tool correction needs neither a public-app transfer nor a client release. No current-main world freshness, complete native acceptance or closure is claimed.
