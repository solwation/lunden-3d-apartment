# #2478: camera-scoped Nanite-off on the Linux entrances probe

Three actual Linux runs of `capture_entrances.py` (same three views): legacy all-Generated (cold), camera-scoped
(`auto`), and legacy again (warm caches). All three passed; all PNGs are byte-identical (see
`result-comparison*.json`; only the scoped run's PNGs are kept, the others' SHA-256 are recorded there).
Authored and Generated `.uasset`/`.umap` hashes were unchanged after the runs.

Result: **no speed-up**. The views' unbounded frusta plus the 12 m proximity margin still select 3,552 of 3,578
meshes. The apparent cold-vs-scoped gain (110 s → 92 s to first PNG) disappears against the warm legacy rerun
(92 s). Timings: `timings.json`. No time reduction is claimed.

## Phase breakdown (2026-12-03, from the same three runs' logs)

Seconds, from `started.txt` and the editor log timestamps (`Running Python script`, `LUNDEN_CAPTURE_NANITE`,
`LUNDEN_SCREENSHOT`, `LUNDEN_ENTRANCES_CAPTURE_OK`). Map load is the part of "Python → Nanite done" not spent in
the helper (`helperSeconds` in `timings.json`).

| Run | Editor start → Python | Map load | Nanite helper | Render 3 views | Exit | Wall |
|---|---|---|---|---|---|---|
| Legacy, cold | 174 | 13 | 68 | 109 (29+54+26) | 4 | 368 |
| Scoped (`auto`) | 117 | 10 | 57 | 94 (25+42+27) | 4 | 282 |
| Legacy, warm | 112 | 10 | 56 | 96 (26+42+28) | 4 | 278 |

Nanite preparation is about a fifth of a warm run; editor start and the three CPU renders dominate. Camera scoping
cannot cut it for these views (99 % of meshes stay selected), and a distance cut-off would change the images because
r.Nanite=0 then renders the coarse fallback. The remaining levers are outside camera scoping: full-detail fallback
meshes persisted at Generated import, or reusing one prepared editor session for several probes. No further native
A/B was run on 2026-12-03: it would repeat these three runs at an unchanged mesh count.

The camera-scoped helper (`capture_nanite.py` and its use in four capture scripts) was **not integrated**, since it
changes no images and saves no time; its two commits are kept as a patch outside the repository
(`~/.local/state/orkester-archive/2478-camera-scoped-nanite-code.patch` on `olw-win10`). The capture scripts on
`main` keep their existing all-Generated Nanite-off path.
