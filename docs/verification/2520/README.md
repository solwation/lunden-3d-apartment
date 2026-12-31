# Windows 0.2.2 med innehåll 4

Det stabila Windows-släppet byggdes från `21fcfcce89cd5e0e45601d89cc0f1f1b0a8f4be7` med Unreal 5.8.4. Det innehåller gårdens vegetation, månljusets källfärg och båda pergolornas skymningsljus. Exportens källhash är `3d0381f9df3c48cd0a7fb1b1dcc8bec53fef735933a4ea75bfdb7ade32bfd4c2`. Alla tio importerade zoner och den sammansatta kartan passerade. BuildCookRun tog 95,58 sekunder. [Verifierad export](https://github.com/solwation/lunden-3d-apartment/actions/runs/46240481934) · [Byggmetadata](build-info-win64.json).

Det signerade testmanifestet verifierades mot 24 unika objekt om 689 391 598 byte från de publika adresserna. Windows-startaren 0.2.0 bekräftade testmanifestet i en torrkörning. Planen återanvänder 20 filer och hämtar tre filer om 386 777 616 byte. Innehålls-ABI:n ändrades, så det här är en ny appversion. [Testsig](https://github.com/solwation/lunden-3d-apartment/actions/runs/46241803883) · [Paketmätning](payload.json).

Shipping-runtime i det verifierade paketet kördes dolt på Windows med separat sparmapp i 45,076 sekunder. Processen skapade sin sparmapp, höll sig igång och laddade fem DLL-filer från paketet, bland annat D3D12Core och DirectML. Editorbilden visar pergolans ljus i samma produktionskälla. [Körprov](packaged-smoke.json).

![Pergolans slinga i Hus B-vyn från samma produktionskälla](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2450/hus-b-skymning.png)

De anonyma adresserna för GitHubs latest pekar på 0.2.2 med innehåll 4 för Windows. Båda Linux-kanalernas manifest och signaturer är byteidentiska med dem som låg på app-v0.3.1. Alla fyra par verifierades även efter publiceringen. [Släpp](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.2) · [Stabil signatur](https://github.com/solwation/lunden-3d-apartment/actions/runs/46242083836) · [Publiceringsgrind](https://github.com/solwation/lunden-3d-apartment/actions/runs/46242207053) · [Verifierade kanaler](installed-channels.json) · [Tider](run-timestamps.json).
