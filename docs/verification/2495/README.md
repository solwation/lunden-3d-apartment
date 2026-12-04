# #2495. Kameraexponering i garaget

Windows UE 5.8.4 med D3D12 på Hög (VSM och TSR). Provet körde ordinarie `L_Lunden` med en syntetisk lokal profil, dolt och tyst. PNG-originalen är 640 × 360 från en viewport på 1142 × 640. Dag- och kvällsbilden har samma kamera och spelprofil som den tidigare kontrollen. Webbkolumnen använder de publicerade originalen från [#2404](https://github.com/solwation/lunden-3d-apartment/issues/2404).

| Vy | Webb #2404 | Windows före | Windows efter |
| --- | --- | --- | --- |
| 21 juni kl. 14 | [JPG](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/662b47bbfb8837e1951559ea33b18fe849ef0ccd/docs/verification/2404/web-parked-garage-day.jpg) | [PNG](stock/parked-garage-day.png) | [PNG](product/parked-garage-day.png) |
| 21 juni kl. 22 | [JPG](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/662b47bbfb8837e1951559ea33b18fe849ef0ccd/docs/verification/2404/web-parked-garage-night.jpg) | [PNG](stock/parked-garage-night.png) | [PNG](product/parked-garage-night.png) |
| START | | [PNG](stock/start-day.png) | [PNG](product/start-day.png) |
| Vardagsrummet | | [PNG](stock/living-room-day.png) | [PNG](product/living-room-day.png) |

## Garage och passage

Alla tio låsta fält klarade de tidigare Y-gränserna 0,8–1,25 och de tre RGB-gränserna 0,9–1,1. På dagen låg gamla Unreal på 1,459–1,664 gånger webbens luminans. Produktprovet gav 0,971–0,999 på dagen och 0,976–1,003 på kvällen. Exponeringen relativt mulet basvärde ändrades från 1,50 till 1,04000 på dagen och från 1,06226 till 1,00498 på kvällen. Orörda helbilder visar cyklarnas färger, synliga ekrar, väggarnas blå band och den mjuka övergången på väggen. [Mätningar](garage-and-control-metrics.json)

Från båda sidor av rampen gav den uppmätta mittpunkten `under=0,46`. Vid garageparkeringen var värdet `0,92`; ovanför rampen på däcket och utanför vid samma källarhöjd var det `0`. Gång med ordinarie W flyttade den faktiska spelaren 100,94 cm längs rampen. Spelarplatsen under gården återöppnades med 0,00 cm avvikelse och fick tillbaka rätt exponering genom ordinarie Tick. De 1 765 native gränsproven och samtliga spelkontroller passerade. [Spelkvitto](production-play.json) · [Automation](automation-index.json)

## Kontrollbilder

START och vardagsrummet behöll `under=0`, exponeringsbias −1,965037465 och samma fem värden för fönsterljus, skymning och ström. De hela före-/efterbilderna skiljer i genomsnitt 0,436 respektive 0,491 steg per åttabitarskanal. Signerade kanalmedel håller sig inom ±0,005 steg. START har nio pixlar med minst 25 stegs skillnad. Den största avvikelsen, 42 vid `(61,266)`, ligger på den tunna kanten mellan markytorna och varierar även mellan två bilder från samma produktpaket. Vardagsrummet har sju sådana pixlar. Den största avvikelsen, 36 vid `(229,139)`, ligger på en tunn detalj i mittfönstret. Samma pixel varierade 46 steg mellan två körningar med samma produktpaket. De lokala skillnaderna återkommer mellan enskilda frames med samma exponering. [Kontrollmätning](control-repeat-metrics.json) · [Upprepad START](repeat-controls/start-day.png) · [Upprepat vardagsrum](repeat-controls/living-room-day.png)

## Bygge och härkomst

Webbens byggda `GARAGE.rects` ger 109 rektanglar med slutna plangränser. De faktiskt monterade trapphusen L/A/B/C ger 3/3/6/6 höjdberoende lådor med öppna övre gränser och källans exakta nedre gränser. Foten måste ligga strikt under −150 cm. Över 7 m från garageinfarten når garagevikten högst 0,92. Ordinarie Tick använder faktiskt bildsteg, `min(1, dt × 4)` och snap innanför 0,001. Den existerande `StepSurface.FeetLocation` hittar den lokala spelarens riktiga fotposition. Den lokala vikten styr `Exposure.BlendWeight` i den icke-replikerade Sky-aktorn. Delade källor för fönsterljus, moln, sol och lampor fortsätter använda den tidigare ljuskurvan. Källprovet jämförde 197 274 beslut med webbens existerande funktioner.

Den privata testexporten lade enbart garagefältet från produktens exportfunktion på det officiella fulla exportunderlaget. Samtliga 23 GLB var byteexakta. Den härledda donorns globala emissive-stämpel avviker från den officiella exporten, och donorns L1007-material har den separat verifierade semantiskt identiska interna UUID-varianten. Den lokala grinden omfattar den avgränsade stock Lighting-byggnaden, kall återöppning, stock `compose_world --check`, ordinarie spel och två fulla omgångar filverifiering. Den kanoniska fulla exporten och CI följer integrationen. Den historiska Linux SM5 CPU-mätningen hör till #2404. Det nya spelkvittot gäller Windows UE 5.8.4 PIE på Hög. [Testexport](test-export-provenance.json) · [Paketscope](package-scope.json)

Sky-paketet `76376af44a3f17985c021199e8c0282df5a26fadb2a7779e61cefa0f4f8fca54` är det enda versionerade binärpaketet som förändrades. Den privata byggnaden uppdaterade även den genererade belysningsnivån och dess stämpel. Alla 6 976 paket och genererade filer hade exakt samma bytes vid ingång och utgång för spelprovet. Både den fristående `check-lighting.py` och `lighting-freshness.py` passerade med det faktiska versionerade LFS-objektet och den exakta mätfilen.
