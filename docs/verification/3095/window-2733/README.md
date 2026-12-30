# Fönsterljus vid Tillys skrivbord · #3095, #2733 och #2486

**Provet visar att en skuggkastande fönsterlampa ger rätt riktning.**
Skrivbordets sida mot fönstret får ljus och gaveln som vetter bort får
ljus först när Lumen är aktivt. Det återstår att ersätta det jämna ljuset
inomhus utan att förlora grundljuset utomhus. Ingen ändring i spelet.
Båda deluppgifterna står kvar.

## Varifrån kommer ljuset på gaveln?

I [fönsterpasset](../../../../tools/unreal-engine/python/build_window_light.py)
adderas `kept` och `windowLight`. Den första termen hämtar ett jämnt
himmelsljus från en kubtextur. Kl. 22 är dess basfaktor 0,95019. Den
använder ytans normal och omgivningsskuggning men saknar fönstrens
siktmask. [Strålen från gavelns mitt](../../2486/window-ray.json)
ser bara söderfönstret. Dess riktningscosinus −0,99902 ger redan
mottagarfaktorn (1 + cos)/2 = 0,00049 i den [riktade termen](../../../../tools/unreal-engine/python/window_light.py).
Den simulerade studsen har faktorn 0,6 × (2 + cos)/3 = 0,20020
före avståndsdämpning.

[Det tidigare provet](../../3096/tilly/README.md) släckte bara
`WindowAmbientFill`. Då sjönk gaveln från 0,01726 till 0,00155.
När även de två riktade styrkorna nollades i detta prov blev värdet 0.
Det dominerande bidraget kommer alltså från kubtexturen. Enbart en
snävare ljusvinkel från fönstret lämnar den termen oförändrad.
Mätvärdena gäller efter tonmappning och är inte additiva ljusflöden.

## Resultat den 30 december 2026

Kl. 22. Ljusstyrkan Y och kanalmedelvärdena gäller linjär RGB efter
sRGB-avkodning. Kvoterna mot [webben](../../2486/web.jpg) är diagnostik
enligt #2952. Den blå nivån i webbens gavel är bara 0,00114.

| Bild | Gavel | Skiva | Klaff | Kontrollvägg | Gavel R / G / B relativt webb |
| --- | ---: | ---: | ---: | ---: | --- |
| [Ordinarie](upper-floor-22-original.png) | 0,01726 | 0,03771 | 0,03017 | 0,18284 | 1,607 / 1,762 / 2,781 |
| [Utan de tre termerna](upper-floor-22-dark.png) | 0 | 0,01238 | 0,00758 | 0,04678 | 0 / 0 / 0 |
| [Lumen](upper-floor-22-lumen.png) | 0,00310 | 0,04207 | 0,02101 | 0,12737 | 0,347 / 0,291 / 0 |
| [Fönsterlampa](upper-floor-22-rect.png) | 0 | 0,01324 | 0,01245 | 0,08643 | 0 / 0 / 0 |
| [Fönsterlampa och Lumen](upper-floor-22-rectgi.png) | 0,00527 | 0,05960 | 0,04128 | 0,23695 | 0,562 / 0,509 / 0,112 |

Sedd från fönstret ökade gaveln som vetter mot söder från
[0,00402](facing-22-dark.png) till [0,03458](facing-22-rect.png)
med direktljus. På väggen mittemot ökade Y från 0,02540 till 0,04873.
[Med Lumen](facing-22-rectgi.png) blev värdena 0,05761 och 0,13723.

I andra sovrummet gav [släckt](adjacent-22-dark.png) och
[skuggad lampa](adjacent-22-rect.png) Y = 0,032872 respektive
0,032873 på den bortre väggen. Största kanaländring var 1 av 255.
[Utan skugga](adjacent-22-rectopen.png) blev Y = 0,036808 och
14 926 av 46 200 kanalvärden ändrades mer än fem steg, som mest 13.
På golvet var motsvarande maximum 1 med skugga och 10 utan.
Provet hittar inget synligt direktljus genom skiljeväggen i dessa fält.
Det saknas ett par med Lumen på och lampan släckt respektive tänd i
grannrummet för att isolera läckage av indirekt ljus.

## Vad behöver ändras?

I [dagsprovet med 120 cd och Lumen](upper-floor-14-rectgi.png) bleknar
affischerna, väggarna blir randiga och grannfasaden mörknar jämfört
med [ordinarie ljus](upper-floor-14-original.png). Skivan går från
0,20327 till 0,30009. Även kvällsbilden visar korniga skuggkanter.
Läget är olämpligt som generell ersättning.

1. Skilj den lokala andelen dagsljus i `kept` från nattljus och ytor
   utomhus. Använd samma avgränsning för [glasets ljus](../../../../tools/unreal-engine/python/translucent_light.py).
   Nuvarande `source_range` omfattar hela bostaden. Nollning av MPC
   påverkar även utsidan. Lägg inte till lampor ovanpå dagens hela fyllnadsljus.
