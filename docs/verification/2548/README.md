# #2548: PatioGlass bootstrap and collection identity — source candidate

**Full acceptance remains open.** This checkpoint contains a source correction and three CPU contracts, not rebuilt authored assets, native GUID acceptance or new images. Root integrates/publishes. No editor, asset mutation, chmod, private GUID setter, weakened graph check, native retry or extra capture occurred.

## Observed failure and limits

The independent [canonical-3 read review](canonical-3-read-review.md), [pinned metadata/file evidence](evidence.json) and [read-only analysis script](read_evidence.py) preserve the source/log diagnosis under #2544. Source8e5e1bf0 was green in CI, its sky metadata matched actual Import, and all258 authored bytes stayed exact. The versioned tonemap nevertheless depended on six missing Generated/PatioGlass packages. The first creation happened inside the full Lighting rebuild branch; saving MPC_LundenWeather then failed correctly on read-only originals. Raw native/outer proofs belong to #2544; this independent review does not modify them or claim a native measurement of the individual false predicate.

UE5.8.4 creates a new GUID for every new collection-parameter struct. A generated missing MPC recreated with the same names/defaults cannot be assumed to match parameter GUIDs serialized in the versioned tonemap. Correct sky SpecHash is weaker than the native graph/asset completeness condition. It is not evidence that the full asset group can be reused on a fresh machine.

## Source correction

- GUID-bearing collection becomes `/Game/Lunden/Lighting/MPC_LundenPatioGlass`, versioned with the authored tonemap. The existing builder preserves parameter structs/IDs by name on subsequent builds. The runtime pose builder already follows the shared collection path. Old Generated/MPC_PatioGlass is neither used as an acceptance cache nor deleted by this change.
- The five source atlas/AO textures remain Generated. `prepare_textures` imports/checks source bytes, stamps and texture settings separately. Import and standalone Lighting build prepare them before their first authored-dependency load; `--check` refuses a missing/stale input without importing/saving it. Composition reuses the same helper and source conversion, with no shader/lighting/formula change.
- Native tonemap matching retains shader equality, unresolved-GUID and complete texture checks, and additionally requires the exact new collection path and all expected parameters plus the actual weather collection. A valid-looking old Generated path is rejected.
- `LUNDEN_LIGHTING_REUSE` records the already-computed have/complete/precip/cloud/window/patio/level predicates and force/check flags. This read-only line supports the next required native verification; no false predicate was retroactively added to canonical3.

The builder's existing source-byte signature changes, intentionally requiring rebuilt serialized Lighting assets. This source slice cannot by itself pass the old sky signature gate or complete the release.

## Three meaningful CPU checks

[Raw result](cpu-contracts-attempt-1.log): **3/3 pass,0.055s**. `python3 tools/unreal-engine/tests/patio-bootstrap.py` executes actual source functions with narrow boundary stand-ins:

1. Both real entrypoint prefixes prepare textures before authored-dependency work, including read-only modes.
2. A cold/stale texture check rejects without any import/path/save API; a current source stamp/settings entry is reused without mutation.
3. Graph matching accepts the versioned collection and rejects the old Generated collection, unresolved parameter GUID or missing texture.

These checks do not instantiate native UObjects, prove serialized GUID compatibility or inspect images. The final addition of the diagnostic log occurs after the tested entrypoint boundary; it changes no tested control flow. No broad suite or previously passed image test was repeated.

## Required Windows Lighting handoff — not executed

Before building, Root must name the Windows Lighting owner, coordinate the one-editor slot and record Git LFS ownership for the exact authored group. Read-only LFS inspection at preparation time found only three unrelated Tile-material locks; an empty Lighting lock list is **not** ownership authorization. The Linux release's protected originals stay untouched.

Freeze the reviewed source plus exact export (the previous release world/export was8e5e1bf0; a new source/asset candidate must explicitly identify both). Take the normal Lighting/LFS locks and build through the dedicated Windows Unreal checkout/Windows Git workflow. The new authored asset is:

`unreal/Lunden/Content/Lunden/Lighting/MPC_LundenPatioGlass.uasset`

The normal build can write the existing group and requires its locks: BP_LundenSky, BP_LundenLamp, MPC_LundenWeather, M_LundenPrecipitation, M_LundenClouds, M_LundenNeutralTonemap, M_LundenWindowDaylight and T_LundenHemisphere. Inventory the actual outputs; keep unchanged files unchanged and commit new/changed authored bytes with Windows Git/LFS. Rebuild of the local Generated Lighting level/runtime patio controller is part of the ordinary canonical order, not a versioned cache substitute.

Follow [fresh-process Lighting verification](../../development/unreal.md#automatic-export-and-import-2305) (#2492): let the builder exit, then start a separate saved-package `build_lighting.py --check` process; run relevant existing Lighting Automation in a separately agreed process. Package reload in the builder process is not acceptance. Record actual have/complete/window/patio/unresolved-read predicates and authored/Generated inventories. These native starts require separate Root coordination; none is granted by this document.

After the source+authored fix is integrated, use the already necessary Linuxrelease canonical invocation with its approved unchanged budget and authored SHA/mode/file-set guards. Its initial Generated inventory must honestly identify whether PatioGlass is absent; the failed run's newly generated MPC/texture cache cannot stand in for bootstrap acceptance. Require resolved graph/collection bindings and the ordinary authored-reuse log with no authored save. Full canonical/import/cook/render/player acceptance remains with #2544 and its fixed manifests. The already required three-pose capture supplies relevant original images; this checkpoint adds no image or editor run.

This original-only Unreal bootstrap has no web/public downstream implementation. Source changes affect a future original Unreal build; Root retains release-cadence assessment. No app release or full acceptance is claimed here.
