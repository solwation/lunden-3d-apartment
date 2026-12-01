# #2478: camera-scoped Nanite-off on the Linux entrances probe

Three actual Linux runs of `capture_entrances.py` (same three views): legacy all-Generated (cold), camera-scoped
(`auto`), and legacy again (warm caches). All three passed; all PNGs are byte-identical (see
`result-comparison*.json`; only the scoped run's PNGs are kept, the others' SHA-256 are recorded there).
Authored and Generated `.uasset`/`.umap` hashes were unchanged after the runs.

Result: **no speed-up**. The views' unbounded frusta plus the 12 m proximity margin still select 3,552 of 3,578
meshes. The apparent cold-vs-scoped gain (110 s → 92 s to first PNG) disappears against the warm legacy rerun
(92 s). Timings: `timings.json`. No time reduction is claimed.
