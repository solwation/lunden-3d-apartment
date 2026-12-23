# Delad golvdammsugning från Windows

Spelprovet körs mot en lokal Cloudflare Worker med ett lokalt WebSocket-relä som kan hålla inne ett enskilt kvitto. Windows D3D12 använder startappens filbrygga och webbläsaren använder webbspelets ordinarie delningskod på samma golvyta.

Webbläsaren lägger ut en golvsmula på 0,75 på munstyckets målplats. Windows tar dammsugaren med vanlig E, har 0,125 kvar i dammbehållaren och startar med vänsterklick. Rummet bekräftar exakt −0,125 till 0,625 med kvitto till avsändaren (webbläsaren ser inget kvitto och inga utgående borttagningar). Efter tömd behållare och gång med W tar Windows resten till 0 på båda klienterna och krediterar sopad yta, behållare och uppgiftsmål utan att röra solosparfilen.

Därefter släpper webbläsaren ut en ny smula (0,50) och reläet håller inne kvittot för −0,25. Windows krediterar inte det uteblivna kvittot, väntar in omsynkning mot en ny rumsversion utan upprepning och suger sedan upp resterande 0,25 med vanlig inmatning. Kort närvaroglapp behåller rumsvyn, återanslutning ger ingen dubbelräkning och avsiktlig frånkoppling återställer solosparfilen oförändrad.

`provresultat.json` innehåller mätvärden och relälogg. Båda klienterna nådde sina fokuserade slutmarkörer (`LUNDEN_2900_WINDOWS_VACUUM_OK`, `LUNDEN_2900_BROWSER_VACUUM_OK`), `BP_LundenMess` hade 0 skriptvarningar eller fel, `src/lifeshare.test.mjs` passerade 23/23 och `SharedMessTests` 3/3. UE:s samlade automationsutgång gav exit 255 på grund av förbefintliga `KeepLaid`/`TrayFriesBox`-fel utanför `BP_LundenMess`.
