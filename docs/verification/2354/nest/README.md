# #2354: smarta högtalare och smartskärm i Unreal

Unreal 5.8.4, Windows, D3D12 utanför skärmen, fixerade 20 bilder/s. Källa: grenen `w11/2354-next` ovanpå `e28f7fbe4`.

`tests/test_nest.py` gick grönt (`LUNDEN_NEST_TEST_OK`, resultatet i [result.json](result.json)): tidsorden som webbens
`timePhrase`, datumraden, riktig E på skärmen i köket och högtalaren i vardagsrummet, tolv svar utan upprepning,
musikens dämpning till 0,45 och tillbaka, samt strömavbrott. Ljuden är bakade och spelas, men är inte inspelade eller
jämförda med webben.

Samma ställe på webben och i Unreal (webbbilderna är utsnitt utan HUD, Unrealbilderna har 40° synfält):

| Webb | Unreal |
|---|---|
| ![Skärmen i vila, webben](web-hub-idle.png) | ![Skärmen i vila, Unreal](unreal-hub-idle.png) |
| ![Skärmen svarar, webben](web-hub-talk.png) | ![Skärmen svarar, Unreal](unreal-hub-talk.png) |
| ![Högtalaren svarar, webben](web-living-talk.png) | ![Högtalaren svarar, Unreal](unreal-living-talk.png) |

Kända skillnader: väderikonen saknas i Unreal (bara ordet), ingen röst (motorn har ingen svensk), och E svarar direkt i
stället för att öppna webbens meny med ljuslägen.
