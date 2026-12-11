# #2688: delade hem-TV-kanaler, film och kontrollbyte

Unreal-bilderna är tagna av `tools/unreal-engine/tests/test_home_tv_shared.py` (PIE med `-WithRhi`, L_Lunden, 15 juni
13:00) där rummets rader (`tools/unreal-engine/wire/hometv-shared.json`, spelade av rummets egen RoomCinema och omsatta
av launcherns `SharedHomeTv.cs`) når spelet genom spelarbryggans `peers.csv` och den riktiga mottagaren. Webbilderna är
tagna med webbens egen kod i samma tillstånd (1280×720, samma TV, kanal och tidpunkt); kameran står något närmare.

| Webb | Unreal | Vad bilden visar |
|---|---|---|
| ![](web-shared-web-on.png) | ![](unreal-shared-web-on.png) | En webbspelare har slagit på vardagsrums-TV:n på program 4 (enhörningssagan); spelet visar rummets läge. |
| ![](web-shared-refused.png) | ![](unreal-shared-refused.png) | Rummets program 5 efter spelets kanalbyte (claim, tv, release). Webbspelaren styr nu: spelets E nekas med webbens text "Någon annan styr TV:n just nu." (raden på skärmen) och inget skickas. |
| – | ![](unreal-shared-film-playing.png) | En godkänd film (launcherns CinemaBridge-kontroll) täcker skärmen med filmens bild; raden visar titel, "Spelar 0:03" och "Webb styr". |
| – | ![](unreal-shared-film-paused.png) | Filmen pausad av webbspelaren: "Pausad 0:42", samma tidsposition som rummet. |
| – | ![](unreal-shared-film-missing.png) | En film som inte kan visas: mörk skärm och launcherns/webbens text "Filmen saknas eller är privat. Välj en annan film." |
| – | ![](unreal-shared-web-off.png) | Efter en återanslutning tas rummets läge in direkt; webbspelaren stänger av TV:n och spelet går till standby. |

Webben visar filmen i en YouTube-ram (CSS3D) som inte kan laddas i en fristående bildtagning; Unreal visar filmens
miniatyrbild från launchern (i testet en ersättningsbild) och tidsraden, så filmbilderna saknar webbpar. Bildskärmens
färgskillnad och Ambilight-sken mot webben hör till #3014.

## Kontroller

- `dotnet test --filter HomeTv` (WSL och Windows, 3/3): kommandona, raderna mot fixturen och ett levande test mot
  `cloudflare/dev.mjs` med webbspelare på webbens egen `CinemaPlayer` (`tests/tv-web-client.mjs`): på/av, kanal (exakt tre
  tillstånd, inga dubbletter), kontrollbyte åt båda håll, film spelande och pausad med samma position, sen anslutning,
  Sovrum 1 och återanslutning.
- `test_home_tv_shared.py`: 14/14 kontroller (`unreal-result.json`), `LUNDEN_HOME_TV_SHARED_OK`.
- `build_lounge_tv.py` byggd och kontrollerad (`pycheck`).
