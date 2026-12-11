# #2695: delade spelskärmar, åskådning och rekord

Unreal-bilderna (rummet och skärmens egen duk, `-screen`) är tagna av `tools/unreal-engine/tests/test_lime_screens.py`
(vanlig PIE med `-WithRhi` på L_Lunden, framför datorn Lime, den riktiga mottagaren). Rummets rader är webbens egna
Meteoriter-bilder (`meteors-wire.mjs`, `src/screenshare.js`) som launchern avkodar dem, och en delad topplista som launchern
skriver den (`tools/unreal-engine/wire/screens-shared.json`, kontrollerad av `SharedScreensTests`). Webbilderna ritar
samma bilder med webbens egen åskådarkod (`decodeMeteors` → `drawMeteors`) i Limes dukstorlek, med Chrome
(`web-capture-serve.mjs`).

| Webb (åskådare) | Unreal, skärmens duk | Unreal, i rummet | Vad bilden visar |
|---|---|---|---|
| ![](web-watch-meteoriter.png) | ![](unreal-screen-watch-meteoriter.png) | ![](unreal-watch-meteoriter.png) | En webbspelare spelar Meteoriter på Lime: samma stenar, skott, skepp och poäng hos åskådaren i Unreal. |
| ![](web-watch-meteoriter-grid.png) | ![](unreal-screen-watch-meteoriter-grid.png) | ![](unreal-watch-meteoriter-grid.png) | För många stenar för en bild: rutnätsformen, stenarna i rutornas mitt. |
| – | ![](unreal-screen-watch-klossar.png) | ![](unreal-watch-klossar.png) | Webbspelaren byter till Klossar: Meteoriter-bilden försvinner, Klossar-bilden kommer. |
| ![](web-meteoriter-shared-top.png) | ![](unreal-screen-meteoriter-shared-top.png) | ![](unreal-meteoriter-shared-top.png) | Spelet styr Lime och har spelat klart: den gemensamma Topplistan med egen rad markerad (gul). |
| – | ![](unreal-screen-reconnect-watch.png) | ![](unreal-reconnect-watch.png) | Efter en återanslutning: webbspelarens Meteoriter direkt igen. |

Skillnader som syns: Unreal skriver "Webb spelar" längst ned på skärmen medan man tittar (som Klossar-vyn), webben visar
det i sin panel. Webbens topplista har porträtt; Unreal visar namn och poäng. Avsiktliga avvikelser.

## Kontroller

- `dotnet test --filter` för `SharedScreensTests` och datortesterna (WSL, 9/9; livetestet 5 gånger i följd):
  - `MeteoriterPicturesAreTheWebsEncoding`: för nio riktiga `MeteorsGame`-lägen blir spelets fält exakt webbens bildtext
    (`encodeMeteors`, också rutnätsformen), och webbens bild avkodas som `decodeMeteors`; strikta avslag.
  - `MeteoriterPicturesGoOutAndComeBackPerApp`, `ScreenRowsMatchTheGameFixture`, `TopListsAreTheWorkersRowsWithOurOwnMarked`.
  - `OnlookersRecordsAndReconnectsThroughTheLocalWorker`, mot `cloudflare/dev.mjs` med en webbspelare av webbens egen kod
    (`pc-web-client.mjs`: `CinemaPlayer`, `ScreenFeed`, `SCREEN_CODECS`, `GameBoards`): spelet ser webbens Meteoriter och
    Klossar, spelarbyte, webben ser spelets Meteoriter och Klossar (inga dubbletter), spelets och webbens omgångar hamnar i
    samma topplistor (en rad per spelare, egen rad markerad, ingen extra fråga inom `cacheMs`), återanslutning, och spelet
    skickade som mest 4 meddelanden i någon sekund (gräns 6). Logg: `launcher-live.log`.
- Windows (`dotnet.exe test`, samma filter plus budgettesterna): 12/12.
- Hela launcher-sviten: 157 godkända, 7 överhoppade (före fixturtestet; de nya testerna körda efteråt).
- `test_lime_screens.py`: 10/10 kontroller, `LUNDEN_LIME_SCREENS_OK` (`unreal-result.json`): webbspelarens bild ritas
  med exakt stenar och skott, den nyare ersätter, en åskådare kör aldrig spelet och skickar inget, annan app släpper
  bilden; E tar datorn, listorna frågas efter en gång; 3 väljer Meteoriter; spelets bild går ut med 17 fält, högst
  `SCREEN_SHARE.hz` per sekund; listan läses med egen rad; en avslutad omgång skickas en gång; återanslutning utan
  dubblettkommandon.
- Regression i PIE: `test_computers_shared` (#2691) och `test_lime_catalogue` (#2694) passerar med de nya krokarna.
