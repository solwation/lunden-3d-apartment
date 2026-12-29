# Geometri och webbreferens för #3399

De sex jämförelsebilderna i varje vy följer tabellens ordning från vänster
till höger, översta raden först. Kameran är ortografisk och visar 36 × 36 cm
centrerat 9,6 cm ovanför huvudbenet. Profilen ses från figurens högra sida
i webbens koordinatsystem (kamera i positiv X-riktning). Alla är 180 cm.

![Webben framifrån](web-front.png)
![Unreal framifrån](ue-front.png)
![Webben i profil](web-profile.png)
![Unreal i profil](ue-profile.png)

Unreal visar spegelfiguren på den vanliga kartan med ljuset den 15 juni
kl. 14. Webben har en jämnt belyst bakgrund. I Unreal syns hårdare skuggor
från glasögonen och ljusare hår i solen. Huden skymtar vid hårfästet
ovanför örat på de gråhåriga i profil. Figuren rör huvudet en aning under
bildtagningen.

`test_session_start_look` klarade 83 kontroller över flera spelstarter.
De sex koderna klistrades in i menyn. Spegel, sparfil och utgående
meddelande innehöll samma kod efter att webbens överflödiga reservvärde
`d` för äldre klienter tagits bort. Alla sex har redan ett uttryckligt
värde `k` för kroppsbyggnaden. Bilderna kommer från
`Saved/SessionStartLook2837/portrait-{front,profile}-{0..5}.png`,
sammanställda i ordning med tre bilder per rad, 360 × 360 pixlar per bild.

## Jämförelse av morfmål med webbens huvud

Den första posen är den unga mannen med medelbyggnad. De elva andra poserna
är morfmål. Ålder, kön och kroppsbyggnad ger samma blandningsvikter som i
`mixHead`. Varje reglage bidrar med en förskjutning mätt på webbhuvudet.
Unreal summerar förskjutningarna. Webbens beräkning innehåller även produkter
av ändringarna, så flera samtidiga reglage kan ge små avvikelser.

Tabellen jämför 4 805 hörn per huvud, inklusive ögon, ögonbryn och munhåla,
i viloläget före import. RMS är det kvadratiska medelvärdet av avstånden i
millimeter. Exporten kontrollerar att det ligger under 0,65 mm och att den
största enskilda avvikelsen är under 4,2 mm i varje fall. Hår och tillbehör
passas med webbens förskjutningskartor och ingår inte i avståndsmätningen.

| Utseendekod | RMS (mm) | Största avstånd (mm) |
|---|---:|---:|
| `381130100180c7k4y2d1` | 0,045 | 0,77 |
| `320031010180c16k3w34n14r5y5g1q30d0` | 0,416 | 1,63 |
| `073242103180c2k7w54n14r6y3q80d2` | 0,207 | 1,77 |
| `160133010180c3k5w24n24r2y6q70d1` | 0,567 | 1,70 |
| `455024100180c5k2w14n34r3g2q20d0` | 0,067 | 0,61 |
| `100260010180c6k4w84y2q100p100d1` | 0,294 | 4,04 |

## Upprepa

Kör från projektroten. Använd en lokal webbserver på den angivna adressen för
bildprovet. Utseendekoderna ligger i `tools/unreal-engine/avatar-portrait-codes.json`.

```sh
node tools/unreal-engine/avatar-parts.mjs --check --out /tmp/parts-3399
tools/browsertest.sh node tools/avatarheads3399.cjs http://127.0.0.1:8399 /tmp/web-3399
```

Porträttet har 9 368 trianglar, två materialplatser och 30 morfmål. De första
fem morfmålen är tal, leende, blinkning och blick i två riktningar. Grunden
för hårdel 092 kommer från #3398. Sammanlagt ändras 31 ordinarie delar jämfört
med webbversionen före Unreal-portningen, nummer 007–013, 017–020, 031–034,
042–051, 062 och 091–095. Kontrollsummor för varje GLB finns i
`tools/unreal-engine/avatar-parts.json`.

## Windows, Unreal Engine 5.8

`test_avatar_looks.py` kontrollerade 16 utseenden med 56 fält, 34 gränsfall,
14 kompakta koder, 32 kombinationer av kroppsform och andra reglage samt
sparning och omstart. För var och en av de sex personerna ovan kontrollerade
provet materialplatserna direkt på figuren, hudens ruta och styrka, ögonfärg,
blinkning, tal, leende och blick åt båda hållen. Rutigt reservmaterial eller
saknade morfmål ger fel. Åtta tillbehör hade vid första importen rörelser
under importörens tröskel på 0,15 mm. Exporten använder nu samma gräns.

Förarprovet `test_olof.py -WithRhi` kördes efter `build_car.py` på den
komponerade kartan. Olof hade kvar sitt eget huvud och sommarens solglasögon.
Provet följde blicken under backning, händerna i båda svängarna, två hälsningar
och en enda poäng under besöket.

![Olof genom bilrutan](driver.png)

`test_avatar_choices.py` gick igenom samtliga 51 menyval med 137 knapptryck.
Spelets ordinarie mottagare fick ett simulerat medspelarmeddelande med den
valda koden. Den egna kroppen, spegeln och medspelaren hade samma grundansikte,
hudruta, hud-, läpp- och ögonfärg, kroppsdelar och skala. Detta prov använder
ingen nätverksserver.

Kör proven med `tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_avatar_choices`
och byt sista namnet för övriga prov. Lägg till `-WithRhi` för föraren och
`test_session_start_look`. Kör `build_save.py --check` och
`build_avatar_looks.py --check` via `tools/unreal-engine/run-python.ps1`
för att kontrollera byggstämplarna.
