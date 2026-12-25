# Utslagen med slappa armar, bara ritningen kvar där den föll, och ett enda ryck för skytten (#2348)

Windows, Unreal 5.8.4, dolt, utan ljud och med fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`),
`tests/test_peer_knock.py` vid ån, med den andra spelaren genom den riktiga mottagaren och launcherns `lv`-rad.

- `unreal-armed-standing.png`: figuren står med en Nerf-blaster och siktar (armarna uppe, jämför webbens
  [aim/web-held-aim-nerf.png](../aim/web-held-aim-nerf.png)).
- `unreal-armed-knock-fall.png`: samma figur utslagen med skytten bakom, mitt i fallet: armarna hänger slappa
  (`BPC_LundenLook.ArmsSlack`, båda händernas IK av), som på webben där knockouten ger händerna `armTarget.rest`
  ([knock/web-knock-fall.png](../knock/web-knock-fall.png)). Blastern följer handen.

Båda bilderna är tagna från figurens högra sida, som i [knock/](../knock/README.md). `test_peer_knock` klarade
18/18 delkontroller och `test_self_hit` 11/11.

Mätvärden (testets kontroller):

- `only_its_drawing_stays_its_pick_box_is_at_the_new_place`: under fallet ligger ritningen (`Figure`) kvar där figuren
  stod, medan aktören och `Pick`-lådan redan är vid den nya platsen 20 m bort, som webbens `Ghost.animate`.
- `holding_a_blaster_its_arms_hang_slack_while_it_falls`: med blaster är högerarmens IK-vikt över 0,5 före fallet och
  0 för båda armarna under hela fallet utom den första bildrutan (utseendet tickar före figurens `KnockStep`); efteråt är armarna uppe igen (`and_it_then_stands_at_the_start`).
- `our_lethal_hit_and_its_knockout_are_one_flinch`: i skyttens klient ger en dödande träff (rummets `hit` med `dead`,
  livet återställt på den gamla platsen och teleporten 0,8 s senare) exakt ett ryck. Knockouten som följer sparkar inte
  igen (`ShotLastAt`, inom `KNOCK_PAIR`).
