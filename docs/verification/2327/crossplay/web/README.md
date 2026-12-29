# Webbens del av samspelsprovet i #2327

Kör från projektroten under Linux med Node 24, Playwright och Chromium. Välj vid behov installationerna med `PLAYWRIGHT_MODULE` och `CHROME_PATH`. Skapa en tom samordningskatalog för varje prov. Använd samma port och katalog för båda klienterna.

```sh
dir=docs/verification/2327/crossplay/web
testdir=$(mktemp -d)
mkdir "$testdir/link"
port=28144
LUNDEN_DEV_LOOPBACK=1 node cloudflare/dev.mjs "$port" &
worker=$!
# Anslut Windowsklienten till den lokala Worker-processen före webben.
BROWSERTEST_SLOTS=1 tools/browsertest.sh node "$dir/run.cjs" "$port" "$testdir/link" "$testdir/web"
kill "$worker"
```

Webben kör den publicerade GitHub Pages-versionen i en ny profil med namnet Prov Webb. Skriptet jämför klientens BUILD och CONTENT med version.json. Spelsidan får läsa statiska resurser från Pages och Three.js från jsDelivr. Service workers är avstängda. Parametern cloud pekar på worker.invalid och Playwright skickar dess HTTP-anrop och /players-socket till 127.0.0.1 på vald port. Övrig nättrafik från sidan spärras. Körningen prövar inte den publika Cloudflare-tjänsten.

## Samordning

1. Stå still med Windowsfiguren på plan, fri mark, med horisontell blick och minst tre meter fritt framför. Ett tomt namn går bra. Webben använder den enda andra spelarens mottagna position och riktning för att placera sig 2,8 m framför spelaren, vänd mot denne. Den programmerade placeringen ingår inte i gångmätningen.
2. Vänta på `web-ready.json` efter webbens första bild. Ta en Windowsbild, gå 0,7–1 m i sidled i Windows, stanna och skapa den tomma filen `windows-moved` i samordningskatalogen.
3. Webben väntar in minst 0,35 m uppmätt horisontell förflyttning hos medspelaren och tar en andra bild. Sedan håller den ned D för att själv gå i sidled, kontrollerar att den nya positionen skickats och tar en tredje bild.
4. Vänta på `web-moved.json`. Ta den andra Windowsbilden och kontrollera att webbfiguren förflyttats. Skapa `windows-seen` för att avsluta webbprovet.

Granska bilderna before.jpg, after.jpg och walk.jpg även visuellt. Att figurens mitt projiceras innanför bildkanten utesluter inte att ett hinder skymmer den. I result.json finns bland annat projicerad mittpunkt, figurernas positioner i meter, registrerade ändringar i nättrafiken och eventuella sidfel. Tider för mätningarna är Unix-tid i millisekunder.

## Torrprov

För att prova webbskriptet utan Windows, använd en separat port och katalog. Starta `node "$dir/probe.mjs" "$port" "$testdir/link" &` när den lokala servern är redo före webbkommandot. Den anonyma simulerade medspelaren hanterar filerna automatiskt och kontrollerar att den tar emot båda webbpositionerna. Håll torrprovets bilder och resultat åtskilda från bevis för installerad Windowsklient.
