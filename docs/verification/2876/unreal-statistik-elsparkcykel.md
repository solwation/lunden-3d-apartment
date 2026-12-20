# Körsträcka med elsparkcykel i Unreal

Webbens `scooterFrame` registrerar den egna förarens horisontella förflyttning under körning. Det hoppar över rutor med en förflyttning på minst fem meter och avrundar den högsta uppmätta farten till km/h. Unreal summerar den faktiska kapselrörelsen efter varje accepterat delsteg på elsparkcykeln. Vid en sväng med flera delsteg följer mätningen den accepterade färdvägen. Den bortser från återställningar, kapselkorrigeringar och steg som stoppas av en kollision. Den egna horisontella körningen räknas vid hopp och landning. Fartrekordet använder samma fart efter rörelsesteget som spelets hastighetsmätare.

Hela meter går till Sparkcykelåkare och topplistorna enligt den befintliga katalogen. Hela meter, delmeter och högsta fart sparas ihop vid det ordinarie tvåsekundersintervallet och vid avslut. Äldre sparfiler börjar på noll i elsparkcykelns nya fält. Statistikraden visas från en meters körning och ger kilometer med en decimal samt uppmätt maxfart. Hoppräkning, hopphöjd och trimningar återstår för egna leveranser.

## Spelprov på Windows

Windows Unreal Engine 5.8.4 körde `L_Lunden` i D3D12 med fast steg på 0,05 s. Elsparkcykeln startades med E och kördes med W på kartans ordinarie beläggning. En provramp och en fysisk vägg gav reproducerbara fall för hopp, landning och blockering. Statistikmenyn öppnades efter att spelet startat om i samma profil.

| Kontroll | Mätvärde |
| --- | --- |
| Äldre profil, påstigning och stillastående | 4 teckningar, 0 m och 0 km/h på elsparkcykel |
| W på ordinarie beläggning | 2,701603 m uppmätt och registrerat, 11 km/h på både mätaren och i statistiken |
| Förflyttning mellan provbanorna och kapseljustering | 0 m till |
| Avstamp, hopp och landning | 30,930235 m horisontell förflyttning registrerad |
| Korta godkända steg vid väggen | 3,2499 cm uppmätt och registrerat efter den första inbromsningen |
| Helt blockerat W och avstigning | 0 m till |
| Sparning och omstart | 106 hela meter, 0,277444 m sparad del, 20 km/h och 4 tidigare teckningar |
| Statistikmenyn i den öppnade profilen | Elsparkcykel 0.1 km · max 20 km/h, Cyklat 0 m |

Elsparkcykelprovet klarade 16 av 16 statistikkontroller och befintliga spelkontroller i samma test. Unreal avslutades med exitkod 0. Det förberedande provets väggkontroll behövde mäta de sista korta godkända stegen. Bildprovet väntar på bildrutor eftersom menyn pausar speltiden. De två justeringarna berörde testet. Kartloggen innehåller varningar från äldre ank- och avfallsdata i lokalt genererade nivåer.

Det separata cykelprovet klarade 9 av 9 statistikkontroller på samma D3D12-karta och avslutades med exitkod 0. Vanlig cykel återläste 8,371465 m efter omstart. Båda elsparkcykelräknarna stod på noll genom cykelprovet.

Webbkontraktet verifierade 40 medaljer och 30 rader. Webbtesterna för fordonskontrakt klarade 5 av 5 och rörelsestatistik klarade 6 av 6.

[Rådata från elsparkcykelprovet](unreal-result-elsparkcykel.json)

![Statistikmenyn efter omstart visar Elsparkcykel 0.1 km och max 20 km/h](unreal-statistik-elsparkcykel.png)
