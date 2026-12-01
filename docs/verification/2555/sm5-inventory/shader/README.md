# Shader-source inventory for #2555

This is read-only diagnosis, not a fix or Windows shader acceptance. The reported
Windows #2554 cook is source `fdaa81cccc347e4ceff4ba555ba6712db97c6792` and
reports FXC X4600: 5688 indexable literals against 4096 for
`M_LundenNeutralTonemap`, followed by DefaultMaterial fallback. That original
remote cook log and its preprocessed shader were not audited or recompiled here.
The issue's warning remains the source of those compiler numbers.

## Material path

At the pinned project source, `neutral_tonemap.py` builds Neutral + sRGB and then
calls `patio_glass_material.compose` when patioGlass data is present (lines
108–115). `compose` passes the result
of `patio_glass_geometry.shader` into the final custom expression. Thus the
failing material's name does not isolate its small Neutral curve as the cause.
The appended display-space glass compositor contains substantial source AO data.

`patio_glass_geometry.array` emits static constant vector arrays. `wall_code`
emits Walls, Bounds, Origins, SlopeU, SlopeV and DistanceA/B/C per wall group;
loops dynamically index them. `contacts_code` emits five more indexed arrays.
This is a concrete source-level candidate for the reported literal pressure,
not proof that any particular array produces the compiler's 5688 count.

## CPU observation and its limits

`analyze.py` reads these pinned source files and the existing frozen #2544 Linux
export, measurements SHA
`5c8da1947e943a3337b47900ffe78ea04877b11c87b51c5f033444ef4b4d4871`.
It generates HLSL in memory and records hashes/counts in `result.json`; it does
not write material assets or launch Unreal/compiler/build/cook. The five shader
source files are unchanged between that export's EA source and fdaa81cc.

The result has **21 static arrays, 6948 vector rows, 20880 scalar components**;
the generated 371431-byte HLSL has SHA
`5430e54b5f0d4dde5cf9d967142810022a8a09089f7525a3ac90dfdbc96ce5e9`.
The two wall groups contain 514 and 582 triangles and 41 and 40 planes;
42 contact rows populate each contact array. These source-level counts are
**not FXC register/literal counts**, and cannot be subtracted from 5688 to prove
that a proposed packing scheme fits. Optimizer liveness, deduplication and the
other generated material code were not measured. The frozen Linux export is
also not a byte-bound copy of the remote Windows cook's export or saved material.
No Linux Vulkan success establishes Windows PCD3D_SM5/FXC success.

To reproduce, supply the pinned checkout and that exact existing export:

```sh
python3 analyze.py --source-root /path/to/fdaa81cc-checkout \
  --measurements /path/to/frozen-2544/measurements.json --output result.json
```

## Smallest discriminating next step

A compatible Windows owner should first retain/read the actual failing cook
warning and, if already available, its preprocessed shader/compiler output,
binding the saved material, exported inputs and renderer to the same revision.
This separates the generated AO-table candidate from other inlined material
code before choosing an implementation. No repeated identical native capture
is needed merely to establish this source relationship.

Preserving the configured fallback is the default compatibility direction. A
possible full-fidelity design is storing AO coefficients in lossless sampled
resources instead of indexable literal arrays, but that requires asset/settings,
coordinate/precision and numerical parity review. Splitting passes or packing
arrays likewise needs actual FXC compilation; no such design is accepted by
these counts. A deliberately simpler SM5 compositor/curve would be a documented
visual tradeoff, not an automatic consequence of the SM6 default. Removing the
D3D11 target or raising the minimum to SM6 is a product change, not a diagnosis.

Any implementation still needs a successful Windows SM5 cook, an isolated real
Shipping D3D11/SM5 start with log-confirmed renderer/material and representative
whole saved frames, plus preservation of ordinary D3D12/SM6 and locked views.
#2554 belongs to its existing Windows release owner. This inventory reserves no
native slot, changes no product/requirements and does not close #2555. No
result image exists because no visual change or new render was made. This is
original Unreal diagnosis and has no downstream web implementation to port.
