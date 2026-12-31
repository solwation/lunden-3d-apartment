# #2470: colored pixels at the constrained scene boundary

The opt-in Linux editor profile changes only `r.AntiAliasingMethod=1` to `0`.
The committed profile is byte-identical to the private profile actually loaded at
native startup (SHA-256 `916d0f4ad7f099233dad8ef054dfa647bdac097df663e464ad7b024a5cde0536`).
This removes the observed boundary artifact on the tested CPU Vulkan device.
Geometry edges can look more jagged with anti-aliasing disabled. No material,
camera, screenshot masking, crop, resampling or retouch is used as a fix.

This is an opt-in Unreal Linux editor development profile and private editor
verification. Windows product configuration is unchanged. It changes no web or
public downstream feature and requires neither a public port nor an application
release. Historical FXAA1 acceptance notes remain historical.

## Before and after, same live camera

All images below are original PNG bytes. Full-frame visual review covered all four
v3 images, including all four scene boundaries, independently by worker and Root.

![Forced AA1 reproduces the magenta scene edge](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/b75ed3cb3e629a10d001fc70ed4494a94a9f6dfa/docs/verification/2470/before/v3-cage-AA1-forced.png)

![AA0 loaded from the candidate startup configuration](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2470/after/v3-cage-AA0-config-startup.png)

![AA0 through the published same-view native 640 by 360 helper](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2470/after/v3-cage-helper-640x360-AA0.png)

The ordinary v3 viewport remained **842 × 430** throughout; its inferred nonblack
scene rectangle was `[39,803) × [0,430)`. The helper redraws the same viewport
client/camera at 640 × 360 and does not resize the continuing editor viewport.
These rectangles come from original pixels, not internal render-target readback.

| v3 control | Original PNG SHA-256 | Known boundary artifact |
| --- | --- | --- |
| Config-startup AA0, before any console setter | `497aa1334898bc34932fd0cb716870f84b04546e1cbed937ff76f2a67db94029` | Absent |
| Force AA1 | `dc8eccd94208a34dfd3c74038b3f3f77e4d824bde6eff95e524767105c325fd9` | Reproduced |
| Restore AA0 | `497aa1334898bc34932fd0cb716870f84b04546e1cbed937ff76f2a67db94029` | Absent; byte-identical to startup |
| Published helper 640 × 360, AA0 | `734196879a12f1edb93179d04195f8aed4623b1bbaa2359c5f37df577b3d2c7f` | Absent |

Screen percentage 75 and upscale quality 3 were unchanged in v3. Startup proof
reads the actual native `-DefEngineIni` argument and file: its SHA is
`ab68ed4ca5346b3592bd4fc18c92a90211a763df3553f0dedd9bf9e5d07f26ac`, it contains the
pinned private profile and exactly one `r.AntiAliasingMethod=0` entry. Actual
AA0 was read before any console AA control. Forced AA1, restored AA0 and the
finally restore were read back; the forced AA1 image exactly matches the defective
v1/v2 baseline. See [startup/runtime receipt](raw/v3/state/probe-images/probe-result.json).

Both pixel readers measured the last/first six scene rows/columns on all four
edges. AA0 images have zero magenta deviations `min(R,B)-G > 40` and zero
`G=0, R>40, B>40` pixels on those boundaries. AA1 has 86 magenta deviations at the
bottom. Absolute green-deviation counts are **not all zero**: natural blue bicycle
pixels remain (7 on the ordinary left edge; 9 on the helper left edge).
These diagnostics supplement full-frame review; they are not a general image
quality classifier. Root's independent Pillow reader matched the worker's
four-edge counts: [independent review](raw/v3/state/root-independent-pixel-review.json).

## Preserve the failed controls

The original 1526 × 910 image is preserved in the [pinned before-image](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/7a137273801528d9d02723733664e174ab62c02a/docs/verification/2470/before/cage-closed.png), SHA
`2a39672d4d0a1f1b0ae0a3af5217f48d69ddba4bdf44d7f5483353944540c36a`, from image commit
`7a137273801528d9d02723733664e174ab62c02a` and source `19f6083016a36defd7973bca84296fed7b84bac6`.
The original first image attempt saved ten images before its internal 300 s
PythonAutomationTest limit and was not a complete accepted image run; see the
[original run receipt](../2328/linux-verification.json).
Rows 0–25 and 884–909 are black; channel anomalies occupy scene rows 879–883,
just above that letterbox. At x107, green changes from 43 at y878 to 255 at y883
while red/blue remain near 40/48. The published first/retry payloads have this same
SHA, so they are one pixel payload rather than independent temporal evidence.
[Original pixel/provenance report](raw/provenance/summary.json).

| Attempt | Result and limit |
| --- | --- |
| v1, 574.03 s | Ordinary 842 × 430 reproduces the artifact. Native 1526 × 910 looks clean, but a narrow numeric trigger missed visible magenta, so the conditional 100% control never ran. This was no fix acceptance. |
| v2, 272.2 s | Fixed-camera 75 → 100 → 75, Q1 and helper controls. 100% moves the artifact to the right edge (4 magenta pixels); Q1 retains 18 bottom magenta pixels; helper640 retains 74 bottom and 35 right. None is a fix. |
| v3, 266.03 s | Real candidate-config startup AA0 → forced AA1 → restored AA0, then helper640 AA0. At most four originals; no startup console override, no pixel-trigger gate. The profile candidate passes this bounded behavioral proof. |

