# Pausknapp, statistik och ljud i Unreal (#3408)

Windows 11, Unreal Engine 5.8, 29 december 2026. Bilderna kommer från Play In Editor på L_Lunden. Samma Blueprint-filer används på Linux. Jag har bara kört spelet på Windows.

## Prov i spelvärlden

![Pausknappen till vänster om kompassen](hud.png)

Startskärmen döljer pausknappen. När man spelar är den den enda knappen bredvid kompassen. Provet öppnar menyn med fri pekare och aktivt mätverktyg. Spelet pausas, mätningen avslutas och knappen döljs tills spelet fortsätter.

![Statistik under Spel i Inställningar](settings.png)

Statistik ligger först under Spel. När man stänger statistiken kommer man tillbaka till Inställningar. Med tangentbord eller handkontroll återgår fokus till Statistik.

![Ljud av med reglagen kvar på 40, 65 och 80 procent](sound.png)

Provet växlar ljudet i båda riktningarna. Reglagen för huvudvolym, musik och ljudeffekter behåller sina värden. Ljudet stängs av genom att ljudmixen sätter volymen på SC_LundenMaster och dess underordnade ljudklasser till noll. Det separata värdet `audio.muted` avgör om huvudreglagets sparade värde används.

[Statistik med medaljer](stats.png) · [Utseende efter ombyggnad](look.png)

## Resultat

Båda byggkontrollerna och båda menyproven gick igenom. Första fokusprovet visade att Utseende från #3399 saknade fokus på Nästa. Efter att `build_menu_views.py` uppdaterat de åtta vyerna med samma menyversion klarade alla 16 kontroller av fokus och återgång provet. Loggen från L_Lunden innehöll också varningar om köksobjekten Drinks och FrozenMeals, en tidsgräns för nätverkskontrollen och ersättningsteckensnitt för minustecknet.

Vid en separat omstart med 40 % huvudvolym, 65 % musik och standardvärdet 100 % för ljudeffekter visade menyn fortfarande Ljud AV. När ljudet slogs på behöll alla tre reglagen sina värden.

Även `test_pause_audio` gick igenom. Ett stegljud gav toppvärdena 2 595 före avstängning, 0 i tyst läge och 2 039 efter påslag i mixerns 16-bitarsinspelning. Mixern mäter före utgången till högtalarna, som hålls tyst. WASAPI rapporterade att enheten saknade stöd för råläge och att 48 kHz omvandlades till 96 kHz.

Knappens yta var 44 × 44 i HUD:ens koordinater, centrerad i höjd med kompassen med 12 enheters mellanrum. Den dolda editorn gav ingen cachad geometri på den tomma provnivån. Provet läser därför koordinaterna i CanvasPanelSlot och kontrollerar att knappen kan ta emot klick och att ikonen och föräldern inte fångar dem. Det provar ingen pekarhändelse från operativsystemet.

## Metod

Kör från projektroten med PowerShell. Kopiera de tre provskripten från `tools/unreal-engine/tests` till `unreal/Lunden/Content/Python` för provet. Alla tre använder `save_isolation` för att lägga undan och återställa befintliga sparfiler.

```powershell
tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_ui.py --check
tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_menu_views.py --check
tools/unreal-engine/run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_menu_keys
tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_ui
tools/unreal-engine/run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_pause_audio
```

`test_menu_keys` använder knapparnas OnClicked och skickar piltangenter, Enter, Esc, styrkors, A och B via en virtuell Slate-användare. Det kontrollerar även tangentfokus när var och en av åtta vyer öppnas och stängs. `test_ui` kontrollerar bland annat menykommandot för Esc, startskärmen och återställningen av inställningar över två spelstarter. Proven använder ingen fysisk mus eller handkontroll. De kontrollerar värden och knappar utan att mäta ljudet från högtalarna.

Möbler och prylar hör till #3409.
