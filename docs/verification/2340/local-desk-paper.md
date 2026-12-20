# Lokalt skrivbordsark i Unreal (#2340)

När spelet körs utan ritbron sparas skrivbordsarket som en PNG i Unreals sparmapp. Arket återställs när spelaren startar om spelet. När spelaren tar arket sparas ett tomt ark på bordet.

## Spelprov

Två separata Unreal 5.8.4-editorprocesser med D3D12 körde produktionskartans ritläge i PIE. Båda använde samma isolerade `-UserDir`. `test_local_desk_paper.py` kördes först med `LUNDEN_LOCAL_PAPER_TEST_PHASE=write` och sedan med `restore`. `LUNDEN_LOCAL_PAPER_TEST_DIR` pekade på samma testprofil som `-UserDir`.

- Första processen öppnade ritbordet med E, drog en blå kritlinje med musen och valde Klar. Spelet sparade arket som en PNG med 840 × 594 bildpunkter.
- Andra processen läste tillbaka bilden på skrivbordet. Provet jämförde krit- och pappersfärgen med första processen, tog arket och kontrollerade att nästa PIE-start hade ett tomt ark.
- Provet satte upp en isolerad inkorg för ritbron. Den delade sparvägen skapade en JPEG och ett `put-paper`-anrop. Den lokala filen behöll exakt samma byteföljd.

Båda spelproven godkändes med befintliga kartvarningar. I båda processerna hade kritstrecket RGB (120, 148, 219) och det oritade pappret (251, 250, 245). Blueprint-bygget passerade utan fel eller varningar. Ändringsloggen passerade 22 av 22 kontroller.

![Samma syntetiska blå kritstreck på skrivbordsarket efter omstart](local-desk-paper-restored.png)