All three invocations finished native/runner/outer **0/0/0**. Every raw manifest,
log, fixture, control readback and PNG is preserved, including unsuccessful
controls. Prior v1 22-file and v2 34-file receipts were rechecked unchanged before
and after v3. Their preparation plans retain their original pre-go wording.

## Source, runtime bindings and limits

Native world source is deliberately frozen at
`a04d9cdefd9ca370f8314a712ffed885f82189c4`, using the preserved #2534 Generated/Import
cache. This is **not a current-main world freshness or full R1 acceptance claim**.
The implementation is based on main `f9bdc44284ecafa8d4aef960a416685766a1b8b9`, whose
original Linux profile bytes match the tested AA1 baseline. The original 19f world
has older garage materials; no original-material identity is claimed.

All 258 authored LFS packages (59,042,916 bytes) were materialized byte-exact from
local objects. The exact 5,315-file Generated/Import set (792,953,428 bytes) was
verified against the frozen inventory before and after every invocation, including
unexpected additions. All 327 manifest source hashes and 86 builder inputs match
the frozen source; derived output stamps and all 29 lighting references match.
135 Generated files lack individual stamps and are bound by the full preserved
snapshot and prior canonical #2534 evidence, not a fresh rebuild assertion.
[Source verification](raw/provenance/frozen-source-verification.json),
[materialization](raw/provenance/fixture-materialization.json).

The actual PIE cage part is resolved by tag `mesh_l0_xm1018_z320_ym195`, with its
real attach parent required to match the selected closed-door interaction hinge.
Its loaded mesh, material interface and base material are nonempty and SHA-bound
to the inventory. The mesh hash is
`ef4218e9a89c579166bcd64ee5d5298d0ffb37b73fd267b867bfdc39ff903560`, material hash
`d2f39794590aabc786d72f73c062de5a428896bde89b9d90d94d59d67947ffe4`, base material hash
`50c71c1d2ccabf551f44f2744610382438965372e2edb81b0e2df3968b2fc4cc`.
The camera is the original closed-cage eye `[-983,465,-146]` cm, aim
`[-1018,330,-193]`, FOV86, constrained aspect 16:9, with fixed sky 2026-11-15 14:00.
Runtime paths, controls and all slots are in the v3 runtime receipt. The v1 hinge's
empty component list was a method gap; strings alone were never runtime proof.

Engine is exact UE 5.8.4 CL58902052; device is llvmpipe LLVM20.1.2 on WSL Ubuntu24.04.
Exact installer-member hashes are in the [engine source manifest](raw/provenance/engine-source-manifest.json);
Epic source files are not redistributed here. The source review and line references
are recorded in the [v3 preparation plan](raw/v3/state/plan.md). FXAA is selected by
AA method 1; `r.FXAA.Quality=0` selects a quality implementation, not AA-off.
The checked source default is RGB luma, not green-as-luma. HighRes has a dummy
viewport/format path that can differ from live capture; the checked path does not
inherently force screen percentage 100. No actual internal resolution fraction,
compiled shader defines, sample coordinate or RHI target format was measured.
Thus the reversal proves an AA-method-dependent behavioral result on this device,
not a particular shader clamp, luma, uninitialized-memory or driver root cause.

The raw log preserves the warning that `r.PostProcessAAQuality` is missing.
A float getter returning zero is not proof of existence/support; optional numeric
metadata explicitly records that limitation and string getter exceptions remain
visible. No AA-quality-zero support claim is made.

## Isolation and verification scope

Each run used a private authenticated Xvfb1920 × 1200 and RenderOffscreen, with fresh
Windows/Linux process, memory and PC-slot gates. No user desktop, global input,
parallel native process, material edit, cook or import was used. V3 hard/latent
limits were 600/480 s; it finished within 266.03 s. All owned editor, wrapper,
Xvfb, staged fixture, authority and slot resources are absent; frozen git remains
clean. [Cleanup receipt](raw/v3/state/native-cleanup-verification.json).

Separate #2473 observation instrumented only wrappers/supervisors, never editor or
shader processes. V1/v2 ptrace observation could affect wrapper timing; v2's
observer method failed independently. V3 used no ptrace: a private signal-only
tracefs instance observed wrapper493067 and its own supervisor579656 for
17:36:39.884584–17:36:46.703447 UTC. No events or losses were recorded, all observer
exits were zero and its instance was removed. This is no positive signal sample or
143 diagnosis; #2473 owns those independent receipts.

Verification is the native startup/reversal/helper proof plus byte equality of the
installed candidate profile and final profile, evidence hashes, links and diff
review. Existing 23 runner tests cover unchanged runner behavior; no routine repeat,
new mirroring test, second acceptance boot or broader suite is needed here.

[manifest.json](manifest.json) maps the original absolute receipt paths to the
byte-preserved repository copies, including all v1/v2/v3 manifests. Before-images
were published in image commit `b75ed3cb3e629a10d001fc70ed4494a94a9f6dfa` and embedded in
[the completion comment](https://github.com/solwation/lunden-3d-apartment/issues/2470#issuecomment-7286811512)
after anonymous HTTP200/SHA/byte verification. The resolving commit removes those
bug/control images from main under the lifecycle policy; pinned history retains
their original bytes. [Retention receipt](image-retention.json) maps every removed
image to its pinned path and SHA. Raw evidence and original manifests stay unchanged.
