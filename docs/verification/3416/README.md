# Möbler och prylar per spelare (#3416)

Provet använder lokala testspelare utan rum. Vardagsrummet visas från samma plats i webben och Unreal.
Kameran står vid (410, 850, 162) cm och ser mot (410, 1130, 65) cm med 60° horisontell bildvinkel.
Rumsbilderna är 960 × 600 och spelarväljaren 1280 × 720. Jämför särskilt soffan, bordet och prylarna framför fönstret.

| Steg | [Webb](web/web.json) | [Unreal](ue/result.json) |
| --- | --- | --- |
| A väljer av | [Tomt rum](web/a-off.png) | [Tomt rum](ue/a-off.png) |
| Ny spelare B | [På från början](web/b-on.png) | [På från början](ue/b-on.png) |
| B väljer på, sedan tillbaka till A | [A har kvar av](web/a-return.png) | [A har kvar av](ue/a-return.png) |
| A återställer hemmet | [På från början](web/a-reset.png) | [På från början](ue/a-reset.png) |

## Upprepa

1. Börja med en tom lokal sparning, välj A och slå av **Möbler och prylar** och **Ljud** under Paus → Inställningar.
2. Starta som en ny B. Kontrollera att möblerna syns och ljudet är av. Slå av och på möblerna, slå på ljudet och ändra huvudvolymen.
3. Starta igen med A. Möblerna ska vara dolda, ljudet och volymen gemensamma. Godkänt [möbleringsläge](ue/a-edit.png) visar möblerna.
4. Välj av för A igen. Återställ A:s hem. A ska nu se möblerna. Slå av dem igen och byt via [Byt spelare](ue/players.png) till B. B ska fortfarande se dem.

Webbprovet använder en tom Chromium-profil med lokala filer, omladdningar, webbens möbelknapp och en godkänd upplåsning.
Det kontrollerar att A:s nyckel går från `0` till `1` vid redigering och tas bort vid återställning.
B saknar först nyckel och behåller sedan sitt eget `1`. Ljudkontrollerna gäller Unreal.

Webbprovet behöver Three 0.170.0 i `node_modules/three` och Playwright med Chromium. Ange vid behov sökvägen till Playwright-modulen med `PLAYWRIGHT_MODULE`.

```sh
tools/browsertest.sh node tools/unreal-engine/tests/furniture-profiles.cjs /tmp/furniture-profiles
python3 tools/unreal-engine/tests/save_isolation_test.py
```

Kör följande från projektroten i PowerShell i en separat Unreal-byggkopia med importerad värld och aktuella resurser.

```powershell
.\tools\unreal-engine\run-python.ps1 tools/unreal-engine/python/build_save.py --check
.\tools\unreal-engine\run-python.ps1 tools/unreal-engine/python/build_players.py --check
$test = "unreal/Lunden/Content/Python/test_furniture_profiles.py"
if (Test-Path $test) { throw "Testfilen finns redan" }
Copy-Item tools/unreal-engine/tests/test_furniture_profiles.py $test
try {
    .\tools\unreal-engine\run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_furniture_profiles
} finally {
    Remove-Item $test
}
```

Provet lägger undan sparfilerna under körningen och skriver bilder och mätningar i
`unreal/Lunden/Saved/FurnitureProfiles3416`. För den ursprungliga versionen används samma prov på
`57ae3b145` med `-ExtraArgs "-LundenProfilesBefore"`. Förebilderna finns i ärendets bildkommentar.

## Sparfiler

Före ändringen läste B listans `false` från A. När B satte `true` blev soffan synlig även hos A.
Efter ändringen var listan fri från `furniture` vid alla sju avläsningar.
Soffans synlighet och kollision var båda av för A, båda på för B och båda av igen vid återkomsten till A.
Upplåst möblering sparade `true` hos A. A dolde möblerna igen. Efter återställning saknade A nyckeln och såg möblerna.
Ljudet var av med huvudvolym 35 % för A och nya B. När B slog på ljudet och ändrade till 65 % följde
båda ljudvalen med till A och överlevde A:s återställning.

- För bytena A → B → A avslutades spelsessionen vid varje byte. Varje inaktiv spelares sparfil jämfördes byte
  för byte, även när A redigerade och återställde sitt hem. Vid ett sista byte till B via spelarväljaren
  syntes möblerna och B stod vid (410, 850) cm med 0 cm horisontellt fel.
- Provet läste `save-v0.sav` och lade till ett lokalt möbelval innan den första spelarlistan skapades.
  Sedan simulerades en äldre lista med ett gemensamt val och B aktiv. Direktbyte till A förde valet till B
  en gång. Ett kvarliggande motstridigt värde i listan ändrade inte det personliga valet. Även efter en
  separat ändring av utseendet fanns placeringen vid x = 320 cm, föremålet `q1` i plats 2 och kaffevolymen
  0,25 kvar. Återställning direkt från en äldre lista tog bort A:s möbelval utan att ändra B:s val.
- Båda SaveGame-klasserna var byteidentiska före och efter bygget. Sparversionen är fortsatt 3.
  Båda byggarnas `--check` godkändes. Spelarväljarens tillfälliga kompileringsfel när graferna ersattes
  följdes av automatisk omkompilering i en ny editor med 0 fel och 0 varningar.

Före- och efterproven kördes i Windows i den importerade världen med #3412, #3414 och #3415.
Båda godkändes med en varning om tidsgränsen för editorns externa uppkopplingskontroll.
Även de tre befintliga Unreal-proven `test_players`, `test_reset` och `test_save` godkändes, liksom de tio lokala proven i `save_isolation_test.py`.
Ändringen är i de gemensamma Unreal-resurserna för Windows och Linux. Linux-editorn saknades här.
Inget delat rum anslöts. Provet simulerade ett avbrutet migreringsförlopp genom en kvarliggande nyckel
utan att framkalla faktiska skrivfel.
