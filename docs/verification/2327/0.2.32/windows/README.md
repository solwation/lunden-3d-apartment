# Installerat Windowsprov 0.2.32, 30 december 2026

Signerad testinstallation från #3439 och startprogram 0.2.18. Windows verifierade startprogrammets Authenticode-signatur som giltig och filens SHA-256 stämde med testmanifestet. [Mätvärden och kontrollsummor](measurements.json).

## Första spelaren

En ny anonym spelare fick [kontrollerna](kontroller.jpg) över välkomstmenyn. Enter stängde hjälpen. Pil upp markerade Spela och Enter startade på bollplanen. [Hopp med mellanslag](hopp.jpg) gav högst 0,732 m i rumsdata mot 0,033 m på marken. Esc öppnade pausmenyn och Esc återgick till spel. W och S flyttade spelaren framåt respektive bakåt. Efter minst tre sekunders vila [före stängning](sparad.jpg) och ny start via [välkomstmenyn](start.jpg) var [första läget](laddad.jpg) exakt det tidigare, (2,875, 0,033, −13,863) m i webbens axelordning.

För ljudmätningen användes WASAPI för enbart spelprocessen och en tillfällig sessionsvolym på 0,0001. I den nya provprofilen angavs `[Audio] UnfocusedVolumeMultiplier=1.0` för bakgrundskörning. Vid 2,13 s W och 2,34 s S steg högsta RMS från 0,96 till 1,73 respektive 1,80 miljondelar. Det visar ljudutslag under gång. Enskilda ljudkällor och upplevd ljudkvalitet bedömdes inte. Vid de korta omstarterna saknades provets Engine.ini och bakgrundsmätningen gav noll. Endast första körningen används som ljudprov.

## Snabb omstart, #3406

| Stängning via WM_CLOSE | Till ny spelbild | Mellan serverns stängning och välkomstpaket | Övriga spelare |
| --- | ---: | ---: | ---: |
| [Aktiv](aktiv.jpg) → [spel](omstart.jpg) | 25,016 s | 25,481 s | 0 |
| [Paus](paus.jpg) → [spel](efter-paus.jpg) | 24,354 s | 24,651 s | 0 |

Startprogram och spel avslutades med kod 0 i alla tre körningarna i snabbserien. I första fristående ljudprovet gick slutkoderna inte att avläsa. Mätverktyget höll därefter kvar startprogrammets processhandtag. Alla fyra anslutningarna hade samma rums-id och före webbesöket angav deltagarfilen en besökare och noll andra spelare. Ingen kvarlämnad figur skymde sikten. Vid stängning strax efter W var sista nätpositionen z = −11,737 m och första efter omstart −11,933 m, en skillnad på 19,6 cm. Omstarten från paus behöll −11,933 m.

## Samspel med publicerade Pages

[Webbprovet](../../crossplay/web/run.cjs) körde oförändrad publicerad klient `4d54187`, innehåll `f5eb275f6aee`, i Chromium 156 med 960 × 540 bildpunkter. Byggvärdena i klienten stämde med version.json. En rumsanslutning, inga sidfel.

| Kontroll | Resultat | Bilder |
| --- | --- | --- |
| Windows → webb | D i 500 ms flyttade Anonym 0,75 m i webbens rendering. | [Före](before.jpg) och [efter](after.jpg) |
| Webb → Windows | Webbens D flyttade Prov Webb 0,56 m. I Windows ändrades x från 2,88 till 3,44 m. | [Windows före](besok.jpg), [webben går](walk.jpg) och [Windows efter](flytt.jpg) |

Webbens positionsmätning jämfördes med Windows rörelsepaket och Windows mottagna deltagarfil jämfördes med webbens figurposition. Största avvikelsen var 1,09 cm. Båda figurerna hade namn och poäng i motpartens vy. Provet omfattar grundfigurer och rörelse, inte alla utseendeval.

**Observerad begränsning.** När en annan spelare faktiskt anslöt cirka sju centimeter från den sparade positionen syntes [insidan av besökarens huvud](overlapp.jpg). Båda klienterna var anslutna och deltagarfilen visade två besökare. När webbprovet placerade besökaren 2,8 m framför Windowsfiguren var sikten fri igen. Det här fallet är skilt från den ensamma omstarten i #3406.

## Upprepning och isolering

