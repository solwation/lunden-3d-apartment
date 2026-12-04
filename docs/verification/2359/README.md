# Julgranen följer den delade världstiden

Säsongskomponenten läser samma publicerade datum och timme som spelets sky. På en ansluten Windows-klient kommer tiden från startappen. I ett fristående spel följer dekorationerna spelets lokala världstid. Granen i L1007 visas från och med 1 december till och med 6 januari och de fyra möblerna i fåtöljhörnet visas under resten av året.

| Originalbild från spelkartan | Datum i spelet |
| --- | --- |
| [Fåtöljhörnet före jul](before-season.png) | 30 november kl. 12.00 |
| [Granen står framme](first-day.png) | 1 december kl. 12.00 |
| [Fåtöljhörnet efter jul](after-season.png) | 7 januari kl. 12.00 |

Alla tre bilder togs från samma L1007-kamera i ordinarie spelkarta med dold, ljudlös D3D12 på RTX 3080 och Unreal 5.8.4. Granens dekor och de statiska paketen hör till den redan importerade modellen. TV:n var av under bildprovet. [Bildkontrollen](pngs.json) bekräftar originalens SHA-256, full PNG-avkodning och 1280 × 720.

I [spelprovet](result.json) hade granens 167 aktörer och hörnets 23 aktörer motsatta synlighets- och kollisionslägen hela vägen, med en matchande ljusaktör var. Granen stod kvar från paus klockan 23.59.59,550 till uppmätt nyårsnatt klockan 00.00.00,017. Den visades också 6 januari efter att spelet stängts och kartan öppnats igen, och försvann den 7 januari. Samma ankare styrde snögubben och uteplatskuddarna. Uteplatsglasen var borta kl. 11.00, framme kl. 12.00 och borta kl. 23.00 under sommardatumet.

Webbens aktuella `inChristmas`, `cushionsOut`, `snowmanOut` och `beersOut` provades mot hela Unreal-exporten från `ac80ed17`. Bland annat följde gran, hörnmöbler och deras ljus samma fönster i en kontroll över 366 datum. Bakning, separat återöppning och ordinarie kartkomposition passerade. Övriga 293 versionshanterade Unreal-paket har samma SHA-256 som basen. Testet använder en privat startappsfil med syntetiska klockvärden. Paketerad körning återstår till en samlad utgivning.

Till kvarvarande arbete hör gäster, interaktiva gåvor och julprogram med ljud [#2710](https://github.com/solwation/lunden-3d-apartment/issues/2710). Nyårsnedräkningen på TV, champagneglasen, fyrverkerierna och återställningen efter nyår ligger i [#2709](https://github.com/solwation/lunden-3d-apartment/issues/2709).
