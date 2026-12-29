# Olof behåller sitt ansikte i spegeln (#3401)

`tools/oloface3401browser.cjs` kör den riktiga appen i Chromium med SwiftShader. En anonym spelare får alla val.
Efter att namnet ”Olof” skrivits in byts figuren direkt till Olof. Längd, hals, glasögon och tröja ändras i spegeln
och ansiktet är kvar. ”Slumpa” ändrar inte ansiktet och ”Återställ till Olof” ger exakt samma utseende som från början.

- [Efter ändringar, dator](edited-desktop.png): gul tröja, 160 cm och glasögon.
- [Efter återställning, 390 × 844](reset-phone.png).

`tools/olofnametest.mjs` provar varje låst fält, 50 slumpade utseenden och koden som andra spelare får.
Ingen fysisk telefon ingick.

## Unreal på Windows

Kopiera `tools/unreal-engine/tests/test_session_start_look.py` till `unreal/Lunden/Content/Python/` i en byggd testkopia.
Kör sedan från projektroten i PowerShell:

```powershell
.\tools\unreal-engine\run-tests.ps1 -Filter Editor.Python.Lunden.test_session_start_look -WithRhi
```

Provet lägger undan sparfilerna, startar två spelomgångar på L_Lunden och jämför spegelns figur med
utseendekoden för andra spelare och den lokala sparfilen. Spelaren wOLOFsson börjar med säsongens kläder.
Ólof börjar med sitt sparade utseende. När spelaren skriver in ett Olof-namn och trycker på Spela
får figuren porträttet. I Utseende visas då 23 av de 50 valen. Provet använder både inklistrade koder,
förval och knapparna i menyn. Den lokala sparfilen får ingen porträttmarkör.

Unreal Editor 5.8 klarade 46 kontroller den 29 december 2026. De äldre köksnivåerna i testkopian gav
varningar under kartladdning. Inget av de fyra ändrade paketen gav skriptvarningar. Ingen paketerad version ingick.

Provet skriver `result.json` och bilder i `unreal/Lunden/Saved/SessionStartLook2837/`. Bilderna av figuren
är tagna med en separat kamera riktad mot spegelns egen figur i spelet.

- [Utseendemenyn med Slumpa och Återställ till Olof](unreal-menu.png)
- [Efter ändring till 150 cm, rutig tröja, glasögon och hörlurar](unreal-edited.png)
- [Återställd till 186 cm och vinterns vinröda tröja](unreal-reset.png)
