# Vind på hår och kläder (#2348)

Windows, Unreal 5.8.4, dolt och utan ljud. Webbsidan: `avatar-held.html?key=wind-calm` och `key=wind-gale`.

- `test_peer_wind.py`: godkänt. I 24 m/s får figurens material vinden (riktning medvind, styrka 0,77), håret och
  tröjans nederkant flyttar sig i bilden (4291 bildpunkter mellan vindens ytterlägen åt två håll, mot 212 i brus) och
  under tak dör vinden helt.
- `test_avatar_looks.py`: godkänt efter ombyggnaden av 17 figurdelar.
- `unreal-wind-max-right.png` är provets ytterläge, inte en vanlig storm. En vanlig vind flyttar håret 1–2 cm, på båda.
