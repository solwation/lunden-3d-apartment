# Västväggen i vardagsrummet i L1007

Windows lägger webbens mjuka skugga där taket möter den målade väggen bakom Bestå. Källan är de två faktiska västvända mättrianglarna från `buildWallAO` och deras exporterade avstånd till taket. Skuggans styrka är 0,25 och radien 0,20 m. Färgen på väggen, lampornas egna ljusinställningar och den befintliga östväggens shader behålls.

Den ordinarie spelvyn kördes dolt i UE 5.8.4 med D3D12/SM6 och Hög med Virtual Shadow Maps, vald i spelmenyn och sparad i en syntetisk profil. Originalkameran har ögonposition `[250,820,162]` cm, yaw 97° och pitch −4°. Den andra kameran har `[465,930,162]` cm, yaw 159,676863° och pitch 14,016408°. Bildstorleken är 640 × 360 och båda har horisontellt synfält 104,504868°. För varje kamera fångades klart väder den 21 juni kl. 14 med lamporna släckta och kl. 22 med 62 lampor tända. Bara det befintliga efterbehandlingsmaterialet för väggskuggan växlades mellan de tre fångsterna per tidpunkt. Spelets övriga ljus och gardinernas djup låg kvar.

| Orörd originalserie | Före | Västväggen | Återställd |
| --- | --- | --- | --- |
| Originalvy, kl. 14 | [PNG](original-14-stock.png) | [PNG](original-14-candidate.png) | [PNG](original-14-restored.png) |
| Originalvy, kl. 22 | [PNG](original-22-stock.png) | [PNG](original-22-candidate.png) | [PNG](original-22-restored.png) |
| Andra vyn, kl. 14 | [PNG](alternate-14-stock.png) | [PNG](alternate-14-candidate.png) | [PNG](alternate-14-restored.png) |
| Andra vyn, kl. 22 | [PNG](alternate-22-stock.png) | [PNG](alternate-22-candidate.png) | [PNG](alternate-22-restored.png) |

| Mått | Kl. 14 | Kl. 22 |
| --- | ---: | ---: |
| Målvägg mot webb, originalvy, före → efter | 1,18685 → 0,91368 | 1,68827 → 1,35568 |
| Målvägg, ändring i linjär Y i andra vyn | −0,14279 | −0,03755 |
| Mål-taket, ändring i originalvyn | −0,00024 | −0,00158 |
| Mål-taket, ändring i andra vyn | −0,00736 | −0,00148 |
| Hela kontrollen ovanför Silvia, 1 232 pixlar | +0,00023 | −0,00251 |
| Ren takkontroll ovanför Silvia, 1 203 pixlar | +0,00029 | +0,00016 |
| Ändrad ljusnivåskillnad vid väggfältets nedre kant nära hörnet, gräns 0,015 | 0,01168 | 0,00435 |

Alla sju ursprungliga kontrollområden och mål-taket klarade respektive gräns i båda lägen. Återställningen var inom 0,003 linjär Y i alla mätta mål- och kontrollfält. Webbreferensen är det låsta originalutsnittet från den oförändrade webbkällan, dag via #2480 och kväll via det exakta webb-A/B-provet på `b097ee6f`. Alternativvyn verifierar faktisk väggförändring och skarv genom samma kamera före och efter, med webbinsamlingen begränsad till originalvyn.

## Kvarvarande arbete

Kvällsväggen överstiger fortfarande det övre målet 1,25× webben trots förbättringen. I det separata isoleringsprovet var den verkliga Bestå-källans bidrag vid väggen cirka 0,114 linjär Y i Unreal och 0,060 på webben. Den här deländringen behåller skåpets ljus och den globala fyllnaden. Väggens kvarvarande kvällsljus spåras i #2484. Skåpets egna spotfält spåras i #2573.

Den första kombinerade kandidaten lade också på webbens takduks-AO. Det riktiga SM6-provet läste duken med rätt gamma i 6 av 6 provgrupper, men takgränsen vid z=7,8 m skar genom en obruten takyta. Andra vyn visade en ny linjär Y-kontrast på 0,11956 dag och 0,02944 kväll i median över 446 faktiska takpar. Kandidaten ändrade också två förregistrerade dagskontroller utanför gränsen. Västväggens ensamma takterm ger takparingarnas median 0,00174/0,00071 och högsta 95-percentil 0,01264/0,00508. En källbunden lösning för själva takytan behöver följa den sammanhängande geometrin runt trappöppningen, vilket hör ihop med #2489. De närliggande glas- och gardinavvikelserna spåras i #2488 och #2560.

De gamla helbilderna visar att färgen på Silvias kronblad växlar i den äldre spelstagen. På #2482:s mask med 957 bildpunkter är stock, västmaterial och återställd stock 0,07342/0,40112/0,63777 linjär Y i dagsvyn och 0,01002/0,12905/0,00993 i kvällsvyn. Ovanför armaturen redovisas både den ursprungliga kontrollen och den rena takmasken i tabellen. Den separata #2482-fixen finns i den nya basen och verifierade samma kronbladsmask till 0,40046→0,39954 efter återställning dag och 0,13377→0,13415 kväll på sin egen stage. #2591 följer upp startvariationen. [Kopparskärmens riktade fix #2482](https://github.com/solwation/lunden-3d-apartment/issues/2482) · [Startvariation #2591](https://github.com/solwation/lunden-3d-apartment/issues/2591)

## Revisioner och kontroller

- Windows provade källrevision `dfb46a5f015d17b5d40205f96610fbf125836c82` med äldre byggd L1007-bas och den oförändrade officiella fulla #2481-importen. Den privata overlayn `f119e0a72935481b45b6c4c83dab89bf4429d6d66d89b9ef0be63a786aea2f23` är den rena projektionen av de tidigare webbläsarverifierade källtrianglarna. Den nya exportfunktionen på samma plan gav exakt samma positioner, avstånd och koefficient.
- Den dolda byggningen skrev bara `Generated/Interaction/LivingWallAO/M_LivingWallCeilingAO.uasset` till `ef6058f700a1d363dc341211acc3cb2a0d32a4b430c3d14461101d1313f7859f`. Ett nytt Unreal-processprov läste tillbaka grafen, nivåaktorns faktiska material och gardinernas djup före spelprovet. Alla 295 authored-paket, den genererade interaktionskartan `fa813f94` och de tre halo-paketen var byteidentiska genom hela körningen.
- Automation gav Success, motor- och wrapperexit 0, 12 hela PNG och ingen fallback för väggmaterialet på SM6. Den enda registrerade varningen var att spelets vanliga anslutningsprov löpte ut. Enhetstester 4/4 JavaScript och 6/6 Python. East-only shadertext verifierades byteidentisk.
- Källändringen applicerades utan förändrad patch på `05e5d74a313586703b96ee685bda014ffe3df9eb` med #2482 redan integrerat. Dess fristående bilder visar att Silvias ändring ger högst 0,00013 absolut Y-differens på väggens och takets målmasker här. Full officiell export och den ordinarie sammanslagna byggvägen verifieras på integrerad revision.
