# #2616: delade saker mellan webben och Windows

Två prov på samma radformat (`th`-raderna i launcherns `Shared`-tabell, se `tools/unreal-engine/wire/README.md`):

- **Launchern mot en lokal Worker** (`node cloudflare/dev.mjs`, .NET 10 i WSL): `unreal/Launcher.Tests/SharedThingsTests.cs`.
  En webbklient med webbens `th`-protokoll och launchern i samma rum: webben tar och lägger fjärrkontrollen (`e0`),
  Windows-sidan får platsen i cm, tar den, får en nekad tagning av bollen (`o0`) som webben håller, lägger fjärrkontrollen
  på bordet och webben får samma plats och vridning. Båda ansluter igen: rummet har kvar fjärrkontrollen på samma plats
  och bollen hemma, och båda ser detsamma. Poserna kontrolleras mot exportens axelregel (`wire/things.json`).
  Resultat: [launcher-tests.txt](launcher-tests.txt) (90 godkända, 7 överhoppade Windows-prov; livsprovet 10 av 10 i rad).
- **Windows-spelet i PIE** (UnrealEditor 5.8.4, L_Lunden, `-RenderOffScreen`): `tools/unreal-engine/tests/test_shared_things.py`
  ger `BPC_LundenSharedThings` raderna i stället för rummet och trycker E. 13 av 13 steg godkända:
  [pie-result.json](pie-result.json).

![Bollen ligger där en annan spelare lade den](ball-put-by-web.jpg)

Bollen ligger på golvet i övervåningsrummet, där rummet säger att en annan spelare lade den (inte i hållaren).

![Fjärrkontrollen på bordet efter återanslutning](remote-after-reconnect.jpg)

Fjärrkontrollen på soffbordet där Windows-spelaren lade den, efter att anslutningen brutits och ett nytt välkomnande kommit.
Den röda kroppen och händerna nederst är spelarens egen figur, som scenfångsten inte döljer (provmiljön, som i #2613).
