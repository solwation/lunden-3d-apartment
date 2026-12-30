# Ljus vid entrén till hus C (#3095)

[Kameror och provlägen](shots.json) från #2455 med klart väder den 16 november 2026,
skymningslampor, ögonhöjd 1,62 m, vertikalt synfält 72° och 1440 × 810 pixlar.
Kameran vid C står i (−46,5, 23,2) med vridning 90° och lutning 6°.
Kontrollen vid A står i (−1, 19,1) med vridning 180° och lutning 12°.
[Mätvärdena](result.json) inkluderar vänster och övre kant i varje utsnitt.
RGB anger medelvärdet av sRGB-kanalerna. Y anger medelvärdet av linjär luminans
efter omräkning per pixel, med vikterna 0,2126, 0,7152 och 0,0722.

## Mark under fönster (#2564)

När bara `windowSpillPools` döljs i webbens kvällsvy faller Y längst till vänster
från 0,01579 till 0,00114. Gräset bredvid ligger kvar på 0,00146.
Exporten tar nu med varje öppnings trianglar och numret på rutan som styr ljuset.
De 49 ljusfläckarna följer marken i en gemensam yta med 2 940 trianglar.
Hus A har 16 fläckar, hus B 20 och hus C 13.
I Windows väljer varje triangels UV-koordinater rätt tidsintervall. Lampans nivå
beräknas med fönstrets klocka och ström, multipliceras med andelen natt och
tonas ut radiellt med webbens tio steg och opaciteten 0,32.

En stråle genom (134,728) träffar triangel 2 425 i webbens `windowSpillPools`,
vid (−50,011, 0,050, 26,699) m. Med 60 trianglar per öppning är detta index 40.
Centrum ligger vid [−4975,2625,5] cm. Öppningens tre rutor delar nyckeln
`Hus C:e:0:25.53`. Lampan tänds vid 18,27259 och släcks vid 23,43200 lokal tid
i decimaltimmar, med övergångar på 0,2 timmar centrerade kring dessa klockslag.

| Mark vid C, [93,713,175,744] | Webb Y | Windows efter Y |
| --- | --- | --- |
| 14.00 | 0,13043 | 0,13594 |
| 18.00 | 0,00116 | 0,00323 |
| 18.15 | 0,01579 | 0,01646 |
| 18.15, enbart ljusytan dold | 0,00114 | 0,00323 |
| 18.15, strömavbrott | 0,00114 | 0,00323 |
| 18.22.30 | 0,03659 | 0,03511 |
| 23.37.30 | 0,00109 | 0,00324 |

Före ändringen var Y 0,00323 i Windows kl. 18.15. Markens grundton skiljer sig
fortfarande. Gräskontrollen [350,780,388,804] ger 0,00348 i Windows både före,
efter och utan ljusytan, mot 0,00146 på webben. Kl. 14 ger gräset 0,15228 i
båda Windowsproven och 0,16531 på webben.

## Fasadtegel (#2565)

Den vanliga tegelväggen på hus A, B och C har nu `NightDiffuse` 0,65, uppskattat
från kvällsvyerna. Materialet multiplicerar andelen indirekt ljus med ett värde
som går från 1 till 0,65 i takt med att det blir mörkt. Tegelkulör, fogar och
den ordinarie justeringen av dagsljus är oförändrade. De 20 övriga instanserna
av `M_LundenTiled` har kvar nattfaktor 1.

| Tegel, RGB kl. 18.15 | Webb | Windows före | Windows efter |
| --- | --- | --- | --- |
| C vänster [462,482,527,522] | 12,65/1,06/5,84 | 15,10/3,86/0,75 | 10,30/2,29/0,26 |
| C höger [1011,481,1056,525] | 9,48/1,55/0,97 | 15,12/4,20/1,28 | 10,51/2,80/0,86 |
| A [414,425,462,475] | 9,98/1,58/0,09 | 15,08/3,62/0,66 | 10,34/2,25/0,29 |

Vid 14.00 var hela bilden från C byteidentisk före och efter ändringen. Medelvärdet
vid A var 130,97/84,30/65,28 i båda fallen, mot 131,97/80,55/62,97 på webben.
Vänster om porten på C är dagsljuset fortfarande svagare i Windows, 131,31/83,07/62,96
mot webbens 186,05/105,94/75,60. Den skillnaden omfattas inte av nattjusteringen.

