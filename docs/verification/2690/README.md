# #2690: delat tvådelat DJ-bord med mix och återanslutning

Unreal-bilderna är tagna av `tools/unreal-engine/tests/test_dj_shared.py` (PIE med `-WithRhi` och den tysta mixern,
L_Lunden, 15 juni 21:00), där rummets rader når spelet genom spelarbryggans `peers.csv` och den riktiga mottagaren.
Webbilderna är tagna med webbens egen kod (`PlayroomDJ` på biljardrummets DJ-bord) i samma läge och från samma
ögonpunkt. Webbens kamera har ett annat synfält.

| Webb | Unreal | Vad bilden visar |
|---|---|---|
| – | ![](unreal-dj-booth-local.png) | DJ-bordet utan rum: färska skivor (Morning Blue, I Will Not Let You Let Me Down), allt stoppat. |
| ![](web-dj-shared-playing.png) | ![](unreal-dj-shared-playing.png) | En webbspelare spelar båda skivorna: A Morning Blue på 30 s, B Little Tomcat på 12 s, A-volym 40 %, crossfader 0,7, master 7. Spelet startar båda skivorna i rummets fyra hörnhögtalare på rummets tidsläge. |
| ![](web-dj-shared-reconnect.png) | ![](unreal-dj-shared-reconnect.png) | Efter en återanslutning: rummets bord direkt (A spelar på 45 s, B pausad, slump på, master 9); aktiva knappar lyser gröna som på webben. |
| – | ![](unreal-dj-shared-stopped.png) | STOP från rummet: båda skivorna tysta. |

Skillnader som syns: webbens mixerdel är mörk medan Unreals exporterade mixerlåda är ljusgrå, panelens små etiketter
är svårare att läsa i Unreal, skivorna snurrar inte och tonarmarna och DANSA-knappen saknas i Unreal, och webbens
discoljus och mörkare rum ger en annan ljusbild (Unreals ljus är det verkliga rummets, #2952).

## Kontroller

- `dotnet test --filter Dj` (WSL 5 gånger och Windows 5 gånger, 3/3 varje gång): kommandona, raden från rummets
  tillstånd och ett levande test mot `cloudflare/dev.mjs` med en webbspelare på webbens egen `PlayroomMusic`
  (`tests/dj-web-client.mjs`). Testet täcker båda skivorna, gain och crossfader från båda håll och tidsläget inom 0,4 s.
  Varje spelkommando blir exakt ett rumstillstånd (inga dubbletter). Det täcker också en återanslutning medan webben
  pausar en skiva och höjer mastern, spelets styrning efter återanslutningen, en sen spelare och STOP.
- `test_dj_shared.py`: 27/27 kontroller (`unreal-result.json`), `LUNDEN_DJ_SHARED_OK`. Testet täcker E på PLAY genom
  den vanliga interaktionen, skivans nivå enligt webbens lag och spelets `applyDJ` mot webbens för varje steg i
  kontraktets fixtur. Det täcker också rummets skivor på rätt tidsläge med rätt nivåer, och att E och → skickas till
  rummet utan att något ändras lokalt. Ett tillstånd i takt startar inte om skivan, men en skiva långt från rummet
  startar om på rummets läge. Testet täcker även återanslutning och STOP.
- `build_dj.py` byggd och kontrollerad (`--check`), `node tools/unreal-engine/dj-contract.mjs --check`.
- Piltangenter kan inte skickas in via konsolen i PIE-automatiken (bokstäver går), så testet anropar `Adjust` med den
  siktade kontrollen precis som `Arrows` gör.
