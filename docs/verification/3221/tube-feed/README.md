# YouTube på datorerna och laptopens klippflöde i Unreal (#3221)

**YouTube på en dator.** Startappen bär nu datorernas film som hemma-TV:ns: `select`, `play`, `pause`, `seek` och `stop`, och datorns rad har filmen, om den spelas och var den är (`SharedComputers.cs`). I spelet (`lime_youtube.py`, alla sju datorerna) väljer man YouTube med 4 (Y på handkontrollen) när man styr datorn. Då öppnas samma filmdialog som för hemma-TV:n, med datorns namn som rubrik. Sökning, val, Spela/Pausa/10 s/Stäng av och "Titta i webbläsaren" fungerar som där, och när dialogen stängs släpps kontrollen. Rummets film täcker skärmen för alla i rummet: filmens bild, titel, spelar eller pausad med rummets tid och vem som styr. Som för TV:n och bion visas bilden och inte själva filmen (#3020).

**Laptopens klippflöde.** Utan rum är laptopen webbens Klipp-app (`src/laptop.js`). E på skärmen slår på och sveper sedan till nästa klipp, och E på tangentbordet slår på och av. Var sjunde sekund glider nästa klipp upp, och varje klipp som visas räknas i statistiken (`clips`). Klippen bakas från webbens egen ritkod (`export-laptop-clips.mjs`), medan fönstret runt dem ritas i spelet (`lime_clips.py`). Avstängd är laptopens skärm svart, som på webben, och inte längre en lokal Klossar-dator.

## Verifiering

Bygger på `origin/main` f6216535, med en fullständig synk från CI-exporten `c107bdde44bea30b` (47 av 47 slutkontroller). Kört med Unreal 5.8.4 på Windows (D3D12, offscreen, `-FixedFps 20`).

- `test_home_computers.py` gav 41 av 41 godkända kontroller ([resultat](result.json)). Testet täcker de tidigare stegen och dessutom:
  - Laptopen: E slår på flödet, E sveper till nästa klipp och flödet glider vidare av sig självt. Statistikens `clips` räknar varje klipp en gång (6 i körningen). E på tangentbordet slår av och på.
  - YouTube på Speldatorn: 4 frågar rummet efter YouTube, och dialogen öppnas med titeln "Speldatorn". Sökningen går till startappens CinemaBridge, och ett val skickar `select` och sedan `release`. Filmens bild och titel visas, även en annan spelares pausade film.
- Startappens tester (Linux dotnet): kommandona, raderna mot den uppdaterade `wire/computers-shared.json` (där spelet nu också väljer och pausar en film) och livetestet mot en lokal Worker med en webbspelare byggd på webbens egen kod. I livetestet syns webbens film i spelets rad, och spelets `select` och `pause` når webbspelaren.

![Laptopen, webben till vänster och Unreal till höger](feed-pairs.jpg)

![YouTube på Speldatorn i Unreal](tube-unreal.jpg)

**Kvarstående skillnader:** I Unreal är menytexten till vänster i Klipp mindre, och laptopens roséguld är ljusare (tillagt i #3096). Spelfigurens utseende i spegeln skiljer sig mellan bilderna, eftersom testerna har olika standardutseende. Klippens musik är inte porterad. Webben visar själva YouTube-filmen, medan Unreal visar filmens bild (#3020, avsiktlig avvikelse). Den som styr ser startsidan medan den väljer film.
