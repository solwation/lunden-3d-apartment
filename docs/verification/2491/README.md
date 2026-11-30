# #2491: real clock advancement in rendered PIE

The lighting test now disables Slate throttling for its PIE lifetime, verifies the
actual CVar readback and restores the editor's original value in `finally`.
It also records actual world time, wall time, pause/tick state, clock scale and
dilations before and after its existing wait. The **2.0 s wait threshold and
minimum five game minutes assertion are unchanged**. No manual `ReceiveTick`,
synthetic delta, product Blueprint or asset change is used.

One real rendered `Editor.Python.Lunden.test_lighting` invocation completed with
**Automation Success, native/runner/outer 0/0/0**, followed by checker exit 0.
The complete candidate test file SHA-256 is
`ef747121fd18a812562430423c9c90e09c8b37278ad6d6f623078ad70a3c3617` and the delivered
file has those exact bytes. Native runtime was **258.46 s**. No retry, extra native
case, build prefix or assertion weakening occurred.

This is a nonvisual original test-harness change. Rendered functional results,
source-bound logs and time measurements are its acceptance evidence; there is no
new product appearance to illustrate. No application release or public downstream
port is needed because cooked client code, gameplay and assets are unchanged.

## Measured result

| Measurement | Before | After / difference |
| --- | ---: | ---: |
| World simulation seconds | 0.4218132701 | 1.4267810732 / **1.0049678031 s** |
| World real seconds | 0.8371050265 | 3.4067837149 / **2.5696786884 s** |
| Observation wall monotonic | 16274.533773642 | 16277.099412719 / **2.565639077 s** |
| Sky clock advancement | — | **10.0496780314 game minutes** (canonical report 10.05) |
| Paused / actor tick enabled | false / true | false / true |
| Actor tick interval / TimeScale | 0 / 600 | 0 / 600 |
| Global / actor dilation | 1 / 1 | 1 / 1 |
| Slate.bAllowThrottling | original 1 → actual 0 | restored actual 1 |

The two-second loop threshold remains literal `2.0`; scheduling made the observed
wall interval longer and actual simulation time shorter. They are reported
separately. The automatic clock advance agrees with measured world simulation
time × TimeScale / 60. Actual world delta readback was about 0.4 s; no synthetic
tick was injected to compensate for CPU rendering.

The canonical functional test also passed 12 sun cases, 8 dusk cases, 4 weather
cases, 3 cloud-drift cases and 38 saved/reconstructed/event source colors.
The unchanged source checker passed **150/150 sky/cloud/dusk values and 24 sun/moon
directions**, with worst direction difference reported as 0.0000° at tolerance 1°.
[Functional result](raw/state/lighting-result.json),
[actual clock observations](raw/state/lighting-clock-observation.json),
[Automation report](raw/run/automation/index.json),
[source checker output](raw/state/check-sun.stdout.txt).

Unexposed gate probes preserve their real errors: `World.should_tick`,
`unreal.SlateThrottleManager`, and `ActorTickFunction.can_ever_tick` could not be
read. The readable tick flags, pause, actual time and CVar values above are actual
observations; no direct internal `ShouldTick`, throttle-counter or
`IsAllowingExpensiveTasks` measurement is claimed.

## Why the harness changes

The old rendered run `20261127T163725660683-3783147` had a real Automation failure:
PIE started but clock advancement remained 0.0 despite about 51 editor frames.
A separate fresh NullRHI run observed real tick advancement and passed. The
combined build-plus-test NullRHI run `20261127T185620252757-2733336` also failed with
0.0; its later fresh-process test passed. This rules out calling the evidence a
proven RHI-only product defect. Those negative and positive source-bound receipts
remain in [prior evidence](raw/state/prior-evidence/manifest.json).

Exact UE 5.8.4 CL58902052 source explains the missing harness precondition:
AutomationScheduler advances its generator on Slate post-tick, while
`EditorEngine.cpp:2092,2099,2169` separately gates PIE's actual `World.Tick` on Slate
expensive-task permission and `World.ShouldTick`. `ThrottleManager.cpp:40–45`
allows expensive tasks when there are no throttle requests, throttling is disabled,
or a disable-throttling scope exists. `Slate.bAllowThrottling=0` therefore opens
that gate regardless of unobserved request counts. The existing project
`perennial_motion.py` already uses this save/set/restore protection for offscreen
PIE. Exact installer members are pinned in the
[engine source manifest](raw/state/engine-source/source-manifest.json); Epic source
files are not redistributed here.

The old failing invocations did not measure these internal gates. The new pass
establishes successful real rendered clock behavior with the required harness
precondition; it does **not** establish which old internal counter or exact event
caused each old failure.

Setup now runs inside the latent generator's existing `try/finally`. CVar
setup/readback occurs before save isolation; `saved_slot=None` protects early
failures. A failure after isolation, including a failed PIE request, follows the
existing end-play/save cleanup before the outer CVar restore. The save helper's
documented timeout/finally behavior is unchanged. The test never restores a save
immediately just because the PIE request raised, while its world might still exist.

## Source and cache provenance

