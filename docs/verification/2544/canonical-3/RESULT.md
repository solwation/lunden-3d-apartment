# Canonical attempt 3 — source 8e5e1bf0, failed

Refs #2544; dependency #2548. This is a failed canonical build, with no release, render or cook approval.

Export, seasons, import, L1007, exterior and site completed. `build_lighting` failed while saving the protected authored `MPC_LundenWeather.uasset`: Unreal reported that the existing file could not be removed because it is read only. The guard was preserved; no permission change or authored mutation was made. The rebuild branch predicate is investigated separately under #2548.

The native process returned 255. The runner/private wrapper returned 1; the supervisor, recorder and caller tool returned 1. The supervisor observed normal wrapper exit 1 (raw 256), without cancellation, timeout or received signals, after 347.678615 seconds. The unchanged own-watch decoder records its direct child raw 256 and no incoming signal records. Its own final kernel wait remains unknown. `caller-tool-status.json` separately preserves tool session 49097, completion chunk 84ad95, exit 1.

The final memory sample had 23.1834 GiB available, unchanged 524 KiB swap use, no swap writes or growth, and zero PSI averages. Actual shader worker selection was three. This failure is not attributed to memory pressure.

Independent postflight preserved all 258 authored bytes, read-only modes and nlink 1, all 140 prepared input hashes and a clean source checkout. Both Root and worker checked all nine exact recorded process identities and the Zen/slot paths absent. The 5,304 remaining Generated files are a partial cache with no freshness or successful canonical claim. Attempts 1 and 2 retain every byte in their existing preservation manifests.

The runner log, result and actual INI were copied byte-exact from the recorded run. `preserved-files.json` hashes this phase's files; it excludes bytecode caches and itself. No native retry is authorized by this evidence.
