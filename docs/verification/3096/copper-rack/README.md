# Kökslampornas koppar och flaskorna vid Bestå · #3096

Fem par bilder av L1007 i klart väder den 15 juli kl. 14, 1280 × 720.
Samma ögonpunkt, riktning och vertikala bildvinkel (72°) i Chromium och Windows PIE.
Skärmarna och stället hör till denna lägenhet. Inga ändringar på webben eller i övriga hus.

| Vy | Webb | Windows |
| --- | --- | --- |
| Släckt över köksbordet | [Framifrån](pendants-web.png) | [Framifrån](pendants-unreal.png) |
| Skärmarna mot fönstret | [Sned vy](oblique-web.png) | [Sned vy](oblique-unreal.png) |
| Tänt över köksbordet | [Framifrån](switched-web.png) | [Framifrån](switched-unreal.png) |
| Samtliga flaskor vid Bestå | [Översikt](rack-full-web.png) | [Översikt](rack-full-unreal.png) |
| Flaskor med etiketter | [Närbild](rack-web.png) | [Närbild](rack-unreal.png) |

## Köket · #2758

#3423 vände de vita insidorna inåt. Kvar på utsidan var ett matt intryck.
Webbens tre skärmar använder samma målade rum som Silvia i vardagsrummet.
glTF överför kopparns färg, metallhalt och grovlek, men saknar den filtrerade miljökartan.
Windows använder nu Silvias befintliga materialgraf och samma filtrerade karta från
`site.patioGlass.environment`. Varje armatur har en egen mottagare med etiketter för
sin lampbrytare och utsida. Köket behåller `std_c8845e_r22_m90`, insidorna sin vända
geometri och fruktskålen sitt tvåsidiga material. Reflektionens styrka följer dagsljus,
lampans läge och strömmen. Liksom för Silvia korrigerar grafen även för skillnaden
i exponering mellan motorerna. Köket får 35 % av Silvias förstärkning eftersom
samma nivå gav för ljus koppar i det direkta fönsterljuset.

Mätningarna använder medianen per färgkanal i PNG-bilderna. Origo är övre vänstra
hörnet, första pixeln (0, 0). De släckta skärmarnas provytor är 60 × 55 px, med
övre vänstra hörnet vid (351, 380), (610, 300) och (869, 380).

| x (px) | Webb | Windows före | Windows efter |
| --- | --- | --- | --- |
| 381 | 223, 138, 87 | 203, 119, 63 | 239, 147, 92 |
| 640 | 224, 138, 87 | 193, 112, 55 | 235, 143, 86 |
| 899 | 232, 144, 92 | 183, 106, 50 | 231, 141, 86 |

Medelvärdet av de nio absoluta avvikelserna från webben föll från 31,2 till 6,3
på skalan 0–255. Förevärdena i båda tabellerna kommer från grundmaterialen
i samma spelprov med identisk geometri. Den mörka reflexen nedtill på skärmarna
syns nu även snett från sidan. Den smala, ljusa fönsterreflexen är fortfarande
svagare i Windows. Tända sidolampor får också varsin extra ljuspunkt.

## Vinstället · #2574

