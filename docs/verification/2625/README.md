# #2625: återställ en spelares hem i Unreal

Webbens "Återställ hemmet" (`src/reset.js`, `RESET_KEEP`) finns nu i Windows-spelets meny: knappen
**Återställ hemmet** frågar först (samma text som webbens dialog, utan de delade teckningarna som Windows inte har än),
Avbryt stänger, Återställ tömmer bara den aktiva spelarens hem och startar om kartan vid START.

Prov (UnrealEditor 5.8.4, Windows, `-RenderOffScreen`): `tools/unreal-engine/tests/test_reset.py`, 16 av 16 steg
godkända: [reset-result.json](reset-result.json).

- **Två spelare i editorn.** "Andra" och "Testspelare" får var sitt hem (plats, flyttade saker, hand och inventarie,
  köksvärden, utseende, Limes bästa poäng och en djurbok). Återställning av Testspelare behåller namn, id och utseende,
  tömmer resten och tar bort hennes Lime-poäng. Den andra spelarens sparfil och Lime-poäng, båda djurböckerna och
  spelarlistan (de delade inställningarna) är oförändrade byte för byte, och den andra spelarens hem finns kvar.
- **Menyn i Play In Editor.** Avbryt ändrar ingenting. Med en delad sak som rummet säger att vi håller skickas just den
  hem (`shared	th	o0	home`), inte den som någon annan håller. Kartan startar om vid START (287,5; −1200), inte på
  platsen där spelaren stod före återställningen, med tomt hem, och den andra spelarens sparfil är fortfarande orörd.

Bygg: `build_save.py`, `build_reset.py` och `build_ui.py` (två körningar, 6 menyknappar) med `--check` godkända.
Regression: `test_ui` godkänd (nullrhi).

![Återställningsdialogen över pausmenyn](reset-dialog.png)

Dialogen "Återställa hemmet?" över pausmenyn i Play In Editor, med knappen Återställ hemmet i menyn under.
Spelvyn bakom är mörk eftersom menyn pausar spelet medan bilden tas i editorn.
