# Installerat Windowsprov 0.2.33, 30 december 2026

[Version 0.2.33](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.33)
kördes i den installerade testkanalen med startprogram 0.2.18. Windows godkände Authenticode för startprogrammet och dess SHA-256 stämde med det signerade testmanifestet. [Mätvärden och kontrollsummor](measurements.json).

## Fem omstarter med stängning av spelfönstret

Alla fem omstarter gav samma position som sista nätpaketet på millimetern. Första nätpositionens största vågräta skillnad mot slutfilen var 0,305 mm, inom nätets avrundning. I de fyra första fallen var x 2,875 m, i det sista 2,104 m. Tabellen visar nätets z i meter och motsvarande Y i sparfilen i centimeter.

| Sista rörelse | Fönstret stängdes efter tangentsläpp | Y i slutfilen | Sista och återläst z | Till spelbild | Mellan anslutningar |
|---|---:|---:|---:|---:|---:|
| [S 2 340 ms och vanligt autospar](sparad.jpg) | 3 303 ms | −1239,5884 | [−12,396](laddad.jpg) | 21,812 s | 22,293 s |
| [W 940 ms](aktiv.jpg) | 533 ms | −1094,8890 | [−10,949](omstart.jpg) | 20,436 s | 20,963 s |
| [S 670 ms och Esc till paus](paus.jpg) | 802 ms | −1200,7818 | [−12,008](efter-paus.jpg) | 22,017 s | 22,444 s |
| [W 590 ms](kort.jpg) | 525 ms | −1108,0775 | [−11,081](efter-kort.jpg) | 21,530 s | 21,955 s |
| [Före W 745 ms](fore-direkt.jpg), stäng direkt | 309 ms | −993,2735 | [−9,933](efter-direkt.jpg) | 25,792 s | 26,203 s |

