# Interaktioner hos grannarna (#2602)

I Windows UE 5.8.4 med D3D12 användes E i L1004 och L1201 för att slå på och av rummets lampor, öppna skåp och lådor samt sätta på och stänga av kökskranen. Provet kontrollerade att lamporna i övriga rum behöll sitt läge, att den tända armaturen hade emissiv respons och att fronten nådde uppmätt öppet läge. Strålen mot mitten av lådans interaktionsvolym träffade bänkskivan. Strålen från ögonhöjd mot lådans synliga front träffade lådans interaktionsyta. Tre brytare i L1201:s allrum delade läge. [Sparat provresultat](visit-interactions-result.json)

Kvällsvyerna är tagna den 15 oktober 2026 kl. 20.00 med matchade ögonpositioner, kameralägen och 90° vågrätt synfält. Kranen är fast inredning i webbens besöksläge, medan Unreal visar den efterfrågade vatteninteraktionen. I Unreal växlade den importerade vattenaktören mellan dold, synlig och dold vid två E-tryck. Den tunna strålen har låg kontrast i helbild.

| Värld och vy | Släckt och stängt | Tänt och öppet |
| --- | --- | --- |
| L1004 webb | [Bild](l1004-web-off.png) | [Bild](l1004-web-on.png) |
| L1004 Unreal | [Bild](l1004-unreal-off.png) | [Bild](l1004-unreal-on.png) |
| L1201 webb | [Bild](l1201-web-off.png) | [Bild](l1201-web-on.png) |
| L1201 Unreal | [Bild](l1201-unreal-off.png) | [Bild](l1201-unreal-on.png) |

Den sammanslagna exporten vid `59abdf12` godkändes med 17 filer, 9 717 unika nod-ID:n och 330 källor. Alla 15 GLB-filer från lägenheternas provade bygge är byteidentiska i den sammanslagna exporten. Campus-GLB:n är också byteidentisk mot utesätesbygget. Interaktionsdata, ljusbindningar och kollisions- och vilodata matchade respektive provexport. Den sparade sky-Blueprintens signatur kontrollerades mot den nya exporten.

[Publicerade jämförelsebilder i ärendet](https://github.com/solwation/lunden-3d-apartment/issues/2602#issuecomment-7404254540). Skillnader följs i [#2605](https://github.com/solwation/lunden-3d-apartment/issues/2605) (parkett), [#2606](https://github.com/solwation/lunden-3d-apartment/issues/2606) (ljus), [#2362](https://github.com/solwation/lunden-3d-apartment/issues/2362) (metall och glas) och [#2620](https://github.com/solwation/lunden-3d-apartment/issues/2620) (ordinarie synfält).
