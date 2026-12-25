# Synliga dammtussar och bordssmulor från tuggor i Unreal (#2900)

Prov 2026-12-25 i PIE på `L_Lunden` (D3D12 utan fönster, `-RenderOffScreen`), `run-tests.ps1 -WithRhi -Filter
"Editor.Python.Lunden.test_mess_look+Editor.Python.Lunden.test_sandwich"`: 2 godkända, 0 fel. Webbilderna togs med
`tests/mess-look-web.cjs` (headless Chromium, samma punkter, kameraläge, 480 × 300 och 60 graders vy).

| | Windows | Webben |
|---|---|---|
| Damm i köket, 1,2 m ovanför | ![Windows](windows-damm.png) | ![Webben](web-damm.png) |
| Smula efter en tugga över matbordet | ![Windows](windows-bordssmula.png) | ![Webben](web-bordssmula.png) |

`windows-dammfritt.png` är samma vy utan damm (jämförelsebilden till pixelprovet).

**Dammet.** `M_LundenMessDust` var genomskinligt och syntes inte på golvet. Nu är det maskerat och belyst som smulorna, i
webbtexturens två grått, med klumpar och fibrer. `test_mess_look`: 930 av 3 600 pixlar runt fläcken ändras (krav 20 %),
medelljusheten sjunker 10,4 steg, hörnet är oförändrat (`unreal-result.json`, `dustPixels`).

**Tuggorna.** `BP_LundenMess.BiteCrumb` följer webbens `fromEvent('bite')`: smulan (`per.bite` 0,25) hamnar på den högsta
hårda ytan högst 75 cm under mackan, annars vid fötterna.
- Över matbordet hamnar smulan på bordet (yta 2, 75,4 cm). Över köksbänken hamnar den på bänken (yta 3, 93 cm). Mer än 75 cm
  över bordet och över fritt golv hamnar den vid fötterna (yta 0). Smulorna sparas med sin yta.
- Med vanliga klick i `test_sandwich` (54 kontroller) åts mackan i köksgången. Mackan hölls över bänken, så smulan
  hamnade på bänken (`unreal-sandwich-result.json`, `biteCrumbs`).

**Synliga skillnader**
- Windows tuss är en jämnare grå rund fläck. Webbens är mjukare i kanten och har tydliga mörka trådar. Det är en
  utseendeskillnad, en rad till #3096.
- Webbilden av dammet lägger tussen på golvbeläggningens ovansida (7 mm, `lift` i `web-summary.json`). Webbens eget
  `dust()` lägger dammet på våningens golvhöjd 0. Där döljs det under beläggningen, så webbspelets damm syns inte på
  entréplanet. Detta är ett eget `Bugg:`-ärende för webben.

Inte provat: delningen av en bänksmula från tugga (`worktop` från yta 3) mot en lokal Worker. Trådformatet är oförändrat,
och `worktop` tas redan emot.
