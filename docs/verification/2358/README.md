# Ytsimning i Höje å

Windows Editor 5.8.4 körde ordinarie spelkarta med dold D3D12 och en separat testprofil. Provkoden väntade på vanliga spelframes och höll ner W via spelets vanliga inmatning. Det tillfälliga hindret kontrollerades med en `Pawn`-kapsel i samma spelvärld och togs bort före den fortsatta överfarten.

| Kontroll | Uppmätt |
| --- | ---: |
| Ström med W släppt | 35,000 cm/s |
| Flytande kamera | 13,426 cm över vattenytan |
| Stopp mot provhindret | 125,097 cm från åns mittlinje |
| Ögonhöjd före simning och efter uppgång | 67,349998 cm i båda fallen |

Brodäcket och den torra fiskeplatsen gick att beträda i gångläge. Spelaren gick i från den ena stranden, stannade mot hindret och simmade sedan till marken på motsatta stranden. [Mätvärden](result.json)

- [Simvy vid vattenytan](surface-swim.png)
- [Stående blick tillbaka över ån](opposite-bank.png)

Båda bilderna är oförändrade 1280×720 PNG från den dolda spelviewporten. `shot showui` sparade även editorns ram.

`build_site.py --force` byggde den härledda platsnivån med 31 underlagsmesh och 23 befintliga sittblockerare. `compose_world.py --check` återöppnade den ordinarie kartan. De 294 spårade Unreal-paketen och de 23 befintliga GLB-filerna matchade basens SHA256. Spelprovet använde basens officiella export plus `site.riverSwim` beräknat av samma webbexportfunktion som alltid körs för detta område. Officiell full export för den integrerade versionen kontrolleras av CI.

Provet täcker en lokal ytsimsträcka. Dykning, luftmätare, simpose på andra klienter och övriga särskilda rörelsesätt ligger kvar i #2358.
