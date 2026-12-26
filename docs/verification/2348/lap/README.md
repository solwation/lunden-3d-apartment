# Kjolen och klänningen i knät (#2348)

Windows, Unreal 5.8.4, dolt (`run-tests.ps1 -WithRhi`), `test_avatar_looks_capture` med raderna `CODE:sit` /
`CODE:sitfront` (sittande pose 1 utan stol, från sidan och framifrån). Webbsidan: `avatar-looks.html?sit=1` / `?sit=front`
(`applyRestPose` pose 1).

- `*-310231011177p3-sit*.png`: A-kjolen från sidan och framifrån.
- `*-012341100177p4-sit*.png`: klänningen från sidan och framifrån.

Kjolen ligger på låren i stället för att stå rakt ut som i bindposen: `StepSkirt` läser knäts läge mot låret och sätter
kjolbitarnas sju morfer (`avatar-parts.mjs` `SKIRT_MORPHS`, kontrollerade mot webbens `drapePoint` i 3048 hörn). I
sittande pose blev vikterna drape/back/sag 1 på båda sidor och tuck 0 (knäna ihop), som webbens `clothSignal`.
Skillnader: händerna vilar på låren på webben men hänger vid sidan i Unreal; webbens kjol visar en ljus springa mitt
fram; Unreal har riktiga skuggor (#2952).
