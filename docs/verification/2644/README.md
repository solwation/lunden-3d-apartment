# #2644: own statistics and medals in the Windows game

Unreal 5.8.4 on OLW-B-W11, `test_stats.py` in Play In Editor on `L_Lunden` with rendering (`-RenderOffScreen`), every
Lunden slot moved aside first. Web: `tests/stats-web.cjs` against a local server of the same revision, offline
(`&cloud=` empty), with the same counters as the two Unreal players.

| Player | Unreal (Meny → Statistik) | Web (Statistik & resultat, Meny → Medaljer) |
| --- | --- | --- |
| A: opened a room door twice (open again and close counted nothing), a switch, the fridge, a window sash | `unreal-statistik-a.png` | `web-statistik-a.png`, `web-medaljer-a.png` |
| B: a tap, doors seeded to 499 through `Bump`, then one real door opening = 500 = Dörrvakt level 1 | `unreal-statistik-b.png` | `web-statistik-b.png`, `web-medaljer-b.png` |

`unreal-test-result.json`: 14 of 14 checks; `web-summary.json`: the web's rows, "0 av 40" / "1 av 40 medaljer" and
"Dörrvakt Nivå 1 · 6 dec. 2026 500 / 1 250 dörrar öppnade", the same values as Unreal.
