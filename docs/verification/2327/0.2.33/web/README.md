# Publicerad webb vid omprovet av Windows 0.2.33

Den 30 december 2026 körde vi [den publicerade webben](https://solwation.github.io/lunden-3d-apartment/?splash&cloud=&mp=0&time=12&month=7&freeze&weather=clear)
med låg grafik, klart väder och fast juliljus kl. 12.
Datorn använde [dfeb472](https://github.com/solwation/lunden-3d-apartment/actions/runs/52755706311)
med innehåll `1fd0b33a1517` från 13.04.32 UTC. Pekprofilen använde
[329a323](https://github.com/solwation/lunden-3d-apartment/actions/runs/52758013515)
med innehåll `598cbad1a595` från 13.18.09 UTC. Däremellan publicerades den nya installationslänken
och ändringsloggen för Windows. Spelkoden var identisk.
Ett första pekprov avbröts när publiceringen bytte version. Vid omprovet matchade
klientens byggnummer och innehåll `version.json` vid båda starterna.

## Gång, ljud och omstart

Båda profilerna började vid x 2,875 och z −12 m. Vi valde Spela online och hoppade över namn.
Efter gång och vridning stängde provet Chromium, öppnade samma lokala profil igen
och jämförde position, båda kameravinklarna, antalet steg och grafiknivån.

| Profil | Styrning | Gång | Slutlig z | Vridning och lutning i radianer | Ljudtopp |
| --- | --- | ---: | ---: | --- | ---: |
| [Dator 1024 × 576](desktop.json) | W och låst mus | 1,68 m | −10,32 m | 2,43569 och 0,24363 | 0,02624 |
| [Pekläge 852 × 393](mobile.json) | Styrspak och svep | 1,92 m | −10,08 m | 2,91659 och 0,13963 | 0,02629 |

Båda profilerna visade två steg och 2 m. Grafiknivå, position, vinklar och steg
återställdes exakt. Ingen kontrollpunkt visade förlorad WebGL-kontext och
webbläsaren rapporterade inga ohanterade sidfel.
På datorn öppnade Tab statistiken och M växlade ljudet. Pekprofilen aktiverade
statistik- och ljudknapparna med DOM-klick. Se även det [tidigare spegelprovet](../../0.2.32/web/README.md).

| Kontroll | Dator | Pekläge |
| --- | --- | --- |
| Startval | [Låg](desktop-welcome.jpg) | [Låg](mobile-welcome.jpg) |
| Första vy | [Entré](desktop-start.jpg) | [Entré](mobile-start.jpg) |
| Efter gång och vridning | [Fasad](desktop-walk.jpg) | [Fasad](mobile-walk.jpg) |
| Statistik | [Stegräknare](desktop-stats.jpg) | [Stegräknare](mobile-stats.jpg) |
| Efter omstart | [Sparad vy](desktop-restored.jpg) | [Sparad vy](mobile-restored.jpg) |

## Metod och begränsningar

[Grundprovet](../../../../../tools/publishedwebtest.cjs) kördes enligt [#3393](../../../3393/README.md)
i Linux Chromium 156.0.8078.4 med SwiftShader. Varje profil skapades tom och raderades
efter sitt prov. Bara statiska anrop till spelets webbplats och Three r170 tilläts.
Delad värld, flerspelarläge och musik var avstängda.

Ljudmätaren läste den gemensamma signalen i Web Audio under gång. Enskilda steg
och högtalare har inte provats. Den första avläsningen efter ett knapptryck kan
infalla innan volymen har tonat klart. Pekläget använde Android 14 som
webbläsaridentitet med DPR 3 och simulerade pekhändelser. Bilderna är i CSS-pixlar.
Bildfrekvensen i programvarurenderingen säger inget om prestandan på en fysisk telefon
eller dator med grafikkort. En del emoji i statistikvyn saknar tecken i provmiljön.
