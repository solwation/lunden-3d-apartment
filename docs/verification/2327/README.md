# Spelprov på installerad Windowsklient och publicerad webb, 29 december 2026

[Uppdateringsprovet i #3392](../3392/README.md) tog den signerade testinstallationen från 0.2.30 till 0.2.31, innehåll 33, startprogram 0.2.17 och spelrevision `004615237`. Startprogrammet öppnade välkomstmenyn. Det stabila manifestet har samma spelinnehåll. Provet nedan startade den installerade Shipping-filen med separat profil efter uppdateringen. Det visar sparning över omstart av 0.2.31. Profilen följde inte med från 0.2.30.

## Windows på basketplanen

- [Start](start.png) vid (2,875, 0,033, −12) i snö. 1280 × 720 i fönster, spelets egna grafikval. Fasaden, häcken och planens linjer syntes. S i 970 ms gav 1,52 m bakåt. Mellanslag gav 0,684 m höjdskillnad i mottagna positioner innan figuren landade. Esc öppnade [pausmenyn](pause.png) och Esc igen återgick till spel.
- W och S följde samma linje över planen, först till z −10,120 och sedan till [z −13,834](saved.png). Efter vanlig fönsterstängning och omstart var första positionen exakt samma som sista, även y, yaw −3,142 och pitch 0. Riktningen ändrades aldrig i Windowsprovet.
- [Vid snabb omstart](before/restart.png) skymde den tidigare anonyma figuren sikten och erbjöd interaktion. Rummet räknade en aktiv spelare. I bryggans paket stod en tidigare deltagare på samma plats med frånvaroflaggan satt. Efter rummets frånvarotid på två minuter var [sikten fri](resumed.png). Fortsatt felsökning visade att spelet skickar samma frånvaromeddelande vid stängning som vid paus. Omprov med ändrad brygga följs i [#3406](https://github.com/solwation/lunden-3d-apartment/issues/3406).
- [Mätvärden](measurements.json) från processens egen stereosignal, 48 kHz i 100 ms intervall, vid sänkt sessionsvolym. Högsta RMS under respektive gång var 3,84, 3,56 och 4,19 gånger 10⁻⁷. Som jämförelse var högsta nivån från 2 s till 0,1 s före respektive tangent 2,11, 1,77 och 3,44 gånger 10⁻⁷. Sista jämförelseperioden omfattade föregående rörelse. Signalen omfattar även omgivningsljud. Enskilda steg och högtalarljud har inte bedömts.
- Båda fönstren stängdes med WM_CLOSE. Provverktyget missade första slutkoden efter att spelet stängts. Med rättat processhandtag gav andra avslutet kod 0.

## Gemensamt rum

GitHub Pages levererade `4a8e523` med innehåll `6581f0cc43e6`. Webbens klient och version.json stämde överens. Chromium 156.0.8078.4 med SwiftShader visade 960 × 540 med låg grafik, juli kl. 12. Windows hade vinter. Därför bedöms spelarnas placering och rörelse här, inte ljus och väder mot varandra.

Båda klienterna visade två spelare. Webbprovet placerade först Prov Webb 2,8 m framför Windowsfiguren. Därefter gick en spelare i taget med D. Kameran i Windows följde med vid första steget. Avstånden i tabellen kommer från spelet och mottagna paket, inte från skärmens pixelavstånd.

| Åtgärd | Uppmätt i avsändaren | Mottagare | Bilder |
| --- | --- | --- | --- |
| Windows går åt höger | x 2,875 → 2,123 m | Webben såg 2,88 → 2,12 m | [före](web-before.jpg) och [efter](web-after.jpg) |
| Webben går åt höger | x 2,884 → 3,444 m | Windows fick 2,88 → 3,44 m | [Windows före båda stegen](windows-before.png), [efter båda](windows-after.png) och [webbens slutvy](web-walk.jpg) |

Tider för tangenttryckningar och ljud kommer från samma Windowsprocess. Bryggan använder WSL:s klocka, som kan avvika från Windows. Jämförelsen använder stillastående positioner före och efter rörelsen.

En lokal Worker från `803cdab58` tog emot båda klienterna. Startprogrammets PlayerBridge byggdes från spelrevisionen och kördes i .NET 10 i WSL med positionsloggning. En socket i webben, 44 omdirigerade HTTP-anrop, en blockerad förfrågan och inga sidfel. Den första Headless Shell-körningen nådde 4 GiB och avbröts. Fullständig Chromium klarade provet med toppen 1 995 MiB. Webbens bildräknare visade 2 FPS i mjukvarurenderingen. Windows visade 51 respektive 54 FPS på bilderna. Det är ögonblicksvärden. Provet mäter varken nätfördröjning i produktion eller prestanda på en fysisk telefon.

[Metod för Windows](crossplay/windows/README.md) och [metod för webben](crossplay/web/README.md). De båda torrproven med simulerad medspelare ingår inte i resultaten.

## Avgränsning

[Dator- och pekprovet #3393](../3393/README.md) använde Pages `a21138a`. Windows 0.2.31 låstes före ändringarna av biljardtavlan (#3097), huvudena och ansiktena (#3324, #3401, #3399) och borttagningen av minikartan (#3400). De funktionerna behöver jämföras efter nästa ordinarie Windowsuppdatering. [Omprovet i #3406](../3406/README.md) klarade omstart efter aktivt spel och paus med rättad brygga. Ändringen i 9b615d563 behöver även verifieras med nästa signerade startprogram.

## Nytt webbprov efter borttagningen av minikartan

[Metoden från #3393](../3393/README.md) kördes igen med tools/publishedwebtest.cjs mot publicerade Pages `6c75d95`, innehåll `5cfa9316d9d7`, i fullständig Chromium med SwiftShader. Båda besöken per profil bekräftade samma revision. Låg grafik, inga sidfel, inga andra spelare.

| Profil | Gång och ljudsignal | Efter omstart |
| --- | --- | --- |
| [Pekemulering 852 × 393](mobile.json) | 2,16 m, högsta signal 0,06805, [två steg](mobile-stats.jpg) | [z −9,84, yaw 2,91659](mobile-restored.jpg), högst 1 971 MiB |
| [Dator 1024 × 576](desktop.json) | 1,68 m, högsta signal 0,05857, [två steg](desktop-stats.jpg) | [z −10,32, yaw 2,43569](desktop-restored.jpg), högst 2 807 MiB |

Båda återställde exakt samma position, riktning, antal steg och grafiknivå. Ljudknappen och M växlade tyst läge och knapptext. Statistikpanelen fyllde bredden utan minikarta. Testdatorn saknar emoji-typsnitt och flera bildtecken visas som tomma rutor i bilderna. Datorläget visade tidvis 0 FPS i den långsamma mjukvarurenderingen. Dessa kontroller visar funktion, inte normal spelhastighet.
