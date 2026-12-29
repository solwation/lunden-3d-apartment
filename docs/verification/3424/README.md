# Avatareditorn i fullskärm (#3424)

`tools/browsertest.sh node tools/avatareditor3424browser.cjs ORIGIN docs/verification/3424/web` tar bilderna och kontrollerar
utsnittet, att vyn följer ändringen, vridning, Ångra och att allt får plats i 1280×800, 390×844, 852×393, 320×568 och
568×320, även när telefonen vrids med editorn öppen. Provet använder sidans egen HTML och förhandsvisning utan lägenheten.

`web/`: `desktop-*` på dator, `portrait-*` stående telefon, `landscape-*` liggande telefon. Före-bilderna finns i ärendets kommentar.
