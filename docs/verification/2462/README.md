# Grillens reflexer på L1007:s uteplats

[#2462](https://github.com/solwation/lunden-3d-apartment/issues/2462) gäller klotgrillens emalj. Det grå utseendet från [#2445](https://github.com/solwation/lunden-3d-apartment/issues/2445) gick inte att återskapa på `c1dc2436`. Locket och skålen är svarta i dagens Unreal, men reflexerna är svagare än på webben. Två osparade försök isolerade var sin orsak. En lokal produktlösning med riktiga solskuggor återstår.

## Originalbilder

Samtliga original är 1440 × 810. Kameran är `patio-snowman` från #2445. Provet kördes kl. 14:00 den 15 januari respektive 21 juni 2026, i klart väder och utan snö. Den vanliga spelmenyn satte Unreal på Hög med skuggkvalitet 5, Virtual Shadow Maps och Nanite. Bilderna togs i webbläsaren respektive i dolt PIE med UE 5.8.4 och D3D12.

| Datum | Webb | Unreal före | Källa för blå reflex, osparat prov |
| --- | --- | --- | --- |
| 15 januari | [Original](web-january.jpg) | [Original](unreal-january-stock.png) | [Original](unreal-january-source-fill.png) |
| 21 juni | [Original](web-june.jpg) | [Original](unreal-june-stock.png) | [Original](unreal-june-source-fill.png) |

| 21 juni, skuggad sol | Originalbild | Lockets medelluminans, Unreal/webb | Lockets p99, Unreal |
| --- | --- | ---: | ---: |
| Sun SpecularScale 0,50 före | [Original](unreal-june-sun-050-before.png) | 0,431 | 0,135 |
| Sun SpecularScale 1,00 i provet | [Original](unreal-june-sun-100.png) | 0,990 | 0,288 |
| Sun SpecularScale 0,50 återställt | [Original](unreal-june-sun-050-restored.png) | 0,430 | 0,135 |

## Emaljens färg och reflexer

Uteplatsens verifierade GLB och den faktiska Unreal-instansen använder samma emaljfärg, roughness 0,38 och metallic 0,15. Den linjära färgmasken valde 3 024 vertices i skålen och 2 880 i locket, även med 8-bitarsavrundning. De övriga 9 036 verticesen ligger utanför masken. En exakt materialkopia och en kopia med neutral emaljgraf klarade 48 av 48 förregistrerade fotojämförelser. Ett tidigare prov med en dynamisk instans direkt från en kopierad master ändrade krombeslaget och underkändes.

**Blå fyllnadsreflex.** Webbens skuggfria nordostliga riktljus är dokumenterat i `measurements.site.sourceAmbient`. Dess GGX- och diffusa ljusbidrag återskapades osparat på emaljen med samma färg, riktning och aktuella vädervärden. Reflexens ljuscentrum hamnade vid (431,30, 465,00) i januari och (431,16, 464,86) i juni mot webbens (430,69, 465,02) och (430,68, 465,00). Medelluminansen i reflexens mätområde steg från 0,059 till 1,270 gånger webbens i januari och från 0,070 till 1,233 i juni. Hårdvarukontrollerna klarade 12 av 12. Originalmaterialet sattes tillbaka. Bildkontrollen av återställningen klarade 23 av 24. Junilockets median ändrades från 0,00125672 till 0,00132125, en skillnad på 0,00006453 mot gränsen 0,00006284. Toleransen behölls. Ett prov med smalare reflexlob sänkte junilockets medelluminans till 0,300 och underkändes.

**Varm solreflex.** En separat före–under–efter-serie med originalmaterial växlade endast den ytbelysande solens SpecularScale via den nativa settern. Avläsningarna bekräftade oförändrad riktning, ljusfärg, diffus styrka 1,0, intensitet 20 lux, solskivans vinkel, atmosfärsljus och skuggor. P99 på webben var 0,305. Skålen var fortsatt ungefär 0,692 av webbens medelluminans även när locket nådde 0,990. Återställningen klarade alla 12 förregistrerade mätningar. Källans solstyrka 0,50 är kalibrerad mot andra ytor, bland annat [broräcket](../2424/rail-sun-specular/README.md). Soltestet är ett orsakstest för det här locket.

## Acceptans

| Medelluminans, Unreal/webb | Januari lock | Januari skål | Juni lock | Juni skål |
| --- | ---: | ---: | ---: | ---: |
| Oberoende original | 0,670 | 0,787 | 0,431 | 0,692 |
| Fyllnad ×0,85 och emaljdiffus ×1,35, osparat | 1,172 | 0,936 | 0,481 | 1,013 |

Tre av fyra mätningar i kombinationsprovet ligger inom kravet 0,80–1,25. Det provet behöll originalljus och solskuggor. Den förregistrerade hårdvarutoleransen var 5 % eller 0,00004 absolut, det största av dem, på linjär medelluminans och median. Kombinationen klarade 11 av 12. Det nästan svarta junihandtagets medel var 0,00021619 före, 0,00015791 i kombinationen och 0,00014424 efter återställning. Kandidatens avvikelse mot första bilden översteg gränsen och låg inom skillnaden mellan de två originalbilderna. Återställningen klarade 22 av 24. Neutral kopia klarade 24 av 24 i samma körning.

[Alla mätvärden och mätområden](measurements.json), [ordinarie materialavläsning](stock-readback.json), [solens avlästa värden](sun-readback.json) och [SHA-256 för originalen](SHA256SUMS) följer med. Endast evidens publiceras i den här ändringen. Ärendet är öppet för en lokal lösning som behåller den verkliga skuggsignalen.
