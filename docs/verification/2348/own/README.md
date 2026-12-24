# Egna hållna saker: till andra och i spegeln (#2348)

Windows, Unreal 5.8.4, dolt och utan ljud.

- `test_own_held.py` (`run-tests.ps1 -WithRhi -FixedFps 20`): godkänt. Alla 112 bär-id som handen känner skickar samma
  `hi` eller `h` som `held_kinds.py` säger, ficklampan tänd och släckt, tom hand. I hallspegeln håller den egna figuren
  koppen, en kartong med båda händerna och en soppåse hängande; saken sitter på sitt läge från handleden, syns bara för
  spegelns kamera, och en släppt sak försvinner.
- `test_peer_held.py`: godkänt efter att posekoden delats med spegeln.

Bilderna: `unreal-mirror-cup` och `unreal-mirror-box`. I lådbilden håller handen fortfarande koppens modell framför
kameran, eftersom provet byter vad handen håller utan att byta föremål. Bärposerna är desamma som webbens i
[../held/](../held/README.md) (`web-held-cup.png`, `web-held-box.png`).

Första person är oförändrad: webben visar inte heller någon modell på den egna kroppen (`setSelfView`, kameran äger det
som hålls). Förstapersonsarmarna döljs nu för spegelns kamera; förut svävade de i spegelbilden.

Inte provat: två riktiga spelklienter, och teckningen (`paper`) i handen.
