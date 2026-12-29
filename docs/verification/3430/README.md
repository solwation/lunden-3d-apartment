# Upplösning före Spela och i pausmenyn (#3430)

Windows och Unreal Editor 5.8.4 med separat sparprofil och rendering utanför skrivbordet. Provet kör spelets GameMode på en liten testkarta. Det mäter menyval och spelinställningar. Det mäter inte bildskärmens fysiska signal eller laddningstid.

1. Öppna **Inställningar & kontroller** i välkomstmenyn. Under Grafik och Bildmål finns Skärm och Upplösning. Öppna listan och kontrollera att den sparade storleken är oförändrad.
2. Välj 1280×720. Gå tillbaka och välj Spela. Pausa och kontrollera att storleken och den sparade texten är kvar. Välj den rekommenderade upplösningen igen.
3. Öppna, flytta markeringen och avbryt med Escape eller B. Bekräfta sedan med Enter eller A. Kontrollera att 1920×1080 fortfarande står först när listan öppnas vid 1280×720. Endast pixelmåtten sparas.
4. Kör det bredare menyprovet med fönster, helskärm, omstart, annan skrivbordsstorlek och konstruerade listor. [Utdrag ur test_ui](ui-result.json) visar även hur testmotorn kan rapportera fönstrets storlek som nytt skrivbord. I exklusiv helskärm behåller menyn skrivbordsstorleken från före bytet.

Kör enligt anvisningarna i test_resolution_menu.py och test_ui.py med run-tests.ps1 och -WithRhi. Starta upplösningsprovet med -ResX=1920 -ResY=1080 -ForceRes. Tangenter och handkontroll simuleras via Slate. Inga fysiska inmatningsenheter krävs.

Med -LundenResolutionPointer speglas den öppna menyn också på en virtuell Slate-yta. Första musklicket öppnade listan en gång och behöll 1920×1080. Andra klicket valde raden 1280×720 och stängde listan. [Händelserna](result.json) visar aktiv storlek, etikett, fönsterläge och de två sparade värdena i den ordningen.

[Start](start-open.png) · [Paus](selected.png) · [Öppnad igen](reopen.png)
