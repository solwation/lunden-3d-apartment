# Tegel på avstånd i sparad Windows-karta

Unreal Engine 5.8.4, D3D12/SM6. Efter dagsljusändringen i #2424 används den sparade kartan från `33d1b7f0865af3f5e50fca901bdc12f2f1c61d05` med virtuella skuggkartor i den ordinarie provprofilen. Bildfångsten använder de konventionella mesharnas geometri tillfälligt. Webbreferensen är tagen från `87b1518bf31d1de1a88f42ff3a959acf182b11c2` i desktop Ultra. Båda använder de två arkiverade kamerorna, 1 440 × 810, 21 juni 2026 kl. 14, klart väder och släckta lampor.

Gårdskameran [1250, 2600, 562] cm använder yaw −170°, pitch −14°. Entré A [650, 2700, 162] cm använder yaw 155°, pitch 5°. En tidig entréserie hade yaw −135° och kasserades. Det kompletta omprovet läste kamerorna direkt från den äldre mätningen och bekräftade position, vinkel, bildstorlek och horisontell bildvinkel 104,5048675537° per bild.

Fyra faktiska meshslotar lästes tillbaka. Hus L, Å-husen och de två historiska murarna har tre materialinstanser med samma `M_LundenTiled`, `FilterBrick=1` och inga texturparametrar. Den äldre källtexturens BC1/BGRA8-prov gäller en annan materialuppsättning.

| Utsnitt | Fogandel, VSM | Fog L*, VSM | Tegel L*, VSM |
| --- | ---: | ---: | ---: |
| Entré A, övre vägg | 1,1399 | 1,0309 | 1,1295 |
| Hus A, gårdsfasad på avstånd | 1,1529 | 1,0424 | 1,1448 |
| Hus L, bortre gårdsfasad | 1,0080 | 1,0098 | 1,1424 |
| Hus L, gårdsfasad mellanavstånd | 0,9227 | 1,0366 | 1,0982 |
| Entré A, närbild | 1,0721 | 1,1098 | 1,0668 |
| Hus A, gårdsnärbild | 0,9776 | 1,0728 | 1,0308 |

Godkänd kvot mot webbens fasta utsnitt ligger mellan 0,90 och 1,10. Närbilderna redovisas som regressionskontroll. Uppdelningen i fog och tegel använder projektets ursprungliga Otsu-mätning på CIE L*. Kaskadskuggor gav samma tre felande avståndsutsnitt. Solens spegelbidrag till Hus L:s båda avståndsutsnitt är mätbart men avstängt skilde det högst 0,53 i hela utsnittets medel-L*. Hus A:s avståndsutsnitt och entréns övre vägg var likadana.

Det tidigare tältfiltret sänkte Hus A:s gårdsandel från 1,153 till 1,076. Samtidigt var Hus A:s tegelkvot 1,156 och båda närbildernas fog blev ljusare i den uppdelade klassen. Provets orienterade pixelintegrering lämnade närbildernas mätvärden lika och sänkte fogandelen vid entré A från 1,140 till 1,087. Hus A:s gårdsandel var 1,160 och tre avståndsutsnitt låg kvar över gränsen för teglets L*. Båda filtergraferna kompilerades, avlästes och återställdes i minnet. 5 551 sparade filer och 259 författade paket var byteidentiska.

Att blanda färgen i sRGB före avkodning gav med standardfiltret fogandelarna 0,992 vid bortre entréväggen, 0,980 vid Hus A och 0,931 vid bortre Hus L, men tegel-L* var fortfarande 1,110, 1,142 respektive 1,119. Närbildsandelen sjönk också till 0,897 och 0,859. Tältfiltret med samma färgblandning gav större tapp i båda närbilderna och ingen full avståndsträff. Första körningen avbröts efter dessa två profiler när shaderns derivatmakro expanderade till ogiltig HLSL i avståndsprofilen. Ett lokalt derivatvärde rättade kompileringsfelet i omprovet. Den skyddade filkontrollen av den avbrutna körningen gav 5 551 identiska filer och 259 paket med rätt LFS-bytes och skrivskydd.

