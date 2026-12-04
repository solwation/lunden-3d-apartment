# Fönstrens överkanter i gården och vid entré A

Den äldre Linuxbilden och det äldre Windowsprovet visar en ljus, krusig överkant ovanför Hus A:s raka karm. De ordinarie Windowsbilderna på Hög från den aktuella produktrevisionen visar en rak stående tegelrad på samma plats. Dagens Linuxprofil återstår att kontrollera.

| Fast gårdsmask | Strålar | Webb / äldre Linux / Windows Hög A1 / Windows Hög A2, ljusa neutrala pixlar |
| --- | ---: | --- |
| Hus A norr, soldatlisten över karmen | 18 | 0 / 5 / 0 / 0 |
| Hus A norr, vanligt tegel ovanför soldatlisten | 31 | 0 / 11 / 11 / 11 |
| Hus A norr, fysisk överkarm | 7 | 7 / 7 / 7 / 7 |
| Hus L väst, karm utan soldatlist | 14 | 14 / 13 / 14 / 14 |

Ljus neutral betyder G ≥ 0,80 R och linjärt Y ≥ 0,12. Gränsen används för att beskriva bildfyndet. Den äldre Linuxbilden har median RGB 111,5/72/67 och p90 Y 0,17262 på soldatlisten. Webbens värden är 93,5/56/41 och 0,06034. Båda aktuella Högbilderna ger 94,5/44/28 och 0,05517. Vanligt tegel behåller ljusa fogar även i den aktuella bilden. Motsvarande farfält i entrébilden har bara fem verkligt samplade soldatpixlar på Hus C öst, där webb, äldre Linux och båda Högbilderna ger 0/1/0/0. Lägre upplösning, annan kamera och andra skugginställningar i #2411 begränsar jämförbarheten. Dess uteplatsbild visar ändå samma fysiska Hus A-yta, med en ljus neutral träff av nio på samma list och två av elva på grannfönstrets list.

## Geometri och atlas

Den tydligaste ytan i gårdsbilden är Hus A:s norrfasad vid webbkoordinat z=28,80 m. Karmen slutar på y=5,30 m. Soldatlisten för x=0,30–1,74 m ligger på y=5,31–5,49 m, 15 mm framför fasaden. Strålen från pixel (470,274) träffar listen vid (0,94397, 5,46330, 28,785) m, med normal (0,0,−1) och UV (0,54874, 0,13627). Pixel (470,283) träffar den separata fysiska överkarmen. Den ljusa vågformen framträder inom den plana tegelytan. Karmen är rak i källgeometrin och förblir vit på sin egen träff.

`kvarteret.glb` innehåller A/B/C:s plana soldatmesh `mesh_l0_xm3059_z3498_y605` och den inbäddade 256 × 320-atlasen `site-opening-soldiers`. Det avgränsade materialet `std_ffffff_r60_m0_tex_site_opening_soldiers` behålls vid import enligt #2425. Meshens källflagga stänger av dess eget skuggkastande. Bakomliggande tegel och separat karm är skuggkastande arkitekturgeometri. Hus L:s egen GLB innehåller ingen soldatlist. Den aktuella exporten har källnyckeln `b21f885ef5f7e5a845c56157d64590dffced912715e985b5c4107201761ade4e` och `kvarteret.glb` har SHA-256 `3ff4415645402f8f047c23cf44fa372f9668a9d305082f238a20fe5d6fbeba86`. Hög-originalen använder samma byggda produktväg som `2cde1d77c400c64c589b268ceb9359a3517c446d`. [Råa Högbilder och kamerakvitto](../2497/README.md)

## Historiska grafikprofiler

Den publicerade Linuxkörningen använde Vulkan SM5, CPU-rendering, FXAA, avstängd Nanite och Lumen samt dokumenterade konventionella skuggor med 1 024 upplösning och tre kaskader. Mätfilen sparade ingen direkt VSM-avläsning. Windowsrapporten #2411 visar en separat äldre 640 × 360-bild med D3D12 och Nanite tillfälligt avstängd. Rapporten anger konventionella skuggor och har ingen direkt VSM-avläsning i just den körningen. Ett separat dokumenterat grundprov i samma arbete läser VSM=0 direkt. De aktuella fönsterbilderna använder D3D12 SM6, Hög, TSR, Nanite och VSM=1. Skuggmetoden är en verklig profilskillnad. Renderingen, andra inställningar och produktrevisionerna ger ingen isolerad historisk förklaring. [Linux- och webboriginal](https://github.com/solwation/lunden-3d-apartment/blob/77bd732779c90ffa4fe20b5e7dd704f4fe1beeae/docs/verification/2428/README.md) [Windowsrapporten #2411](https://github.com/solwation/lunden-3d-apartment/blob/5cacdc2644621972eb494af9dbd865717b014e16/docs/verification/2411/windows-saved-map/README.md) [Pinnade råbilders SHA-256](measurements/external-image-sha256.json)

## Windowsprov med en ändrad skugginställning

