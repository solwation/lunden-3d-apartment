# Höstlöv på gångar, trottoar och asfalt (#2457)

Den sparade kartan i Windows läser samma densitetskarta, månader och lövtoner som webben. Månadsandelarna är 0,2 i september, 0,6 i oktober och 1 i november. `M_LundenTiled` använder 0,9 på exponerad beläggning, 0,55 på asfalt och 0,45 på vägmarkering. Fasta materialregler binder trottoarens tre exporterade delar. Inomhusgolvet, den skyddade portiken och cykelparkeringens plattor behåller noll. Kartans två genererade START-asfaltmaterial har 0,55. [Sparade bindningar](materials.json)

## Helbilder

Bilderna är 1440 × 810. Mätpunkterna använder samma kamera i båda apparna och klart väder kl. 14:00. Windowsbilderna läser den sparade kartan `L_Lunden` i UE 5.8.4 med D3D12/SM6 och VSM. Samma rasterläge med `r.Nanite=0` används före och efter. Både gång och trottoar har också ett separat av- och på-prov med Nanite aktivt.

| Vy | Webb | Windows |
| --- | --- | --- |
| Hus A 16 november | [Helbild](web-facade-a-11.png) | [Helbild](windows-facade-a-11.png) |
| Närbild på gångplattorna 16 november | [Helbild](web-near-walk-11.png) | [Helbild](windows-near-walk-11.png) · [Nanite](windows-nanite-near-walk-11.png) |
| Trottoar, asfalt och vägmarkering 16 november | [Helbild](web-street-crossing-11.png) | [Helbild](windows-street-crossing-11.png) · [Nanite](windows-nanite-street-crossing-11.png) |
| Höstbilder | | [Gång september](windows-walk-a-09.png), [oktober](windows-walk-a-10.png), [november](windows-walk-a-11.png) · [Gata september](windows-street-crossing-09.png), [oktober](windows-street-crossing-10.png) |
| Gatan 16 januari och 21 juni | | [Januari](windows-street-crossing-01.png) · [Juni](windows-street-crossing-06.png) |
| Hallgolvet 16 november | | [Helbild](windows-hall-tile-11.png) |

[Föreändring och kontroller med löven avstängda](https://github.com/solwation/lunden-3d-apartment/tree/31b2b79b9674d01fe9e80e29eea8c89e478052b3/docs/verification/2457/before) · [Fasta mätområden och RGB-värden](pixel-measurements.json) · [Windowsavläsningar](native-capture.json) · [Naniteavläsningar](nanite-capture.json) · [Webbavläsningar](web-capture.json) · [Webbens av- och på-prov vid gatan](web-street-capture.json)

I november lå 5 144 av webbens 5 244 lövpixlar på samma position i gångens utsnitt. Trottoarens 1 900 webbpixlar återfanns alla i Windows. På asfalten matchade 2 683 av 2 685 pixlar och på vägmarkeringen 184 av 193. En pixel räknas vid minst åtta sRGB-stegs skillnad i någon kanal mellan samma bild med och utan löv. Efter återställning var de fem mätområdena pixelidentiska i båda apparna. Hela de två Windowsbilderna återkom byte för byte.

På den fasta markytan vid Hus A gav september, oktober och november 347, 1 210 respektive 2 233 ändrade pixlar vid tre sRGB-steg. Asfalten gav 351, 1 658 och 2 776 vid åtta steg. Trottoaren gav 442, 1 176 och 1 965 vid samma gräns. I januari och juni var de granskade gångplattorna och asfalten pixelidentiska före och efter. Hallgolvet var pixelidentiskt i november. Trottoaren var lövfri i januari och juni. Medelskillnaden där var 0,45 respektive 0,66 sRGB-steg per kanal, med störst utslag runt trädskuggans kant i juni. Vägmarkeringen var också lövfri och skilde högst fyra sRGB-steg.

Nanite-provet gav 5 721 positiva lövpixlar på gångplattorna. I det dolda gatuprovet täckte gräs hela vägen och trottoaren med Nanite aktivt, och lövreglaget gav då noll utslag i trottoarens utsnitt. #2557 följer det markfelet.

## Tekniska kontroller

Källdata från den gröna exporten som användes för Windows 0.2.8 innehåller 9 446 noder i 14 zoner. Exportkontroll och lövtest passerade. Materialbygget sparade en master och åtta materialinstanser över alla ändringssteg. `build_materials.py --check` verifierade 67 sparade material. Full `sync-import.ps1` verifierade de 14 zonerna och kompositionen. Native bildproven kontrollerade faktisk kalendermånad för varje bild. Hela det skyddade paket- och exportunderlaget matchade sina SHA-256-värden före och efter bildproven. Materialtabelltestet har ett sedan tidigare rapporterat fel om webbens kranstänk i #2561.

De dolda bildprovens Nanite-geometri följs i #2547 och #2557. Gräs och trädkronor följs i #2437. Vägmarkeringens slitage och de svaga skuggorna under bänkar och pollare följs i #2571 och #2572. De befintliga procedurmaterialen använder de dokumenterade approximationerna för plattornas färg och fogar.
