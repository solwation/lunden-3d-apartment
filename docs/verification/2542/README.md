# #2542: capture-light role guard candidate

This candidate corrects the capture tool's obsolete two-directional-component assumption. It does not change product lighting, assets, materials or geometry. **Actual Unreal guard acceptance remains pending**; no native process was started for this checkpoint. Worker: `windows_acceptance`; integration/publication: Root, orchestra `olw-win10-codex-20261130`.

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

## Proposed single grouped native acceptance, not yet authorized

Reuse the next independently necessary #2478 process after Root reviews its combined plan. Pin this candidate's actual capture helper/test hashes and the chosen world/cache manifest. If the existing a04 cache is used, label it **frozen historical world**, never fresh current-main canonical import. Keep authored byte/file-set/mode guards and the exact Generated/Import file set/hashes. Root's #2528 PC-wide Zen guard must protect the same invocation. Fresh memory/process/PC-slot gates, three shader workers and private authenticated Xvfb/RenderOffscreen remain required.

1. In the already-loaded L_Lunden, record pre-use and actual day/evening role/property counts with exact component paths. Restore the planned #2478 day settings before any A/B image. No synthetic tick, arbitrary intensity override or product save is needed.
2. In that same unsaved editor world, create an owned positive-intensity foreign directional and sky light with matching presentation labels, one at a time, and require rejection; destroy only those owned actors in `finally`. The existing CPU cases cover duplicate components and every unsafe atmosphere flag. If native duplicate-component validation is added, its exact API and cleanup must be reviewed first.
3. After #2478's last image/inventory, load Pilot_L1007 once, run its existing day/evening path and record exact one-Sun/one-Sky bindings. Discard the unsaved map. Existing loaded-vegetation negative acceptance may run at this final stage if it is included explicitly; never unload vegetation before #2478 images.

Estimated extra cost after the map is already loaded: seconds for in-memory role/readback/foreign-owner checks, plus approximately 20–60 s for a single Pilot load/setup, depending on warm asset/shader state. The prior process spent 266 s reaching Python and 16.55 s loading the composed map, so avoiding another editor start dominates this estimate. It is an estimate, not a promised deadline: Root should pin one finite combined timeout and all cleanup behavior before go. No second editor, extra image suite or standalone acceptance boot is proposed. The existing canonical `check_capture_light.py` is an alternative complete two-map check, but running it as a separate process would repeat startup cost unnecessarily.

This original-only Unreal capture-tool correction needs neither a public-app transfer nor a client release. No current-main world freshness, rendered-lighting parity, performance gain, native success or closure is claimed by these CPU receipts.
