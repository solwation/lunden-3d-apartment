# Vitrinskåpets eget ljus (#2484)

Den kvarvarande överljusningen av väggen ovanför Bestå kom från skåplampans punktljus. `build_cabinet_washes.py`
gav det 3,65 gånger lampans vanliga candela (#2322) för att skåpfronten och de tre spotfälten skulle bli rätt, men
samma skuggfria ljus lyste lika starkt på väggen, taket, vinstället och golvet runt skåpet.

Nu behåller lampans vanliga punktljus 2,1 gånger candela för rummet (`ROOM_GAIN`, *guess*). Resten, 1,55, kommer från
ett andra skuggfritt punktljus på samma plats som bara lyser på ljuskanal 1. Bara skåpets egna 70 delar tar den kanalen
utöver kanal 0, så varje skåpfält får samma ljus som förut. Den första tvättstyrningen sätter båda ljusen från lampans
tändning och strömtillgång.

## Mätning

Samma pose som #2480/#2484: ögonposition `[250,820,162]` cm, yaw 97°, pitch −4°, 640 × 360, horisontellt synfält
104,5°, 21 juni 2026 kl. 22 med alla lampor tända och kl. 14 med lamporna släckta. Unreal 5.8.4 D3D12/SM6, dold
editorfångst av `L_Lunden` via `tests/capture_lighting.py` (scenfångst, spelets låsta exponering, Lumen av, konventionella
skuggor). Det här fångstsättet gav väggfältet 0,2174 före ändringen mot 0,2183 i den tidigare spelvyn. Webben är fångad på
`42e42f68` med samma pose. Den bild som återger #2480:s låsta referens är byteidentisk i fältet (0,1507).

Mått: medel av linjär Y i fältet `[x0,y0,x1,y1]`. Lampandelen är skillnaden mot samma bild med skåplampan släckt.

| Fält | Före / webben | Efter / webben | Lampandel webben | Lampandel Unreal före → efter |
| --- | ---: | ---: | ---: | ---: |
| Väggen ovanför skåpet `[.70,.07,.85,.19]` (ärendets fält) | 1,443 | **1,132** | 0,0647 | 0,1120 → 0,0652 |
| Taket till höger `[.62,0,.80,.05]` | 1,335 | 0,970 | 0,1254 | 0,2252 → 0,1286 |
| Vinstället `[.93,.25,1,.65]` | 1,043 | 0,870 | 0,0403 | 0,0581 → 0,0339 |
| Golvet framför `[.62,.80,.80,.95]` | 1,678 | 1,460 | 0,0119 | 0,0251 → 0,0145 |
| Högra gardinen `[.62,.25,.66,.60]` | 1,120 | 1,009 | 0,0132 | 0,0203 → 0,0117 |
| Taket i mitten `[.35,0,.60,.06]` | 0,830 | 0,758 | 0,0381 | 0,0630 → 0,0363 |
| Skåpfronten `[.765,.30,.809,.409]` | 0,835 | 0,835 | | oförändrad |
| Vänster vägg, soffan, ovanför pendeln | 0,955 / 1,044 / 0,913 | samma | | oförändrade |

Lampans egen andel ligger nu inom cirka 20 % av webbens i alla sex fälten runt skåpet. Det som återstår i golvet och
mitten av taket finns också med skåplampan släckt (Unreal utan lampan 1,54 × respektive 0,74 × webben utan lampan) och
hör inte till skåpljuset. Dagbilderna kl. 14 i båda vyerna är byteidentiska före och efter. En upprepad kvällsbild ger
samma fältvärden på fyra decimaler.

[Webben, före och efter i originalvyn](original-22.jpg) · [Andra vyn före och efter](alternate-22.jpg) ·
[Alla fält](metrics.json) · [Fångstdata](unreal-capture.json) · [Lampans och skåpljusets avlästa värden](unreal-lamp-readback.json)

Bilden med skåplampan släckt i Unreal är från en föregående körning i samma klon och med samma fångst, före bygget.

## Kontroller

- `build_cabinet_washes.py` i Windows-klonen: `LUNDEN_CABINET_WASHES_OK ... changed=True`, inget kompileringsfel.
- `tests/test_cabinet_washes.py` i den sparade världen: `LUNDEN_CABINET_WASH_TEST_OK`, även skåpljusets kanal, plats,
  skuggor, förhållandet mellan de två candela och dess intensitet vid tändning, halv tändning, svag ström, strömavbrott och
  släckt lampa. Alla 70 delar har kanal 0 och 1.
- Inget exporterat eller versionerat Unreal-paket ändras: den genererade interaktionsnivån och styrningen byggs lokalt.
