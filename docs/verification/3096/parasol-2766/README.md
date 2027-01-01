# Parasollet från vardagsrummet (#3096, #2766)

I klart väder kl. 14 den 21 juni ska parasollet vara öppet. Den 24 december vid samma
tid ska det vara hopfällt. [Jämförelsen i #2591](../../2591/web-vs-unreal-day.jpg)
visar rätt sommarläge i Windows 0.2.15. Webbens [låsta dagbild](../../2482/web-living-room-day.jpg)
är identisk med [#2480:s bild](../../2480/web-living-room-day.jpg).
[Webbkvittot](../../2482/web-capture.json) anger solhöjd 0,832794, molnighet 0 och
pausad klocka. Det saknar uppgift om dukens läge, föregående vy och manuellt val.
Vi kan därför återskapa felet utan att slå fast exakt hur den äldre bilden uppstod.

## Varför en fryst bild kunde visa fel

Vid byte från vinter till sommar lämnade två `step(0)` den hopfällda duken orörd.
En bildruta på 1/60 s räckte sedan bara till 1/120 av rörelsen. Både
`capture-web-views.cjs` och `capture-web-lighting.cjs` kör nu
[webbens vanliga startavläsning](../../../../tools/unreal-engine/capture-patio.mjs)
efter väderuppdateringen, före skuggorna. Vid ett manuellt val avbryts automatprovet.
[Unreals bildverktyg](../../../../tools/unreal-engine/tests/capture_parasol.py) använder
redan samma princip. Inget i spelet eller de gamla mätbilderna har ändrats.

## Spelets regler

[Webben](../../../../src/patio.js) och [Unreal](../../../../tools/unreal-engine/python/parasol_control.py)
använder april till september, solens vertikala riktningskomponent över 0,02 och
molnighet högst 0,6. Timmen påverkar solhöjden. Första avläsningen går direkt
till målet. Senare tar en hel rörelse två sekunder automatiskt och 0,4 s manuellt.
Ett manuellt val gäller tills automatiken byter svar. [Webben sparar valet](../../../../src/keep.js)
och vilket automatiskt läge det gjordes i. I Unreal har [#2403:s tidigare PIE-prov](../../2403/linux-native/README.md)
verifierat `ToggleParasol`, 108 gränsfall och att väderändringen når duken genom spelets Tick.
Här jämförs automatiken. Stöd för tangentbindning och sparfil i Windows har inte provats.

## Kontroll mot tidigare Unreal-körning

I [#2544:s kvitto](../../2544/rendered-3/images/capture.json) fick Unreals
`AdvanceParasol` först vinter, sedan sommar och därefter vinter igen kl. 14.
Det är en tidigare körning i Unreal Editor med Vulkan och uteplatskamera.
Webbens `src/patio.js`, exporten `export-parasols.js`, styrenheten `parasol_control.py`
och `capture_parasol.py` är byteidentiska med [provets källrevision](https://github.com/solwation/lunden-3d-apartment/commit/ea071ffcc6458f2d77b6500f7547918eb6075144).
En ny avläsning med webbens `sunDirection` och den faktiska skärmen via `parasolProfiles`
gav samma öppning, skala och lutning efter axelbytet från Y uppåt till Z uppåt.
Största skillnaden i solens vertikala komponent var 0,000000020.

| Datum 2026 | Solhöjd | Öppning | Radie | Höjd | Lutning |
| --- | ---: | ---: | ---: | ---: | ---: |
| 24 december | 0,128187 | 0 | 0,09 m | 1,15 m | 0° |
| 21 juni | 0,832794 | 1 | 1,50 m | 0,38 m | 12° |
| 24 december igen | 0,128187 | 0 | 0,09 m | 1,15 m | 0° |

## Bilder från Chromium

Bildverktyget och [bildföljden](shots.json) provades på `966d25518` med Chromium
1248, SwiftShader och Three 0.170.0. [Hela vardagsrummet den 24 december](web-winter.jpg)
och [den sparade loggraden](web-winter.log) visar vinterläget 0. Yttre skalet
avslutades med 143. Webbläsaren fortsatte i sin egen grupp och stängdes under
andra bilden nära gränsen på nio minuter. Helbildsserien blev ofullständig.

Det [avgränsade provet](isolated.cjs) körde samma bildfunktion i Chromium mot
spelets faktiska parasoll. Kameran stod i vardagsrummet vid [2,5 m, 1,62 m, 8,2 m],
173° och −4°, med 72° vertikalt synfält och 640 × 360 pixlar. Den neutrala
bakgrunden och provljuset gör rörelsen synlig utan byggnaden. [Mätvärdena](isolated.json)
klarade jämförelsen med Unreal ovan, med tolerans 0,000001 för solhöjd, skala
och lutning. De båda vinterbilderna är byteidentiska. Toppminnet var 320 MiB.

| 21 juni med det gamla bildsteget efter vinter | 21 juni efter startavläsning |
| --- | --- |
| ![Nästan hopfälld](before/summer-before.png) | ![Uppfälld](summer.png) |

[24 december](winter.png) · [24 december igen](winter-return.png)

Båda Node-testerna i `capture-patio`, de 108 gränsfallen och de tio Pythonproven
gick igenom. Testerna omfattar regn, manuell vikning, återladdning och återgång
till automatiken. Ingen ny Unreal-körning gjordes.

## Omprov

Kör från projektroten mot en lokal webbserver med Three 0.170.0 och Playwright.
Låt `THREE_DIR` peka på Three-paketet och `PLAYWRIGHT_MODULE` på Playwright.
Använd en ny utdatakatalog för att bevara mätningarna.

```sh
node --test tools/unreal-engine/tests/capture-patio.test.mjs
node tools/unreal-engine/tests/parasol-export.mjs
python3 -B tools/unreal-engine/tests/capture-parasol.test.py
bash tools/browsertest.sh node docs/verification/3096/parasol-2766/isolated.cjs \
  http://127.0.0.1:8396 /tmp/parasol-isolated
LUNDEN_CAPTURE_SHOTS=docs/verification/3096/parasol-2766/shots.json \
  bash tools/browsertest.sh node tools/unreal-engine/tests/capture-web-lighting.cjs \
  http://127.0.0.1:8396 /tmp/parasol-2766
```
