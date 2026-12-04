# Windows-klientmarkering i kraschmottagaren

Basrevision `ac80ed17097c8059b39e28dc79939c3240d09120`. `cloudflare/dev.mjs` tog emot syntetisk `text/plain`-JSON på `127.0.0.1:18360` och använde minneslagring. Testvärdet `0.2.14` identifierar payloadens version. Underlaget kommer från en lokal syntetisk sändare.

| Inmatning | Offentlig visning | Svar |
| --- | --- | --- |
| Äldre rapport utan klientmarkör | `? ? ?` | `200` |
| Windows-webbläsare | `Windows Chrome 133` | `200` |
| Windows-spelets diagnoskontrakt | `Windows Unreal` | `200` |
| Okänd klientmarkör | Avvisad | `400` |

Alla tre godkända rapporter avsåg samma syntetiska fel. Windows-rapportens återförsök gav `dup: true` och påverkade ingen annan klientgrupp. Privat läsning svarade `403` utan token och `200` med lokal testtoken. Fritext, logg och bilaga utelämnades redan i Windows-postens lagring. Den offentliga läsningen utelämnade även engångssignaturen och visade tiden per timme. [HTTP-kvitto](loopback.json)

`node --test cloudflare/crash.test.mjs cloudflare/reports.test.mjs cloudflare/deploypaths.test.mjs` gav 33 godkända prover. Det här är ett mottagarprov utan grafiskt resultat. Samtliga prov kördes lokalt utan produktionsrapport eller produktionslagring.

Windows-programmets sändning återstår i #2360. Nästa speldel behöver verifieras i ett faktiskt Windows-bygge med en syntetisk händelse, beslutad spelarinformation och behörighet, offline-läge samt ett lokalt mottagarkvitto. Den behöriga manuella rapportdialogen har en separat väg och behöver provas från inskickning till mottagning med syntetiskt innehåll och valfri testbilaga.