Native world source is frozen
`a04d9cdefd9ca370f8314a712ffed885f82189c4`, independently materialized in
`codex-2491-frozen`. It does not reuse an active checkout or copy old Saved data.
All **258 actual authored package hashes** (59,042,916 bytes) match the inventory
and the OIDs in the actual Git LFS pointers. Pointer equality alone is not asset
hydration proof. The exact **5,315 Generated/Import files** (792,953,428 bytes),
including the absence of unexpected additions, match before and after native.
No network hydration, import, cook, geometry or material change occurred.
[Materialization receipt](raw/state/materialization.json),
[authored inventory](raw/state/fixture-authored-before.json),
[cache inventory](raw/state/cache-complete-inventory.json),
[before/after guards](raw/state/native-outer.json).

A later read-only inspection at 18:12:26 UTC found **all 258 authored files had
mode 0644**, with owner write permission. The native guards verified bytes and the
exact file set; **no filesystem read-only gate or mode-exact acceptance was
performed**. This is a limitation of file protection, not a change to the green
clock result or the passed byte guards. No asset-save/product mutation was part
of the test, and no binary or mode has been changed for this review. The
[post-native mode inventory](raw/metadata/post-native-mode-inventory.json) is an
additive review of the locally prepared proof `d2478551`, whose exact original
receipts are in the [first published proof](https://github.com/solwation/lunden-3d-apartment/commit/5dd99fd666fed0957a51f1a735e1b10dbaa494d6),
not a historical native-time mode measurement. All original native receipts and
[the original evidence manifest](manifest.json) remain unchanged; no rerun occurred.

The approved candidate base was `4a5d05b6c5c2b748a683483812b063397b29c300`. At that
revision the canonical test, lighting builder, save helper and Lighting Git entries
matched frozen a04 exactly. Before integration, main advanced through #2388 patio changes to
`10c50391e0ae63948598bea2e90cee8e81a781ab`. The canonical lighting test and save
helper remain unchanged. The builder's `build_sky` and `build_lamp` function ASTs
match frozen a04, but the full builder/spec, neutral tonemap and actual
`BP_LundenSky` binary now differ. The delivered harness file is still byte-exact
to the green tested candidate. This proof claims **neither a fresh current-main
world nor full R1 acceptance** and does not overwrite the newer assets.
[Final integration review](integration-review.json).
[Candidate-base equality](raw/state/relevant-source-equality.json),
[integration-base review](raw/state/integration-source-review.json).

## Runtime isolation, dependencies and cleanup

One authenticated private Xvfb 1920 × 1200, RenderOffscreen Vulkan SM5,
UE 5.8.4 / llvmpipe CPU rendering, Linux low profile and at most three shader workers.
Fresh gates at 18:02:16 UTC found WSL 27.83 GiB available, zero swap use, Windows 11
Pro 21.79 GiB free, no other native processes and no occupied PC slot. The ordinary
pre-test FPS wait gave up at 4 FPS after its configured 30 s; the real test then
ran and succeeded. No FPS-pass claim is made.

Native timeout was 600 s with the existing 300 s latent limit. Display/guards,
checker (its own 30 s bound) and cleanup were additional outer work, not a total
600 s wall-time guarantee. Wrapper PID 1063655 / startTicks 1603578,
editor PID 1064797 and the exact native argv/run are preserved in
[start identity](raw/state/native-start-identity.json).

Existing Node v22.20.0 and Three 0.170.0 / revision 170 dependencies were resolved
without installation or fetching. An own node_modules symlink uses preserved
public-project dependencies. Original a04's export.html version pin and a clean
public lockfile at `b49e917a3cde44de131583530a72f2561822490c` bind the version/source;
actual package, module and Node binary hashes were checked before native, and the
checker executes that exact pinned Node binary. No fresh npm tarball integrity
verification is claimed. [Dependency preflight](raw/state/node-dependency-preflight.json).

The separate #2473 observation used a private tracefs signal-only instance filtered
to wrapper 1063655 and its own observer 1080409, from 18:03:02.231152 to
18:06:38.525219 UTC. No ptrace, editor/shader tracing or target signals were used.
Its buffer contained no signal events or recorded losses, and its own instance
was removed. It supplies no positive signal sample or 143 diagnosis. The copied
[observer receipts](raw/state/separate-2473-observer/observe-result.json) remain
separate from functional clock evidence.

Independent cleanup at 18:07:12 UTC found the own wrapper, editor and Xvfb absent,
no native Linux processes or PC slots, no auth directory, staged fixture or
isolated save backup, and clean frozen Git state.
[Cleanup receipt](raw/state/native-cleanup-verification.json).

[manifest.json](manifest.json) maps every preserved original path to its byte-exact
repository copy. No further native or broad suite was run after the successful
assigned checks. Root owns publication and issue closure; this candidate commit
uses `Refs #2491` only.

## Delivery

Root published the byte-exact harness and reviewed proof in `5dd99fd6`.
[Unreal export CI](https://github.com/solwation/lunden-3d-apartment/actions/runs/46484075340)
passed. The anonymous README returned HTTP 200 with exact bytes, and the
[completion evidence](https://github.com/solwation/lunden-3d-apartment/issues/2491#issuecomment-7287834488)
was posted before the resolving push. No before/bug screenshots belong to this
nonvisual change, so image retention removes nothing. Public transfer and an
application release do not apply to this original-only editor-test harness.
