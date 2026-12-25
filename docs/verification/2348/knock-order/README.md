# Knockout i rummets verkliga ordning, och ingen grimas för åskådare (#2348)

Windows, Unreal 5.8.4, dolt, utan ljud och med fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`),
`tests/test_peer_knock.py` vid ån. Inga nya bilder: knockouten ser ut som i [knock/](../knock/README.md), och ansiktet
är för litet på det avståndet för att grimasen ska synas. Beviset är testets mätvärden.

- **Rummets ordning** (`cloudflare/players.js`): vid en dödande träff skickar rummet det återställda livet direkt, på den
  gamla platsen, och teleporten kommer först när den träffades klient har återuppstått och skickat sin position, ett
  varv senare. Testet skickar livets ökning (1 → 5) med skytten bakom figuren i 0,8 s utan någon knockout, sedan
  teleporten 20 m bort utan någon beväpnad i närheten. Figuren faller framåt där den stod, med namnskylten dold
  (`in_the_rooms_order_the_rise_waits_for_the_teleport`: huvudet 75,8 cm fram och −14,3 cm i höjd, `tilt` 1,45), och
  står sedan vid starten (`and_it_then_stands_at_the_start`). Den gamla regeln (ökning och teleport inom 0,6 s, teleporten
  först) missade den ordningen helt. Webbens `lifeEvent` vill ha båda i samma tillstånd och missar den också.
- **Ingen grimas för åskådare:** livsfallets ryck (`lv`) grimaserar inte längre (`an_onlookers_hit_does_not_grimace`:
  `FlinchT` 0,0). Skytten ser fortfarande grimasen via rummets `hit`, även när huvudträffen ersätter livsfallets
  kroppsryck (`FlinchT` 0,7).
- Launchern: `PeerLivesTests.AKnockoutsRiseComesBeforeItsTeleport` visar `lv`-raderna mellan rummets två tillstånd.
