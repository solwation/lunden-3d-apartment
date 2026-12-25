# Figurernas lutning (#3313)

Webbsidan `tools/unreal-engine/avatar-held.html`, Chromium (SwiftShader). Figuren ses från sin högra sida, så framåt är åt höger. FÖRE är `8d39cac14` och EFTER är rättningen.

- `hopsjunk-fore-efter.png` (`key=jump-crouch`): i hopsjunket före avstampet lutar bålen nu framåt i stället för bakåt.
- `tung-last-fore-efter.png` (`key=box&view=side`): under en tung sak lutar bålen nu bakåt. Huvudet flyttas 35 px, ungefär 10 cm, bakåt mot höften. Testsidan lade förut inte på någon lutning alls, eftersom `Avatar.update` inte tar emot `lean`. Nu lägger den på lutningen som `src/ghosts.js` gör.
- `sikte-upp-fore-efter.png` (`key=aim-rifle&pitch=35`): när figuren siktar uppåt lutar den nu en aning bakåt.

Prov: `node --test tools/avatarjumptest.mjs` mäter huvudet mot höften vid landningen. Utan rättningen sitter huvudet 7,5 cm bakom höften, med den mer än 3 cm framför. `avataraimtest`, `avatarcarrytest`, `avataraccelleantest` och `avatargaittest` går igenom (32/32). `avatar-aim.mjs`, `avatar-held.mjs` och `avatar-life.mjs --check` visar att exporten är oförändrad.
