# Kronornas skuggor i ordinarie Windows-spelvy

Den ordinarie spelvyn i `5dba035a` återger den avsiktliga husskuggan men överskrider mättnadsgränsen för den vänstra och den högra kronan. När kronornas kastning tillfälligt stängs av i provet faller alla tre inom intervallet. Gårdsbilden visar då också att kronornas egna markskuggor försvinner. #2437 kvarstår med kravet att behålla de markskuggorna.

Provet kördes i den vanliga PIE-spelviewporten (UE 5.8.4, D3D12/SM6 och Virtual Shadow Maps) på den sparade kartan `L_Lunden`. Spelets ordinarie grafikmeny sparade Hög i en syntetisk lokal profil. Spelet bekräftade profil 3, `r.ShadowQuality=5` och `r.Shadow.Virtual.Enable=1`. I alla faser användes klart väder den 21 juni 2026 kl. 14.00, juni i vegetationskollektionen och ordinarie sol på 20 lux. De två kamerornas positioner, rotationer och 104,5049° horisontella synfält matchade den låsta vyn. Bilderna är original från spelviewporten i 640 × 360. Båda webbreferensernas SHA-256 matchade sina kontrakt. [Gräskontrakt](../contract.json), [kronkontrakt](../crown-contract.json) och [mätvärden, bildhashar och paketkontroller](measurements.json).

| Provläge | Entrégräs R/G/B mot webb | Kronmättnad vänster/mitten/höger mot webb |
| --- | --- | --- |
| Ordinarie spelvy, Hög | 0,5876 / 0,7363 / 0,5379 | 1,1931 / 1,1214 / 1,2962 |
| Kronornas kastning tillfälligt av | 0,5876 / 0,7361 / 0,5378 | 1,0436 / 1,0739 / 1,1364 |
| Återställd spelvy, Hög | 0,5877 / 0,7363 / 0,5377 | 1,1956 / 1,1216 / 1,2987 |
| Tidigare jämförelse med likvärdig sol | 1,0553 / 1,0724 / 1,0565 | — |
| Tolerans vid likvärdig belysning | 0,90–1,10 | 0,85–1,15 |

