# Föräldragenomgång av #2348 (G15/G16, avatarerna)

`main` 0d7dd0bf1, Windows, Unreal 5.8.4. PIE kördes på `L_Lunden` med `run-tests.ps1 -WithRhi -FixedFps 20`, dolt
och utan ljud, i två editorkörningar. Något paketerat Windows-bygge fanns inte för den här revisionen.

| Läge | Egen kropp | Spegel | Fjärrspelare | Prov |
|---|---|---|---|---|
| Ligga | `lie-first-person.png` | `lie-mirror.png` | `lie-peer.png` | `test_avatar_lie` (godkänt), samma kod `495374113` |
| Stå, gå, långsittning | `selfbody-first-person-standing.png`, `selfbody-first-person-long-sit.png` | `selfbody-mirror-standing.png` | `peer-long-sit.png` | `test_avatar_selfbody`: stå, gå och sitta stämmer; underkänt vid resningen, #3295 |
| Röra sig | | | `peer-turn-step.png`, `peer-lean-curve.png`, `peer-stair-rail.png` | `test_peer_turn` 12/12, `test_peer_stair` 8/8 |
| Socialt | | | | `test_social_greet` (hälsning och vinkning mot stående, sittande och liggande med samma kod), `test_avatar_gaze_weather` (blick, prat, väder och ytterplagg med samma kod på alla tre) |

Mätvärden: `*-result.json`. Webbjämförelser från tidigare godkända leveranser: [#2669](../../2669/README.md),
[#2671](../../2671/README.md), [#2672](../../2672/README.md), [utseenden](../README.md).