Jämför med [de nya flaskorna efter #3438](../../3438/after/desktop-rack.png).
Vyn nära flaskorna använder samma kamera. Översikten visar alla åtta flaskorna.
Glaset avläses på flaskkroppen för sig, vid sidan av etikett och folie.

Kropparna använder sju olika material. Flaska 18 och 24 delar `std_101a11_r8_m12_a90`.
Alla åtta ligger på `M_LundenGltfSurfaceForward` (#2459). Materialen i glTF har
0,90 i opacitet och den gröna grundfärgen finns kvar även i Windows. Det röda vinet
och den ljusare champagnefärgen bakom glaset syns olika starkt i de två motorerna.
Windows använder nu lokala materialkopior med ändrad opacitet för dessa kroppar.
Grundfärg, metallhalt, grovlek, vätska, kork, etikett och folie behåller sina källvärden.
Övriga objekt använder sina tidigare material.

Vi mätte även samma glas med opaciteten 0,97, 0,98, 0,99, 0,995 och 1,0.
På den övre champagneflaskan gav 0,97 fortfarande fler röda än gröna steg
(24, 22, 1). Vid 0,995 tog det mörka glaset över för mycket (7, 12, 0).
För champagne valde vi därför 0,985 och för det redan mörka vinet 0,94.

Provytan i översikten är 13 × 13 px centrerad vid x = 633. Tabellen följer
flaskorna uppifrån och ned. Varje mätvärde anger medianen i rött, grönt och blått.

| y (px) | Webb | Windows före | Windows efter |
| --- | --- | --- | --- |
| 108 | 6, 16, 1 | 10, 16, 1 | 7, 17, 1 |
| 192 | 6, 13, 1 | 9, 13, 1 | 6, 13, 1 |
| 270 | 21, 26, 4 | 48, 38, 2 | 15, 16, 0 |
| 355 | 7, 16, 1 | 8, 12, 1 | 5, 12, 1 |
| 435 | 11, 23, 2 | 10, 16, 1 | 7, 16, 1 |
| 518 | 10, 22, 2 | 8, 14, 1 | 5, 15, 1 |
| 595 | 26, 32, 6 | 47, 38, 2 | 15, 16, 0 |
| 681 | 10, 22, 2 | 7, 12, 1 | 4, 13, 1 |

Alla åtta mätpunkterna har nu mer grönt än rött. De sex vinflaskorna var redan
gröna. Champagneflaskorna vid y = 270 och 595 tappade sitt bruna stick men är
fortfarande mörkare än på webben. Glas och folie har svagare blänk i Windows
och etiketterna skiljer i skärpa och ljushet.

Även bakgrunden skiljer i paren ovan. Vid stället syns skillnader i väggfärg,
läslampans glans och flaskan till vänster. I köket skiljer väggljus, dörr- och
skåpskonturer, golv, stol, tavlor, klocka och kalender vid vänster bildkant.
I snedvyn skiljer även gardin, mätaren på fönsterbrädan, växt, gårdsfigur,
fasad och träd. Vyerna under #3096 visar var fortsatt jämförelse behövs.

## Genomförande och avgränsning

* Node 24, `silvia-export.test.mjs`, `check-export.mjs` (52 filer, 5 275 noder,
  593 källor), `changelogtest.cjs` (22/22) och `check-import.test.mjs` (11 godkända,
  två PowerShell-prov hoppades över i WSL). Stämpeln för glaset överensstämde i
  Python och Node och påverkade bara L1007.
* Den äldre provnivån hade samma glaskulörer men annan geometri för flaskorna och
  felvända insidor på skärmarna. Slutprovet använder därför en ny, isolerad
  L1007-import av `l1007.glb` (SHA-256 börjar med `5240efa238ff`).
  Windows UE 5.8.4 körde `import_world.import_zone` med befintliga gemensamma
  material, öppnade om kartan och kontrollerade 3 171 paket, 327 id:n, 54
  kollisionslådor, tvåsidighet, texturer med mipnivåer, skuggor och glas.
  Alla åtta glas behöll grundfärg och genomskinligt material efter omläsningen.
* Första PIE-provet efter importen hittade ändå den gamla flaskan. Den spelbara
  interaktionskartan är en separat kopia. I det provet hade bara källkartan bytts
  ut. När den äldre kopian öppnades saknades dessutom tre äldre resurser på
  övervåningen för säng, dagbädd och fönster.
* I nästa försök kopierades den nya `Level_l1007` till
  `Level_l1007_interaction` utan att lägga tillbaka interaktioner. Lampornas
  och flaskornas kontroller gick igenom. Automationsprovet underkändes eftersom
  handen, ugnen, hällen, diskmaskinen och tvätten sökte delar i den ofullständiga
  nivån. Det här försöket användes för att mäta opacitet.
* I den sparade byggkopian av Windows 0.2.33 fanns samma skillnad mellan kartorna.
  Källnivån innehöll alla 48 flaskdelarna från #3438. Interaktionsnivån hade 38.
  För att upprepa räkningen, kör följande på respektive umap-fil.

```sh
strings "$f" | grep -E '^furn_living_(wine|champagne)_[0-9]+__[0-9]+$' | sort -u | wc -l
```

Spelprovet kräver nu att alla 48 delar har unika träffar i den laddade världen
(`LUNDEN_BOTTLE_PARTS 48`). Uppföljning av synken finns i #3456.

### Ombyggd spelkarta

För en ny kontroll med #3456 användes hela interaktionsbygget. En första
körning avbröts när täcket på övervåningen refererade till en äldre materialnyckel
(`t4313454f0f`). Den färska exporten och den nya importen använder `tc9ed8319f2`.
Vi kombinerade de fullständiga mätningarna i provkopian med den färska exportens
`interaction.furnitureMaterials.upholstery`, `interaction.furnitureMaterials.curtains`
och `site.kitchenReflection`. Silvias data och `site.patioGlass` var identiska.

`build_interaction` byggde om bland annat tio slagdörrar, sex fönsterbågar, tretton
brytare och sex kranar i L1007. Före ombyggnaden hade spelkartan 38 flaskdelar
(SHA-256 börjar med `be48a428499a`). Efteråt hade den 48 (`1714d3ec4c6c`,
före tillägg av belysningslager). Inga ändringar gjordes i utgåvans filer.

För gardinerna behövdes även den färska exportens `furnishing.curtains`
eftersom den gamla kopian saknade rätt material för `f-curtain-bedroom1`.
Vi behöll fasadens `windowSpill` från #3095. Efter väderbygget följde sex
gardiner, fem skåpbelysningar och 1 494 ytskuggor. `build_silvia` rapporterade
först `bound` och vid återkontroll `unchanged`.

Windows PIE i L_Lunden med grafik godkände 1/1 prov, inklusive 48 unika
flaskdelar, åtta glaskroppar och sju bilder. Kökslampans `switched` följde
0 → 1 → 0 medan Silvia låg kvar på 0. Automation varnade för uteblivna
nätanslutningar till Googles anslutningskontroll och Epic. Detta var ett
riktat editorprov. Ingen ny utgåva byggdes.

## Omprov

1. Kör `node tools/unreal-engine/tests/silvia-export.test.mjs` och exportera L1007.
   Kontrollera att `site.kitchenReflection` pekar på `light_kopparlamporna_l0_x350_z141__1`
   och `room_kok-matplats_l0_x350_z141`. Synka Windowsprojektet med färsk export.
2. Kör `bash tools/browsertest.sh node tools/unreal-engine/tests/copper-rack-web.cjs /tmp/copper --originals`
   från projektroten med Playwright och Chromium. Kopiera `poses.json` från resultatet
   till `unreal/Lunden/Saved/SurfaceViews2362/`. Klarväder 15 juli kl. 14, 1280 × 720.
3. Kör `test_surface_views.py` i Windows med `-WithRhi` och kontrollera loggens
   `LUNDEN_BOTTLE` och `LUNDEN_REFLECTION`. Med `--originals` tillkommer två bilder
   där provet tillfälligt återanvänder modellens grundmaterial i slutet av PIE.
   Vid jämförelse med en äldre nivå utan
   köksreflex används `"copperRack": "before"` i samma kamerafil.