Den låsta entrégräsrutan ligger i husskuggan på Hög och i sol i webbreferensen. Skillnaden här bekräftar den avsiktliga husskuggan. Det tidigare gräsprovet under likvärdig sol uppfyller toleransen för var kanal och gräsmaterialen har samma SHA-256 i dag. Den rena provprofilens lägsta grafikläge gav också godkända gräskvoter, men spelmotorn hade då `r.ShadowQuality=0`. Det läget används som kontroll och ingår inte i acceptansbedömningen av husskuggan eller kronorna. [Användarbeslut om husskuggor och jämförbar gräsbelysning](https://github.com/solwation/lunden-3d-apartment/issues/2437#issuecomment-7345656458), [tidigare solprov](../windows-shadow-and-leaf-probes/README.md).

På Hög ändrades endast `CastShadow` i PIE för meshens 3 129 instanser med `MI_LundenLeaf`. De fyra byggnadsdelarnas skuggflaggor, riktade ljus och övriga foliage-flaggor lästes tillbaka och hölls lika. Kronornas genomsnittliga HSL-mättnad sjönk 0,0511 / 0,0173 / 0,0635 när kastningen slogs av. Återställningen avvek högst 0,0010 från basen. I samma fas steg HSL-ljusheten 0,0396 / 0,0130 / 0,0369. Stockbildens högra krona är mörkare än webbens, med genomsnittlig sRGB 41,53 / 89,44 / 34,36 mot 61,52 / 108,21 / 51,48. Inga paket sparades och SHA-256 matchade före och efter för samtliga 6 867 granskade paketfiler, inklusive 295 författade LFS-paket. Automation 1/1 och noll varningar.

Befintliga `CardTint` och `CoreTint` bygger på webbens atlasmedel och påverkar basfärgen även i sol. En osparad kopia av kronmaterialet fick därför UE:s ordinarie `Two Sided Foliage`-respons med bladens befintliga färg för genomlysning och optisk opacitet 0,25. Klippmask, palett, rörelse och all skuggkastning behölls. Den tillfälliga kopian gav kronkvoter 1,1074 / 1,0698 / 1,2427 mot 1,1950 / 1,1223 / 1,2993 i seriens ordinarie bild. Högerkronan ligger fortfarande över 1,15. Den förlåsta markskuggan under trädet ändrades +0,103 / +0,024 / +0,080 sRGB, jämfört med +41,974 / +47,566 / +27,103 när kastning stängdes av i det första provet. Entréns husskugga ändrades +0,001 / +0,020 / +0,009 sRGB. Alla 6 867 granskade paketfiler förblev byteidentiska även efter detta spelprov. [Serien med den osparade materialvarianten](receiver-sss/measurements.json).

![Gårdens skuggor med osparad Two Sided Foliage-variant](receiver-sss/receiver-sss-courtyard.png)


## Två förregistrerade mottagningsvärden

I sista serien varierade endast den osparade kronkopians optiska opacitet och originalmaterialet återställdes mellan editorprovet och utgången. Diagnosen använde ±2 sRGB per kanal för trädens markskugga och husskuggan vid entrén. En ljus lövfläck på 12 × 10 pixlar hade gräns ±3 och en mörk lövfläck i samma storlek hade ±4 sRGB per kanal. Båda kontrollfläckarna valdes från det första av/på-provet där kronkastningen hade mindre än två sRGB-stegs effekt. De fyra diagnostiska kontrollvärdena och de tre större kronutsnitten låstes före körning. Ärendets mättnadskrav gäller de större kronutsnitten. [Åtta originalbilder och mätvärden](receiver-sss-range/measurements.json).

| Provläge | Kronmättnad vänster/mitten/höger mot webb | Mörk lövfläck, ändring i R/G/B |
| --- | --- | --- |
| Ordinarie spelvy | 1,1927 / 1,1218 / 1,2970 | 0 / 0 / 0 |
| Optisk opacitet 0,10 | 1,0664 / 1,0599 / 1,1773 | +5,09 / +5,08 / +2,92 |
| Optisk opacitet 0,06 | 1,0533 / 1,0553 / 1,1491 | +5,96 / +6,01 / +3,52 |
| Återställd spelvy | 1,1942 / 1,1219 / 1,2966 | +0,04 / −0,02 / −0,02 |

Båda provvärdena bevarade den uppmätta trädskuggan på marken inom 0,109 sRGB, husskuggan inom 0,030 och den ljusa lövfläcken inom 0,467. Vid 0,06 klarade alla tre kronorna mättnadskravet, medan den mörka lövfläcken blev för ljus. Vid 0,10 föll högerkronan utanför ärendets mättnadskrav och den mörka lövfläcken utanför det diagnostiska kontrollvärdet. Den återställda vyn klarade samtliga diagnostiska kontroller. Automationen passerade 1/1 utan varningar. Samtliga 6 867 paket var fortfarande byteidentiska.

I samma mörka fläck gav webben sRGB 25,93 / 73,08 / 21,96 och Rec. 709-luma 59,36. Ordinarie Unreal låg på 23,81 / 71,48 / 19,26 och luma 57,57. Vid 0,06 blev värdena 29,77 / 77,48 / 22,78 och luma 63,39. Genomlysningen förde fläckens HSL-mättnad närmare webbens 0,5479 (från 0,5765 till 0,5463) men ljusade upp den förbi webbreferensen. Sett över hela den högra kronan är även 0,06 mörkare än webben, med HSL-ljushet 0,2748 mot 0,3131. Mättnadsmarginalen vid 0,06 var 0,00089 mot en variation på upp till 0,00393 mellan ordinarie och återställda högprofilsbilder i de två mottagningsproven. En robust produktvariant är ännu inte verifierad. [Direkt jämförelse av de två små lövfläckarna mot webben](receiver-sss-range/matched-leaf-patches.json).

En lokal extrapolation av de två provvärdena ger ungefär 1,142 för högerkronans mättnad vid 0,05. Samma UE-modell ökar den beräknade genomlysningen vid fem meter från 0,213 till 0,277. Den uppskattningen räcker för att motivera en senare diagnos, men ger ingen säkerhet om den lokala ljusheten. Nästa riktade prov bör skilja kronornas inbördes skuggning från vad som håller just den lilla fläcken mörk och upprepa den stora kronmätningen i ordinarie spelvy med bevarade markskuggor.

![Gårdens skuggor med diagnostisk optisk opacitet 0,10](receiver-sss-range/receiver-010-courtyard.png)

![Gårdens skuggor med diagnostisk optisk opacitet 0,06](receiver-sss-range/receiver-006-courtyard.png)

## Gården

![Låst webbreferens för gårdens kronor](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/cb7863f0a2d836c8a7045b3a09c793b260e5a46d/docs/verification/2325/web-courtyard.jpg)

![Ordinarie Windows-spelvy i Hög på gården](stock-courtyard.png)

![Kronornas kastning tillfälligt av i diagnosen](crown-casting-off-courtyard.png)

![Gårdens skuggor återställda](restored-courtyard.png)

## Entré A

![Låst webbreferens för entré A](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/af3294596ac7d91b518b07835119f99d1a48cf75/docs/verification/2392/web-entrance-a.jpg)

![Ordinarie Windows-spelvy med husskuggan vid entré A](stock-entrance-a.png)

[Entré A med kronornas kastning tillfälligt av](crown-casting-off-entrance-a.png) och [entré A efter återställning](restored-entrance-a.png).
