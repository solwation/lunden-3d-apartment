# #3396 · Ett grundhuvud för webben

`?heads` aktiverar provet och `?heads&lowmem` väljer den enklare modellen. Utan flaggan
använder vanliga figurer den tidigare geometrin och hämtar varken grundhuvudet eller dess modul.
Olof har kvar sitt eget porträtt i båda lägena.

## Samma ljus och hudton för sex olika personer

Efter Olof följer en ung man och en ung kvinna med reglagen i mitten, en äldre smal man,
en äldre kraftig kvinna, en kraftig man med bred käke och en smal kvinna med långt huvud.
Alla sex använder samma hudton. Näsan, käken, öronen och ögonens form varierar även i profil.

![Dator framifrån](desktop-front.png)
![Dator i profil](desktop-profile.png)
![Mobil framifrån](phone-front.png)
![Mobil i profil](phone-profile.png)

Från vänster efter Olof syns blinkning, blick åt sidan, tal, leende, puss och lutning.
Provet sätter rörelsernas styrvärden på var sin figur och kontrollerar både resultat och oberoende.

![Ansiktsrörelser](desktop-expression.png)

Huddetaljer och synlig färgskillnad mot halsen återstår i #3397. Den lägre upplösningen
syns särskilt runt ögon och öron. Hår, skägg, hattar och allmän aktivering hör till #3398.
Unreal följer i #3399. Promenaden i public saknar figurerna.

## Åtta figurer

Samma åtta vanliga figurer med samma utseendekoder, kamera och ljus på båda sidor om flaggan.
Trianglar och ritanrop gäller hela gruppen. Ett nytt huvud inklusive ögon, mun och bryn
kostar 9 368 trianglar på dator och 5 856 på mobil. Motsvarande riktmärken är 22 304 och 6 609.
Kropp och skelett behålls. De gamla huvudtrianglarna hoppas över vid ritning men används
fortfarande för träffar. De tre extra ritanropen per figur gäller ansikte och två rörliga ögon.

| Modell | Trianglar | Ritanrop | Nya hämtningar i byte | Median i ms |
| --- | ---: | ---: | ---: | ---: |
| Dator | 141 392 → 161 200 | 8 → 32 | 0 → 143 436 | 1 517,8 → 1 008,5 |
| Mobil | 141 392 → 133 104 | 8 → 32 | 0 → 96 778 | 1 505,8 → 1 051,2 |

[Alla mätvärden](result.json) kommer från Chromium med SwiftShader i en isolerad WebGL-scen.
Mobilraden använder samma dator med `lowmem`. Varje median bygger på 16 bilder efter
uppvärmning, 640 × 216 pixlar och synkron avläsning efter varje bild. Belastningen på värden varierar.
Tiderna kan därför inte användas för att förutsäga prestanda på en telefon eller i hela spelet.
Hämtningarna avser den nya modulens och modellens svarskroppar på lokal HTTP-server,
en gång per sida för alla figurer. Äldre webbläsare utan inbyggd gzip-uppackning hämtar
dessutom Three.js-modulen fflate (89 384 byte lokalt).

## Upprepa

Se [källor och modellbygge](../../../models/ATTRIBUTION.md#gemensamma-avatarhuvuden).
`tools/avatarheads3396.test.mjs` kontrollerar bland annat att man (0) och kvinna (1)
får rätt mått för ögon, näsa och bredd från hm08, att åldersblandningen blir linjär
och att hudtonen saknar betydelse för formen. Båda kodformaten, reglagens ändlägen och
båda upplösningarna ingår.

Kör en lokal server från roten med `python3 -m http.server 8396 --bind 127.0.0.1`.
Three.js ska finnas i `node_modules`. Sätt `PLAYWRIGHT_MODULE` vid extern installation.

```sh
node tools/avatarheads3396.test.mjs
node tools/olofnametest.mjs
node tools/modelurltest.mjs
python3 tools/modelpackagingtest.py /tmp/heads3396/site
BROWSERTEST_MEM=1500M tools/browsertest.sh node tools/avatarheads3396.cjs http://127.0.0.1:8396 /tmp/heads3396
BROWSERTEST_MEM=1500M tools/browsertest.sh node tools/olofportrait3324browser.cjs http://127.0.0.1:8396
```