UE 5.8.4 renderade sju fulla 1440 × 810 PNG via den riktiga spelvyn i D3D12 SM6 och Hög. Entré A låg vid (650, 2700, 162) cm med yaw 155° och pitch 5°. Gårdskameran låg vid (1250, 2600, 562) cm med yaw −170° och pitch −14°. Horisontell bildvinkel var 104,5048676°. Spelvärlden stod på 21 juni 2026 kl. 14, med klart väder och släckta lokala lampor. Bildparen behöll samma geometri, material, ljus, TSR, Lumen och Nanite. VSM växlade från 1 genom 0 tillbaka till 1. Det sparade materialet band den 256 × 320 stora sRGB-atlasen i alla tre led. [Kameror, grafik och objektbindningar](native/capture.json)

| Vy | A1, VSM | B, konventionell | A2, VSM återställd |
| --- | --- | --- | --- |
| Gård | [Original](native/courtyard-a1.png) | [Original](native/courtyard-b.png) | [Original](native/courtyard-a2.png) |
| Entré A | [Original](native/entrance-a-a1.png) | [Original](native/entrance-a-b.png) | [Original](native/entrance-a-a2.png) |

Att B faktiskt renderade konventionell solskugga kontrollerades genom att tillfälligt stänga av enbart den riktiga Sun-komponentens skuggkastning i en sjunde bild. På den skuggade plattgången gick medianen för linjärt Y från 0,42413 till 0,82093 (+0,39680 över 3 392 pixlar). Samma plattmaterial på den solbelysta kontrollen låg kvar på 0,83445 (330 pixlar). Konventionell skuggning var aktiverad i projektet, med `r.ShadowQuality=5`, kaskadtak 10, maxupplösning 2 048 och stock solräckvidd 40 000 cm. Solkomponenten återställdes innan A2. [Original med enbart solskuggan av](native/courtyard-b-aux-sun-shadow-off.png) [Källans strålträffar för plattorna](measurements/paving-rays.json)

| Gårdsmask | A1 | B | A2 |
| --- | ---: | ---: | ---: |
| 18 listpixlar, ljusa neutrala | 0 | 0 | 0 |
| Listens median linjärt Y | 0,04907 | 0,05469 | 0,04837 |
| Listens p90 linjärt Y | 0,06973 | 0,07378 | 0,09088 |
| 31 pixlar på vanligt tegel, ljusa neutrala | 11 | 11 | 11 |
| 7 pixlar på Hus A:s fysiska karm, ljusa neutrala | 7 | 7 | 7 |
| 14 pixlar på Hus L:s karm, ljusa neutrala | 14 | 14 | 14 |

Bilderna visar en rak stående tegelrad även i B. B ger 0 nya ljusa neutrala pixlar och p90-skillnader +0,00404 mot A1 och −0,01710 mot A2. Den förregistrerade tröskeln för en positiv reproduktion var minst tre nya pixlar och minst +0,045 p90 mot båda A, tillsammans med den synliga vågformen. A1/A2 klarade antalsgrinden, median Y och de fysiska karmkontrollerna. Återställningens p90 skilde 0,02114 och överskred gränsen 0,012. B:s solskugga är därmed verifierad i spelvyn. Den avgränsade jämförelsen ger inget stabilt kausalt avgörande om vågformen. Både dagens Linuxprofil och egentlig vinkel-/avståndstäckning för Hus B återstår. [Förregistrerade gränser](test-plan.md) [Fullständiga mätvärden](measurements/a1-b-a2.json) [Historisk och tidigare Windows-mätning](measurements/historical-and-previous-windows.json)

## Körning och bytekontroll

Körningen använde källbas `95b3d41621ff5d34360568b08d704db7d800efc4`, före #2495:s garageexponering i `3ba001b67b59ebbf7f83ee207736fb376ea3cb20`, i egen kopia av projektet med frusen #2497-import och utan kopierad spelarprofil. 295 authored och 6 681 härledda filer verifierades, inklusive importstämplarna. Den fulla paket- och konfigurationsinventarien omfattade 6 951 paths med SHA-256 `23178e71a094c7ed313b167a22762f43d4d93e1c7487f774f7ff339777008238` före och efter. Den ordinarie 295+6 681-listan hade SHA-256 `e6ebbc64a69915771a9b8888d6ea7317e6100d0a76e40bd51fb794c55d11ab76`. Materialassetens SHA-256 var `06d68565fdcb02c4be91822cdb7007b0b8f760e19e6558c257f38800021bda3c` och texturassetens `0c2a4c5f5dba57a6060354c8af5c1e4d5267d99b3380ab02d2e724e81cbaa683`.

Den första körningen stannade före första bilden eftersom fixturens textjämförelse inkluderade Unreal-objektets tillfälliga rotationsadress. Omprovet jämförde de numeriska axlarna, positionen och skalan och behöll provets trösklar. Automation slutade 1/1 och processen exit 0. Den riktade fönsterkontrollen observerade 153 prov med HWND=0.

Kopiera provets .ps1 och kameralås till den privata projektkopians reporot och lägg Python-fixturen under `unreal/Lunden/Content/Python`. Kör .ps1 med dold PowerShell på Windows. Fixturen använder repots `viewport_capture.py`, den vanliga ingången till `L_Lunden` och en egen syntetisk lokal profil. För den reproducerbara mätningen innehåller JSON-underlagen de exakta pixelmaskerna för list, tegel och karm samt de två plattregionerna. [Körskript och låst fixture](fixture/) [SHA-256 för alla filer i detta kvitto](SHA256SUMS)
