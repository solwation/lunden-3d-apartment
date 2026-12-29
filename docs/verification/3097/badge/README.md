# Namnskylten på bollplanen (#2826 i #3097)

## Jämförelse

[Webbens referens](03-reconnected-web-armed.png) visar Åsa med 20 poäng och tio liv samt Bo med tre poäng. [Rumsdata](badges-web.json) visar båda observatörerna före frånvaro, vid ändrad poäng och efter återanslutning. Den obeväpnade observatören får ingen livsrad. Testet kördes i lokal Chromium med två webbläsarkontexter mot en lokal Worker. Webben använder en grå provscen. Utseende, kläder, vapen och posering ska inte jämföras mellan proven.

Windows körde i den vanliga spelvärlden L_Lunden på bollplanen i dagsljus den 15 juni klockan 14. I [den tidigare vyn mot tegel](../before/badge-life.png) ligger poängen direkt mot stenmönstret. [På gaveln](../before/badge-gable.png) försvinner mitten av ett långt namn i den vita fasaden. Provet läser syntetiska rumsrader via samma fil som startprogrammet skriver. Inget riktigt spelarkonto behövs.

## Upprepa

1. Kör `tools/browsertest.sh node tools/unreal-engine/tests/peer-badges-web.cjs 28397 <utkatalog>` med Playwright och Three installerade. Vid behov anger PLAYWRIGHT_MODULE sökvägen till Playwright.
2. Bygg med `build_network_peers.py` efter scenexporten. Kontrollera de två spelarfilerna och materialet med `python3 tools/unreal-engine/check-peers.py unreal/Lunden/Import/measurements.json`.
3. På Windows, kopiera `tools/unreal-engine/tests/test_peer_badges.py` till `unreal/Lunden/Content/Python`. Skapa en tom separat provkatalog med en tom fil med namnet `peer-badges-2720-fixture`. Ange provkatalogen nedan. Provet ersätter peers.csv i den mappen.

```powershell
./tools/unreal-engine/run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_peer_badges -ExtraArgs '-LundenPlayersBridge=C:/LundenBuilds/solwation-3400/room3097'
```

Bilder och mätningar hamnar i `unreal/Lunden/Saved/PeerBadges2720`. För den ursprungliga versionen kördes samma sex första vyer utan mätningen av den nya plattan.

## Resultat den 29 december 2026

[Två och tre rader över tegel](04-life.png) · [Frånvarotext över gaveln](06-sky.png) · [Hjärta och namn mot himlen](07-near.png) · [Alla sju tillstånden](peer-badges.json)

Unreal 5.8.4, dolt D3D12-prov i Windows. Plattan låg kvar med nederkanten 21,82 cm under namnets fästpunkt när höjden ökade från 42,18 till 65,45 cm för Åsas tio liv. Ett äldre paket med bara namn gav 24,73 cm. Bredden gick från 87,27 till 180,36 cm för det långa namnet med frånvaromarkering. Alla rader ryms och plattan har ingen kollision. Den följer namnets befintliga vridning mot spelaren och kan därför luta något i bildens kanter. Texten är större i spelvärlden än på webben. Proportionerna utgår från den befintliga namnhöjden 16 cm. Webbens telefonpose kompletteras i Unreal med ordet borta. Skillnader i spelarnas kläder och ansikten beror också på att Windowsprovet skickar tom utseendekod. Pausknappen tillkom i #3408 mellan körningarna.

Två Blueprint-beroenden tappade referenser under bygget. Den automatiska omkontrollen av båda i en ny editor gav noll fel och varningar. Kontroll av alla tre byggstämplar och 66 anrop i Windowsmotorn godkänd. Spelprovet gick igenom med varningar för äldre köksnivåer i byggkopian. Ingen installerad klient eller Linuxkörning ingick.
