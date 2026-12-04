# Ficklampan i L1007 på Windows

Öppna hallens elskåp med **E** och plocka upp ficklampan med **E**. **Vänsterklick** växlar ljuset medan lampan är vald. Webbens ficklampa har också högerklick och låter vänsterklick över ett interaktionsmål använda målet. På Windows behåller lampan vänsterklick i handen och **E** går via ordinarie interaktion. Inventarieplatserna behåller det senaste på- eller avläget och släcker ljuskäglan när lampan ligger i fickan. Använd **E** för att lägga den på en giltig yta eller lämna tillbaka den. [Webbens modell och beteende](../../../src/toys.js) · [Unreal-byggaren](../../../tools/unreal-engine/python/build_flashlight.py)

Den importerade modellen använder den riktiga linsen på materialplats 0. Den kameraföljande ljuskällan ligger 20 cm framför ögat och 15 cm lägre i världen, och riktas mot en punkt 6 m framför ögat. Den sparade spotlampan har 9 cd, 14 m räckvidd och halvkonvinklar på 13,24° respektive 24,06°. Unreal använder sin inverskvadratiska ljusavtagning. Webbens exponent är 1,6.

## Verifiering

Den fulla lokala exporten innehöll 23 filer, 10 049 ID:n och 367 källor. Exportnyckeln var `7cf48e331906b9ff596e2e541dcf2eaa0ab3b2056ce856d2e5971d7eb41f577e`. Vid jämförelse med samma avgränsade 5b-export var 2 655 befintliga L1007-noder oförändrade, fem lampnoder tillkom och samtliga fem separata stödfiler var byteidentiska. Tappvattnets fulla GLB matchade även den tidigare officiella exporten, SHA-256 `d14c2aea351c8962d5c777f8ab2fa491373b4723c181b5516f7b151ab428791a`. Sex stödfiler och 47 materialnamn skilde sig mellan den lokala exporten och den tidigare officiella körningen. De gemensamma L1007-nodernas geometri och UV var oförändrade. Kaffets stödfil matchade en ren lokal 5b-export byte för byte. [Avgränsad jämförelse](export-room.json) · [Full jämförelse](export-full.json)

Windowsprovet använde 5b-kartans sparade original och samma fulla kandidats exportfiler. L1007 och kaffet importerades och öppnades på nytt. Den härledda interaktionsnivån byggdes via ordinarie L1007-bygglogik med 5b:s sparade dörrklass. Den senare varmsynkändringen för dörrklassen hanteras i [#2701](https://github.com/solwation/lunden-3d-apartment/issues/2701). Lampans omöppning kontrollerade linsens Nanite-flagga och kartans hårda paketeringsberoenden. [Exakta originalpaket och ändrade SHA-256](packages.json)

Dold, tyst D3D12 på Windows med Unreal 5.8.4 CL 58902052 gav 28 godkända spelkontroller på ordinarie `L_Lunden`. Paket byggda med `90f4cf88` och provet i `686df2a6`. Den första vänsterklickningen släckte direkt och ytterligare 0,35 sekunders hållning ändrade varken ljuset eller senaste klicktid. Ett nytt klick efter släpp tände. Båda ficklägena, ordinarie placering och upptagning, hempositionen och normalt vänsterklick på den befintliga strömbrytaren provades. En andra PIE-start hämtade den valda ficklampan från den isolerade syntetiska sparprofilen. Automation och editor avslutade med kod 0. Automation registrerade en HTTP-timeout för editorns bakgrundskontroll `generate_204`. [Spelresultat](result.json)

| Tänd | Släckt |
| --- | --- |
| ![Tänd ficklampa lyser på hallväggen](beam-on.png) | ![Samma hall och kamera med släckt ficklampa](beam-off.png) |

Båda spelbilderna är 960 × 600 pixlar från samma kamera. Bland 102 342 jämförda pixlar mitt i bilden blev 10 297 mer än tre luminanssteg ljusare i påläget. Skillnaden vid den 95:e percentilen var +49,57 steg. HUD-bilden är det orörda 1280 × 720-originalet från `shot showui` och visar även ramarna från den dolda editorn. Samtliga tre PNG-filer passerade verifiering av CRC och bilddata. [Pixelmätning](beam-pixels.json) · [Bildhashar och CRC](images.json)

![Ficklampsikon och svensk klickhjälp i ordinarie inventarie](held-in-hall.png)

Delad synlighet för ficklampan, växlingsljudet och övrig spelacceptans i G18 följs vidare i [#2356](https://github.com/solwation/lunden-3d-apartment/issues/2356). Den officiella exporten och paketeringskontrollen hör till den sammanslagna revisionen.