Vid W i 940 ms låg senaste sparningen 63 ms före tangenttrycket.
Fönstret stängdes 1 538 ms efter den skrivningen, före nästa tvåsekunderssparning.
20 ms och 58 ms efter stängningsmeddelandet innehöll filen den nya positionen,
144,6994 cm från den gamla. Även vid paus och kort gång kom nästa
observerade skrivning först efter stängningsmeddelandet. I [0.2.32](../../0.2.32/windows/README.md)
försvann 148,2 cm i motsvarande gångprov. [Rättningen i #3446](../../../3446/README.md) fungerar i den installerade versionen.

Vid den femte stängningen begärdes avslut direkt efter W utan mellanliggande bild. Windows skickade meddelandet 1 173 ms efter senaste autosparningen (målet var cirka 940 ms). Den första observerade skrivningen kom 35 ms efter meddelandet. Hela förflyttningen på 114,804 cm fanns kvar.

Samtliga sex starter och avslut gav kod 0 i både spel och startprogram. Den ordinarie testprofilen låg tillfälligt utanför spelets sökväg. Efter provet återställdes den automatiskt. SHA-256 över relativa sökvägar och filernas kontrollsummor var identisk före och efter.

Samma rums-id återkom vid varje start och deltagarfilen visade en besökare och noll andra utan webbspelare.
Ingen gammal figur skymde sikten vid omstart (#3406). Fönsterramen var 1296 × 759 och spelbilden 1280 × 720.

## Styrning och ljud

En ny anonym spelare såg [kontrollerna](kontroller.jpg). Efter omstart öppnades [välkomstmenyn med Spela markerat](start.jpg).
Under [hoppet i femte körningen](hopp.jpg) steg nätets höjd från 0,033 till som mest 0,714 m och återgick till 0,033 m.
Under ett senare hopp i samma körning nådde figuren 0,732 m. Det [första hoppet](forsta-hopp.jpg) syns på bild men fångades inte av nätets mätning.

WASAPI mätte enbart spelprocessens ljud i första körningen.
I provprofilen angavs `[Audio] UnfocusedVolumeMultiplier=1.0` och spelprocessens tillfälliga sessionsvolym var 0,0001.
Högsta RMS före respektive under W i 2,13 s var 0,995 och 1,75 miljondelar. För S i 2,34 s var värdena 0,99 och 1,83.
Det visar ljudutslag under gång. Enskilda ljudkällor och högtalarna har inte provats.
## Samspel med publicerade Pages

Provet körde [publicerad klient 329a323](https://github.com/solwation/lunden-3d-apartment/commit/329a323b6)
i Chromium 156 med 960 × 540 bildpunkter. Både klienten och version.json angav innehåll `598cbad1a595`.
Delad värld och rumsanslutningar gick till en isolerad Worker. Varje webbesök öppnade en rumsanslutning och inga sidfel rapporterades.

| Riktning | Resultat | Bilder |
|---|---|---|
| Windows → webb | D i 500 ms flyttade Windowsfiguren 0,78 m i webbens vy, från x 2,88 till 2,10 m. | [Före](before.jpg) och [efter](after.jpg) |
| Webb → Windows | Webbens D flyttade Prov Webb 0,56 m. I Windows ändrades x från 2,88 till 3,44 m. | [Windows före](besok.jpg), [webben går](walk.jpg) och [Windows efter](flytt.jpg) |

Största skillnaden mellan Windows nätposition och webbens visade position var 0,59 cm.
Största skillnaden mellan webbens figur och Windows deltagarfil var 1,09 cm.
Bilderna visar en anonym grundfigur i vardera klienten. Övriga utseendeval ingick inte.

### Samma plats i båda klienterna (#3445)

Första överlappsbilden togs för tidigt. Windows deltagarfil hade fortfarande webbens startposition.
I ett separat webbesök väntade vi därför på utgående rörelsepaket och kontrollerade mottagen position innan vi godkände bilderna.

Windowsfiguren stod vid x 2,104 och z −11,081 m. Webben såg den vid x 2,10 och z −11,08 m
och placerade sin egen figur där. Windows deltagarfil bekräftade samma avrundade x och z
för Prov Webb och räknade två besökare. På webben var roten aktiv (`root.visible`),
medan `presentation.visible` var falskt. Sikten var fri i både
[Windows](overlapp.jpg) och [webben](same.jpg). Jämför med [huvudet som skymde sikten i 0.2.32](../../0.2.32/windows/overlapp.jpg).

## Så upprepas provet

1. Använd en egen tom profil för testkanalen på ett [privat skrivbord](../../crossplay/windows/README.md). Håll samma lokala Worker från `dfeb47227` igång genom alla omstarter med `LUNDEN_DEV_LOOPBACK=1 node cloudflare/dev.mjs 28149`. Logga välkomstpaket, position och stängning i den lokala WebSocket-bryggan. Håll provet borta från delad speldata.
2. Starta installerade Lunden.exe med `--channel test --manifest <lokalt signerat testmanifest> --worker http://127.0.0.1:28149/ --no-crash-reports`. Kontrollera spelprocessens sökväg, föräldraprocess och ägaren av spelfönstret före styrning. Välj Spela med Enter. På första starten stänger Enter hjälpen och pil upp markerar Spela.
3. Läs `LundenSave.sav` vid ändrad skrivtid. I format 3 ligger tre dubbelprecisionsvärden för platsen 28 byte före texten `PlaceRotation`. Jämför X och Y i centimeter med nätets x och z i meter. Nätet räknar bort kapselhöjden på den lodräta axeln.
4. Kör raderna i tabellen i ordning och lägg steg 5 före sista raden. Vid varje stängning skickas `WM_CLOSE` till spelfönstret. Låt spel och startprogram avslutas, starta på nytt direkt och tryck Enter vid Spela. Läs deltagarfilen och ta en bild före nästa steg. Använd Windows tidsstämplar för tangent, fil, fönstermeddelande och bild. Beräkna tiden mellan kopplingarna separat med serverns monotona klocka.
5. Kör [samspelsprovet](../../crossplay/web/README.md) på samma port. Före förflyttning till 2,8 m avstånd, placera webbspelaren vid den mottagna Windowspositionen med samma riktning. Vänta på ett skickat paket inom två centimeter från önskad punkt och sedan minst två sekunder och spara båda vyerna samt deltagarfilen i Windows. Gör D-rörelserna vid 2,8 m avstånd i grundprovet. Överlappskontrollen kan köras i ett separat webbesök som här. Den publicerade webben använder en tom webbläsarprofil och trafiken för delad värld och rum leds till den lokala servern.

Detta mäter en normal fönsterstängning. Tvångsavslut, strömavbrott och driftserverns svarstider ingår inte.
