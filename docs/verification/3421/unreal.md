# Ansiktsval i Windows-spegeln · #3421

Provet öppnar **Utseende** genom spelets meny i Unreal Engine 5.8 på `L_Lunden`.
Det använder knapparnas klickhändelser. Det simulerar ingen fysisk musrörelse.
Sparplatserna läggs åt sidan under provet och återställs när spelvärlden stängts.

## Menyn

![Vanligt namn med nio ansiktsval](ordinary-menu.png)

![Olof-namn med porträttet valt](menu.png)

![Samma namn efter valet Avlångt](selected-menu.png)

## Figuren

| Olofs porträtt | Avlångt med samma kläder |
| --- | --- |
| ![Porträtt](edited.png) | ![Valt ansikte](selected.png) |

| Avlångt direkt | Markerad käke | Tillbaka till Avlångt |
| --- | --- | --- |
| ![Direkt från koden](direct.png) | ![Markerad käke](jaw.png) | ![Avlångt igen](again.png) |

Menyn är fångad direkt i spelvyn. Närbilderna kommer från en separat kamera
riktad mot spegelfiguren eftersom själva spegelytan blir svart i dolt PIE.

## Så kördes proven

1. Bygg med `build_save.py` följt av `build_avatar_looks.py --choices-only`
   genom `tools/unreal-engine/run-python.ps1`. Kontrollera båda med `--check`.
2. Lägg respektive prov från `tools/unreal-engine/tests` i
   `unreal/Lunden/Content/Python`. Kör `tools/unreal-engine/run-tests.ps1 -WithRhi`
   med `-Filter Editor.Python.Lunden.test_session_start_look`.
   Bilder och kontrollresultat skrivs till `Saved/SessionStartLook2837`.
3. Utöver startprovet kördes `test_avatar_choices`, `test_avatar_looks`,
   `test_save` och `test_reset` med samma filterprefix.

## Resultat

- Alla 51 utseendeval gav webbens förväntade kod i komponenten och vid 130
  knapptryck i spegelmenyn. Testets mottagna spelare **Olofprov** behöll sitt
  vanliga ansikte, och dess figur matchade spegelfiguren.
- Utseendeprovet kontrollerade 16 koder med 56 fält var och 34 gränsfall.
  Sparprovet med migrering från version 0 och provet av **Återställ hemmet**
  gick igenom.
- Efter den sista ändringen av tillbehörens passform kördes
  `test_session_start_look` igen med [130 godkända kontroller](result.json)
  över fyra spelsessioner. Både Save och Avatar klarade byggarnas
  omkontroll. Under spelprovet nådde Unreals HTTP-kontroll av
  `generate_204` sin tidsgräns på tre sekunder.
- Provet väljer alla nio vanliga ansikten och kontrollerar att slumpningen
  byter ansikte utan att ändra övriga val. Det provar också ett byte till
  Olof och tillbaka. Bara porträttet ger `s9` i nätverksramen.
  Efter omstart med samma namn var koden i sparfilen, spegeln och
  nätverksramen identisk. Ett annat Olof-namn fick sitt vanliga startporträtt.
- Under paus växlade provet från porträttet till **Avlångt**, vidare till
  **Markerad käke** och tillbaka till **Avlångt**. Glasögonens
  `olof_specs` gick från 1 till 0. Alla elva formvikter för **Avlångt**
  stämde med direktvalet. Glasögonen sitter över ögonen och skägget täcker
  hakan i båda lägena. Hårfästet är lite rakare i den pausade vyn än i
  bilden från direktvalet.