1. Använd en separat, tom Windows-testprofil och signerad installation för testkanalen. Starta en ny lokal Worker från `b9b1bba95` med `LUNDEN_DEV_LOOPBACK=1 node cloudflare/dev.mjs 28146`. Låt den leva mellan starterna. I provet loggades även välkomstpaket, position och stängningskod lokalt. Inga användarsparningar eller anslutningsnycklar ingår i underlaget.
2. Starta installerade Lunden.exe med `--channel test --manifest <lokalt signerat testmanifest> --worker http://127.0.0.1:28146/ --no-crash-reports`. Använd samma profil varje gång. Här användes [privat provskrivbord](../../crossplay/windows/README.md) med styrning anpassad till startprogrammets egen spelprocess, verifierad via sökväg och föräldraprocess. Spelytan var 1280 × 720, med fönsterram 1296 × 759.
3. Prova kontrollerna och ljudet enligt ovan. Ladda igen, gå framåt 1,34 s, stäng efter cirka en sekund och starta om direkt. Tryck Enter vid Spela. Upprepa från paus. Kontrollera rums-id och deltagarfil innan någon annan ansluter.
4. Kör [webbprovet](../../crossplay/web/README.md) med samma lokala port. När web-ready.json finns, spara deltagarfil och bild i Windows, håll D och signalera windows-moved. Efter web-moved.json, spara ännu en fil och bild och signalera windows-seen. HTTP-anrop till spelservern och rumstrafik gick till den lokala processen. Provet bedömer inte driftserverns kapacitet eller nätlatens.
5. Stäng spel och startprogram innan profilen återställs. Den ordinarie testprofilens filnamn och filinnehåll verifierades med samma SHA-256 före och efter provet.

## Tilläggsprov av sista platsen vid avslut

**Sista förflyttningen kan gå förlorad.** Skillnaden på 19,6 cm motiverade två nya starter i en tom provprofil med samma signerade versioner. Vid stängning mellan två automatiska sparningar försvann nu hela gångsträckan på 1,482 m. [Start](plats-start.jpg), [strax före stängning](plats-gang.jpg) och [efter omstart](plats-omstart.jpg) bekräftar att spelaren återkom till utgångspunkten. Båda körningarna gav slutkod 0 för både spel och startprogram. Den separata testprofilen återställdes med verifierad kontrollsumma.

1. Använd samma isolering som ovan. Läs tidsstämpel och `PlaceLocation` i provprofilens `Saved/SaveGames/LundenSave.sav` var 25:e ms vid ändring. I just detta filformat följer de tre little-endian double-värdena för vektorn omedelbart före längdfältet för nästa egenskap `PlaceRotation`. Jämför Unreal Y i centimeter med webbens z i meter. X var 287,5 cm hela tiden.
2. Utgå från bollplanen. Invänta en periodisk skrivning och håll W i 940 ms direkt efter den. Släpp, vänta cirka 0,35 s, ta en bild och skicka WM_CLOSE. Gör detta innan två sekunder gått sedan skrivningen. Jämför sista rörelsepaketet med filen och starta via Spela igen.
3. Upprepa gången, vänta minst tre sekunder efter tangentsläpp och stäng. Jämför filen med sista paketet igen.

| Händelse | Snabb stängning | Kontroll med väntan |
| --- | ---: | ---: |
| W trycks ned, relativ tid i Windows | 0 ms | 0 ms |
| Sista observerade skrivning före W | −153 ms, −1200 cm | −1900 ms, −1200 cm |
| Plats sparad under gång | ingen observerad | +105 ms, −1190,3624 cm |
| Bild före stängning | +1447 ms | +3867 ms |
| WM_CLOSE begärs | +1633 ms | +4060 ms |
| Sista två observerade skrivningar | +1718 och +1720 ms, −1200 cm | +4169 och +4191 ms, −1052,8262 cm |
| Sista nätposition | −10,518 m | −10,528 m |
| Första position efter omstart | −12,000 m | ingen ytterligare start |

[build_network.py](../../../../../tools/unreal-engine/python/build_network.py#L352) och [SavePlace i build_save.py](../../../../../tools/unreal-engine/python/build_save.py#L1075) använder båda figurens position. Nätets avdrag för kapselhöjden ändrar bara höjdaxeln. Sparintervallet är två sekunder. [EndPlay](../../../../../tools/unreal-engine/python/build_save.py#L1141) försöker även spara om återställningen är klar. SavePlace kräver då en giltig Pawn hos kontrollern. Provet visar att slutfilen kan innehålla föregående plats. Det visar inte om anropet uteblir, saknar giltig Pawn eller om en senare skrivning återför en äldre plats. Nätpaketens ankomsttid i WSL har inte blandats med Windows lokala tidsstämplar.
