# Spelkartorna efter ny import i Windows (#3456)

## Vad som jämfördes

I #3096 hade vin- och champagneflaskorna i L1007 fått fler glasdelar vid importen.
Den separata spelkartan var ändå kvar på 38 delar. Antalet avser unika delnamn som
matchar `^furn_living_(wine|champagne)_[0-9]+__[0-9]+$`. Bilderna kommer från
samma kameravy i Windows PIE som i #3096. Båda använder `rack-full`, 1280 × 720,
klockan 14, kamera (1,052, 1,65, 9,52) meter, vinkel 90°, lutning 0° och synfält 72°.
Köksbelysningen är släckt. Glasets material ändras samtidigt i #3096.
Antalet delar visar om rätt karta används oavsett glasets färg.

[Spelkartan före](before.png) · [Ny karta med ursprungligt glas](after-original.png) · [Ny karta med glas från #3096](after.png)

[Mätningar och SHA-256 per karta](results.json) visar 38 delar i den äldre källan och
spelkartan, 48 i den nya källan och den ombyggda spelkartan. Alla tre stämplade
källvärden jämfördes även mot de verkliga kartfilerna efter ombyggnaden.
Spelkartornas SHA-256 mättes efter vädersteget, före bildprovets ytterligare kökssteg.

## Windows Unreal 5.8

Provet använde tillfälliga kopior av kartorna. För att prova en varm körning
sattes det tidigare källvärdet till SHA-256 av den riktiga äldre L1007-kartan med
38 delar. Hus L och kvarteret hade sina aktuella källvärden. Den tidigare kontrollen
kördes som separat skript med oförändrad källkod i samma editor som den nya.

Provet använde funktionerna från `sync-import.ps1` med två riktiga byggare,
`build_interaction` och `build_real_weather`. En lokal kontroll av att provkatalogen
fanns valde varm körning utan att skapa någon fullständig utgåvestämpel.
Vid första förkontrollen godkände både den äldre kontrollen (`legacy3456`) och väderbyggaren kartorna.
Den nya kontrollen gav `Interaction source changed: l1007`. Planeraren startade då ombyggnaden.
Gamla materialvägar till täcket stämde inte med den färska kartan. Det första försöket stannade
därför på `No imported slot for the upholstery surface f-bed-1-4.35-2.55-0-0/linen-duvet`.
Både den tidigare kartstämpeln och den väntande filen saknades efter avbrottet.

Inför omstarten ersattes textilmätningarna (inklusive gardiner) med värden från den
nya exporten. Provkörningen använde samma väg som vid saknad synkstämpel
(`-AllBuilders` för de två valda byggarna), sedan samma varma kontroll igen.
Kartbygget tog 74 s och vädersteget 55 s. Däremellan fanns bara
`interaction-sources.pending`. När väderaktören var på plats blev `interaction-sources.json`
giltig. Nästa varv tog 54 s. Alla tre kontroller godkändes utan någon ny ombyggnad.
Det var ett riktat prov. En full synk och paketering ingick inte.

## Bildprov

Före bildprovet behövde även gardinbyggaren aktuella nycklar i
`furnishing.curtains` från den nya L1007-exporten. Första försöket med de äldre
nycklarna stannade på `Curtain print or material slots changed`.
I den riktade körningen för #3096 återställdes fönster, gardiner och skåpsbelysning.

I `Editor.Python.Lunden.test_surface_views` gav kontrollen av åtta flaskor
med sex delar var `LUNDEN_BOTTLE_PARTS 48`. PIE-provet gick igenom med nätverksvarningar
från Epic och anslutningskontrollen. Bilderna visar även med ursprungligt glas
den nya formen på halsarna och att champagnens guldfolie nu täcker halsen.

## Återanvändning och avbrott

- `node --test tools/unreal-engine/tests/check-import.test.mjs` körde 12 prov inklusive
  `survey-test.ps1` i Windows PowerShell och `interaction-sources.test.py` i Python.
- Testet av planeringen använde hela ordningen från `sync-import.ps1` med simulerade
  byggare. Det kontrollerade ändring vid första och andra kontrollen samt avbrott
  före världsklockan. Vid avbrott saknades både synkstämpel och godkänd kartstämpel.
  Omstart körde alla 73 stegen i ordning.
- I Pythonprovet ändrades varje källkarta separat med bibehållen storlek och tidsstämpel.
  Både den samlade förkontrollen och slutkontrollen upptäckte ändringen.
  Även försvunnen spelkarta, skadad stämpel, avbrott och ändring under kopiering testades.
