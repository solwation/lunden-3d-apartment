# Delade golvsmulor från Windows

Spelprovet sker i en separat lägenhet på en lokal Worker. Windows D3D12 använder startappens riktiga filbrygga och webbläsaren använder spelets ordinarie delningskod. Samma golvpunkt finns i båda vyerna. Smulornas olika färg och form hör till klienternas befintliga rendering.

Provuppställningen lägger en smörgås på en skärbräda vid köksbänken, skapar en separat solofläck i Windows och lägger till lite damm i rummet via webbspelets fläckfunktion. Testfigurerna flyttas ur kameravyn efter spelinteraktionerna. Bilderna är råa spelbilder. Testet klickar för att plocka upp smörgåsen och tar sedan två vanliga bett på golvet, med cirka tre centimeter mellan betten.

Windows skickar 0,25 per delat bett från webbens mätdata. Räckvidden avgränsas till webbspelets lägenhetsrektangel och två centimeter från en av de två golvhöjderna. Provet matar också in tre syntetiska träffar för att täcka utebliven strålträff, position utanför rektangeln och bänkhöjd. Webbens projektion till närmaste fria punkt återstår för Windows.

Windows kan ta emot ändringar när webben städar samma fläck. Utgående delning av bänksmulor, damm, sugning och avtorkning från Windows återstår.

Samma Worker bekräftade mängderna 0,25 och 0,50 på samma fläck. Inga ytterligare positiva smulgivor dök upp från de syntetiska felträffarna eller från webbläsaren. Ett kort glapp lämnade rumsvyn kvar, en ny anslutning återfick fläcken och webbstädningen tog bort den för båda klienter. De delade betten ändrade inte solosparfilen. Efter avsiktlig frånkoppling sparade nästa vanliga bett en ny lokal smula med 1,0.

`provresultat.json` innehåller mätvärden och kontrollutfall. Det samlade PIE-provet rapporterade exit 255 med exakt samma fyra unika `KeepLaid`-diagnostiker som basens PIE-logg. Båda klienterna nådde sina fokuserade slutmarkörer. Byggaren och Blueprintkontrollen nådde `LUNDEN_MESS_BUILD_OK` och `LUNDEN_BLUEPRINTS_CHECKED 2`. Launcher passerade 2 av 2, dess filbrygga 1 av 1 och webben/Workern 21 av 21.
