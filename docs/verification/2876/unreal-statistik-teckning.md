# Ritstatistik i Unreal

Ritkomponenten använder befintlig `CountStat` för webbens tre räknare. En sparad ändring
av pappret räknas för `drawn`. När spelaren tar en ändrad teckning sparas bilden först.
Den tomma ersättningen finns direkt på det lokala skrivbordet och räknas vid nästa
sparåtgärd, exempelvis när spelaren tejpar upp teckningen. Det motsvarar
`Drawing.take()` och det efterföljande `drawing.save()` i webbspelet.

`posted` räknar varje godkänd tejpning, även när en teckning flyttas till en ny plats.
`thrown` räknar när spelaren väljer **Släng** i den öppna affischpanelen och ett papperskast
utförs. Att ta ner teckningen, stänga panelen eller läsa data från en annan spelare räknas
inte som ett kast.

Det renderade spelprovet på `L_Lunden` körs med
`run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_paper_balls`.
Det använder en isolerad spelarprofil och en privat ritbryggemapp. Provet trycker E för
att öppna ritläget, sätta upp teckningen, öppna affischpanelen och pröva en ogiltig placering.
Det skickar rit- och panelåtgärder till spelgrafen och läser tillbaka de faktiska räknarna
och de tre menyraderna efter en ny PIE-start.

- [Resultat i JSON](unreal-result-teckning.json)
- [Statistikmenyn efter omstart](unreal-statistik-teckning.png)
