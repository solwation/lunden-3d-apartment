# Dagsljus i L1004 och L1201

Fönsterljuset använder samma två besöksregioner, fönsteröppningar, siktstrålar och trappöppningar som webben. Själva beräkningen går genom det befintliga Unreal-materialet för dagsljus. För en besöksregion måste både spelarkameran och ytan ligga i lägenhetens box. Strålarna bakas med dörrarnas exportläge. Webben räknar även om dem när dörrarna rör sig.

## Spelarvyer

- Windows, Unreal Editor 5.8.4 och Direct3D 12. Baslinjen hade publicerade ljuspaket, sparpaket och karta från `5216f336`. Kameran kom från spelaren som styrs i Play In Editor på `L_Lunden`. `HighResShot` sparade den riktiga spelvyn som 960 × 540 PNG.
- Webben körde Chromium med sin vanliga spelarkamera. Öga, riktning, datum, rumslampor och bildstorlek matchade. Kamerans projektion gav ändå olika utsnitt. Mätområdena lästes från motsvarande fysiska ytor i respektive bild och anges i `crops.json`. Synfältet följs i #2620.
- Klart väder den 15 oktober 2026 kl. 14.00 med rumslamporna släckta och kl. 20.00 med bara det fotograferade rummets lampor tända. Båda lamporna i L1004:s hall sitter på samma grupp i webbreferensen. Unreal körde den egna årstidskalendern för samma datum.
- Luminans Y är relativ till den sparade bildens vita. Beräkningen avkodar sRGB till linjära värden och viktar RGB med 0,2126/0,7152/0,0722. Medelvärden, median, 10:e och 90:e percentiler samt andelen helsvarta och helvita pixlar finns i `luminance.json`.
- Webben kördes även med sin fönsterljusväg avstängd, med samma bilder i övrigt. Det visar hur mycket fönsterbidraget och dess ändring av fyllnadsljuset formar kontrasterna mellan de uppmätta ytorna.

## Resultat

| Yta i dagsljus | Webb Y | Unreal före | Unreal efter |
| --- | ---: | ---: | ---: |
| L1004 hall, dörrblad | 0,730 | 0,747 | 0,690 |
| L1004 hall, skuggad vägg | 0,252 | 0,747 | 0,466 |
| L1201 hall, mellanvägg | 0,739 | 0,747 | 0,704 |
| L1201 hall, skuggad vägg | 0,370 | 0,747 | 0,466 |
| L1004 vardagsrum, mellan öppningarna | 0,744 | 0,747 | 0,705 |
| L1004 vardagsrum, sidovägg | 0,790 | 0,906 | 0,885 |
| L1004 vardagsrum, parkett | 0,579 | 0,652 | 0,672 |
| L1201 vardagsrum, mellan öppningarna | 0,859 | 0,747 | 0,844 |
| L1201 vardagsrum, vänster vägg | 0,798 | 0,747 | 0,773 |

Förhållandet mellan den ljusa och skuggade ytan i L1004:s hall gick från 1,00 till 1,48 i Unreal, mot 2,90 på webben. L1201 gick från 1,00 till 1,51, mot 2,00 på webben. Ingen av de uppmätta ytorna klippte till rent svart eller vitt. De skuggade väggarna har kvar en ljusare grundton än på webben och parketten i L1004 blev ännu något ljusare i utsnittet. Även solfältet på vardagsrummets sidovägg har en annan form. [Dagsljusets uppföljning](https://github.com/solwation/lunden-3d-apartment/issues/2635)

Efter ändringen avvek de uppmätta kvällsytorna högst 0,00004 Y från mätningen före. Vid kl. 20 var fönsterpasset av i båda motorerna. Unreal når Y 0,058 på L1004:s belysta halldörr mot webbens 0,126. I L1201:s hall når den närbelägna väggen Y 0,212 mot 0,450. Recessen i L1004 är mörk i båda versionerna och mäter 0,0034 mot 0,0009. [Kvällens rumslampor](https://github.com/solwation/lunden-3d-apartment/issues/2634)

Himlen och gården genom kvällsglaset framstår också som mörkare i Unreal. Mätningen genom glaset skiljer ännu inte själva glaset från utomhusbelysningen. Trädens och gräsets dagsljusfärg följs i #2437. [Glas och reflektioner](https://github.com/solwation/lunden-3d-apartment/issues/2362#issuecomment-7405595662)

## Kontroller

- Full export från den verkliga webbkällan. `check-export.mjs` godkände 17 filer, 9 717 noder och 330 källor. Alla 16 filer utöver mätfilen är byteidentiska. Båda besöksregionernas åtta fönstercentra matchar spelarkamerans källdata, med 32 siktstrålar per fönster. L1007:s box, siktstrålar och transmission är identiska i exporterna.
- 19 kontrakts- och källtester för fönster och reflekterat solljus passerade. D3D Shader Model 6 kompilerade materialkoden med exportens fönsterdata.
- Unreal 5.8.4 byggde och kontrollerade de sparade ljuspaketen från exporten. Kontrollen godkände bland annat de 28 befintliga funktionerna för trappljus. Bildtestet hade 9 godkända spelarvyer före och efter. Tre mätområden på två väggar och taket i L1007:s kontrollvy ändrades högst 0,00014 Y.
- Underlaget för webben och för Unreal finns i katalogerna `web/`, `unreal/` och `before/`. `native-before.json` och `native-after.json` innehåller kamerans läge, synfält, lampor och dagsljus från spelkörningen.
