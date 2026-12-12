# Klossar på Lime i klubbhuset

Tre obeskurna 1280 × 720-spelbilder från samma dolda, ljudlösa D3D12-prov i Unreal 5.8.4 på RTX 3080. Alla visar den fysiska Lime-skärmen i SPEL i den ordinarie spelkartan.

| Spelbild | Vad bilden visar |
| --- | --- |
| [Lime redo](lime-ready.png) | Skärmen i rummet innan spelaren väljer den med E. |
| [Pågående spel](lime-playing.png) | Bräde, fallmål, nästa kloss och spelpoäng. |
| [Avslutad runda](lime-record.png) | Resultat och spelarprofilens lokala rekord. |

Provet skickar tangenttryck via Unreals spelkonsol till ordinarie spelarkontroll. E växlar den fysiska monitorn. Med W kan samma spelare gå före och efter rundan, och under rundan styr piltangenterna och WASD klossarna. En hel runda matades med Mellanslag. Det sparade resultatet lästes tillbaka efter att ha lämnat och återvänt till skärmen. Radpoängen provades separat genom en förberedd bottenrad och ett ordinarie Mellanslag. Datorns spelbild är liten och mörk från den uppmätta ståplatsen och skrivbordet återges med förenklad geometri.

Den avgränsade webbmätningen omfattar Lime och projektets egna Klossar-regler. Native använder den tidigare verifierade fulla gårdens GLB och de nya mätvärdena för Lime. SHA-256 verifierade samtliga 291 versionshanterade Unreal-paket mot basen. En full export/import och paketerad körning återstår till en ordinarie samlad release. Övriga skärmar, titlar, appar, strömlägen och nätansluten åskådning ligger kvar under #2353.

Det [uppmätta kvittot](result.json) visar 187 poäng efter elva låsta klossar och samma rekord efter återöppning. Första hårda släppet gav 32 poäng. Den separata förberedda raden gav 136 poäng inklusive släppet. Sex E-pulser gav varsin växling, även vid det snabba paret med 237 ms mellan trycken. Ordinarie W flyttade figuren 23,95 cm före spel och 21,90 cm efter spel.

## Group acceptance on main 734023d71 (2026-12-12)

Source `main` 734023d71 (the scripts) with the Unreal import of 4f0e22a1f (CI export artifact of 8c367b2cb; the only
export-source change since, in `export-scene.js`, is outside the clubhouse). Unreal 5.8.4 editor, PIE on `L_Lunden` with
D3D12 (`run-tests.ps1 -WithRhi`) on OLW-B-W11 while other editors ran (game frames up to 0.3 s); no packaged build.

| Part of the acceptance | Check | Result |
|---|---|---|
| Every station from its physical screen: E in, Space plays, E out, power, claim, app and release through the room | `test_club_stations.py` | 21/21 (Rosa included, #3071 not reproduced) |
| Klossar: ordinary movement, E in, start, left/right/rotate/drop, a finished round, the record read back, E out and a quick E pair | `test_clubhouse_blocks.py` (with the #3070 timing fix) | passed: 145 points after 11 pieces, record 145, a prepared line cleared |
| Meteoriter: the web's fixture to game over, E, 3, Space, turn and fire, switching to Klossar saves the round, a new session reads the rounds back | `test_lime_catalogue.py` | 166/166 |
| Onlookers: the web's picture of each app, shared top list with the own row, reconnect | `test_lime_screens.py`, `test_computers_shared.py` | 10/10, 15/15 |
| A mixed onlooker sees the right picture after reconnecting, records shared with a web player | `dotnet test unreal/Launcher.Tests` `OnlookersRecordsAndReconnectsThroughTheLocalWorker`, `TheGameAndWebPlayersShareTheComputersThroughTheLocalWorker` (private `cloudflare/dev.mjs` on loopback, the web's own code) and 7 encoding/fixture tests | 2/2 live, 7/7 |

- `acceptance-stations.jpg`: the four computers from the ordinary standing camera (Unreal).
- `acceptance-klossar.jpg`: Lime ready, Klossar playing, the round over with its record (Unreal).
- `acceptance-meteoriter.jpg`: Meteoriter start and playing, web (pictures of #2694; `src/meteors.js` and `src/arcadeview.js` unchanged since) and Unreal now, and the reopened session.
- `acceptance-spectator.jpg`: the web watching Unreal (#2695's picture), Unreal watching the web and after a reconnect, the shared top list on both.
- `acceptance-*-result.json`: the five PIE results.

Not yet in Unreal, so not every game type of the computers can be started: the home computers, YouTube, Ormstriden and
NES are #3024.
