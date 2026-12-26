# Ytterplagg i utseendemenyn (#2348)

Windows, Unreal 5.8.4, dolt (`run-tests.ps1 -WithRhi`). Webbsidan: `avatar-looks.html` (`capture-avatar-looks.cjs`), där en
look med ytterplagget "Alltid på" (`outerMode` 1) nu bär det, som `src/ghosts.js` `wornOf` efter `stepOuter`.

- `web-310231011177p3.png` / `unreal-310231011177p3.png`: looken utan ytterplagg.
- `web-310231011177p3m12.png` / `unreal-310231011177p3m12.png`: samma look med jacka, alltid på.
- `web-444321113200m15.png` / `unreal-444321113200m15.png`: kappa, alltid på.

Skillnader: Unreal har riktigt solljus med skuggor (kjolens skugga på låren), webbsidan platt ljus (#2952). Webbens kjol
visar en ljus springa mitt fram som Unreal inte har.

`test_avatar_choices` (PIE på L_Lunden): menyns val är `avatar-looks.json`:s (Ytterplagg och Ytterplagg på sist under
Kläder), `SetChoice` stämmer med webben i 50 prov, och slutlookens jacka (automatiskt läge, inomhus vid hallspegeln) är på
spegelfiguren medan menyn är öppen, kvar direkt efter Klar och av efter `takeOffDelay` (4 s) inomhus:
`{"menuOpen": true, "justClosed": true, "afterDelay": false}` ([resultat](choices-result.json)).
`avatar-looks.mjs --check`: 4000 looks, 16 prov och 197 400 menyval stämmer med webbens customizer.
