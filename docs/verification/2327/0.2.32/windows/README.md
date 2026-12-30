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
