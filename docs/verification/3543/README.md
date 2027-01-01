# #3543, #3544: a bookcase, a desk and a desk chair in Förrådet

Foundry v0.29.8 (`bookcase`, `desk`, `deskChair`). [The three in Förrådet](forradet.jpg) from the start, and
[taken out in the living room](vardagsrum.jpg).

- `node tools/storage3481browser.cjs http://localhost:8137 OUT new`: stored from the start without collision, each placed on both floors,
  the seat follows, and "Återställ allt" puts them back. Also run: `function`, `phone`, `heap`.
- Launcher: `dotnet test unreal/Launcher.Tests` (368 passed, 7 skipped). The Unreal game itself has not been run.
