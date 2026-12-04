# Klossar på Lime i klubbhuset

Tre obeskurna 1280 × 720-spelbilder från samma dolda, ljudlösa D3D12-prov i Unreal 5.8.4 på RTX 3080. Alla visar den fysiska Lime-skärmen i SPEL i den ordinarie spelkartan.

| Spelbild | Vad bilden visar |
| --- | --- |
| [Lime redo](lime-ready.png) | Skärmen i rummet innan spelaren väljer den med E. |
| [Pågående spel](lime-playing.png) | Bräde, fallmål, nästa kloss och spelpoäng. |
| [Avslutad runda](lime-record.png) | Resultat och spelarprofilens lokala rekord. |

Provet skickar tangenttryck via Unreals spelkonsol till ordinarie spelarkontroll. E växlar den fysiska monitorn. Med W kan samma spelare gå före och efter rundan, och under rundan styr piltangenterna och WASD klossarna. En hel runda matades med Mellanslag. Det sparade resultatet lästes tillbaka efter att ha lämnat och återvänt till skärmen. Radpoängen provades separat genom en förberedd bottenrad och ett ordinarie Mellanslag. Datorns spelbild är liten och mörk från den uppmätta ståplatsen och skrivbordet återges med förenklad geometri.

Den avgränsade webbmätningen omfattar Lime och projektets egna Klossar-regler. Native använder den tidigare verifierade fulla gårdens GLB och de nya mätvärdena för Lime. SHA-256 verifierade samtliga 291 versionshanterade Unreal-paket mot basen. En full export/import och paketerad körning återstår till en ordinarie samlad release. Övriga skärmar, titlar, appar, strömlägen och nätansluten åskådning ligger kvar under #2353.

Det [uppmätta kvittot](result.json) visar 187 poäng efter elva låsta klossar och samma rekord efter återöppning. Första hårda släppet gav 32 poäng. Den separata förberedda raden gav 136 poäng inklusive släppet. Sex E-pulser gav varsin växling, även vid det snabba paret med 237 ms mellan trycken. Ordinarie W flyttade figuren 23,95 cm före spel och 21,90 cm efter spel.
