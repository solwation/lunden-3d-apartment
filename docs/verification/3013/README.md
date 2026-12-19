# TV:ns standbylampa, fjärrens blink och TV-ljud i Unreal (#3013)

Alla tre TV-apparaterna i L1007 (vardagsrummet, Sovrum 1 och Sovrum 3) har nu webbens lampor och ljud i Unreal.
[Byggaren](../../../tools/unreal-engine/python/build_lounge_tv.py) · [Ljuden](../../../tools/unreal-engine/python/tv_audio.py) · [Testet](../../../tools/unreal-engine/tests/test_tv_signals.py)

- **Standbylampan** sitter under skärmens högra hörn. Den är röd när TV:n är avstängd och vit när TV:n eller en delad film är på, som i webbens `tv()` i `src/furniture.js`. Vid strömavbrott släcks den genom den importerade lampans strömandel.
- **Fjärrkontrollens lampa** blinkar rött i 0,18 s vid varje tryck, både vid klick och vid strömknappen. Den blinkar också när fjärrkontrollen inte pekar mot någon TV. Den följer webbens spärrtid på 0,25 s, som `Remote.press` i `src/remote.js`.
- **Ljuden** är webbens egna, inbakade som vågfiler. Vid varje tryck klickar fjärrkontrollen (`sfx.click`). Vid på och av hörs TV:ns klick (`sfx.tvClick`), med stigande ton när TV:n slås på och fallande ton när den slås av. Vid kanalbyte med fjärrkontrollen eller mushjulet hörs brus (`sfx.tvStatic`). Ljuden spelas vid TV:n och dämpas av väggar och dörrar som andra ljud i spelet.

## Verifiering

Källrevisionen bygger på `origin/main` 4775970f och kördes med Unreal 5.8.4 på Windows (D3D12, offscreen).

- `build_lounge_tv.py` byggde om styrningen.
- PIE-testet `test_tv_signals.py` gav 29 godkända kontroller ([resultat](result.json)). Testet körs med `-nosound`, så ljuden kontrolleras med räknare och inte med hörbart ljud.
  - Alla lampor börjar röda.
  - Fjärrkontrollen tas med vanligt E. Ett tryck mot taket tänder dess lampa (EmissiveFactor 2,5) i 0,18 s och släcker den sedan, och ingen TV låter.
  - På varje TV slår ett klick på TV:n med ett stigande klick och vit lampa. Nästa klick byter program med brus. Strömknappen slår av TV:n med ett fallande klick och röd lampa. Bara den TV som fjärrkontrollen pekar mot låter, och fjärrkontrollen räknar ett tryck varje gång.
- `build_lounge_tv.py --check` gick igenom, liksom `build_santa.py --check`, `build_new_year.py --check` och `build_hand.py --check`.

## Bildpar (webben till vänster, Unreal till höger)

Bilderna är tagna från samma öga 70 cm framför vardagsrummets skärm, med webbens bild i Chrome (D3D11). Övre raden visar avstängd TV med röd lampa, nedre raden påslagen TV med vit lampa.

![Lampan i närbild](lounge-led-pairs.png)

| Webben | Unreal |
|---|---|
| ![Webben avstängd](web-lounge-led-standby.png) | ![Unreal avstängd](unreal-lounge-led-standby.png) |
| ![Webben på](web-lounge-led-on.png) | ![Unreal på](unreal-lounge-led-on.png) |

## Kända skillnader

- I Unreal syns en ljus fläck på TV-fotens hals när TV:n är på. Den finns inte på webben, och den kommer inte från den här ändringen (#3220).
- Fjärrkontrollens blink syns inte på bilderna, eftersom lampan sitter på framsidan som pekar bort från spelaren.
