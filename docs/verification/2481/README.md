# Kameravänt lampsken i Sovrum 4 · #2481

Den befintliga opalkupolen i L1007 får ett mjukt varmt sken i kvällsvyn. Effekten binder webbens ursprungliga lamp-ID `room_sovrum-4_l1_x143_z1001` till spelets ordinarie lampa. Ankaret ligger på [142,83, 1001,38, 580] cm och källfärgen är `#ffe2b8`. Halon återanvänder webbens radiella mask, radie 50 cm och förskjutning 8 cm mot kameran. Den blandas efter tonemapping och försvinner bakom tät geometri i scendjupet.

Vid fast tändning och släckning styr webbens `owner.on` intensiteten tillsammans med nätströmmen. Unreal läser i stället samma lamps faktiska `K` multiplicerat med nätströmmen, så modellens mjuka övergång följer den inbyggda ljusstyrkan. Den uppmätta kvällsvyn har dagsljus 0,12452, beräknad inomhusexponering 1,06887 och haloalfa 0,18080. Vid fullt dagsljus är halon av även med tänd lampa. Exponeringen följer webbformeln i den stationära rumsvolymen. Webbens kamerarörelse genom fönsterexponeringszonen och dimtoning på längre siktlinjer återstår.

## Spelprov 4 december 2026

Windows Unreal 5.8.4 / D3D12 SM6, dolt och tyst på ordinarie `L_Lunden`. Hela serien använder samma spelkamera som den övre kvällsvyn i [#2322](../2322/linux-final/README.md), med 1280 × 720, öga [175, 795, 487] cm, yaw 100°, pitch −3° och horisontellt synfält 104,50487°. Kvällstid 22.00 den 21 juni 2026, klar himmel. Provets separata lokala profil använde syntetisk nätström och återställdes efter körningen.

| Kontroll i originalbilderna | Uppmätt utfall |
|---|---:|
| Kväll, aktivt pass med full halonivå mot nollnivå, p90 i kärnan | +30,42 |
| Samma par, p90 vid skenets kant | +5,14 |
| Dimning vid spelets `K=0,71124`, p90 i kärnan | +27,42 |
| Kvällsparet utanför halon, p95 absolut ändring | 1,68 mot stock A/A 2,43 |
| Aktivt nollpass mot avstängt pass, p95 i kärnan | 1,72 mot stock A/A 1,86 |
| Tät testpanel mellan kamera och lampa, p95 i kärnan | 0,79 |
| Middag med tänd lampa, p95 i kärnan | 1,43 |

Värdena är förändringar i 8-bitars luma. Testet projicerar det verkliga ankaret till (629,89, 107,48) pixlar med en radie på 126,05 pixlar. Kärnan använder högst 42 % av radien och kanten 56–87 %. Kvällsbilden visar varmare tillskott vid lampan. Volymen ligger aktiv under huvudjämförelsen och enbart halons instansnivå växlar. Ljuset ligger kvar på 6,72 cd, och ett fruset mellansteg från lampans ordinarie dimkurva ger 4,78 cd. Vid avbrott är lampans strömbrytare fortfarande på medan både ljus och halo faller till noll. Vid återställd nätström återgår båda till full nivå.

- Bygge, separat återöppning, kartkomposition och speltest passerade. SM6 kompilerade halomaterialet utan reservmaterial. Alla åtta pixelkontroller passerade. [Speltillstånd](result.json) · [Pixelmått och bildkontrollsummor](pixels.json)
- Den faktiska L1007-exporten från `055a13493ba393680b77700cc3622b98326bf4e6` har sex byteidentiska GLB-filer och samma källrader för dörrar och lampor som tidigare jämförbar export. Spelprovet läser den enda nya mätposten tillsammans med den oförändrade fullständiga importens 23 GLB-filer. [Exportbevis](import-provenance.json)
- Källrevision för provet `bfacbaa5e2dd61d45ae05c72acb0d77e4dd69055`. Samtliga 295 versionsstyrda Unreal-paket och de fyra paket som hör till rumsnotiserna verifierades byteexakta. Halon använder tre genererade paket och en genererad interaktionsnivå. [Genererade kontrollsummor](generated.sha256)

Ärendet omfattar fler webbscenkällor. Övriga rumsarmaturer, flyttbara golv- och arbetslampor, flerpunktssken och TV:ns spill kräver egna ankare och rätt tillstånd i Unreal. Sovrum 2:s separata golv- och takpooler samt kupolens emissiva material fortsätter via sina tidigare vägar.

## Originalbilder

| Kväll, aktivt pass med halon på noll | Kväll, samma aktiva pass med halon på full nivå |
|---|---|
| ![Sovrum 4 med nollställt sken](evening-pass-zero.png) | ![Sovrum 4 med kameravänt lampsken](evening-halo.png) |

| Tät panel, pass av | Tät panel, halo på full nivå bakom panelen |
|---|---|
| ![Ocklusion med pass av](occluded-before.png) | ![Ocklusion med skenet bakom panelen](occluded-halo.png) |

Övriga originalpass finns i [bildkvittot](pixels.json) och verifieras med [kontrollsummorna](captures.sha256).