Det rättade provet tog 20 helbilder (tidig och stabiliserad bild per kamera och läge). Avståndsstyrd sRGB-blandning med tältfiltret ändrade för lite vid entrén och lämnade gårdssidans tegel vid 1,147 för Hus A och 1,118 längst bort på Hus L. Orienterad integrering med sRGB-blandning gav 1,131 för Hus A, 1,119 längst bort på Hus L och 0,843 i fogandel vid Hus L:s mellanavstånd. Återställningen använde samma shaderhash som baslinjen. Soleffekten lästes tillbaka som 20,0 före och efter och 0,0 i kontrollens båda bilder. Hus A:s bortre utsnitt och entréns övre vägg fick identiska tegelmätvärden med solen på och av. Hus L:s bortre tegelkvot mot den belysta webbreferensen sjönk från 1,142 till 0,831 när Unreal-solen stängdes av. 5 551 sparade filer och 259 paket förblev byteidentiska.

Webbens motsvarande solprov kontrollerade verklig intensitet 3,0 och samma tid och kameror. Skillnaden i visad linjär Y när solen släcktes var vid Hus L längst bort 0,1024 för webben och 0,1050 för Unreal. Vid Hus L:s mellanavstånd var den 0,1067 respektive 0,1050. Den återstående ljusskillnaden finns därmed till största delen även utan direkt sol. Måttet är medelvärde av visad, sRGB-avkodad Y och omfattar tonkurvan. Webbreferensen med sol är JPEG medan de släckta kontrollbilderna är PNG.

Unreals SCS_BASE_COLOR ger de linjära materialvärdena som 8-bitars RGB. Sex GPU-avlästa pixelvärden stämde kanal för kanal med de sparade bytesen. Alfa från bufferten togs bort och RGB kodades med sRGB-kurvan före CIE L*-mätningen. Webbens grundfärgsprov bytte till MeshBasicMaterial med samma färgkarta, färg, sidval och UV-sampling och utan ljus eller tonmappning. Sex strålar verifierade rätt 256 × 256-karta med anisotropi 4 för Å-husytorna och 512 × 512 med anisotropi 8 för Hus L. Buffertarna isolerar grundfärgen diagnostiskt. Unreal-bufferten har en annan kantutjämning än den presenterade slutbilden.

| Avståndsutsnitt | Tegel-L* före ljus, UE/webb | Medel-Y grundfärg, UE/webb | Medel-Y med solen av, UE/webb |
| --- | ---: | ---: | ---: |
| Entré A, övre vägg | 0,9632 | 1,0834 | 1,1764 |
| Hus A, gårdsfasad på avstånd | 0,9675 | 1,0889 | 1,2235 |
| Hus L, bortre gårdsfasad | 0,9797 | 1,0065 | 1,2369 |
| Hus L, gårdsfasad mellanavstånd | 0,9205 | 0,9851 | 1,2240 |

Tegelklassen passerar alla fyra kvoter före belysning. Grundfärgens fogandel på Hus A:s gårdsfasad är 1,1072. Det talar för två separata bidrag, diffus belysning och provtagningen av fogen. Flyttningen till sRGB-blandning löste inte kombinationen. Den isolerade Windows-körningen kom tillbaka med fyra lägen, sex helbilder, 5 551 oförändrade filer och 259 paket med rätt LFS-bytes och skrivskydd.

Klar himmel enligt webbens faktiska diffusa ljusmodell och avståndsstyrt tältfilter gav sex godkända tegelutsnitt. De arton återanvända ljuskontrollerna fann samtidigt palmens blå kanal 0,871 mot webbens krav 0,90–1,10 och häckens R/B 1,171 mot 0,85–1,15. Den breda ljusändringen ströks.

I nästa prov fick de tre originalinstansernas befintliga FilterBrick-värde styra enbart materialets AO, ett ingångsvärde i den sparade diffusa passagen från #2424. Värden 0,89 och 0,92 missade minst ett avståndsutsnitt. Värdet 0,84 och samma avståndsfilter klarade alla 12 avståndsmått och sex närmått. Den sparade varianten använder shaderns Daylight och Overcast från den befintliga vädersamlingen och tonar kalibreringen från 1,0 till 0,84 vid klart dagsljus. 0,84 och filtertrösklarna är kalibreringsvärden. Sol, gemensamt diffust ljus och materialinstanser behåller sina sparade inställningar.

Den ordinarie Windows-byggaren skrev ett material och behöll 61. 5 551 filer kontrollerades. Endast M_LundenTiled ändrade bytes, SHA-256 ba3454b70d242e75ef7f88b42876eddffa22c8b267819db37e9f3a4d057a4ffd, 23 592 bytes. Samtliga 259 författade paket var skrivskyddade efter bygget.