2. Styr öppningarnas ljus efter himmel, sol, väder och faktisk täckning
   från gardiner och persienner. Behåll skuggor och prova indirekt ljus
   separat på båda sidor om väggen. På lägsta grafikprofilen är Lumen
   avstängt och provlampan ensam ger helt svart gavel.
3. Bygg om fönstermaterialet, ljuspaketet och berörda glasmaterial
   tillsammans. Kontrollera rörelse, skuggbrus, prestanda, täckta fönster,
   natt och utsidan i spelvyn före leverans.

## Utförande

Windows, UE 5.8.4, `L_Lunden`, 21 juni 2026 kl. 22 och 14, klart, alla
lampor tända. [Scenen](scene.json) återanvänder [skrivbordskameran](../../3096/tilly/reference.json)
och mäter i samma 1 440 × 810 pixlar. I samma rum tittar `facing` från
fönstret mot norr. `adjacent` tittar mot söder i sovrummet öster om
skiljeväggen. Nanite strömmades in före mätning. Alla bilder använder
virtuella skuggkartor, spelets tidsberoende exponering och avstängda
reflektioner.

| Läge | Ljus som provades |
| --- | --- |
| original | Ordinarie fönsterpass |
| dark | Sol, lampor och övrigt befintligt ljus utan fönsterpassens tre styrkor |
| lumen | Som dark med Lumen för indirekt ljus |
| sky | Som lumen med SkyLight satt till 1 |
| rect | Som dark med en skuggkastande RectLight vid fönstret |
| rectgi | Som rect med Lumen för indirekt ljus |
| rectopen | Som rect med skuggorna avstängda enbart för den nya lampan |

Utanför `original` satte provet `WindowAmbientFill`, `WindowSkyStrength`
och `WindowSunStrength` till 0 i hela världen. Utomhus och i andra rum
försvinner då också bidrag från det gemensamma materialet. Därför jämförs
`rect` med `dark` för direktljus och `rectgi` med `lumen` för tillskottet
från fönstret med indirekt ljus på.

L1007:s söderfönster har bredd 160,98 cm och höjd 170 cm. Provlampan
har samma mått och mittpunkt [145,68, 1228, 480] cm i Unreal, 4,63 cm
utanför väggens innerliv, yaw −90°. Radie 620 cm, linjär färg
[0,82, 0,89, 1], 20 cd på kvällen och 120 cd på dagen är försöksvärden.
Ljuset följer varken det verkliga himmelsljuset eller gardinernas läge.

## Upprepa provet

Använd en separat byggkopia med importerad karta. [Provpatchen](probe.patch)
motsvarar de tillfälliga kopiorna av bildskripten i Windowsprovet.
Från roten i PowerShell, med en sökväg utan mellanslag, kör

```powershell
$probe = 'docs/verification/3095/window-2733'
git apply --check "$probe/probe.patch"
git apply "$probe/probe.patch"
$scene = (Resolve-Path "$probe/scene.json").Path
powershell.exe -NoProfile -File tools/unreal-engine/capture-streamed.ps1 $scene C:/tmp/window2733 --shadows=virtual
git apply -R "$probe/probe.patch"
```

[Resultatfilen](results.json) innehåller fält i originalpixlar och
SHA-256 för alla 22 PNG-bilder. Ett urval av bilderna ligger här.
Ta med vänster och övre kant, uteslut höger och nedre. Beräkna medel
av Y = 0,2126 R + 0,7152 G + 0,0722 B. Ordinarie kvällsbild gav samma
fyra Y-värden till sex decimaler som i #3096. Över hela bilden var den
genomsnittliga absoluta skillnaden 0,00033 steg per kanal av 255.

Källor vid `30285aa1e`. Den laddade Windowskartan använde
`Level_l1007_interaction` och `BP_LundenSky` från före julbelysningsändringen
i `56cb9b4a2`. Fönstermaterial, MPC, kubtextur och bildskript matchade
källversionen. Kvällens sol var 0 lux och dagens 20 lux. Exponeringen
var −2,462862 respektive −1,965037. 61 lampor var synliga i båda lägena.

Editorn startade med `GlobalIlluminationQuality@0`. Varje bild loggade
`r.Lumen.DiffuseIndirect.Allow` = 1 efter tillfällig aktivering.
SceneCapture valde sedan GI per bild. Alla tre kameror stabiliserades
efter 240 bildrutor med Nanite aktivt och `sg.ShadowQuality` = 3.
Två `Condition failed` loggades under motorstart. Provet avslutades med
`LUNDEN_LIGHTING_CAPTURE_OK 22 views`, `LUNDEN_STREAMED_CAPTURE_OK`,
noll Pythonfel och returkod 0.
