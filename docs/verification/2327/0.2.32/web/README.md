# Publicerad webb vid omprovet av Windows 0.2.32

Den 30 december 2026 körde vi [den publicerade webben](https://solwation.github.io/lunden-3d-apartment/?splash&cloud=&mp=0&time=12&month=7&freeze&weather=clear)
med låg grafik, klart väder och fast juliljus kl. 12.
[Pages-körning 52725276130](https://github.com/solwation/lunden-3d-apartment/actions/runs/52725276130)
publicerade [4d54187](https://github.com/solwation/lunden-3d-apartment/commit/4d54187d9966e2a541a1d436927bd7324297ea63).
Den laddade klienten och `version.json` angav `4d54187` och `f5eb275f6aee`.
Byggtid 09.54.15 UTC.

## Gång, ljud och omstart

Båda profilerna började vid x 2,875 och z −12 m. Vi valde Spela online och hoppade över namn.
Efter gång och vridning stängde provet Chromium, öppnade samma lokala profil igen
och jämförde position, båda kameravinklarna, antalet steg och grafiknivån.

| Profil | Styrning | Gång | Slutlig z | Vridning och lutning i radianer | Ljudtopp |
| --- | --- | ---: | ---: | --- | ---: |
| [Dator 1024 × 576](desktop.json) | W och låst mus | 1,68 m | −10,32 m | 2,92319 och 0,04603 | 0,02194 |
| [Pekläge 852 × 393](mobile.json) | Styrspak och svep | 2,16 m | −9,84 m | 2,91659 och 0,13963 | 0,06407 |

Statistiken visade två steg och avrundade till 2 m i båda profilerna.
Gröna dörrar, runda trapphuset och häcken ligger på samma plats.
Pekvyn visar mer av gatan och enklare fönster på fasaden.
Vid båda datorstarterna krävdes ett extra klick i spelvyn för att låsa musen.
På datorn öppnade Tab statistiken och M växlade ljudet.
Pekprofilens grundprov aktiverade statistik- och ljudknapparna med DOM-klick.

**Omstart godkänd i båda profilerna.** Position, vinklar, steg och grafiknivå
återställdes exakt. Ingen kontrollpunkt visade förlorad WebGL-kontext och
webbläsaren rapporterade inga ohanterade sidfel.

## Spegel och paus i en separat pekprofil

Provet anropade spelets `use` för ett befintligt spegelobjekt. Därifrån användes
simulerade tryck på skärmen. Den anonyma spelaren fick nio ansiktsval.
Smalt byttes till [Markerad käke](mobile-face.jpg). Slumpa nytt ansikte gav
Spetsig haka. Ångra återställde Markerad käke och Klar sparade valet.
[Efter omstart](mobile-face-restored.jpg) var samma alternativ markerat.
Den första bilden visar ett förenklat huvud, den andra fler huddetaljer.
Spegeln [ritar om](../../../../../src/avatarpreview.js) när
[huvudet har laddats](../../../../../src/olofportrait.js).
Provet kontrollerade valt index och text. Det väntade inte på detaljmodellen före bildtagningen.

Efter omstart öppnades Paus och Inställningar. Efter minst 0,5 sekunder
visade huvudkanalens förstärkning 0 med [ljudet av](mobile-sound-off.jpg)
och 0,80 med [ljudet på](mobile-sound-on.jpg). Knapparnas text och
`aria-pressed` följde läget.
Statistik öppnades och stängdes i samma meny. När spelet återupptogs
gav ljudmätaren en topp på 0,01938. [Mätvärden för spegel och paus](mobile-face.json).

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
