# SKOGSGRÄNSEN-spegeln och kvällsglansen

#2490 är fortfarande öppet. Den vita lobben är reproducerad i ordinarie Windows Hög och i det historiska Linuxprovet. En osparad lokal planreflektion och en separat ändring av toningsskiktets spekularitet förklarar hur glansen uppstår. Dag- och kvällsbilderna med diagnostiken har fortfarande för mörkt glas nedanför lobben. Underlaget innehåller enbart verifieringsmaterial.

## Matchade original

Båda modellerna använder den fasta trappkameran den 21 juni 2026 kl. 14 utan lampor eller kl. 22 med alla lampor, i klart väder. Webboriginalen använder 1440×810 och Windowsoriginalen är 640×360 från spelets egen HighResShot. Kamerans 16:9-bildvinkel är densamma. Windows läste Hög, D3D12, VSM 1, TSR 4, Nanite 1 och 100 procent skärmprocent. Windows rapporterade en faktisk interaktiv viewport på 903×470 trots startens 1142×640. PNG- och JPEG-filerna är råa original.

| Tid | Webb, ordinarie spel | Windows, ordinarie spel | Windows, lokal planreflektion och toning |
| --- | --- | --- | --- |
| 14.00 | [Råbild](web-day.jpg) | [Råbild](windows-stock-day.png) | [Ordinarie toning](windows-planar-alpha-day.png) · [Lokal diagnos utan spekulär F0](windows-planar-no-spec-day.png) · [Stock återställt](windows-restored-day.png) |
| 22.00 | [Råbild](web-evening.jpg) | [Råbild](windows-stock-evening.png) | [Plan utan toning](windows-planar-evening.png) · [Ordinarie toning](windows-planar-alpha-evening.png) · [Lokal diagnos utan spekulär F0](windows-planar-no-spec-evening.png) · [Stock återställt](windows-restored-evening.png) |

Det historiska #2369-paret använder samma kvällskamera, 640×360 och Linux CPU/Vulkan SM5 med FXAA 1. Den äldre webbkvällen har annan absolut ljusnivå än det nya paret. I båda webboriginalen saknas det lilla ljusa område som syns i Linux och Windows. [Historiskt webbunderlag](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/00892a7a399fe7fa23d965fab684410e053ba199/docs/verification/2369/web-stairs-evening.jpg) · [Historiskt Linuxoriginal](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/00892a7a399fe7fa23d965fab684410e053ba199/docs/verification/2369/unreal-stairs-evening.png)

## Bildjämförelse

Mätningen projicerar ursprungliga pixelcentra från kameran mot toningens plan X=5,4805 m. Den använder samma fysiska fält i 16:9-originalen utan omsampling. Spegellokala koordinater U och V mäts från mitten med U längs världens Z och V längs världens Y. Båda fälten ligger inom radien 0,220 m och ovanför V=−0,065 m. Övre fältet använder U>−0,02 och V>0,085 m. Nedre högra fältet använder U>0,09 och V<0,055 m. sRGB avkodas till linjär Rec.709-luminans före statistik. De tunna kopparstängerna och vägggliporna under spegeln varierar med rastersampling. Kopparens bevarande bedömdes från verklig mesh- och materialbindning tillsammans med råbilden.

Kvällens stockreflex har nästan samma topp i Windows [518,202] RGB [251,225,191] och historiska Linux [518,204] [251,225,195]. Övre P90 i aktuell Windows är 0,746 mot 0,078 på aktuell webb. En [osparad avstängning av toningsskiktets synlighet](windows-tint-hidden-evening.png) lät övre median gå 0,498 → 0,215 → 0,509, medan P90 förblev 0,746 → 0,754 → 0,746. Själva toppen låg kvar och blev vitare utan tint. Den stockritade toningen bidrar till det breda området, och det underliggande glaset bär en egen smal reflex.

| Senare diagnos | Dag övre P90 | Dag nedre median | Kväll övre P90 | Kväll övre max | Kväll nedre median |
| --- | ---: | ---: | ---: | ---: | ---: |
| Aktuell webb | 0,197 | 0,203 | 0,078 | 0,089 | 0,072 |
| Windows stock | 0,589 | 0,364 | 0,746 | 0,781 | 0,086 |
| Lokal planreflektion utan toning | 0,426 | 0,085 | 0,162 | 0,295 | 0,010 |
| Samma planreflektion med vanlig Forward-toning | 0,288 | 0,030 | 0,588 | 0,645 | 0,022 |
| Samma plan och toning med lokal F0 av | 0,288 | 0,029 | 0,112 | 0,205 | 0,019 |
| Windows stock återställt | 0,589 | 0,364 | 0,746 | 0,781 | 0,085 |

Forward-provet använde samma RGBA-gradient i båda lägen. Originaltexturen har 82 alfanivåer i 77–158 av 255. Den osparade varianten hade en enda spekulär ändring i en lokal kopia av den verkliga Forward-shadern. Kvälls-P90 sjönk 0,476 mot samma plan med vanlig Forward-toning, över den förregistrerade diagnostiska gränsen på 0,10. Max sjönk 0,440. Vägg och sekretär var stabila och samma separata NISSEDAL-reflektor, kopparmaterial och lampor var oförändrade. Dagsljusets P90 var oförändrat i samma test. Provet skiljer den direkta lampglansen från toningens färg och alfa. Det mörka nedre fältet kvarstår även med den direkta glansen avstängd. [Detaljerade mätvärden och renderaravläsningar](measurements.json)

## Återstående verifiering

Webbens ordinarie reflektorval gav exakt skogsgransen vid båda tiderna på cirka 3,871 m avstånd. Capturekvittot hade held=true, så det belägger valet och det visade reflektionsläget. En faktisk omritning av render target efter tidsbytet återstår att kvittera. På webben läggs reflektorns egen #d6c2b6 via kanalvis blendOverlay på desktopvägens linjära HDR-bild före skärmens tonemapping. Den separata RGBA-toningen ligger framför. Dagens Unreal-export behåller toningstexturen men ritar dess material opakt. Windows-planvarianten i provet återanvände NISSEDAL:s klippta SceneColorHDR-väg på SKOGSGRÄNSEN-spegelns eget plan. Webbens egna reflektorfärglager ingick ännu inte.

Verifiera först en ny fysisk reflektorframe per tid i den ordinarie webbkadensen. Mät sedan samma geometriska reflektionsstrålar i den linjära render target-bilden på båda renderarna, före overlay och tonemapping, med samma klippning, kameraprojektion och rumspose. Webbens explicita färg ger som mest cirka 1,345 gånger röd radiance i sin mörka gren. Färgblandningen ensam kan därför inte förklara den uppmätta 6,9-faldiga differensen i den nedre dagsbilden och 3,8-faldiga differensen på kvällen. En produktalfa ska verifieras på just detta skikt med oförändrad global exponering, koppar och NISSEDAL. Lokalt fanns ingen Linuxeditor för en aktuell upprepning.

Det verifierade spegelunderlaget kommer från officiella fulla exporten vid 92b11c46. Arbetskopian använde det frusna #2487-underlaget för den normala spelkartan, med identiska spegelbindningar mot den officiella GLB:n. Granskningspaketet är baserat på fb3b3327. Originalfiler och SHA finns i [SHA256SUMS](SHA256SUMS).
