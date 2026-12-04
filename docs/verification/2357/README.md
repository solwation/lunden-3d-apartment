# Cykeln vid Hus L

`yard-0-2` är en befintlig gårdscykel från webbens cykelställ `parked_yard_rack_68`. I Unreal kan en spelare med tomma händer sikta mot cykeln och trycka E. Cykeln lämnar stället och går att styra med WASD eller piltangenterna. E parkerar den där spelaren stannar om det finns en säker ståplats bredvid. Samma fyra synliga modelldelar följer cykeln tills spelaren lämnar kartan. Spelarprofilen återställer platsen till fots och cykeln återgår till stället vid nästa besök.

## Spelprov

Ordinarie Windows-spelkarta i Unreal 5.8.4 på RTX 3080 med dold, ljudlös D3D12-rendering. Fixturen placerar spelaren i cykelgången och använder ett fast, molnfritt juniljus för jämförbara bilder. Inmatningen går genom ordinarie spelarkontroll och fysisk siktlinje för E. Spelarplatsen sparas via spelets vanliga lokala profil, i en isolerad provkatalog.

| Originalbild | Spelläget som visas |
| --- | --- |
| [Cykeln i stället](yard-bike-ready.png) | Spelaren står framför den grå cykeln före första E. |
| [Förstapersonsvyn under färd](yard-bike-riding.png) | Samma cykels styre syns när spelaren tittar ned längs gången. |
| [Cykeln parkerad](yard-bike-parked.png) | Samma cykel står kvar vid gången efter E och avstigning. |

Det [uppmätta kvittot](result.json) visar 574,962 cm färd efter en 91,207 graders sväng. Cykeln stannade efter 25,989 cm när spelaren trampade rakt mot stället. Vid avstigning hamnade spelaren 90 cm från cykeln på marken och kunde gå med W igen. Påstigning, parkering och en ny påstigning använde samma fyra rörliga delar. Den lokala profilen återställde spelaren inom 0,35 cm från sparad plats. [Bildkontrollen](pngs.json) bekräftar 1280 × 720, full PNG-avkodning och SHA-256 för alla tre original.

Den avgränsade webbmätningen av omgivningen validerades med 694 unika nod-ID:n och 373 källor. Alla fyra omgivnings-GLB hade samma SHA-256 som hela den officiella exporten från `4c3f66dd`. Det nya cykelmetadatafältet tillför hur den befintliga cykeln förankras för Unreal. Ingen synlig ändring i webbversionen ingår. Alla 294 versionshanterade Unreal-paket jämfördes med den exakta basens SHA-256. Den avgränsade bakningen, oberoende återöppning och ordinarie kartkomposition passerade. En full export/import och paketerad körning hör till en senare samlad release.

## Kvar i fordonsportningen

Övriga cyklar, cykelgaraget, fler fordonstyper, trafik, passagerare och fjärrposer ligger kvar i #2357. Den lokala cykeln har fasta hjul och pedaler. Den här skivan omfattar körning längs marken och avstigning vid ledigt fotfäste. Dynamiska hjul och pedaler, hopp och mer avancerade markkontakter ligger kvar tillsammans med fordonsbeteende för spelare med ett föremål i handen.
