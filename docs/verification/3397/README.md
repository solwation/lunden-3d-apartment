# Huddetaljer på det gemensamma huvudet (#3397)

`?heads` väljer [grundhuvudet från #3396](../3396/) och hämtar en gemensam gråbild
med åtta fält. `?heads&lowmem` väljer den mindre bilden. Olof har sitt eget porträtt.
Ordinarie aktivering, frisyrer, skägg och hattar återstår i #3398. Windows följer i #3399.

## Alla åtta bredvid Olof

Efter Olof följer fyra kvinnor och fyra män. Båda grupperna har åldersstegen 0, 2, 6 och 9.
Samma grundfärg används för att visa hur de olika källorna påverkar hudens struktur.
Under lampan är omgivningsljuset och solen sänkta till 17 procent.

![Dator i dagsljus](desktop-day.png)
![Dator under en varm lampa](desktop-lamp.png)
![Lågminne i dagsljus](phone-day.png)
![Lågminne under en varm lampa](phone-lamp.png)

Kön och ålder avgör vilken rad och åldersgrupp som används. För yngre figurer väljer
kroppsbyggnad och ansiktsreglage en av två källor. I alla åldrar styr de också
spegelvändning och detaljernas styrka. Utan sparat kroppsval kommer byggnaden
som tidigare från namnet. Hudton påverkar varken detta val eller huvudformen.

## Hudtoner och reglage

Samma huvud och samma detaljfält med tre av spelets hudtoner, från ljust till mörkt.
De övriga palettvalen kontrolleras i kod. Provet jämför positioner och texturkoordinater
för alla toner och båda upplösningarna.

![Dator, tre hudtoner](desktop-tones.png)
![Dator, tre hudtoner från sidan](desktop-side.png)
![Lågminne, tre hudtoner](phone-tones.png)

Från vänster visas grundval, fräknar och märken, smink, stubb, hög ålder, våt hud
och självskugga. Det sista provet placerar underarmens skuggvolym framför solen.
Ålderslinjer dämpar bildens kontrast där reglaget redan ritar en rynka.
Fräknar och märken läggs på med samma reglage som på det tidigare huvudet.

![Dator, hudval](desktop-options.png)
![Lågminne, hudval](phone-options.png)

Detaljen tonas bort vid öron, nacke och hals. Halsens lutning bestämmer normalerna i
överlappet. Den vanliga halsens egenljus stängs av där när det nya huvudet visas
så att mörk hud behåller sin ton. Provet växlar dräkt och kontrollerar att både hals
och huvud återställs och att Olofs porträtt ligger kvar.

![Dator, profil](desktop-profile.png)
![Dator, bakhuvud](desktop-back.png)
![Lågminne, profil](phone-profile.png)
![Lågminne, bakhuvud](phone-back.png)

## Hämtning och bildtid

| Version | Hudbild i byte | Huvud totalt i byte | Trianglar | Ritanrop | Median i ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dator | 113 898 | 265 626 | 161 200 | 32 | 961,25 |
| Lågminne | 32 096 | 137 166 | 133 104 | 32 | 722,25 |

[Samtliga mätvärden](result.json) kommer från samma åtta figurer och mätkod som
[i #3396](../3396/result.json). Totalt räknas modellerna, hudbilden och de två
huvudmodulernas svarskroppar på lokal HTTP-server. Varje bild hämtas en gång
per sida oavsett hur många figurer som visas. Antalet ritanrop och trianglar är
oförändrat sedan #3396. Tiderna gäller Chromium med SwiftShader i en isolerad scen,
640 × 216 pixlar, med fyra uppvärmningsbilder och 16 mätbilder med synkron avläsning.
Lågminnesprovet kördes på samma dator. Värdens belastning varierar, så mätningarna
säger inget säkert om en fysisk telefon eller om bildtiden i hela spelet.

## Upprepa

Se [källor, licenser och reproducerbart bygge](../../../models/ATTRIBUTION.md#huddetaljer-på-avatarhuvuden).
Kör en lokal server från roten med `python3 -m http.server 8397 --bind 127.0.0.1`.
Three.js ska finnas i `node_modules`. Sätt `PLAYWRIGHT_MODULE` vid extern installation.

```sh
node tools/avatarheads3396.test.mjs
node tools/avatarheads3397.test.mjs
node --test --test-concurrency=1 tools/avatar{age,beard,light,makeup,selfshadow,skintone,skinvar,stubble,weather}test.mjs
BROWSERTEST_MEM=1500M tools/browsertest.sh node tools/avatarheads3397.cjs http://127.0.0.1:8397 /tmp/hud3397
BROWSERTEST_MEM=1500M tools/browsertest.sh node tools/olofportrait3324browser.cjs http://127.0.0.1:8397 /tmp/olof3397
```
