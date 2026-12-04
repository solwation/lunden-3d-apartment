# Local fishing at Höje å

The station uses the existing rod location below the road bridge on the ordinary Lunden world map. Aim at the rod and press E. Aim out over the water and cast with E or the left mouse button. E reels the float in during the wait and hooks a bite while the float is down. The local catch is a 23 cm perch. It can be put on the bank and picked up again in the same solo session.

The headless browser exported `river-fishing-props.glb` with the web rod, float and perch. The scoped export validated all five files, including its measurements. The original omgivning and both mallard GLBs matched the official 0ecb494c export byte for byte. Independently comparing the original web extraction against the shared module found identical position, normal and colour arrays for all 480 rod and 288 float vertices. The original rod-tip offset was 1.88 m.

The ordinary generated level passed the stock Unreal import and a separate reopen. The loaded station retained the three material-bearing fishing meshes and the line, with no prop collisions. Its level, Blueprint, widget and mesh references are hard package dependencies. The regular map composition loads 20 streams. Of 294 authored LFS files, only `L_Lunden.umap` changed.

The Windows checks used Unreal 5.8.4 with a hidden, silent D3D12 editor and a synthetic local save. Setup positions the normal pawn on measured game collision. The actual rod, cast and catch use ordinary input and the original visibility trace. The fixture increases game time to 4× only after the cast has landed, so it can observe a naturally timed missed bite and cooldown without seeding or forcing a bite. Time returns to normal for the catch.

The normal click landed after 0.708 s at Unreal `(3102.73, 12144.31, −699.31)` cm. The first bite came 56.986 game seconds after splashdown and was missed after 1.631 seconds. The following bite was caught, put down and retrieved with E. Holding each input across multiple frames still gave a single action. The measuring UI blocked ordinary fishing interaction.

`local-catch.png` is the unmodified final playable viewport with the caught perch and prompt. `rod-under-the-bridge.png` is the unmodified earlier location check with the same rod geometry, ground and prompt. It shows the rod in the world before the interaction-point fix. The imported GLB and authored map are byte-identical across those runs. The final run's early shot captured the editor viewport before the game viewport was ready and is represented only by its original dimensions in `result.json`. Both included images contain the editor frame because `shot showui` records the in-game HUD along with it. The editor process itself stayed hidden.

The automation passed its one test with two warnings. The private warm stage omitted the generated #2349 world-clock class referenced by an existing interaction level, and the engine's connectivity check timed out. The production sync builds the existing world-clock class before the fishing level. The fishing level's own cold checks found all required packages.

A shared fishing session, further fish, saved inventory, fishing assignments, cooking and the rooftop picnic remain part of the wider issue.
