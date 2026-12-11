# #2677 — Unreal: choose a BIO film with search and posters

Unreal: UE 5.8.4-58902052, Windows (OLW-B-W11), editor PIE with RHI (`run-tests.ps1 -Filter Editor.Python.Lunden.test_cinema -WithRhi`)
in a clone of branch issue-2677 on base b60e144f after `sync-import.ps1` (export, check-export and every builder up to
`build_cinema.py`; `LUNDEN_CINEMA_OK`). The launcher's real `CinemaBridge` served the run on the live Worker
(`ServesAPieRun`), so the posters, suggestions, search, film checks and thumbnails are today's live data.
Web: the published site (main cfc6b369) in Windows Chrome, `web-capture.cjs` (the player-name prompt dismissed).

| Web | Unreal | What |
|---|---|---|
| ![](web-bio-posters.png) | ![](unreal-bio-posters.png) | the day's film posters (thumbnail under "NU PÅ BION", title, channel) |
| ![](web-bio-screen-idle.png) | ![](unreal-bio-screen-idle.png) | the screen at rest: "BION / Vad vill du se?" |
| ![](web-bio-dialog-suggestions.png) | ![](unreal-bio-dialog-suggestions.png) | E on the screen: the dialog with "Förslag för filmkvällen" |
| ![](web-bio-dialog-search.png) | ![](unreal-bio-dialog-search.png) | a typed search ("rymden dokumentär") |
| ![](web-bio-screen-film.png) | ![](unreal-bio-screen-film.png) | the first result chosen: web plays it, Unreal shows its picture and title (playback is #2678) |
| ![](web-bio-unavailable.png) | ![](unreal-bio-unavailable.png) | an unavailable film (AAAAAAAAAAA) |
| | ![](unreal-bio-unavailable-dialog.png) | the same message in the open dialog, before Tillbaka till rummet |

`unreal-result.json`: posters = the Worker's six ids in order, each with its 480 × 360 thumbnail and title; eight
suggestions; eight search hits; the chosen result and the poster choice (E on the east wall's Smurfar poster); the
unavailable film's message on a dark screen; the controls back after every choice or close; the way out through the
hall and the door (E) to the courtyard; every E target still in place.

Known differences: Unreal shows a chosen film's thumbnail, not the film (#2678); for a missing video the web's player
says "Ägaren tillåter inte …" (YouTube error 150) where the launcher's oEmbed check says "Filmen saknas eller är privat";
the web dialog's Spela/Pausa/10 s/Stäng av row is not in Unreal (#2678); Unreal decodes HTML entities in search titles
(the web shows "&quot;"); poster titles wrap at 16 characters; the dialog pictures are editor captures (`shot showui`).
