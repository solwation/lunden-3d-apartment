# Lösa hårstrån på figurerna (#2348)

Windows, Unreal 5.8.4, dolt och utan ljud, fast steg på 20 bilder/s (`run-tests.ps1 -WithRhi -FixedFps 20`),
`tests/test_peer_flyaway.py` vid ån i stilla luft, med den andra spelaren (långt hår och helskägg, `012341101177`) genom
den riktiga mottagaren. Webbsidan: `avatar-held.html?key=fly-on` och `key=fly-off` (`capture-avatar-held.cjs`).

- `web-held-fly-on.png` / `web-held-fly-off.png`: hjässans kontur bakifrån och från sidan på 1 m, med och utan
  webbens lösa strån (`FLYAWAY.on`).
- `unreal-fly-on.png` / `unreal-fly-off.png`: samma figur i Unreal på ungefär 1 m, med `FlyOn` 1 och 0 på den frysta
  figuren. Kameran hamnar rakt bakom huvudet, inte snett från sidan som på webben. Stråna sticker ut ur konturen och
  ligger över håret på båda.

`test_peer_flyaway` klarade 3/3 delkontroller:

- `the_strands_survive_the_import`: skäggets strån (bit `_011`) har 180 hörn. Före ändringen hade den 0, eftersom
  Unreal tog bort de nollbreda trianglarna.
- `up_close_the_strands_show`: 1482 bildpunkter ändras mellan `FlyOn` 1 och 0. Två likadana bilder skiljer sig på 214.
- `beyond_the_fade_they_are_gone`: på 12 m, bortom `AVATAR_FLYAWAY.fade`, och med smal bildvinkel ändras 422
  bildpunkter. Två likadana bilder skiljer sig där på 279, i samma områden (hårkanter och gräs).

Avvikelser: stråna behåller sin verkliga bredd. Webben gör dem minst cirka 1 bildpunkt breda och tonar dem med
alpha-to-coverage. Webbens motljuskant på hår och skägg följer inte med, eftersom Unreals sol lyser upp dem (#2952).
