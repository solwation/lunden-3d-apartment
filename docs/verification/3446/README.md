# Sista stegen vid stängning i Windows (#3446)

## Varför stegen försvann

Vid stängning kan Unreal koppla loss figuren före sparkomponentens EndPlay.
Då saknade SavePlace en figur att läsa från och platsen från tvåsekunderstimern låg kvar.
[Det installerade provet i 0.2.32](../2327/0.2.32/windows/README.md) tappade 148,2 cm.
På samma sätt låg Y kvar på −1200 cm i utvecklingsvärlden på f40b290e8 efter W i 940 ms
och fönsterstängning 1907 ms efter föregående skrivning.

Komponenten håller nu senaste position och kontrollrotation i minnet efter rörelsen varje bildruta.
Den läser fortfarande figuren direkt om den finns vid avslut. Den sparar i aktuell fil först
efter kontroll av spelarens id. Profilbyte och återställning ska därmed inte få en gammal position.
Sparformatet är kvar på version 3.

## PIE med kontrollerad frånkoppling

Kör build_save.py och dess --check via run-python.ps1 och sedan
`tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_save`.
UE 5.8.4 gav ett godkänt prov utan testvarningar.
[Mätvärden från PIE](pie.json) utelämnar lokal sökväg och slumpade id:n.

- Tvåsekunderssparningen kontrolleras först. Testet stoppar sedan timern, går ytterligare
  150 cm i X och −90 cm i Y, ändrar riktning, pausar och kopplar loss figuren.
- Filen och omstarten gav samma (1384,5, −768,9, 94,65) cm och (15, −47, 0) grader.
  Avvikelsen blev 0 cm och 0°. Identitet, namn, utseende och inställningar följde med.
- Efter byte till en ny profil avvisades den gamla kontrollerns sparning. Även efter EndPlay
  hade den nya spelaren tom startkarta. En annan kartas position ignorerades och migrering
  från version 0 behöll position och riktning.

## Windows med riktigt spelfönster

Kör den byggda projektkopian med UE 5.8.4 på Windows i en tom provmapp, exempelvis i PowerShell
med `$editor` och `$project` satta till sökvägar för UnrealEditor.exe och Lunden.uproject.
Behåll samma provmapp mellan omstarter.

```powershell
$probe = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
& $editor $project -game -LundenNoStartMenu -windowed -ResX=1280 -ResY=720 -ForceRes -d3d12 -unattended -nosound -nosplash -NoLiveCoding -NoP4 -NoScreenMessages -NoCrashDialog "-UserDir=$probe"
```

1. Kör [pose.py](pose.py) från en andra terminal med `python pose.py "$probe\Saved\SaveGames\LundenSave.sav" --watch`.
   Den läser enbart filen och visar dess ändringstid i ms, position i cm och kontrollrotation i grader.
2. Vänta in en ordinarie skrivning på basketplanen. Gå framåt med W i 900 ms. Stäng via fönstrets kryss
   före nästa tvåsekundersintervall. I provet skickades WM_CLOSE till spelfönstret på eget skrivbord.
3. Starta igen och jämför platsen. Gå bakåt med S i 745 ms direkt efter en skrivning, tryck Esc och stäng från paus.
4. Starta igen, gå med W i 940 ms och stå still i minst tre sekunder före stängning.
   Jämför sista autosparningen med filen efter avslut.

Alla positioner nedan avser Unreal Y. X var 287,5 cm, Z 95,85 cm och kontrollrotationen (0, 90, 0) grader.
Tiderna utgår från senaste skrivning före tangenttryckning.

| Prov | Y före (cm) | WM_CLOSE (ms) | Första skrivning efter WM_CLOSE | Y i slutfil (cm) | Y efter omstart (cm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gång | −1200 | 1658 | +37 ms | −1059,1016 | −1059,1016 |
| Paus | −1059,1016 | 1934 | +29 ms | −1176,3020 | −1176,3020 |
| Autosparning | −1176,3020 | 4376 | +63 ms | −1024,6861 | −1024,6861 |

Vid gång och paus innehöll filen den gamla platsen ända tills fönstret stängdes.
På båda vägarna loggade EndPlay `LUNDEN_END_PLACE last frame saved` och de
efterföljande skrivningarna behöll värdet. Därmed sparades även de sista 140,9 respektive
117,2 cm. I kontrollen fanns den nya platsen redan efter 2029 ms och igen efter 4015 ms.
Samma testprofil användes i hela serien.

### Resultatbilder från spelfönstret (2560 × 1440)

- [Start på basketplanen](live-1.jpg), [efter gång](live-2.jpg) och [första omstart](paused-1.jpg).
  Jämför häcken och det runda tornet till vänster.
- [Pausmenyn efter stegen bakåt](paused-2.jpg) och [platsen efter andra omstarten](normal-1.jpg).
  Pausmenyn har en egen kameravy.
- [Efter vanlig autosparning](normal-2.jpg) och [efter tredje omstarten](verify-1.jpg).

Testet använde utvecklingsvärlden i Windows med de ombyggda sparresurserna.
Ingen signerad utgåva har byggts eller ändrats i detta prov. Samma startfel kring
GameFeatureData och motorns Pythonverktyg förekom i utvecklingsläget före och efter ändringen.
