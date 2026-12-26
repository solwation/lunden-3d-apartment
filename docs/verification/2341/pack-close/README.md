# #2341: closing the sausage pack and the bun bag again (Unreal)

Web source: `src/life.js` actions `open` / `close` (a row "stänga korvpaketet" in the web's choice menu). Unreal's E has no
choice menu, so the right mouse button (the pad's LT) with an empty hand aimed at the opened pack or bun bag closes it
(`build_sausages.py` `PackKeys`); on a closed one it opens it, as the first E does. The opening notice names the key.

- `bag-closed.png`: the bun bag on the patio after the right button closed it (PIE, `test_sausages.py` step 7). The web draws
  the pack and the bag the same open or closed (`src/sausagemodels.js`), so there is no visual difference to compare; no
  web picture was taken.
- `result.json`: `test_sausages.py`, 47/47 checks, including: the right button closes the opened bag with a click, E opens
  it again without taking a bun, the right button closes it once more, the right button closes the opened pack in the
  kitchen, and the profile keeps both closed after the session (`l1007.sausages.PackOpen` / `BagOpen` 0).

Shared room: `SharedLife.cs` sends a closed pack or bag as a record without `pkg` (ITEMS' default `closed`).
`Launcher.Tests` `SharedSausagesTests` (Linux dotnet, 3/3) check it in the room and through the local Worker
(`cloudflare/dev.mjs`) to a web client: closed, then opened again. Both fail without the launcher change.
