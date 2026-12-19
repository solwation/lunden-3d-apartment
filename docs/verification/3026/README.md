# DJ-båsets skivor, tonarmar och egna ljud i Unreal (#3026, del 1)

En del av #3026: [byggaren](../../../tools/unreal-engine/python/build_dj.py) · [PIE-testet](../../../tools/unreal-engine/tests/test_dj_shared.py)

- **Skivorna snurrar** när däcket spelar, i webbens hastighet: cirka 33 varv per minut, alltså 198° per sekund, som `updateTurntables` i `src/playroom.js`.
  - Webbens vita markeringsrand, etikettens vita prick och skivspindeln sitter på en vridpunkt ovanför exportens skiva, så att varvet syns. En enfärgad skiva som snurrar ser likadan ut hela tiden.
  - Ett pausat däck står still.
- **Tonarmarna** (fot och arm i stålfärg) står still, som på webben.
- **Egna ljud.** Alla 24 låtar är nu båsets egna ljudvågor i dess egen submix `SM_LundenDj`. De tolv låtar som Sonos-högtalarna också spelar är kopior, eftersom en ljudvåg bara kan ha en submix. Därför hamnar båset aldrig i högtalarnas submix.

## Verifiering

Unreal 5.8.4 på Windows (D3D12, offscreen, `-WithSound`, fast steg 20 bilder/s).

- `build_dj.py` byggde om båset (24 låtar, 14 kontroller, 4 högtalare). `dj-contract.json` förnyades: bara hashen för `src/config.js` hade ändrats.
- `test_dj_shared.py` gav 29 godkända kontroller ([resultat](result.json)):
  - de befintliga från #2690;
  - däck A:s skiva vred sig 99° på 0,5 s medan däck B:s stod still;
  - alla båsets ljudvågor ligger i `SM_LundenDj`.

## Bilder

Webben till vänster och Unreal till höger, med båda däcken igång. Webbilden är från #2690.

![DJ-båset, webben och Unreal](dj-pair.png)

Unreal, före och efter start: skivornas markeringar har vridit sig.

![Skivorna snurrar](unreal-records.png)

## Kända skillnader och vad som återstår (#3026)

- **DANSA-knappen saknas** på panelen. Den kommer tillsammans med själva dansen, avatarernas floss och Gangnam Style som delas med `dn`, och med knappens lampa.
- **Ljusare panel.** Panelens mixer och tonarmar ser ljusare grå ut i Unreal än i webbens mörka kvällsljus. Detta gäller hela båset sedan #2690 och har lagts till i #3095.
- **Ljus som följer musiken.** Webben har inget ljus som följer musikens nivå. Dess musikljus är de tända PLAY-knapparna, som redan finns i Unreal, och DANSA-lampan, som kommer med DANSA.
- **Återstår i #3026:**
  - övertoningen (`mx`) från webbens musikmeny;
  - ett test som trycker på riktiga piltangenter. Piltangenter som skickas via konsolen når inte `IsInputKeyDown` i automatiserad PIE.