Två separata webbprov visar varför det vänstra fältet är blåare.
När styrkan på riktat ljus sätts till noll före rendering går blå kanal
från 5,84 till 0,22 till vänster och från 0,97 till 0,50 till höger.
När i stället skuggmottagning stängs av ligger vänster kvar på 5,84
medan höger går upp till 7,50. Att ta bort punktlamporna eller sätta
`scene.environmentIntensity` till noll lämnar vänsterfältet oförändrat.

Kl. 18.15 ger månen det riktade ljuset. I webbens koordinater träffar strålen
genom (494,502) östra tegelfasaden på hus C i (−51,4000, 1,2884, 25,1617) m.
Från den punkten mot månen i riktning (0,719207, 0,293239, 0,629883)
träffade Three.js Raycaster i `kvarteret.glb` västra ytterväggen på hus B
(`mesh_l0_xm3059_z3497_y600`) efter 13,43 m, vid (−41,740, 5,227, 33,622).
Hus B skymmer alltså månen här. Vi behåller den skuggan i Windows enligt #2952.

## Kontroller

* Jämför [webben](web-c-18.25.png), [Windows före](before-c-18.25.png) och
  [Windows efter](after-c-18.25.png) samt motsvarande [webb](web-a-18.25.png),
  [före](before-a-18.25.png) och [efter](after-a-18.25.png) vid hus A.
* Webbens fulla scen och ett separat bygge av omgivningarna gav identiska mätdata
  för markljusen, alla 735 fönster och deras tidsschema. I Windows kompletterades
  den befintliga exporten med enbart den nya delen `site.facadeLighting.windowSpill`.
  Den övriga fasadbeskrivningen var oförändrad.
* Windows körde `build_facade.py` följt av `--check` utan ombyggnad.
  `test_facade_lighting.py` godkände 1 497 fasadytor, fyra markljusobjekt,
  fasadbelysning, pollare, två pergolor och sju tids- och strömlägen.
  Samtliga sju shaderfunktioner kompilerade även separat med DXC för `ps_6_6` och `-Ges -WX`.
* Bara `M_LundenTiled` och `MI_LundenFacadeBrickAHus` byggdes om för nattljuset.
  För asfalt och gårdstegel hoppar `tiled_graph` över `brick_ao`. Även deras
  byggstämplar behåller det tidigare dagsuttrycket, byte för byte.
* `facade-lighting.test.mjs` och `check-import.test.mjs` gav 11 godkända prov
  och två överhoppade PowerShell-prov i WSL. `test_brick_colour.py` godkändes.
  `test_materials.py` hittade 108 materialnycklar på 806 noder och ingen utan
  regel eller dokumenterat standardval i L1007 och uteplatsen.

## Upprepning

Utgångspunkt `e2012742b`. Kamerorna i [shots.json](shots.json) ger både webb- och
Windowsprovet. Använd `LUNDEN_CAPTURE_SHOTS=docs/verification/3095/entrance/shots.json`
med `tools/unreal-engine/tests/capture-web-lighting.cjs` via `tools/browsertest.sh`.
Här användes Chromium, SwiftShader, Three.js 0.170.0 och Ultra. För de extra webbproven
`directional`, `hemi` och `point` sattes enbart ljus av respektive typ till styrka 0
i `scene.traverse` precis före `renderer.render(scene, camera)` för `c-18.25`.
`shadow` satte `receiveShadow = false` i samma rundgång och `environment` satte
`scene.environmentIntensity = 0`. Varje ändring återställdes omedelbart efter bilden.

Använd samma miljövariabel för `node tools/unreal-engine/pilot-scene.mjs measurements.json scene.json`.
Kör `tools/unreal-engine/capture-streamed.ps1` med scenfil och tom utdatakatalog samt
`--shadows=virtual`. `off` döljer enbart markytan och `power` bryter den lokala strömmen
till fönstren. Klockslag i filnamn anges i decimaltimmar. `web-` avser webben och
`before-` och `after-` avser Windows. [Resultatet](result.json) inkluderar även de
mätningar som inte har helbilder i detta urval. De sparade bilderna kan mätas om från projektroten.

```sh
PYTHONPATH=tools/unreal-engine/tests python3 docs/verification/3095/entrance/compare.py docs/verification/3095/entrance/*.png
```
