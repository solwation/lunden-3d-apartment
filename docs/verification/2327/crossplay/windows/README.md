# Windowsprovet i #2327

Använd WSL, Windows PowerShell, .NET 10 och den signerade testinstallationen 0.2.31 från #3392. Välj en ny, tom katalog för bryggbygget. Reservera `C:\LundenBuilds\test2327` för provet, med en tom profil vid första körningen. Starta en isolerad Worker på port 28144 enligt [webbprovet](../web/README.md). Stäng inga andra spelprocesser för att göra plats. Skriptet avbryter vid pågående spel eller mindre än 6 GiB ledigt.

Från projektroten i en terminal med WSL-åtkomst till Windows körs följande.

```bash
dir=docs/verification/2327/crossplay/windows
build=$(mktemp -d)
win=/mnt/c/LundenBuilds/test2327
python3 "$dir/prepare.py" "$win"
bash "$dir/bridge.sh" "$build"
bridge=$build/unreal/Harness/bin/Release/net10.0/Lunden.Launcher.Tests.dll
bash "$dir/launch.sh" first "$bridge" 28144 160
```

Skriptet startar spelets installerade Shipping-fil med egen sparmapp och förbigår startmenyn. Det använder ett privat skrivbord. Bara spelets eget fönster får tangenter, bildanrop och stängningsmeddelande. Ljudprovet sänker spelsessionens volym till 0,0001, läser den egna processen via WASAPI och skriver enbart nivåer. Ursprunglig volym återställs före stängning. På den första körningen hämtades slutkoden från fel .NET-objekt efter att processen avslutats. Nu används handtaget från CreateProcess. Andra körningen gav slutkod 0.

Kör en rad i taget i en annan terminal med samma dir och win. Invänta en position i first.frames och sedan bekräftelsen i first.done efter varje bild och tangent. Vänta mellan rörelserna så att spelaren stannar. Kontrollera bilderna och vänta minst tre sekunder före stängning.

```bash
bash "$dir/control.sh" first shot 1
bash "$dir/control.sh" first key 83 970
bash "$dir/control.sh" first key 32 170
bash "$dir/control.sh" first key 27 100
bash "$dir/control.sh" first shot 2
bash "$dir/control.sh" first key 27 120
bash "$dir/control.sh" first key 87 2130
bash "$dir/control.sh" first key 83 2340
bash "$dir/control.sh" first shot 3
bash "$dir/control.sh" first close
```

När processen och bryggan avslutats, starta `bash "$dir/launch.sh" second "$bridge" 28144 440` med samma profil. Ta bild 1 direkt. Vid snabb återstart kan den gamla figuren synas under rummets frånvarotid (#3406). Invänta att den lämnat rummet och ta bild 5. Håll spelaren aktiv med ett hopp vid behov innan två minuters stillastående, låt den landa innan webbfiguren placeras. Använd fullständig Chromium enligt tools/browsertest.sh. Ge inte CHROME_PATH sökvägen till headless-shell.

Följ [webbprovet](../web/README.md) för filsignalerna. Vid web-ready och web-moved, kopiera peers.csv från respektive körnings utskrivna bryggkatalog till second-2.csv respektive second-3.csv i en privat arbetskatalog och ta bild 2 respektive 3 i Windows med motsvarande shot-nummer. Mellan bilderna används `bash "$dir/control.sh" second key 68 500` och windows-moved. Efter windows-seen och webbens slut stängs fönstret med `bash "$dir/control.sh" second close`. Utan kommando stänger provet fönstret vid tidsgränsen. Kör sedan följande med webbens resultatkatalog och den privata arbetskatalogen.

```bash
python3 "$dir/measure.py" "$win" "$web" "$packets"
```

Publicera bara sammanställningen och granskade bilder från det isolerade provet. Råa rumspaket kan innehålla andra fält än de som mäts.
