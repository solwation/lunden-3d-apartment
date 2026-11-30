# #2478: positive release capture boundaries

Read-only follow-up to the published `733bac62` first-capture diagnosis. Root owns
integration/publication. No native run, capture, image read/generation, build,
product change, process instrumentation, or test suite was performed. This does
not complete #2478's optimization or its matched saved-fallback/rebuild proof.

The new data is the already executed #2544 rendered-3 invocation, source
`ea071ffcc6458f2d77b6500f7547918eb6075144`, world-manifest SHA
`e513a39d182c741fbbeed6a1ad8ceff1935dba1eecf05561e9261e232511350c`.
Its 14 observer events have SHA
`17b7ad9291c46bef01434cc9c1d8327ee92db401ad5a005dcb49235ae731a0b2`.
The actual helper is `screenshot_level.py` SHA
`c6bff945132b71cdc85031ffe7f5efc8ab7afe538ed700a6109735ed5fda5631`;
the observer is SHA
`0a7b3ee051e06114db1eddb0113d80779e4917b79e99379c59ab5fa97f03b614`.
`input-manifest.json` binds the full original helpers, fixture, preparation,
config, scene, logs, Automation report, exit/guard receipts and old diagnosis.
It also verifies the applicable original 363-input preparation entries.

| Actual Python boundary | Winter | Summer | Winter return |
| --- | ---: | ---: | ---: |
| render-begin → render-end (s) | 60.198980 | 20.176268 | 19.185670 |
| spawn-before → spawn-after (s) | 0.505476 | 0.009766 | 0.009841 |
| spawn-after → render-end (s) | 59.689978 | 20.165870 | 19.175015 |

Observer-enter → first render-begin took **150.624120 s**. The unchanged capture
script loads the map, applies seasons, enumerates/loads Generated meshes, rebuilds
enabled Nanite meshes in memory, and prepares lights/parasols before render_view.
`capture.json` records **3579** Nanite-off rebuild calls. The log contains **3286**
static-mesh wait rows, all before the first render-begin: lines 2253–12505,
21:58:09.705–22:00:29.936 UTC, a **140.231 s first-to-last-row span**. This is
neither a measured total rebuild duration nor evidence that all 150.624 s was
mesh compilation. There is no enclosing per-loop timer, per-mesh duration, or
engine stack. No count implies equal task cost.

The ordinary preparation/three-image phase took 250.752316 s; the single new ZZ
Automation test succeeded in 256.090485 s, native exit 0 in 464.46 s. Original
259 read-only authored/5334 world afterguards and owned cleanup passed. The
original offline PNG-integrity gate remained red (allocated-buffer suffixes);
the separately delivered #2551 serializer fix/derived images do not change these
historical receipts or establish #2478 performance acceptance.

## What is now excluded, and what remains unknown

All three owned spawn calls returned and all outer render calls returned in this
release invocation. Spawn itself therefore did not account for its first
60-second render interval; about 59.690 s followed its return. That remaining
interval includes target creation/property setup, finish-loading, capture_scene
calls, export/readback/compression/file I/O, metadata and actor destruction.
The observer does not separate them or time GPU completion. The first call's
additional cost compared with later calls is real, but its cause is unidentified.

Attempt-2's canonical runner reports RunCancelled/signal15/code143; its raw Unreal kernel wait remains unknown. These are distinct from the wrapper's separately preserved normal143/raw36608. Attempt-2 still only proves entry into actor addition before its declared
600-second no-image cancellation; there is no spawn return receipt. Its unknown
blocked stage cannot be inferred retrospectively from a different successful run.
The release changes source/world (259/5334 versus frozen a04's 258/5315), camera,
season/date, loaded-map/Pilot history and broad mesh preparation. In addition,
release calls `lumen=True` (**24** capture_scene calls), whereas attempt-2 called
`lumen=False` (**4** calls). The same helper hash does not make these identical
render workloads. The successful rebuild path shows that ordinary SceneCapture
can return in this environment; it does not prove that rebuilding was necessary
or sufficient to fix attempt-2. Nor does it identify sky recapture, Nanite,
shader compilation or the exporter as the cause of the earlier wait.

## Decision and smallest next observation

No safe optimization change is supported by these measurements. Removing the
broad rebuild based on this run would remove the very preparation whose absence
remains an uncontrolled difference. The existing #2394 and #2470 comparisons in
the prior diagnosis retain their original limits; no reanalysis or new same-state
A/B was performed.

If an independently necessary compatible rendered invocation later occurs and
Root approves new private observation, retain the current outer/spawn boundaries
and add flushed before/after boundaries around the existing finish-loading call,
the existing capture loop as a whole, and the existing export call on its first
ordinary image. Preserve all calls, order, state and timeout. This would separate
asset/streaming barrier, capture submission and export/readback from setup/cleanup
without extra images; it still would not identify an internal engine stack or
prove an optimization. No implementation or native run is authorized here.

`analyze.py` uses only stdlib file/JSON reads and writes new analysis outputs.
`result.json` includes exact durations and original log line references. The
preservation receipt compares original SHA/bytes with published `1f08af04` blobs
where available and rechecks every input hash. Epic source and raw PNG suffixes
are neither read nor copied into this output. No public port or app release is
needed for this analysis.
