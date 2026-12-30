# Vardagsrummets flaskor · #3438

Jämförelsen utgår från `e12312f009f5a30814e9afb5f7aedd123908cbba`.
I samma lokala scen bytte vi mellan de gamla och nya versionerna av
`bottles.js`, `furniture.js` och `foundry-mug.js`. Före- och efterbilderna
har samma kamera, juniljus och klockslag. Chromium körde utan nät med Three
r170 och SwiftShader. Telefonprovet använder en renderingsyta på 390 × 844
med motsvarande kameravinkel i höjdled. Det är ingen mätning på fysisk telefon.

| Efter ändringen | Dator 1280 × 720 | Telefonformat 390 × 844 |
| --- | --- | --- |
| Vitrinskåp | [Närbild](after/desktop-cabinet.png) | [Hylla](after/phone-cabinet.png) |
| Vinställ | [Närbild](after/desktop-rack.png) | [Alla åtta](after/phone-rack.png) |

### Modell och placering

Foundrys `bottle` bygger alla 14 i `low`. Sex grundformer ersätter de lokala
byggarna. Lunden väljer proportioner, färg, etiketter, placering och spelregler.
Flaskorna behåller höjd inklusive förslutning (261–327 mm) och glasbredd
(76–92 mm). Skuldrorna skiljer sig något från de gamla profilerna. Macallans
etikett går nu att läsa över hela bredden och vätskan i Tullamore håller
sig innanför glaset. Den korta ljusa biten under hatten är korken. Folien
täcker halsen och etiketterna följer vinflaskornas rundning.

Geometriprovet kontrollerar bland annat bottenfördjupningen, vätskan,
korkens läge samt glasets och foliens kontakt vid vinställets två stöd.
Stöden mäts mot den byggda ytan. De sex whiskyflaskorna står kvar på samma
höjd. Åtta liggande flaskor fick 0,34–0,84 mm högre axel vid stödens
anpassning. Övriga koordinater och alla 14 export-id är oförändrade.

### Spel och export

- Alla 14 gick att ta, ställa upprätt på bordet, ta igen och lämna tillbaka.
  Glasen fick 0,20 whisky, 0,45 vin respektive 0,85 champagne i fyllnadsgrad.
  Av och på med möbler återställde handen och flaskan.
- Efterprovet flyttade både BESTÅ och vinstället 10 cm i X med
  `Rearrange.apply` och sedan tillbaka. Alla 14 modell- och hempositioner
  följde möblerna i båda lägen inom 0,1 mm.
- Samtliga flaskor behöll mått och varsin etikett vid GLB-export och
  återinläsning. Spelets `exportHomeThings` gav samma `furn_living_*`-id
  som tidigare. Ny export och bildprov i Windows Unreal återstår separat.
- [Köksprov](mug/measurements.json) för alla elva koppar inklusive användning,
  disk, påfyllning och export. Värden och [närbild](mug/side.png) var
  byteidentiska med #3437. Även koppytorna i [hyllbilden](mug/shelf.png)
  och [telefonbilden](mug/phone.png) var oförändrade, med pixelvariation
  i omgivningen.

### Leveranskostnad

| Mått | Före | Efter | Skillnad |
| --- | ---: | ---: | ---: |
| Berörda JS-moduler i byte | 352 241 | 353 840 | +1 599 |
| Summan av gzip per modul, nivå 9 | 103 956 | 107 878 | +3 922 |
| Trianglar för 14 flaskor | 15 842 | 33 712 | +17 870 |
| Meshobjekt för 14 flaskor | 63 | 78 | +15 |
| Isolerad GLB i byte | 768 884 | 1 260 608 | +491 724 |

Webbkostnaden omfattar de tre värdfilerna ovan och en extra modul,
`realism-foundry-3d/bottle.js`. GLB är en separat kontrollfil. Vid ett
ritanrop per synligt meshobjekt tillkommer 15 anrop när alla flaskor syns
i ett pass. Skuggor och skymda objekt påverkar det verkliga utfallet.
[Detaljmått per flaska](after/measurements.json).

### Låsning och omprov

Med Node 24 och officiella taggar kördes Foundrys `tools/sync.js` i ordningen
`verify HOST`, `check HOST TAG`, `update HOST TAG bottle`, `verify HOST`
och `check HOST TAG bottle`. MIT-licensen och de installerade filernas
SHA-256 verifierades. Från v0.7.0 kom först v0.10.1
(`5722277586bb0e93768ca8beddb001021cd9f4ec`) med flaskor och två nya
kulörer i materialfilen. Där kördes bild- och spelproven. Slutlig låsning
är [v0.13.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.13.0)
(`b40d7c26885d2327704ed03235e9e89f874f582b`). Endast `bottle.js` ändrades
i urvalet, med stöd för formen `dash`. Alla 14 kontrollsummor för geometri,
matriser och materialinställningar stämde mellan versionerna. Etikettbilderna
skapas lokalt och kontrollerades i webbläsaren. Foundrys 40 flask- och
muggprov samt värdens 15 Node-prov gick igenom.

Kör från projektroten med Three r170 och Playwright tillgängliga.

```sh
bash tools/build-mug.sh --check
node --test tools/{bottlegeometry,mug}test.mjs
node docs/verification/3438/recipes.mjs | cmp - docs/verification/3438/recipes.sha256
bash tools/browsertest.sh node docs/verification/3438/verify.cjs /tmp/bottles
bash tools/browsertest.sh node docs/verification/3429/verify.cjs /tmp/mugs
```

Även `tools/bottletest.html` gav ALL PASS. Det räknar nu vinställets
flaskor separat från takpicknicken och använder lätt testläge. Full rendering
i det äldre provet passerade tidsgränsen 160 sekunder före den ändringen.
