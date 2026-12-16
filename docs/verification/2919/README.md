# #2919: badges for the shared chores in Unreal

- `unreal-badges.png`: PIE (`-RenderOffScreen`), `tests/test_chores.py` step 6: Bo alone finished "Diska efter dig", so the
  badge says `"Diska efter dig" blev klart av de andra – inga poäng den här gången` and then `Bo hjälpte till med ett uppdrag`.
- `web-badges.png`: the web given the same room word (`__app.ghosts.onChores({k:'g', …, i:'washDish', g:'wash', n:'Bo'})`),
  the same two badges (stats.js's own timers replaced by copies so the slow SwiftShader picture still shows them).

Checks (C:\LundenBuilds\opus55-2876, 2026-12-16): `build_tasks.py` and `build_tasks.py --check` (LUNDEN_TASKS_OK),
`node tools/unreal-engine/tasks-contract.mjs --check`, `run-tests.ps1 -Filter Editor.Python.Lunden.test_chores -WithRhi`:
24/24 checks, six of them #2919's (Åsa's helper badge, no badge for repeats, the reconnect's list or our own goal, the
done-by-others badge before Bo's, "En annan spelare" without a name, the badge goes away).

Deviation: Unreal shows the lines in the basketball badge's one warm box, left-aligned; the web shows one pill per line.
