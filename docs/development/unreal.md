# Unreal Engine version (Windows)

Read [CLAUDE.md](../../CLAUDE.md) first for shared workflow rules. Paths in code spans and module maps are relative to the repository root.

Related: [deployment](deployment.md) (how the web version is published and protected), [verification](verification.md).

The Unreal Engine 5 version of Lunden for Windows (#2242) lives in the **same repository** under `unreal/`,
next to the unchanged web version. Parent plan and order of work: #2242. Project foundation and automation: #2243.
Shared data/export from the web scene: #2245. Packaging and updates: #2248, #2249, #2250.

**Only the original repository.** The public downstream `solwation/kvarteret-lunden` does not receive the Unreal
version, its scripts or this document (no transfer, no downstream issue; #2242).

**Status (2026-11-20).** Lunden is content-only (#2268). The installed Epic
editor opens the project directly. Smart App Control stays enabled on the build
PC. Gameplay and tests use assets, Blueprint and editor Python. Adding a native
project module requires a new decision. The original C++ foundation and tools
were verified in [the historical #2243 results](#phase-b-results-verified-2026-11-20).
Phase A of #2245 adds the shared data contract (`shared/`), the coordinate mapping, the headless web → GLB
export with measurement data, the staleness check and the third-party notices
([below](#shared-data-web--unreal-2245)). Phase B of #2245 verified the import on 5.8.4: one level per zone with an
actor per object, ids as actor names and tags, the fixture within 0.000 cm, an idempotent re-import and a working
round trip ([Import into Unreal](#import-into-unreal-verified-2026-11-20)). The ~249 MB of generated assets are rebuilt
locally, not versioned ([Generated assets](#generated-assets-rebuilt-not-versioned-decided)).

## Web as source, Unreal may be better

User decision 2026-12-07 (#2952): the Unreal version does not have to look 100 % like the web. The web stays the
source for content and behaviour: which objects exist, where they stand, their dimensions, materials, colours, clips
and rules. Rendering quality is not capped by the web. When Unreal offers a better or more realistic way (Lumen/real
light bounce instead of fill lights, real reflections instead of baked reflexes, bloom and emissive instead of
camera-facing halo sprites, physically plausible shadows, contrast, haze, rain and acoustics, animation blending), use
it, even if the picture then differs from the web. Never degrade Unreal to reproduce a web approximation.

For comparisons this means:

- A web/Unreal difference where Unreal is more realistic is an intended, documented deviation, not a bug. Note it in
  the completion comment instead of filing a parity issue.
- Acceptance is plausibility and realism (no light through walls, no black-crushed shadows, no blown-out rooms, the
  right material and colour), not a 0.90–1.10 luminance band against the web. Bands against the web remain useful
  for colour identity (a wall that should be peach is not white) and for regressions.
- Wrong colours, missing objects, wrong placement or broken behaviour remain bugs.

## Module and file map

```text
unreal/Lunden/Lunden.uproject      content-only project, EngineAssociation "5.8"; editor scripting and MCP tools;
                                   AndroidFileServer disabled in the editor, installed engine defaults in Shipping
unreal/Lunden/ENGINE_VERSION       exact locked engine version (5.8.4); compared with Engine/Build/Build.version
unreal/Lunden/Config/              DefaultEngine.ini (Lumen/VSM/DX12 SM6, desktop/maximum), DefaultGame.ini
                                   (project id/name, packaging defaults, Asset Manager GameFeatureData rule),
                                   DefaultEditor.ini (Python, no remote exec), DefaultInput.ini (5.8.4 template
                                   defaults written by the editor: Enhanced Input classes, default axes),
                                   DefaultScalability.ini (Lägsta keeps sun shadows and light functions, #2590)
unreal/Lunden/Content/Python/      test_fixture_material.py (Editor.Python.Lunden.test_fixture_material)
unreal/Lunden/Content/Lunden/      hand-made content: Materials/, Blueprints/, Maps/, Lighting/ (.gitkeep until real
                                   assets exist); Generated/ is reserved for imports from #2245, never hand-edited;
                                   Fixtures/M_LundenFixture.uasset: empty material (2 KB, LFS) the smoke test loads
unreal/Lunden/.gitignore           Binaries, Intermediate, Saved, DerivedDataCache, .vs, *.sln, packaged builds, .mcp.json
.gitattributes, .lfsconfig         Git LFS rules for unreal/** only; LFS downloads of unreal/** off by default
tools/unreal-engine/common.ps1                    shared functions (engine/VS/SDK discovery, exit codes, logs); dot-sourced
tools/unreal-engine/check-environment.ps1         environment report and check (read-only)
tools/unreal-engine/build-editor.ps1              compatibility entry point; reports that the installed editor is ready
tools/unreal-engine/run-python.ps1                runs a Python script headless (UnrealEditor-Cmd -run=pythonscript)
tools/unreal-engine/run-tests.ps1                 runs Automation Tests headless and reads the exported report
tools/unreal-engine/run-linux.py                  opt-in Linux/WSL editor runner: version check, Python and Automation
tools/unreal-engine/linux-low.ini                 local SM5 low-quality overrides, never loaded by Windows scripts
tools/unreal-engine/tests/test_linux_runner.py    rejects wrong versions, Python errors and empty/incomplete reports
tools/unreal-engine/python/probe_linux.py         reads low-profile CVars inside the real engine, logs success or fails
tools/unreal-engine/python/smoke_render_linux.py  captures a 640x360 fixture with project material and a bright control
tools/unreal-engine/release.ps1                     runs a clean Win64 Shipping build, archives it with build-info.json and keeps the log
tools/unreal-engine/sign-manifest.mjs             signs/fetches/uploads a release manifest's 64-byte P-256 .sig (.github/workflows/sign-manifest.yml)
tools/unreal-engine/create-manifest-key.sh        one-time admin script: manifest key pair → signing secret + public variable, never on disk
tools/unreal-engine/python/smoke_create_asset.py  smoke test: scratch material round trip + load the LFS fixture
tools/unreal-engine/mcp-bridge.py                 stdio bridge: Claude Code in WSL -> editor MCP server (curl.exe)
tools/unreal-engine/lunden-unreal.vsconfig        Visual Studio 2022 component list for Unreal C++ development
unreal/Lunden/THIRD_PARTY_NOTICES.md  attribution shipped with the Windows package; GENERATED by tools/unreal-engine/notices.mjs
unreal/Lunden/Import/              the web export (GLB per zone, measurements.json, export-manifest.json); Git-ignored
shared/README.md, shared/schema/   the web ↔ Unreal data contract: what is canonical where, formats, versions, axes
tools/unreal-engine/coordinates.mjs                web metres ↔ Unreal centimetres, yaw/pitch conversion (pure); test: tools/unreal-engine/coordinatestest.mjs
tools/unreal-engine/wire/players.json              /players wire fixtures (#2292): Worker test cloudflare/playerswire.test.mjs; the Unreal network test uses the same file
tools/unreal-engine/wire/things.json               shared thing poses web ↔ Unreal (#2616): unreal/Launcher.Tests SharedThingsTests
tools/unreal-engine/python/build_shared_things.py  BPC_LundenSharedThings (#2616): the hand's things follow the room; ids in shared_thing_ids.py
tools/unreal-engine/export-stored-life.js         what the kitchen's storage holds on the web (#2615, #2814: src/stores.js + Life.restock): carry items with a `store`, and every store slot
tools/unreal-engine/python/hand_stores.py         the hand's store slots (#2814): any free slot of any kitchen store, riding slots, saved slot poses
tools/unreal-engine/python/build_dishes.py        BPC_LundenDishes (#2651): washing up by hand at the kitchen tap, saved cleanliness; dishes_hand.py hooks it into the hand; contract dishes-contract.mjs
tools/unreal-engine/python/build_laundry.py       BP_LundenLaundry (#2891): the laundry chain (basket, washer, dryer, fold, wardrobe shelf), saved per player; laundry_hand.py hooks it into the hand; rows from export-laundry.js
tools/unreal-engine/python/build_dishwasher.py    BP_LundenDishwasher (#2892): the dishwasher's programme (panel, LED, floor spot), saved per player; dishwasher_hand.py hooks it into the hand; rows from export-dishwasher.js
tools/unreal-engine/export-mailbox.js           the yellow letterbox's hatch (a storage row) and the binoculars (a carry item, interaction.binoculars) as loose things of the l1007 zone (#2897); binoculars_hand.py is their scope in BPC_LundenHand
tools/unreal-engine/python/build_bedcare.py       BPC_LundenBedCare (#2652): rest rumples a bed, E makes it (makeBed.bed), saved and shared as `beds`; export-bedcare.js writes the rumpled duvets
tools/unreal-engine/python/hall_hand.py          #2899: the hall's jacket and shoes in BPC_LundenHand (shown once tidyHall is known, the hook pose, the task goals)
tools/unreal-engine/python/picnic_hand.py        #3029: the roof picnic's claim on E in BPC_LundenHand.TryUse (a marker tagged lunden:use-claim with its collision flag on ends the press)
tools/unreal-engine/python/dive_audio.py         #3035: the diver's sounds baked from src/audio.js (bubbles, heartbeat, gasp, drown, the stroke's swish) and SM_LundenUnderwater (setMuffled)
tools/unreal-engine/python/new_year_flutes.py    #3048: BP_LundenNewYear's flutes as glasses (take, sip, toast, put down), its prompt and the fireworks' sound queue
tools/unreal-engine/python/fireworks_audio.py    #3048: sfx.firework (launch, bang, crackle) and sfx.clink baked from src/audio.js
tools/unreal-engine/export-hand.js                the web's arm and hand (src/hand.js Hand) posed round each carry item's held pose, and its meshes (#2619; hand_arm.py builds them)
tools/unreal-engine/export-world.mjs          export driver (Node + Playwright): serves the repo, runs tools/unreal-engine/export.html +
                                   tools/unreal-engine/export-scene.js (the real buildWorld), writes unreal/Lunden/Import/
tools/unreal-engine/export-player.js          the player data of the export (#2300): the step surface sampled from src/stepsurface.js,
                                   rest spots (src/rest.js), wake points (src/respawn.js); loaded after the GLBs are written
tools/unreal-engine/sources.mjs               the export's source list (import closure, data, models) and hashes
tools/unreal-engine/check-export.mjs          staleness + schema check of an export, no Unreal or browser needed
tools/unreal-engine/check-import.mjs          release gate (#2305): the local import against the export (zone stamps, sync stamp)
tools/unreal-engine/export-ci.mjs             export workflow helpers (#2305): export key, zone-by-zone comparison, tracking issue
tools/unreal-engine/check-lfs.ps1             lists Unreal assets still left as Git LFS pointers, with the fix; -Fix opts in and pulls (#2795)
tools/unreal-engine/sync-import.ps1           Windows helper (#2305): export → build_seasons.py → import_world.py → derived levels → compose --check → checks
.github/workflows/unreal-export.yml           checks versioned Lighting on every main push and exports when the source changes (#2305, #2385)
tools/unreal-engine/json-schema.mjs            small dependency-free JSON Schema validator for shared/schema/ (and GLB JSON reader)
tools/unreal-engine/notices.mjs               writes/checks unreal/Lunden/THIRD_PARTY_NOTICES.md from the web's attribution files
tools/unreal-engine/python/import_world.py    Interchange scene import of the export into Content/Lunden/Generated/<zone>/
                                   (level + actors with id names/tags), stamp-based idempotency; --check = headless checks
tools/unreal-engine/python/build_materials.py        builds the hand-made materials that material-map.json lists (#2282);
                                   create_base_materials.py is the kept entry point that calls it
tools/unreal-engine/emissive-source.mjs       export check: every emissive GLB material carries its source intensity (#2460)
tools/unreal-engine/python/emissive_import.py  importer: GLB emissive to locked-exposure units, with its import-stamp signature (#2460)
tools/unreal-engine/python/lamp_emissive.py    BP_LundenLamp drives its exported shade slots from K and Supply (#2460)
tools/unreal-engine/tests/test_emissive.py     PIE test on L_Lunden: exact shade slots, fade, power cut and late geometry (#2460)
tools/unreal-engine/export-clubhouse.js       export (#2352, #2675): the clubhouse shell, rooms (hall, BIO, BILJARD with DJ podium,
                                   SPEL), furniture, posters, lights, signs and both portals as `interaction.clubhouse` boxes
tools/unreal-engine/python/build_clubhouse.py  builds those boxes, lights, text signs and the local door portals into the Interaction level;
                                   --check counts the furnishing roles, signs, panels and disco spots against the export
tools/unreal-engine/export-clubhouse-textures.mjs (#2988) bakes the web's own clubhouse canvases into tools/unreal-engine/
                                   clubhouse-textures/: the 28 poster designs (src/posterdesigns.js), the three wall neon
                                   signs (neonSignCell) and the hall's four sign rows (src/clubhouse.js clubhouseSigns); --check
tools/unreal-engine/python/clubhouse_panels.py (#2988, from build_clubhouse.py) the posters as lit paper planes, the neon
                                   signs as bright unlit planes with a small coloured rect light each, and BP_LundenDiscoSpots:
                                   one small spot light per web disco ray, traced each tick to the first surface the turning ray meets
tools/unreal-engine/tests/test_clubhouse.py   PIE test on L_Lunden: real E through the playhouse, W walks through every room, onto the
                                   DJ podium and back out; pictures under Saved/Clubhouse2675 with -WithRhi
tools/unreal-engine/export-clubhouse-use.js   export (#2676): `interaction.clubhouseUse`, the disco light (src/playroom.js setDisco: switch
                                   and ball picks, BILJARD lamp/diffuser scales) and the BIO and computer chairs as rest spots
                                   (src/clubhouseseats.js through src/rest.js restTarget, aimed at the seated eye)
tools/unreal-engine/python/build_clubhouse_use.py  after build_clubhouse.py: BP_LundenClubhouseUse toggles the disco on E (switch or ball)
                                   and appends the chairs to BPC_LundenRest's spots at play (the player is not rebuilt); --check
tools/unreal-engine/tests/test_clubhouse_use.py  PIE: disco off at the switch and on at the ball, sit on a BIO and a computer chair
                                   and get up, then W and E to the exit; pictures under Saved/Clubhouse2676 when rendering
tools/unreal-engine/billiard-contract.mjs     (#2679) writes/--checks billiard-contract.json from src/billiardphysics.js,
                                   billiardrules.js and billiards.js: table frame, constants, rack, respot grid, pockets, board/cue
                                   rack placement, texts, physics fixtures and a scripted 8-ball round with the web's messages
tools/unreal-engine/python/build_billiards.py after build_clubhouse_use.py: BP_LundenBilliards (local billiards; physics in
                                   billiard_physics.py, rules in billiard_rules.py, both Blueprint ports at the web's fixed step),
                                   16 balls, a table cue, the board with mode/rack buttons and four picks; --check. #3000: the
                                   held cue, the impact sounds, WBP_LundenCuePower and the table's blocked prompt (see "Billiards:
                                   numerals, the cue in the hand, sounds and the power meter")
tools/unreal-engine/python/billiard_look.py (#3000) M_LundenBilliardBall: the web's numerals and stripes from the sphere-local normal,
                                   the numeral atlas T_LundenBilliardNumbers (clubhouse-textures/BilliardNumbers.png, baked by
                                   export-clubhouse-textures.mjs from the web's own canvas); colour, number and stripe as custom data;
                                   SM_LundenBilliardCue, the web's tapered cue with its light tip
tools/unreal-engine/python/cue_hand.py (#3000) in build_hand.py: BPC_LundenHand.CueHeld (set by BP_LundenBilliards), the arm round the
                                   cue (CueHandIndex, the contract's held.hand) and the refusal of anything else while it is held
tools/unreal-engine/python/billiard_audio.py (#3000) src/audio.js sfx.billiard baked into SW_LundenBilliard{Cue,Ball,Rail,Pocket}
tools/unreal-engine/python/billiard_shared.py (#2682) the shared table in BP_LundenBilliards: ReadRoom reads the launcher's `pool` /
                                   `poolno` rows (unreal/Launcher/SharedRoom.cs, the room's T/S/no messages), adopts a table, plays
                                   the next stroke with the same fixed step and ends on the room's snapshot (Drift); SendPool asks
                                   the room (`shared\tpool\tk\tq[\tdx\tdz\tw]`) for E strokes and the board's buttons; #3002: a
                                   later table's message on the badge
tools/unreal-engine/python/billiard_peers.py (#3002) the other players at the table: our aim as BPC_LundenNetwork.CueWire (`cq`),
                                   their cues from BPC_LundenNetworkPeers.Cues as up to three remote cues, the seats' names on the board
tools/unreal-engine/tests/test_billiards_shared.py  PIE: the room's table and a peer's stroke through the real receiver (peers
                                   table), our charged E-E stroke out once, a refusal, a reconnect, the seat line and the mode
                                   button; #3002: our cue on the wire, another figure's remote cue, the named seat and the later
                                   table's badge; Saved/BilliardsShared2682. The launcher's leg is unreal/Launcher.Tests/
                                   SharedBilliardsTests.cs: a whole match with web players (tests/billiard-web-client.mjs, the
                                   web's own table code) over cloudflare/dev.mjs, a late joiner and a reconnect
tools/unreal-engine/basket-contract.mjs       (#2685) writes/--checks basket-contract.json from src/basket.js (Hoop, Basketball) run in
                                   Node: the hoop's parts and collision pieces in its own frame, the shot's constants, the court's
                                   return, the badge texts and fixtures (Hoop.collide cases, onUse shots and their flights on a
                                   flat ground, the out-of-bounds return); tests/basket-contract.test.mjs
tools/unreal-engine/python/build_basketball.py  the hoop on the car park (kvarteret Interaction level) and BP_LundenBasketball:
                                   ShootHeld (a click with the ball in the hand, basket_hand.py in build_hand.py's
                                   TryFlashlightClick), the flight, bounces, Hoop.collide, the basket badge and the net's jump, rest
                                   and the return (basket_flight.py); #3007: the dribble, the catch, the free throw line, the
                                   statistics, the baked sounds (basket_audio.py) and Airborne/Laid for the shared ball;
                                   build after build_stats.py and before build_hand.py. Content/Lunden/Basketball is
                                   versioned in LFS: the committed BPC_LundenHand casts to BP_LundenBasketball, so a clone
                                   without it fails to compile the hand in build_site (#3021)
tools/unreal-engine/tests/test_basketball.py  PIE: the contract's collisions, shots and flights frame by frame and the return, then E
                                   from the holder, a click at the rim (two points, the badge), E where it lies, a miss, a throw out
                                   over the east edge that comes back, E down and up; #3007: a dribble, a free throw, the
                                   statistics, the sounds and the shared mode; Saved/Basketball2685
tools/unreal-engine/export-nerf.mjs        (#2714) writes/--checks nerf-params.json from src/toys.js, src/nerf.js, src/target.js and
                                   src/config.js: the dart, muzzle, recoil, target, score words, body hashes, stepNerf flights and
                                   Target.points answers; export-nerf.js exports the three blasters and the pegboard (l1007 zone)
tools/unreal-engine/python/build_nerf.py      the Nerf target on the lawn (kvarteret Interaction level), eight darts and
                                   BP_LundenNerf: FireHeld (a click with a blaster in the hand, nerf_hand.py in build_hand.py's
                                   TryFlashlightClick), UseTarget (E on the target, in TryUse), the darts' stepNerf flight, the score,
                                   badge and sounds (nerf_audio.py), the paint splashes as decals (#3061), the move after 50 points and
                                   the day score (#3062); build after build_basketball.py (its badge widget) and before
                                   build_hand.py. Content/Lunden/Nerf is versioned in LFS: the committed BPC_LundenHand calls it
tools/unreal-engine/tests/test_nerf.py        PIE: the contract's flights and points, then E on a blaster, a scoring click at the target,
                                   the cooldown, a splat on the score board, E on the target, E to hang it back; Saved/Nerf2714
tools/unreal-engine/python/nerf_shared.py     (#2715) shared Nerf in BP_LundenNerf: Foes, PredictTarget (the dart's path against armed
                                   figures, stopped by walls), SendShot (`shared a nerf ...`), ReadShared (the room's a/hit/hurt
                                   rows), FireRemote, OnHit, OnHurt, ExpireRemote; the peer's blaster prop lives in peer_torch.py
tools/unreal-engine/tests/test_nerf_shared.py PIE over the real bridge: the weapon in the frame, the other player's blaster, a hit shot
                                   with `to`, a miss, no foe unarmed, its dart, our hit, our hurt; Saved/NerfShared2715
tools/unreal-engine/tests/nerf-shared-web.cjs the web side: the real page sees the Unreal player armed, its dart, our receipt and hurt
tools/unreal-engine/tests/nerf-web-client.mjs a web player for unreal/Launcher.Tests/NerfSharedTests.cs (local cloudflare/dev.mjs)
tools/unreal-engine/python/drawing_panel.py   (#2854) WBP_LundenDrawPanel for BPC_LundenDrawings' drawing mode: the nine crayons,
                                   Sudda allt, Ta teckningen, Klar; a click sets `Action` (the component reads it)
tools/drawingpaper2854browser.cjs             a fresh browser reads the desk paper test_drawings left on a loopback Worker
tools/unreal-engine/python/build_graffiti.py  (#2992) BP_LundenGraffiti on the Interaction level: the shared spray paint from the
                                   launcher's graffiti.csv as one instanced component, AddSpot for the painter; SharedGraffiti.cs
tools/unreal-engine/tests/test_graffiti.py    PIE: graffiti.csv drawn, AddSpot's `shared gf` packet, no doubles, expiry; Saved/Graffiti2992
tools/unreal-engine/tests/graffiti-web-client.mjs a web player on GraffitiSync for unreal/Launcher.Tests/SharedGraffitiTests.cs
tools/unreal-engine/python/squirrel_share.py  (#2946) BP_LundenSquirrel follows a web leader's shared squirrels (the `sq` row of
                                   unreal/Launcher/SharedSquirrels.cs) instead of the baked day; TellNear says `shared sq 1|0`
tools/unreal-engine/tests/test_squirrel_share.py PIE: injected `sq` rows: jump, glide, clip, roll, back to the baked day; Saved/SquirrelShare2946
tools/unreal-engine/tests/squirrel-web-client.mjs a web player on SquirrelSync for unreal/Launcher.Tests/SharedSquirrelsTests.cs
tools/unreal-engine/python/pony_share.py      (#2962) BP_LundenPaddockPony follows a web leader's ponies (the `pd` row of
                                   unreal/Launcher/SharedPaddock.cs), reports its pony as leader (`shared pd s`) and sends pats
tools/unreal-engine/tests/test_pony_share.py  PIE: injected `pd` rows: jump, glide, hay, own and remote pats, walk home, leading; Saved/PonyShare2962
tools/unreal-engine/tests/paddock-web-client.mjs a web player on src/paddock.js's paddock messages for unreal/Launcher.Tests/SharedPaddockTests.cs
tools/unreal-engine/python/river_fish_catch.py (#2965) BP_LundenRiverFish leaves the river while caught (the `rfg` row of
                                   unreal/Launcher/SharedRiverFish.cs, or the rod's own catch) and comes back; `shared rf 1|0|c`
tools/unreal-engine/tests/test_river_fish_catch.py PIE: injected `rfg` rows and the rod's LandCatch: out, back, own catch; Saved/RiverFishCatch2965
tools/unreal-engine/tests/river-fish-web-client.mjs a web player on RiverFishSync for unreal/Launcher.Tests/SharedRiverFishTests.cs
tools/unreal-engine/python/squirrel_scare.py  (#2947) BP_LundenSquirrel: a running, rising or touching player frightens a squirrel
                                   on the ground up one of its baked trunks; it comes back to its day; the bestiary's `scare`
tools/unreal-engine/tests/test_squirrel_scare.py PIE: no scare when still, touch and running scares, flight, climb, return; Saved/SquirrelScare2947
tools/unreal-engine/python/clip_fade.py      (#3194) clip times on the controller + a per-skeleton AnimBlueprint that cross-fades them
                                   (and eases an overlay clip); used by river_ducks.py (ABP_LundenRiverDuck_<zone>)
tools/unreal-engine/python/squirrel_motion.py (#2954) BP_LundenSquirrel's clip times and life layer, ABP_LundenSquirrel_<zone>:
                                   cross-faded clips, tail wave, head jerks, flick, eating paws, hop, perch and wind sway
tools/unreal-engine/tests/test_squirrel_motion.py PIE: tail wave, head jerks, flick, idle-to-eat fade, paws, run bounce, climb; Saved/SquirrelMotion2954
tools/unreal-engine/tv-contract.mjs          (#2687) writes/--checks tv-contract.json from src/screens.js (PROGRAMS' order and glow(t),
                                   Screen.tune's next channel, join time and snow, the snow's glow), the FURNITURE TVs (canvas size,
                                   frame rate, Ambilight) and REMOTE.reach; tests/tv-contract.test.mjs
tools/unreal-engine/python/build_lounge_tv.py  the three home TVs (#2354, #2687): one BP_LundenLoungeTV per imported set (tags
                                   tv:lounge, tv:bedroom1, tv:bedroom3) on the L1007 Interaction level with the seven programmes and
                                   the channel snow in home_tv.hlsl (the web canvas's pixel space per set), E on/off, the wheel's
                                   next/previous programme, the held remote's click (on, then a random other programme) and right
                                   button (on/off) on the set it points at, and real Ambilight: three unshadowed spot lights per set
                                   (tv:ambilight:<id>, attached to the set) following glow(t) (#2952 instead of the web's glow
                                   plane); build before build_hand.py (tv_hand.py leaves the remote's click to the TVs);
                                   #2688: tv_shared.py shares them through the room (see "Home TVs shared with the room").
                                   #3013: each set's power LED part (red in standby, white while the set or a shared film
                                   is on), the held remote's LED blinking 0.18 s on every press (click or power button,
                                   aimed or not, at most every REMOTE.cooldown; the living-room controller's OwnsRemote),
                                   sfx.click at the remote, sfx.tvClick (rising on, falling off) and sfx.tvStatic at the set
tools/unreal-engine/python/build_home_computers.py  (#3024) the home computers Speldatorn (pc-home, the gaming desk) and
                                   Laptopen (laptop-home): one BP_LundenLime each on the L1007 Interaction level, attached to
                                   its furniture (home_computers.py); after build_clubhouse_blocks.py and build_lounge_tv.py;
                                   tests/test_home_computers.py (PIE, -WithRhi)
tools/unreal-engine/python/tv_audio.py         (#3013) the TV's click on/off and static and the remote's click from src/audio.js,
                                   baked as mono waves (Effects class, storage attenuation) for BP_LundenLoungeTV
tools/unreal-engine/python/tv_chooser.py       (#3016) the home TVs' film chooser on a shared set: the remote opens WBP_LundenCinema
                                   titled with the screen's name; claim, search, select, controls and release (see "Home
                                   TVs shared with the room")
tools/unreal-engine/tests/test_home_tv_chooser.py PIE (#3016): Sovrum 1 and Sovrum 3 shared through peers.csv and the chooser
                                   in Sovrum 1 with the real remote; Saved/HomeTvChooser3016
tools/unreal-engine/dj-contract.mjs           (#2690) writes/--checks dj-contract.json: the DJ booth's tracks, controls, gain law,
                                   panners, labels and an applyDJ fixture from src/djstate.js, playroomdj.js and playroommusic.js
tools/unreal-engine/python/build_dj.py        the clubhouse DJ booth (#2690): BP_LundenDj with its controls, labels and two decks in
                                   BILJARD's four speakers, shared through the room (see "Clubhouse DJ booth shared with the room")
tools/unreal-engine/tests/test_dj_shared.py   PIE (-WithRhi -WithSound): the booth locally and through the bridge's peers.csv (#2690)
tools/unreal-engine/game-catalogue.mjs        (#2694) writes/--checks game-catalogue.json: the computers' apps and NES cartridges with
                                   their rights and Unreal's decision, the profile's rounds and Meteoriter's rules and fixture;
                                   tests/game-catalogue.test.mjs
tools/unreal-engine/python/lime_meteors.py    Meteoriter in BP_LundenLime (#2694): src/meteors.js and drawMeteors in Blueprint
tools/unreal-engine/python/lime_catalogue.py  the Lime's game choice and the profile's finished rounds (SG_LundenArcade, #2694)
tools/unreal-engine/tests/test_lime_catalogue.py  PIE (-WithRhi): Meteoriter's fixture, choose, play, switch and reopen (#2694)
unreal/Launcher/SharedMeteors.cs              (#2695) Meteoriter's onlooker picture both ways: encodeMeteors / decodeMeteors
unreal/Launcher/SharedGames.cs                (#2695) the games' shared top lists (/games): post a round, read the list, `gtop` rows
tools/unreal-engine/python/lime_screens.py    Meteoriter for onlookers, rounds posted, the shared lists on the card (#2695)
tools/unreal-engine/tests/meteors-wire.mjs    the web's own Meteoriter frames for SharedScreensTests (#2695)
tools/unreal-engine/tests/test_lime_screens.py  PIE (-WithRhi): watch, switch, records and reconnect on Lime (#2695)
tools/unreal-engine/tests/test_home_tvs.py    PIE: GlowAt/Colour and Tune against tv-contract.json, the remote taken with E, then on
                                   each set a click on, a click to another programme through snow and the power button off, each
                                   time only the aimed set changing; two programmes per set for the web/Unreal pairs;
                                   Saved/HomeTV2687
tools/unreal-engine/tests/test_tv_signals.py  PIE (#3013): the LEDs red in standby and white when on, the remote's blink and
                                   cooldown on a press at nothing, and on each set the rising click, static and falling click
                                   through the counters (-nosound); LED close-ups in Saved/TvSignals3013
tools/unreal-engine/tests/test_billiards.py   PIE: the physics fixtures within 1e-5 m, then a cue from the rack, a charged E-E break,
                                   8-ball, the contract round (groups, foul, keep, early 8) and a new round; Saved/Billiards2679.
                                   #3000: the fixtures' sounds, the numeral material and the roll, the blocked prompt, the held
                                   cue, the meter, a pause cancelling a charge, the break's sounds and the refusal's badge; the
                                   tapered cue mesh, the arm holding it and no inventory place while it is held. #3213: walks with
                                   tests/pie_walk.py (shared with test_clubhouse*.py), which brakes before low-fps waypoints
tools/unreal-engine/export-cinema.js          export (#2677): the BIO's screen, six film poster faces, salon box and the dialog's
                                   search rules and suggestions as `interaction.cinema`
tools/unreal-engine/export-cinema-textures.mjs bakes the web's own BIO canvases into tools/unreal-engine/cinema-textures/ (screen at
                                   rest, generic posters, the film poster's frame and RGBA overlay); --check compares them
tools/unreal-engine/python/build_cinema.py     BP_LundenCinema, the screen/poster materials and planes, their E targets (#2677), after
                                   build_clubhouse.py on the same level (own tag `cinema:2677`); --check verifies
tools/unreal-engine/python/cinema_widget.py    WBP_LundenCinema, the film dialog (search, suggestions, eight results, status)
tools/unreal-engine/tests/test_cinema.py      PIE test (#2677): posters on entering the BIO, E on the screen, suggestions, a search, a
                                   picked result, a poster, an unavailable film, the way out; needs the bridge (see below)
unreal/Launcher/CinemaBridge.cs               the launcher's cinema bridge (#2677): Worker posters and search, oEmbed film check, thumbnails
unreal/Launcher/SharedCinema.cs               the BIO's shared film (#2678): `shared ci` commands as the room's `cinema` messages, `cinema` rows
tools/unreal-engine/tests/test_cinema_shared.py PIE test (#2678): a peer's film and pause, control with Spela/Pausa, an unavailable film,
                                   a poster while another controls, the room's refusal, a reconnect, the way out; Saved/CinemaShared2678
tools/unreal-engine/tests/cinema-wire.mjs      writes tools/unreal-engine/wire/cinema-shared.json from the real RoomCinema (#2678)
tools/unreal-engine/tests/cinema-web-client.mjs the web's own CinemaPlayer on a room socket for the launcher's live test (#2678; THREE_DIR)
tools/unreal-engine/python/collection_ids.py         collection parameter GUIDs for spec hashes and the unresolved-read check (#2408)
tools/unreal-engine/python/ground_litter.py          autumn leaf litter HLSL, gravel HLSL and their exported textures for build_materials.py (#2433)
tools/unreal-engine/tests/leaf-litter.test.mjs       the export's leaf litter and gravel map against src/config.js, and their masters (Node, #2433)
tools/unreal-engine/tests/test_materials.py          key coverage of material-map.json against an export (plain Python)
tools/unreal-engine/tests/test_tap_splash_label.py   the tap splash ring is checked as separately built water, not a powered label (plain Python, #2561)
tools/unreal-engine/tests/test_brick_colour.py       the brick instances' per-brick HSL jitter against the web canvases' offsetHSL (plain Python, #2427)
tools/unreal-engine/python/screenshot_level.py       headless GPU screenshots of an imported level (verification only)
tools/unreal-engine/material-map.json         export material keys → hand-made Unreal materials, defaults with reasons (#2282)
unreal/Lunden/Content/Lunden/Materials/       masters M_LundenSurface/Tiled/Glass/Grass/Gravel, M_LundenWallPaint, M_LundenCollision and
                                   their MI_Lunden* instances (LFS, 5–15 KB each; made by build_materials.py); Textures/ holds
                                   T_LundenLeafLitter and T_LundenGravelColour/Surface, imported from measurements.json (#2433)
unreal/Lunden/Content/Lunden/Generated/       importer output per zone + import-stamp.json; Git-ignored pending a decision
tools/unreal-engine/world-levels.json         the world map's sub-level list (#2278 owns the format; other issues add their own line)
tools/unreal-engine/python/compose_world.py   composes /Game/Lunden/Maps/L_Lunden from world-levels.json (+ START, GameMode)
tools/unreal-engine/python/build_l1007.py     L1007's derived collision sub-level Generated/L1007World/ (from the l1007 import)
tools/unreal-engine/tests/test_l1007.py       PIE test on L_Lunden: sub-levels, 1 cm measurements, START → stairs → back
tools/unreal-engine/tests/capture_l1007.py    GPU views of L_Lunden from the shared camera list (map lighting, nothing saved)
tools/unreal-engine/python/build_exterior.py  Hus L's stairwell, the garage and the façades of Hus L/A/B/C as collision, Generated/ExteriorWorld/ (#2279, #2302)
tools/unreal-engine/tests/test_exterior_route.py  PIE route on L_Lunden: START → portik → stairwell → våning −1 → garage (#2279)
tools/unreal-engine/tests/test_facades.py      PIE on L_Lunden: the façades of Hus L, A, B and C stop the player; portik and garage drive open (#2302)
tools/unreal-engine/python/build_site.py     the ground's walkable collision (terrain, streets, paths), Generated/SiteWorld/ (#2280)
tools/unreal-engine/tests/test_site.py       PIE test on L_Lunden: ground height at 17 control points (5 cm), START → courtyard → Höje å (#2280)
tools/unreal-engine/python/build_vegetation.py  the site's trees, shrubs and hedges as foliage with wind: /Game/Lunden/Vegetation/ materials,
                                   Generated/VegetationWorld/ (mesh copies, foliage types, Level_vegetation_foliage) (#2281)
tools/unreal-engine/tests/test_vegetation.py  PIE test on L_Lunden: every exported tree (trunk ≤ 10 cm, height class) and hedge (#2281)
tools/unreal-engine/tests/capture_vegetation.py  GPU views of the vegetation in L_Lunden with all listed sublevels loaded
tools/unreal-engine/tests/prepare_vegetation_profile.py  scratch map for the courtyard frame-time measurement (#2281)
tools/unreal-engine/tests/check_fond.py      commandlet: every backdrop node of fond.glb in Level_fond at the web's place, 5 cm (#2323)
unreal/Lunden/Content/Lunden/Vegetation/      M_LundenFoliage, MI_LundenLeaf, MI_LundenVine and MI_LundenPerennial (LFS)
tools/unreal-engine/tests/test_exterior.py    PIE test: the export's 32 measurement rays through Hus L, A/B/C and the garage, 1 cm (#2279)
tools/unreal-engine/tests/capture_exterior.py GPU views of the composed L_Lunden exterior
unreal/Lunden/Content/Lunden/Maps/L_Lunden.umap  the persistent world map (LFS); written only by compose_world.py
tools/unreal-engine/python/build_player.py    the production player in /Game/Lunden/Player/ from the export (#2284;
                                   succeeds build_pilot_player.py); moves the pilot assets, extension components
tools/unreal-engine/player-extensions.json    components other issues add to the player and its controller (#2284 owns the format)
tools/unreal-engine/python/player_parts.py    #2300 part of build_player.py: BPC_LundenStepSurface, BPC_LundenRest, the sprint and death functions
tools/unreal-engine/python/rest_use.py        #2917 part of build_player.py: BPC_LundenRest's Use and Tick without its own E (UseDoor dispatches)
tools/unreal-engine/tests/test_use_once.py    PIE test (#2917): one hand TryUse per E, pad X and mouse press; the sofa; a full hand rests
tools/unreal-engine/tests/test_player.py      PIE test: eye heights, speeds (indoor/outdoor sprint), jump, fall damage, blackout and wake
tools/unreal-engine/tests/test_player_world.py  PIE test on L_Lunden (#2300): surface classes at the web's control points, sprint, rest, death
tools/unreal-engine/export-landing.mjs       landing-params.json: the web's landing feedback numbers and answers (#2719)
tools/unreal-engine/python/build_landing.py  BPC_LundenLanding: eye dip, thud, ouch, jolt and red cover of a landing (#2719); landing_audio.py bakes the sounds
tools/unreal-engine/tests/test_landing.py    PIE test on L_Lunden (#2719): jump and six drops against the web's answers, silent mixer recording
unreal/Lunden/Content/Lunden/Player/          BP_LundenPlayer, BP_LundenPlayerController, BP_LundenGameMode, BP_LundenCameraManager,
                                   BPC_LundenStepSurface, BPC_LundenRest, Input/ (LFS)
tools/unreal-engine/python/build_seasons.py   the season rule /Game/Lunden/Seasons/BPC_LundenSeasons (#2295)
tools/unreal-engine/tests/test_seasons.py     PIE test on L_Lunden: the Christmas tree, its corner, the patio cushions and beers, the snowman per season-dates.json
tools/unreal-engine/tests/season-rule.test.mjs  season-dates.json against the web's own inChristmas, cushionsOut, beersOut and snowmanOut (Node)
tools/unreal-engine/tests/capture_seasons.py  GPU views of the tree corner on June 21 and December 24
unreal/Lunden/Content/Lunden/Seasons/         BPC_LundenSeasons, MPC_LundenVegetation (LFS; made by build_seasons.py)
tools/unreal-engine/python/build_save.py      the save file /Game/Lunden/Save/: SG_LundenSave, BFL_LundenSave, BPC_LundenSave (#2288)
tools/unreal-engine/tests/test_save.py        PIE test: v0 migration, place/facing/settings/name/look/id over a restart
tools/unreal-engine/python/build_reset.py     WBP_LundenReset, the menu's "Återställ hemmet" dialog (#2625)
tools/unreal-engine/tests/test_reset.py       editor + PIE test: a reset empties only the active player's home (#2625)
tools/unreal-engine/tests/save-v0.sav         frozen version-0 save (no SaveVersion, no PlayerId) for the migration test
tools/unreal-engine/tests/save_isolation.py   the other PIE tests start without the save slot and put it back (#2311);
                                   save_isolation_test.py checks it without Unreal (plain python3)
tools/unreal-engine/tests/closure_alias_test.py  plain python3: no editor Python file keeps a bound Unreal method in its
                                   module globals (#2401, see "Bound Unreal methods and the cycle collector")
unreal/Lunden/Content/Lunden/Save/            SG_LundenSave, BFL_LundenSave, BPC_LundenSave (LFS; made by build_save.py)
tools/unreal-engine/python/build_avatar_rig.py  the avatars' Mannequin rig, retargeter, ABP_LundenAvatar and BP_LundenAvatar (#2290)
tools/unreal-engine/avatar-contract.mjs       writes/checks avatar-contract.json: hit zones, crouch, gait values and the web's own
                                   ray answers from src/config.js (Node, no browser)
tools/unreal-engine/avatar-extensions.json    components other issues add to BP_LundenAvatar (#2291's look: row "Look")
tools/unreal-engine/tests/test_avatar_rig.py  PIE test: hit zones = web contract (1 cm), seven anim states, planted feet
tools/unreal-engine/tests/capture_avatar_rig.py  PIE pictures of the poses and the hit zones (GPU, -RenderOffScreen)
unreal/Lunden/Content/Lunden/Avatar/          Rig/ (Mannequin, web retarget source, IK Rigs, retargeter, BP_LundenAvatar) and
                                   Animation/ (template clips, AS_LundenSit, AS_LundenLie, ABP_LundenAvatar) (LFS; made by build_avatar_rig.py)
tools/unreal-engine/python/build_avatar_looks.py  the looks /Game/Lunden/Avatar/Looks/: BPC_LundenLook, pieces, material, retargeter (#2291)
tools/unreal-engine/avatar-looks.mjs          writes/checks avatar-looks.json: the look code's digits, tags, fields and palettes (Node)
tools/unreal-engine/avatar-parts.mjs          writes/checks avatar-parts.json and the piece GLBs: the web's figure in pieces (Node)
tools/unreal-engine/avatar-looks.html, capture-avatar-looks.cjs  the web side of the look picture pairs (browser)
tools/unreal-engine/tests/test_avatar_looks.py  editor test: code round trip, malformed codes, pieces/colours/scale/height = web
tools/unreal-engine/tests/capture_avatar_looks.py  PIE pictures of looks, front on (GPU, -RenderOffScreen)
tools/unreal-engine/python/build_ui.py        the menu, settings, compass and frame rate /Game/Lunden/UI/ (#2286)
tools/unreal-engine/python/menu_look.py       the web menu's look in UMG: fonts, colours, boxes, pages (#3122)
tools/unreal-engine/python/build_menu_fonts.py   the menu's fonts from ui-art/fonts (the whole editor: it needs Slate, #3122)
tools/unreal-engine/python/build_menu_views.py   the same look for the views the menu opens (#3122)
tools/unreal-engine/ui-art/                   the menu's fonts, icons and pictures; menu-art.cjs draws the pictures from the web's files (#3122)
tools/unreal-engine/ui-extensions.json        menu buttons (#2291) and volume rows with sound classes (#2287) the UI builds from
tools/unreal-engine/tests/test_ui.py          PIE test: compass = web for 9 yaws, menu, Esc, every setting, restart
tools/unreal-engine/tests/compass-rule.test.mjs  test_ui's compass rows against the web's src/compass.js (Node)
tools/unreal-engine/export-wind.mjs           writes/checks wind-params.json: WIND and simWind's answers (Node) (#2612)
tools/unreal-engine/python/wind_sim.py        windsim.js simWind as pure Blueprint functions for BP_LundenRealWeather (#2612)
tools/unreal-engine/tests/wind_sim_check.py   SimWind and ApplyWind against wind-params.json, headless (#2612)
tools/unreal-engine/tests/test_wind_sim_live.py  PIE: the sky, MPC_LundenWeather wind and the wind sound follow simWind (#2612)
tools/unreal-engine/export-audio.mjs          writes/checks audio-params.json: FOOTSTEPS, strides, WIND_SOUND, AMBIENT_BED, ROOM_REVERB,
                                   the river line and the web's own sound-function answers (Node, no browser) (#2287);
                                   hail and the thunder measured from the web's sfx.thunder (#2402)
tools/unreal-engine/python/build_audio.py     footstep MetaSounds, wind and bed loops, sound classes, reverbs and BPC_LundenAudio (#2287)
tools/unreal-engine/python/weather_audio.py   MS_LundenThunder and the strike clock for build_audio.py (#2402)
tools/unreal-engine/tests/test_audio.py       PIE test: formulas = web's answers, steps per surface and stride, room zone, indoor wind/bed,
                                   hail level and the strike rule (#2402)
tools/unreal-engine/tests/test_audio_render.py  silent render to WAV (needs an audio device, final gain 0; not via run-tests.ps1)
tools/unreal-engine/tests/audio-render-compare.py  the WAVs against the web's synthesis (steps, rain, hail, window, thunder): level, length, centroid
unreal/Lunden/Content/Lunden/Audio/           sound classes, MS_Lunden* MetaSounds, RE_Lunden* reverbs, BPC_LundenAudio (LFS; build_audio.py)
tools/unreal-engine/tests/capture_menu.py     pictures of every menu page and view, in PIE (1280x720) or in the game (other sizes, #3122)
tools/unreal-engine/tests/menu-web.cjs        the same pages of the web's menu, with measurements (#3122)
tools/unreal-engine/tests/capture_ui.py       PIE screenshots of the HUD, start/settings/pause menu (GPU, -RenderOffScreen)
unreal/Lunden/Content/Lunden/UI/              BFL_LundenSettings, WBP_LundenHud, WBP_LundenMenu, BPC_LundenUI, SM_LundenVolumes,
                                   Input/IA_LundenMenu, IA_LundenMeasure*, IMC_LundenUI, IMC_LundenMeasure, IMC_LundenInvertY (LFS, built by build_ui.py)
tools/unreal-engine/python/build_lighting.py  sky, sun/moon clock, weather post process and the lamps (#2283): Lighting/ assets and
                                   the generated sub-level Generated/Lighting/Level_lighting
tools/unreal-engine/tests/test_lighting.py    PIE test: lamp ids = export ids, lamp events, sun/moon cases, rain/snow toggles, PC clock
tools/unreal-engine/check-sun.mjs             Unreal's sun and moon (lighting-result.json) against the web's daycycle.js/moon.js, 1°
tools/unreal-engine/python/snow_cover.py     the snow cover's LundenSnow step and its collection parameters (#2609; snow-params.json)
tools/unreal-engine/tests/snow-cover-fixture.mjs + snow_cover_check.py  the snow cover: web answers, then the Blueprint on them
tools/unreal-engine/tests/capture_lighting.py GPU views of L_Lunden with its own lighting: day, evening, rain and snow (nothing saved)
tools/unreal-engine/capture-streamed.ps1 + tests/capture_streamed.py  the same views with Nanite kept, streamed in a ticking hidden editor (#2547)
tools/unreal-engine/python/neutral_tonemap.py  M_LundenNeutralTonemap: three.js r170 NeutralToneMapping in place of Unreal's tonemapper (#2396)
tools/unreal-engine/tests/neutral_tonemap_probe.py + check-neutral-tonemap.cjs  its curve against three.js itself, within 1/255 (#2396)
unreal/Lunden/Content/Lunden/Lighting/        BP_LundenSky, BP_LundenLamp, MPC_LundenWeather, M_LundenPrecipitation,
                                   T_LundenHemisphere (LFS; made by build_lighting.py), T_PilotClearSky (the #2246
                                   pilot map’s sky cubemap)
```

The rendering values in `Config/DefaultEngine.ini` are **assumptions** modelled on what a UE 5.x Blank C++ template
writes (Lumen global illumination and reflections, virtual shadow maps, DX12 with SM6, no static lighting). The
5.8.4 editor and commandlets load them without errors or rewrites (phase B). The composed Lunden world's
`BP_LundenSky` Weather component overrides the project defaults for global illumination and reflections
as described under [lighting](#lighting-sky-and-weather-2283). Packaging settings belong to #2248.

## Requirements

Engine: **Unreal Engine 5.8.x**, locked to **5.8.4** (latest stable hotfix 2026-10-20; 5.9 is only a preview),
installed with the Epic Games Launcher. A source build of the engine is not needed for a client game (a dedicated
server would need one; not planned).

The editor and its Python tests only need the installed engine. The packaging workstation also has the UE 5.8 Windows toolchain (Epic's
[Visual Studio setup](https://dev.epicgames.com/documentation/unreal-engine/setting-up-visual-studio-development-environment-for-cplusplus-projects-in-unreal-engine)
and [hardware/software specifications](https://dev.epicgames.com/documentation/unreal-engine/hardware-and-software-specifications-for-unreal-engine)):

- Visual Studio 2022 **17.14+** or Visual Studio 2026 (18.x) with the *Game development with C++*,
  *Desktop development with C++* and *.NET desktop development* workloads;
- MSVC v143 **14.38+** (14.50 recommended), Windows SDK **10.0.22621.0+**, .NET Framework 4.6.2 targeting pack;
- UnrealBuildTool runs on the .NET SDK bundled with the engine; a system .NET is not required.

The development PC (i9-10900K, RTX 3080, 32 GB RAM, Windows 11 Pro) is above Epic's recommendation for the editor.

### Install steps (done by the user; the Epic login cannot be automated)

1. **Epic Games Launcher** → sign in → *Unreal Engine* → *Library* → **+** next to *Engine Versions* → choose
   **5.8.x** → install to the default `C:\Program Files\Epic Games\UE_5.8`. In the engine's dropdown, turn off
   automatic updates so a new hotfix does not silently replace the locked version.
2. **Visual Studio 2022 Community** with the project's component list
   [`tools/unreal-engine/lunden-unreal.vsconfig`](../../tools/unreal-engine/lunden-unreal.vsconfig): download the bootstrapper
   https://aka.ms/vs/17/release/vs_community.exe and run, from the repository root on Windows,

   ```text
   vs_community.exe --config tools\unreal-engine\lunden-unreal.vsconfig
   ```

   (or *Visual Studio Installer → More → Import configuration* for an existing install). The file selects the
   CoreEditor, NativeGame (*Game development with C++*), NativeDesktop (*Desktop development with C++*) and
   ManagedDesktop (*.NET desktop development*) workloads, MSVC v143 x64/x86, Windows 11 SDK 22621, the
   .NET Framework 4.6.2 targeting pack, C++ diagnostic tools and `Component.Unreal.Ide` (IDE support for Unreal
   Engine). The separate "Unreal Engine installer" component is not included: the engine comes from the Launcher.
   VS 2026 also satisfies Epic's requirements.
3. Check: `powershell.exe -NoProfile -File tools/unreal-engine/check-environment.ps1` must end with
   `OK: the Unreal environment matches the project lock.`

`check-environment.ps1` deliberately checks only what a build needs: a VS 2022 17.14+/2026 instance with MSVC 14.38+, a
Windows SDK 10.0.22621.0+ and the .NET Framework 4.6.2 targeting pack. Other components of the `.vsconfig` that are
missing are listed for information; Unreal-specific VS components are never checked.

## Version lock

- `EngineAssociation: "5.8"` in `Lunden.uproject` makes the Launcher/editor pick the installed 5.8 engine.
- `unreal/Lunden/ENGINE_VERSION` holds the exact hotfix (`5.8.4`). `check-environment.ps1` (and every script that runs the
  engine) reads `Engine\Build\Build.version` and fails with exit code 3 on any other version:
  `ERROR: Wrong engine version: found 5.8.3 …, the project is locked to 5.8.4`.
- Upgrading (a new 5.8 hotfix, or 5.9 once it is stable) is a deliberate change in its own issue: update
  `ENGINE_VERSION` (and `EngineAssociation` for a minor version), rebuild, re-run the tests.

## No windows on the user's desktop (user, 2026-11-21)

Agents run everything hidden; the user works on the same PC. Never open a visible window:

- Unreal (editor commandlets, packaged game, tests): `-unattended -nosplash` plus `-RenderOffScreen` when frames are
  needed (screenshots, rendering tests) or `-nullrhi` when they are not. Never start the editor GUI or a game window.
- Windows Git: `git.exe -c core.editor=true` with `-m`/`-F` (an editor once opened on the desktop).
- PowerShell/other Windows tools from WSL: run as console processes (`powershell.exe -NoProfile -File …`); a tool that
  would open a window gets its headless flag or is started hidden (`Start-Process -WindowStyle Hidden`).

If a check genuinely needs a visible window, ask the user first.

## Where the Unreal checkout lives

The global WSL rule is to work in ext4 mirrors, but the Unreal editor, UnrealBuildTool and Visual Studio are
Windows programs: building a project on a `\\wsl.localhost\…` path is slow or fails. **Decision (#2243, can be
overturned in one sentence): Unreal work runs in a dedicated Windows clone,
`C:\Users\Olof\Documents\lunden-unreal-engine`**, made and committed with **Windows Git** (Git LFS 3.8.1). It is a
plain clone of GitHub, **not** the `winc` side of the WSL mirror (`C:\Users\Olof\Documents\lunden-3d-apartment`)
and **not** registered with `wsl-repo-sync`: the mirror must stay clean for the sync (see below), and engine output
(`Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`) would otherwise sit in the synced tree. One-time setup:

```text
git clone --filter=blob:none https://github.com/solwation/lunden-3d-apartment C:\Users\Olof\Documents\lunden-unreal-engine
cd C:\Users\Olof\Documents\lunden-unreal-engine
git lfs install --local
git config lfs.fetchexclude " "
git lfs pull
```

The opt-in value is a single space (#2795): `git config lfs.fetchexclude ""` silently sets nothing in Windows PowerShell
5.1, which drops the empty argument (git then only reads the key), and `git lfs pull` afterwards exits 0 with every Unreal
asset still a pointer. `" "` works in cmd, Git Bash and PowerShell 5.1 and 7; `tools\unreal-engine\check-lfs.ps1 -Fix` does
the same and checks the result.

The scripts refuse to run the engine on a WSL/UNC checkout (exit code 6) and only warn in `check-environment.ps1`.
For the first content-only cook, use a fresh Windows checkout. Earlier native or temporary
build targets in an old checkout’s ignored `Intermediate/` or `Binaries/` can make UAT
look for a project-specific editor receipt.

- WSL Git has **no git-lfs**. A `.uasset` committed from WSL would bypass the LFS filter and land in normal Git
  history. Commit Unreal binaries only with Windows Git (`"/mnt/c/Program Files/Git/cmd/git.exe"` from WSL, or
  Git for Windows directly) until git-lfs is installed in WSL.
- Text files (`.uproject`, `Config/`, `Content/Python/`, `tools/unreal-engine/`, this document) can be edited and committed
  from the ext4 mirror as usual; the LFS rules do not touch them.
- **LFS and the WSL mirror (verified 2026-11-20 with throwaway clones):** WSL Git without git-lfs checks out an LFS
  commit as the 129-byte pointer text and `git status` stays clean (`git hash-object` of the pointer equals the
  committed blob). A WSL push to an `updateInstead` mirror on `/mnt/c` writes the pointer too, and Windows Git in
  that mirror also reports it clean; a Windows Git checkout there keeps the pointer (`.lfsconfig` excludes
  `unreal/**`) and marks the `lockable` file read-only, which a later WSL push still replaces. **The one way to break
  the sync:** real LFS content in the mirror (someone runs `git lfs pull` or clears `lfs.fetchexclude` in
  `C:\Users\Olof\Documents\lunden-3d-apartment`). Both Gits then report the `.uasset` as modified, `updateInstead`
  rejects every push ("Working directory has unstaged changes") and `wsl-repo-sync` stops with a warning. Never
  pull LFS content into the mirror; Unreal work belongs in the dedicated clone.

## Scripts (`tools/unreal-engine/`)

The Windows entry points use PowerShell (Windows PowerShell 5.1 or PowerShell 7) and are callable from WSL.
For a local Linux development engine, use the [separate Linux runner](#linux-development-in-wsl-2467).

```text
powershell.exe -NoProfile -File tools/unreal-engine/check-environment.ps1
powershell.exe -NoProfile -File tools/unreal-engine/build-editor.ps1 [-Configuration Development|DebugGame]
powershell.exe -NoProfile -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/smoke_create_asset.py [args…]
powershell.exe -NoProfile -File tools/unreal-engine/run-tests.ps1 [-Filter Editor.Python.Lunden.] [-WithRhi] [-FixedFps 20]
```

Run repository scripts on a Windows host whose existing policy permits them. Every engine script
takes `-EngineDir <root>` (or the environment variable `LUNDEN_UNREAL_ENGINE_ROOT`); otherwise the engine is found through the
registry (`HKLM\SOFTWARE\EpicGames\Unreal Engine\5.8`), the Launcher's `LauncherInstalled.dat` and finally the
default path. Logs go to `unreal/Lunden/Saved/Logs/<script>-<time>.log` and test reports to
`unreal/Lunden/Saved/Automation/<time>/` (both ignored by Git).

| Script | Runs | Success means |
|---|---|---|
| `check-environment.ps1` | nothing; reports project, engine, VS/MSVC, SDK, .NET | exit 0 and `OK: …` |
| `build-editor.ps1` | reports the content-only project status | exit 0 |
| `run-python.ps1` | `UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script="<file> <args>" -unattended -nullrhi …` | exit 0 **and** no `LogPython: Error`/traceback in the log |
| `run-tests.ps1` | `UnrealEditor-Cmd.exe <uproject> -ExecCmds="Automation RunTests <filter>; Quit" -TestExit="Automation Test Queue Empty" -ReportExportPath=… -nullrhi` | editor exit 0 and report `index.json` with ≥ 1 passed, 0 failed and 0 not run |

Exit codes (all scripts): 0 ok, 1 command failed, 2 engine not found, 3 wrong engine version, 4 toolchain
(VS/MSVC/SDK/.NET targeting pack) missing, 5 project files invalid (also: Unreal assets still Git LFS pointers, #2795), 6 checkout on a WSL/UNC path, 7 disk full or too
little free space (#2794).
When the environment is not usable the scripts run **nothing**: they print the problems and the exact command they
would have run.

The Windows wrappers wait for the primary editor process. Trace and Zen services may keep running.
`sync-import.ps1` uses `run-python.ps1 -Summary` to print selected lines from the editor log
after each step and keep the live editor output out of the import pipeline.
#2727: `sync-import.ps1` starts each step as its own process (`Invoke-StepProcess` in `common.ps1`) and waits for that
process, not for a pipe or console handle its editor's services inherit. A step that runs past `-StepTimeoutMinutes`
(default 60; the zone import three times that) is stopped with its editor (`Stop-OwnProcessTree` leaves the shared
`zenserver` and `UnrealTraceServer` running) and the sync fails naming it. Each step prints its time, and the end prints
all of them with the total. The scripts set `GIT_TERMINAL_PROMPT=0` and `GCM_INTERACTIVE=Never`, so Git, Git LFS and Git
Credential Manager fail at once instead of waiting for a hidden sign-in dialog; a fresh checkout's LFS download then needs
credentials that need no prompt (a cached sign-in, or a token header). `tests/editor-test.ps1` checks the step runner.
#2794: a full C: once let a step save a truncated `BP_LundenRealWeather`, `ST_LundenRealWeather` and a 400 KB
`Level_kvarteret_interaction.umap` and carry on. `run-python.ps1`, `run-tests.ps1` and each `sync-import.ps1` step now
check the free space on the project's drive first (`Test-StepFreeSpace` in `common.ps1`): below `LUNDEN_MIN_FREE_GB`
(default 6) they run nothing and exit 7 naming the step and the free space, and below `LUNDEN_WARN_FREE_GB` (default 15)
they warn. The default is 6, not the issue's 15, because this PC's C: runs the release and three workers with about
8.5 GB free; 6 GB is a *guess* at one step's room. After the editor exits they scan its log for disk-full errors (`not
enough space on the disk`, `ERROR_DISK_FULL`, Zen's `Insufficient Storage`, `No space left on device`, …), exit 7 and
list the assets the log says the step saved (`LogSavePackage`, `Saving package`, the builders' `saved` lines), which may
be truncated; `sync-import.ps1` then stops. `tests/editor-test.ps1` simulates both with a 1 000 000 GB limit and a fake
editor that writes a disk-full line after saving an asset.

#2991: On Windows, `sync-import.ps1` temporarily makes versioned `.uasset` and `.umap` packages in
`unreal/Lunden/Content` writable while the Unreal steps run. It restores the local file attributes even
when a step fails. Git LFS locks still apply when committing the resulting changes. Use separate checkouts
for simultaneous imports.

#3187: Generated packages (`Content/Lunden/Generated`) are never versioned, and the builders delete them before
building them again. `EditorAssetLibrary.delete_asset` fails on a file with the Windows read-only attribute, so
`sync-import.ps1` clears that attribute on every untracked file there before the first Unreal step and names each file
(`[read-only] cleared …`). The cause of such attributes was not found: Git LFS 3.8.1's post-checkout and post-merge hooks
set it only on tracked lockable files (checked with ignored and untracked `*.umap` files). `build_interaction.py`
also clears it on its own levels and classes, and removes a leftover package file the asset registry cannot read
(a partial save of an aborted run), which otherwise makes `save_map` fail on that path.

#3188: the versioned `BPC_LundenHand` reads two generated classes, `BP_LundenRiverFishing` (`UseCatch`/`EatCatch`) and
`BP_LundenTurbo` (`FovHeld`, #2897). In a clone whose generated copy predates a new member, the first step that loads the
hand failed: the hand's compile error survived run-python.ps1's #2867 recheck while either class was still old. So
the sync's first derived step, `build_hand_classes.py`, rebuilds both in one editor before any other builder:
`build_river_fishing.py` (needs only the imported zone; no longer in the later list) and `build_turbo.py --class-only`
(widget and Blueprint only, without level or stamp; the ordinary `build_turbo` step after `build_interaction.py`
places the actor). Both skip themselves when unchanged. A new generated class that the hand reads belongs there too
(`strings -n 8 BPC_LundenHand.uasset | grep /Game/Lunden/Generated/` lists the hand's generated references).

Verified engine behaviour (5.8.4): `UnrealEditor-Cmd` returns non-zero whenever the log's final *Warning/Error
Summary* contains an error (exit 1, e.g. two Asset Manager errors before the GameFeatureData rule existed), −1 when
a Python script raises or cannot be loaded, and 255 when an Automation Test fails. A builder that recreates a Blueprint's
functions makes the Blueprints calling them log compile errors meanwhile (#2867). When the builder logged its
`LUNDEN_…_OK` line and only such errors came before it, `run-python.ps1` compiles those callers in a fresh editor
(`python/check_blueprints.py`), and that run decides the exit code. Every other error still fails the step.
`run-python.ps1` passes the script
path with forward slashes, because with arguments the commandlet parses `-script` as a command line in which a
backslash is an escape (`\tools` became `<TAB>ools`); paths with spaces are not supported in that form.
`index.json` from the Automation report has the fields `succeeded`, `succeededWithWarnings`, `failed` and `notRun`.
`run-tests.ps1` activates Epic's prebuilt `PythonAutomationTest` editor plugin and selects
`Editor.Python.Lunden.` by default. `-FixedFps N` (#3216) adds `-UseFixedTimeStep -FPS=N`: every frame advances game
time by exactly 1/N s however long it takes to render, so a PIE test plays the same game seconds on a shared or slow GPU
(at 3 FPS, real time let walks overshoot their goal, lost one-tick console key presses, and froze anything that ignores
frames over a limit, such as the outdoor gym's `maxStep`). Use it for PIE tests that follow gameplay: 20 matches
`test_gym_course.py`'s pacing. Wall-clock waits in a test still count real seconds, so give them room for a slow frame
rate. Leave it out (0, real time) for tests that measure real time, such as audio recorded through the mixer. The fixture
test loads the versioned LFS material
through the editor. `run-python.ps1` and `run-tests.ps1` check the engine lock without
requiring a C++ compiler. Use `check-environment.ps1 -SkipToolchain` for the same
editor-only check. The scripts that start the editor store their logs and reports under `unreal/Lunden/Saved`. The smoke script creates and
removes its own ignored `/Game/Lunden/_Smoke` folder. In the #2268 isolated content-only
check on UE 5.8.4, the Epic-signed editor returned 0 and `LUNDEN_SMOKE_OK`.
Automation reported one pass for `Editor.Python.Lunden.test_fixture_material`.
With the material removed from that copy, the same test reported one failure
and exit 255. The check produced no project DLL and no new Code Integrity
3033/3077 events for Lunden DLLs. These command lines ran directly through
the installed editor on the Smart App Control host.

### Linux development in WSL (#2467)

The user also develops on `olw-win10`, away from the Windows Unreal workstation.
Use Epic's [precompiled Linux archive](https://dev.epicgames.com/documentation/en-us/unreal-engine/linux-development-quickstart-for-unreal-engine)
at the **same exact version as `ENGINE_VERSION`**. The Linux runner refuses a missing or
different engine. This is a local development setup, not the Linux release requested in
#2422 or a replacement for Windows packaging and visual acceptance.

`tools/unreal-engine/run-linux.py` reads local, untracked settings from
`~/.config/lunden-unreal/linux.json`:

```json
{
  "engineRoot": "/mnt/d/UnrealEngine/5.8.4",
  "dataDir": "/mnt/d/LundenLinux",
  "vulkanIcd": "/usr/share/vulkan/icd.d/lvp_icd.json",
  "allowCpuDevice": true
}
```

`engineRoot` and `dataDir` can also be supplied as `--engine-root` and `--data-dir`;
`LUNDEN_UNREAL_LINUX_ROOT` overrides the local engine setting. The Vulkan fields are
optional and apply only to a rendered invocation. Keep the source checkout on ext4.
`allowCpuDevice` explicitly allows a software Vulkan device; it does not emulate
unsupported Vulkan features. Optional `libraryPath` supplies per-process driver
libraries when an isolated runtime needs them.
On this host the WSL virtual disk is on C:, which has little physical free space;
its advertised virtual capacity is not free host storage. The engine and caches use
D: instead. This avoids moving or shutting down the running WSL distribution.

```sh
python3 tools/unreal-engine/run-linux.py check
python3 tools/unreal-engine/run-linux.py python tools/unreal-engine/python/smoke_create_asset.py
python3 tools/unreal-engine/run-linux.py tests Editor.Python.Lunden.test_fixture_material
# Explicit, reduced offscreen renderer/profile probe:
python3 tools/unreal-engine/run-linux.py --render --timeout 1800 python tools/unreal-engine/python/probe_linux.py
# Explicit CPU renderer (slow; no GPU acceleration):
python3 tools/unreal-engine/run-linux.py --render --allow-cpu-device --timeout 1800 --vulkan-icd /usr/share/vulkan/icd.d/lvp_icd.json python tools/unreal-engine/python/smoke_render_linux.py /absolute/output/path
# CPU Automation capture with a 30-second interactive-framerate wait (#2472):
python3 tools/unreal-engine/run-linux.py --render --allow-cpu-device --cpu-automation-wait 30 --timeout 1800 tests Editor.Python.Lunden.test_door_groups_capture
# Reserve 17 of 20 logical threads from shader compilation on the example host (#2518):
python3 tools/unreal-engine/run-linux.py --render --allow-cpu-device --shader-reserved-threads 17 --timeout 1800 python tools/unreal-engine/python/smoke_render_linux.py /absolute/output/path
```

Python and Automation use NullRHI by default, so functional checks need no GPU.
`--render` explicitly allows commandlet rendering and selects offscreen Vulkan SM5
with a 640×360 window-size hint and the low profile: no Lumen,
Nanite, ray tracing, virtual shadows, volumetric fog/clouds or expensive post effects.
These quality values are **guesses for local development**, not equivalent image
acceptance settings. The hint does not resize the embedded live PIE viewport:
`LevelEditorSubsystem.editor_request_begin_play()` uses the active editor viewport,
regardless of the floating-window PIE settings. Use `tests/viewport_capture.py` for
native captures from that same live view: the Linux runner supplies the explicit
`--render-size WIDTHxHEIGHT` (default 640×360), and the helper asks Unreal's
`HighResShot` to redraw it at that size. It does not use SceneCapture or resample a
saved image. The running editor viewport may remain larger; this does not establish
lower ongoing PIE/CPU cost. The Windows `shot` path is unchanged without the Linux
runner's process-local environment opt-in.

The runner reads original PNG IHDR dimensions for native screenshot traces from
this invocation and fails on a mismatch, preserving the native exit code, original
file, actual/expected dimensions and path in `result.json`. Old unchanged PNGs cannot
supply evidence. Runs that produce no screenshots record `no-screenshots` and can
still pass their functional checks. Additional screenshot locations outside the
project's `Saved` tree require `--screenshot-dir PATH`; arbitrary render-target
exports are separate from native viewport screenshots.

Capture scripts that create their own render targets must also
choose a reduced target size; the viewport flags cannot change those targets. The
runner appends `linux-low.ini` to a per-run copy of the
current `DefaultEngine.ini` and selects it with `-DefEngineIni`; it does not edit the
project's defaults. The opt-in Linux profile disables anti-aliasing
(`r.AntiAliasingMethod=0`): FXAA produced colored pixels at the constrained scene
boundary on the tested CPU Vulkan device. Disabling it removes that observed
artifact at the cost of more jagged geometry edges; this is a development quality
tradeoff, not a Windows profile change. The configuration-startup and AA0/AA1/AA0
proof, original images and device/source limits are in [#2470 verification](../verification/2470/README.md).
This preserves the base config hierarchy and supports the RHI
array, unlike individual command-line property overrides
([Epic's configuration rules](https://dev.epicgames.com/documentation/unreal-engine/configuration-files-in-unreal-engine)).
For rendered Automation tests with the CPU device explicitly allowed,
`--cpu-automation-wait SECONDS` sets Unreal's
`DefaultInteractiveFramerateWaitTime` in that per-run config. The runner records
the requested wait in `result.json`. The framerate threshold, its required
duration, and the fixture's assertions and timeouts retain their normal values.
Regular invocations and Windows retain the engine's existing wait.

For a rendered run with a cold shader cache, `--shader-reserved-threads COUNT`
sets the engine's `NumUnusedShaderCompilingThreads` and
`NumUnusedShaderCompilingThreadsDuringGame` in the per-run config and records
the reservation in `result.json`. The value is the number of threads to
reserve. A larger value requests less local shader parallelism. Use a smaller
value on a host with more memory available per shader worker, or omit the flag
to use the ordinary engine settings. With the flag, the per-run config also
raises `ShaderCompilerCoreCountThreshold` to the largest signed 32-bit value:
otherwise UE 5.8.4's interactive Automation editor replaces the absolute reserve
with its percentage rule above 12 logical CPUs. Commandlets already use the
absolute reserve. The Unreal log reports how many workers
the engine actually chose. The editor slot, process time limit and result
checks also apply with the reservation. The [cold Automation verification](../verification/2518/README.md)
records three workers, a completed fixture image and separate native/runner/outer results.

Use `python tools/unreal-engine/python/probe_linux.py` through the runner to check
the applied quality settings inside the engine. `--vulkan-icd /absolute/path.json`
can select a different installed driver for one rendered run; the recorded result
includes the selected ICD, source revision and effective INI hash.

Per-run logs, the effective INI, Automation report and `result.json` are under
`dataDir/runs/`; caches use `dataDir/DerivedDataCache` and `dataDir/Zen`. A zero exit without a log or with
a Python traceback fails. Shader source `error:` diagnostics and material compile failures
also fail, even when Unreal logs them as warnings and exits 0 after selecting a fallback
material (#2496). `result.json` retains that actual native `exitCode: 0`, records the
matching `logErrors`, and sets `passed: false`; the runner itself returns 1. Ordinary
shader-cache misses/recompile warnings are allowed. Automation additionally needs a report with at least one
pass, no failures and no unrun tests. Timeouts terminate this invocation's process
tree, including detached shader workers: the Linux runner acts as their child
subreaper. It lets the editor shut down normally, gives orphaned workers a short
exit grace, then kills/reaps remaining workers without invoking orphan signal handlers.
Existing children are preserved. Trace/Zen services are left to their own owner/sponsor
lifetime only when their actual executable path and this editor's owner/sponsor arguments
match; process names alone grant no exception. The runner records an incomplete failed
`result.json` before launch and atomically replaces it after completion, timeout, cleanup
failure or SIGTERM/SIGINT cancellation. Cancellation remains failed with exit 143/130;
an uncatchable hard kill leaves `completed: false`, never a successful result (#2471).
On WSL, the runner takes the same PC-wide editor slots and checks free Windows
memory immediately before launch, as required by the orchestra policy.
The Linux development runner and Shipping cook also share an atomic
`/tmp/lunden-unreal-zen-8558.lock` directory (#2528). Different checkouts, data
directories and user homes in the same Linux filesystem must serialize: UE's
separate Zen data paths otherwise still compete for port 8558. A competing call
fails before taking a PC slot or starting an editor; it never stops the holder.
`--wait-zen SECONDS` (#2589) queues FIFO instead: each waiter takes a ticket in
`/tmp/lunden-unreal-zen-8558.lock.queue` (arrival time, PID and start ticks), polls
every second and only the oldest live ticket may take the guard, so no waiter starves.
Tickets of dead owners are removed; the guard itself is never removed. A call
without `--wait-zen` still fails at once and does not pass a live queue.
The receipt records the guard, owner, data path and cleanup outcome. Normal,
timeout and handled cancellation cleanup releases only the invocation's own
guard. A hard-killed supervisor or unconfirmed native cleanup leaves the guard
in place. Do not automatically remove it because its wrapper PID ended: first
check that owner's editor, descendants and Zen have ended, then manually recover
the exact owned guard. Unmodified/manual launches and other Linux filesystems or
WSL distributions do not participate in this serialization.
The default timeout is 300 seconds; first-time shader compilation can exceed ten
minutes on this host, so the first rendered probe above allows 1,800 seconds.

The standard Ubuntu Mesa packages on this host expose only llvmpipe (CPU). A private
Mesa Dozen 26.1.8 runtime in `~/.local/share/lunden-unreal/vulkan` exposes the actual
Intel UHD 630 through D3D12. Its GPU buffer, 16×16 render-target clear/readback and shader-based
triangle/pixel-readback probes pass. However, actual Unreal SM5 startup crashes in
the Intel D3D12 driver during early timestamp-query-pool reset; no supported
workaround was verified. Keep this driver experimental and use the explicit CPU
fallback for the local renderer. Dozen reports Vulkan 1.2.354,
dynamic rendering and synchronization2, but no descriptor indexing or buffer device
address. The headless build has no window/swapchain support. Never raise advertised
API versions or bypass profile checks to call it compatible with Unreal. Select it
per process; no system driver or global loader configuration is replaced. Exact local
source versions/hashes are in the runtime's `provenance.json`; the investigation and
engine verification are tracked in #2467.
The actual CPU Vulkan fixture render passes; [results and limitations](../verification/2467/README.md).

The local installation contains the prebuilt x86-64 editor/runtime (about 31 GiB).
Source, intermediate files, debug symbols, templates, Extras and LinuxArm64 were
omitted to save space; the original Epic archive is retained on D: for restoration.
This content-only setup does not establish C++ compilation, cooking or packaging
support. The prepared source/assets checkout is `/home/devcontainers/lunden-linux`;
generated world/lighting assets still require their documented build steps.
Git LFS is installed in the user's `~/.local/bin`; the prepared checkout contains
the real committed assets, rather than LFS pointer text.

### Python test collector caveat

**Bound Unreal methods and the cycle collector (#2401).** The PythonAutomationTest plugin runs every `test_*.py` in
its own copy of the globals dict. The test's functions point back at that dict, so after the test it is cyclic
garbage, and Python's cycle collector frees it at the next garbage collection, usually when the next test loads a map.
UE 5.8.4's PythonScriptPlugin returns a bound method (`u.EditorAssetLibrary.load_asset`, or any method of a wrapped
object) as a `builtin_function_or_method_with_closure`. That type inherits `PyCFunction_Type`'s weak-reference offset
of 40 bytes, but the object itself is only 40 bytes long (`PyMethodWithClosure.cpp` sets the base as a doc-generation
"hack"). Freeing such an object by reference count is safe. The cycle collector is not: `handle_weakrefs` reads the 8
bytes after the object as its weak-reference list, so the editor dies with `EXCEPTION_ACCESS_VIOLATION` in
`python311.dll` whenever those bytes are not zero. That is an engine bug, and this is the workaround: never keep a
bound Unreal method in module globals, or in anything else that may outlive a test as cyclic garbage. Write a `def`
that calls it instead. `test_audio.py`'s module-level `load = u.EditorAssetLibrary.load_asset` crashed
`test_window_audio` while it loaded `L_Lunden` in the same process. A memory probe found that object's weak-reference
slot full of stale bytes, and the minidump put the crash in the weak-reference loop.
`python3 tools/unreal-engine/tests/closure_alias_test.py` flags module-level `<unreal>.<Class>.<method>` aliases. It
cannot tell a method alias on a wrapped object (`f = actor.some_method`) from a property, so do not write one of those
either.

For local Shipping archives, see [Build location](#build-location-decision-2244).

## Git LFS (Unreal only)

`.gitattributes` in the repository root puts **only files under `unreal/`** in Git LFS:

- `unreal/**/*.uasset` and `unreal/**/*.umap`: `filter=lfs diff=lfs merge=lfs -text lockable`;
- source art and import files under `unreal/`: `*.fbx *.obj *.glb *.exr *.hdr *.png *.tga *.psd *.tif *.tiff
  *.jpg *.jpeg *.wav *.ogg *.mp3 *.mp4` (LFS, not lockable).

**Never add an LFS rule outside `unreal/`.** GitHub Pages cannot serve LFS files and the Pages checkout does not
fetch them, so an LFS-tracked web file (`models/*.glb`, `music/*`, `textures/*`, `data/*`, `icons/*` …) would be
published as its pointer text ([GitHub: Git LFS and Pages](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage)).
Check with `git check-attr -a -- <path>`: web paths must print nothing, `unreal/**/*.uasset` must show `filter: lfs`
and `lockable: set`.

`.lfsconfig` sets `lfs.fetchexclude = unreal/**`, so agent clones, cloud sessions and CI never download Unreal
content. The Unreal checkout opts in locally, once (a space, not `""`: see #2795 above):

```text
git config lfs.fetchexclude " "
git lfs pull
```

#2795: without that opt-in `git lfs pull` leaves `unreal/**` as pointer files and still exits 0 (the exclusion also
covers checkout, so objects already in `.git/lfs/objects` stay unused); that is how a Windows clone kept `M_LundenTiled`,
`M_LundenGrass` and `MPC_LundenVegetation` from `de9a69d8` as pointers. `tools/unreal-engine/check-lfs.ps1` lists the
LFS-tracked files under `unreal/` that are still pointers (exit 5, with the fix; `-Fix` opts in, pulls and checks
again), and the scripts that start the engine (`run-python.ps1`, `run-tests.ps1`, `capture-streamed.ps1`, `release.ps1`
through `Resolve-UnrealForRun`, and `sync-import.ps1` once before its first step) refuse with the same list and exit 5.
`LUNDEN_SKIP_LFS_CHECK=1` skips it in those scripts (sync-import sets it for its own steps after its check).
`tests/editor-test.ps1` covers the listing, the opt-in and run-python's refusal.

**Quota (user decision, non-blocking now; #2242 point 3):** GitHub Free includes 10 GiB LFS storage and 10 GiB
download per month ([billing](https://docs.github.com/en/billing/concepts/product-billing/git-lfs)). Every saved
version of a binary `.uasset` is stored in full, and every clone that pulls LFS downloads it. Recommendation: start
on Free, report the LFS size in each Unreal delivery (`git lfs ls-files -s`), add large source files (raw EXR,
photos) only when they are actually used, and keep generated imports (#2245) out of Git where possible.

## Web protection

- `.github/workflows/pages.yml` ignores pushes that only change `unreal/**`, `tools/unreal-engine/**` or `shared/schema/**`
  (the JSON schemas planned in #2245, not loaded by the web), in addition to docs/material/cloudflare/`*.md`.
  A web change still deploys as before.
- `tools/stamp.sh` copies an explicit list of web files (unchanged) and, at the end, **fails the build** with
  `::error::` if any published file starts with `version https://git-lfs.github.com/spec/v1` or has the extension
  `.uasset/.umap/.pak/.utoc/.ucas`. A clean build prints `site ok: no Git LFS pointers or Unreal packages in …`.
- Unreal changes need **no** `data/changelog.json` entry: that file is the web version's note on the freezer. The
  Unreal version's change history becomes release notes (#2250).

## Claude Code and MCP

Stable automation does not depend on MCP: headless Python (`run-python.ps1`), commandlets, Automation Tests
(`run-tests.ps1`) and later `RunUAT BuildCookRun` are the primary route. MCP is a complement for interactive work in
an open editor.

- **Plugins in `Lunden.uproject`:** `ModelContextProtocol` (the server, "Unreal MCP", experimental in UE 5.8) and
  `AllToolsets` (mounts the toolset plugins; without it the server exposes no tools). Both exist in 5.8.4 under
  `Engine/Plugins/Experimental/` (verified). Names first came from Epic's
  [setup.md](https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin/blob/main/skills/unreal-mcp/references/setup.md).
- **Claude Code plugin** (Epic, MIT): https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin.
  Optional: `/plugin install unreal-engine-skills-for-claude-code@claude-plugins-official`. It ships skills
  (`unreal-mcp`, `unreal-skill`, `create-toolset`) and a SessionStart hook that needs `bash`; no MCP server of its
  own. Not installed by #2243.
- **Start the server** per session: editor console `ModelContextProtocol.StartServer [port]` (stop:
  `ModelContextProtocol.StopServer`), or start the editor with `-ModelContextProtocolStartServer`
  (`-ModelContextProtocolPort=N` to change the port). Auto-start is per user only
  (`Saved/Config/WindowsEditor/EditorPerProjectUserSettings.ini`, `[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]`
  `bAutoStartServer=True`) and deliberately not in the shared `DefaultEditor.ini`; commandlets never auto-start it.
- **Verified 2026-11-20:** the editor logs `Created new HttpListener on 127.0.0.1:8000`; the listener binds loopback
  because `[HTTPServer.Listeners] DefaultBindAddress` defaults to `localhost` (leave it unset; `any` would expose it).
  `initialize` → protocol `2025-06-18`; `tools/list` returns the three meta-tools `list_toolsets`, `describe_toolset`
  and `call_tool` (tool search), and `list_toolsets` lists the toolsets (Automation tests, config settings, editor,
  logs, …). The [forum report](https://forums.unrealengine.com/t/5-8-experimental-modelcontextprotocol-mcp-server-instantly-drops-connections/2729488)
  of 5.8 dropping connections did not reproduce over plain HTTP requests.
- **From WSL:** this PC runs WSL2 in **NAT** networking (`wslinfo --networking-mode` = `nat`). A WSL process cannot
  reach Windows loopback (`curl http://127.0.0.1:8000/mcp` → connection refused; the host IP times out because the
  server is not bound there). Mirrored networking or a wider bind would change Windows/WSL settings or expose the
  port, so instead `tools/unreal-engine/mcp-bridge.py` is a stdio MCP server for Claude Code that forwards each
  JSON-RPC message with the Windows `curl.exe` (WSL interop) to `127.0.0.1:8000`; the server stays loopback-only.
  Verified from WSL: `initialize`, `tools/list` and `describe_toolset` through the bridge. Register it **locally**
  (machine config, never committed), from the ext4 checkout:

  ```text
  claude mcp add --scope local unreal-editor -- python3 /mnt/c/Users/Olof/Documents/lunden-unreal-engine/tools/unreal-engine/mcp-bridge.py
  ```

  Claude Code running on Windows can instead connect directly: `claude mcp add --transport http unreal-editor
  http://127.0.0.1:8000/mcp`. Check with `/mcp` and a read-only `list_toolsets`. Limits of the bridge: one request
  at a time, no server-initiated stream. Without a running editor every call returns a clear error.
- **Security boundary:** the server has **no authentication**; any process of the same Windows user (and, through
  the bridge, of the WSL user) can call it. `ProgrammaticToolset.execute_tool_script` runs arbitrary Python in the
  editor. Do not run the MCP server on a shared machine, never expose the port, commit before long MCP sessions and
  review the diff. Stop the server (or the editor) when done.

## Parallel work: levels and Blueprints

Binary Unreal assets (`.umap`, `.uasset`) cannot be merged. These rules let the porting issues (#2247; the
[issue table](unreal-inventory.md#porting-issues-release-1) names each one's write area) run at the same time.
They apply together with the [hidden-window rule](#no-windows-on-the-users-desktop-user-2026-11-21): every step
below runs headless.

**Ownership.**

- **One owner per binary asset, level and content folder at a time**, named in the owning issue's "Ägarskap"
  section. An issue writes only the `/Game/Lunden/<Area>/` folders, levels and builder scripts it names. It reads
  other areas' assets and references them by path or actor tag, never by editing them. Ownership passes only by
  explicit handover in both issues (for example from the pilot #2246 to the issue that takes over its assets).
- **One owner per zone level.** The world is a persistent map, `/Game/Lunden/Maps/L_Lunden`, with one sub-level per
  zone and area. The issue that owns the persistent map rebuilds it with its composition script from a text list of
  sub-levels. Other issues add their own line to that list and never open the persistent map. Each sub-level
  has exactly one owning issue. Generated zone levels (`/Game/Lunden/Generated/<zone>/Level_<zone>`) stay owned by
  the importer, and an area that needs to change imported actors makes a derived sub-level through its own builder
  under `Generated/<Area>/`, as the pilot's door builder does.
- **One file per actor (OFPA) is optional, not the default.** The importer writes plain levels, and plain
  sub-levels per zone are what the pilot verified. A hand-made sub-level that several issues will fill over time may
  turn on external actors (`__ExternalActors__/`, one `.uasset` per actor) so that owners of different actors do not
  collide. Its level file still has one owner. World Partition is not used, because a World Partition map cannot
  hold streamed sub-levels. Decide again in its own issue if the outdoor world outgrows sub-levels.
- **Seams instead of shared assets.** When another area must hook into an owned class (GameMode, PlayerController,
  character, HUD, avatar, door), the owner exposes an extension point that is read from text. Examples are a JSON
  list of component classes that its builder adds or Blueprint event dispatchers that others bind to at run time.
  The other issue changes only that text or binds from its own assets.

**Locking (Windows Git in the dedicated Unreal clone).**

1. Check `git lfs locks` and the owning issue before touching a binary. Someone else's lock means stop; never use
   `git lfs unlock --force` on another owner's lock without a handover recorded in both issues.
2. `git lfs lock <path>` for every `.umap`/`.uasset` you will write, including assets a builder regenerates. With
   `lockable`, an unlocked file is checked out read-only, so a builder that forgot the lock fails early.
3. Commit and push, then `git lfs unlock <path>`. Do not keep a lock across a pause or a handover. Release it, or
   hand it over explicitly.
4. Text files (`tools/unreal-engine/**`, `Config/*.ini`, `Lunden.uproject`, `shared/`, `cloudflare/`, docs) are not
   locked. Several issues may change them by ordinary rebase. Each issue lists the shared text files it touches and
   keeps its change additive.

**Blueprint/Python split in the content-only project (#2268).** The project has no C++ module and no plugin with
its own binaries, so the editor and the packaged game load only Epic-signed code.

- **Runtime logic is Blueprint**, using engine classes, components and Epic-shipped plugins that are enabled in
  `Lunden.uproject`. Keep each Blueprint small and owned by one area: components and function libraries rather than
  one large actor.
- **Editor Python is the source of every hand-maintained asset.** Each area has a builder,
  `tools/unreal-engine/python/build_<area>.py`, that creates or updates its Blueprints, graphs, input assets,
  materials and sub-levels headless (as `build_player.py` and `build_pilot_doors.py` do). The committed `.uasset`
  is the builder's output: review the script diff, regenerate with the lock, commit both. Agents never edit
  assets in the editor GUI.
- **Builder stamps do not depend on line endings (#2309).** `.gitattributes` keeps `tools/unreal-engine/**/*.py`
  and `*.json` LF in every checkout, so a Windows clone with `core.autocrlf=true` gets the same `--check` result as
  WSL instead of wanting to resave committed assets. An existing clone checked out before the rule needs its files
  re-checked out once (`git rm -r --cached -q tools/unreal-engine && git reset -q --hard`, on a clean tree). Builders
  whose stamp is local (`build_exterior/l1007/site/vegetation.py`) and the importer's `material-map.json` hash also
  normalise CRLF to LF before hashing. `build_lighting.py` also normalises its own and its shader/helper sources to LF before hashing (#2394);
  its spec hash remains stored in the committed `BP_LundenSky`. Binary package hashes remain byte-exact.
- **Rebuild a used asset in place, do not delete it (#3161).** Deleting an asset that other packages refer to makes
  the commandlet gather and load its referencers (the editor then switches to the slow legacy referencer search, and
  the logs show the zones' Datasmith meshes loading); `build_dishes.py`'s dirt material took over 25 minutes that way
  (#2876). `asset_reuse.py` keeps the asset and empties it: `fresh_material(path)` (no expressions, the usual settings
  back at the engine's defaults) and `fresh_instance(path, parent)` (no parameter overrides). Delete only what has to
  go: a renamed or removed asset, an asset of another class, a copy of another material that must start from that
  source's graph (`build_materials.py`, the TextRender copies), a mesh duplicated from a template, a generated level or
  controller the builder replaces. Measured on OLW-B-W11 (#3161, "Execution of commandlet took", same clone back to
  back): `build_interaction.py` 219 s → 158 s once `lift_control.py`'s two lift-button instances and two materials are
  rebuilt in place (deleting them loaded the zones' meshes; peak memory 5.5 → 4.6 GB), `build_clubhouse_use.py` 35 s →
  26 s, `build_picnic.py` 32 s → 29 s. Most of `build_interaction.py`'s remaining time still goes to deleting its
  generated levels and controllers before rebuilding them.
- **Python never ships.** The packaged game runs Blueprints and assets only. Editor Python covers import, builders
  and tests (`tools/unreal-engine/tests/test_<area>.py`, run through `PythonAutomationTest` in Play In Editor).
- **Shared values come from data.** Read measurements, IDs and rules from the #2245 export (`measurements.json`,
  actor tags) or from DataTables and DataAssets that a builder fills from it. Do not hand-copy web numbers into
  graphs.
- **A missing engine capability is a decision, not a workaround.** If a feature needs something no Epic-shipped
  plugin exposes to Blueprint, such as a general WebSocket client, stop and ask the user on the issue
  (`user-question`). Adding native code reopens #2268.
- `Content/Lunden/Generated/` is written only by scripts: the #2245 importer and the derived-level builders, each in
  its own `Generated/<folder>/`. Hand edits there are lost on the next run.
- Different tools folders can be worked on in parallel (`tools/unreal-engine/export*`, `tools/unreal-engine/package*`,
  `unreal/Launcher/`; #2242).

## World map L_Lunden (#2278)

`/Game/Lunden/Maps/L_Lunden` is the persistent world map. It holds only the sub-level list, the GameMode and the
PlayerStart at START; all geometry lives in sub-levels. #2278 owns the map, `compose_world.py`, `build_l1007.py` and
the format of `tools/unreal-engine/world-levels.json`. Other porting issues add their own line to that list and never
open the map (see [Parallel work](#parallel-work-levels-and-blueprints)).

**Sub-levels (2026-11-21):**

| Package | Owner | Built by | Contents |
|---|---|---|---|
| `/Game/Lunden/Generated/Interaction/Level_l1007_interaction` | #2278 line, #2285 package | `import_world.py --zones l1007`, then `build_interaction.py` | both storeys as exported (walls, floors, ceilings, stair, fittings, furniture), with #2285's usable doors, windows, switches and taps; replaced the importer's `Generated/l1007/Level_l1007` |
| `/Game/Lunden/Generated/L1007World/Level_l1007_collision` | #2278 | `build_l1007.py` | walkable collision: 54 wall/floor boxes, 15 complex-as-simple stair treads |
| `/Game/Lunden/Generated/l1007-uteplats/Level_l1007-uteplats` | #2289 (importer output) | `import_world.py --zones l1007-uteplats` | L1007's patio: paving, fences, screen walls, hedge, patio furniture and lamps ([Furnishing](#furnishing-and-pictures-2289)) |
| `/Game/Lunden/Generated/l1007-entre/Level_l1007-entre` | #2279 (importer output) | `import_world.py --zones l1007-entre` | street, pavement and terrain pieces in front of L1007 |
| `/Game/Lunden/Generated/Interaction/Level_hus-l_interaction` | #2279 line, #2314 package | `import_world.py --zones hus-l`, then `build_interaction.py` | Hus L: façades, loftgång, roofs, patios, portik, stairwell/lift core, L1004/L1201, with #2314's usable stairwell doors (portik, loftgång) and the portik's small room door; replaced the importer's `Generated/hus-l/Level_hus-l` |
| `/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction` | #2279 line, #2314 package | `import_world.py --zones kvarteret`, then `build_interaction.py` | Hus A/B/C with stairwells and entrance shells, the garage, with #2314's usable entrance doors and garage door; replaced the importer's `Generated/kvarteret/Level_kvarteret` |
| `/Game/Lunden/Generated/ExteriorWorld/Level_exterior_collision` | #2279 | `build_exterior.py` | walkable collision: Hus L's stairwell and the garage (complex-as-simple copies) |
| `/Game/Lunden/Generated/gard/Level_gard` | #2280 (importer output) | `import_world.py --zones gard` | the courtyard on the garage box: terrain, walks, pergolas, sandboxes, playground, boule court, benches, beds |
| `/Game/Lunden/Generated/omgivning/Level_omgivning` | #2280 (importer output) | `import_world.py --zones omgivning` | terrain, streets, pavements, parked cars, street furniture, the Höje å valley with paths, bridges and water surface |
| `/Game/Lunden/Generated/SiteWorld/Level_site_collision` | #2280 | `build_site.py` | walkable ground collision of `l1007-entre`, `gard` and `omgivning` (complex-as-simple full-mesh copies) |
| `/Game/Lunden/Generated/Lighting/Level_lighting` | #2283 | `build_lighting.py` | `BP_LundenSky` (sun, moon, sky, fog, clouds, weather) and 36 `BP_LundenLamp`s tagged `lamp:<id>` ([Lighting](#lighting-sky-and-weather-2283)) |
| `/Game/Lunden/Generated/VegetationWorld/Level_vegetation_foliage` | #2281 | `build_vegetation.py` | the site's trees, shrubs, courtyard plantings and vines, river bank growth and entrance boxwood as foliage instances with wind; a copy of L1007's patio hedge |
| `/Game/Lunden/Generated/Interaction/Level_lift_buttons` | #2285 | `build_interaction.py` | the four lifts' 49 car and call buttons as interactables (they call the lifts of #2329) |
| `/Game/Lunden/Avatar/Looks/Level_LundenMirror` | #2291 | `build_avatar_looks.py` | the hall mirror `BP_LundenMirror` at the glass of `HALL_WALL.tall`: the player's own figure in the current look; it also serves the flat's other mirrors (#2904) |

`Level_site_collision` also holds the web's outer wall (`src/config.js` WALK, #2927): four unseen boxes tagged `derived:walk-edge` that
only stop pawns. Outside them the drawn land (`edge-land`) has no ground collision, so the player would fall through the
world; the outdoor cats walk there on their baked heights. `tests/test_walk_edge.py` checks all four sides.

`world-levels.json` format (version 1): `map`, `gameMode` (class path; #2284's `BP_LundenGameMode` since 2026-11-21), `playerStart` (always `measurements.json#/spawn/start`) and `levels`, an ordered list of
`{package, owner, builder, streaming, what}`. `streaming` is `always` (`LevelStreamingAlwaysLoaded`) for now; add a
value to `compose_world.py` when a zone needs distance streaming. To add a zone: build its sub-level with your own
builder, add one line to `levels`, then ask the map owner (or run `compose_world.py` with the map's LFS lock). An issue
that must change imported actors (for example #2285's doors) builds a derived copy under its own `Generated/<Area>/`
and swaps the `package` of the line it replaces, recording the swap in both issues.

**Folder name.** The issue planned `Generated/L1007/`, but Windows paths and Unreal package paths are
case-insensitive: that folder is the importer's `Generated/l1007/`, which `import_world.py` deletes on disk at every
re-import. The derived level therefore lives in `Generated/L1007World/`. `Buildings/L1007/` (hand-made L1007 assets)
stays empty until something hand-made is needed.

**Build order** in the Windows clone (all headless; lock the map first):

```text
git lfs lock unreal/Lunden/Content/Lunden/Maps/L_Lunden.umap
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/import_world.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_l1007.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_exterior.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_site.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_lighting.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_interaction.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/compose_world.py [--check]
copy tools\unreal-engine\tests\test_l1007.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_l1007
```

`build_l1007.py` skips when the import fingerprint, the script and its output packages are unchanged
(`Generated/L1007World/build-stamp.json`); `--force` rebuilds. `compose_world.py` adds missing and removes unlisted
sub-levels, sets the GameMode and places one PlayerStart (`Lunden START`, tag `id:START`) at START with the capsule
centre half the web's standing headroom above the feet; it saves only when something differs, so a second run leaves
the `.umap` byte-identical. `--check` fails on any difference without saving. It refuses a missing sub-level (naming
its builder) and a PlayerStart in a sub-level.

**Collision.** The imported collision proxies and visible meshes have no simple collision shapes after a reload (the
pilot finding in [route.md](../verification/2246/route.md)), so the player would fall through. `build_l1007.py` places
an engine cube at each proxy's bounds and copies the 15 tread meshes with complex-as-simple collision. The imported
door leaves therefore do not block either: closed doors that block and open are #2285. The street from START to the
front door is the ground collision of `build_site.py` ([Ground](#ground-terrain-streets-courtyard-and-höje-å-2280)),
which replaced the provisional approach slab `build_l1007.py` placed until #2280.

**Lighting.** Since #2283 the sub-level `Generated/Lighting/Level_lighting` lights the map: the sky, the sun and moon
on the PC's clock, weather and the lamps ([Lighting, sky and weather](#lighting-sky-and-weather-2283)).
The apartment, exterior and seasonal capture scripts use this map’s sky and lamps. Each capture records its active
directional lights, sky light and their owners. The pilot map uses the named rig already saved by `capture_pilot.py`.
Run `tests/check_capture_light.py <scene.json>` with the headless editor to check both maps at day and evening presets.
The counts and component owners are saved in `Saved/capture-light-check.json` (#2306).

**Results (2026-11-21, UE 5.8.4, export of ff93015a):** `import_world.py --check` kept the fixture within 0.000 cm over
9 markers but failed on the l1007 content fingerprint, also without any #2278 asset: a fresh editor finds no simple box
on the imported collision cube (an importer problem from before #2278). `compose_world.py` created the map, then a second run logged `unchanged, nothing saved` with the
same SHA-256 and sub-level list, and `--check` passed. `test_l1007` passed in PIE: 16 measurements within 0.20 cm of
`measurements.json` (both floors by trace and visible mesh, outer walls of both storeys, stair foot, first and last
tread, landing; the stair opening has no floor over it), and the character walked START → front door → hall (stopped
22.1 cm from the partition) → hallway → 15 treads up to Övre plan (centre 94.65 → 419.58 cm) → down → out to the
approach. Evidence: [docs/verification/2278/](../verification/2278/README.md).

**Pilot map.** `Maps/Pilot_L1007` (#2246, closed) stays as a test map: the playable pilot package and its
route/door tests ([Local playable L1007 pilot](#local-playable-l1007-pilot-2246)) still build from it, and it shares no
sub-level with `L_Lunden` that either builder writes. It is not part of the world and gets no new features; remove it
when #2284/#2285 have moved its player and door tests to `L_Lunden`.

## Player (#2284)

`/Game/Lunden/Player/` holds the production first-person player; #2284 owns the folder, `build_player.py`,
`tests/test_player.py` and the format of `player-extensions.json`. It took over the #2246 pilot's assets with their
references fixed: `BP_LundenWalker` → `BP_LundenPlayer` (Character), `BP_LundenPilotMode` → `BP_LundenGameMode`,
`PilotDoors/BP_LundenDoorController` → `BP_LundenPlayerController` (it keeps the pilot door use, E / left mouse, until
#2285 replaces it through `player-extensions.json`), `IMC_LundenPilot` → `Input/IMC_LundenPlayer` and the nine
`IA_Lunden*` actions → `Input/`. `Blueprints/Pilot/` is empty; `Blueprints/PilotDoors/` keeps only `BP_LundenSwingDoor`
(the door area, #2285). `L_Lunden` and `Pilot_L1007` use `BP_LundenGameMode`.

```text
git lfs lock unreal/Lunden/Content/Lunden/Player/<every .uasset the run may write>
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_player.py [<measurements.json>] [--force | --check] [--extensions <file>]
```

**Values come from the export.** `measurements.json` `spawn.player` (`src/config.js` `PLAYER`) and `spawn.fall`
(`FALL`, `COMBAT.lives` and sample results of the web's own `src/falldamage.js`, added to `export-scene.js` by #2284).
The builder writes them into the character's movement settings and Blueprint variable defaults (`WalkSpeed`,
`RunSpeed`, `LookDegrees`, `MaxLives`, `Lives`, `FallHurt`, `FallFatal`, `FallMaxReport` in cm); the graphs read
the variables, never a literal web number. Capsule radius 22 cm, half height 92.5 cm (headroom 1.85 m / 2), step
45 cm, jump 370 cm/s (apex 69.8 cm with Unreal's default gravity of 980 cm/s², the web's 9.8 m/s²), walk 160, sprint
320, crouched 80 cm/s (`walk × crouchSpeed`). Eye heights: standing 162, crouched 95 cm above the floor; the eye
offsets subtract the 2.15 cm the walking capsule floats above the floor. *Assumption:* the crouched capsule keeps the
standing headroom over the eye (half height 59 cm); the web has no crouched body height. Since #2300 Shift is 480 cm/s
outdoors (`runOutdoor`), the surface under the feet is known and the player can sit and lie down
([Surface, outdoor sprint, rest and death](#surface-outdoor-sprint-rest-and-death-2300)).

**Mouse look (#2294).** `src/main.js` turns the view by `PLAYER.mouseSens` (0.0013 rad, 0.0745°) per pixel of mouse
movement, up looks up. The graph multiplies the raw MouseX / MouseY counts by `LookDegrees` (that value in degrees)
into `AddControllerYaw/PitchInput`. Two engine settings from the 5.8 template are switched off in
`Config/DefaultInput.ini`, and `build_player.py` refuses to build or pass `--check` when either is back:
`bEnableLegacyInputScales=False` (with it on, `BaseGame.ini` `InputPitchScale=-2.5` inverted the pitch and
`InputYawScale=2.5` multiplied the yaw) and `Sensitivity=1` on the MouseX / MouseY `AxisConfig` (the template's 0.07
reached the look actions too). The pilot therefore turned at 0.175 times the web's rate with the pitch inverted; now
one count is 0.0745° on both axes. The mouse speed and inverted-Y settings are #2286's ([Menu, settings and compass](#menu-settings-and-compass-2286)).

**Pitch limits (#2370).** Web mouse and touch look use `PLAYER.pitchLimit` in radians. The scene export carries it
as `spawn.player.pitchLimit`. From a fresh export, `build_player.py` converts it to degrees and sets
`ViewPitchMin/Max` on `BP_LundenCameraManager`. The production controller selects this camera class at spawn.
Unreal's normal rotation update clamps free look and a restored save to ±83.079° (±1.45 rad). Sitting and lying
temporarily apply their own exported ranges within those stops. Standing up restores the camera's original limits.
A format-1 export predating `pitchLimit` uses the historical 1.45 rad limit. An explicitly invalid value fails the build.
`python3 tools/unreal-engine/tests/player_pitch_legacy_test.py` exercises this compatibility path.
With the local web server running, `node tools/unreal-engine/tests/player-pitch.cjs <web-url> <measurements.json>`
checks pointer-locked mouse input against the export at both stops and when turning away from each one. The builder's `--check` verifies the controller binding
and both camera defaults. After rebuilding the Player assets, run `test_player` for both mouse stops, `test_save`
for an older out-of-range facing and `test_player_world` for the sofa, bed and standing view.

**Field of view (#2620).** The web's `PerspectiveCamera` has `PLAYER.fov` (72°) as its *vertical* angle and keeps it
when the window's shape changes (about 105° horizontal at 16:9). The export carries it as `spawn.player.fov`.
Unreal's FOV is always a horizontal angle at the camera's own aspect ratio, and the engine default
(`AspectRatio_MaintainXFOV`, 90° on `PlayerCameraManager`) made things look bigger and closer. Now
`Config/DefaultEngine.ini` sets `[/Script/Engine.LocalPlayer] AspectRatioAxisConstraint=AspectRatio_MaintainYFOV`,
under which the engine keeps the vertical angle `tan(v/2) = tan(FOV/2) / AspectRatio` for every viewport, and
`build_player.py` (`python/view_fov.py`) writes `DefaultAspectRatio` 16:9 and `DefaultFOV` = the horizontal angle of
72° vertical at 16:9 (104.5°) into `BP_LundenCameraManager`. 16:9, ultrawide and 4:3 all show the web's 72° vertical.
The builder's `--check` refuses camera defaults or a LocalPlayer constraint that differ. `GetFOVAngle()` is therefore
the horizontal angle for a 16:9 picture only. A `SceneCaptureComponent2D` takes the horizontal angle at its own
target's shape: the mirror converts with the viewport's width/height, and tests that capture the player's view use
`tools/unreal-engine/tests/player_view.py` (`capture_fov`). Test `CameraActor`s that set a horizontal
`field_of_view` call `player_view.keep_horizontal` (a per-camera MaintainXFOV override, their old behaviour).
`test_view_fov` (PIE, `-WithRhi`) deprojects/projects points at known angles on the real viewport. The web's turbo
widening (`TURBO.fov`) and the binoculars' zoom are not ported; neither version has a field-of-view setting.

**Fall damage** (`src/player.js` landing, `src/falldamage.js`, `src/combat.js` `fall`). A fall starts when the
character enters Falling (take-off of a jump, or the ledge it walked off) and its drop is that capsule height minus
the landing height. Unreal only falls in free drops, since stairs and steps up to 45 cm stay in Walking, so the web's
gap under the feet is never smaller than the drop. The rule is therefore: drop over `FallMaxReport` (100 m) costs
nothing (the web reports no damage), over `FallFatal` (6 m) costs `MaxLives`, over `FallHurt` (3 m) costs
ceil(`MaxLives` / 2), else nothing. Lives drop by the damage, and a death (damage ≥ lives) refills them and counts
`Deaths`; `LastFallDrop` and `LastFallDamage` hold the latest landing for #2293's shared life and the HUD. A death
then blacks out and wakes outdoors (#2300, below); suit protection stays with #2293/G08. Floor checks use a flat base
(`use_flat_base_for_floor_checks`): with the round capsule bottom the character sank up to 17 cm down a ledge before
falling, and the drop came out short.

**Extension point.** `tools/unreal-engine/player-extensions.json` (`formatVersion` 1) lists components as
`{target: character | controller, name, class, owner, what}`. `build_player.py` adds each missing row's component to
`BP_LundenPlayer` or `BP_LundenPlayerController`. It removes components it added earlier whose row is gone, recorded
in the asset metadata `Lunden.PlayerExtensions`, and leaves every other component alone. #2285, #2286, #2287, #2288
and #2292 add their rows here and never open the player Blueprints.

**Idempotency.** The builder stores a hash of its inputs (export values, extension rows, the script itself) as
`Lunden.SpecHash` on `BP_LundenPlayer`; a run with the same inputs logs `unchanged, nothing saved`. `--check` fails
when the assets are missing, the hash differs or a pilot asset is still in its old folder. A changed input rebuilds
the character's event graph from scratch and rewrites the defaults.

Results: [docs/verification/2284/](../verification/2284/README.md).

### Surface, outdoor sprint, rest and death (#2300)

#2300 adds what #2284 left out. It keeps #2284's ownership (`/Game/Lunden/Player/`, `build_player.py`, the new
`python/player_parts.py` it imports, `tests/test_player.py`) and adds `tests/test_player_world.py` and
`tools/unreal-engine/export-player.js`.

- **Number literals on promotable operators (#3208).** Once `Multiply_VectorFloat`'s A is linked (also
  `Divide_VectorFloat`, `Add_VectorFloat`, `Multiply_LinearColorFloat`), the promotable operator gives B the struct
  type; a number then set on B is accepted but stored as nothing, and the product is zero. A builder therefore feeds
  such a number as a typed pin, `g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=N)` (`drawing_hand.py` does it
  for every number through `typed_literals`). `tests/graph-literals.test.mjs` (`node --test`) fails on a bare number
  or constant on B. The fix is not in `player_parts.py` itself: about 30 builders and the hand hash that file into
  their build stamps, so changing it would make all of them stale. #3208 fixed the hand-wash towel margin, the indoor
  cat's drop spot 45 cm ahead of the feet, the New Year words' distance from the screen and the pony's remote pat point.
- **Data from the web's own code.** `export-player.js` runs on the export page after every GLB is written (so the GLBs
  stay byte-identical) and adds three `measurements.json` blocks. `spawn.surface` samples `src/stepsurface.js`
  `stepInfo` as a 0.5 m ground raster over `WALK` (grass, paving, gravel, road; one character per cell) and 0.25 m ×
  0.1 m boxes, merged and bucketed in 8 m cells, for everything that depends on the height: the stairwells, the
  garage, the visitable flats, L1007's rooms, the walkable roofs, the patio and the river park's deck. It also has the
  stair levels, named control points and random points with the web's answers. `spawn.rest` holds the rest spots of
  the exported furniture (`src/rest.js` `restTarget`): eye, aim point, yaw and start view, plus the `REST` limits.
  `spawn.respawn` holds the `RESPAWN` grid candidates that the web's own `safeRespawnPoint` accepts, the wake yaw and
  the `FALL` blackout timings.
- **`BPC_LundenStepSurface`** (character, row `StepSurface`). `StepInfo(Location)` returns `Surface` (grass, hard,
  gravel, wood), `Where` (ground, exposed, core, indoor), `Road`, `Stairs` (in a stairwell and not within `floorTol` of
  a landing) and `Outdoor` (ground or exposed). The first box in the point's bucket that holds it decides; otherwise
  the raster does. `FeetInfo()` does the same at the capsule bottom; #2287's footsteps read it. *Not covered:* the
  playroom (not exported) and the roofs of the surrounding OSM buildings (`src/buildingroofs.js`). Those buildings
  are not in the Unreal world, so nobody can stand on their roofs there.
- **Outdoor sprint.** Shift sets `Running`. Every frame `UpdateSprint` sets `MaxWalkSpeed` to `RunOutdoorSpeed`
  (`runOutdoor`, 480 cm/s) when `FeetInfo` says outdoors, else `RunSpeed` (320). That is `src/player.js` `runSpeed`:
  outdoors and not in the garage or a stairwell.
- **`BPC_LundenHand`** (character, row `Hand`, `build_hand.py`, #2613 and #2614). E, the left mouse button and
  the pad's X call `TryUse()` before other interactions, exactly once per press: the controller's `UseDoor` (E, and X
  through `BPC_LundenGamepad`'s timer) and `UseClick` (the left mouse when the flashlight does not take it) are the only
  callers (#2917). `UseDoor` asks the furniture editor, then the hand; when the hand did nothing it toggles the door the
  view hits, else it calls `BPC_LundenRest.Use()` (stand up while resting, else make a rumpled bed or sit or lie down),
  as `src/main.js`'s E: a focused thing first, then `standUp`. `UseClick` has no rest. The controller's `HandUses`
  counts the calls; `tests/test_use_once.py` checks one call per E, X and mouse press, the sofa with E and X, a full
  hand resting and the source's callers. A carry box in reach takes priority. A held thing can
  be put back at its authored anchor or on the nearest top or floor, on the 5 / 10 cm grid and 45° turn from
  `interaction.carry`. The active item follows the camera. The basketball and each piece of fruit can move into
  an inventory place. The TV remote occupies the hand until put down, following the web's `pocketable()` rule.
- **Putting down outdoors, the turn and the ghost (#2623, `hand_place.py`).** `interaction.carry.outdoor` carries the web's
  `GroundPlacement` limits: the least upward normal (`WALK.maxSlope`), `LIFE.place.supportTolerance` and `waterClearance`,
  the `WALK` box and the river every 1.5 m (`riverAt`, `waterYAt`: x, y, water z, half width).
  Outdoors (`BPC_LundenStepSurface` `FeetInfo`, on the ground) `OutdoorSpot()` takes `Look()`'s simple hit as the support
  (the ground's derived collision, patios, roofs: what a character stands on), refuses it when it is steeper, outside
  the box or higher than the movement's step above the feet (the web's `groundAt`), and when a complex trace from the eye
  meets anything visible more than the tolerance above it (a bench or fence in front). `IsWet` is the web's `dry` negated:
  within half the width of a river sample and not 3 cm above its water. The water surface has no collision, so the
  traces meet the river bed under it. The ghost collects the mesh components of the held actor and of the mesh actors
  Interchange attaches to it (the TV remote is such a root actor). The point snaps to the 10 cm grid and is traced down again (simple and complex).
  `PlaceSpot()` keeps FindSpot's top first, then the floor indoors or the outdoor spot outdoors. `UpdatePlacement()`
  runs every tick while something is held: R and the pad's RB (free in `build_gamepad.py`'s scheme) turn the thing one
  `turn` step while there is a spot, and the turn starts at 0 for each new thing. Unreal's yaw turns the other way round,
  so one R is −45°. `PoseGhost()` shows the held thing's mesh components in `M_LundenPlaceGhost` (unlit white, opacity
  0.35 as `ghostMat`) at the exact pose E puts it down with. A turned rug (`yaw`) is handled by `FindSpot`. *Not ported:* the
  ghost's edge outline (`ghostOutlineMat`), the ghost at a home or store slot (`homeMatrix`, `preview`), steeper walkable
  roofs (`walkRoof`), rugs moved at runtime (rearranging, #2339) and
  the touch ⟳ button (no touch in Unreal). The web's prompt names no turn key, so no pad prompt is needed. `test_place`
  carries the remote to the patio, the grass, the courtyard gravel and START, turns it with R and RB and puts it down
  exactly at the ghost, and checks `IsWet` and that no place is offered towards the river.
- **The arm and hand round the held thing (#2619, `hand_arm.py`).** The export poses the web's own `Hand` (`src/hand.js`)
  for every carry item's held pose (`export-hand.js`): the grip point (`grip`, else the right edge of the box), the open
  palm for `handPose: 'palm'` (the basketball) and the curl (`handCurl`, `HAND.boxCurl`, `HAND.palmCurl`). It writes the
  meshes once (`interaction.carry.hand`: the hand relaxed and closed, the cuff and the sleeve) and per item `hand` (curl and
  the poses of hand, cuff and sleeve in the camera's frame). The coffee jug, scoop and cups carry the same `held.hand`.
  `build_hand.py` builds one hand mesh per curl in `Player/Hand/` (the web's morph mix), with the triangles in three's
  corner order (#2823: two swapped corners showed the hand's inside until then). `MakeHand()` adds the hand, cuff and
  sleeve components to the player, attached to the camera manager like the held thing, without collision or shadows.
- **The hand's motions and the avatar's look on it (#2823, `hand_motion.py`, `hand_look.py`).** `hand-contract.mjs`
  (`--check`) reads `src/hand.js` and `src/config.js` and writes `hand-contract.json`: the motion constants, the skin,
  sleeve and metal colours, each ring's transform per pose and look fixtures. The extra meshes (the spread hand, the bare
  arm, water drops, rings, bracelets and watches) are generated into `Saved/hand-meshes.json` and checked by hash.
  `PoseHand(Delta)` runs every tick and shows the first that applies (`ActiveHandMode`): 1 both hands on the bicycle's
  grips (`SetBike` from `build_yard_bicycle.py`; scooters stay without hands, as the web), 2 both arms round the carried
  indoor cat, 3 the held thing at its exported pose, 4 the palm stroking the petted cat, 5 both hands rubbing under the
  tap or on the towel (`BPC_LundenHandWash` keeps the job and the wetness, `SetWet` the darker, glossier skin and the
  drops), 6 the reach: E with a free hand on a tap, door, cabinet, switch or appliance sends the hand out and back in
  `HAND.reachTime` (`StartReach`). `SyncLook` reads the saved look code: skin tone, top colour, short or long sleeves,
  ring, metal, bracelet and watch. *Not ported:* the Spider-Man suit's hands and arms (#3233). `test_hand_motions`
  (`-WithRhi`) presses E through every motion and takes the pictures that
  `docs/verification/2823/web-shots.cjs` repeats on the web; `test_hand`, `test_handwash` and `test_storage` check the held
  and washing poses.
- **`WBP_LundenInventory`** (`hand_inventory.py`, #2614). The HUD shows all five places when an item is carried.
  F1, F2, F3, F4 and F6 select a place, and the wheel cycles through occupied places. The project input
  config removes Unreal's F1–F4 debug view modes so selection also leaves the editor's play view lit.
  Only the active place is in the view. Taking another thing puts the previous item away when a free place is available. The slot order and
  active place are saved per profile. `test_inventory` uses E, the selection keys and wheel, and restarts the world.
- **Kitchen storage (#2615, #2814).** The export builds the web's `Life`, `buildStores` and `restock`
  (`export-stored-life.js`) and exports what the pantry (bread and bun bags), the plates' wall cabinet (three plates), the
  glass cabinet (three drinking glasses), the utensil drawer (two knives and the cheese slicer), the fridge (cheese,
  cucumber, eggs, sausages, the butter in a door bin), the freezer (peas) and its drawers (ice cream, two pizza boxes)
  hold at the start of a visit as carry items `furn_life_<store>_<slot>` at their slots. The pantry packets and jars,
  the bowls above the plates and the fixed glasses (#2809) come from the web cabinet contents in `src/kitchenstuff.js`.
  The exporter includes these meshes at their cabinet poses so opening a front reveals them. It also exports fixed
  contents behind L1007's other kitchen, bathroom and laundry cabinet fronts and inside its furniture (#3103).
  Contents attached to moving drawer pivots are outside this export. Each carry item has a
  `store` with the front's `interaction.storage` id, its home slot, size class and life type. `interaction.carry.stores` lists every slot of
  those eleven stores with its pose at the exported front state, its size class, the one type it takes (plates, glasses)
  and whether it rides with its front (the utensil drawer, the cold drawers, the fridge door's bins). The fridge's and
  the freezer's doors and their cold drawers are storage rows of their own (`coldTargets` in
  `export-interaction-motion.js`): the door's use box is its steel slab, a drawer's its front wall and grip, so the things
  behind them stay reachable. `hand_stores.py` gives `BPC_LundenHand` the slots: with a stored thing in the hand, E puts it
  into the free slot nearest the view that fits it (`AimSlot`: free, size, type; `items.js check`), in any of the stores,
  before `TryTake`, so a plate is not swapped for the one under it in the stack. An open front's slot counts within the
  thing's grab radius plus `STORE_RADIUS` of the view ray (*guess*, the web's store box takes the whole store); a shut
  front's slot only while the view is on that front: E then opens it and the thing stays in the hand, as the web's store
  target only exists while open. A thing in a riding slot is attached to its front and moves with it. `RestoreHome`
  caches each slot in its front's frame (`CacheStores`) and, after the saved poses, settles every stored thing on the slot
  it lies on (`SettleAll`). A thing put into another slot is saved at that slot's level-start pose (`RememberSlot`), so it
  is in the shut drawer after a restart; one put into its own slot drops its saved pose as before. `test_storage` covers
  the pantry, plates and glasses (#2615), then opens the fridge with E and moves the cheese to another free slot, puts the
  cucumber into the crisper drawer and shuts it with E (the cucumber rides in), takes the peas out of the freezer, at the
  shut freezer E opens it with the peas still in the hand, then puts them into another slot, opens the utensil drawer
  (the butter knife rides out) and puts the kitchen knife into the pantry, then restarts twice. #2849: the fridge's and
  the freezer's door rows name their drawers (`blockedBy`) and the web's `blockedText`; `build_interaction.py` gives the
  door interactable `Blockers` and `BlockedText`, its `Blocked()` (open with a blocker open, `Fridge.blocked`) makes
  `Apply` refuse to shut, and the HUD's use prompt shows "Skjut in lådorna först" (otherwise none, #3154) while such a
  door is aimed at. `test_storage` presses E on both doors with a drawer out and again with it in. Unlike the web, a
  drawer still sliding in no longer blocks (its `TargetOpen` is already false). *Not yet:* a drawer opens only with its
  door open because the shut door's use box stops the trace (the web refuses the drawer outright), the fridge's own sounds,
  light and door alarm, and the cutting board's place. The dishwasher's racks and the `cleanOnly` rule are covered below
  (#2892, #2910).
  Build order begins with `build_save.py` and `build_hand.py`. The normal build then runs `build_gamepad.py`,
  `build_player.py`, `build_interaction.py` and `build_ui.py`.
- **`BPC_LundenSharedThings`** (character, row `SharedThings`, `build_shared_things.py`, #2616). The hand's loose
  things follow the room as on the web (`src/thingshare.js`, `src/thingsync.js`, room `cloudflare/things.js`): the TV
  remote is `e0`, the basketball `o0`, the hall flashlight `f0` and fruit slot N `qN` (`shared_thing_ids.py`, from
  `main.js`'s `thingShare.register`). The launcher's `SharedRoom` keeps the room's state of every thing heard of since the
  welcome and writes it to the Shared table as `things <welcomes>` and `th <id> <rev> <mode> <mine> <refused> [x y z
  pitch yaw roll]` rows (Unreal cm and degrees). The game sends `shared\tth\t<id>\ttake|home` and `...\tput\t<x y z pitch
  yaw roll>`, which the launcher turns into the web's `{t:'th', i, k, n, p, q}` (`ThingSpace.cs`: metres, and the web
  quaternion `(x, y, z, w)` is Unreal's `(-x, -z, -y, w)`, the export's axis swap; fixture `wire/things.json`). The room
  stays the only authority: a thing another player holds is hidden at its home with its grab box off, one they put
  down is moved there, a refused take leaves the hand, and a new welcome sends home what the room has at home. Before
  the welcome and offline the profile's save decides. Older games ignore the new rows; with an older launcher no `things` row comes, so the game keeps its save's state. Not shared yet (each a follow-up):
  fruit bites, the coffee tools and cups, the watering can (a life item on the web) and the other player's figure
  holding the thing. `xUnit SharedThingsTests` drives the launcher through a local Worker; `test_shared_things` drives
  the component in PIE with injected rows and E presses. Build after `build_hand.py` and `build_network_shared.py`,
  then `build_player.py`.
- **`BPC_LundenWatering`** (character, row `Watering`, `build_watering.py`, #2342, #2650). The can fills under a running
  basin tap and E on a plant pours one dose (`src/watering.js`). The plants are `measurements.json`
  `interaction.watering.plants` (`export-watering.js`), with the web's ids: the living-room palm and zamioculcas
  (`furniture:<id>`), and the pot plants that furniture carries (`thing:<name>:<place>`: the secretary's yucca, the
  string shelf's pot and the two dressers' pots), and since #2893 the window boards' pots (`sill:<sill>:<k>`). The web
  merges those into a few meshes (`src/sillplants.js`); the export gives each pot a node of its own (`furn_sillpot_<sill>_<k>`,
  `export-watering.js` `exportSillPots`) with its leaves and flowers twice, dry and wet as `src/watering.js` `tintPot`
  shapes them (dry: lower by `WATERING.dryLift`, darker by `dryLeaf`). The plant's `leaves` rows name them and the
  component shows the variant that matches the plant (`SetActorHiddenInGame`). The watered list is saved per profile (`KitchenValues`
  `l1007.watering.plant.<id>`) and shared as the web's `LifeParts` `watering` part (`src/lifeshare.js`). The launcher's
  `SharedRoom` writes the room's word as `wat <welcomes> <rev> <has> [id …]` and sends the game's
  `shared\tlx\twatering\t<ids>` as `{t:'lx', k:'watering', d}`. `d` is ASCII-only JSON: non-ASCII ids are `\u` escapes,
  following the room's rule. The web does not send such a list yet (#2887). As on the web, a new welcome's word replaces
  ours and is saved. A room without a word is told ours, and each later change of ours is told at most every
  `LIFE_SYNC.partEvery`. Ids with no Windows planting are kept and told back unchanged, so a Windows player never dries
  another game's plants. Offline the profile decides. Since #2894 the pour is visible as `waterPlant`'s `animate`: for `pourSeconds` the held
  can rolls `WATERING.tilt x sin(pi k)` about the view's axis (`StartPour`, `PourTick` every 1/60 s, `EndPour` from
  `Finish`), a stream of `streamRadius` in the web's colour and opacity (`M_LundenWateringStream`, unlit and translucent
  as the web's `MeshBasicMaterial`, on the engine cylinder) runs from the spout (`src/wateringmodels.js` `spoutEnd`) to
  the plant's first soil centre while 0 < k < 1, and `sfx.pour` plays at the can (the coffee's baked
  `SW_LundenCoffeePour`, the same function and 1.2 s; build after `build_coffee.py`). `build_watering.py` reads the tilt,
  radius, can size and the stream's look from `src/config.js` and `src/watering.js`. The can's stand (the web's
  `wateringCanRack`, an invisible place) is the can's exported home on the kitchen counter, where the hand's normal E
  puts it back (`AimsHome`). *Not ported (follow-ups):* lifting the window pots (#185) and the rack's own prompt name
  ("kannans plats").
  Checks: `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~Water` runs the wire unit test and a local
  Worker (`cloudflare/dev.mjs`) with a web player from `tests/watering-web-client.mjs`, using the web's own `LifeParts`.
  It covers late connection and reconnection. `tests/test_watering.py` (PIE) covers the normal E watering, the
  injected rows and a restart, (#2893) normal E on a window pot and (#2894) the tilt, the stream, the pour sound
  and putting the can back on its stand; its E presses and pours wait on state, not on fixed delays. [Verification](../verification/2650/README.md),
  [window pots](../verification/2893/README.md), [pour and stand](../verification/2894/README.md).
- **`BPC_LundenHandWash`** (character, row `HandWash`, `build_handwash.py`, #2342, #2653). Washing and drying the hands as
  `src/handwash.js` (#437). With a free hand at a running basin tap (the export's taps without the showers), E washes: both
  hands rub in the stream for `HANDWASH.wash` s (two of the hand's own meshes, the curl nearest `Hand.rub`'s 0.3, posed as
  `Hand.rub` in the camera's frame: out from below, kept low in the view, circling). The web offers this as the marked first
  row of the tap's choice menu, so E is that row; the game has no choice menu. At a shut tap E turns it on; during a job or within 5 s
  of a wash E turns it off (`tapRows`; the component runs these rows itself; since #2917 one E reaches `TryUse` once, so the first E at a shut
  tap only turns it on and the next washes, as `test_hob` checks). With
  a thing in the hand the hand's other uses and the ordinary toggle decide. Washed hands stay wet for `HANDWASH.wetFor` s and dry
  by themselves; `M_LundenHandWet` darkens the skin to x 0.88 and lowers its roughness to 0.24 by `min(1, wet / fade)`, on
  the rubbing hands and on the hand that holds things (`src/hand.js setWet`). E on a bathroom towel (any mesh of a
  `towelhooks` piece; they have no collision, so the view ray is tested against their bounds plus 4 cm before the first
  blocking hit, as the watering can aims at plants) or on the kitchen towel on the oven door (#2908: `export-scene.js` hangs the
  web's own `kitchenTowel` on the door before the export, so it is part of the door's node and opens with it;
  `interaction.handWash.kitchenTowel` lists its mesh nodes) with wet free hands dries them for `HANDWASH.dry` s and swings
  the towel's group as `HandWash.addTowel` does (`Swing`: sin(9 t) x `HANDWASH.swing`, fading over dry + 0.8 s, about the
  axis out of its wall or door); dry hands at a towel do nothing. #2908: the wash plays `sfx.handwash` and the drying
  `sfx.towelRub`, baked by `handwash_audio.py` (one seeded draw, Effects class, storage attenuation; it refuses to build
  when the web bodies change). The two rubbing arms with sleeves and the water drops are #2823's `PoseHand`. A finished wash
  counts `handwash` and a drying `handdry` in `BPC_LundenStats` (no row in Statistik yet). Not saved and not shared, as on the
  web. `handwash_hand.py` gives the component its turn in `BPC_LundenHand.TryUse` while the hand is free; `build_handwash.py`
  refuses to build when `HANDWASH`, `src/hand.js` SKIN, the swing or the just-washed rule changed. *Not ported:* the choice
  menu and the Statistik row. Checks: `tests/test_handwash.py` (PIE, normal E presses; #2908 adds the sounds, the swing
  and the kitchen towel; #3211: a one-tick console E that the controller's `HandUses` did not count is pressed again,
  at most three times, because at a low frame rate such a press was sometimes lost) and the verification of [#2653](../verification/2653/README.md) and
  [#2908](../verification/2908/README.md). Build after `build_hand.py` and `build_stats.py`, then `build_hand.py`
  again (it picks up the hook) and `build_player.py`.
- **`BPC_LundenBedCare`** (character, row `BedCare`, `build_bedcare.py`, #2342, #2652). The web's bed care
  (`src/bedcare.js`): `export-bedcare.js` runs the web's own `BedCare` on the export's world and writes
  `interaction.bedCare`: the six care units (the double bed, the daybed and the four bunk berths) with the web's ids
  (`<movable id>:bed:<k>`), their names and berth, and per unit the exported duvet nodes, each rumpled by the web's own
  `preview(1)` in Unreal world centimetres (corners welded, `BED_CARE.seconds`). The export refuses a duvet node that
  holds more than its duvet or is shared by two units. The builder makes one `SM_LundenBedRumpled_<n>` per node (pivot
  at the world origin) and maps every lie spot of `spawn.rest` to its unit (a bunk's berth by the spot's index, as
  `rest.onBegin`). At BeginPlay `Restore()` waits for the nodes' actors and the profile, adds a hidden overlay
  StaticMeshComponent (world identity, no collision) to each node's actor and reads the profile's rumpled units
  (`KitchenValues` `l1007.bed.rumpled.<unit id>`, as the web keeps `x.beds` in the home record). `Apply()` hides a
  rumpled unit's nodes and shows their overlays with the node's material of the moment. `Watch()` (0.1 s) rumples the
  unit whose lie spot a rest begins on. `BPC_LundenRest.Use()` asks `TryMake(Index)` with the picked spot before lying
  down: on a rumpled unit with an empty hand E starts the web's makeBed (1.4 s, further presses ignored), and
  `Finish()` makes the unit, saves it, tells the room and calls `BPC_LundenTasks.CompleteGoal('makeBed', 'bed')` (the
  web's `bedMade`). A made bed, or a full hand, lies down as before. The rumpled list is shared as the web's
  `LifeParts` `beds` part: the launcher's `SharedRoom` writes `bed <welcomes> <rev> <has> [id …]` beside `wat` and sends
  `shared\tlx\tbeds\t<ids>` as `{t:'lx', k:'beds', d}`, with the same rules as watering (the room's word replaces
  ours at a welcome and is saved, ids without a Windows unit are kept). *Not ported (deviations):* the timed preview
  (the duvet changes at the end of the 1.4 s, not gradually), the action's touch menu and its "Lägg ifrån dig det du
  håller" / "Res dig först" texts (a full hand or a rest simply lies down or stands up), and the bunks' and daybed's linen choices on the overlay (it copies whatever material the node has). Build
  after `build_tasks.py`, `build_hand.py`, `build_network_shared.py` and `build_save.py`, then `build_player.py` (the
  `BedCare` row and the `TryMake` call in `BPC_LundenRest`). Checks: `build_bedcare.py --check`, `tests/test_bedcare.py`
  (PIE: real E rest and making, overlays, the task goal, a restart, injected `bed` rows) and `dotnet test
  unreal/Launcher.Tests --filter FullyQualifiedName~Bed` (wire unit test; a private local Worker with a web player from
  `tests/watering-web-client.mjs ... beds`). [Verification](../verification/2652/README.md).
- **`BPC_LundenRest`** (character, row `Rest`). E and the pad's X reach `Use()` through the controller's `UseDoor`,
  after the hand and the door (#2917); the component does not read E itself. When the player is not resting, `PickSpot()` takes the
  spot whose aim point lies nearest the view ray: within `Reach` (`HOLD.reach`, 220 cm), within `PickRadius` of the ray
  and not behind the first thing a visibility trace hits. `BeginRest` then stops walking and collision and glides the
  eye to the spot over `REST.move` with smoothstep, turning to the spot's start view (`Rest.begin`). After that it
  clamps the camera manager's view to the spot's yaw ± the kind's yaw and its pitch range (`Rest.clampLook`). E,
  Space or Ctrl get up facing the current view, with level pitch after lying down. Space and Ctrl are read with
  `WasInputKeyJustPressed`; E while resting first lets the hand use a thing in reach, then stands up. After a player rebuild, run
  `build_rest_exit.py` from the same export or use the standard `sync-import.ps1`. Its independent `--check`
  verifies the saved rest component. The L1007 sofa prefers a clear position toward the seated view. A safe bed entry
  stays the first choice, and a blocked entry can fall back to a checked nearby point. The original safe entry still
  works on other seats. The live standing capsule must reach walkable ground before enabling movement.
  `test_rest_pieces` (#2363) sits in the L1007 armchair and lies on the upstairs daybed from the entries the web
  check `tools/restpieces2363browser.cjs` found, and checks that E gets up at that entry with no landing reaction.
  *Not ported yet:* the rest prompts (#2829) and the rustle on sitting, lying and getting up (#2830).
  *Assumptions:* `PickRadius` 40 cm stands in for the web's ray hit on the piece. Moving seats and the outdoor gym are not
  included; the car's front seats are added at play by `BP_LundenCar` (#3039). Of the web's rest targets, 34 spots (7 for lying) on 20 exported pieces are in `spawn.rest`; four targets (two café chairs
  and two cushion-box entries) have no exported node and are skipped (`spawn.rest.skipped`).
  The clubhouse's twelve chairs (8 BIO, 4 computer; #2676) are not in `spawn.rest`: `BP_LundenClubhouseUse`
  (`build_clubhouse_use.py`) appends them to these arrays at play, item `clubhouse:<web name>`, so the player Blueprint
  is not rebuilt; the network anchors are appended only while `RootBases` lines up with the spots.
- **Death.** A landing that kills (#2284's rule) calls `Die()`, which is also #2293's hook for other deaths. `Die()`
  stands the player up, turns off pawn input and starts `BlackoutT`. `UpdateBlackout` paints `src/fall.js` `paint`
  with `SetManualCameraFade`: red to alpha 0.55 over `red`, red fading to black over `black`, black for `hold`. Then
  `Revive()` teleports the player to the first web wake point that fits, starting from a random one (the web picks a
  random point in a random region and checks it). The player faces the wake yaw with a level view, input comes back
  and the black fades out over `back`. *Not ported:* the cover text. The landing sounds, the jolt and the red flash
  of a non-fatal hurt are #2719's ([Landing feedback](#landing-feedback-2719)).

```text
run-python.ps1 tools/unreal-engine/python/build_player.py      (also builds both components; lock their .uasset files)
copy tools\unreal-engine\tests\test_player_world.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -Filter Editor.Python.Lunden.test_player_world   (PIE on the composed L_Lunden)
```

How close the sampled data is to the web: the export compares the Unreal lookup with `stepInfo` itself at 20,000 points
where the web's player would stand (`spawn.surface.check.standing`: surface 98.0 %, where 98.1 %, stairs 99.96 %,
outdoor 98.5 %) and 20,000 open-ground points (surface 99.5 %). The misses lie within a cell of an edge (0.25 m in plan,
0.1 m in height) or on a boundary the web draws exactly at a floor height (Hus A/B/C's lowest stop and the garage
floor, both at −3 m).

Results: [docs/verification/2300/](../verification/2300/README.md).

### Landing feedback (#2719)

`BPC_LundenLanding` (character, row `Landing`, `python/build_landing.py`, sounds `python/landing_audio.py`) is what a
landing looks and sounds like on the web (`src/fall.js` `land`, `hurt`, `update`, `src/player.js` `settleEye`). Its
numbers come from `tools/unreal-engine/landing-params.json`, which `export-landing.mjs` reads from the web's own modules
(`FALL`, `AVATAR_JUMP.cameraDip`, the eye's ease and the cover's literals, hashes of `sfx.landing` and `sfx.ouch`, and
the answers of the web's `Fall` for 16 drops). Every frame the component looks at the pawn:

- **A landing** (Falling to walking) has #2284's drop (`FallFromZ` minus the capsule height now). Unreal falls only
  in free drops, so the web's gap rule never stops a landing that the web would count. Up to `FALL.soft` (1 m) the eye
  dips `min(9 cm, 0.1 × drop)` from 35 cm; an ordinary jump on flat ground counts from its take-off and gives nothing.
  Over 1 m up to `FALL.hurt` (3 m) the thud `sfx.landing(k)` plays with k = `min(1, (drop − 1) / 2) × 0.5` (the
  nearest of the baked k = 0, 0.1 … 0.5) and the eye dips 30 cm.
- **A hurt** (over 3 m) waits up to `FALL.ackMs` for #2284's or #2293's answer: Lives down, or Deaths up (a death
  refills Lives). Offline that is the same frame, online when the room confirms. Then `sfx.landing(1)` and `sfx.ouch()`
  play, the eye jolts 90 cm down over `red / 2`, and a survived hurt paints the red cover with
  `SetManualCameraFade`: alpha 0 to 0.55 over `red`, back to 0 over `back`, colour sRGB 150/255 red. A death leaves the
  fade to #2300's blackout. While a hurt is pending, no other landing counts (as on the web).
- **The eye.** The dip is an offset on the pawn's `BaseEyeHeight` that eases back at 14 per second (`settleEye`).
  The component only takes back the offset it added. When something else writes `BaseEyeHeight` (crouch, swimming,
  rest), it forgets the offset it had applied.
- **Sounds.** The waves `/Game/Lunden/Audio/Landing/SW_LundenLanding000` … `050`, `100` and `SW_LundenOuch` are
  baked by `landing_audio.py` from a transcription of the web functions. They are 2D in the Effects class, stored at
  half level (`sfx.landing(1)` peaks just over 1) and played at `masterGain` × 2. `build_landing.py` refuses to build
  when the web bodies' hashes in `landing-params.json` differ from the transcribed ones.

```text
THREE_DIR=<node_modules/three> node tools/unreal-engine/export-landing.mjs [--check]
git lfs lock unreal/Lunden/Content/Lunden/Player/BP_Lunden{Player,PlayerController,GameMode,CameraManager}.uasset
run-python.ps1 tools/unreal-engine/python/build_landing.py [--check | --force]     (before build_player.py)
run-python.ps1 tools/unreal-engine/python/build_player.py
copy tools\unreal-engine\tests\test_landing.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
UnrealEditor-Cmd … Automation RunTests Editor.Python.Lunden.test_landing … -RenderOffScreen -dpcvars=au.LinearGainScalarForFinalOutut=0 (see the test's docstring)
tools/browsertest.sh node tools/unreal-engine/tests/landing-audio-browser.cjs <base URL> <dir>; python3 tools/unreal-engine/tests/landing-audio-compare.py <dir>
```

`test_landing` (PIE on `L_Lunden`, silent live mixer) makes an ordinary jump at START, then drops from 0.5, 0.9, 1.5,
2.5, 4.5 and 6.5 m. It compares the drop, the lowest eye in the real view, the sounds and the cover with the web's
answers for the same drops. It also records the 2.5 m landing and the 4.5 m hurt from the main submix, and checks that
W and Space still work. `landing-audio-compare.py` compares the baked waves with the web's own functions rendered
offline. *Not covered:* the online confirmation path in PIE (it uses #2293's verified life sync), the jetpack's
soft landing, the suit and swimming (not ported).

Results: [docs/verification/2719/](../verification/2719/README.md).

### Shared drawings (#2340, #2637, #2638, #2854)

`BPC_LundenDrawings` (controller, row `Drawings`, `python/build_drawings.py`) shows the shared wall drawings from the
launcher's drawing bridge (`unreal/Launcher/DrawingBridge.cs`, a private folder of numbered request and response
string tables; the launcher talks to the web's Worker `/drawings` and `/paper`). Since #2637 the player can also tape
drawings up (`python/drawing_hand.py`). The component polls E and the pad's X itself and calls `TryUse()`:

- hand empty (`BPC_LundenHand.Held < 0`), aiming at the Sovrum 3 desk: the drawing mode (#2854, below). Its
  "Ta teckningen" (T) puts the drawn sheet into the view and leaves a fresh sheet on the desk;
- holding a sheet, aiming at a valid wall: it is up at once (local first, `LocalUpdated` keeps an older snapshot from
  moving it back) and the bridge sends `PUT /drawings/<id>`. A new sheet goes with its PNG (`drawing-input-<n>.png`,
  the web's 300 KiB limit is checked by the launcher), a moved one without an image;
- hand empty, aiming at a taped drawing: it comes down into the view and keeps its id;
- holding a sheet, aiming at the desk: it lies on the desk again and is saved as the shared paper
  (`HeldDrawing.putBack`). A drawing taken down is first thrown away for everyone (`DELETE /drawings/<id>`), or, when
  the desk already holds a drawing, goes back up where it was (`Rehang`, nothing sent).

The spot check follows `Posters.spot()` and `flat()`: an upright surface (|normal z| ≤ 0.08) within `HOLD.reach`,
not a door, window sash or switch interactable, whose nine probes over the sheet all meet the same component 3 cm in
(±0.6 cm). The fridge's and the freezer's doors are the exception (#2638): their door pivots (`BP_LundenSwingDoor`
tagged `interact:` + the `fridge`/`freezer` store's `front`, `interaction.carry.stores`, read by `build_drawings.py`
from `measurements.json`) count as surfaces, as in `src/posters.js`. The look can meet another shape in the shut
door's plane first (the kitchen's collision), so a hit within 1.5 cm of a door's use box (`storage-use:` + the same id,
its steel slab) also counts as that door (`OnDoorFront`), as the web's `spot()` asks the doors first. A drawing taped there is attached to the pivot and
sent with `surface` `fridge`/`freezer` and its `pos` and `normal` in the door's frame. The launcher's
`DrawingPose.ToWire` gives door posters in that frame too (the web's door group is the exported node the pivot stands
on, so the export's axis swap is the whole conversion) and adds the surface and `time` to each row (15 fields);
`ApplyRow` turns a door row into world space through the pivot's current transform and attaches it, so it swings
with the door, and detaches a drawing moved back to a wall. A row for a door that is not in the map is not shown, as on
the web. A taped drawing is the web's poster canvas (`paintPoster`): `M_LundenDrawing` draws the paper, its thin edge
and the four strips of tape from the web's seeded generator (Park-Miller seeded by `time`, so the strips match the
web's) on a plane `TW × TH` = 652 × 476 px at `PPM` = 600 / `DRAWING.w`, blending in sRGB as the canvas does; the
strips' overhang (alpha 0.62) is dithered (masked material). In the hand and on the desk only the sheet shows
(`SetTaped`). #2855 ported the rest of `Posters.spot`: the export's `interaction.drawings` carries each level's wall
outlines, `DRAWING.wallGap`, `maxPosted` and the top bunk base's own material key (`_posterceiling`: it looks like white
wood). A wall spot must lie within `wallGap` of an outline of its level facing that way (`OnWall`; a flat cupboard side
is no wall), the top bunk's underside takes a drawing with its top towards the viewer (`up` in the record), the
thirty-first is refused with the web's text and a drawing carries its level. The launcher's `DrawingBridge` keeps a
change the Worker cannot take now (no network, 429, 5xx) and sends it again (2 s, doubling to 60 s, while the launcher
runs), later changes waiting behind it, reads answered meanwhile (src/cloud.js local first). Not ported yet: keeping
clear of the changelog note on the freezer door (`overNote`). A move sends a new `time`, so web clients redraw
its tape. The desk, sheet and held-pose numbers are copied from `src/config.js` `DRAWING` into `drawing_hand.py`.
Two graph pitfalls found here: a number literal set on a promotable operator's pin (vector × float, double + double)
is dropped, so `drawing_hand.typed_literals` feeds constants through `Conv_StringToDouble`/`Conv_StringToInt` (#3208
found the same for vector × float in other builders, see above); and a
pure node is evaluated again at every use, so a value that a later step changes (`HeldImage`, a `Map_Find` before
`Map_Remove`) is kept in a variable first.

The desk's drawing mode (#2854, `src/drawing.js`, main.js `beginDraw`) lives in the same component. `BeginDraw` blends
the view in 0.5 s (cubic, the web's smoothstep) to a `CameraActor` `DRAWING.eye` (30 cm) over the sheet looking
straight down with north up, at the player's own field of view; look and move input are ignored and the mouse is free.
`WBP_LundenDrawPanel` (`python/drawing_panel.py`, index.html `#draw-panel`) shows the nine crayons and "Sudda allt",
"Ta teckningen (T)" and "Klar (E)". The mode runs with UI-only input like the game's other panels, so no other component
sees its keys (with game input, E would also have seated the player on the desk chair). The press that opens the mode
does not seat the player either (#3135): `BPC_LundenRest.Use` (`rest_use.py`) asks the controller's `BPC_LundenDrawings`
`AimedDesk` first and leaves the press to it, and `build_ui.py` `RestPrompt` names "rita på pappret" (or "lägga tillbaka
teckningen på pappret") there instead of the chair's seat (the HUD keeps such a simple action hidden, #3154). In the mode the panel takes E, Esc and the
pad's X (done), T (take) and 1–9 (a crayon) in `OnPreviewKeyDown`, and its full-view root takes the left mouse button
(`MouseDown`). A click or key only sets the panel's `Action`, which `DrawTick` reads each frame. The left mouse button draws:
`PixelAt` deprojects the pointer onto the sheet's plane (20 canvas px per cm), and `Stroke` is `Drawing.stroke`: every
1.5 px four dabs scattered over `DRAWING.width`, each a 2.25–6.75 px disc (`T_LundenCrayonDab`, imported from a PNG the
builder writes) at alpha 0.18–0.40 in the chosen crayon, drawn translucent into the desk's 840 × 594 render target
`Desk`, which the desk sheet shows. The render target is sRGB, so the dabs blend in linear light where the web canvas
blends in sRGB; overlapping dabs come out a little lighter. Esc ends the mode, as the web's `endDraw('Escape')`. The pad cannot draw (the web has no pad drawing either); its X ends the mode.

Leaving the mode (and "Sudda allt", and a sheet put back) saves the desk like `Drawing.save`: a changed sheet goes as
the web's `PUT /paper` with `updated` = now, kept in `PaperT`. `Send` writes the picture with
`ImageWriteBlueprintLibrary.ExportToDisk` as a JPEG (quality 85 for the paper, 90 for a new taped drawing, as the web's
`toDataURL('image/jpeg', q)`), blocking (`bAsync` off) so the file is there before the request, which keeps every sheet
within the Worker's 300 KiB; the launcher's `DrawingBridge` takes `drawing-input-<n>.jpg` (or an older game's `.png`)
and tells the format from its first bytes. The launcher's snapshot ends with a `paper` row (`DrawingSnapshot.PaperRow`:
`GET /paper` written to `drawing-paper-<updated>.<ext>`), and `ApplyPaper` puts a sheet newer than `PaperT` on the desk
while the mode is off and the hand is empty (`src/cloud.js` `pullPaper`); `IsBlank` samples it on a 12 px grid. A
skipped paper is read again after the mode ends or the sheet leaves the hand (`LastSnapshot` is cleared). Not ported:
the crayon's scratch sound (`sfx.crayon`) and keeping the desk sheet in the game without the launcher (the web's
localStorage copy); without a bridge the desk starts blank each time.

`test_drawings` runs through `DrawingCloudTests` with a fresh loopback `cloudflare/dev.mjs`. Its player phase stands
in Sovrum 3, takes the sheet, finds valid wall spots, tapes, takes down and moves the drawing, and throws a second one
away, checking the Worker after each step. With `LUNDEN_TEST_DRAWINGS_WORKER_PORT` the test uses a Worker that the
caller started and `LUNDEN_DRAWINGS_TEST_KEEP` keeps the moved drawing there, so
`tools/drawingreadback2637browser.cjs` can read it in a fresh browser afterwards. Its door phase (#2638) puts a
synthetic drawing on each door through the Worker, checks that each follows its door's frame shut, open and shut
again, has the player tape a sheet on the fridge door (the Worker gets `surface` `fridge` and a door-frame `pos`),
and finds all of them on their doors after a PIE restart. `tools/drawingdoors2638browser.cjs` photographs the same
drawings in a fresh browser from the native pictures' pose, doors shut and open, and compares their world places.
Every sheet the player takes is drawn in the drawing mode first (`take_sheet`). Its desk phase (#2854), after the
restart: a web sheet `PUT` on the Worker reaches the desk; E opens the mode (view, panel, cursor); the panel's crayon 1
and "Sudda allt"; a picture; "Klar" sends a JPEG 840 × 594 within 300 KiB; T and E at the desk put it back as the
paper again. `tools/drawingpaper2854browser.cjs` then reads that paper in a fresh browser (`pullPaper`) and
photographs the web's drawing mode over it.

### Outdoor seats (#2604)

`spawn.rest.spots` includes the web's courtyard park benches, pergola benches and swings, both Sankt Lars bus shelter
benches, the rendered schoolyard benches and swings, and the furnished patios and roof terraces. The football spectator
benches are included when the football mesh is exported. Each outdoor row carries the seat id, type, and zone of its
visible batch. A partial export without that batch leaves its seats out. The L1007 furniture and patio seats are still
read from their existing individual furniture targets.

In Unreal, aim at a seat and press E to sit at the web's exported eye height and facing. Press E again to stand back
where you were. The swings use their neutral pose in Unreal. The school swing seats and chains are in the campus zone.
`build_site.py` adds the exported bench, courtyard swing
frame and shelter blockers to the derived site collision. The shelter fronts and the path between the swing frame's
ends remain open.

Rebuild the site collision and player from the same full export. `build_player.py` also updates the network presence
component with the new seat anchors. Run `test_outdoor_rest.py` on `L_Lunden` to trace the swing frame and shelter walls,
press E at a courtyard bench, a swing, both shelters and a football bench, and compare the seated eye and facing with
`spawn.rest`. The test writes
`Saved/outdoor-rest-result.json`. For native screenshots, run with `-WithRhi` and set `LUNDEN_OUTDOOR_REST_SHOTS`.

### Hob, frying pan and egg (#2642)

The first cooking chain of G13 (#2341): the induction hob, the frying pan and one egg, from the fridge to the plate's
place and the tap. The oven (#2872, [below](#oven-and-oven-tray-2872)), the grills (#2873) and the hob's remaining parts (#2874) are follow-ups.

- **Export.** `export-hob.js` writes the zone `l1007-hob` and `measurements.json` `interaction.hob`: the hob's glow ring
  and "9" (opacity 0, so missing from the static kitchen), its glass box and front zone, the pan built by the web's own
  `Pan` at home in the drawer under the hob (`world.panDrawer`, the drawer shut) with its smear, its held pose, the egg
  anchor and its pose on the zone (`Pan.poseAt`), a raw egg (a life item's look and held pose) and the fried egg in four
  looks along `EGG.seconds` / `EGG.burnAt` (raw, half, cooked, burnt). It also names the egg carton's stored thing, the
  kitchen tap and a box round the fridge's slots. The pan's drawer gets the front-only E box that the utensil drawer has
  (#2814), so the pan in the open drawer can be reached. The export runs on its own seeded random after the coffee zone.
  A fully opaque part is exported as opaque even when the web's material is `transparent` (#2905: the cooked and burnt
  egg's white; as glTF `BLEND` it rendered dark). `node tools/unreal-engine/tests/opaque-blend-export.mjs EXPORT_DIR`
  checks every zone for such materials.
- **`BP_LundenHob`** (`build_hob.py`, level `Generated/Kitchen/Level_l1007_hob`). E on the hob's glass switches it on and
  off, not in a power cut ("Strömmen är borta"). A power cut switches it off (`main.js` `power.onCut`). With the pan in the
  hand, E on the hob stands it on the front zone. With a raw egg, E on the pan or the hob cracks it into the pan, which
  gets dirty. The refusals are "Ställ stekpannan på hällen först", "Stekpannan är upptagen" and "Diska stekpannan först"
  (`LIFE.rules.washFirst`). The egg cooks only while the hob is on and the pan stands on the zone. E on the pan with an
  empty hand takes the egg out. E with the fried egg in the hand and no place in view takes a bite (four bites;
  "Stek ägget först" while raw), shrinking it as `eggmodels.js` does. The last bite eats it up. A half-eaten egg can be
  put down and stays. The dirty pan is washed at the running kitchen tap. At a shut tap, or with a clean
  pan, E goes on to the tap itself, as the web's quiet wash does. With the egg in the pan it says "Ta ur maten först". It cannot go back into its drawer with the egg in it or while dirty.
- **The pan is a stored thing.** `build_hand.py` adds the store `panDrawer` with one slot that rides in the drawer and
  takes only the pan (size class 9, above every kitchen slot), so `hand_stores.py` puts it back into the open drawer,
  opens a shut drawer first and keeps it riding with the drawer. The raw egg and the fried egg are carry items. None of
  the three goes into a pocket, unlike on the web.
- **The egg carton.** In the fridge, E takes the carton, as on the web. Put down outside the fridge, E with an empty hand
  opens a shut carton with a click (#2874: the web's `open`, which its menu offers; Unreal has the one E), and on an
  open carton takes one egg. Only one raw egg can be out at a time. Six eggs, then "Äggkartongen är tom". The carton
  shows what is left (`src/eggmodels.js` `show`): the export's `interaction.hob.cartonParts` names its six egg nodes and
  its lid (marked `cartonEgg` / `cartonLid` in the web model), `UpdateHob` hides egg *i* once *i* ≥ `EggCount −
  EggsTaken` and turns the lid by `lidOpen` (1.5 rad, Unreal's −roll) while `CartonOpen`, which is saved as
  `l1007.hob.CartonOpen`. There is no close in Unreal (the web closes it from its menu).
- **Root actors stay hidden.** The pan's and eggs' roots are TargetPoints. A shown TargetPoint draws its marker, and the
  hand's take shows a root with everything attached to it. `UpdateHob` hides the three roots and their E boxes (TriggerBoxes, which draw an icon when shown) every frame and shows and
  hides only their parts (#2906).
- **Hand.** `UseHob` runs after the coffee's use and can ask the hand to place the held thing (the pan on the zone), to
  send it home (the cracked egg) or to take another box (the egg from the pan, an egg from the carton).
  `RefreshMovedHob` follows each take and release, and `EatHeld` runs when E finds no place. `UpdateHob` sets what shows
  every frame, because the hand shows every part of a thing it shows. The refusals are written to `LastRefusal` and the
  log and shown on the badge line (`Say`, `say_hud.py`, #2874: the player's `BPC_LundenTasks.Notice`, the web's
  `life.say` badge at the top of the screen). `BP_LundenOven` does the same with its refusals and its say lines.
- **Save.** `KitchenValues` keeps `l1007.hob.HobOn`, `EggState` (0 none, 1 in the pan, 2 out), `Cook`, `Bitten`, `Dirty`,
  `EggsTaken` and `RawOut`. The web keeps the hob on (`keep.js` `on.hob`), the pan's place and cleanliness and the egg
  with its cooking. The hand's own save keeps the pan's and the eggs' places.
- **The fish fingers (#2847).** `export-hob.js` adds `interaction.hob.fish`: one frozen fish finger built by the web's
  own `FishFinger` in its `FishPack` at the freezer's top shelf, hidden there, its held pose and hand, `FISH.n` and the
  pack's box. With the freezer open, E with an empty hand on the pack takes the finger (`FishTaken` counts up, "Paketet är
  tomt" after `FISH.n`); E on the pack with the finger in the hand puts it back (`press` / `putIn`). It is a carry item that
  can be put down like the raw egg. Unreal has only the one finger: while it is out, the pack says "Lägg tillbaka
  fiskpinnen du har tagit först", where the web hands out another (an intended simplification until frying and eating
  them come with #2640). The save keeps `l1007.hob.FishTaken` and `FishOut`.
- **Sounds, glow and timings (#2874).** `hob_audio.py` bakes `src/audio.js` `click` (out 0.6), `sizzle` (0.9), `chew`
  (k 1, out 0.8; played at `VolumeMultiplier` 0.7 as `src/cooking.js` eat's `sfx.chew(where, 0.7)`) and `hobHum` (out 0.4, a
  seamless 2 s loop of the 1180 Hz sine and the 3000 Hz band-passed noise) as `SW_LundenHob*` (Effects class, the storage
  attenuation; one fixed seeded draw of the web's random noise and crackles). `TickSound` clicks at the glow when the hob
  turns on or off (also by a power cut or a restored save), starts the hum with its 0.8 s fade-in and fades it out over
  0.3 s, and moves `GlowK` towards on / off at 1.2 per second (`src/hob.js` update); `UpdateHob` scales the glow's own
  dynamic material's `BaseColorFactor` by it (the web's additive opacity) and hides it at 0. The "9" still switches at
  once, as on the web. The egg in the pan sizzles every 0.8 s while it fries. The crack and the bite are timed
  (`TickAction`): E starts them (`Action` 1 / 2) and the hand stays busy (`UseHob` answers Used); the raw egg bobs twice over
  `EGG.crack` (0.65 s, `interaction.hob.eggs.crackSeconds`), then `CrackEgg` asks the hand to send it home (`HandHome`:
  the hand's `Release` at its home, as `return_home`), lays the egg in the pan and clicks. The fried egg goes to the mouth
  and back over `LIFE.eat.seconds` (0.5 s, read from `src/config.js`); `BiteEgg` takes the bite half-way with the chew,
  and the last bite sends it home at once. Letting go of the thing stops the action. `test_hob` checks the counts
  (`Clicks`, `Sizzles`, `Chews`), the hum's voice, `GlowK` and the timings.
- **Serving on a plate (#2874).** With the egg in the hand, E on a plate (the carry items the web names "tallriken")
  lays it on the plate's middle spot (`src/life.js` `putOn`; `src/lifemodels.js` plate `anchors[0]`, 0.7 cm over its
  foot). The egg rides the plate (`EggPlate`, saved, restored onto the plate after a restart) and makes it used through
  `BPC_LundenDishes.Soil` (`src/dishes.js` #383). An empty hand aimed within 7 cm of the egg takes the egg, not the
  plate. Its plate is remembered (`EggFromPlate`), and each bite leaves the plate dirty with its crumbs (`src/cooking.js`
  `eat`, #380). Deviation: a plate with an egg on it cannot be lifted with the egg; take the egg first.
- **The sausage in the pan (#3156).** `BP_LundenSausages.UseSausages` (asked before the oven and the hob): a sausage in
  the hand, E on the frying pan or the hob lays it at the pan's anchor (src/eggs.js `fryingPan` store, which takes a
  sausage too): "Ställ stekpannan på hällen först" while the pan is not on the hob, "Stekpannan är upptagen" with the egg,
  the fish finger or another sausage in it. In the pan (`SState` 5, saved) it rides the pan and fries while the pan stands
  on the lit hob at `cookRate('sausage', 'pan')` (the grill's rate), with the hob's sizzle every 0.8 s (`PanSizzles`).
  E with an empty hand on the pan takes it out. While it lies there the oven keeps the hob's `PanBusy` (`SausageInPan`, set
  by the sausages each tick): no egg is cracked, no fish finger goes in, the pan does not go home with food in it.
  Deviation: the sausage lies along the pan's own axis (the web's anchor has no turn either) and the web's
  `sausageGrilled` event has no listener in Unreal.
- **Not ported** (#3156): the caught fish in the pan (it is not cooking food in Unreal yet) and F (Unreal has no F reset
  yet). The fried egg goes on the bread since #3156 ([the sandwich](#the-sandwich-2916)). The fish finger and the chicken at the
  pan are under the oven (#2874).
- **Refusal line in the other kitchen Blueprints (#2874).** The microwave, the dishes, the dishwasher, the laundry, the
  sandwich and the waste call `say_hud.notice` at the end of their `Refuse(Text)`, so their refusals and say lines show on
  the same badge line too. The drinks show theirs on their own hint line (`WBP_LundenDrinksHint`, #2915).

```text
run-python.ps1 tools/unreal-engine/python/build_interaction.py   (the pan drawer's front box)
run-python.ps1 tools/unreal-engine/python/build_hob.py           (after import_world.py --zones l1007-hob; before build_hand.py)
run-python.ps1 tools/unreal-engine/python/build_hand.py          (lock BPC_LundenHand and WBP_LundenInventory)
run-python.ps1 tools/unreal-engine/python/compose_world.py       (lock L_Lunden.umap)
copy tools\unreal-engine\tests\test_hob.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_hob
```

Results: [docs/verification/2642/](../verification/2642/README.md).

### The chicken and the beers in the fridge (#2847)

`export-home-things.js` builds the chicken (`src/chicken.js`) and the four beers of the default shelf (`src/beercan.js`
on `src/beershelf.js`, `data/beer-shelf-default.json`) with the web's own `Holdable` classes, so the export's carry data
(`interaction.carry.items`) gives them their held pose, hand, rest and grab box like the remote. With the fridge open, E
takes them, puts them down on a top or the floor and back with E at their home on the shelf. Breaking off, browning and
eating the chicken and drinking a beer are not ported (#2640, #2641). `test_cold_food.py` checks the chicken, the first
beer and the fish fingers (above) in PIE.

### The fridge's doors and alarm (#2848)

- **Sounds.** `storage_audio.py` bakes `src/audio.js` `fridge` (the seal letting go on opening, a soft thud 0.55 s into
  closing) and `fridgeBeep` (two 0.12 s square beeps at 1650 Hz) with the web's numbers; `build_interaction.py` gives the
  two main doors (`kylskåpet`, `frysen`, as `build_stats.py` tells them) the fridge pair instead of the cupboard's.
- **Alarm.** `BP_LundenHob.TickFridges` (the kitchen's actor, which already knows the mains) counts how long each main door
  stands open with the mains on; past `FRIDGE_ALARM.after` s (read from `src/config.js`) it beeps every `every` s at the
  top of the door; shut or a power cut starts the count again (src/fridge.js update, #288, #612).
- **LED.** Each door's LED (its part with the web's dark `ledMat`, `bas_3a0c0c_…`) gets a dynamic material at start;
  while the alarm rings it is red (`0xff2a2a`) in the first half of each beep period, as `src/fridge.js` sets it (both
  colours read from there), else dark.
- **Not yet ported:** the score's deductions (Unreal has no home score yet) and the steel's light
  look: the web's brushed steel (metalness 0.45 on a darkened map) is lit by its room probe, Unreal's by Lumen's weak
  indoor reflections, so it reads darker; metallic 0 measures lighter, 1 darker (2026-12-15, `Saved/Steel2848`).

### Milk from the fridge, poured and drunk (#2641)

The first cold drink of G13 (#2341): the milk carton in L1007's fridge, poured into a drinking glass from the glass
cabinet and drunk a sip at a time, as `src/dishes.js` `pourIn` / `drink` and `src/milk.js` do on the web.

- **Export.** `export-drinks.js` writes the zone `l1007-drinks` and `measurements.json` `interaction.drinks`: the carton
  built by the web's own `Milk` at its home on the fridge shelf (`fridge.milkAt`, the door shut), its held pose and hand,
  and for each stored drinking glass the life glass's own milk (`drinks.js` `GlassLiquid`) at ten levels, placed in that
  glass. It also carries `MILK.ml`, `ITEMS.glass.capacity`, `LIFE.drink` (pour and sip amounts, sip time), the fridge
  door's interaction id and the refusal texts. The export runs on its own seeded random after the hob zone.
- **`BP_LundenDrinks`** (`build_drinks.py`, level `Generated/Kitchen/Level_l1007_drinks`). With the carton in the hand,
  E on a glass that stands out (on a top or in the open cabinet) pours `LIFE.drink.pourMl` ml, or what is left in the
  carton, never over the brim: "Dricksglaset är fullt", "Mjölken är slut". A click or the pad's RT with the glass in the
  hand (the web's "Dricka") takes a sip of `LIFE.drink.sip` ml, at most one per `LIFE.drink.seconds`; an empty glass
  says "Dricksglaset är tomt" and stays in the hand. A milk sip leaves a film, so the glass becomes dirty through
  `BPC_LundenDishes.Soil` (#2651) and is washed up there. Each glass shows the milk level nearest its amount (ten steps;
  the web's level is continuous), hidden while the glass is in a pocket. The carton is a carry item whose home is its
  shelf: it is reached only with the fridge open, goes back with E on its place and goes into a pocket, as on the web.
- **Hand.** `UseDrinks` runs in `BPC_LundenHand.TryUse` after the hob's use; `DrinkHeld` runs in `TryFlashlightClick`
  while no lamp is held (not while loading, paused or in a menu). Refusals go to `LastRefusal` and the log.
- **Empty carton into the bin (#2912).** `TickMilk` (every frame, `src/milk.js` `wasteKind` / `discard` / `idle`) gives
  the empty carton (at most 0.5 ml) the tag `waste:package` on its root component (an actor graph cannot set another
  actor's own `Tags` through this tooling: the getter binds to self), so `BP_LundenWaste.UseWaste` takes it into
  Förpackningar and refuses Matavfall/Restavfall under strict sorting (#2898), named by the tag
  `name:den tomma mjölkkartongen` ("Den tomma mjölkkartongen → Förpackningar"). A throw raises the waste actor's `Throws`
  and names the thing in its `LastThrown`; when that is the carton, the drinks actor makes it full again and away: its
  parts hidden and its grab box without collision (`ShowCarton`) while the hand has sent it home. It stands on its shelf
  again the next time the fridge door (`FridgeTag`, the door's `TargetOpen`) is opened after being shut (`Restocks`).
- **Save.** `KitchenValues` keeps `l1007.drinks.milk` (ml left in the carton; missing = full, as the web's `keepState`),
  `l1007.drinks.away` (1 while thrown away; missing = 0, as the web's `away`), `l1007.drinks.<glass id>` (ml in the
  glass; missing = empty) and `l1007.drinks.<glass id>.water` (1 while that is tap water, #2914; missing = milk). Återställ hemmet clears them. The hand's save keeps the carton's and the glass's places,
  `l1007.dishes.<glass id>` their dirt.
- **Tap water (#2914).** With a drinking glass in the hand aimed at a basin tap (`measurements.json` `interaction.taps`,
  every tap but the showers, as `dishes.js` `isBasinTap`), `UseDrinks` does the web's first allowed row (`actions.js`,
  E): at the running tap a glass with room and no milk fills with water (`FillWater`, `dishes.js` `fillWater`): the
  level rises to the brim over `LIFE.drink.fill` s (`TickFill`; the glass out of the hand or the tap shut first leaves it
  as it was); otherwise what is in it is poured out (`PourOut`, `pourOut`, at once; also at a shut tap, as the web's).
  So a glass with drink in it is emptied before it is washed. An empty glass at a shut tap, or an empty used or dirty
  one, goes on to `BPC_LundenDishes` (the tap turned on, the wash). Deviation: Unreal has no action menu, so E washes
  an empty used glass before filling it again (the web's E fills it first and offers the wash in its menu). The carton
  refuses a glass of water ("Häll ut vattnet först", `pourIn`); `FillWater` refuses milk in the glass ("Häll ut mjölken
  först"), a check E never reaches, because E pours the milk out first, as on the web. A sip of water only makes the
  glass used (`Soil` level 1). While a glass holds water its levels wear `M_LundenGlassWater` (`DRINKS.water`: colour,
  opacity 0.35) instead of the milk's own material (`ShowKind`). The builder reads `LIFE.drink.fill` and
  `DRINKS.water` from `src/config.js` and fails when the transcribed `fillWater`/`pourOut`/`drink` bodies of
  `src/dishes.js` change (`TRANSCRIBED`). Results: [docs/verification/2914/](../verification/2914/README.md).
- **Pour, sip and hint line (#2915, `drinks_motion.py`).** E with the carton on a glass is now a job of `LIFE.drink.pour`
  s (`StartPour`/`TickPour`, `pourIn` animate): the level rises from what the glass held to what it will hold, and the
  milk leaves the carton at the end (the carton out of the hand first: nothing changes; another E meanwhile is taken).
  The held carton eases to `DRINKS.tilt` and back as `Milk.tick` (`TickTilt`, rate 8/s, about the view's axis: the
  web's +z is Unreal's -Roll), also for a pour into a coffee cup (whose milk still lands at once). `sfx.pour` plays at
  the glass or cup (the coffee's baked `SW_LundenCoffeePour`, faded out after the pour). A sip (the amount still taken
  at the click; the web's lands 0.3 s later) lifts the held glass to the mouth and tips it over `LIFE.drink.seconds`
  (`TickSip`: offset (-0.12, 0.13, 0.16) m and rotation.x + 1.1 rad times sin(pi k), the camera's frame), with `sfx.gulp`
  at k = 0.5 (`SW_LundenDrinksGulp`, `turbo_audio.bake_gulp`'s transcription, baked by the drinks builder because the
  turbo builds after it). `WBP_LundenDrinksHint` (created by the drinks actor, `UpdateHint`; `HintWords` for tests) is
  the web's prompt row for the drinks: "Hälla mjölk i dricksglaset … N %" / "Dricka … N %" during a job, a refusal for
  2 s after E or a click (#2874's general refusal line does not exist yet), with the carton aimed at a glass "Tryck E
  för att hälla mjölk i dricksglaset" or its reason ("Mjölken är slut", "Häll ut vattnet först", "Dricksglaset är
  fullt"), with a glass in the hand "Klicka för att dricka" (the pad's X / RT while the pad was used last). The builder
  reads `LIFE.drink.pour` and `DRINKS.tilt` from `src/config.js`. Results: [docs/verification/2915/](../verification/2915/README.md).
- **Not ported** (child issues of #2641): the tap fill's sound, the beer cans and other fridge drinks. `BPC_LundenDishes`' own "Häll ut mjölken först" reads only the saved ml, so it would name
  milk for water too; E never reaches it with a drink in the glass, since the drinks actor pours it out first.

```text
run-python.ps1 tools/unreal-engine/python/build_drinks.py        (after import_world.py --zones l1007-drinks and build_dishes.py; before build_hand.py)
run-python.ps1 tools/unreal-engine/python/build_hand.py          (lock BPC_LundenHand and WBP_LundenInventory)
run-python.ps1 tools/unreal-engine/python/compose_world.py       (lock L_Lunden.umap)
copy tools\unreal-engine\tests\test_drinks.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_drinks
run-python.ps1 tools/unreal-engine/python/build_waste.py, then build_drinks.py   (#2912: the drinks read the waste's Throws)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_milk_waste             (#2912: the carton thrown and restocked)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_drinks_water           (#2914: tap water, pouring out, the refusals)
(#2915: build_drinks.py after build_coffee.py: the pour plays SW_LundenCoffeePour; test_drinks checks the pour, the sip and the hint line)
```

### Milk in coffee cups (#2913)

The carton in the hand also pours into a coffee cup, as `src/cups.js` `pourFrom` does. `coffee_milk.py` (called by
`build_coffee.py`; plain `python3 tools/unreal-engine/python/coffee_milk.py` fails when its transcribed web bodies change)
reads `DRINKS.milk`/`coffee`, `DRINKS.pour.cup.milk`, `DRINKS.ml.cup`, `COFFEE.color` and `Cup.blockedText` from the web.

- **Pour.** `BP_LundenDrinks.UseDrinks` hands a hit that is not a drinking glass to `BP_LundenCoffee.PourMilk(Hit, MilkMl)`:
  a cup that stands out (not at its cupboard home) gets `pourAmount('cup', 'milk', fill)`: `empty` (0.8, a cup of milk)
  into an empty cup, else a splash of `add` (0.15), never over full and at most what is left in the carton (ml / `cupMl`).
  The carton loses `got x cupMl` ml; the pour sound plays at the cup. Refusals: "Koppen är full", "Mjölken är slut". The
  pour lands at once (the web's runs over `DRINKS.secs`), and a full cup does not run over (#288 is not ported).
- **Contents.** Each cup keeps `CupAmounts` (the fill) and `CupMilk` (the milk part of it; coffee is the rest). A sip
  (`DrinkHeldCoffee`) takes every part in proportion and adds only its coffee share to `CoffeeDrunkTotal` (Kaffeturbo, as
  `Cup.use`). `ShowCup(Index)` shows the coffee disc at `Cup.show`'s height for the fill (it was always at the brim before)
  and its colour: a dynamic instance of the disc's own material gets `BaseColorFactor` from `MilkColours`, 41 linear
  colours baked with `Contents.color`'s formula (sRGB mix weighted by amount x `tint`, milk as `withCoffee` with coffee in)
  over the milk's share, interpolated; a cup of only milk gets `DRINKS.milk.color`.
- **Heat and steam.** `TickCoffeeEffects` follows the web's milk term: milk in cools the coffee by `CUP_STEAM.milk` x its
  share of the fill, and the steam is weaker by the coffee's share (`steamLevel`). The web now uses the final fill
  throughout the pour, so a splash cools as much as Unreal's instant pour (#3132). Unreal does not save heat, so
  a restored cup heats again and its milk cools it again (close to where it was).
- **Save.** `KitchenValues` keeps `l1007.coffee.milk.<i>` beside `l1007.coffee.cup.<i>` (missing = no milk).
- **Not ported:** shared cups (#2775; their contents `d` will carry the milk), whisky in coffee (#169), the overflow
  splash on a full cup.

```text
run-python.ps1 tools/unreal-engine/python/build_coffee.py        (lock BP_LundenCoffee)
run-python.ps1 tools/unreal-engine/python/build_drinks.py        (lock BP_LundenDrinks; after build_coffee.py)
copy tools\unreal-engine\tests\test_coffee_milk.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_coffee_milk
```

### Coffee turbo / Kaffeturbo (#2835)

Port of the web's "Kaffeturbo!" (`src/turbo.js`, `TURBO` and `CUPS.sip` in `src/config.js`, `MUSIC.game[0]`, #217):

- **Contract.** `tools/unreal-engine/export-turbo.mjs` writes and `--check`s `tools/unreal-engine/turbo-contract.json`
  directly from `src/turbo.js`, `src/config.js`, `src/cups.js`, `src/audio.js`, `index.html` and `audio-params.json`
  (cup threshold `3`, window `300 s`, duration `120 s`, extension up to `240 s`, `1.8×` speed multiplier, `+6°` vertical
  FOV, last `5 s` ending phase at `1.25×` music speed, `music/inertia.ogg` at `masterGain × 0.5 = 0.4`, plus deterministic
  `Turbo` fixtures). Locked by `node --test tools/unreal-engine/tests/turbo-contract.test.mjs`.
- **Coffee sipping.** `BP_LundenCoffee.DrinkHeldCoffee(Held)` (`build_coffee.py`) sips `CUPS.sip` (`0.2` cup, `0.625 s`
  cooldown) from a held coffee mug, updates cup liquid visibility and save state, and increments `CoffeeDrunkTotal`.
  `BP_LundenDrinks.DrinkHeld` (`build_drinks.py`) delegates non-glass held items to `BP_LundenCoffee.DrinkHeldCoffee`, so
  left-click and gamepad RT drink coffee without modifying `BPC_LundenHand`.
- **Runtime, HUD and audio.** `build_turbo.py` and `turbo_audio.py` generate everything under
  `Content/Lunden/Generated/Turbo/` (`SM_LundenTurbo`, `SW_LundenTurboMusic` from `music/inertia.ogg` routed through
  `SC_LundenMusic`, `SW_LundenCoffeeGulp` from `sfx.gulp` routed through `SC_LundenEffects`, `WBP_LundenTurbo` banner +
  progress bar + animated rainbow edge, and `BP_LundenTurbo`) and place one `BP_LundenTurbo` actor (`lunden:turbo`) in
  `Generated/Interaction/Level_l1007_interaction`. `BP_LundenTurbo` ticks after `BP_LundenPlayer` via
  `AddTickPrerequisiteActor`, scales walk, indoor/outdoor sprint and crouch speeds and camera `DefaultFOV` while active,
  and restores them when `K` eases back to `0` (untouched when idle).

```text
node --test tools/unreal-engine/tests/turbo-contract.test.mjs
run-python.ps1 tools/unreal-engine/python/build_coffee.py        (lock BP_LundenCoffee)
run-python.ps1 tools/unreal-engine/python/build_drinks.py        (lock BP_LundenDrinks)
run-python.ps1 tools/unreal-engine/python/build_turbo.py         (after build_interaction.py, build_coffee.py, build_drinks.py)
copy tools\unreal-engine\tests\test_turbo.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_turbo
```

### Microwave (#2640)

The first slice of the ready-meal chain of G13 (#2341): L1007's microwave as `src/microwave.js` runs it, with a plate on
the turntable. The frozen meals themselves (Billys and Gorby's out of the freezer, unwrapped, heated, eaten and kept) came
with #2933 ([below](#frozen-meals-2933)); the sounds, the turning plate and the cavity lamp came with #2934.

- **Export.** The door (`src/ovens.js` ApplianceDoor `mikron`, the free edge to −x up to 85°) is a storage row
  (`export-interaction-motion.js` `applianceTargets`), so the interaction level swings it with E like a cupboard (with
  its own `microDoor` sound since #2872). `export-microwave.js` writes `measurements.json` `interaction.microwave` (rows only, no zone):
  the panel's and the time button's boxes, the display's place and facing, the turntable's spot, the cavity box, the
  stored plates' ids, `MICROWAVE.presets` / `clock` and the web's texts.
- **`BP_LundenMicrowave`** (`build_microwave.py`, level `Generated/Kitchen/Level_l1007_microwave`, made from a blank
  map). E on the panel starts it when the door is shut, the mains are on and a plate stands on the turntable
  ("Stäng luckan först", "Strömmen är borta", "Ställ in en tallrik först") and stops it while it runs. E on the time
  button cycles 30 / 60 / 90 / 120 display seconds ("Stoppa mikron först" while running). It counts down
  `MICROWAVE.clock` display seconds per real second while the door has stood shut for the door's swing; an open door
  pauses it, a power cut stops it, and at 0:00 it stops and shows "End" until the door is opened. The display is two
  unlit TextRender actors (blue idle, green running, dark in a power cut) in front of the web's display plane.
- **Hand.** `UseMicrowave` runs in `BPC_LundenHand.TryUse` after the drinks' use. With a plate in the hand, E on the
  open microwave's cavity puts it on the turntable ("Mikron är igång", "Det står redan en tallrik i mikron"). The cavity
  box answers only while a plate is in the hand and the door is open, as the web's pick box, so an empty hand takes the
  plate out through it. Refusals go to `LastRefusal`, the log and the badge line (#2874).
- **Save.** As on the web (`src/keep.js` `NOT_OPENABLE`), the microwave itself is not kept: a restart finds it off at
  60 s. The plate stays where the hand's save put it.
- **Sounds and turntable (#2934, `micro_audio.py`).** `sfx.microHum` (100 Hz sawtooth low-passed at 420 Hz, a one-second
  loop faded in over 0.4 s and out over 0.3 s) while it runs live, so an open door or a power cut silences it;
  `sfx.microDing` (`MICROWAVE.beeps` 1760 Hz dings) at 0:00; `sfx.click` on the panel and the time button. The plate on the
  turntable turns 1.2 rad/s while it runs (`Spin`). `Humming`, `Dings` and `Clicks` for the tests (they run with
  `-nosound`).
- **Cavity lamp (#2934).** `export-microwave.js` writes the lamp housing's box and glow (`src/ovens.js` `microLamp`,
  `#fff0d0` at emissiveIntensity 1.1). `LampOn` while the mains are on and the door is open or it runs (the web's
  `door.heating`, #3175): the housing glows (`M_LundenMicrowaveLamp`, unlit, `LAMP_GLOW` x the web's intensity so it reads
  as a lamp beside the lit liner) and a real shadowless point light a few cm into the cavity (`LAMP_CANDELA` 8 cd,
  `LAMP_RANGE` 40 cm, all *guess*) lights the liner, the turntable and the food (#2952: real light instead of the web's
  emissive-only lamp). The carcass's outer faces turn away from it, so it does not light the kitchen through the walls.
  While it heats (`Live`) the door's black pane glows through its mesh as on the web (#3175, `src/microwave.js` `litPane`):
  `export-microwave.js` writes the pane's box with the door shut and an additive unlit plane just in front of it carries
  the web's dotted warm gradient (`T_LundenMicrowavePane`, drawn by `pane_png`, x `PANE_GLOW` *guess*). A power cut puts
  both out. `TickMicrowave` touches `Pane`, `Lamp` and `LampLight` each behind its own `IsValid` branch (#3184): a
  microwave level built before them (an ImportOnly sync after a pull) leaves them None, which logged Accessed None every
  frame and failed every PIE test in `L_Lunden`; rebuild the level with `build_microwave.py` to get the lamp and pane.
- **Not ported:** heating other food than the frozen meals (the fried egg's and the sausage's
  `heat`). The door's own sound came with the oven's (#2872, [below](#oven-and-oven-tray-2872)).

```text
run-python.ps1 tools/unreal-engine/python/build_interaction.py   (the door's storage row)
run-python.ps1 tools/unreal-engine/python/build_microwave.py     (before build_hand.py)
run-python.ps1 tools/unreal-engine/python/build_hand.py          (lock BPC_LundenHand and WBP_LundenInventory)
run-python.ps1 tools/unreal-engine/python/compose_world.py       (lock L_Lunden.umap)
copy tools\unreal-engine\tests\test_microwave.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_microwave
tools/browsertest.sh node tools/unreal-engine/tests/microwave-web.cjs http://localhost:PORT OUT RESULT_JSON   (the web half)
```

Results: [docs/verification/2640/](../verification/2640/README.md).

### Frozen meals (#2933)

The ready meals of `src/cooking.js` and `src/microwave.js` for L1007: Billys pan pizzas and Gorby's pirogs out of their boxes
in the top freezer drawer, unwrapped, laid on a plate, warmed in the microwave and eaten.

- **Export.** `export-frozen-meals.js` (zone `l1007-frozen-meals`, `measurements.json` `interaction.frozenMeals`) builds
  `FROZEN_MEALS.billys.count` pizzas and `FROZEN_MEALS.gorbys.count` pirogs with the web's own `src/frozenmealmodels.js`
  builders, waiting hidden at their box's home: each piece's baked body (the crust, the pizza's top print) and its clear film,
  its held pose and grab box. The rows add the freezer's box, the microwave's plates, `FROZEN_MEALS.frost`, the frost colour,
  `MICROWAVE.heat` / `clock`, the bites and the web's texts.
- **`BP_LundenFrozenMeals`** (`build_frozen_meals.py`, level `Generated/Kitchen/Level_l1007_frozen_meals`). E with an empty
  hand on a box put down outside the freezer takes a wrapped piece (`dispense`; Unreal treats a box outside the freezer as
  open, as the sausage pack); an empty box says "Billys-kartongen är tom". With the piece in the hand and no place in view, E
  is its own action (`frozen_hand.py` in `BPC_LundenHand.TryUse`): a wrapped piece is unwrapped (`src/life.js` `open`, the
  film does not go back on), a frozen one refuses ("Pizzan är djupfryst – värm den först"), a warm one is bitten: four
  bites for the pizza, three for the pirog, each shorter; the last eats it. E with the piece on a plate lays it on the
  plate's middle (`putOn`): it rides the plate (into the microwave, round on the turntable) and the plate is used
  (`BPC_LundenDishes.Soil` 1); E with an empty hand aimed within 6 cm of it takes it off (as the egg; further out the
  plate is taken with the piece riding it), and a bite of it dirties that plate (crumbs, #380).
- **Heating.** On a plate on the turntable of a running microwave (`BP_LundenMicrowave.Live`), an unwrapped piece gathers
  `MICROWAVE.clock` display seconds per second (`heatOne`, capped at burn + 30): "varm" and eatable at `heat.warm`, "het" at
  `hot`, "bränd" at `burn` (`Microwaved` counts the thresholds, the web's `microwaved` events). Below `warm` it looks frosty
  as `src/frozenmealmodels.js` `look` (a dynamic material per part: the crust towards the frost colour by
  `FROZEN_MEALS.frost`, the top by 0.6 of it). The web has no burnt look for them, so neither has Unreal.
- **Save.** `KitchenValues` `l1007.frozen.p<i>.state` (0 in its box, 1 out, 2 on a plate, 3 eaten), `open`, `heat`, `bites`,
  `plate` and `from` (the plate it was taken from); the boxes' counts follow from the states, the hand's save keeps the
  places. No web task counts the frozen meals (`src/tasks.js`), so nothing calls `CompleteGoal`.
- **Not ported:** the boxes opening and showing their pieces (the web's dispense opens the box first), the rustle and chew
  sounds, the eating animation, the hint names ("den inplastade pizzan", "(het)"), the crumbs a bite drops on the surface
  under it (#2900), and the microwave's "Lägg maten på en tallrik först" (the web's cavity pick box answers only a plate too).

```text
run-python.ps1 tools/unreal-engine/python/build_microwave.py
run-python.ps1 tools/unreal-engine/python/build_frozen_meals.py  (after import_world.py --zones l1007-frozen-meals; before build_hand.py)
run-python.ps1 tools/unreal-engine/python/build_hand.py          (lock BPC_LundenHand and WBP_LundenInventory)
run-python.ps1 tools/unreal-engine/python/compose_world.py       (lock L_Lunden.umap)
copy tools\unreal-engine\tests\test_frozen_meals.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_frozen_meals
```

### Oven and oven tray (#2872)

The second cooking appliance of G13 (#2341, child of #2642): L1007's oven as `src/ovens.js`, `src/oventray.js`,
`src/chicken.js` and `src/fishfingers.js` run it, with the chicken and the fish finger on the tray.

- **Export.** The drop-down door (`src/ovens.js` ApplianceDoor `ugnen`, hinged at its bottom edge, up to 88°) is a
  storage row like the microwave's (`export-interaction-motion.js` `applianceTargets`), so E opens and shuts it. The tray
  (`src/oventray.js` OvenTray) is a carry item built with the home things (`export-home-things.js`, `furn_oven_tray`, at
  home on the upper rack). `export-oven.js` writes `measurements.json` `interaction.oven` (rows only, no zone): the
  cavity box, the lamp's box and glow, where the chicken and a fish finger lie in the tray's frame, `CHICKEN` and
  `FISH.fry` numbers with their oven rates from `src/cookrules.js`, the chicken's raw and golden skin colours and the
  web's texts.
- **`BP_LundenOven`** (`build_oven.py`, level `Generated/Kitchen/Level_l1007_oven`, made from a blank map). E on the tray
  in the open oven takes it out (the hand's own take). With the tray in the hand, E into the open oven slides it back
  onto the rack. With the chicken or the fish finger in the hand, E on the tray (put down or in the open oven) lays it
  there. Aimed into the open oven without the tray, it says "Lägg maten på ugnsplåten". One kind of food at a time
  ("Det ligger redan kycklingen / fiskpinnar på ugnsplåten"), and an egg gets the cooking rule's "Ägg steker man i
  stekpannan". What lies on the tray is attached to it and rides along. It cooks while the tray is on the rack, the
  door has shut for its whole swing and the mains are on (`OvenTray.cooking`), at the food's oven rate. The chicken's
  skin goes from raw to golden to darker (`Chicken.paint`, dynamic materials on its skin parts, found by their material
  key), and the fish finger goes from pale to golden to dark (`FishFinger.paint`). On the tray the chicken lies without its plate. A power cut or an open door stops it. The lamp (an unlit cube over the dark lamp housing) glows while the door is open or the chicken roasts, never in a cut.
- **Fish finger.** E with it in the hand and no place in view takes a bite (`FISH.bites`, shortening it from the far
  end). The last bite eats it, and it goes back to wait hidden in its pack (`BP_LundenHob.FishOut`). A baked one does
  not go back into the pack ("Den är stekt nu – ät upp den!").
- **Hand.** `UseOven` runs in `BPC_LundenHand.TryUse` before the hob's use (place, put back, grab another box). An
  empty hand aimed within 5 cm of the fish finger or 12 cm of the chicken on the tray takes the food rather than the tray
  (the tray's grab box holds the thin fish finger's; on the web the ray meets the food's own mesh first). `RefreshMovedOven`
  follows each take and release: taken, food is off the tray; let go at its spot, it lies on it. `EatOven` runs after
  the hob's `EatHeld`.
- **The frying pan (#2874).** The oven owns the fish finger's cooking, so it also fries it in the pan
  (`src/fishfingers.js` `intoPan` / `fry`). With the fish finger in the hand, E on the pan standing on the hob (or on the
  hob) lays it in the pan's slot 0 (`interaction.oven.fish.inPan`, in the pan's frame). An egg in the pan refuses it
  ("Stekpannan är upptagen"). On the lit hob it fries at `panRate` and sizzles (the hob's sizzle every 0.9 s once past a
  second; the web picks 0.7–1.1 s at random). It rides along with the pan, and E on it takes it out. While it lies there, the oven
  sets the hob's `PanBusy`: no egg cracks into the pan, and the pan does not go home or into the wash with food in it
  ("Ta ur maten först"). The chicken at the pan on the hob is refused with the web's `cookRefusal('chicken', 'pan')`
  ("Kycklingen är för stor för stekpannan – använd ugnen eller grillen"). Unreal has one fish finger, so the web's five
  slots hold one.
- **Save.** `KitchenValues` keeps `l1007.oven.ChickenCook`, `ChickenOnTray`, `FishCook`, `FishOnTray`, `FishInPan` and `FishBitten`.
  The hand's save keeps the tray's place. The tick puts food that lies on the tray back on its spot after a restart,
  wherever the hand restored it.
- **Door sound.** The door is a storage row, so the interaction level plays its sounds, but `build_interaction.py`
  `sound_of` gives the oven's door (`ugnen`) its own: `storage_audio.py` bakes `src/audio.js` `ovenDoor` (a band-limited
  sawtooth creak gliding 340 → 220 Hz opening, 260 → 380 Hz shutting, then the thud 0.38 s in) as `SW_LundenOvenOpen` /
  `SW_LundenOvenClose`. The microwave's door (`mikron`) gets `microDoor` the same way (`SW_LundenMicroOpen` /
  `SW_LundenMicroClose`: the latch click, the clack 0.42 s into shutting).
- **Not ported:** fries and sausages on the tray (the fries need the air fryer's heap and pouring, `src/fries.js`; the
  sausages grill only on the kettles so far, `src/cookstores.js` puts them on the tray), the caught fish,
  breaking off and eating the chicken (#2641's group) and the kitchen towel on the handle. The lamp cannot be seen
  through the shut door: the web's window is opaque near-black glass (`src/ovens.js` `glass`), so that is not a gap.

```text
run-python.ps1 tools/unreal-engine/python/build_interaction.py   (the door's storage row)
run-python.ps1 tools/unreal-engine/python/build_oven.py          (after build_hob.py; before build_hand.py)
run-python.ps1 tools/unreal-engine/python/build_hand.py          (lock BPC_LundenHand and WBP_LundenInventory)
run-python.ps1 tools/unreal-engine/python/compose_world.py       (lock L_Lunden.umap)
copy tools\unreal-engine\tests\test_oven.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_oven
```

Results: [docs/verification/2872/](../verification/2872/README.md).

### Kettle grills (#2873)

The courtyard's 57 cm kettle (`src/main.js` `grill`) and L1007's patio 67 cm kettle (FURNITURE `weberkettle`), both
`src/grill.js` Grill: lighting and putting out, smoke, sparks and sounds, the whole chicken, sausages and the caught fish.

- **Export.** `export-grill.js` writes the zone `gard-grill` (the courtyard kettle: root `gard-grill-kettle` with its body and the
  lid's hinge group holding the lid, the same structure as the patio piece's furniture nodes) and `measurements.json`
  `interaction.grills`: per kettle its root id, the lid's hinge, the coals, the flames' base, the E box (up to the grate,
  #717) and the warm light in the kettle's own frame (Unreal cm), plus `GRILL.burnSeconds` and the web's easing, flame
  and coal-glow numbers.
- **`BP_LundenGrill`** (`build_grill.py`, level `Generated/Outdoor/Level_grills`, copied from the imported `gard-grill`
  level; one actor per kettle). E with an empty hand on the E box, the bowl or the lid lights or puts out the kettle
  (`grill_hand.py`, asked in `BPC_LundenHand.TryUse` after the Nerf target). Lit, the lid swings open (roll up to 1.9 rad,
  `dt * 1.5`, smoothstep), `GRILL.flames` camera-facing additive tongues (`M_LundenGrillFlame`, the web's
  `flameTexture` in a Custom node) circle and flicker on the coals, the coals glow (`M_LundenGrillCoals`) and a point
  light (`GRILL.light` x `CANDELA_PER_WEB` cd, 9 m, no shadow) flickers. All of it fades in at `dt * 0.8` and out at
  `dt * 0.5`. It goes out by itself after `GRILL.burnSeconds`. The actor follows its kettle's root every tick, so a
  rearranged patio kettle takes its fire along. The imported lid parts are made movable at run time.
- **Save.** As `src/keep.js` `grill`: only the courtyard grill's remaining burn time (`KitchenValues`
  `courtyard.grill.Burn`), so a restart lights it again with what was left. The patio kettle is not saved.
- **The whole chicken** (#2873, `BP_LundenOven`, which owns its cooking): with the chicken in the hand, E on a kettle puts it
  on the grate (`Grate`, where the E box stops; turned a quarter as on the tray, `src/chicken.js` `intoGrill`), or says
  "Tänd grillen först." while the kettle is out. It cooks at `cookRate('chicken', 'grill')` while the kettle burns, browns
  and burns as in the oven, rides a rearranged patio kettle, and E with an empty hand takes it. The save keeps which kettle
  it lies on (`l1007.oven.ChickenGrill`: 1 the courtyard's, 2 the patio's).
- **Sausages and hot-dog buns** (#2873, `export-sausages.js` zone `l1007-sausages`, `measurements.json`
  `interaction.sausages`; `BP_LundenSausages`, `build_sausages.py`, level `Generated/Kitchen/Level_l1007_sausages`).
  The export builds `SAUSAGE.pack` sausages and `SAUSAGE.buns` buns with the web's own `src/sausagemodels.js` builders,
  waiting hidden at the sausage pack's home in the fridge and the bun bag's in the pantry, with their held poses, each
  bun's link (the sausage in its split) and per kettle the four spots across its grate (`src/sausages.js` anchors,
  scaled with the kettle). E with an empty hand on the pack put down outside the fridge takes a sausage (`dispense`;
  the web opens the pack first, Unreal treats a pack outside the fridge as open, as the egg carton), the bag outside the
  pantry a bun; then "Korvpaketet är tomt" / "Korvbrödspåsen är tom". A sausage in the hand, E on a kettle (or on a
  sausage on its grate) lays it on the next free spot, lit or not (the web's grate store); a full grate says "Det får
  inte plats fler korvar på grillen/klotgrillen", the whole chicken on it "Kycklingen tar upp grillen", and the chicken
  refuses a grate with sausages ("Ta av korvarna först – kycklingen behöver hela grillen.", `BP_LundenOven` reads the
  kettle's `Food`; the oven tells the kettle `HasChicken`). It grills only while that kettle burns, at
  `cookRate('sausage', 'grill')`, pale pink → browned at `SAUSAGE.seconds` → charred (`sausageColor`, a dynamic
  material), rides a moved patio kettle, and the lid stays open over food (`occupied`, #708). E with an empty hand takes
  it off. A grilled sausage, E on a bun put down: into its split ("Grilla korven först", "Det ligger redan en korv i
  brödet"). With no place in view E takes a bite: three for a sausage (a raw one says "Grilla korven först"), four for a
  bun or hot dog, each shorter; the last eats it. The save keeps every sausage's and bun's state, cooking, bites, kettle
  and spot (`KitchenValues` `l1007.sausages.s<i>.*`, `b<j>.*`, `hotdogs`); the hand's save keeps their places.
  *Not ported:* the rustle and chew sounds, the pack's and bag's opening and counts, the eating animation,
  sausages in the oven or air fryer (`src/cookstores.js`), the hot-dog score, putting a sausage back into its pack.
- **Smoke and sparks** (#2873, `grill_effects.py`, assets in `Generated/Outdoor/GrillEffects`). The web's six smoke
  sprites (a 4 s cycle rising 1.3 → 3.1 m and drifting 0.4 m, 0.3 → 1.1 m wide, opacity `k` 0.35 sin(pi p)) and
  `GRILL.sparks` sparks (a 1.2–2.7 s life, 1.6 m over the rim, spreading ±0.2 m) are one mesh of tiny quads per effect
  and kettle; the material's world position offset lays them out in the kettle's frame (a Local → World transform, so the
  patio kettle's smoke turns with the piece) and faces them to the camera. The tick writes `k` and the top's height into
  their custom primitive data and hides them at `k <= 0.01`. #2952: the smoke is lit translucency with a share of the
  web's unlit grey as emission (`SMOKE_GLOW`, *guess*); the sparks are round, hot at birth and cooling along their rise
  (`SPARK_GLOW`, `SPARK_COOL`, *guess*) where the web draws flat squares. The web bodies are hashed (`python3
  grill_effects.py --check`).
- **Sounds** (#2873, `grill_audio.py`, `Generated/Outdoor/GrillAudio`): `src/audio.js` `ignite` when lit, the `fire`
  roar (a seamless loop attached to the kettle, faded in and out over 1.5 s), a `crackle` every 0.15–0.6 s while it
  burns (one of six seeded draws) and `lid`'s clack when put out, with the Effects class and the storage attenuation
  (the web's `out()`).
- **The caught fish** (#2873, `river_fishing_keep.py`): a kept catch not bitten into, E on a kettle, goes across its grate
  (`CaughtFish.intoGrill`), lit or not ("Tänd grillen så grillas fisken"); the whole chicken there says "Kycklingen tar
  hela grillen", another catch "Det ligger redan en fisk på grillen". It rides the kettle, cooks while that kettle burns
  at `cookRate('caughtFish', 'grill')` (read from `src/config.js`), keeps the lid open (`HasFish`) and makes the chicken
  wait ("Ta av fisken först – kycklingen behöver hela grillen", `BP_LundenOven`; the text is the web's `src/main.js`,
  not yet in the export). Taken off cooked and not burnt it is the fish quest's cook. Saved as
  `fishing.kept.<n>.grill` (1 the courtyard's, 2 the patio's).
- **The food's smoke and sizzle** (#2873, `grill_food_effects.py`, the web bodies hashed: `python3 grill_food_effects.py
  --check`). All three use the hob's `sizzle` (`BP_LundenHob` `SizzleSound`, `hob_audio.py`).
  - The whole chicken (`BP_LundenOven`): cooked on a burning grate it sizzles at the bird every 0.6–0.9 s
    (`ChickenSizzles`) and smokes: its clock `SmokeT` is held at `CHICKEN.smokeSeconds` and runs down away from a heat,
    so the smoke lingers about a minute after the grill (it follows a carried bird).
    - The smoke is the web's ten soft sprites (a 3 s cycle rising 0.12 → 0.87 m over the bird, 8 → 30 cm wide, opacity
      0.6 fade sin(pi k), `0xb9bcc0`). Unreal draws them as one quad mesh, `SM_LundenChickenSmoke`, laid out by the kettle
      smoke's material builder. Its unattached actor in the oven level is moved to the bird each tick, with the fade
      (`min(1, SmokeT / 4)`) as custom data 0. It shows only while the bird itself shows (not stowed), read through
      `build_curtains.py`'s `IsLampVisible`, so `build_curtains.py` runs before `build_oven.py` (as in the sync).
    - Not ported: a running kitchen hood pulling the smoke in (`drawn`). The fridge's "door shut" condition is also
      left out: the smoke stops once the bird is back at its home spot.
  - A caught fish (`river_fishing_keep.py`, `KeepSizzles`) sizzles every 0.7–1.1 s once it has cooked a second, on a lit
    grill or in the pan on the lit hob (one clock for all catches). It has no smoke, as on the web.
  - Sausages (`BP_LundenSausages`, `GrillSizzles`): while any sausage grills, one sizzle at that kettle's grate every
    0.9 s. They have no smoke, as on the web.

```text
run-python.ps1 tools/unreal-engine/python/import_world.py --zones gard-grill,l1007-sausages
run-python.ps1 tools/unreal-engine/python/build_grill.py         (before build_oven.py and build_hand.py; lock BP_LundenGrill, M_LundenGrill*)
run-python.ps1 tools/unreal-engine/python/build_river_fishing.py (the caught fish on the grate; after build_grill.py)
run-python.ps1 tools/unreal-engine/python/build_oven.py          (after build_curtains.py; lock BP_LundenOven, M_LundenOvenLamp)
run-python.ps1 tools/unreal-engine/python/build_sausages.py      (after build_grill.py and build_oven.py, before build_hand.py)
run-python.ps1 tools/unreal-engine/python/build_hand.py          (lock BPC_LundenHand and WBP_LundenInventory)
run-python.ps1 tools/unreal-engine/python/compose_world.py       (lock L_Lunden.umap)
copy tools\unreal-engine\tests\test_grill.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_grill
copy tools\unreal-engine\tests\test_sausages.py unreal\Lunden\Content\Python\   (the sausages, #2873)
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_sausages
```

Results: [docs/verification/2873/](../verification/2873/README.md).

Results: [docs/verification/2641/](../verification/2641/README.md).

## Seasons (#2295)

The web shows the Christmas tree only from `XMAS_TREE.season.from` to `.to`, inclusive across the new year (1 Dec –
6 Jan; `src/christmas.js` `inChristmas`). This is the minimal part of G20 (Later in the
[porting plan](unreal-inventory.md)): what the web hides out of season is hidden in Unreal too. #2295 owns
`/Game/Lunden/Seasons/`, `build_seasons.py`, `tests/test_seasons.py`, `tests/season-dates.json`,
`tests/season-rule.test.mjs`, `tests/capture_seasons.py` and the `Seasons` row of `player-extensions.json`.
#2387 added the patio cushions to the same data, rule and tests, #2406 the patio beers with their clock hours and
#2445 the snowman.

- **Data.** The exporter marks the tree `extras.seasonal = {what, from, to}` from `src/config.js`. It uses the web's
  `christmasCoverage` at the exported poses, including supported furniture and loose items. At the default position
  it marks the armchair, ottoman, floor lamp and tray table with the complementary window (7 Jan – 30 Nov).
  `import_world.py` (`season_tags`) tags each root and its descendants with `seasonal`, the window name
  (`season:christmas` or `season:outsideChristmas`) and its inclusive start/end (month × 100 + day). The separate point-light actors for the floor lamp and
  the tree receive their furniture's tags when `build_lighting.py` generates `Level_lighting`.
- **Patio cushions (#2387).** The web puts the patio sofa's decorative cushions out in `src/patio.js`
  `cushionsOut`'s months (the parasol's, April to September) and lays them in the cushion box otherwise. The exporter
  turns those months into one window (`patioCushionWindow`: 1 Apr – 30 Sep, `season:patioCushions`) on the cushion
  part node only, so the all-year sofa stays. `season_tags` already reads a part's own extras. The cushions in the
  closed box are never exported, because the web draws them only with the lid open. *Not ported:* the web also takes
  the cushions in under rain clouds (`overcast` > 0.6), which a date window cannot carry; that is weather (#2331).
  [Verification](../verification/2387/README.md).
- **Patio beers (#2406).** The web stands two pints on the slat table in `src/patio.js` `beersOut`'s months and clock
  hours (June to August, from 12:00 until 23:00; `PATIO.beerMonths`, `beerHours`). The web's scene hides the group until
  `Patio.update` shows it, so the exporter shows it after the furniture ids are set and exports each glass's glass,
  bottom, beer and foam as parts of the table, after the table's own two parts (whose ids stay). `patioBeerWindow` turns
  `beersOut` into the date window 1 Jun – 31 Aug plus `hours: [12, 23]` (half-open; `season:patioBeers`,
  `seasonHourFrom:12`, `seasonHourTo:23`), and every node of the group carries it, since a part's `parent` names the
  table. `measurements.json` `furnishing.patioBeers` holds each glass's base and mesh centres for `test_furnishing`.
  A partial export without `l1007-uteplats` (such as `--zones l1007`) leaves `furnishing.patioBeers` out (#2468); a
  table exported with fewer than its whole pints still fails the export.
  *Not ported:* the rising bubbles, a web animation whose instance matrices are unset at export.
- **Snowman (#2445).** The web stands a snowman on the lawn just beyond the patio hedge's gap (`PATIO.snowman`,
  1.4, 18.4, facing the house) in `src/patio.js` `snowmanOut`'s months (December to February), whatever the weather:
  it also stands with `?snow=0`, so the date window is its whole rule. The exporter builds the web's own `Patio` (as
  `main.js` does) as a loose furniture node `furn_snowman_…` with its parts (`source` `src/config.js#PATIO.snowman`).
  It stands 0.4 m south of `l1007-uteplats`'s box, but belongs to the patio module and the courtyard zone takes no
  furniture, so the loose object's own `zone` places it in `l1007-uteplats`. `patioSnowmanWindow` turns the months
  into 1 Dec – 29 Feb (`season:snowman`, wrapping the new year like the tree's; 28 February is inside in a common year)
  on the root; `season_tags` gives the parts the same tags. `measurements.json` `furnishing.snowman` holds its id,
  origin and window for `test_furnishing`. *Not ported:* the web's snowman has no collision; in Unreal its actors keep
  the collision every seasonal actor gets in season.
- **Rule, in one place.** `BPC_LundenSeasons` (ActorComponent, built by `build_seasons.py`) has `InSeason(Year, Month,
  Day, From, To)`: key = month × 100 + min(day, days in the month); inside when From ≤ key ≤ To, or for a window that
  wraps the new year (From > To) when key ≥ From or key ≤ To. `TagValue(Actor, Prefix)` reads a window tag.
  `ApplySeason(Year, Month, Day)` shows every `seasonal` actor with collision inside its window and hides it without
  collision outside it; an actor without readable window tags is left alone. An actor that also has hour tags is shown
  only while the component's `Hour` is inside them: `InHours(Hour, From, To)` is From ≤ Hour < To, or across midnight
  Hour ≥ From or Hour < To. The web compares its decimal hour with whole-hour edges, so the whole hour answers alike.
  A new seasonal item needs only the export's `seasonal` extras.
- **When.** BeginPlay runs `ApplyClock` on the normal `BP_LundenSky` date and hour. That actor publishes shared room time
  when the launcher supplies it and keeps its own clock in a standalone visit. A map without Sky uses the PC's local
  date and hour. The quarter-second `ClockTick` updates seasonal actors and vegetation only when the date or whole
  hour changes. A test call to `ApplySeason` stops the component clock (`ClockDriven` false) so its fixed date stays.
  Static editor captures use `CaptureSeasons.apply(date, hour)` to
  update foliage and actor visibility through the same date and hour rules while preserving collision (#2475).
  `hidden_at(hidden, date, hour)` can update timed actors between views.
  The component sits on `BP_LundenPlayerController` through `player-extensions.json` (row `Seasons`), so `L_Lunden` and
  the pilot map get it without opening a level. Tests call `ApplySeason` with a fixed date, or `ApplySeasonAt` with a
  date and hour (the test hooks).
- **Not ported (G20).** The web recalculates coverage when the player rearranges furniture. Unreal uses the poses at export. The kitchen calendar's
  date choice, sub-levels streamed in after BeginPlay (all are `always` today), the tree's animated light string and the rest of G20
  are not ported; New Year and its fireworks are #2709 ([New Year on the TVs](#new-year-on-the-tvs-flutes-and-fireworks-2359-2709)),
  Santa's Christmas Eve visit is #2710 ([Christmas Eve](#christmas-eve-santa-his-gifts-and-kalle-anka-2359-2710)).

Both season assets are committed (#2380): `MPC_LundenVegetation` (the `Month` the crowns, lawns and river read) and
`BPC_LundenSeasons`. `sync-import.ps1` runs `build_seasons.py` before the import, so a fresh checkout needs no manual
step. Rebuilding the season rule writes `BPC_LundenSeasons`. The builder validates an existing vegetation collection
and writes `MPC_LundenVegetation` only if it needs to create it.

```text
git lfs lock unreal/Lunden/Content/Lunden/Seasons/BPC_LundenSeasons.uasset
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_seasons.py [--force | --check]
THREE_DIR=<node_modules/three> node tools/unreal-engine/tests/season-rule.test.mjs [--export unreal/Lunden/Import]
copy tools\unreal-engine\tests\test_seasons.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_seasons
```

Results: [docs/verification/2295/](../verification/2295/README.md).

## Save file (#2288)

The web keeps the player's name (`lunden.name`), opaque id (`lunden.playerId`, a `crypto.randomUUID()`), look code
(`lunden.avatar`), settings and place (`src/resume.js`, `lunden.playerWorld`) in browser storage
([storage](storage.md#local-player-profiles-1515)). The Windows game keeps them in one versioned SaveGame slot,
`LundenSave`, written by the engine to `<user dir>\Saved\SaveGames\LundenSave.sav`. The launcher starts the game
with `-UserDir=%LOCALAPPDATA%\Lunden` (`Lunden-Test` for the test channel), so the file lives outside the
installation, is never part of a version tree and is kept by a default uninstall ([launcher](#windows-launcher-2249)).
In the editor it is `unreal/Lunden/Saved/SaveGames/LundenSave.sav`. #2288 owns `/Game/Lunden/Save/`, `build_save.py`,
`tests/test_save.py`, `tests/save-v0.sav` and the `Save` row of `player-extensions.json`.

- **`SG_LundenSave`** (SaveGame): `SaveVersion`, `PlayerName`, `PlayerId`, `LookCode`, `PlaceMap`, `PlaceLocation`
  (cm), `PlaceRotation` (the control rotation: pitch and yaw), `Settings` (string → string), `HomeTransforms`
  (level and item id → world transform), `HandItems` (level → item id), `InventorySlots` (place → item id)
  and `ActiveInventorySlot` (the selected place).
- **`BFL_LundenSave`** (function library) is the interface for other areas: #2286 uses `GetSetting(Key, Default) →
  Value, Found` and `SetSetting(Key, Value)`, #2291 `GetLookCode`/`SetLookCode`, #2292 `GetPlayerName`/`SetPlayerName`
  and `GetPlayerId`. Every call reads the slot and every setter writes it back at once, so callers keep no copy and
  never overwrite each other. `LoadSave()` always returns a save: a missing or unreadable slot becomes a new save with
  a new id, written at once. Settings are strings under keys the owning area chooses (for example
  `mouse.sensitivity`); convert numbers with the string conversion nodes. `NewPlayerId()` makes a lower-case
  8-4-4-4-12 id like the web's.
- **`BPC_LundenSave`** rides on `BP_LundenPlayerController` (`player-extensions.json` row `Save`). At BeginPlay it puts
  the possessed pawn back at the saved place and facing when the save was made on the same map (`K2_TeleportTo`, which
  refuses or nudges a spot that something now blocks; the body takes the yaw, the view pitch and yaw), retrying every
  `RetrySeconds` until a pawn is possessed. Then it saves the place every `SaveIntervalSeconds` (2 s, like the web's F5
  record) and at EndPlay. A save from another map (the pilot map, a test level) is not applied.
- **Versions and migration.** `SaveVersion` defaults to 0 on the class and a SaveGame stores only properties that
  differ from the defaults, so a file written before the field existed reads as 0. New saves get `CurrentVersion()`
  (3). `MigrateSave` brings an older save up one step at a time and `LoadSave` writes the result back. Version 1 added
  the player id, version 2 saved loose poses and one held item, and version 3 moves that held item into the first
  inventory place. `tests/save-v0.sav`, `tests/save-v1.sav` and `tests/save-v2.sav` preserve the old layouts. A new
  version adds a migration step and a frozen test file and keeps existing field names and
  types. A save from a newer build (after a
  launcher rollback) is read as far as this build knows it; fields it does not know are dropped at its next write.
- **Several players (#2624).** `SG_LundenPlayers` in the slot `LundenPlayers` is the web's `lunden.players.v1`: the
  active id, every id and name, `Legacy` (the first player, whose save keeps the slot `LundenSave`, as the web's legacy
  profile keeps its keys) and the settings, which every player shares as on the web. The other players' saves are
  `LundenSave-<id>`. `SlotName()` reads the list, so `LoadSave`, `WriteSave` and every getter and setter work on the
  active player. `LoadPlayers()` makes the list from the existing save on first use (its settings move into the list).
  `ListPlayers`, `SelectPlayer(Id)`, `CreatePlayer(Name)` (a name already there, any case, gives that player),
  `RemovePlayer(Id)` (not the active one; deletes its slot) and `SetPlayerName` (also renames in the list).
  `WBP_LundenPlayers` (`build_players.py`, `ui-extensions.json` row `Players`, "Byt spelare") lists up to 8 players;
  a switch or a new player restarts the map as that player, Ta bort asks for a second click. Unlike the web, the active
  player cannot be removed. `save_isolation.isolate()` moves every `Lunden*.sav` aside. `test_players` checks the list
  in the editor and the window in Play In Editor.
- **Loose items and hand (#2626).** On `L_Lunden`, the hand saves a placement or pickup immediately to the active
  player's slot. Taking a placed item keeps its saved world pose and records its exported item ID as held.
  Putting an item back at its authored anchor clears the saved pose. Once the interaction level is visible, the hand
  component restores moved items and attaches the held item to the new camera. Unrecognized IDs are skipped.
  A legacy profile starts with the authored placements and an empty hand.
- **Återställ hemmet (#2625).** The web's reset (`src/reset.js`, `RESET_KEEP`) as `BFL_LundenSave.ResetHome()`: the
  active player's slot becomes a new save with only `RESET_KEEP` in `build_save.py` (version, name, id, look code and
  the legacy settings field); everything else (place, moved things, hand and inventory, `KitchenValues` with coffee,
  plants and curtains) starts from the class defaults, so a field added later is reset unless it is listed there. The
  player's `RESET_SLOTS` (`LundenKlossar-<id>`, Lime's best score, as the web drops `lunden.gameBest.*`) are deleted.
  The player list with the shared settings, the bestiary slot and the other players' saves are not touched.
  `WBP_LundenReset` (`build_reset.py`, `ui-extensions.json` row `ResetHome`) asks first with the web's dialog text;
  Avbryt closes it. Återställ sends home every shared thing the room has as ours and away from home (#2616; the web's
  reload makes the room send home what a leaving player held), stops `BPC_LundenSave`'s timer and EndPlay save so the
  old place is not written back, resets and restarts the map, which starts at START. **Deviations:** a thing we put down
  in the shared world goes home for everybody (the web leaves it lying; here the restarted map would otherwise show it
  at home while the room has it lying), and the restarted map opens the start menu, where the web hides the menu and
  says "Hemmet är återställt". Build after `build_save.py` and `build_shared_things.py`, before `build_ui.py`.
  `test_reset` checks two players in the editor and the menu in PIE.
- **Doors, windows, fronts and lamps (#2840, `home_keep.py`).** `BP_LundenHomeKeep` stands once in `Level_l1007_interaction`
  and knows the level's interactables of kind move and switch and L1007's lamps. Its first step with the lighting level
  loaded restores the active player's save; afterwards it compares every 0.25 s and writes only what changed:
  `home.open.<id>` and `home.lamp.lamp:<id>` (on + 2 × (Dusk + 1), so a lamp put out by hand stays out until the next dusk or
  dawn, as keep.js `dark`). A restore sets the end pose at once and raises no event, so nothing sounds, is counted or is sent
  to the shared room; online the room's doors win when its welcome arrives. Not kept: taps (as the web), the patio's strings
  (they only follow the sky), the stairwell doors and the TV, computer and kitchen fan, which the web keeps. `test_home_keep` covers
  restart, two players and the reset ([pictures](../verification/2840/README.md)).
- **What the save covers (#2336).** Per player today: place, look, name, moved loose and stored things, the hand and
  inventory (#2626, #2614, #2615), coffee, plants, curtains, lifts and L1007's doors, windows, fronts, light switches and lamps (`KitchenValues`), the bestiary
  (`LundenBestiary-<id>` with its album photos `LundenBestiaryPhoto-<id>-<n>`, #2668) and Lime's best score (`LundenKlossar-<id>`). Settings are shared, as on the web. A ported feature
  with player state (the fridge #2814, life #2341–#2342, quests, score and statistics #2343, photos #2347) saves it in
  the active player's slot, or in a `<Name>-<id>` slot added to `RESET_SLOTS` when a reset drops it. The signed
  update 0.2.18 → 0.2.19 kept two players' homes, hands and inventories, and a reset left the other player alone
  ([#2841](../verification/2841/README.md)).

```text
git lfs lock unreal/Lunden/Content/Lunden/Save/SG_LundenSave.uasset
git lfs lock unreal/Lunden/Content/Lunden/Save/SG_LundenPlayers.uasset
git lfs lock unreal/Lunden/Content/Lunden/Save/BFL_LundenSave.uasset
git lfs lock unreal/Lunden/Content/Lunden/Save/BPC_LundenSave.uasset
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_save.py [--force | --check]
copy tools\unreal-engine\tests\test_save.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_save
```

`build_save.py --v0-fixture <file>` rewrites the version-0 fixture; do that only to repair it, since its value is that
it stays frozen. Verified (2026-11-21): PIE restart within 0.000 cm and 0.000°, the v0 migration, a packaged Shipping
restart that restored a place edited into the file, and the file unchanged across a signed launcher update
(0.1.1 → 0.1.2, test channel) and a default uninstall. A Shipping game ignores a map given on its command line
(`UE_ALLOW_MAP_OVERRIDE_IN_SHIPPING`); packaged tests set `GameDefaultMap` instead. Results:
[docs/verification/2288/](../verification/2288/README.md).

**Tests and the slot (#2311).** A PIE test on `L_Lunden` that left `LundenSave.sav` behind made the next test start at
the saved place instead of START. Every PIE test except `test_save.py` therefore calls `save_isolation.isolate()` just
before `editor_request_begin_play()`: an existing `Saved/SaveGames/LundenSave.sav` is moved to
`LundenSave.sav.before-test`. Its latent command's `finally` ends play and then
`yield from save_isolation.restore_after_play(...)`: it waits until the game world is gone (EndPlay writes the slot one
last time), deletes the test's file and puts the moved file back, also after a failure. A `.before-test` file left by
an editor that stopped mid-test is kept as the user's file at the next start. The tests import the module from
`tools/unreal-engine/tests/` through `sys.path` (only the `test_*.py` file is copied into `Content/Python/`);
`python3 tools/unreal-engine/tests/save_isolation_test.py` checks the file handling. `test_save.py` keeps its own
handling and still rewrites the slot on purpose. The game's save behaviour is unchanged.

## Own statistics and medals (#2644)

The web keeps the visitor's counters and medal levels in `lunden.stats` (`src/stats.js`, `src/medals.js`,
`src/medalcatalog.js`). `build_stats.py` ports the part the Windows game can count today. It owns
`/Game/Lunden/Stats/`, `tools/unreal-engine/stats-contract.mjs` and its JSON, `tests/test_stats.py`,
`tests/stats-web.cjs` and the `Stats` rows of `player-extensions.json` and `ui-extensions.json`.

- **Contract.** `node tools/unreal-engine/stats-contract.mjs` writes `stats-contract.json` from the web: all 40 medals with
  counter, name, unit, secret flag and the counter value of each of the ten levels (`thresholdOf`, checked against
  `levelOf`), the ported stat rows (labels from `statRows` without the emoji, in the web's order, with `format`
  `count` or `time`, `optional` when the web shows the row only above zero, and a `sub` counter after the value: the steps'
  `metres`, and #2876's `cucumberSlices` and `dishwasher`, `optional` as the web shows them only above zero), the
  movement rules (#2876: `teleport`, `strideWalk`, `strideRun`, `levelSwitch`, `aloftMargin`) and the short Swedish
  months. `--check` fails when `src/medalcatalog.js`, `src/stats.js` or the counting lines in `src/main.js`,
  `src/player.js`, `src/cooking.js`, `src/config.js`, `src/dishes.js`, `src/dishwasher.js` and `src/waste.js` changed.
- **Counting.** `BPC_LundenStats` (controller row `Stats`) spawns `BP_LundenStatsListener`, a child of
  `BP_LundenInteractionListener` (#2312). On a real change to open it raises the counter in `CounterOf`, which the builder
  writes from `measurements.json` with the web's rules: a door that opens counts in `doors` (`useDoor`; the visited
  flats' doors use `visitUse` and count nothing, the garage door is opened by its buttons), a room switch turned on in
  `lights`, a tap turned on in `taps`, the fridge or freezer in `fridge`, and every other cupboard, drawer and window
  sash in `cabinets` (the web's `Openable` kind `cabinet`, no row and no medal). Closing, or asking for the state an
  interactable already has, counts nothing. A door state applied from the shared room (`BPC_LundenSharedRoom.ApplyingDoors`)
  is another player's use and is not counted, as the web's door sync never calls `useDoor`. `test_stats` checks it through
  the players bridge's file exchange (#2878): a room snapshot that opens a door counts nothing, A's own opening in the
  room counts and is sent, and the room's 2 s re-apply of that answer adds nothing.
- **Walking, stairs, time and rest (#2876).** The component's Tick runs `Track(Delta)` for the local controller. `Locate`
  takes the pawn's feet (`BPC_LundenStepSurface.FeetLocation`) and the flat distance since the last tick. `Walk` is the
  web's `footsteps()`: on the ground (`IsMovingOnGround`) and at most `teleport` (0.5 m) in one tick, the metres grow and
  every `strideWalk` (0.62 m; `strideRun` 0.95 m when the pawn is faster than halfway between walking and running, an
  *assumption* for `player.sprinting`) is a step. The web's frame is at most 0.05 s (`Math.min(raw, 0.05)`), so its walk
  never nears 0.5 m in one; Unreal moves the pawn through a whole long tick (a PIE or loading hitch), so `Walk(Delta)` also
  counts a tick that moves no further than the pawn's own speed × Delta × `HITCH_SLACK` (1.5, an *assumption*). A
  teleport has no speed of its own and still counts nothing (the flaky "walking counts metres" of #2876). `Home` is `src/main.js` `lvl`: inside the flat's plan box and below
  `unitTop - aloftMargin` the level is Övre plan from `levelSwitch` (1.6 m) over Entréplan's floor, else -1; a change
  between the flat's two levels counts `stairs`, and the time in the flat counts `seconds` (the menu pauses the game,
  as the web's `active()` stops the clock). `Watch` counts `lay` when `BPC_LundenRest.Spot` turns to a lie spot and
  `sat` for a seat, but nothing on a playground swing (the export's `outdoor.type` `swing`; their names are in
  `SwingSeats`). Steps, whole metres and whole seconds are written by `Flush()` every 2 s, as the web saves every 2 s.
  The rows show "Steg   N  ·  M m", "Trappturer", "Tid i lägenheten" in `fmtTime` ("m:ss", "h h m min"), "Satt ner",
  "Lagt sig", and "Tvättat händerna" (`handwash`, #2653) and "Vardagsuppdrag klara" (`tasks`, #2645) once above zero.
- **Household (#2876).** The features count their own uses through `build_stats.count_function` (a `CountStat(Key,
  Amount)` function in their Blueprint that calls `Bump` on the local controller's component, as the web's `life.bump`):
  `BPC_LundenDishes.Finish` counts `washed`, `BP_LundenDishwasher.Finish` `dishwasher`, `BP_LundenWaste.UseWaste`'s
  drop-off `rubbishOut`, `BP_LundenSandwich` `cucumberSlices` per cucumber slice and `sandwiches` when the last bite eats
  up a sandwich with cheese or cucumber on it (butter alone counts nothing, as `cooking.js`). The rows are "Mackor   N"
  ("  ·  N gurkskivor" above zero), "Diskat för hand   N" ("  ·  N omgångar i diskmaskinen" above zero) and "Soppåsar
  utburna" above zero. `test_dishes`, `test_waste` and `test_sandwich` check their counters; `test_stats` the dishwasher,
  the sandwich and the rows.
- **Kitchen and ducks (#2876).** The oven's and the microwave's doors (storage `ugnen`, `mikron`; the web's
  `ApplianceDoor`, kind `appliance`) count in `appliances` through `CounterOf` instead of `cabinets`, and
  `BP_LundenHob.UseHob` counts `appliances` when it switches the hob on (off counts nothing, as `main.js`).
  `BP_LundenCoffee.TickBrew` counts `brews` when a jug is done (`mocca.onBrewed`) and `BP_LundenTurbo.StartTurbo` counts
  `turbo` (`turbo.onStart`); `duckFeeds` was already counted by the ducks (#2939). The rows are "Matade ankor" (above zero,
  first), "Ugn/mikro öppnad" and "Kaffeturbo" after "Kylskåpet öppnat", and "Kannor kaffe bryggda" after "Lampor tända".
  `test_stats` opens and shuts the oven, switches the hob on and off, finishes a jug, starts a turbo and checks the rows.
  The rows no longer fit the card, so they scroll (`RowScroll`, like the medals' `MedalScroll`) and a long row wraps; an
  older `WBP_LundenStats` without `RowScroll` makes `build_stats.py` stop and ask for the asset to be deleted and built
  anew, and then `build_menu_views.py` gives it the menu's look again.
- **Window coverings (#2876).** The window-covering controller counts the first change in position of each new
  accepted press, as `src/blinds.js` counts the first movement of an opened covering. A held key's repeated events,
  scripted placement and loading a pose leave the counters alone. The always-visible "Gardiner dragna" row adds
  `blinds` and `curtains` (`test_window_coverings`).
- **Vacuum (#2900).** `BP_LundenMess.Sweep` counts the running handheld vacuum's 3D nozzle travel, capped at 3 m/s
  and multiplied by a 0.25 m sweep width (`src/vacuum.js`). It measures area even over clean ground and when the bin is
  full. `FlushVacuum` writes the whole m² for the Dammsugarkung medal and leaderboard with the remaining fraction in
  the player's stats slot. The optional "Dammsugit" row includes the fraction and shows one decimal. `RoomCheck`
  counts `cleanRoom` once when a room the vacuum has taken dirt from has no spots left (`test_mess`).
- **Saving.** `Bump(Key, Amount)` reads the active player's slot `LundenStats-<player id as GUID digits>`
  (`SG_LundenStats`: `Counters`, `MedalLevels`, `MedalDates`), raises the counter, records each medal level the new
  value reaches with the day ("6 dec. 2026", as `src/medals.js` shows it) and writes the slot at once. Every player has
  their own slot; a profile switch restarts the map as that player. Återställ hemmet keeps the slot, as `RESET_KEEP`
  keeps `lunden.stats`.
- **Server medals (#2877).** With the launcher's `-LundenBoardsBridge=<dir>` the component's Tick (`SyncBoards`) writes
  `sync-<guid>.csv` (string table `ST_LundenStatsBoards`) 2 s after play starts and then every 60 s: `sync`, the player id
  (GUID digits, the board row's id), the player's name and look code, and every `boardCounters` counter (the contract's
  `src/boardcatalog.js` `COUNTERS` keys) above zero, as `key=value;`. The launcher's `BoardsBridge.Sync` posts them to
  `/boards` as `src/boards.js` `body()` does, or only `{ id, restore: true }` when there are none yet (`restore()`, reads
  only), and answers `result-<guid>.csv` with `ok\t<medal>:<level>:<day>;…` from the Worker's `m` (the day of the top level,
  as `src/medals.js` shows it), or `unavailable`. `PollSync` reads it (8 s at most) and `TakeMedals` merges it as
  `mergeServer`: a known medal's level only rises, with the server's day, and the slot is written. A reinstalled game
  gets its levels back on the first sync. The Unreal player id is its own board row: the web's `lunden.playerId` is a
  different identity, so web and Windows progress are separate rows, as two devices on the web are.
  As the game quits (EndPlay while the player who started is still active, so not on a player switch) the component
  flushes and writes a last `sync-<guid>.csv`, the web's `sendBeacon` on `pagehide`; the launcher's
  `BoardsBridge.DisposeAsync`, which runs after the game has exited, still posts it (6 s at most).
  `RemovePlayer` (`build_save.py` `REMOVE_SLOTS`) deletes the removed player's `LundenStats-<id>`, `LundenTasks-<id>`,
  `LundenKlossar-<id>` and `LundenArcade-<id>` slots (#2877; the web keeps its game best for the device, Unreal per player).
- **The spinning medal (#2877, `medal_pop.py`).** A level that `Bump` reaches while playing goes into a queue
  (`QueuePop`, at most 6). `TickPop` shows the next one when the game is not paused and no cursor shows (no menu or window,
  as the web's `canShow`), as `WBP_LundenMedalPop`, the web's `#medal-pop`: a dark rounded box in the middle with a gold
  disc that turns 1440° about its upright axis over 2.6 s (an ease-out cubic for the web's cubic-bezier, drawn as the
  disc's width), "NIVÅ n" and the name, scaled in and faded out as `medal-in`, with `sfx.medal` baked with the web's
  numbers (`SW_LundenMedal`, in 2D). One that loses the screen goes back to the head of the queue. Levels from the server
  (`TakeMedals`) never spin. The disc shows the level's number, not the medal's emoji (the UI font has none). There is no
  bonus line, because Unreal has no score. A seventh queued level is dropped; the web puts it on the badge line.
- **Window.** Meny → **Statistik** (`WBP_LundenStats`) shows the ported rows and the medal list in the web grid's order
  (unlocked with level and day, then locked with "have / next unit", secrets last as "???"), and "N av 40 medaljer".
  Esc or Stäng closes it.
- **Not yet (deviations).** Only the rows above are counted; the web's other rows (cats, food, weather, rooms, falls,
  curtains, vacuuming …; the list is on #2876)
  are not shown until their events are ported. Up to 2 s of walking and time since the last `Flush` is lost at a
  player switch (quitting flushes them); the metres row shows whole metres (the web rounds). The time in a visited flat, the stairwell or the
  playroom counts nothing (the web counts the playroom). No emoji (the UI font has none), no
  progress bar and no bonus points (the Windows game has no score yet; #3160). A removed player's board row
  stays on the server, as on the web.

```text
node tools/unreal-engine/stats-contract.mjs [--check]
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_stats.py [--force | --check]
then build_player.py and build_ui.py (twice), which add the Stats rows
copy tools\unreal-engine\tests\test_stats.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_stats -WithRhi -ExtraArgs "-LundenBoardsBridge=<empty dir>"   (#2877: the test plays the launcher there)
dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~BoardsBridge   (#2877: sync and restore against a local Worker)
tools/browsertest.sh node tools/unreal-engine/tests/stats-web.cjs http://localhost:PORT OUT   (the web half)
```

## Daily everyday tasks (#2645)

The web's daily tasks (`src/tasks.js` `TasksManager`, the note in the cup cabinet and its panel `#task-note`) keep their
day, selection, goals, receipts and bonus in `lunden.stats` (`src/stats.js` `awardTask`, `keepTaskDay`). `build_tasks.py`
ports the day, the selection and the goal and reward rules for the active local player. It owns `/Game/Lunden/Tasks/`,
`tools/unreal-engine/tasks-contract.mjs` and its JSON, `tests/test_tasks.py`, `tests/tasks-web.cjs` and the `Tasks` rows of
`player-extensions.json` and `ui-extensions.json`; since #2646 also `tests/test_chores.py`, `tests/test_chores_live.py`,
`tests/chores-web-client.mjs` and the chore rows of the launcher's `SharedRoom` (`SharedChoresTests`).

- **Contract.** `node tools/unreal-engine/tasks-contract.mjs` writes `tasks-contract.json`: the seven task definitions
  (title, hidden, goals, hint), `SCORE.tasks` first / repeat rewards, `SCORE.taskDayBonus`, `TASK_POOL.active`, the panel's
  title and intro, the goals Unreal registers (`signals`, each with the web line it stands for) and the goals still
  waiting for their flow (`waiting`). `--check` fails when `src/tasks.js` or the contract script changed.
- **Day and selection.** `BPC_LundenTasks` (controller row `Tasks`) keeps the record in the per-player slot
  `LundenTasks-<player id as GUID digits>` (`SG_LundenTasks`: `Day`, `Selected`, `Goals`, `Done`, `Points`, `Counts`,
  `BonusDays`, `BonusPoints`). `LoadTasks()` starts a new day when the local calendar day (`Today()`, YYYY-MM-DD as
  `localDay`) differs from the record's: today's goals, done tasks and points are cleared, the visible tasks are shuffled
  (Fisher-Yates, as `ensureDay`) and the first three kept, and the record is written at once. The game does this at
  BeginPlay, so the day's set is fixed before anything else happens. Återställ hemmet keeps the slot, as `RESET_KEEP`
  keeps `lunden.stats`.
- **Goals.** `CompleteGoal(Task, Goal)` registers a goal of a selected, unfinished task once and returns whether it
  changed anything. The last goal finishes the task: it pays `first` the first time ever and `again` after that (by
  `Counts`, as `taskReward`), raises `Counts` and the statistics counter `tasks` (`BPC_LundenStats.Bump`, the medal
  Städhjälte), and when all three selected tasks are done it records the day's bonus once (`addTaskDayBonus`).
- **Ported signals.** Every 0.2 s (*assumption*) `Watch()` looks at `BPC_LundenRest.Spot`: a rest that begins on a lie spot
  of a bed (`furn_bed_`, `furn_bunk_`, `furn_daybed_`; the builder refuses a lie spot on any other piece) completes
  `makeBed.rest`, as `src/bedcare.js` emits `bedRumpled`. Making a rumpled bed with E completes `makeBed.bed`
  (`BPC_LundenBedCare.Finish`, #2652, the web's `bedMade`), so "Bädda efter vilan" is done with ordinary input alone.
  Since #2651 a wash at the kitchen tap completes `washDish.wash` and `resetKitchen.dishes`
  ([washing up](#washing-up-by-hand-2651)). Since #2899 the hall's jacket and shoes complete `tidyHall.hallJacket` and
  `tidyHall.hallShoes` ([the hall](#the-halls-jacket-and-shoes-2899)). Since #2900 the running vacuum completes
  `snackClean.crumbs` and since #2901 a wipe on a kitchen worktop completes `resetKitchen.wipe`
  ([crumbs and the dishcloth](#crumbs-dust-and-the-stick-vacuum-2900)). Since #2916 the sandwich completes
  `makeSandwich.prep` and `makeSandwich.eat` ([the sandwich](#the-sandwich-2916)). All other goals wait for their flows:
  the dishwasher, the rubbish and the grilled chicken.
  To add a task later, its ported flow calls `CompleteGoal` with the web's task and goal ids
  and moves its goal from `waiting` to `signals` in the contract.
- **Window.** Meny → **Vardagsuppdrag** (`WBP_LundenTasks`) shows the panel's title and intro, "Dagens uppdrag · day"
  (with "· N tillgängliga" when fewer than three), "Alla uppdrag avklarade · +15" once the bonus is paid, and the
  selected tasks in definition order: "title · +points", "Utfört" when done, each goal as `[x]` or `[  ]`, and "Tips: …"
  while not done and the tips are on. Esc, E or Stäng closes it. Showing it reads the list (`Read`, below).
- **The note in the cup cabinet (#2888).** `BP_LundenTaskNote` (built by `build_tasks.py`, an interaction listener) carries
  `WBP_LundenTaskCard` as a world-space widget, the web's `build3DCard` canvas: "DAGENS UPPDRAG", the day (or "Alla uppdrag
  avklarade · +N"), each selected task as "title · +points" ("   Utfört" when done) with its goals as `[x]` / `[  ]`. It
  redraws when `BPC_LundenTasks.Revision` (raised by every `Store`) changed, looked at every 0.5 s (*assumption*).
  `build_task_note.py` (sync-import, after `build_coffee.py`; `--check`) puts it, a use target and a Visibility pick box
  into the generated coffee level, attached to "Coffee cupboard door" so they swing with it: `TASK_NOTE.inset` off the
  door's inner face, `height` of the door's height above its foot, `across` of its width from the hinge, rolled `tilt`
  (all from `tasks-contract.json` `note`). Shut, the door's grip box stands in front of the note, so E opens the cabinet
  (the web's blocked "Öppna skåpet"); open, E on the note opens `WBP_LundenTasks` with `FromNote`: over the running game,
  with the cursor and the keys (`SetInputMode_UIOnlyEx`), and closing gives the game back. A held E's key repeats do not
  close it. Because `build_coffee.py` keeps the coffee level's hash in its stamp, `build_task_note.py` writes the new hash
  there after placing the note, so the next sync does not copy the level afresh.
- **Tips På/Av (#2888).** The row "Tips:" and a button På (blue) / Av (`ToggleHints` → `SetHints`, `HintsOn`): the web's
  `lunden.taskHints`, per player, kept in the record (`HintsOff`; a record from before has the tips on).
- **Hidden tasks (#2888).** `Read()` is `TasksManager.read`: the hidden tasks without a discovery event (today the hall,
  `tidyHall`) join the known ones (`Shown`, kept across days). `Discover(Id)` is `discover(id)` for a task with its own
  event (the chicken, `chickenPanRefused` / a chicken placed on the grill), for the flow that ports it. Today's set never
  changes; a later day's selection (and `Choose`) takes the visible and the known tasks.
- **Hidden quests (#2699).** The web's secret quests (`tasks.secretQuests`: today only the fishing quest, `src/fishquest.js`)
  live in the statistics record (`stats.fishQuestSteps`). `fish_quest.py` keeps them in the same per-player statistics
  slot: `SG_LundenStats.Counters` `fishQuest.<step>` = 1 and `fishQuest.t` = the completion day as YYYYMMDD (the web
  keeps a time; only "> 0" is read), each written through `BPC_LundenStats.Bump`, which saves at once. `QuestStep(Step)`
  is `FishQuest.step`: an unknown or reached step, or one whose earlier required steps are missing, changes nothing; the last
  required step completes the quest once. `QuestCard()` puts the completed quest's card on top of `Describe`'s list:
  "Hemligt uppdrag: Fiskelycka · +150      Utfört", each step as `[x]` / `[  ]` and "(frivilligt)" on the optional one.
  Återställ hemmet keeps it, as `RESET_KEEP` keeps `lunden.stats`.
- **The chicken's discovery and the pling (#2888).** `BP_LundenOven.DiscoverChicken` calls `Discover("grillChicken")`
  when the chicken is refused at the pan on the hob (`chickenPanRefused`) and when it is laid on a kettle's grate
  (`chickenPlaced` on a grill). When one of the player's own tasks is done, `Register` plays `tasks_audio.py`'s
  `SW_LundenTaskPling` in 2D (`src/tasks.js` `triggerTaskComplete`: `sfx.pling(null, 1.2)`, four sine tones baked with
  the web's numbers) and counts it in `Plings`. A task done wholly by the others plays nothing, as on the web.
  The chicken task's goals come from the oven too (`ChickenGoal`, `src/tasks.js` `handleEvent`): a kettle lit
  (`grillLit`: `fire`, a grill already burning when the grills are first seen after a restart is no new lighting), the
  raw bird laid on a grate (`fire` and `place`; `ChickenGrillPlaced`, saved, is the web's `placedBird`) and that bird
  taken off its grate golden, cooked and not burnt (`golden`).
- **The chicken task starts over (#3157).** As the web's `failChickenCycle` and `renewForTask`: when the task's placed
  bird burns on its grate (`ChickenGrillPlaced`, `chickenBurnt`), or a bird that is not raw is laid on a burning grill or
  tried at the pan, `BP_LundenOven.FailChicken` calls `BPC_LundenTasks.RestartTask("grillChicken")`. A chosen, unfinished
  task loses today's goals (its own and the others'), the oven says `tasks-contract.json` `chicken.retry` ("Kycklingen blev
  inte gyllene. Du får en ny rå kyckling att försöka med.") and the bird is raw again at home: from the hand the hand takes
  it home (`UseOven` `PutBack`), from the grate `RenewChicken` moves it to the home `CacheChickenHome` noted when the oven
  first found it and drops its place from the hand's save. A done or unchosen task changes nothing, so the bird burns or
  lies on as before. Deviations: the web fails a placed bird that burns anywhere, Unreal only on the grate (taken off,
  it is no longer the placed bird); and when the hand had already put the bird at a saved place before the oven's level
  streamed in, its home is unknown and the burnt bird is renewed raw where it lies.
- **Not yet (deviations).** The web's `available` check for the hall is the record's `HallTidy` (#2899). Reading the note plays the web's `sfx.paper` at it (#2888: `SW_LundenTaskPaper`, one seeded draw of its rustles, with the
  storage attenuation; `BP_LundenTaskNote.Papers` counts it). The note is drawn unlit in the
  ordinary UI font, not the web's handwriting. No emoji or ☐/☑ glyphs (the UI font has none), no paper badge when a task is done, no score
  (the Windows game has none yet; `Points` and `BonusPoints` are kept for it), no statistics row "Vardagsuppdrag klara"
  in Statistik. The game's day rolls over at the next `LoadTasks` (the window, a goal or a restart), not at midnight
  while it stands still. `Choose(Ids)` (today's set from outside, accepted only before the day's first goal) lets the
  tests fix the set the web would pick at random.
- **Shared with the other players (#2646).** The web's #1976 (`src/choresync.js`, room `cloudflare/chores.js`, main.js
  `ghosts.onChores`, `TasksManager.completeGoal(task, goal, by)`; [storage](storage.md#shared-chores-everybody-who-helped-is-paid-1976)).
  `Register(Task, Goal, Mine, Name, Tell)` is `completeGoal`: `CompleteGoal` is our own hands (by null) and tells the room
  `shared\tch\tg\t<key>\t<day>\t<task>\t<goal>` while connected; `CompleteShared(Task, Goal, Mine, Name)` is the room's
  word (by true or the helper's name). Another player's goal counts for our same task (if it is selected today and not
  done) and is kept in the record's `Shared`; when the last goal falls into place we are paid only if one goal was our
  own, otherwise the task is done for nothing (`Points` 0, not counted, no statistics, and that day's bonus is not paid,
  as `taskPaid` blocks `addTaskDayBonus`). A goal is never paid twice. The helper key (`lunden.helperKey`) is 16 random
  hex digits made once in the record (`HelperKey`, per profile), so a Windows player is one identity across restarts.
  The launcher's `SharedRoom` sends `{t:'ch', k:'hi'|'g', …}` (goals at least 250 ms apart: the room drops one within
  0.8 × `CHORE_SYNC.every`) and writes `ch <welcomes>` and one `cg <rev> <day> <task> <goal> <mine> <name>` row per goal
  the room told of since the welcome (its `L` list after our `hi`, then each `g`; a goal is noted once, at most 600).
  `SyncShared` (0.2 s) reads them from `BPC_LundenSharedRoom`: a new `ch` value (or the first after a restart) is a new
  connection, so `Hello` says `hi` and re-sends today's own goals, as the web's welcome does; each new `cg` row of today
  goes to `CompleteShared`, rows of another day are skipped. Offline nothing is sent: the next welcome re-sends.
  The room keeps the helpers in memory only, as on the web. A task done by others shows "+0 · Utfört" in the window, as
  the web's card does.
- **Badges of the room's word (#2919).** As main.js does, `CompleteShared` with another player's new goal shows
  "<namn> hjälpte till med ett uppdrag" ("En annan spelare" without a name), and a task the others finished alone first shows
  "\"<titel>\" blev klart av de andra – inga poäng den här gången" (`tasks.onDoneByOthers`); repeats and our own goals
  show nothing. `Notice(Words)` puts the line on the web's badge (`WBP_LundenBasketBadge`, built by `build_basketball.py`,
  which therefore runs first) for `stats.js`'s 2.6 s in real time, at most four lines (the same text restarts its time), and
  keeps it in `Said` for the tests; `ShowBadge()` drops the lines whose time is up (looked at every 0.2 s, *assumption*).
  The texts, time and line count are in `tasks-contract.json` `shared` (checked against `src/main.js` and `src/stats.js`).
  *Deviation:* the lines stand in one warm box under each other (the basketball badge's look), not as separate pills.
  Checks: `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~Chore` (wire unit test; a local Worker with a web
  player from `tests/chores-web-client.mjs`, which runs the web's own `choresync.js`, `completeGoal` and `onChores` read
  from their source), `tests/test_chores.py` (PIE: injected rows, a real rest and E, and #2919's badges) and the opt-in live test
  `WindowsGameAndWebShareTheChoresLive` (`LUNDEN_TEST_UE_EDITOR` + `LUNDEN_TEST_CHORES_LIVE=1`: the real game in PIE,
  `tests/test_chores_live.py`, and the web player in one local Worker). [Verification](../verification/2646/README.md).

```text
node tools/unreal-engine/tasks-contract.mjs [--check]
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_tasks.py [--force | --check]
then build_player.py and build_ui.py (twice), which add the Tasks rows
(#2888: an older WBP_LundenTasks without the tips button must be deleted first; the builder says so)
run-python.ps1 tools/unreal-engine/python/build_task_note.py [--check]   (the note in the coffee level; sync-import runs it)
copy tools\unreal-engine\tests\test_tasks.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_tasks -WithRhi
tools/browsertest.sh node tools/unreal-engine/tests/tasks-web.cjs http://localhost:PORT OUT   (the web half)
copy tools\unreal-engine\tests\test_chores.py unreal\Lunden\Content\Python\   (#2646, untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_chores -WithRhi
dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~Chore   (+ LUNDEN_TEST_UE_EDITOR, LUNDEN_TEST_CHORES_LIVE=1: live)
```

## Rubbish: the bins under the sink, the tied bag and the drop-off (#2898)

The web sorts rubbish into three bins under the sink (`src/waste.js`, `src/cooking.js` `throwAway`, `src/stores.js`
`sinkBins` / `binsFood` / `binsPack`), ties a full bin's bag and carries it to the portik's drop-off. `build_waste.py`
ports that. It owns `/Game/Lunden/Kitchen/BP_LundenWaste`, `/Game/Lunden/Kitchen/Waste/`,
`Generated/Kitchen/Level_l1007_waste`, `export-waste.js`, `python/waste_hand.py` and `tests/test_waste.py`.

- **Export (rows only).** `measurements.json` `interaction.waste`: per sort (food / Matavfall, package / Förpackningar,
  rest / Restavfall, the order of every array) the bin's base, axes and size (the bodies are the sink cabinet's own boxes,
  already exported), ITEMS `label`, `capacity`, `fullText`, the bag and heap colours (`lifemodels.js`), the tied bag's held
  pose and hand (`ITEMS.rubbishBag.held`, rooted at the bag's body), the drop-off containers (`LIFE_WASTE.dropoff`,
  `buildDropoff`), `LIFE.rules.strictSorting`, the volumes and the refusal texts.
- **Actor.** `BP_LundenWaste` draws each bin's bag rim and heap (engine shapes, the heap rising with the amount as
  `lifemodels.js` `bin`), a pick box at each bin's opening, four reusable bag slots per sort (carry items `waste-bag-<sort>`, then
  `waste-bag-<sort>-2` through `-4`, hidden while empty) and the three containers (body, coloured lid, collision, pick box).
- **Hand.** `waste_hand.py` calls `UseWaste(Hit, Held, HasHeld)` in `BPC_LundenHand.TryUse` after the drinks. Waste into a
  bin: a held thing is waste while it or its root component has the tag `waste:food`, `waste:package` or `waste:rest` (the hook for the
  empty milk carton, #2912, and later waste); refusals "Det där ska inte slängas", "Sätt i en ny påse först",
  "Det där → Förpackningar" (strict sorting; `NameOf` names the thing from a `name:<name>` tag on its root component, so
  the empty carton is "Den tomma mjölkkartongen → Förpackningar") and the bin's `fullText`; `Gone` sends the thing home. A free hand at a bin
  with something in it ties the bag: the first free bag slot of that sort takes the amount and parts, the hand takes it
  (`TryTake`), the bin is left without a bag. When all four slots of a sort are out, the bin says "Bär ut en påse först". E at a bin
  without a bag puts a new one in. At a container: only a bag
  ("Bara soppåsar här"), its own category while sorting is strict ("Förpackningspåsen → Förpackningar"), then the bag is
  emptied, sent home and hidden, and `RubbishOut` counts once; a free hand gets "Här lämnar du soppåsarna".
- **Save.** `KitchenValues` keep `l1007.waste.<sort>.amount`, `.nobag` and `.part.<kind>` per bin, and `.bag` and
  `.bagpart.<kind>` per bag slot (missing = 0). The original slot keeps `l1007.waste.<sort>` as its key prefix, and extra slots
  use `l1007.waste.<sort>-2` through `-4`. The hand saves each bag's position or pocket. `InPocket` hides a pocketed bag
  after a restart and excludes it from the cleaning codes' sweep.
- **Stale level guard (#3227).** `Setup` checks that the placed actor's arrays have the Blueprint's sizes (12 bag slots,
  3 lids). A `Level_l1007_waste` built before the slots grew leaves the waste off with one log line instead of reading
  past the arrays every frame; the next sync rebuilds the level from its stamp. `SwingLids` waits for `Loaded`, and
  `HideSpentBags` and the load touch each bag, neck and grab box only after its own `IsValid` branch.
- **Task and sounds (#2898).** A bag with something in it emptied at a container completes `resetKitchen.rubbish`
  (`RubbishGoal` → `BPC_LundenTasks.CompleteGoal`, src/tasks.js 'rubbishOut'). `waste_audio.py` bakes `sfx.rustle` (a bag
  tied or a new one put in, at the bin) and `sfx.lid(p, true)` (at the container, 0.5 m up), with the storage attenuation;
  `Rustles` and `Lids` count them for the tests. With no rubbish in any bin or bag, a hand wash (`BPC_LundenDishes.Washed`),
  a finished dishwasher run (`Plings`) or a cloth wipe (`BP_LundenMess.WipeCount`) also completes the goal (src/tasks.js
  `hasRubbish`; `Watch` looks every 0.5 s, `Quiet` counts it).
- **Lids (#2898).** Each container's lid hangs on an empty hinge actor at its back edge (`Hinges`, closed rotation
  `HingeTurns`). A drop lifts it (`LidT` = 1); `SwingLids` drops it shut over 0.9 s (roll −63° × sin(π(1 − t)), waste.js
  `buildDropoff` update) and plays `SW_LundenWasteShut` (`sfx.lid(p, false)`, louder) as it lands (`Shuts`).
- **Remaining work.** Bin labels are tracked in #3096 and shared room state is in `src/lifeshare.js`. The empty milk
  carton is the only real waste so far (#2912). The drinks actor watches `Throws` / `LastThrown`.

```text
node tools/unreal-engine/export-world.mjs (interaction.waste)
run-python.ps1 tools/unreal-engine/python/build_waste.py [--force | --check]   then build_hand.py and compose_world.py
run-tests.ps1 [-WithRhi] -Filter Editor.Python.Lunden.test_waste
```

## The sandwich (#2916)

The web makes a sandwich on a plate or the cutting board (`src/cooking.js`: `dispense`, `dab`, `spread`, `slice`, `cut`,
`addTopping`, `eat`; `ITEMS`/`LIFE` in `src/config.js`) and ticks `makeSandwich` (`src/tasks.js`). `build_sandwich.py`
ports one slice of bread at a time for the active local player. It owns `/Game/Lunden/Kitchen/BP_LundenSandwich`,
`Generated/Kitchen/Level_l1007_sandwich`, `tools/unreal-engine/sandwich-contract.mjs` and its JSON, `python/sandwich_hand.py`
and `tests/test_sandwich.py`.

- **Contract.** `sandwich-contract.json` has the item types the port uses (found in `measurements.json` by their `store.type`;
  the board is `furn_life_boardRack_0`), the bag's slices, the butter's and cheese's grams, the dab (8 g), the cheese slice
  (12 g), the cucumber cut and end (10 g / 10 g), four bites, six layers and the web's refusal texts. `--check` fails when
  `src/cooking.js` changes the lines it follows.
- **Input.** `sandwich_hand.py` asks `Click(Held, HasHeld, Hit)` from `BPC_LundenHand.TryFlashlightClick` (a click or the pad's
  RT, the web's use), before the empty-hand check. The bread bag at the board lays a slice of bread on the board; the butter
  knife at the butter takes a dab and at the slice spreads it; the cheese slicer at the cheese and the kitchen knife at the
  cucumber lay one slice each straight on the bread; the empty hand takes the sandwich (it rides in front of the camera) and
  then bites it, four bites (#2939: a plain slice in the hand also feeds the mallards, `FeedBite`). Each tool is made dirty through `BPC_LundenDishes.Soil`; each bite drops a crumb at the feet
  through `BP_LundenMess.AddMess` (Room -1), the slice from the bag one beside the board. The first layer and every bite
  complete `makeSandwich.prep`, the last bite of a slice with something on it `makeSandwich.eat`.
- **Look.** Engine shapes in `MI_Clubhouse_<colour>` (bread, butter layer, cheese slice, up to six cucumber slices; the web's
  colours, sizes are *assumptions*), a Visibility pick box; the sandwich rides with the board and is drawn shorter as it is
  bitten.
- **Worktop test (#3153).** `test_sandwich.py` uses the exported counters on either side of the hob. It checks the
  hand's placement preview and each item's actual position after E. The board belongs between the sink and hob,
  the three dirty tools on the counter south of the hob.
- **Save.** `KitchenValues` keep `l1007.sandwich.bag/.butter/.cheese/.cucumber` (what is left; missing = full),
  `.exists/.bites/.b/.c/.u` and `.load`. After a restart the sandwich lies on the board.
- **The fried egg on the bread (#3156).** A click with the hob's egg in the hand at the sandwich on the board is
  `addTopping`: not yet cooked (`Cook` under `EggSeconds`) "Stek ägget först", a full sandwich "Mackan rymmer inte mer";
  otherwise it is one more part (`EggN`, saved as `.e`; it counts as a layer, a topping and, eaten, a `sandwiches`
  sandwich) and the egg leaves the hand: `BP_LundenHob`'s egg is eaten up (`EggState` 0), the hand lets it go home
  (`HandHome`) and `RefreshMovedHob` parks it, as after its last bite. The bread shows src/eggmodels.js `friedEgg` at its
  cooked look (`sandwich-contract.json` `egg`: a white disc and a flattened yolk) on top of the layers under it.
  Deviations: one egg is drawn however many lie on the bread, always with the cooked look (a burnt egg too), and a bitten
  egg goes on whole.
- **Not yet (deviations).** One slice at a time and only on the cutting board (no plate, no second slice); the slice is not
  taken into the hand first; cheese and cucumber slices go straight onto the bread (no slices lying on the board, no
  "Lägg osten på skärbrädan först", no three-slice cut); the food need not lie on the board or a worktop; no bite, chew
  or chop sounds or animations, no points or `sandwiches` statistic, no end-of-cucumber waste, no smear on the board.

```text
node tools/unreal-engine/sandwich-contract.mjs [--check]
node tools/unreal-engine/tasks-contract.mjs [--check]   (then build_tasks.py: makeSandwich prep / eat are signals)
run-python.ps1 tools/unreal-engine/python/build_sandwich.py [--force | --check]   then build_hand.py and compose_world.py
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_sandwich
```

## Crumbs, dust and the stick vacuum (#2900)

The web keeps crumbs, dust and smears as flat spots on the worktops, tables and floors (`src/mess.js`, `LIFE_MESS`),
sucks the floor's up with the stick vacuum from the Klk under the stair (`src/vacuum.js`) and wipes the tops with the
dishcloth (`src/cloth.js`). `build_mess.py` ports the spots, the vacuum's suction and (#2901) the dishcloth. It owns `/Game/Lunden/Kitchen/BP_LundenMess`, `/Game/Lunden/Kitchen/Mess/`,
`Generated/Kitchen/Level_l1007_mess`, `export-mess.js`, `python/mess_hand.py`, `tests/test_mess.py` and `tests/test_cloth.py`.

- **Export.** The vacuum is a loose carry thing of the l1007 zone (`furn_vacuum_l1007`, the web's own `Vacuum` at its dock,
  `exportVacuum`), so its model, held pose and hand come with the other carry items. `measurements.json`
  `interaction.mess` (rows only) has `LIFE_MESS` per kind (index 0 crumb, 1 dust: `max`, `sizeCm`, `mergeCm`, the dust
  rule), the vacuum's floor head in its model's frame (`headCm`) and working radius, and the dust candidates: the web's
  own dust rule (a reachable floor spot within `dust.wall` of a wall, `player.isFree` with `LIFE_MESS.margin`) sampled on
  a 20 cm grid, at most eight per room and level, each with its room.
- **Spots.** `BP_LundenMess` keeps `Kinds`, `Locs`, `Amts`, `Rots`, `Rooms` and `Surfs` (0 floor, 1 worktop, 2 table) and
  draws each spot as a plane of its kind's pool (48 crumbs, 32 dust; hidden while unused), a fuller one bigger (`redraw`;
  a floor spot 2 cm over the floor height, `FLOOR_LIFT_CM`, the imported floor finish is 1.7 cm thick).
  `AddMess(Kind, Location, Amount, Room, Surf)` is `add`: a spot of the kind within `mergeCm` on the same height grows,
  else a new one, else (the kind full) the nearest one grows. It is the hook for the eating flows; since #2916 the sandwich's bites and the
  bread bag drop crumbs through it. `Dust()` is `dust`: every `dust.every` s of play (`DustTick`) one bit at a random
  candidate; a room with `dust.perRoom` spots grows one of them instead.
- **Vacuum.** E takes it from the dock and puts it down or back like any carry thing. A click or the pad's RT with it in
  the hand starts or stops the motor (`mess_hand.py` → `ToggleHeld`, in `TryFlashlightClick`, so the click never puts it
  down). While it runs and is held, `VacuumTick` takes every floor spot within the radius of the head (the vacuum's
  transform × `HeadLocal`, 30 cm in height), raises `Vacuumed` and calls `BPC_LundenTasks.CompleteGoal("snackClean",
  "crumbs")` (the web's `vacuumed` event); letting go of it stops the motor.
- **Dust bin and walls (#2900).** What the vacuum takes fills `DustBin` (in memory, as the web's `dustAmount`) up to
  `CLEANING.vacuum.dustCapacity` (6, `interaction.mess.vacuum.capacity`): `TakeAt(…, Limit, Walls)` takes a spot whole while
  the bin has room and only part of the last one, so a full bin takes nothing and says "Dammbehållaren är full" once
  (`FullNote`, `FullSaid`). With Walls a spot across a wall of the head's level stays (`Crosses`: the web's `crosses` over
  the level's `wallSegments`, the same outlines as `interaction.drawings.walls`; upper level above its floor less 40 cm;
  `WallSkips`). `WBP_LundenVacuumMeter` (index.html `#vacuum-hud`) shows the bin at the top left while the vacuum is in
  the hand (`MeterTick`: `MeterShown`, `MeterPercent`): a purple bar, red with "Full!" when full; it says "Damm" where the
  web has a vacuum icon. E with the vacuum at a bin under the sink empties it (`BP_LundenWaste.EmptyVacuum`, src/waste.js
  `emptyVacuum`): "Dammsugaren är redan tom", "Sätt i en ny påse först", "Damm ska slängas i restavfall" under strict
  sorting, the bin's `fullText`; else the bin +1, the dust bin empty, `sfx.rustle` and `sfx.vacuumSlurp`, "Dammsugaren tömd".
- **Dishcloth (#2901).** `furn_dishcloth` (`export-home-things.js`, the web's own `Cloth`) is a carry thing: E takes it
  from the sink's rim and puts it down or back. `interaction.mess.cloth` has its id, `maxWipes` (5), the wipe radius
  (35 cm), the wash taps (`LIFE.wash.taps`) and the kitchen worktops (main.js `life.worktopAt`: `world.cupSurfaces` with
  `userData.worktop`, ±1 cm, the top ±3 cm). A click or the pad's RT with the cloth in the hand is its use ("Torka";
  `ToggleHeld` → `ClothClick`): aimed at a wash tap, a closed tap is turned on and a running one rinses the cloth
  (`Wipes` 0, `Rinsed`; the web's `rinseCloth`); otherwise the hand's `FindSpot` top under the view is wiped
  (`Cloth.wipe`): a clean cloth takes every worktop or table spot within the radius (`TakeAt(…, Tops)`), counts `Wipes`,
  `WipeCount` and `Wiped`, and on a kitchen worktop calls `CompleteGoal("resetKitchen", "wipe")` (src/tasks.js `wipe`);
  a cloth with `MaxWipes` wipes wipes nothing until rinsed.
- **Save.** `KitchenValues` keep `l1007.mess.n` and `l1007.mess.<i>.k/.x/.y/.z/.a/.o/.r/.s` (kind, place, amount, turn,
  room, surface) and `l1007.cloth.wipes`; written at once after every change, reading the profile right before writing.
  The hand's save keeps the vacuum's and the cloth's places.
- **Sounds (#2900, `mess_audio.py`).** The run loop (`sfx.vacuum`'s whine and air, steady, attached to the vacuum, faded
  in over 0.25 s and out over 0.35 s; the web also sweeps the whine's pitch up and down), `sfx.vacuumSlurp` at the head
  whenever it sucks something up and `sfx.click` when it is switched on or off; `Humming`, `Slurps` and `Clicks` for the tests.
- **Look and the clean room (#2900).** The dock's blue charging LED (`led`: a 4 mm sphere 93 cm up and 10.1 cm out of the
  dock, `LED_LOCAL_CM`, `M_LundenVacuumLed`) lights while the vacuum stands at its dock (`LedTick`: within 5 cm of its
  exported place; `LedOn`). Every suck-up bursts eight pale bits 5–23 cm round the head that are drawn in and up 6 cm over
  0.20–0.32 s, shrinking as they fade (`Burst`, `BitTick`, `M_LundenVacuumSlurp`; the web's `SlurpParticles`, here 3 cm
  spheres rather than soft sprites). `TakeAt` remembers the room of every floor spot the vacuum takes (`HadMess`, the
  web's `hadMessRooms`); when a remembered room has no spot left, `RoomCheck` says the web's `cleanRoomName` text
  ("Rent i köket!", `CleanTexts` per exported room, ported in `clean_room_name`) on the badge line (`Say`, `say_hud.py`)
  and counts `Cleaned` / `LastClean`. A spot added without a room (Room -1: the sandwich's crumbs) takes the room of the
  nearest dust candidate within 2 m in height (*assumption*: Unreal has no `world.roomAt`). `web_guard()` fails the build
  when the web's LED lines or `cleanRoomName` change.
- **Not yet (deviations).** No smears (no butter smear flow yet), no cat scare or Sonos ducking; the Klk door does not have to be open to take or dock it
  (the hand is locked by other work); spots are not shared with other
  players (`src/messshare.js`, #1990); the dust timer counts real play seconds. The dishcloth (#2901): E on a top puts
  it down rather than wiping (the web's E wipes: the click does, the web's `use`); at a closed tap the click turns it on
  instead of the web's "Sätt på kranen först"; no grimy colour, rinse animation, rustle or handwash sound, no badges
  ("Disktrasan är smutsig …", "Disktrasan sköljd"). Since #2898 a wipe in a kitchen without rubbish completes
  `resetKitchen.rubbish` (`BP_LundenWaste.Watch` reads `WipeCount`).

```text
node tools/unreal-engine/export-world.mjs (interaction.mess, the vacuum in the l1007 zone)
run-python.ps1 tools/unreal-engine/python/build_mess.py [--force | --check]   after build_stats.py, then build_hand.py and compose_world.py
run-tests.ps1 [-WithRhi] -Filter Editor.Python.Lunden.test_mess
run-tests.ps1 [-WithRhi] -Filter Editor.Python.Lunden.test_cloth   (#2901: take, rinse at the tap, wipe the worktop, the goal, restart)
node tools/unreal-engine/tests/home-things-export.mjs EXPORT_DIR   (#2901: the dishcloth is a carry item)
```

## Washing up by hand (#2651)

The web washes a used or dirty thing in the hand at the running kitchen tap (`src/dishes.js` action `wash`,
`LIFE.wash`: 2.4 s at `köksblandaren`) and keeps each life item's cleanliness (`src/items.js` `clean`: clean, used,
dirty) in the home. `build_dishes.py` ports that for the active local player. It owns `/Game/Lunden/Dishes/`,
`tools/unreal-engine/dishes-contract.mjs` and its JSON, `python/dishes_hand.py`, `tests/test_dishes.py` and the `Dishes`
row of `player-extensions.json`.

- **Contract.** `node tools/unreal-engine/dishes-contract.mjs` writes `dishes-contract.json`: the wash seconds and taps,
  the cleanliness values, the item types with a cleanliness (`ITEMS[type].clean`) and the goals the web's `washed`
  event completes. `--check` fails when `src/dishes.js` or the script changed; the script also fails when the wash lines
  it follows change. The builder takes the washable things from `measurements.json` (the carry items whose `store.type`
  is washable: the three plates, the three drinking glasses and the utensil drawer's knife, butter knife and cheese
  slicer) and the tap ids by the contract's names.
- **State.** `BPC_LundenDishes` (character row `Dishes`) keeps `Levels` (0 clean, 1 used, 2 dirty) in the active
  player's `KitchenValues` as `l1007.dishes.<carry id>`; a missing key is clean, as the web's restock gives. Every change
  is written at once (`Commit` reads the profile right before writing, so the coffee, watering and lift keys survive).
  Återställ hemmet clears `KitchenValues`, so the dishes start clean again, as the web's reset restocks them.
- **Washing.** `BPC_LundenHand.TryUse` asks `TryUse(Held, HitActor)` before its stores and the put-down
  (`dishes_hand.py`). With a washable thing in the hand at a wash tap: a closed tap is turned on; a clean thing turns it
  off (the web's wash row is quiet then and the tap's own row is next); a used or dirty thing starts the scrub. After
  `WashSeconds`, `Finish` makes it clean if it is still in the hand and the tap still runs, raises `Washed` and calls
  `BPC_LundenTasks.CompleteGoal` for `washDish.wash` and `resetKitchen.dishes`.
- **Dirt.** `Soil(Id, Level)` makes a thing used or dirty, never cleaner. It is the hook for the eating and drinking flows
  that are not ported yet (the milk sip of `build_drinks.py` already calls it). Since #2910 a thing shows the web's dirt
  (`lifemodels.js`) instead of the old darker tint: a used plate its crumbs, a dirty plate its greasy smear, a dirty
  drinking glass its milky film, a dirty knife, butter knife or cheese slicer the smear on its blade. `CollectLooks`
  adds them once as hidden overlay meshes (engine cube, cylinder and plane, no collision or shadow) in
  `M_LundenDishDirt` (the film: translucent, two-sided, lit) or `M_LundenDishDirtSolid` (the crumbs, and the smears as
  the web's translucent colour blended once over a white plate or a steel blade, opaque: a translucent smear over the
  plate hardly showed in Unreal's captures; deviation) on each thing's actor;
  `ApplyLooks` shows each at its level (`Ov*` arrays, `dirt()` in the builder). The old tint made dirty plates
  orange-beige (#3096's dishwasher line). The film is a cylinder, so it also has a faint top at the rim (deviation).
- **Scrub and sound (#2910).** The scrub moves the thing round and round under the stream as `dishes.js` `wash`
  `animate` does (`Scrub` every 1/60 s, relative to the camera; `Unscrub` puts it back) and plays
  `SW_LundenDishesScrub` (`dishes_audio.py`: `sfx.handwash` for `WashSeconds`, one fixed draw; Effects class and the
  storage attenuation, through `BFL_LundenAudio.PlayRoomSound`). `Heard` logs it for the test. The hand itself does not
  follow the scrub (deviation).
- **Refusals (#2910).** `Refuse(Text)` keeps the web's text in `LastRefusal` and the log and shows it on the badge line (#2874):
  "Diska den först" when a used or dirty thing is aimed at a free slot of an open `cleanOnly` store (the plates', the
  glasses' cabinet and the utensil drawer; `dishes-contract.json` `cleanOnly` from `src/stores.js`; asked through the
  hand's `AimSlot`/`FrontOpen` before its stores, a shut front stays the hand's to open) and "Häll ut mjölken först"
  for a glass with milk (`l1007.drinks.<id>` in the save) at the running tap (since #2914 the drinks actor pours a
  drink out with E before this is asked). The web's quiet rows (a shut tap, a
  clean thing) stay the tap's: E turns it on or off.
- **Not yet (deviations).** The coffee cups (`BP_LundenCoffee`, no `dirty` ring after a sip yet) and the wine glasses
  (shown in the cabinet since #3146, not carry items) are not washable here; no scraping into the bin, no shared state
  with other players (the web keeps the dishes in the private home, so there is none to share). The laundry's garments
  (`laundryClothes`, start dirty) are not dishes and are left out.

```text
node tools/unreal-engine/dishes-contract.mjs [--check]
node tools/unreal-engine/tasks-contract.mjs [--check]   (then build_tasks.py: the contract lists the two goals as signals)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_dishes.py [--force | --check]
then build_hand.py and build_player.py, which add the hook and the Dishes row
copy tools\unreal-engine\tests\test_dishes.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_dishes -WithRhi -WithSound
```

## The hall's jacket and shoes (#2899)

The web's `src/hallcare.js` (HallCare, `HALL_CARE` in `src/config.js`) for the active local player.

- **Export.** `export-stored-life.js` `exportHallCare` builds the web's `HallCare` on the export's Life after the dishwasher
  (so the earlier stores keep their slot order), arms its floor stock and exports the shell jacket and the sneakers as
  stored carry items (`furn_life_hallFloorjacket_0`, `furn_life_hallFloorshoes_0`) whose home slots are the hall floor,
  and the stores `hallFloorjacket`, `hallFloorshoes`, `hallCoatRack` (the hat shelf's hook), `hallShoeRack` and
  `hallWardrobeHook` (the hall wardrobe's rod) in `interaction.carry.stores`, each taking one type and with `front: ''`.
  `interaction.hallCare` names the two things, the jacket body's node (it lies flat on the floor and hangs upright on a
  hook, `src/hallmodels.js` `show`), the tidy stores (`HALL_CARE.tidy`), the hook stores and the task `tidyHall`.
- **Rules.** E puts a thing away through the hand's stores (`hand_stores.py`): the jacket on the hook or the rod, the
  shoes on the rack; the save keeps where they are. `BPC_LundenHand.HallWatch` (`hall_hand.py`, every 0.2 s,
  *assumption*) hides the two things and turns their grab boxes off until `tidyHall` is known (`BPC_LundenTasks.IsShown`,
  read again when `Revision` changes: the web's `tasksShown` restock), turns the jacket's body upright in a hook slot,
  calls `CompleteGoal('tidyHall', <type>)` when a thing is newly in a tidy slot (the web's `hallTidied`; the first pass
  after a start only records) and tells `SetHallTidy` whether both are away, which keeps the task out of a later day's
  selection (`TasksManager.available`, the record's `HallTidy`).
- **Deviations.** The wardrobe rod has no front of its own here: a shut sliding door hides it from the view trace, so
  the slot is only aimed at once the door is pushed aside (the web refuses with "Öppna garderobsdörren framför kroken
  först"). No shared state with other players (the web keeps the hall in the private home).
  `tests/test_hallcare.py` covers hidden → read → E onto the hook and the rack → the task done → restart.

## Laundry: basket, washer, dryer, fold and wardrobe (#2891)

The web's laundry (`src/laundry.js`, `src/laundryprogramme.js`, `src/laundrymodels.js`, `LAUNDRY` in `src/config.js`) for
the active local player. #2891 owns `export-laundry.js`, the laundry part of `export-stored-life.js`, `build_laundry.py`,
`python/laundry_hand.py`, `tests/test_laundry.py`, `/Game/Lunden/Laundry/` and `Generated/Laundry/Level_l1007_laundry`.

- **Export.** `export-stored-life.js` builds the web's `Laundry` on its Life after the kitchen (so the kitchen's seeded ids
  stay), undoes what it hangs on the world and exports: the basket model (`furn_life_laundry_basket`, fixed), the three
  dirty garments in it (`furn_life_laundryBasket_<slot>`, carry items whose home slot is the basket; parts `__1` the
  crumpled body, `__2` the dirt spot, `__3` the folded stack, exported visible and hidden by the Blueprint), and the stores
  `laundryBasket`, `laundryWasher`, `laundryDryer` and `laundryWardrobe<i>` in `interaction.carry.stores` (every slot takes
  `laundryClothes` only). The basket and the shelves have `front: ''` (always open: the web's basket has no front; a shelf
  is reached once its sliding door is pushed aside, which the view trace itself requires). The machines' doors are
  ordinary storage rows (`storageTargets` no longer skips `o.laundry`). `export-laundry.js` writes `interaction.laundry`:
  each machine's door, store, seconds (`washSeconds` 35, `drySeconds` 25) and panel (the web's canvas plane), the garments,
  the shelves, the wet tint and the web's texts.
- **Rules.** `BP_LundenLaundry` (`build_laundry.py`): E on a panel starts the programme as `startReason` allows (power, shut
  door, something inside, the washer needs a dirty garment, the dryer only clean ones and one wet); while it runs E shows
  the status. An open (or still swinging) door pauses it, shut it goes on; a power cut (`PowerAvailable`, #2617) stops the
  clock and it goes on with the time left. At 0 only the garments that were inside at the start (`Ids`) and still are
  become clean and wet (washer) or dry (dryer, clean wet ones only). A garment in the hand (`laundry_hand.py`, after the
  microwave and before the stores): refused at a kitchen slot and at an open running drum; at a wardrobe shelf it must be
  clean and dry and is folded by the first E, put in by the next.
- **State.** In the active player's `KitchenValues`: `l1007.laundry.<garment id>` (bits 1 clean, 2 wet, 4 folded; missing =
  dirty, dry and loose as `ITEMS.laundryClothes`) and `l1007.laundry.<washer|dryer>.<phase|left|ids>` (phase 0 idle,
  1 running, 2 paused, 3 done). Written at every change and every 3 s while a programme runs (the web on every change);
  `Commit` reads the profile right before writing. Where the garments lie is the hand's save (store slots). Återställ
  hemmet clears both and restarts the map, so the garments are dirty in the basket again, as the web's reset.
- **Looks.** The dirt spot shows while not clean, the folded stack replaces the body when folded, a wet garment's colour is
  times 0.68 (dynamic materials on `BaseColorFactor`). Each panel shows the web's label on a dark face, hidden in a power cut.
- **Deviations.** No sounds (`sfx.dishwasher`, `fan`, `pling`) (the refusals and say() lines show on the badge line,
  #2874), no ▶ in the start label (the sign font has none), the panel text stays white (the web colours
  "Paus" orange and "Klart" green), no fold of a garment lying elsewhere (only at the shelf), no laundry tasks (the web has
  none), and no shared state with other players (the web keeps the laundry in the private home).

```text
PLAYWRIGHT_MODULE=… BROWSERTEST_MEM=8G tools/browsertest.sh node tools/unreal-engine/export-world.mjs --out DIR   (then sync-import.ps1 -ExportFrom DIR)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_laundry.py [--force | --check]
then build_hand.py (the hook), and compose_world.py for the new level
copy tools\unreal-engine\tests\test_laundry.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_laundry -WithRhi
```

## Dishwasher: door, racks and programme (#2892)

The web's dishwasher (`src/dishwasher.js` `buildRacks` and `DishProgramme`, the racks' stores in `src/stores.js`,
`DISHWASHER` in `src/config.js`) for the active local player. #2892 owns `export-dishwasher.js`, `dishwasherTargets` in
`export-interaction-motion.js`, `exportDishwasher` in `export-stored-life.js`, `build_dishwasher.py`, `python/dishwasher_hand.py`,
`tests/test_dishwasher.py`, `/Game/Lunden/Dishwasher/` and `Generated/Dishwasher/Level_l1007_dishwasher`.

- **Export.** The fold-down door (`diskmaskinen`, a flap) and the two racks (`underkorgen`, `överkorgen`: drawers) are storage
  rows; the door's row names the racks in `blockedBy` (it does not fold up over a rack that is out, "Skjut in korgarna
  först"). A rack needs the door down on the web; here the shut door's use box covers the racks, so E reaches a rack only once
  the door is down. The racks' use boxes are their front 3 cm (as the utensil drawer), so the dishes in a rack stay reachable.
  `interaction.carry.stores` gets `dwLower` (plates), `dwUpper` (glasses) and `dwTray` (the tray on the upper rack); every slot
  rides with its rack. The tray's slots take any small thing in the hand's `Fits` (the web's `tool` is a tag of three types),
  and `BP_LundenDishwasher` refuses anything but cutlery there. `interaction.dishwasher` holds the door's and racks' ids, the
  stores, `seconds` (60), the panel's pick box on the door's top band, the LED, the floor spot, the colours, the types and the
  web's texts.
- **Rules.** E on the panel starts the programme as the web's `dwStart` allows (power, door up, something used or dirty in the
  racks; else "Allt i maskinen är redan rent" or "Diskmaskinen är tom"); while it runs or is paused E gives the `dwStatus`
  text with the time left. The door down (or still swinging) pauses it, up it goes on; a power cut (`PowerAvailable`) stops
  the clock. Nothing goes into a rack while it runs or is paused. At 0 only the things that were in the racks at the start
  (`Ids`, a bit per washable thing) and still are become clean through `BPC_LundenDishes.Commit`; when something got clean
  `resetKitchen.dishes` is completed. The panel and the LED are attached to the door at the start, so they fold down with it;
  the door is put to its shut pose (`ClosedLocation`/`ClosedRotation`) for the attachment and back, because
  `BP_LundenHomeKeep` may already have posed it down after a restart (#2892: they then landed under the counter).
- **State.** `l1007.dishwasher.<phase|left|ids>` in the active player's `KitchenValues` (phase 0 idle, 1 running, 2 paused,
  3 done), written at every change and every 3 s while it runs. The dishes' places are the hand's save, their cleanliness
  `BPC_LundenDishes`'. Återställ hemmet clears both.
- **Looks.** The LED (dark in a power cut, red running, orange paused, green done, dim idle) and the red spot on the floor
  while it runs with power, both unlit `M_LundenDishwasherLight`.
- **Pause test (#3151).** The open plate cabinet refuses the dirty plate taken out during a pause. F2 selects an empty
  inventory slot so the player can close the machine. Only the plate left in the rack should come clean after restart.
- **Sounds (#2892, `dishwasher_audio.py`).** `sfx.dishwasher`'s hum while it runs with power (`SW_LundenDishwasherHum`,
  looping one 20/7 s wave of the spray arm, faded in over 1.2 s and out over 0.5 s), `sfx.click` at the start and
  `sfx.pling(pos, 0.8)` with "Disken är klar" on the badge line when it is done, all at the panel with the storage
  attenuation. `Humming` is the state (the tests run with `-nosound`, where no sound plays).
- **Cleaning codes (#2892).** `CleanUp(Everything)` is the web's `cleanHome` `dishProg.cancel()`: both chat cleaning codes
  stop a running or paused programme (idle, no time, nothing washed by it, saved); a finished one stays done. It sits in
  `shared_commands.py` `CLEANERS` before `BPC_LundenDishes`. `test_dishwasher` step 6 runs `clean` through `RunLine`.
- **Deviations.** The refusals and say() lines show on the badge line (#2874). No
  coffee cups in the upper rack (the cups can be carried but have no dirt in Unreal yet), no F to stop it (Unreal has no F
  furniture toggle; the cleaning codes stop it), no "Fäll ner luckan först" text (the shut door simply covers the racks)
  and the wrong-rack hints only at the tray.

```text
PLAYWRIGHT_MODULE=… BROWSERTEST_MEM=8G tools/browsertest.sh node tools/unreal-engine/export-world.mjs --out DIR   (then sync-import.ps1 -ExportFrom DIR)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_dishwasher.py [--force | --check]
then build_hand.py (the hook), and compose_world.py for the new level
copy tools\unreal-engine\tests\test_dishwasher.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_dishwasher -WithRhi
```

## Letterbox hatch and binoculars (#2897)

The yellow letterbox on the Klockhuset's west flank (`src/mailbox.js`, `src/mailboxbody.js`, `src/binoculars.js`, #1706,
#1747). #2897 owns `export-mailbox.js`, `python/binoculars_hand.py` and `tests/test_mailbox.py`.

- **Export.** The fixed body is in the `fond` zone already (`campusfacades.js` merges it into the school's white trim).
  `export-mailbox.js` builds the hatch and the binoculars with the web's `buildMailbox` and adds them as loose things of the
  **l1007 zone** (as the snowman is one of `l1007-uteplats`), not of `campus`: the hatch (an Openable `flap`, kind
  `cabinet`) then becomes an ordinary storage row of `Level_l1007_interaction` (`furn_mailbox_hatch__2`, "brevlådans
  lucka", 100° in 0.5 s) and the binoculars an ordinary carry item (`furn_binoculars`), so E, the cupboard sounds,
  `BP_LundenHomeKeep`'s saved open state and the hand's save work without an interaction copy of the campus level.
  The binoculars are exported visible; the shut box hides them, and the shut hatch's use box covers the cavity, so E opens
  the hatch first (the web's `target` NONE while shut). `interaction.binoculars` carries `BINOCULARS` (zooms, start,
  base FOV, sensitivity, mask, hint) and the prompts.
- **Scope.** `binoculars_hand.py` in `BPC_LundenHand`: with the binoculars in the hand the right mouse button (the pad's
  LT) raises and lowers them; raised, the camera manager's DefaultFOV is the horizontal angle of `baseFov / zoom` (as
  `build_turbo.py`), the player's `LookDegrees` is scaled by `sensitivity / zoom` and put back on lowering, the
  binoculars are hidden (`SetCarryHidden`) and the wheel steps 2/4/8 (each raising starts at 4×) instead of cycling the
  inventory. They go down whenever they leave the hand (riding the yard bicycle stows the held thing), and as on the web
  in the menu and on death (`BinocularsBlocked`: the game paused or the mouse cursor shown, or the player's
  `BlackoutT >= 0`; `LowerBinoculars` clicks like `setZoom(false)`), and while blocked right mouse does not raise them.
  Resting keeps them up, as the web's `main.js` does (the issue's "vila" is the web's wake after a death). For the pause menu the
  hand ticks when paused (`SetTickableWhenPaused` at BeginPlay), but a paused tick runs only `LowerBinoculars`. Raised, `HideScopedArm` hides both arms and hands after
  `PoseHand` (the web's barrels go and its mask covers the corner where the arm would be), and `HoldTurboFov` sets
  `BP_LundenTurbo.FovHeld`, so the Kaffeturbo's `ApplyPlayer` leaves the camera's FOV alone: the zoom is `baseFov / zoom`
  whatever the turbo, as `binoculars.fov(PLAYER.fov + TURBO.fov * k)`; lowered, the turbo's next tick puts its wider view back.
- **The overlay (#2897, `WBP_LundenBinoculars`).** Raised: the black double-circle mask (`M_LundenBinocularsMask`, a UI
  material with the web's `BINOCULARS.mask` windows in fractions of the shorter screen side) and the "4×" read-out just
  above the inventory bar (the web's sits 14 px from the bottom); in the hand: the prompt "Högerklick: kika" / "Högerklick:
  sänk kikaren". Taking them clicks and shows `BINOCULARS.hint` on the badge line; raising, lowering and a wheel step
  click (`sfx.click` in 2D, the hob's wave).
- **Deviations / not yet ported.** The mask is fitted to the window when they are raised, not while it is resized; the prompt
  names the mouse also on a pad. As every move interactable of the l1007 level, the hatch's state may follow
  the shared room's doors online, while the web keeps it per player only.

```text
PLAYWRIGHT_MODULE=… BROWSERTEST_MEM=8G tools/browsertest.sh node tools/unreal-engine/export-world.mjs --out DIR   (then sync-import.ps1 -ExportFrom DIR)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_hand.py
copy tools\unreal-engine\tests\test_mailbox.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_mailbox -WithRhi
```

## Menu, settings and compass (#2286)

The web's start overlay and settings dialog (`index.html` `#overlay`, `#settings-dialog`, `src/menusettings.js`), its
compass (`src/compass.js`) and frame rate (`src/fps.js`) become a start and pause menu, a settings page, a compass and
an FPS text in the Windows game. #2286 owns `/Game/Lunden/UI/`, `build_ui.py`, `tests/test_ui.py`,
`tests/compass-rule.test.mjs`, `tests/capture_ui.py`, the format of `ui-extensions.json` and the `UI` row of
`player-extensions.json`.

- **`BPC_LundenUI`** rides on `BP_LundenPlayerController`. At BeginPlay, for the local player, it creates `WBP_LundenHud`
  (Z 0) and `WBP_LundenMenu` (Z 10, collapsed), adds `IMC_LundenUI` at priority 2, applies the saved settings and
  opens the start menu (`OpenStart`, below). Esc maps to `IA_LundenMenu` and also triggers while paused. Q maps to `IA_LundenMeasure`. `IA_LundenMenu` opens the pause menu
  while playing and steps back while the menu is open. A 0.25 s timer gives every newly possessed pawn the mouse
  settings. **Start menu and automation:** `StartMenuWanted()` is false when the command line contains `-run=`
  (run-python), `Automation RunTests` (run-tests) or `-LundenNoStartMenu`, so other areas' PIE tests and captures are
  not paused behind a start menu; the packaged game and a plain PIE session get it.
- **The web's look (#3122, replaces #2716's compact card).** The menu looks like the web's start and pause menu:
  the picture of the entrance under the veil, the text column with "Välkommen till Lunden." / "Pausmeny", the player's
  row, the two start buttons, "Inställningar & kontroller", "Fler val" (closed at the start, open in the pause), the top
  list, the foot links and the QR code; settings, controls and privacy are the web's white dialogs over the dimmed page
  (`Pages` index 1, 3 and 2; 0 is none of them). `python/menu_look.py` holds every size and colour as the web's CSS
  values. `FitStage` scales the stage so that a CSS pixel is a screen pixel in windows under 1080 px high and grows
  above that; the title follows `clamp(44px, 5.6vw, 76px)`, and the page and the dialogs scroll when a window is
  lower than they are. `ui-art/menu-art.cjs` (Windows Chrome) draws the pictures from the web's files, and `build_ui.py`
  fails when the web's picture or the styles it drew from have changed (`art.json`). **Fonts:** Segoe UI and Georgia may not be shipped, so
  Selawik and Gelasio (SIL OFL, the same letter widths) stand in for them; run `build_menu_fonts.py` in the whole
  editor when a font changes. **Deviations:** the second start button is Utseende, not Touch; settings the web lacks (resolution, frame rate, minimap,
  mouse, volumes) use the web's `.menu-btn` box; Kontroller is a dialog of its own; the player's picture is a neutral
  portrait; icons are Noto Emoji; the top list shows "Flest klara vardagsuppdrag" (`ShowBoards`), the list the launcher has; like the web's `.lb` it holds
  all ten rows in a scroll box 310 px high with the thin bar 12 px right of the values (#3186, `BoardScrollHolder`).
  **Views opened from the menu** keep their own builders and layouts; `build_menu_views.py [--check]` gives them the same typeface,
  card, buttons and inputs. Run it after a builder that has made its widget anew.
- **Menu** (`WBP_LundenMenu`). `Open(Start)` shows the web's introduction (#2716: kicker, "Välkommen till Lunden.",
  the description and the highlights, as `#overlay` at a first visit) / Spela, or its pause texts ("Pausmeny") /
  Fortsätt, the name field
  (from `BFL_LundenSave.GetPlayerName`), Inställningar & kontroller, the `menuButtons` rows and Avsluta; it pauses the game, sets
  UI-only input with keyboard focus on the first button and shows the mouse cursor. `Close()` saves the trimmed name
  when it changed and gives control back. Keyboard: Tab/arrows move the focus, Enter/Space press, Esc (`OnKeyDown`)
  goes back one step (settings → main page → play), as the web's Esc starts the game from the start screen.
  **Kontroller** (#2716, in the settings as on the web) is the web's control help (`#instructions`) adapted to the Windows bindings, from
  `tools/unreal-engine/help-contract.json`: `node tools/unreal-engine/help-contract.mjs [--check]` reads the web's
  start/pause texts (`src/main.js` `showMenu`, `#overlay`) and its keyboard rows, ties each Windows row (keyboard and
  mouse, then Handkontroll) to the web row it adapts and to the build lines that bind its keys (it fails when one of
  them is gone), and lists the web rows the Windows game does not have (jetpack, spider suit, arrow-key turning,
  weapons/throwing, M, F, Tab) with the reason. The list scrolls (Page Up/Down, arrows, the D-pad, the wheel).
  **First time:** `OpenStart()` opens the start menu and, while the setting `help.seen.<player id>` is not `true`,
  shows Kontroller on top once and stores it, so each new profile meets the controls once and an existing profile
  reaches them again through "Visa instruktioner". × or Esc returns to where it was opened from. The game
  stays paused until Spela or Fortsätt. `tests/test_help.py` (-WithRhi) checks the texts and rows, the first-time
  page, the way back to it, and plays every keyboard and mouse row; `tests/help-web.cjs` takes the web's pictures.
  The widget with the keyboard's or the gamepad's focus has an amber frame (`FocusRing`, #2817; #3122: the web's `:focus-visible`, so not after a mouse click, `KeyNav`):
  `UpdateFocusRing` (Tick) finds it in build_ui.py's list and lays the frame round its cached geometry. A new focusable widget goes into that list.
  Keys and the pad stay in an open dialog (navigation rule Stop, #3122).
  **Keys in the views (#3125).** `build_menu_views.py` gives every view the menu opens (not Djurbok, which has its own) the same keys:
  its first control takes the focus, arrows and Tab stop at its edge, and Esc or the pad's B closes it. `RestoreCard` then puts the focus back on
  the button it was opened from (`LastFocus`, set by the focus ring). Text fields keep the focus on Enter
  (`ClearKeyboardFocusOnCommit` off): Slate's default drops it, which left the paused game without keys. A new view goes into that script's
  `VIEWS`, `CLOSE` and, unless it focuses a button itself, `FIRST`. `test_menu_keys` opens them all ([pictures and the played keys](../verification/3125/README.md)).
- **Settings** (saved at once through `BFL_LundenSave.SetSetting`, applied at once and again at every start by
  `BFL_LundenSettings`):

  | Key | Values | Effect |
  | --- | --- | --- |
  | `graphics.mode` | `auto`/`manual` (#2525) | absent: `manual` when `graphics.quality` is saved (older saves keep their level), else Auto, like the web's default |
  | `graphics.quality` | 0–4 = Lägsta, Låg, Medel, Hög, Ultra (`QUALITY.names`) | the manual level: Unreal overall scalability Low … Cinematic; absent: the engine's own level. Auto never writes it. Lägsta keeps `r.ShadowQuality=1`, `r.LightFunctionQuality=1` and two 1024 shadow cascades (`Config/DefaultScalability.ini`, #2590): the engine's 0/0 let the sun shine through walls and roofs indoors, and its single 512 cascade still leaked through thin walls |
  | `graphics.auto` | 0–3 | the level Auto chose last, applied at the next start in Auto (written by Auto only; absent: the engine's level, at most Hög) |
  | `graphics.fps` | `60`/`30` (default 60) | Auto's frame target: its budget is 1/target s. A load budget, not a cap (the web's `lunden.quality.fps`) |
  | `graphics.resolution` | `WxH` | `GameUserSettings` screen resolution; the button steps through the monitor's full-screen modes in Helskärm and the convenient window sizes in Fönster (#3136) |
  | `graphics.window` | `fullscreen`/`windowed` (#3136) | Skärm: Helskärm (borderless at the desktop size; a smaller full-screen mode from Upplösning is exclusive full screen at that mode) or Fönster (a convenient window size). `ApplyGraphics` sets it before the resolution. F11/Alt+Enter change the window, and `SyncWindowChoice` (the 0.25 s `CheckMouse` timer and the menu's Tick, idle under automation) saves the new mode with its resolution. Absent (older saves, the first quarter second): the old guess, the desktop size borderless and a smaller one in a window |
  | `hud.fps` | `true`/`false` (default true, the web always shows it) | the FPS text, 0.5 s windows (`HUD_FPS.everyMs`) |
  | `mouse.sensitivity` | factor 0.25–3 (default 1) | `BP_LundenPlayer.LookDegrees` = the export's `mouseSens` in degrees × factor (*assumption*: the web has no speed setting) |
  | `mouse.invertY` | `true`/`false` | `IMC_LundenInvertY` (MouseY → #2284's `IA_LundenLookY`, negated) at priority 1; it consumes MouseY before `IMC_LundenPlayer` |
  | one key per `volumes` row | 0–1 (default 1) | a SoundMix override in `SM_LundenVolumes` for the row's sound class and its children |

  The game also keeps Unreal's own `GameUserSettings.ini`, but the save slot is the source: every start re-applies it.
- **Auto graphics and frame target (#2525).** Grafik is the web's row of buttons Auto, Lägsta, Låg, Medel, Hög, Ultra (`ChooseQuality`,
  `src/qualitysetting.js`) with "Auto: just nu Hög. …" under it; Bildmål is 30 or 60 FPS (`ChooseTarget`). Auto uses the
  engine's own overall scalability levels and stays within Lägsta–Hög (Ultra is a manual choice, as #1512).
  `WBP_LundenHud.UpdateAutoQuality` runs on the HUD tick while Auto is on and the game is not paused (the menu pauses):
  it ports `src/quality.js` with `QUALITY.auto`'s numbers (`AUTO` in `build_ui.py`): 1 s windows after a 0.6 s
  settle; a window is over at mean > 1.3 × budget or ≥ 20 % hitches (≥ 3 × budget); two over windows step down and
  block steps up for 20 s; five headroom windows (mean ≤ 1.1 × budget, no hitch) start a trial one level up that is
  kept after three headroom windows and otherwise reverted with a 60 s backoff (doubling to 600 s); frames over 0.25 s
  are stalls and only restart the window. **Deviations:** the mean replaces the web's median (Blueprint has no float
  sort; stalls are excluded instead), and there is one knob, so the web's CPU/GPU step kinds and response check are not
  ported. Under automation (`BFL_LundenSettings.Automated`, the start menu's `SUPPRESS` words) the regulator stays
  idle and the start level is not capped, so other tests and captures keep their own scalability level; `test_ui`
  turns it on with `SetAutoLive` and feeds synthetic frame times.
- **Compass** (`WBP_LundenHud`, top right, 64 px). Bearing = `PlanNorth` + 90 + control yaw, normalised to 0–360: the
  web's `DAY.planNorth − yaw` with the web yaw = −90 − Unreal yaw (`coordinates.mjs`). `PlanNorth` is the export's
  `site.planNorthDeg`. The rose (red north needle) turns by −bearing and the upright letters N, Ö, S, V sit at
  (sin, −cos)(cardinal − bearing) × 24 px, as the web's rose. Event Tick updates it (Slate does not tick widgets under
  `-nullrhi`, so `test_ui` calls `UpdateCompass` itself; the GPU capture shows Tick running).
- **Extension list** `tools/unreal-engine/ui-extensions.json` (`formatVersion` 1, decided here). `menuButtons`
  `{name, label, desc, icon, place, widget, owner, what}`: a button `Ext<name>` that
  creates `widget` (a UserWidget class) with the menu's player as owner at Z 20 over the open menu; the widget removes
  itself when done and the menu keeps the input. `place` (#3122): `start` beside Spela, `player` in the player's row,
  `more` (default) under Fler val, `settings` in the settings' last section; `icon` is a picture in `ui-art/icons`.
  The page and its dialogs (`Front`) are hidden while the widget is in the viewport (`Extension`, `RestoreCard` on Tick, #2971). #2291 adds its appearance button here. The `Privacy` row uses
  `page: Privacy` in place of `widget`. It opens a scrollable page in the start/pause widget, with Page Up, Page Down
  and Back. The UI builder reads the shared room description directly from the static web dialog in `index.html`
  (`data-privacy="shared"`) and appends its Windows-only template. The rendered text contributes to the build stamp.
  The Windows text describes the launcher’s connection after Play and its `--offline` option (#2292). Refresh the
  disclosure when the data exchanged by #2293 or the launcher's crash reports (#2711) change. `volumes`
  `{key, label, soundClass, owner, what}`: a slider; with a `soundClass` the volume is applied to that class.
  Since #2287 the three rows name `/Game/Lunden/Audio/SC_LundenMaster`, `SC_LundenMusic` and `SC_LundenEffects`
  ([Footsteps, wind and outdoor sound](#footsteps-wind-and-outdoor-sound-2287)); the engine's own `Master` cannot be the
  root, because a mix override reaches only the classes in its `ChildClasses` and that engine asset cannot list project
  classes. A changed list rebuilds the UI (two runs, below).
- **Minimap shortcut (#2333).** K toggles minimap visibility during play. It preserves the saved `hud.map` setting,
  which remains available in Settings and is applied at startup.
- **Measuring (#2333).** Q enables or exits measuring mode. Each left click traces complex collision along the
  camera aim, up to 100 metres, skipping actors marked hidden in game. The HUD projects the two points and their
  connecting line across the player viewport and displays the distance in metres. A miss keeps the current points.
  A third hit starts a new pair. The measuring input context has priority 3, prevents object use and is removed on
  Q or when the pause menu opens.
- **Online players (#2333).** After Play, the HUD shows the count of active players in the existing multiplayer room,
  including the local player after the welcome. Away players are excluded. The launcher writes the count in the
  `Visitors` row of the existing local `peers.csv` table. The HUD hides the count on pause, offline, and when running
  with an older launcher whose table lacks that row. Build `build_network.py` before `build_ui.py` to supply the
  pawn component's `OnlineVisitors` property. The web's separate site-visitor count stays on the web service.
- **Gamepad (#2334).** `build_gamepad.py` writes `Player/BPC_LundenGamepad` (a `player-extensions.json` row on the
  character): the left stick walks (analogue), the right stick looks (dead zone 0.2, squared, 160 / 110 degrees a second,
  *guess*: the web has no gamepad; pushed up looks up: Windows' XInput gives `Gamepad_RightY` < 0 for up, so the pitch
  takes the opposite sign, #2870; the menu's "Invertera musens höjdled" stays mouse-only and the web has no such
  setting), X is E (`UseDoor`, which also reaches the rest, #2917), A and B stand up from a rest. Jump (A), crouch (B) and
  run (LB) are rows of `IMC_LundenPlayer`, Start (menu), D-pad up (map) and right (measure) of `IMC_LundenUI` and RT (pick)
  of `IMC_LundenMeasure`. In the menu Slate's own pad navigation moves the focus and A presses; B and Start go back
  (`OnKeyDown`). Build order: `build_gamepad.py`, `build_player.py`, `build_ui.py` (two runs). `test_gamepad` injects the
  pad keys with real XInput's signs (right stick up is `Gamepad_RightY -1`). `test_gamepad_play` (#2617) covers the
  rest of play: X sits on a sofa and A or B stands up without a jump
  or a crouch, X opens the power cabinet, trips it and a held X repairs, D-pad up and right toggle map and measuring,
  RT places points. It also drives the menu through Slate itself: a `WidgetInteractionComponent`'s `PressKey` is a
  virtual Slate user (not user 0, so its focus follows the widget the menu gives keyboard focus), so D-pad
  navigation, A on a button and on a slider, B and Start pass through Slate's navigation and `OnKeyDown` as for a pad.
  The console's `Input.+key` reports a held key as just pressed on every frame, which keeps restarting `Press`'s 1 ms
  `UseDoor` timer; the test therefore taps X before holding it, as a real pad's first frame does. Run it with RHI
  (hidden, `-RenderOffScreen`) for `Saved/Gamepad2617/*.png`. The packaged client is played with a scripted pad
  without a driver (#2815, `tools/unreal-engine/tests/packaged-gamepad/`): a test-only stand-in `xinput1_4.dll` next to a
  copy of the archive's executable (the engine delay-loads XInput1_4 and imports only `XInputGetState`/`XInputSetState`),
  fed by `PadShot.cs` on a private desktop; see `docs/verification/2815/`. A physical pad remains untested.
  Where Windows application control refuses the unsigned stand-in (LoadLibraryEx error 4551, as on solwation-w11),
  `NOPAD=1` leaves it out and the steps use the keyboard instead (#2330): `activate` posts WM_ACTIVATEAPP/WM_ACTIVATE
  to the window and `key W 2000` repeats WM_KEYDOWN and then sends WM_KEYUP. `CLOCK=2026-06-21T14:00` pauses the world clock with a
  `world-time.csv` in a players-bridge folder, as `test_world_clock.py` writes it. `run.sh` takes the first free
  editor slot. #2330's packaged routes are the `route-*.steps` beside it; their results are in `docs/verification/2330/`.
  The shared world clock across the installed signed client, a desktop web client and a mobile-emulated web client is
  checked end to end by `tools/unreal-engine/tests/packaged-world-clock/run.sh` (#2673): it extracts `Lunden.dll` from
  the installed `Lunden.exe` read-only, runs the signed launcher's own verification and `PlayerBridge` against a local
  `cloudflare/dev.mjs` behind an observing relay, then measures shared pause, away/reconnect on the same revision,
  midnight and a daylight jump (`docs/verification/2673/`). The launcher drops a player that has not moved for
  `StillnessMs` (120 s) to away, so the KeyShot steps nudge A/D between 45 s cue holds while slow web captures run.
  Prompts follow the last input device (#2816): the component's `Device` tags it `Lunden.Pad` after a pad button or a
  stick past the dead zone and drops the tag after a bound keyboard key, a mouse button or mouse movement. The HUD's
  `PadActive` and `BP_LundenPower`'s `PadActive` read the tag, so the use prompt says "X · Använd", the fuse box "Håll X
  för att laga" and measuring "Tryck RT på … · Styrkors höger avslutar" (re-read every frame while measuring).
  `test_gamepad_prompts` reads each prompt with the keyboard, after a pad key and after a keyboard key
  (`Saved/Gamepad2816/`).
  Features that read their own keys (#2818) take the pad's equivalent from `pad_input.py`: X for E, RT for the left and
  LT for the right mouse button, A for the space bar, the left stick for the arrow keys and D-pad down for a wheel notch.
  None of these collide with the gamepad component, the player's mapping context or the UI's (X and RT keep their shared
  meaning, as E and the left button do). Football (X take/release, RT kick, LT pass), boule (X throw/collect), fishing
  (X rod/reel/catch, RT cast), the lounge TV (X power, D-pad down programme) and the Lime blocks game (X open/leave, A
  play/drop, stick move/turn; on the shared computer D-pad left / right / up for the start page, Klossar and power off,
  #2691) use them; each Blueprint has a `PadActive` like the fuse box, and the football hint, the
  boule board, the fishing prompt and the Lime help switch words (boule and Lime redraw through `FollowDevice` when the
  device changes). `test_gamepad_features` plays each with injected pad keys (`Saved/Gamepad2818/`). The torch's
  left click (#2827): `BPC_LundenHand`'s tick sends an RT press to `TryFlashlightClick` once until RT is let go
  (its own `PadTriggerHeld` latch; an injected key reports just-pressed and down a frame apart), since the controller's click binding knows
  only the mouse, and the click latch reads RT as well as the left button, so a held RT toggles once.
  The inventory's lamp hint says "RT · Tänd/släck" instead of "Vänsterklick · Tänd/släck" while `PadActive`; a device
  change marks the inventory row dirty so it redraws. `test_gamepad_features`' flashlight section covers both
  (`LUNDEN_GAMEPAD_FEATURES=flashlight` runs it alone). Still on the keyboard: furniture editing's typed chat
  commands; selecting and placing furniture already goes through the controller's `UseDoor`, so X does it.
  `RestPrompt` in `WBP_LundenHud` (#2829) names E's action at a seat, a sofa or a bed: it asks `BPC_LundenRest.PickSpot`
  and gives the web's words, "Tryck E för att sätta dig i soffan", "bädda" at a rumpled bed (`BPC_LundenBedCare`).
  The words come from the export's `spawn.rest.spots` when `build_ui.py` runs, so a changed spot needs a rebuilt HUD.
  E goes to the hand before the seat (#3117): with a thing to take up or the indoor cat in view the words are
  "E · Använd", and with a thing in the hand or another player in view (who has a menu) there are none.
  The HUD follows the web's rule from #3154 (src/main.js `updateFocus`). E's simple actions, which are a door, a seat,
  a bed, the desk sheet or a thing to take, leave the crosshair clear: the use prompt stays hidden. A door's refusal
  ("Skjut in lådorna först") still shows. While resting the prompt names the way up, "Mellanslag – res dig" ("A – res dig"
  on the pad), and at a door it adds that to "Använd". `test_rest_pieces.py` (-WithRhi) checks `RestPrompt`'s words and
  the hidden prompt for the keyboard and the pad. `test_gamepad_prompts` checks the hidden prompt at the fuse box. The furniture has no collision for the view ray, so `build_interaction.py` lays a thin
  `rest-cover:` plate over each closed drawer under a rest spot (#2977: the bed's two and the daybed's one); without it
  E at the bed's edge opened the drawer through the mattress. `test_avatar_lie.py` sits there with one press.
- **Remaining G08 work:** inventory bar (#2337), presence (#2349)
  and leaderboard (#2343) on the start screen, and compass visibility
  during calendar events (#2359). Touch remains part of the web UI. Chat is tracked with multiplayer in #2293.

```text
git lfs lock unreal/Lunden/Content/Lunden/UI/BFL_LundenSettings.uasset unreal/Lunden/Content/Lunden/UI/WBP_LundenHud.uasset unreal/Lunden/Content/Lunden/UI/WBP_LundenMenu.uasset unreal/Lunden/Content/Lunden/UI/BPC_LundenUI.uasset
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_ui.py [<measurements.json>] [--force | --check]
copy tools\unreal-engine\tests\test_ui.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_ui
THREE_DIR=<node_modules/three> node tools/unreal-engine/tests/compass-rule.test.mjs [Saved/ui-result.json]
```

**Two runs per rebuild.** Python cannot clear a widget tree, and an asset deleted in an editor session cannot be
created again in that session. A run whose inputs (script, `ui-extensions.json`, export values) differ from
`UI/build-stamp.json` therefore deletes the four Blueprint files and ends with `LUNDEN_UI_RUN_AGAIN`; the next run
builds them from nothing and ends with `LUNDEN_UI_OK`. Unchanged inputs log `unchanged, nothing saved`; `--check` also
compares `Lunden.SpecHash` on `BPC_LundenUI`. A fresh project needs one more run, because Unreal lists a new input
action's event node only after an editor restart. Other builder findings (5.8.4): text blocks and boxes are not
Blueprint variables by default and Python cannot change that, so every text the graphs rewrite sits in an
`InvalidationBox` (a variable class) read with `GetContent`; `Assign On Clicked` gives every new event the same name
unless the Blueprint is compiled between them; `IMC.default_key_mappings.mappings` holds the mappings in 5.8.

Results: [Menus, settings and compass](../verification/2286/README.md) · [Controls, minimap and measuring](../verification/2333/README.md).

## Footsteps, wind and outdoor sound (#2287)

The web synthesises every sound with Web Audio and plays no sound files (`src/audio.js`). G09's release-1 part brings
three of them to Unreal as procedural MetaSounds with the web's own numbers: footsteps that change with the surface,
the outdoor wind and the outdoor bed (Höje å and the far city), plus a simple room reverb. #2287 owns
`/Game/Lunden/Audio/`, `build_audio.py`, `export-audio.mjs` with its `audio-params.json`, `tests/test_audio.py`,
`tests/test_audio_render.py`, `tests/audio-render-compare.py`, the `Audio` row of `player-extensions.json` and the
sound classes of the three `volumes` rows of `ui-extensions.json`.

- **Numbers from the web's modules.** `export-audio.mjs` imports `src/config.js` (`FOOTSTEPS`, `PLAYER.strideWalk/strideRun`,
  `WIND_SOUND`, `WIND.power`, `AMBIENT_BED`, `ROOM_REVERB`, `SEASON`), `src/riverbridge.js` `riverPath` and the teleport
  limit of `src/main.js` `footsteps()`, and writes `tools/unreal-engine/audio-params.json`. The file also holds the web's
  own answers of `footsteps.js pickStep` (1,152 cases), `windsim.js windPower`, `windsound.js windStrength / gustAt /
  windSoundParams` (324 cases) and `ambientbed.js riverBabbleParams / trafficLevel / cityHumParams / distToPolyline`.
  `--check` fails when the file no longer matches the web. `build_audio.py` turns the constants into MetaSound node
  defaults and into graph literals, and the tree feet come from the export (`measurements.json` `vegetation.trees`).
- **Footsteps** (`MS_LundenStep_<profile>`, one one-shot MetaSound per `FOOTSTEPS.profiles` entry: `wood` = parquet,
  `hard` = tile, paving, stone and the garage, `grass`, `gravel`, and `stair`, `wet`, `snow`, `snowCold`, `leaves`).
  Each is `synthFootstep` built by the MetaSound builder. The sine body glides exponentially from `hz × v` to `endHz` over
  `duration`. White noise goes through a low-pass biquad at `cutoff`, and the web's Q (dB for a low-pass, as the Web
  Audio spec defines it) becomes the exact Unreal bandwidth for that cut-off. Both rise linearly to their peak × `v` over
  `attack` and fall exponentially to `releaseFloor` at `duration`. Then come the `grain` crackle and the `partial`
  (squeak, stair ring). `v` = 1 ± `variation` is drawn on every play. *Approximations:* the envelopes are block-rate
  (5.3 ms segments, interpolated). The crackle is a triangle between one random trough per step and 1, where the web
  draws a new trough each time. The web's last 30 ms from −80 dB to 0 is left out.
- **`BPC_LundenAudio`** (character, `player-extensions.json` row `Audio`). Every tick it adds the ground covered while
  `IsMovingOnGround`. A jump of more than `teleport` (0.5 m) between frames counts as nothing. A step sounds every
  `StrideWalk` (62 cm), or every `StrideRun` (95 cm) while `Running` (Shift). The step asks #2300's
  `BPC_LundenStepSurface.FeetInfo` for the class and runs the transcribed `PickStep` (stair in a core, snow, wet hard
  ground, autumn leaves on grass or gravel, else the surface). Then it plays that profile's MetaSound with
  `PlaySound2D` at `FOOTSTEPS.gain` × the web master, and records `StepCount`, `LastProfile` and `LastStepSound`. The weather comes from
  the world's `BP_LundenSky` (`WindSpeed`, `Wet`, `Month`, `Hour`; `UseSky` off lets a test set them). `SnowCover` and
  `Temperature` come from `BP_LundenRealWeather` (#2609: the snow cover, and the real temperature or 10 °C, the web's
  `weather.temp ?? 10`) while `UseSky` is on.
- **Wind and outdoor bed** (`MS_LundenWind`, `MS_LundenAmbience`, looping, started with `SpawnSound2D` at BeginPlay).
  Every `WIND_SOUND.every` (0.25 s) the component computes `windSoundParams` from the sky's wind and the web's gust
  sweep. The other inputs are the month's leaf cover and `treeNearness` to the exported trees. The component also
  computes `riverBabbleParams` from the distance to Höje å's centre line and `cityHumParams` from the hour. It pushes
  them with `SetFloatParameter`, and the MetaSounds ease to them over `WIND_SOUND.ease` / `AMBIENT_BED.ease`.
  `Indoors` is `not FeetInfo.Outdoor` (a flat, stairwell or garage), which applies the web's one indoor model: lower
  gain and a lower low-pass ceiling. *Approximations:* the ease is linear (`InterpTo`) where the web's
  `setTargetAtTime` is exponential. Tree nearness uses every exported tree, where the web uses `treeFeet` alone. A
  moving cut-off uses the engine's Q-to-bandwidth node, which leaves out the small `w0 / sin w0` correction.
- **Wind through an open sash** (#2320). The audio builder uses the existing interaction IDs, top pivots and lower
  rail positions from the window export. Each open sash has a stationary mono `MS_LundenWindowWind` at its centre.
  The sky's wind speed and gust set its low-pass and gain every 0.25 s. Closing one sash fades that voice in 0.4 s.
  The inverse attenuation matches the web's 1.2 m reference distance and 1.2 rolloff up to Unreal's 50.2 m cull
  distance. `test_window_audio.py` exercises two sashes in the composed map and changes the sky's wind. Running
  it with the silent mixer settings from `test_audio_render.py` also checks live voice identity and position.
- **Remote footsteps** (#2335, `peer_audio.py`). The primary player's audio component follows the position of each
  figure from the existing snapshot receiver. Walking and running use the web's stride thresholds. Crouched, resting
  and away figures are silent, as are teleport-like motion and steep vertical motion. The existing surface sensor
  picks the step at the remote figure's feet. `ATT_LundenPeerStep` gives the mono MetaSound its position, Web Audio's
  inverse distance curve, and a send to the listener's selected room. Distance fading, voice admission and the
  eight-voice cap come from `SOUNDS`. For a directly left source the component moves only the
  playback origin forward by 0.1% of the listener distance to compensate for Unreal 5.8.4's zero-projection panning
  behavior. Surface and gain use the foot position. The stride survives short pauses between
  receiver snapshots and resets when the figure stops.
- **What lies between** (#2633, `peer_audio.py` `PeerStepOcclusion`). `soundocclusion.js` `occlusionFor`'s parts with
  `OCCLUSION`'s numbers (`audio-params.json` `peerSteps.occlusion`), once when a step starts. Unreal has no acoustic
  cells, so one visibility trace from the camera to the playback origin decides: a hit door leaf (an actor, or its
  parent, tagged `interact:door…`) is `door`; a clear line through an exported doorway (`DoorwayA/B`: every swing and
  sliding door of `measurements.json`, threshold to head height) is `openDoor`; any other hit is `wall`, or `facade`
  when `StepInfo`'s `Outdoor` differs between the listener's and the source's feet; indoor ↔ outdoor with a clear line
  and no doorway (an open window) is `facade`; both indoors and more than `floorGap` apart in height adds `floor`. The
  losses add up to `maxDb`, the lowest cut-off wins (at least `minHz`), and the voice gets the gain and
  `SetLowPassFilterFrequency`. The stock attenuation occlusion is off. *Approximations:* Unreal's source low-pass is a
  one-pole filter where the web uses a biquad (Q 0.7); furniture in the sightline counts as a wall, where the web ignores
  it within a room; the web's same-storey room/wall-segment test and its asymmetric storey test (a listener below a
  source hears it unoccluded) are replaced by the trace. `LastPeerStepParts`, `LastPeerStepOcclusionGain` and
  `LastPeerStepOcclusionHz` record the last estimate for tests.
- **Positioned one-shots** (#2839, `room_audio.py`). Cupboards, drawers, doors, the lift, the power cabinet, the curtain
  runners, the coffee machine and the ponies' whinny call `BFL_LundenAudio.PlayRoomSound(Sound, Location)` in place of
  `PlaySoundAtLocation`. Use it for every new positioned one-shot. It finds the player's `BPC_LundenAudio`, whose `SoundOcclusion`
  gives `occlusionFor`'s parts, and starts the sound with their gain and low-pass; without a player component it plays
  the plain sound. Inside L1007 the web's own data decide: the room raster (`room-sound.json`), the wall segments
  (`sonos-contract.json`) and the doorways, where a door is shut when its leaf stands in the opening. Outside the home
  it uses the step sensor's classes, as the remote steps do (*approximation*). `ATT_LundenStorage` sends to the room at a manual
  1.0. After a change to walls, doors, rooms or storage, run `tests/room-sound-browser.cjs` again (`--check` compares), then
  `build_audio.py --component-only`. [Comparison with the web](../verification/2839/README.md).
- **Hail and thunder** (#2402, `weather_audio.py`). Hail is weather.js's rain sound for the kind `hail`: the same
  rain path of `MS_LundenAmbience`, `hail.loud` (1.6) times louder and low-passed at `hail.cutoff` (9 kHz) outdoors;
  indoors it keeps the rain's 0.3 and 900 Hz. Thunder is `MS_LundenThunder`, one one-shot MetaSound of `sfx.thunder`:
  after `Delay` s a high-passed crack when `Near` is over 0.6, a low-passed rumble whose length, cut-off, level and
  attack follow `Near` (a fixed 160 Hz cut-off when `Inside`), and three rolls at random places in the rumble. Each
  burst is a fresh white noise with the web noise()'s linear attack and exponential fall to 10⁻⁴; `Inside` scales
  the whole by 0.45. `export-audio.mjs` gets the numbers by running the web's own `sfx.thunder` against a recording
  stand-in for the AudioContext. It fits them to that shape and fails when a grid of captures no longer matches, so a
  changed web thunder cannot pass unnoticed. The hail factors, the storm rule and the 343 m/s are literals in
  `weather.js` and are read from its text, as the teleport limit is. `BPC_LundenAudio` runs weather.js's strike
  clock. While `Storm` and `Rain` > `thunder.strike.minRain` (0.5), `NextStrike` counts down. A strike draws the
  distance (400–4000 m), sets the nearness and the delay (distance / 343 m/s), and draws the next strike (6–22 s, the
  first one at BeginPlay). It then plays the thunder with `CreateSound2D`, the parameters and `Play`, in
  `SC_LundenEffects` at the web master. **Sky coupling (#2439):** `ReadSky` reads Hail/Storm from
  `BP_LundenSky`. The same Strike calls FlashSky before the optional sound-device branch,
  setting FlashT0 and FlashK=`0.35 + 0.65 * ThunderNear`; the sky follows the source envelope
  in real DeltaSeconds, independently of calendar TimeScale. Hail/Storm sky toggles are
  mutually exclusive and use the existing rain amount. [Actual tests and flash images](../verification/2439/README.md).
  Our car's cabin (`cabinMix`) is not ported, so thunder has no `level` input.
- **Room** (*guess*, a simple form of `ROOM_REVERB`'s convolvers). `ZoneFor` is `indoorRoomClass` from the same surface
  class: a core is `concrete`, an indoor hard floor is `bright`, any other indoor floor is `soft`. Outside that,
  `roomreverb.js`'s courtyard rectangle gives `courtyard`, and the rest is `open`. A change of zone calls
  `ActivateReverbEffect(RE_Lunden<Zone>)`, or `DeactivateReverbEffect` for open, over `ROOM_REVERB.fade`. Each
  `RE_Lunden*` takes decay = `rt60`, gain = `wet` × `REVERB_TAIL_MATCH[zone]` (#2633), late delay = `pre`, HF decay
  ratio = `damp[1] / damp[0]`, and for the courtyard the first slap echo as the reflections. The web's convolver
  normalizes its impulse response (Web Audio's −58 dB calibration), so `wet` = 0.5 is a quiet room there, while
  Unreal's plate reverb at gain 0.5 left a step's 0.30–0.65 s tail 8–23 dB above the web's (#2335, #2790). The factor
  is measured so that this saved tail matches the web's at the same source and listener. The plate reverb cannot
  decay as fast as the short web rooms (DecayTime 0.1 still rings about 1.6 s on a step), so `soft`, `bright` and
  `courtyard` keep less early and more late reverb than the web around the matched window; `concrete` (stairwell,
  lift) follows the web's decay closely. Measurement: [docs/verification/2633/](../verification/2633/README.md).
- **Sound classes and volumes.** `SC_LundenMaster` (root) > `SC_LundenEffects` (2D reverb send 1, as the web sends
  every effect to the room) > `SC_LundenAmbience` (send 0: the beds are dry on the web) and `SC_LundenMaster` >
  `SC_LundenMusic`. The steps are in Effects, the loops in Ambience. The menu's three sliders (#2286) now apply to
  Master, Effects and Music, and a slider applies to its class's children too. The engine's own
  `/Engine/EngineSounds/Master` is not the root, because a mix override reaches only the classes in its `ChildClasses`
  and that engine asset cannot list project classes. A sound added later should use one of these classes, since a sound
  without a class plays in the engine's Master, outside the Huvudvolym slider.
- **Decided here (can be overturned in one sentence).** No `Maps/Zones/Audio` sub-level: the web's beds follow the
  listener and its rooms come from the surface data, so the sources live on the player and `L_Lunden` is untouched.
  Every path carries the web's unmuted master gain (0.8): the step volume, the wind bed and the river/city bed in
  their MetaSounds, `RainGain` and the window voices. The engine's Master and Effects sliders still scale them.
  `DefaultEngine.ini` sets Web Audio's mixing laws (#2320): a mono 2D source reaches both channels at full level
  (`MonoChannelUpmixMethod=FullVolume`; the engine's unset default is Linear, 0.5 each), a positioned source pans
  with the equal-power law (`PanningMethod=EqualPower`, the web's `PannerNode` `equalpower`), and no platform headroom
  is taken (`[Audio] PlatformHeadroomDB=0`; `BaseWindowsEngine.ini` has −3 dB). Sources: `AudioMixerChannelMaps.cpp`,
  the pan law in `AudioMixerDevice.cpp` and the headroom in `AudioMixerSource.cpp` `UpdateVolume`.
- **Builder findings (5.8.4).** The MetaSound builder works headless (`MetaSoundBuilderSubsystem` +
  `MetaSoundEditorSubsystem.build_to_asset`). `BuildToAsset` only creates assets: the builder's own overwrite refuses a
  saved asset, and a package deleted in the session cannot be created again. `build_audio.py` therefore removes the old
  file of a MetaSound that nothing has loaded and rescans the registry first. It decides from
  `Audio/build-stamp.json`, so nothing is loaded before that step. The Biquad Filter node is major version 2. In
  Blueprint, a pure node runs again for every reader, so the moved distance is stored before `LastPos` moves on. A PIE
  test sets component variables with `PropertyAccessChangeNotifyMode.NEVER`, because the editor's change notification
  rebuilds the actor's components and leaves a stale copy.
- **Remaining audio work** includes the simulated temperature for the cold snow step without real weather (#2609 follow-up), landing sounds (#2293), music, radios,
  animals, the playroom zone (with the playroom's port, #2352), occlusion for the Nerf sounds (they keep their own attenuation) and the lift hum's room send (dry on the web, #2790). The positioned window voices
  use the wind model through each open sash.

```text
THREE_DIR=<node_modules/three> node tools/unreal-engine/export-audio.mjs [--check]
git lfs lock unreal/Lunden/Content/Lunden/Audio/<every .uasset>
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_audio.py [--force | --check | --component-only]
copy tools\unreal-engine\tests\test_audio.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_audio
```

`--component-only` reuses the saved sounds. It writes `BPC_LundenAudio.uasset`, `ATT_LundenPeerStep.uasset` and the
four small `RE_Lunden*.uasset` room effects (#2633), so take those six LFS locks before this build. The step surface, sky and #2292's
peer receiver and figure classes must already exist.

A new or changed `player-extensions.json` row needs `build_player.py`, and a changed `volumes` class needs `build_ui.py`
twice (each with its own LFS locks).

**Listening without the speakers.** `run-tests.ps1` and `run-python.ps1` start the editor with `-nosound`, so
`test_audio` checks which MetaSound starts and with what parameters. `test_audio_render.py` renders the sounds to WAV
files. It needs an audio device, so it is started like run-tests without `-nosound`, and it refuses to run unless
`au.LinearGainScalarForFinalOutut` is 0. The mixer multiplies every buffer it hands the device by that value
(AudioMixerCore `FOutputBuffer::MixNextBuffer`), while the submix recording is taken earlier. The hidden editor never
has the focus, so `UnfocusedVolumeMultiplier=1.0` and `bAllowBackgroundAudio=True` are also needed; without them every
source renders at volume 0. It runs with `-RenderOffScreen` (the GPU, no window) rather than `-nullrhi`: without a
drawn game viewport the engine never moves the listener to the player's camera, so a positioned source such as a
window voice is heard from the wrong place (#2320 measured it 19 dB low and panned hard left). The same command with
`test_window_audio` instead runs that test with a live mixer:

```text
UnrealEditor-Cmd.exe <uproject> -EnablePlugins=PythonAutomationTest "-ExecCmds=Automation RunTests Editor.Python.Lunden.test_audio_render; Quit" "-TestExit=Automation Test Queue Empty" -unattended -nosplash -nop4 -RenderOffScreen -dpcvars=au.LinearGainScalarForFinalOutut=0 -ini:Engine:[Audio]:UnfocusedVolumeMultiplier=1.0 -ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorMiscSettings]:bAllowBackgroundAudio=True
python3 tools/unreal-engine/tests/audio-render-compare.py unreal/Lunden/Saved/audio-render <out>
```

Copy `tests/test_peer_audio.py` to `Content/Python` and run the same silent mixer command with
`Editor.Python.Lunden.test_peer_audio`. It drives synthetic snapshot rows through the installed receiver in the
composed map and measures positioned steps through the real L1007 door. The test saves three takes per case and
their listener/source coordinates to `Saved/peer-audio`. Serve the web checkout locally with `node_modules/three`
available and run the equivalent Web Audio renders at the Windows positions:

```text
tools/browsertest.sh node tools/unreal-engine/tests/peer-audio-browser.cjs <base URL> <Saved/peer-audio/render-params.json> <Import/measurements.json> <web.json>
python3 tools/unreal-engine/tests/peer-audio-compare.py <Saved/peer-audio> <web.json> <comparison.json>
```

**Packaged game, two clients (#2632).** A Shipping build has no console and no submix recording, so it is
measured from outside. WASAPI process loopback (`VAD\Process_Loopback`) records the game process's own output while
its Windows audio session is at 10⁻⁴. The capture follows the session volume linearly, so nothing reaches the
speakers. The game runs on a private desktop and never has focus. Its `-UserDir` therefore needs
`Saved/Config/Windows/Engine.ini` with `[Audio] UnfocusedVolumeMultiplier=1.0`; without it the capture is all zeros.
The launcher's real `PlayerBridge` against `cloudflare/dev.mjs` gives the ordinary network path. Keep the peer's
timestamps on the Windows clock (Windows `node.exe`), because the WSL clock drifts seconds from Windows. Scripts and
results: [docs/verification/2632/](../verification/2632/README.md).

**Results (2026-11-21, UE 5.8.4).** All pure functions agree with the web's answers: 1,152 pickStep cases exactly and
the wind/bed formulas within 5·10⁻⁷. The player was tested on #2300's nine surface control points. Each point gave 2
steps per 2.5 strides (also sprinting, on the parquet), with the web's profile: parquet `wood`, tile and patio slabs `hard`,
stair tread `stair`, gravel, grass, road, garage. Wet road gave `wet`, and grass and gravel in autumn gave `leaves`.
Each point also got the web's room zone. Indoors the wind and bed are the web's indoor model of the outdoor values. The
silent render matches the web's synthesis in length (within 6 %; snow and snowCold +10 … 12 %) and in spectral centroid (−8 … +11 %, snow
−45 % and leaves −18 % from the crackle approximation). The spectrograms show the same shapes, squeak and stair ring.
The original #2287 recordings were 9.6 ± 0.5 dB below the web synth before the web master: −6.0 dB from the engine's
unset mono up-mix (Linear, 0.5 per channel, where Web Audio copies a mono source to both channels) and −3.0 dB
Windows platform headroom, the rest within one take's variation. #2320 sets the web's mixing laws instead (see
*Decided here*). The relative levels between surfaces match within ±1 dB. `build_audio.py`
is idempotent, `--check` passes, and `test_player`, `test_ui` and `build_player.py --check` still pass. Evidence:
[docs/verification/2287/](../verification/2287/README.md).

**Output level (#2320).** With the web's mixing laws in `DefaultEngine.ini` and the web's master in every path, the
silent render matches the web's synthesis: every footstep profile within ±0.8 dB (power mean of three takes per side),
the rain within ±0.6 dB outdoors and indoors, and an open sash's wind 1 m ahead 0.0 dB, centred.
`audio-render-compare.py` fails on any difference over ±2 dB. Evidence: [docs/verification/2320/](../verification/2320/README.md).
Snow steps sound since #2609: the real weather actor hands the snow cover and temperature to the audio.

**Hail and thunder (#2402).** In the same silent render, the hail matches the web's rain synthesis with the hail
parameters: −0.9 dB outdoors and +0.1 dB indoors. The thunder is compared as the power mean of four Unreal takes
against twelve web draws, because each draw has its own length and rolls. Near and outdoors (with the crack) it is
−0.4 dB; far (0.2) and indoors it is −0.2 dB. A thunder asked for 1 s late starts at 1.01 s. `test_audio` checks the hail
level and cut-off at both places and the strike rule: no strike without a storm or at only 0.5 rain, the countdown,
and 16 strikes with the web's distance, nearness, delay and next draw, outdoors and indoors. Evidence:
[docs/verification/2402/](../verification/2402/README.md).

The audio builder also mixes the web rain hiss and four rain-surface bands into the dry ambient bed. The
sky's Rain controls gain and an indoor listener receives 30% gain and a 900 Hz cutoff. Rain fades above the web
cloud deck. The player uses its vegetation/river measurements and surface sensor. An upward visibility trace
estimates overhead shelter (*guess*). Vehicle sound and sheet-metal distance wait for #2357. The headless audio
test samples the web rain-surface cases, and the silent render records the rain alone indoors and outdoors.

## Lighting, sky and weather (#2283)

G05's release-1 part: the sun and moon stand where the web puts them over Lund for the date and clock, the sky,
fog and clouds follow, rain and snow can be switched on and off, and every exported lamp is an actor with its id.
#2283 owns `/Game/Lunden/Lighting/` (including the pilot's `T_PilotClearSky`), `build_lighting.py`,
`tests/test_lighting.py`, `tests/capture_lighting.py`, `check-sun.mjs` and the `Lighting` row of `world-levels.json`;
#2307 added the evening calibration, dusk lamps, weather-driven clouds, stars and the moon's phase, `M_LundenClouds`,
`tests/lighting-shots.json`, `tests/capture-web-lighting.cjs` and `tests/crop-stats.cjs`; #2313 the daylight fill, the
sky's brightness and the locked exposure.

- **Level.** The issue planned `/Game/Lunden/Maps/Zones/Lighting`; the lamps come from the export, so the level is
  generated like #2278's and #2279's derived levels: `/Game/Lunden/Generated/Lighting/Level_lighting` (Git-ignored,
  rebuilt by `build_lighting.py`, skipped while its `build-stamp.json` matches). The Blueprints, the material and the
  parameter collection are versioned in `Lighting/` (LFS).
- **The clock, in one place.** `BP_LundenSky` reads the PC's local date and time at BeginPlay (`UseClock`, on by
  default) and runs at `TimeScale` (1 = real time, the web's `DAY.minutes` = 24 h), past midnight into the next date.
  Tests and captures switch `UseClock` off, set `Year`, `Month`, `Day`, `Hour` and call `UpdateSky` (the test
  override). `BPC_LundenSeasons` (#2295) reads the same `Now` for its date rule at game start; one source could
  later feed both.
- **Sun and moon = the web's formula.** `UpdateSky` is the web's `sunDirection` (Cooper's declination, Spencer's
  equation of time, the day-of-year 87–300 summer-time rule, `DAY.lat`/`lon`/`planNorth`) and `moon.js`
  `moonState` turned into a direction as `DayCycle.update` does. `build_lighting.py` keeps them as text and compiles
  them into Blueprint math nodes, so the graph is a literal transcription. The observer and the web's light numbers
  come from the export (`measurements.json` `site.sky`, added by #2283: `DAY.lat/lon/planNorth`,
  `LIGHTING.sky` sun, ambient and hemisphere colours, `DAY.moonlight/moonFloor/moonExp/nightAmbient`, `WEATHER.sunCut`,
  the rain and snow numbers).
  Sun by day, moon below −0.02 sun height, both dimmed by `1 − sunCut × overcast` as on the web.
  *Assumption:* the web's clear sun 3.0 is 20 lux in Unreal (`SUN_LUX`, #2386; the pilot's 8 lux left sun shadows
  invisible next to the fill); the moon and the sky's scattering scale with it.
  The Sun colour also follows the exported linear `windowDaylight.runtimeColors.sunLow`/`sunHigh`, mixed with
  `smooth(0.05, 0.4, sunHeight)`, on every `UpdateSky` (#2398). The separate Moon colour is unchanged. Native
  `SetLightColor` stores sRGB8; the lighting test reads the actual Sun component back in linear RGB and allows
  0.005 for that quantization, including the 24 December 14:00 image case. `check-sun.mjs` compares all newly
  observed solar colours with the web getter; legacy results without colour fields do not prove this new gate.
  Surface `Sun` bypasses native atmosphere transmission, which otherwise tints the already source-coloured light
  a second time. A separate `SunAtmosphere` receives the identical colour, intensity and direction for the sky
  and ordinary height fog. It has no surface lighting channels, diffuse/specular contribution or shadows;
  the original Sun and Moon remain the two directional shadow casters. Physical Sun keeps volumetric
  scattering 1 and its original volumetric-shadow flag; the visual component has volumetric scattering 0.
  With volumetric fog enabled, the corrected physical Sun colour also reaches that scattering: this does
  not claim preservation of the former extra atmospheric attenuation. The current authored fog and CPU
  verification profile disable volumetric fog. Native image and functional acceptance are tracked in #2398.
  Outputs: `SunDirection`, `MoonDirection` (unit vectors towards the body, Unreal axes), `SunElevation`, `Daylight`,
  `MoonIllumination`.
- **Sky and fill.** `SkyAtmosphere` lit by both directional lights, a real-time captured `SkyLight`,
  `ExponentialHeightFog` (denser and greyer under rain or snow, as the web greys sky and fog) and Epic's
  `VolumetricCloud` material (since #2307 with weather-driven coverage). Sky-light scale 2 and fog grey are *guesses*
  by eye against the web pictures.
- **Day-sky source mapping (#2434).** `sky_clouds.daylight` uses the exported
  linear palette and actual DayCycle low-sun glow/scatter, instead of preserving atmosphere luminance or
  fading the correction out at the horizon. At 16 November 14:00 the source Sun height is 0.1778401,
  daylight 0.9997941 and glow 0.4878290; ignoring that glow gives the wrong horizon even in clear weather.
  The source sky bypasses Neutral. The existing BeforeDOF precipitation material therefore inverts the
  complete Neutral curve (black offset, peak compression and desaturation) and cancels exposure. Negative,
  nonfinite or peak-at-least-one inverse-domain failures keep the previous sky, without clipping or fitting.
  The source dusk band/rim end at 0.16 and halo at 0.17 bound the transition; night, high-flight and the
  atmospheric Sun-disc cone retain their existing paths, and the phase-aware Moon is still applied later.
  No new export, material or lighting scalar is required. `day-sky.test.mjs` checks actual Three170 DayCycle
  uniforms and roundtrips against its actual Neutral shader; `sky-cloud-shaders.py` supports the native
  GPU comparison when its compiler/runtime tools are available. These pure checks prove neither native
  compilation nor the issue's two sky crops/whole-image requirements.

  Scope remains the existing far-SceneDepth sky branch, **before** AfterDOF translucency. This is not a
  depth-only replacement at ReplacingTonemapper: in 5.8.4 its Input1 is CombinedBloom, not a proved separate
  translucency buffer. SceneDepth alone does not exclude depth-unwritten BeforeDOF translucent foregrounds.
  The [public-baseline Linux capture](../verification/2434/README.md) passed three frozen sky Y/hue patches
  and all 22 unchanged apartment rows. All six whole views were reviewed without observed sky overdraw
  across sampled foliage, buildings, windows or curtains; this does not prove every BeforeDOF translucent
  material. Actual UE compilation, 20 canonical steps and source/package guards passed. Night/cloud code
  preservation and prior evidence were reused; no new night/Moon capture was run. In particular, #2421's
  remaining night-luminance failure is not resolved here, and Windows full-profile testing is not claimed.
- **Patio bulb source tone and point energy (#2409).** The opaque source bulbs keep their
  `toneMapped:false` colour through the final Neutral pass, identified by their actual
  exported IDs/shared MID and visible CustomDepth stencil239. The exact16F-or-R11
  storage check accounts for the stock postprocess intermediate change. It retains a
  documented format ambiguity; it is not universal transparent-composition parity.
  Only the two literal source patio point IDs use `sourceIntensity / 2**EXPOSURE_BIAS`;
  the existing bias−2.55 and global candela factor2.8 are unchanged. This source-unit
  correction preserves colour, range and materials. [Actual Linux V6 evidence](../verification/2409/README.md)
  passes the original bulb/pool Y and warmth gates (Y0.888563/0.995956) and all22 apartment rows.
  The V5 GPU5/5 and canonical controller evidence are reused with byte-exact shader and
  AST-identical controller/identity proofs; no fresh GPU/controller/full20 run is claimed.
  Actual native exit0 is independently observed; the original runner is incomplete/unknown
  and outer143 remains under #2473. No crop, acceptance or fitted RGB gain changed.
- **Clear night sky (#2366).** The two stored START exposure trials put the web's sky luminance between
  the game exposure and +1.76 EV. The sky material applies a fitted +1.53 EV (*guess*) to the atmospheric
  background at astronomical night. The correction fades out with cloud cover and between astronomical and
  civil twilight. Run the paired captures and `crop-stats.cjs <out> <crops.json> --check-lighting` to check
  the three START sky crops and the accepted living-room and upper-floor views against 0.8–1.25 × the web.
  Measured after #2396's tone mapping, on ea08ec2d: the night sky 1.22 × the web (0.59 before), the day and rain skies
  1.13 and 0.87, and the 22:00 and 14:00 room frames 0.82–1.06 ([#2366 pairs](../verification/2366/README.md)).
- **Daylight indoors, the sky's brightness and the exposure (#2313).** Measured with `crop-stats.cjs` against the web,
  the 14:00 living room was 0.26 × and the rain sky at START 0.37 × the web's mean luminance. The web lights every
  surface with its hemisphere light (`LIGHTING.sky` overcast.hemi 2.0 → clear.hemi 1.5, × daylight, + `DAY.nightAmbient`,
  × (1 − 0.3 overcast)) and its flat `ambient`, both unshadowed, so its rooms are almost as light as the street; Unreal's
  captured sky light reaches a room only through its windows. Three changes (and the lamps' candela, below), all *guesses* set by the
  [#2313 pairs](../verification/2313/README.md):
  - **Fill.** The web's `ambient` plus `HEMI_SHARE` (0.72) × the web's hemisphere value drives the hemisphere
    cubemap `T_LundenHemisphere`. The amount carries the web's exposure (× web exposure ÷ 1.5) and the hemisphere's
    night colour (the luminance ratio averaged over sky and ground is `HemiNight` 0.56). Without those two terms
    the 22:00 rooms were lit mostly by neutral fill and came out grey-white (R/B 1.11 against the web's 1.50).
    #2313 used Unreal's ambient cubemap post-process component. #2424 puts the same fill rule into
    `M_LundenWindowDaylight` through the `WindowAmbientFill` weather parameter.
  - **Shared diffuse environment (#2424).** The web has no environment map for specular lighting. In the composed
    Lunden world `BP_LundenSky` disables the ambient cubemap blend and captured SkyLight, and its unbound Weather
    component selects None for global illumination and reflections. `M_LundenWindowDaylight` samples the existing
    linear cube at its diffuse-convolution mip and applies the GBuffer diffuse colour and ambient occlusion.
    The pass also gives metals the room's light (#2863): the specular colour above a dielectric's 4 % × the same
    irradiance × Karis' environment BRDF fit, since the game has no reflections and a metal has almost no diffuse
    colour. A gain of 1.12 is a *guess* calibrated against the saved image comparisons. The existing default-lit window
    correction stays in the same pass and the weather parameter carries the storm flash. This is a GBuffer
    approximation for special shading models. Direct sun specular uses 0.50. The [paired sun contribution
    measurements](../verification/2424/direct-sun-parity/) gave the initial 0.53, and the [bridge railing
    check](../verification/2391/) refined it against the sunlit and shaded faces.
  - **Sun against the fill (#2386).** The fill sits outside the exposure and the sun inside it, so at 8 lux a web unit of
    sun reached the screen about 11 × weaker than a web unit of fill: sunlit and shaded brick differed by 1.1–1.4 × where
    the web shows about 2 × (its December patio). `SUN_LUX` 20 and `CLEAR_FILL` 0.75 (× the web's clear `ambient` and
    `hemi`) bring the sun's shadows back and keep the 14:00 pairs within 0.8–1.25 × the web; rain, 22:00 and the stairs
    do not change ([#2386 pairs](../verification/2386/README.md)). Shadows were never missing from the captures alone:
    `r.Shadow.Virtual.Enable 0` (cascaded shadow maps for one-shot captures) and the game's virtual shadow maps gave the
    same picture.
  - **Sun shadow sharpness (#2423).** The web's sun shadow is PCFSoft over a 4096² map (about 28 m), a fixed
    texel-wide filter without a disc penumbra. Unreal's default 0.5357° sun disc made the virtual shadow maps' penumbrae
    several cm wide, so the winter stems' shadows on the patio brick were soft and weak (0.73 × the web's contrast).
    `SUN_SOURCE_ANGLE` 0 (a point sun, Sun component only; the visible disc belongs to `SunAtmosphere`) sharpens them;
    `--check` and `test_lighting` read it back ([#2423 measurements](../verification/2423/README.md)).
  - **Fill reflex (#2462).** The web's shadowless north-east fill (`LIGHTING.sky.fill`, a `DirectionalLight` at
    lerp(overcast 0.9, clear 0.35) × daylight) puts a cool reflex on every glossy surface, such as the patio kettle
    grill's enamel. Its diffuse share is already in the calibrated ambient fill (`CLEAR_FILL`), so `BP_LundenSky` has
    a separate `Fill` light that is specular only (`diffuse_scale` 0), shadowless, at `FILL_SPECULAR_SCALE` = the sun's
    0.50. `UpdateSky` sets it to `SunLux / SunClear × fill × day` from the exported `sourceAmbient` values. The Sun
    stays the only shadow caster; `test_lighting` and `capture_light` know the `Fill` role
    ([#2462 measurements](../verification/2462/fill-reflex/README.md)).
  - **Sky.** `UpdateSky` sets the atmosphere's `SkyLuminanceFactor` to `SKY_LUMINANCE` (9 × 8 ÷ `SUN_LUX`) by a clear day,
    blended to `SKY_OVERCAST` (8 ÷ `SUN_LUX`) at full overcast, so the sky keeps #2313's level whatever the sun's lux:
    the web paints a brighter sky than a physical atmosphere next to its sun.
    Under rain the web's sky is a fixed light grey (`OVERCAST`) that does not dim with the sun; in Unreal that grey is
    the height fog's inscattering, `FOG_GREY` (now 10, for the locked exposure; #2283's 0.6) × overcast. A trial that
    instead divided the sky factor by the sun's cut made the atmosphere show blue through the rain deck.
  - **Exposure, locked.** The web has no eye adaptation: its tone-mapping exposure follows the sky (`DayCycle`:
    overcast.exposure 1.0 → clear.exposure 1.5 by daylight × (1 − overcast); the window term `WINDOW_LIGHT.exposure`
    0.05 is left out). The `Weather` post process is manual at `EXPOSURE_BIAS` (−2.55 EV, the web's exposure 1.0) and a
    third component, `Exposure` (priority 1), overrides the bias with +log2(1.5) at the blend weight
    ln(web exposure) ÷ ln(1.5), so the game's exposure is the web's rule. #2283's histogram auto exposure (EV100 −4 … 3)
    was compared on the same shots and rejected (see the pairs): metering each view, it made the dusk-lamp living room
    and the night street far brighter than the web's. Scene captures do not take the world's exposure, so
    `capture_lighting.py --exposure=game` sets the same bias (`game_bias`: the engine's lerp of the two components);
    `--exposure=histogram` renders the rejected auto exposure and `--set` / `--bias` run calibration trials.
  - **Result** (Unreal ÷ web, mean luminance): the 14:00 living room 1.01 (before 0.26), START's rain sky 1.00 (0.37),
    the 22:00 living room 0.83 and upper floor 1.21 with all lamps (#2307: 0.76, 1.15), the dusk-lamp living room 0.88,
    the clear sky 1.20. `CANDELA_PER_WEB` went from 1 to 2.8 to keep the evening rooms there under the darker exposure.
    START's whole pictures are about 2.3 × the web, because its façades and paving still render near-white.
  - **Tone mapping (#2396).** The web renders with `THREE.NeutralToneMapping` (Khronos PBR Neutral) and writes sRGB;
    Unreal's default filmic tonemapper crushed the darks and paled the brights. `M_LundenNeutralTonemap`
    (`python/neutral_tonemap.py`, built by `build_lighting.py`) replaces the tonemapper (`BL_ReplacingTonemapper`, a blendable
    of the `Weather` component) with three.js r170's `NeutralToneMapping` and `sRGBTransferOETF`, transcribed: the
    exposed colour is `PostProcessInput0` × `EyeAdaptation` (the input arrives without Unreal's pre-exposure; also
    dividing by `View.PreExposure` made it ignore the exposure). Not carried: bloom, vignette, film grain, colour
    grading and local exposure, none of which the web has. Cost: one full-screen pass of a few ALU per pixel in place of
    the tonemapper's own pass (no LUT). `tests/neutral_tonemap_probe.py` + `tests/check-neutral-tonemap.cjs` render 50
    emissive patches (0–10 grey, colours up to 6) and compare them with three.js 0.170.0 itself: within 1/255, and the
    exposure falls by 2.000 EV between bias 0 and −2. `EXPOSURE_BIAS` was measured again under it and stays
    ([#2396 pairs](../verification/2396/README.md)). Captures must show the displayed picture: `render_view` and
    `capture_lighting` take `SCS_FINAL_COLOR_LDR` into an RGBA8 target at `target_gamma` 2.2 (as the viewport; at
    gamma 1 Unreal's tonemapper writes linear values) and always keep a view state (without one Unreal skips every
    post-process material, so before #2396 the non-Lumen captures had no weather pass either).
  - **Safe PNG publication (#2551).** `python/png_export.py` calls the same render-target export API in an owned
    private temporary directory. Epic 5.8.4 can write compressed-array allocation slack after IEND; only the
    exact validated RGB/RGBA8 PNG stream is atomically published to a new final filename. Signature, chunk
    order/CRC, IHDR/dimensions, complete IDAT scanlines and IEND are checked. Existing outputs are never replaced.
    `screenshot_level.render_view` and `capture_lighting.render_game` share this path without changing capture,
    camera or material settings. Final PNG acceptance still requires IEND at actual EOF. See
    [the byte/RGBA-identical offline derivation and limits](../verification/2551/README.md).
- **Overcast, clouds, stars and the moon's phase (#2307).** The sky's overcast is the web's `day.overcast`:
  `max(Rain, 0.7 × Snow)` (`weather.js`: snow clouds are lighter). The clouds are `M_LundenClouds`, a copy of Epic's
  `m_SimpleVolumetricCloud` whose `Cloud_GlobalCoverage` parameter reads `MPC_LundenWeather` `CloudCoverage`, so the
  cover follows the weather at run time without a dynamic material instance (captures and tests call `UpdateSky` in an
  editor world). `UpdateSky` computes the web's sky cloud threshold (`cloudshadow.js` `skyCloudState`: `clearThr` over a
  clear sky, `thr[0]` → `thr[1]` with overcast, from the export's `site.sky.clouds`) as `CloudCover`, 0 clear … 1
  overcast, and maps it onto the material's coverage range `CLOUD_RANGE` (*guess* by eye: −1 for a clear sky, which
  leaves it empty as the web's 0.92 threshold does, to 1, a closed grey deck under rain; Epic's default is −0.2). The stars,
  the moon disc with its phase and the moon's halo are the web's sky shader (`daycycle.js` `skyFrag`) transcribed into
  `M_LundenPrecipitation`, drawn on sky pixels only, in the web's axes and in display units (× `EyeAdaptationInverse`,
  so they read the same at any exposure): stars on a 260-cell hash grid × `Night` (1 − daylight), faded towards the
  horizon; the disc `DAY.moonRadius` (0.04 rad, drawn ~9× the real moon as on the web) lit from the sun's side by the
  elongation (`MoonPh` = sin e, −cos e, lit fraction, from the same `moonState` terms) with the web's maria pattern and
  earthshine. The clouds hide them as the web mixes its clouds over them, by 0.85 × `CloudCover` (one value for the
  sky: the web hides a star behind each cloud, Unreal dims all stars by the cover; identical in clear weather and under
  rain or snow amounts, also used by the manual hail/storm states). The moon light's own atmosphere disk is switched off.
- **Weather.** `Rain`, `Snow` (0–1), `Wet`, `WindSpeed` (m/s) and `WindFromDeg` (the direction the wind comes from,
  as Open-Meteo gives it; #2287 reads `WindSpeed`) are public variables. `ToggleRain`, `ToggleSnow`,
  `ToggleHail` and `ToggleStorm` switch mutually exclusive manual weather at full strength or off.
  Hail uses the existing rain visuals and its source hail sound mix; no separate hail-particle parity is claimed.
  Storm uses the existing audio strike clock and its synchronized light flash (#2439). **Wet ground (#2611).** Tick runs
  `StepWet` (`python/wet_ground.py`), the web's `src/wetground.js` `wetStep`, on the game clock (seconds × `TimeScale`):
  the film `Wet` soaks in `WET_GROUND.wetUp` (0.25 h) of full rain or hail, then the puddles `Pool` fill in `poolUp`; dry, the
  puddles go in `poolDry` and the film in `dry` hours, faster by 1 + sun × `Daylight` × (1 − overcast) + warm × `Temperature`
  (10 °C, the web's `weather.temp ?? 10`, until a writer sets it), and a damp film stays round the puddles while they last.
  `UpdateSky` copies the state to `MPC_LundenWeather` (`Wet`, `WetPool`).
  `M_LundenPrecipitation`, a post-process material on the sky actor, draws the web's drop and flake numbers on eight
  cylinders round the eye (1.2–14 m, the web's 13 m radius and 9 m height), slanted or drifting with the wind. A
  sample is drawn only in front of the opaque scene, above the garage deck's soffit and outside four boxes round
  Hus L (which holds L1007) and Hus A/B/C, taken from the export's measurement rays: so it rains outside and through
  windows, not in the rooms or under the portik. The pass no longer darkens wet surfaces: `M_LundenTiled` and
  `M_LundenGravel` end in `LundenWet` (after the snow and frost steps), the web's `wetGround` (asphalt, paving, gravel, road
  paint: darker, glossier, puddles where world-xz value noise lies under the pool level on flat ground) and `wetSurface`
  (brick, render, roof: darker, glossier, faint run streaks on walls) fragment steps, by the instance parameter `WetKind`
  (`material-map.json`; 0 stays dry: the indoor tiles and the sheltered patio paving under the balcony, as the web's
  sheltered paving). `LundenWetSky` adds the web's explicit sky reflection on the film and in the puddles (the
  `daycycle.js` gradient for the sky's sun and overcast × Fresnel) as emissive in display units, since the world has no
  engine reflections (#2424). Lying snow fades it out (the web's `bare`). Numbers: `tools/unreal-engine/wet-params.json`
  from `src/config.js` (`tests/wet-ground-fixture.mjs`). Its check allows RGB roundoff up to 1e-12 (#2979).
  Checks: `node tools/unreal-engine/tests/wet-ground-fixture.mjs`
  and `run-python.ps1 tools/unreal-engine/tests/wet_ground_check.py` (`StepWet` on the fixture's 224 steps within 1e-5,
  the drying time in sun and at night, the collection, every instance's `WetKind`). **Rain rings and splashes (#2799).**
  While it rains the web's #2119 drop rings in the puddles and small flashing splashes on the film: `StepRipple`
  (`python/wet_ground.py`), the web's `rippleStep`, eases the sky's `Ripple` towards `Rain` over `RAIN_RIPPLES.fade`
  (2.5 s) of Tick's real seconds (0 in hail; 0 at once on dry ground) and `UpdateSky` publishes it in
  `MPC_LundenWeather`. `LundenWetRipple`, a third Custom node on `M_LundenTiled` and `M_LundenGravel`, is the web's
  `rippleGLSL`: it bends the vertex normal by two offset grids of expanding rings in the puddles (within 22 m) and the
  splash cells on asphalt, paving and gravel (within 9 m, not road paint), with the web's hashes in web metres and a
  material `Time` wrapped at `wrap` (600 s) as the web's `uWetTime`; under lying snow (bare ≤ 0.5) it stays off as on
  the web. As the web bends the lit normal, the bent normal is the material's normal (World → Tangent; the vertex normal
  when it does not rain, so dry pixels are unchanged), and `LundenWetSky` reflects the sky in it (`Bent`). Not carried:
  the splashes' lower roughness. Cost: ALU in the two ground masters only while `Ripple` > 0 and near the eye; no
  draws, textures or particles. `wet_ground_check.py` also runs `StepRipple` over the fixture's 190 `ripple` steps
  (the web's answers), `UpdateSky`'s `Ripple` and the masters' inputs. The START asphalt copies of `M_LundenTiled`
  (`start_night.py`, made at zone import) follow their master: the `l1007-entre` and `omgivning` import stamps carry its
  `Lunden.SpecHash` (`startNight`), so a changed master re-imports those two zones in the next `sync-import.ps1` instead
  of leaving the street at START on the old graph. **Catch-up after a clock jump (#2800).** Tick calls `WetClock`, the
  web's `GroundWetness.update`: it measures the clock's own step in game hours (whole days since 2000-01-01 × 24 + `Hour`),
  so a moved shared clock (#2349) or a test's new hour counts too, and steps once with the weather now when that is forward
  by up to `WET_GROUND.jump` (3 h). The first tick (game start), a longer jump or one backwards runs `SpinUpWet`, the web's
  `spinUp`: from dry, `StepWet` in 0.1 h steps over the last 12 hours with `WetFallAt` (the web's `Weather.fallAt`), the
  web's rough `dayShape` daylight, overcast 1 while something falls else 0.4, and the temperature now. The history is the
  real weather's: `BP_LundenRealWeather.WriteHistory` copies the table rows of the 13 hours the sky asks for (`HistWant`)
  into the sky's `HistRA`/`HistKA`/`HistRB`/`HistKB` and `HistBase`, and `WetFallAt` blends them as `RealWeather.at`;
  with the player's own weather or no table (`HistBase` −2) it is the sky's weather now, as the web's forced weather. A
  jump waits up to two ticks for the history, since the shared clock can move after the real weather actor has ticked.
  The real weather now also hands the sky its temperature (10 °C without it), so the ground dries as on the web.
  The web's history in a browser east of UTC shifts `dayShape` by the time-zone offset (#2851); Unreal uses the local hour.
  Not ported: the seeded calendar for hours without real data (they count as dry). Check: the fixture's 103 `jump` rows
  (`GroundWetness.update` on the launcher's fixture month: three hours of rain, jumps of 2, 3, 6, 12 and 20 h, back
  5 h, on after a jump, from before the rain to after it, the player's clear or rainy weather) in `wet_ground_check.py`. Results:
  [#2800 verification](../verification/2800/README.md). *Not ported (follow-up):* car paint, wood and metal, and the backdrops.
  `capture-web-views.cjs` takes `&wet=film,puddles[,rain]` and `&weather=`, `capture_streamed.py` a shot's `wet`, and a
  `rain` shot sets `Ripple` 1 in `capture_lighting.py` (the streamed ticked picture keeps the sky dry: falling rain never
  lets it settle).
  Not ported: the seeded
  shower calendar, separate hail-particle visuals and frost (snow cover: #2609 below). `WeatherOvercast` (default −1) is the real
  hour's cloud cover: −1 keeps `max(Rain, 0.7 × Snow)`, otherwise the sky's overcast is it (× 0.7 under snow) and the
  lamps' dusk uses it unscaled, as `weather.js`/`main.js` do with `weather.overcast`.
- **Real weather (#2608).** The web's Open-Meteo weather (`src/realweather.js`, #674/#2117) reaches the game through the
  launcher, because Epic's stock UnrealGame runtime has neither the HttpBlueprint nor the JsonBlueprintUtilities plugin
  (enabling them would make UAT build a native target and break the stock-runtime pin). `unreal/Launcher/WeatherBridge.cs`
  sends exactly the web's request (the site's coordinates to three decimals, the dates, the hourly fields, `ms` wind and
  the time zone; no cookie, referrer or own User-Agent), ports `parseMonth`, `hourState` and the wind vector, keeps the
  web's v2 month cache (`pack`/`unpack`, 3 h for a running month, for good once it is over, 12 months) under
  `<profile>\Weather\Months`, refreshes every 5 minutes and writes `weather.csv` (key `W<yyyyMMddHH>`: the hour and
  the next hour of `RealWeather.at`, with their winds; numbers with twelve significant digits, so Linux and Windows
  write the same table, #2824) into the directory passed as `-LundenWeatherBridge=`; it also runs
  `--offline` from the cache. `build_real_weather.py` places `Generated/RealWeather/BP_LundenRealWeather` on the
  always-loaded Interaction level: it re-reads the table every minute and, ticking before the sky, blends the sky's hour
  like `RealWeather.at` and writes `Rain` (rain or hail), `Snow`, `Hail`, `Storm`, `WeatherOvercast` and, when the hour
  has wind, `WindSpeed`/`WindFromDeg`; `Temperature` stays on the actor for the footsteps (#2609) and frost (#2610). Without the
  argument, the file or a row for the hour the sky keeps its own weather (an hour without data after real hours clears it
  once); a manual `Toggle*` hands the weather back for the rest of the visit. Not ported: the web's seeded fallback calendar
  (the fallback is the sky's own manual weather), the 15 s ease between sources and the fog/valley mist code.
  Checks: `dotnet test unreal/Launcher.Tests --filter WeatherBridge` (the fixture month against the web's own answers in
  `Fixtures/weather-2608/expected.json`, from `node tools/unreal-engine/tests/real-weather-fixture.mjs`; HTTP errors,
  malformed bodies, no response and a restart from the cache; `LUNDEN_WEATHER_LIVE=1` adds one live request) and
  `run-python.ps1 tools/unreal-engine/tests/real_weather_check.py` (the Blueprint on the same table, the sky and the
  weather collection's `Overcast`, and the fallbacks); the formula is also covered offline by
  `tests/test_sky_weather_source.py`.
- **Simulated wind (#2612).** When the hour has no real wind (no launcher, no row, an hour without wind or the player's
  own weather) `BP_LundenRealWeather.ApplyWind` gives the sky `src/windsim.js` `simWind` for its date and hour every tick,
  with the sky's `Rain`/`Snow` (what falls) and `Storm` as the web's forced or drawn weather hands them in, so the
  foliage sway, cloud drift, wind sound and later readers (the window coverings, #2752) follow the web's wind over time.
  `python/wind_sim.py` transcribes `simWind` line by line into pure functions (`SimWind`; mulberry32 on int64 pins kept
  in 0…2^32 with 16-bit split products, `gauss`, `regime`, `nudge`; Date.UTC and back by Hinnant's civil algorithms;
  the `seasonal` blend with `DaysInMonth`); its constants are `tools/unreal-engine/wind-params.json` `wind`, which
  `node tools/unreal-engine/export-wind.mjs [--check]` reads from `src/config.js` `WIND` together with `simWind`'s own
  answers (1153 rows of one game clock, 10 s and 10 min apart, and 295 dated rain/storm cases). A wind set on the sky by
  someone else since the last write (a test, a capture) or `WindManual` on the actor hands the wind over for the visit.
  `SimWind` costs ~0.34 ms per call in the editor, so `ApplyWind` recomputes it only after 10 s of game clock (or when the
  date, what falls or the storm changes); in between the last vector stays (the wind moves ~1e-3 m/s in that time).
  Not ported: the web's 15 s ease when the source changes (real ↔ simulated), so the wind can turn at once when real
  data arrives. Check: `run-python.ps1 tools/unreal-engine/tests/wind_sim_check.py` (every row within 1e-9 m/s, the
  same rows folded on Python numbers, the sky's `WindSpeed`/`WindFromDeg`, real wind first and the hand-over) and, in
  PIE on `L_Lunden` (copied to `Content/Python`), `run-tests.ps1 -Filter Editor.Python.Lunden.test_wind_sim_live`: the
  running sky against `simulate` for its own clock, `MPC_LundenWeather` `WindX`/`WindY` and `BPC_LundenAudio.WindSpeed`
  following it, an hour on, and the hand-over (under `-nullrhi` #2724 removed `BP_LundenLime`'s canvas errors).
  Results: [#2612 verification](../verification/2612/README.md).
- **Snow cover (#2609).** `src/snowcover.js` (#2176): a snow depth that builds with the real hourly snowfall and melts
  above 0 °C (degree-hours, more with rain on it), shown as `SnowCover` = depth / `SNOW_COVER.full`. The launcher
  (`WeatherBridge.SnowCover`) spins the depth up over the 336 hours before each row's hour on the local clock, as the web's
  `SnowCover` does after a load (hours without data count as nothing), and writes it as the row's 16th field; early in a
  month (date ≤ 14) it also asks for the previous month, as the web does. `BP_LundenRealWeather.UpdateSnow` runs every
  tick, also without the launcher: the row's cover while the weather is real, else the calendar's (1 in
  `SEASON.snowMonths`, also under a manual `Toggle*`, as the web's forced weather), or `ForceCover` when it is 0…1 (the
  web's `&snow=`; tests and captures); a new real value eases in over `SNOW_COVER.ease` (4 s), any other source snaps. It
  writes `MPC_LundenVegetation` `SnowCover` and `SnowLies` (the `lyingNow` hysteresis, 0.3 / 0.2) and, while the
  player's `BPC_LundenAudio.UseSky` is on, its `SnowCover` and `Temperature` (the real temperature, else 10 °C), so
  `PickStep` gives `snow` / `snowCold` on outdoor ground as `src/footsteps.js` does. The ground masters
  (`M_LundenTiled`, `M_LundenGrass`, `M_LundenGravel`) end in `LundenSnow` (`python/snow_cover.py`, numbers in
  `tools/unreal-engine/snow-params.json` from `src/config.js`): the web's `snowGround` step in its phone (`lite`) form —
  the class's hold (`SnowHold`: asphalt 0.62, paving 0.48, gravel 0.4, grass 0.3; −1 = none) spread by two octaves of
  world-xz noise against the cover on upward faces — and the roof switch (`SnowRoof` 1: `SEASON.snow.roof` while snow
  lies, the felt or seam pattern gone). The collection already held `Month` for these masters, and `M_LundenTiled`
  reads two collections (the engine's limit), so the cover could not get a collection of its own; `build_materials.py`
  adds the two parameters (`snow_cover.ensure_collection`, Month's GUID kept). *Not ported (follow-ups):* the shelter
  texture (lower hold under crowns and along north facades, the ploughed kerb ridge, `src/snowground.js` desktop
  form), the narrow snow caps (`src/snowcap.js`: sills, copings, rails, benches; mostly on Interchange's own
  instances), the backdrop houses' roofs, the far `edge-land` and the hedges' whole-material switch (Hus L's and Hus A/B/C's felt and the old seam roofs switch), the parked cars (`car` hold), the
  web's simulated temperature without real data, and the web's continuous stepping between data refreshes (Unreal shows
  the spin-up value each hour; they differ only when snow older than 14 days still lies). The web's GPU hash noise and
  Unreal's agree in formula but not bit for bit, so the patches lie in other places at the same cover.
  The south backdrop's land, with the pony paddock, follows the web's whole-material switch since #2963: an
  `instanceOverrides` entry puts `mesh_south-land_*` in `fond` on the generated `gltf-season-snow` copy
  `M_LundenGltfVertexColorSnow`, whose colour is `SEASON.snow.ground` while `SnowLies` is 1.
  Checks: `node tools/unreal-engine/tests/snow-cover-fixture.mjs` (the fixture months, the web's answers and
  `snow-params.json` are current), `dotnet test unreal/Launcher.Tests --filter SnowCover` (the table's cover against
  `Fixtures/snow-2609/expected.json`), `run-python.ps1 tools/unreal-engine/tests/snow_cover_check.py` (the Blueprint and
  the collection on the same table: rain → snow → thaw, the calendar fallback, easing, `ForceCover`, hysteresis) and
  `test_audio.py` (snow steps on grass follow `ForceCover`).
- **Hoar frost (#2610).** `src/frost.js` (#2195): `BP_LundenRealWeather.FrostTarget` is the web's `frostCover` (cold
  `FROST.temp`, clear `FROST.overcast`, calm `FROST.wind`, dry `rain ≤ FROST.rain`, bare `FROST.snow`, the sun below
  `FROST.sun`, and after noon the slow build-up over `FROST.grow` of sun depth; the web uses no humidity, so the launcher's
  request is unchanged). `UpdateFrost` runs every tick after `UpdateSnow`: the real hour's temperature, cloud cover, rain
  and wind (the sky's `WindSpeed` without wind data), the shown snow cover, the sky's `SunDirection.Z` and its clock, or
  `ForceFrost` when it is 0…1 (the web's `&frost=`; tests and captures). Without real weather the temperature is 10 °C, so
  there is no frost (the web's simulated temperature is #2785). It eases over `FROST.ease` (3 s) as `FrostCover.update`
  does and writes `MPC_LundenVegetation.FrostCover` (0 below 0.003). `M_LundenGrass` and `M_LundenTiled` end in
  `LundenFrost` after `LundenSnow` (`python/frost_cover.py`, numbers in `tools/unreal-engine/frost-params.json` from
  `src/config.js`): the web's frost step in its phone (`lite`) form, kind `grass` on the lawns and kind `roof` where a
  tiled instance is a roof (`SnowRoof` 1: Hus L's and Hus A/B/C's felt, the old seam roofs), nothing on paving. The kind
  comes from the graph, so `material-map.json` and the zones are unchanged. #2792 adds the kinds `car`, `glass` and
  `wood` on Interchange's own instances: `material-map.json` `instanceOverrides` re-parent the outdoor parked cars' paint
  (`^std_[0-9a-f]{6}_r20_m12$`) and glass (`std_33495c_r5_m55`, also on the side windows) in `omgivning`, the bus stop's
  furniture (a `mesh` entry: the key also draws the campus window frames, so only `mesh_bus-stop-furniture_*` wears a
  copy `<key>__mesh<n>`) and the courtyard benches' slats in `gard` onto generated `gltf-frost` copies of the glTF master
  (or its vertex-colour copy): the same step via `frost_cover.hlsl(GLTF_KINDS, amount=True)`, which also lerps the
  metallic to 0 by its `FrostA` output as the web does. The garage cars have their own keys and stay clear, as on the web.
  *Not ported (follow-up):* the backdrop roofs and the desktop shelter texture on grass. Checks: `node
  tools/unreal-engine/tests/frost-cover-fixture.mjs` (`tests/fixtures/frost-2610.json` and `frost-params.json` current:
  177 swept and seeded states, 178 hours of the #2609 months through `RealWeather.at`, the snow cover and
  `sunDirection`) and `run-python.ps1 tools/unreal-engine/tests/frost_cover_check.py` (`FrostTarget` on the grid within
  1e-5, `UpdateFrost` and the collection on the #2609 launcher table within 0.02, frost coming and going, `ForceFrost`,
  easing, no frost without real weather).
  Rain/hail/thunder sound is implemented by G09; the manual storm flash and source envelope are verified in#2439.
  Extra sky flash colour outside the complete Neutral inverse's finite domain retains the legacy sky;
  the diffuse environment flash remains active there through `WindowAmbientFill`.
- **Lamps.** One `BP_LundenLamp` per `measurements.json` `lights` entry: 21 lamps on furniture and fittings and the 15
  ceiling and pendant light points of the rooms, named `Lamp_<id>` and tagged `lamp:<id>`, `kind:lamp|room`, `level:<n>`,
  `room:<room>`. The exporter now gives the lights without an exported object a stable id
  (`room_<room>_l<level>_x<cm>_z<cm>`, `lamp_<name>_…`). Events `TurnOn`, `TurnOff`, `Toggle` and the variable `IsOn`
  are what #2285's switches call (Get All Actors With Tag `lamp:<id>`); they switch at once.
  **Dusk (#2307).** The small lamps follow the dusk as on the web (`src/lights.js` `Lights.updateAuto`, `LIGHTING.auto`
  in the export's `site.sky.light`): the exporter marks each lamp `auto` (false only for a spec with `auto: false`, the
  cooker hood's work light and the Christmas tree), the builder sets `Auto` and the tag `auto:dusk`; the ceiling lamps
  stay by hand. The sky writes `DuskLight` = daylight × (1 − 0.6 × the weather's overcast) (`main.js`) to the weather
  collection; each lamp's Tick keeps `Dusk` (−1 unknown, 0 light, 1 dark) with the web's hysteresis (dark below 0.3,
  light again above 0.4, a first reading split at 0.35). Only a change switches an `Auto` lamp, so one switched by hand
  stays until the next dusk or dawn; the first reading sets it at once, later ones fade `K` (intensity = `Candela` × `K`)
  over 1 s. **Intensity:** every lamp now carries the web's own intensity, range and colour from the export (rooms:
  `src/lights.js` ceiling/pendant/spot points; small lamps: `LIGHTING.floorLamp` under their spec's `light`, several
  anchors summed into one light), candela = `CANDELA_PER_WEB` × the web intensity and attenuation radius = the web's
  range. `CANDELA_PER_WEB` = 1 at #2307's exposure (*guess*, compared, not derived: the web's lamps are four pool
  lights plus a shader wash); #2313 locked the exposure about 1.8 EV darker and set it to 2.8 (*guess*), the middle of the
  range that keeps both 22:00 rooms within 0.8 … 1.25 × the web ([docs/verification/2313/](../verification/2313/README.md)).
  #2307's numbers: at 22:00 with all lamps on the upper floor's walls and ceiling came out 1.12–1.19 × the web's mean luminance
  and the living room's frame 0.76 ×, both as warm (R/B 1.29–1.37 against the web's 1.25–1.50); #2283's 3.5 × made the
  rooms about 3 × as bright and whiter ([docs/verification/2307/](../verification/2307/README.md)). No lamp casts
  shadows (one shadow-casting light, as the web).

**Lamp colour (#2384).** The exported sRGB colour is decoded into the instance's durable
`LampColour` vector. The existing lamp event/fade path reapplies it to the point light; the generated
level also persists `light_color` after its last actor-property and light-function writes. This avoids
falling back to the white component template after reconstruction or save/reload. There is no chosen
Kelvin value, intensity change or exposure fit. `test_lighting.py` checks the saved source colour,
actor vector and reconstructed `TurnOn` result for every lamp while retaining its stair light-function
binding. These checks and the stairs/room/furnishing image regressions still require an actual native run.

**Window daylight (#2394).** `site.windowDaylight` exports L1007's actual `homeRegion`, floor bands, window/well
transmission and 32 visibility rays per source, together with detached linear colours from
`daycycle.js`'s `dayCycleLightColors()`. `python/window_light.py` translates the web's `WindowLight` and `sunbounce`
formulae into HLSL; `python/build_window_light.py` builds `/Game/Lunden/Lighting/M_LundenWindowDaylight`.
The existing sky's Weather post process supplies that material before depth of field, at priority −10.
`UpdateSky` writes `WindowSkyStrength`, `WindowSunStrength` and `WindowAmbientFill` to the existing weather
collection, preserving existing parameter GUIDs. Sky and sun strength use the web's units; ambient fill uses the
native hemisphere cube's effective intensity. The pass replaces only that cube's diffuse contribution and adds
window irradiance with the initial Lambert conversion `1/pi`. It subtracts the cube with its existing
screen-space occlusion, then adds the web result without a second screen-space occlusion factor; exported
window visibility already controls that light. Material occlusion remains applied. Direct light, specular
light and emissive colour keep their existing paths. Its graph/stamp checks include the actual collection GUIDs and source colours.

**Indoor balance (#2635).** Measured from the player camera at 14:00 on a clear 15 October against the web, with the window
light, the fill and the direct light switched off in turn (`tests/test_visit_daylight_2635.py`, `LUNDEN_2635_VARIANTS`), every
window region (L1007, L1004, L1201) had its kept base share 1.17–1.24 × the web's and its window light 0.60–0.66 × the web's:
the base carried the shared `DIFFUSE_GAIN` once more on top of `H × base_factor`, and the window irradiance missed the web's
tone-mapping exposure, which it passes through on the web. By full day the kept share now has no `DIFFUSE_GAIN` (it fades back
in towards dusk, where the region meets the global light), and the window light carries `WINDOW_GAIN` 1.575 (*guess*, fitted;
equal to the web's clear exposure 1.5 × 1.05; overcast days are not measured). The twelve measured walls, floors and ceilings
are now 0.97–1.00 × the web's luminance, the shaded halls included ([#2635 measurements](../verification/2635/README.md)).

This covers legacy Default Lit opaque receivers inside L1007, near the camera and during daylight. The diffuse
window visibility uses the exported door, blind and curtain poses. #2332 changes the visible cloth and its
shadows in play. A live diffuse visibility calculation remains open, as do other visitable flats.
The post-process delta does not evaluate additional fog transmittance.
It adds no light at night or to outdoor receivers. A fresh export with
`runtimeColors` is required before rebuilding shared lighting. Take the new material's LFS lock as well as the
existing Lighting output locks. Static capture comparisons must enable the actual SceneCapture
`SeparateTranslucency` show flag through `show_flag_settings` with `ALWAYS` property notification: its default is
off, which moves translucent curtains across this post-process stage (#2476). Linux diagnostic shadows and
captures do not establish the full Windows rendering profile.

Every L1007 lamp uses the web lamp wash's 192 angular visibility samples and floor split on its point light (#2369 for
the stair and its entrance-floor passage, #2732 for the whole flat). On the web a lamp lights only what it sees in the
plan (`src/lampwash.js`, and `Lights.update` skips pool lights behind walls), so the export gives every wash anchor its
polygon (`stairVisibility`, the name kept from #2369) and the generated light functions under
`/Game/Lunden/Generated/Lighting/StairLightFunctions` apply it everywhere. Before #2732 the mask applied only inside the
stair boxes (`stair.lightBounds`) and eight L1007 lamps had none (the visit flats' 24 got theirs in #2634), so the upper hall's and the WC's lamps lit the end of Tilly's
desk through the walls (3.5 × the web). The lamps stay unshadowed: the web's plan rule decides what a lamp lights, and
36 shadow-casting point lights would cost far beyond the one-caster budget. The patio's two string lights are outdoor
points outside the wash and keep no mask. `CANDELA_PER_WEB` went from 2.8 to 2.9 with the masks
([#2732 verification](../verification/2732/README.md)).
`build_lighting.py` builds every mask before it spawns the lamps and assigns it as the lamp's last step (#2381):
saving a material while lamps were alive killed their component handles, and each Blueprint property set on a lamp
remakes its light. `BP_LundenLamp` sets the disabled brightness (1, full light where light functions are off) on its
template, because an instance value did not survive the level's reload. Lägsta therefore keeps light functions on
(`Config/DefaultScalability.ini`, #2590; the engine's `ShadowQuality@0` switches them off). A rebuild keeps `MPC_LundenWeather`'s
parameter structs by name, so their GUIDs stay put: the materials that read the collection (`M_LundenClouds`,
`M_LundenPrecipitation`, `M_LundenFoliage`, the facade) resolve parameters by GUID, not by name. `M_LundenClouds` is
kept when it already reads `CloudCoverage` from the collection and re-copied from Epic's material only otherwise.
Rerun `build_lighting.py` with the new measurements before taking the four paired captures.

The visit flats' room lamps (#2634) are only the web's shader wash: unshadowed Lambert light inside the flat's box, its
own level and the lamp's plan visibility polygon (walls, closed doors, the flat's outer faces). Each visit lamp row in
`measurements.json` carries `washVisibility` (the flat's box, the 192 rays, origin and level split from
`src/visitlights.js`'s wash), and `stair_lamp.py` builds the same light function from it under
`/Game/Lunden/Generated/Lighting/VisitLightFunctions`, 0 outside the box. Because the wash is the exact point-light
energy, these lamps keep source-linear candela after the locked base exposure (`visit_candela`, as the #2409 patio
points) instead of `CANDELA_PER_WEB`. They keep Unreal's specular (the wash has none): a per-instance `specular_scale` 0 did
not survive the level's reload, like the disabled brightness above. `test_visit_lamps_2634` shoots #2606's four player
views at 20:00 with and without the room's lamps and at 14:00. L1007's lamps have their `stairVisibility` mask everywhere since #2732.
[Stair verification and capture gate](../verification/2369/README.md).

```text
git lfs lock unreal/Lunden/Content/Lunden/Lighting/{BP_LundenSky,BP_LundenLamp,MPC_LundenWeather,M_LundenPrecipitation,M_LundenClouds,T_LundenHemisphere}.uasset
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_lighting.py [--force | --check]
copy tools\unreal-engine\tests\test_lighting.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_lighting
node tools/unreal-engine/check-sun.mjs unreal/Lunden/Saved/lighting-result.json
UnrealEditor-Cmd.exe <uproject> -run=pythonscript "-script=tools/unreal-engine/tests/capture_lighting.py <scene.json> <out> [shot,…] [--exposure=game|manual|histogram] [--set=Var:value,…] [--bias=EV] [--shadows=cascades|virtual]" -AllowCommandletRendering -RenderOffScreen -unattended -nosplash -nosound
PLAYWRIGHT_MODULE=… THREE_DIR=node_modules/three tools/browsertest.sh node tools/unreal-engine/tests/capture-web-lighting.cjs http://localhost:PORT <out>
PLAYWRIGHT_MODULE=… node tools/unreal-engine/tests/crop-stats.cjs <out> <crops.json>
```

**Capture shadows (#2745).** Lighting, streamed lighting and vegetation captures use the game's virtual shadow maps
and the shadow quality of Hög (`sg.ShadowQuality 3`, the level in `build_ui.QUALITY_NAMES`). The rest of the capture
profile, including exposure and resolution, stays unchanged. Use `--shadows=cascades` for an explicit CSM comparison.
`tests/capture_shadows.py` checks both console values before rendering. If either setting is refused, the capture
fails instead of reporting a different setup as Hög. Compare `sg.ShadowQuality` and `r.Shadow.Virtual.Enable` in
`capture.json` with the game view at the same camera, date and hour. The CPU checks in `capture-parasol.test.py`
exercise the lighting pipeline with a simulated console. They cannot establish rendered shadow parity.

**Nanite captures in a ticking editor (#2547).** `capture_lighting.py` runs in a commandlet, which never ticks the engine: Nanite then keeps only each mesh's coarse
root pages, so door and window reveals become large bright triangles and small Nanite meshes (cushions, benches,
bollards) lose their shape or vanish. For a picture with the game's own geometry (Nanite) and virtual shadows, run the same scene through `capture-streamed.ps1`:

```powershell
powershell.exe -NoProfile -File tools/unreal-engine/capture-streamed.ps1 <scene.json with shots> <out> [shot+shot] [--shadows=virtual|cascades] [--exposure=…]
```

It starts `UnrealEditor.exe` hidden (`-RenderOffScreen`, `-ExecCmds=py tests/capture_streamed.py …`; join shots with
`+`, since `-ExecCmds` splits at commas). Each selected camera, with its shot date's seasonal actors, renders once per
engine frame until three successive 30-frame samples change less than 0.3 RGB8 on average, at least 240 frames. Then
`capture_lighting.py --nanite=keep` captures as usual in the same editor, where the streamed pages stay resident.
`<camera>-<date>-ticked.png` keeps the last per-frame picture (the ordinary rendering), and `streaming.json` the
convergence. `capture.json` records the `r.Nanite`, `r.Nanite.ProjectEnabled` and `r.Shadow.Virtual.Enable` readbacks.
A timeout kills the editor before the script returns. The scene needs its own `shots`;
[#2547's patio scene](../verification/2547/scene.json) is an example.
Results: [#2547 verification](../verification/2547/README.md).

The #2307 comparison shots (`tests/lighting-shots.json`: day, 22:00 with all lamps, 22:00 with only the dusk lamps,
clear and overcast day, a night with the moon; #2326's patio pair on 21 June and 24 December, which sees the
Christmas tree through the hall only at Christmas) are rendered by both capture scripts with the shared cameras;
`crop-stats.cjs` gives the mean luminance and warmth of matching crops.

For static editor captures, `capture_lighting.py` uses `capture_parasol.CaptureParasol` to snap the actual exported
canopy with the existing #2403 `AdvanceParasol` function. It reads Month, SunDir.B and Overcast from the weather
collection after UpdateSky, then uses the production first-arrival snap with zero elapsed time before sky recapture.
Controller fields and actual component pose are logged and recorded; this is a snapshot, not simulated game Tick.
The private controller fields are not instance-editable, so restoration is an owned unsaved-map discard in `finally`
and the next package reload, not a promise to restore live UObjects. The cleanup refuses to discard another current
editor world. [#2543 source checks and pending winter/summer/return-winter native plan](../verification/2543/README.md).

Results: [docs/verification/2283/](../verification/2283/README.md), [docs/verification/2307/](../verification/2307/README.md), [docs/verification/2313/](../verification/2313/README.md).

## Doors, windows, switches and taps (#2285)

`build_interaction.py` (successor of `build_pilot_doors.py`) makes L1007 usable. **Data:** `measurements.json` (since
98a0c0bf) gives each door its start state and animation time (`src/doors.js` speed 3 × 0.6 swing / × 0.7 sliding),
sliding and wardrobe doors their closed and open centres and wardrobes their partner, each window its opening sashes
(pivot, axis, signed angle, time and a check point closed/open: the sash's bottom rail centre, `src/openables.js`), and
`interaction` the room switches (with the ids of their room's lights = #2283's `lamp:<id>` tags) and the taps
(outlet, landing point, radius, pick point). The GLBs did not change.

**One interactable class.** `Blueprints/PilotDoors/BP_LundenSwingDoor` is rebuilt as the general interactable: the
controller's use (E / left mouse: 2.2 m trace, hit actor's attach parent, cast to `BP_LundenSwingDoor`, `ToggleDoor`)
already casts to it, so every door, sash, switch and tap is an instance and `BP_LundenPlayerController` is unchanged.
*Decision (can be overturned):* it stays in `PilotDoors/` with that name; moving it to `/Game/Lunden/Interaction/`
means rebuilding the controller's cast in `build_player.py` and is left for when the use moves into a
`player-extensions.json` component. Instance values: `Id`, `Kind` (0 door/window, 1 switch, 2 tap), `TargetOpen`,
`Closed/Open Location/Rotation`, `Seconds`, `PartnerTags`, `LampTags`, `Water`, `ChangeCount`.

**Contract for #2292/#2293.** Every interactable carries the tag `interact:<export id>`. `OpenDoor`, `CloseDoor` and
`ToggleDoor` work without a player (Get All Actors With Tag, then call). Only a real change does anything, and it
raises `ChangeCount` by exactly one; asking for the state it is already in changes nothing. A switch calls
`TurnOn`/`TurnOff` on every `BP_LundenLamp` tagged `lamp:<id>` in its `LampTags`; a tap shows or hides its water
(an engine cylinder from outlet to landing). A wardrobe panel that opens first closes its partner (`wardrobeDoors`).
**The change event (#2312).** On every real change, right after `ChangeCount` rises and before the lamps, water or
motion react, an interactable calls `OnInteractableChanged(Id, IsOpen, Source)` on every actor of
`/Game/Lunden/Interaction/BP_LundenInteractionListener` and of its child Blueprints (Get All Actors Of Class, cast,
call; `Id` is the export id, `IsOpen` the new `TargetOpen`, `Source` the interactable actor). A repeated request for
the state an interactable is already in calls nothing. **How #2293 (or any other area) listens:** make a child
Blueprint of `BP_LundenInteractionListener` in its own folder, override `OnInteractableChanged` there
(`BlueprintEditorLibrary.add_function_override`, which also places the parent call; keep or drop it) and place or
spawn one instance in the world. The base class records every call (`Received` gets `"<id>=<true|false>"`, `Total`
+1, `LastSource`), which is what `test_interaction` counts; that costs a short string per change. `ChangeCount` and
`TargetOpen` keep working for anyone who prefers to poll. Listeners are actors because the interactable finds them by
class; a non-actor (a subsystem, a widget) owns a small listener actor.

*Why a listener class and not a dispatcher or an interface (decision, can be overturned):* both are blocked headless
in UE 5.8.4, and the assets are rebuilt by script, never by hand. A Blueprint-declared event dispatcher can be created
(`BlueprintEditorLibrary.add_event_dispatcher` / `add_event_dispatcher_parameter`, `add_dispatcher_event_node` makes a
matching event), but nothing can place the node that calls (broadcasts) it, in the declaring Blueprint's own graph
too: #2312 tried a separate hub Blueprint with its own `OnChanged` dispatcher, where `list_available_nodes` had no
action containing `OnChanged`, and `create_node_from_name` (`Default|CallOnChanged`, `EventDispatchers|CallOnChanged`,
`CallOnChanged`, …) and `add_call_function_node` returned None. #2285's probes on the door itself (41,188 actions,
none containing `OnStateChanged`, also after saving, with `declaring_class` and with a typed context pin) found the
same. Native dispatchers do appear (`…|CallOnX`, `…|AssignOnClicked`). A Blueprint interface gets further:
`BlueprintInterfaceFactory` creates `BPI_…`, `create_and_edit_function_graph` gives it a function with parameters, and
`add_call_function_node` places a call of it (pins `self`, `Id`, `IsOpen`); but its message node is not in the action
database, and neither `BlueprintEditorLibrary` nor `BlueprintGraphEditor` can add an interface to a listener Blueprint
(`ImplementedInterfaces` is not exposed to Python), so no listener could be built. A function on a Blueprint base
class can: #2312's probe built a base listener, a child that overrides the function with `add_function_override` and
a caller, and two calls reached both (`["door_xtrue", "door_xtrue"]`, child count 2).

**L1007 storage and switch rockers (#2332).** The export samples both endpoint poses and the nominal travel time
of the web's standalone `Openable` fronts from `src/interior.js` and `src/furniture.js`. The same E / left-click
trace reaches 49 drawers, 21 hinged fronts and three flaps by their existing pivot node IDs. The use boxes follow
the fronts and block the Visibility trace. The imported meshes keep their Pawn collision responses. A room switch
sets the imported rocker's rotation and its existing room lamps from the same state. `test_interaction` exercises
the composed map, including the real E input for a kitchen drawer and the return poses of all storage and rockers.

The storage and switch states use the existing interaction events and level defaults. The storage uses the
existing Unreal travel curve with the web's endpoints and nominal time.

**L1007 fuse box (#2531).** The stock E / left-click trace opens the storage front and reaches the breakers
while the cabinet is open. The export stores the fuse pickup bounds, spark position, LED mesh and game timings
under `interaction.power`. `build_interaction.py` adds a generated listener to the existing L1007 interaction
map. The listener publishes flicker and outage through `MPC_LundenWeather.PowerAvailable`, which the room
lamps and stairwell materials already read. The generated positional sounds use the shared Effects class.
Repair takes 30 accumulated seconds while holding use and facing the breakers. Release or a change of aim
pauses progress. The active level owns the state and starts powered on every load. `test_power.py` drives
the shipped input mappings in PIE and saves its screenshots and timings under `Saved/Power2531`.

**L1007 curtains and pleated blinds (#2332, #2529).** Seven pleated blinds and six curtain groups, including the
kitchen valance that starts drawn, move steplessly between their source end poses. The alternate cloth and top rails
come from `Blind.set` and `Curtain.set` in a companion `l1007-window-coverings.glb`; the body of L1007 retains its
original nodes, prints and light profiles. Every pose of a blind's pleats and a curtain's wave folds is an axis scale
of an end pose about its box, so `measurements.json` `interaction.windowCoverings[].motion` samples each part's box
(and `cover`, and a curtain's runner-sound position) at 21 positions from 0 to 1. `window_coverings.py` moves one
mesh per part (the rest pose, or the drawn blind fabric when the rest pose is a folded pack) and its Visibility-only
grip between the samples; the other pose stays hidden. One `BP_LundenWindowCoveringListener` per covering (tag
`lunden:window-covering:motion`) reacts to the interactable's change: a tap of E or left-click (released within
0.3 s, *assumption*) or a request without a player runs to the other end at the web's `speed / travel`; holding E
moves while it is held and stops on release, like the web's held W/S in `#blind-panel`. The production use fires again every frame while E is held; an event while that press is still held, or
within 0.1 s of the previous one (*assumption*), keeps the run and restores the toggled state. A curtain plays
`SW_LundenCurtainRunner`, the web's `sfx.slide` wardrobe rattle baked at build time, every `runnerSeconds` (0.42 s)
while it moves; blinds are silent as on the web. Each stop writes the position to the player save's
`KitchenValues` map under `l1007.window-covering.<web id>` (the web's `lunden.blinds` key; additive, no
migration, #2336 owns any later move to a dedicated field), and BeginPlay restores it. `SetPosition(T)` places a
covering without a run (tests, restore). Both printed poses follow the same room-lamp and weather glow. Light through
the cloth is #2751 and the draught (`src/curtainwind.js`) #2752. `tests/test_window_coverings.py` checks every
covering at 0.5, real held and tapped E, sounds, saving and a restart; `capture-web-views.cjs` accepts a view's
`coverings` positions for the paired web pictures (`tests/coverings-views.json`).

**Light through the L1007 blinds and curtains (#2751).** `Blinds.update` is ported as one `BP_LundenBlindLight`
(`blind_light.py`, built by `build_curtains.py` into the interaction level, tag `lunden:blind-light`). Every 0.05 s it
reads each covering controller's `Cover` and finds the player's room with `world.roomAt(player.level, x, z)` from
`interaction.windowCoveringLight` (`export-blind-light.js`: a 0.1 m raster of the rooms with coverings per level, each
covering's room, width or glass width, `BLINDS.dim` or `daylightCut`). The room's goal (width-weighted blind cut, the
curtains' share on top) is eased over `BLINDS.fade` into the weather collection's `RoomDim`; `UpdateSky` applies it as
daycycle.js does (`inDay = day x (1 - RoomDim)` for the ambient, hemisphere and the fill light), so it is the real
light that drops, not a post effect. The controller also writes every cover to `WindowCovers0..3` (16 slots, in
`window_light.covering_ids` order), and `M_LundenWindowDaylight` computes each home window's pass from them
(`window_light.live_pass_hlsl`, the web's `windowPass` and well rule; visit flats keep their export pass). The white
blinds' fabric gets `BLINDS.glow` (daylight, sun on its facade, warm from a lit own-flat room lamp) and a blackout
blind its faint lamp glow, through the curtains' native `EmissiveFactor` gains (*guess*, not measured on a blind).
In an editor-world capture `UseEye`/`Eye` stand in for the camera manager; `capture_light.apply_coverings` takes a
shot's `coverings` before `UpdateSky`. `tests/blind-light.py <measurements.json>` checks the pass against the web's
`windowPass` for random covers.

**Running water (#2332).** Each faucet or shower has a spatial sound source at its outlet. The same tap state
that controls the visible stream fades the sound in and out over 0.25 seconds. `tap_audio.py` generates separate
looping faucet and shower waves under `/Game/Lunden/Generated/TapAudio` using the web sound's filter settings.
The sources start silent and use the shared Effects sound class. Both showers reuse the web's 36-jet meshes
from the companion `l1007-showers.glb`. Their translucent streams appear independently, begin at the
individual nozzles and land on the shower floor. The gameplay map references the stream meshes with collision
and shadows disabled. It does not stream in the companion source level. Four mixer levers share the web's
closed meshes and pivot-relative open rotation through `l1007-tap-levers.glb`. They ease through 38 degrees in
0.24 s with the same state that drives water and sound. The lever meshes are nonblocking. The existing E
targets remain attached to their interactables.

Further work in #2332 includes dynamic diffuse light through the cloth (#2751), splash, storage and switch sounds
and appliance-specific and stored-item behaviour.

**The flats one can visit (#2601).** L1004 and L1201 (`VISIT_UNITS`) have 25 door rows in `measurements.json` (`visitDoors`
in export-scene.js: the web's `VisitUnit.doors` with the flat's offset). A leaf is several exported nodes (`parts`), so
`build_interaction.py` hangs them on one interactable like a stairwell door; sliding and wardrobe panels work as L1007's.
`build_exterior.py` copies every other node of the flats (source `src/world.js (visitFlatParts)`) as player collision.
`test_visits` walks through every door and up both stairs.

**Visit lighting and kitchen fittings (#2602).** `interaction.visits` groups the switches, taps, cupboards and drawers
by flat in `measurements.json`. Hus L's interaction level uses each flat's source switch rockers and unbatched kitchen
fronts. Switches that serve the same room share their state. The room's point light and exported shade follow the
switch and the power supply. `hus-l-visit-taps.glb` supplies mixer levers, streams, sprays and splash rings using the
standard interiors' outlet geometry. The web visit taps are fixtures. Unreal gives them the running water and sound
used by the L1007 interaction. `test_visit_interactions` presses E in both kitchens and captures matching evening views.

**Lifts (#2329).** `measurements.json` `interaction.lifts` (export-scene.js `liftMotion`, from `src/core.js` Lift's own
spec and poses) names each lift's car nodes, door panels with their travel, stops and rates. `build_interaction.py`
(`lift_control.py`) hangs them on one generated `BP_LundenLift` per house in `Level_hus-l_interaction` /
`Level_kvarteret_interaction` (tag `lift-control:<house>`): the actor is the car, its nodes follow it with blocking boxes,
and every door panel hangs on its own box. `build_exterior.py` leaves these nodes out of its collision copies. The
functions transcribe the web's `update`, `rescue` and `place`: close, accelerate, brake, open and wait; the doors never
shut on a visitor in the doorway; with `PowerAvailable` 0 the car creeps down to the stop below and stays open. The
player rides on the car's floor box as a movement base. Each client runs its own lifts, as each web client does.

Their 49 buttons (`interaction.liftButtons`, `src/liftpanel.js` targets) are interactables in their own sub-level
`/Game/Lunden/Generated/Interaction/Level_lift_buttons` (an additive `world-levels.json` row), `Kind` 3, ids
`lift_<house>_<car|call>_<stop>[_<n>]`, tags `house:<l|a|b|c>`, `lift-house:<…>`, `lift:<car|call>`, `stop:<k>`. The lift
is an interaction listener: a press reaches it as the change event, and it attaches the car's buttons once their level
has loaded. The last pressed button stays on until the car arrives (a second press lights it again). `test_lifts` rides
every lift with the player's keys.

**Lift panels (#2597).** Each lift row's `panel` (export-scene.js `liftPanel`, from `src/liftpanel.js` and
`LIFT_PANEL`) names the floor indicators (the car's first, then one per landing, with centre, facing and size), the stops'
names and the car lamp; every `liftButtons` row carries its plate's `normal`. `lift_control.spawn` lays two hidden discs
on each button's plate (the engine plane with `M_LundenLiftDisc`, translucent unlit at the display gain): the amber ring
(`MI_LundenLiftRing`, radius × `ring`) and the pressed look (`MI_LundenLiftPress`, a black disc at 0.6 over the face);
the car's ride along with the car. The lift's `Lights` shows the ring of the pending call (no ring without power),
`Press` shows the pressed look for `pressSeconds` when a player's press (not the lift's own relighting, `Echo`) raises the
change event, and `Show` draws the nearest stop's name (Roboto, *assumption*: the web's bold monospace) and, while the car
moves, a direction triangle into one render target per lift whenever that changes, black in a power cut; the indicators'
exported meshes take `M_LundenLiftDisplay` with that target. The plates (`darkPlate` 0.3) and the car lamp (0x2a2a28 /
0xfffcf0) dim through their exported power-cut share on the unlit label master; the import stamp records each zone's
shares below 1 (`labelPower`), so a changed share alone re-imports the zone. `test_lift_panels` presses a call button
and renders `docs/verification/2597/views.json` (the web halves: `capture-web.cjs` there).

**Lift sounds (#2598).** `lift_audio.py` bakes `src/audio.js`'s lift sounds into mono waves under
`/Game/Lunden/Generated/Interaction/LiftAudio` (Effects class): `sfx.click`, `sfx.slide` at each exported `doorTime`, the
arrival chime and the quiet passing tick of `sfx.liftChime` up and down (with the web's `out()` gains), and `sfx.liftHum`
as two seamless loops, the sawtooth (the spec's normalised band-limited wave) through its 260 Hz low-pass, baked at the
cruising 78 Hz, and the cable whirr. The one-shots use
`ATT_LundenStorage` (inverse within 1.2 m), the loops `ATT_LundenLiftHum` (2 m, the hum's own panner). `BP_LundenLift`
plays them as `src/liftpanel.js` sync()/pressed() does: the click at the pressed button, the slide at the stop's doorway
(`DoorMin`/`DoorMax` centre, 1.1 m up) when the doors start to open or close (also in a power cut), the tick when the
moving car's nearest stop changes to one that is not its goal and the chime on arrival (both under power, at the doorway
at the car's height, up or down after the last direction). The hum and whirr are attached to the car 1 m up while it
drives under power, faded in over 0.6 s and out over 0.5 s; each frame `HumHz` and `WhirrGain` approach move()'s
targets (50 + 14 × 2|v| Hz, 0.008 + 0.006 × 2|v|) with its 0.3 s constant, as the hum's pitch (÷ 78) and the whirr's
volume (÷ 0.02). Unlike the web, the hum's low-pass moves with the pitch: exact while cruising, and at 55 Hz (starting and
stopping) within 0.7 dB on the first three harmonics, −3 dB on the fourth and −6 dB on the fifth. Each one-shot is logged in `Heard`/`HeardAt`/`HeardTime` (cleared past 200). `test_lift_audio`
(silent live mixer, like `test_audio_render`) rides Hus L and A and checks the order and places of the sounds, the hum
only while driving and a power cut; `tests/lift-audio-browser.cjs` renders the web's own functions offline and
`tests/lift-audio-compare.py` compares them with the baked waves, the mixer takes and a model of the hum.
While a lift is out of earshot, or without an audio device (`-nosound`), the spawn gives no component: `SoundHum` then
leaves the hum alone and tries again the next frame (#2791).

**Letters of 3D texts (#2990).** The engine's default TextRender font, `RobotoDistanceField`, has its glyph boxes cut just
above the capitals: Å lost its ring and Ä and Ö most of their dots. `sign_font.py` makes `F_LundenSign` in
`Generated/Fonts` from the engine's own `Roboto-Bold.ttf` (Windows only, through GDI; elsewhere the engine's font stays, with
a warning in the log). A builder that spawns a TextRender calls
`sign_font.use(component)`; `tests/sign_font_test.py` (offline) fails for one that does not. The versioned
name tags over other players (`build_network_peers.py`) and the Nerf score board (`build_nerf.py`) still use the engine's font.

**Saved lifts (#2599).** As the web keeps each lift's `saveState` (stop, height, goal, open doors) in the home (`keep.js`
part `lift`, `lunden.playerWorld`), `BP_LundenLift` keeps it in the active player's save: `lift.<house>.at`, `.height`
(cm), `.target` and `.open` in the additive real map `KitchenValues` (no migration). `RestoreLift` (BeginPlay) puts the
car and its doors back as `loadState` does: the height clamped to the shaft, an unknown stop or goal dropped, a car
between stops without a goal bound for the nearest stop, open only at a stop, the doors fully open or shut, no lit
button. A car saved on the way starts there from rest and goes on to its goal. `CheckpointLift` writes when the stop,
the goal or the doors change and every 0.5 s while the car moves (*assumption*: the web writes the home only when the
page is left); never at EndPlay, so `ResetHome` (#2625; `lunden.playerWorld` is not in the web's `RESET_KEEP`) starts
every lift at its start stop again. The web shares no lift state between players, so nothing goes to the room.
`test_lift_save` (three PIE sessions on `L_Lunden`): Hus A called to the top, Hus B stopped half way, the restart, the
reset ([docs/verification/2599/](../verification/2599/README.md)).

**Coffee sounds (#2643).** `coffee_audio.py` bakes `src/audio.js`'s `sfx.click`, `pour` (1.2 s), `scoop` (into the
filter, 0.45 s, and `fill` at the jar, 0.25 s) and `sfx.brew(pos, brewSeconds)` (the whole 18 s pot with its 1.5 s rise
and fall) into mono waves under `/Game/Lunden/Generated/Kitchen/CoffeeAudio` (Effects class, `ATT_LundenStorage`).
`TRANSCRIBED` holds the SHA-256 of the four web bodies; `tests/coffee-audio-compare.py` fails when they change. The scoop's
ten random grains are one fixed draw (seeds chosen inside the spread of 16 web draws). `BP_LundenCoffee` plays them where
`src/coffee.js`/`src/cups.js` do: the switch click (also a refused start), the jug filled at the tap (a click at the
brewer), the pour at the tank, the scoop at the filter, `scoop-fill`/the hung-back click at the jar, the cupboard door,
the jug into a cup (a pour, or a click when the cup is full) and the click when the pot is done. `SoundBrew` (each tick)
starts the brew voice at the machine: a fresh pot from the wave's start; mains back or a restored save from `Elapsed`
with the web's new `sfx.brew`'s 1.5 s ramp as a fade-in; switching off or a power cut fades it over 0.3 s (`stop()`), a
finished pot lets it play out (`update()` drops it without `stop()`). Each sound is logged in `Heard`/`HeardAt`/`HeardTime`
(last 200). `test_coffee_audio` (silent live mixer) checks the order and places, records the brew with a power pause and
the restored pot from the main submix; `tests/coffee-audio-browser.cjs` renders the web's own functions offline with the
same timeline ([docs/verification/2643/](../verification/2643/README.md)).

**Steam and coffee dust (#2875).** `coffee_steam.py` (called by `build_coffee.py`) ports `src/cups.js` `Steam`/`updateSteam`
(`CUP_STEAM`, #216) and `src/coffee.js`'s puff (#334). Each cup carries a `SM_LundenCupSteam` (three ribbons of ten
sub-millimetre quads, `/Game/Lunden/Generated/Kitchen/CoffeeEffects`) at its base; `M_LundenCupSteam` builds
the swaying, camera-turned wisps in its world position offset from the custom primitive data that
`BP_LundenCoffee.TickCoffeeEffects` writes each frame: the strength (heat x (0.45 + 0.55 x fill); fresh coffee heats, it
cools over `CUP_STEAM.seconds`), the lean (-`drift` x the cup's velocity, at most 6 cm), the cup's seed and the coffee's
surface over the base (`Cup.show`'s height for the fill). `ObjectPositionWS` is the bounds' centre, so both meshes keep
symmetric bounds extensions around their pivot. A scoop into the
filter calls `StartPuff`: `SM_LundenCoffeePuff`'s 24 grains (`M_LundenCoffeePuff`) fall from 2 cm over the basket's rim for
0.7 s. Both are lit translucency (#2952) with part of the web's unlit colour as emission scaled by
`river_material.display_gain()` (`STEAM_GLOW` 0.6, *guess*; `PUFF_GLOW` 1), so the steam reads in the evening kitchen. Their
actors use the `NoCollision` profile (the hand's trace once hit the puff). The rest geometry is tiny, so the placement ghost of a carried cup shows nothing of it. Milk in a cup cools
the coffee and weakens its steam as the web's milk term ([Milk in coffee cups](#milk-in-coffee-cups-2913)). `TRANSCRIBED` holds the SHA-256 of the six web bodies;
`python3 tools/unreal-engine/python/coffee_steam.py` fails when they change. `test_coffee` checks the puff, no steam over
empty cups, full steam over fresh coffee, the cooling rate, the restored cup's steam and the lean while walking with it
([docs/verification/2875/](../verification/2875/README.md)).

**Level.** `/Game/Lunden/Generated/Interaction/Level_l1007_interaction` is a copy of the importer's `Level_l1007`
where each door leaf and sash hangs on its interactable at the hinge/pivot with a blocking box (closed doors block
now), and the switches and taps have small use boxes. It is generated, not versioned, and since #2285 it replaces
`Generated/l1007/Level_l1007` in `world-levels.json` (the line stays #2278's; only its package was swapped), so the
doors are live in `L_Lunden`. Re-run `build_interaction.py` after every `import_world.py` of `l1007` (it copies the
imported level), then `compose_world.py`. `test_l1007` now opens the front door by id before walking in. The builder
skips each class (`BP_LundenSwingDoor`, `BP_LundenInteractionListener`) when its `Lunden.SpecHash` (the script's hash,
line endings normalised) is unchanged; `--check` builds nothing and fails unless both carry the script's hash, compile
cleanly and the door's `Apply` calls the listener once (`LUNDEN_INTERACTION_CHECK_OK`).

```text
git lfs lock unreal/Lunden/Content/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor.uasset
git lfs lock unreal/Lunden/Content/Lunden/Interaction/BP_LundenInteractionListener.uasset
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_interaction.py [<measurements.json>] [--check]
copy tools\unreal-engine\tests\test_interaction.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_interaction
```

**Commit the classes with every change to the script (#3143).** `BP_LundenSwingDoor` and
`BP_LundenInteractionListener` carry `Lunden.SpecHash`, the hash of `build_interaction.py`, `garage_control.py` and
`tap_audio.py` together. Any edit to those files, even one that only touches the generated levels (#2872's oven and
microwave door sounds), makes the next `sync-import.ps1` rebuild and save both versioned classes. Lock them, run the
builder and commit them with the script change; otherwise every checkout rebuilds them and shows them as modified. The
hash is stored as plain ASCII in the package, so `strings <uasset> | grep <hash>` shows which revision built a committed
class. A fresh checkout also rebuilds the generated `BP_LundenRiverFishing`; the hand (`EatCatch`, `UseCatch`) and, while
the door is rebuilt, the HUD (`Blocked`) log compile errors meanwhile, and the editor exits 1. That is the #2867 case:
`run-python.ps1` compiles those callers again in a fresh editor and that run decides the step's exit code. `--check`
counts the listener call in the door's event graph only; `Blocked` (#2849) is checked for errors.

`test_interaction` (PIE on the composed `L_Lunden`): all 18 L1007 doors, 6 sashes, 13 switches, 6 taps and 49 lift buttons have one interactable;
opened and closed by id, every hinge/pivot is within 1 cm and every yaw / sash angle within 1° of `measurements.json`,
sliders' boxes and sashes' check points within 1 cm of the open/closed points, `ChangeCount` 1 after open + repeated
open and 2 after close; a wardrobe panel closes its partner; E opens the front door; a Hall switch turns both Hall
lamps (#2283's real `BP_LundenLamp`s in `Level_lighting`) on and off and leaves the Badrum lamp off; the kitchen tap shows and hides its water; all 49 lift buttons sit within 1 cm of the export and a call lights that stop alone.
Since #2312 a `BP_LundenInteractionListener` placed before Play must hear every interactable exactly once per real
change (its calls equal `ChangeCount` and alternate with the state), and a door, a sash, the switch and the tap
exactly `[open, closed]` for open + repeated open + close. Results:
[docs/verification/2285/](../verification/2285/README.md), [docs/verification/2312/](../verification/2312/README.md).

### Doors outside L1007 (#2314)

**Data.** The web's other doors that open are no `world.doors`: Hus L's stairwell doors (the portik's glazed door
`porten till trapphuset` and `dörren till loftgången`, src/core.js makeDoor), the entrances of Hus A, B and C
(src/corehouse.js, the same makeDoor) and the garage door (src/garage.js GarageDoor). Their leaves are exported as
several nodes (frame bars, fill, handle; the garage door's five sections), so `export-scene.js entranceDoors` adds a
`measurements.json` `doors` row per door whose `id` names the interactable (`door_hus<l|a|b|c>_l<level>_x…_z…`,
`door_garage_l0_xm7050_z4400`) and whose `parts` lists the leaf's nodes. A stairwell door is a `swing` row like
L1007's (hinge at the floor, `unrealYaw` the hinge → latch direction closed and open, makeDoor's `max` 1.5 rad, 0.5 s).
The garage door is `kind: overhead`, described like a window sash: `pivot` (its top edge), `axis`, `angleDeg` 90,
`checkClosed` (the bottom edge's centre) and `checkOpen`, `seconds` 9 (`GARAGE.door`). The GLBs did not change.

**Unreal.** `build_interaction.py` copies the imported `Level_hus-l` and `Level_kvarteret` to
`Generated/Interaction/Level_hus-l_interaction` and `Level_kvarteret_interaction` (as `Level_l1007_interaction`), hangs
each leaf's nodes on a `BP_LundenSwingDoor` at the hinge or pivot with a blocking box (tags `interact:<id>`,
`house:<l|a|b|c>`), and also makes the portik's small room door (`door_l0_xm1355_z1055`, a `world.doors` row in zone
`hus-l`) usable. The copies replace the imported levels in `world-levels.json` (their lines stay #2279's).
`build_exterior.py` leaves the `parts` nodes out of its collision copies, so the closed boxes block and the open ones
let the player through. Every contract of the [L1007 doors](#doors-windows-switches-and-taps-2285) holds: E, by id,
`ChangeCount`, the change event.

The web rolls the garage door's sections up a track and in under the ceiling. Unreal tips its sections together about
the upper edge to reach the same open space. E on the gate and either yellow button operate the same gate.

**Houses checked (equivalent houses rule).** Hus A, B and C: each entrance (the same corehouse.js door, all three
fixed). Hus L: the portik's stairwell door (same makeDoor; was closed but walk-through), the loftgång's stairwell door
(same makeDoor; was blocking and not usable) and the portik's small room (a `world.doors` row that was not usable):
all three fixed. The additional leaves are covered by #2328 below.

Checks: `test_interaction` (every door: hinge within 1 cm, yaw / angle within 1°, the garage door's check point within
1 cm, E from outside opens and E at the open leaf closes it, the change event once per change),
`test_exterior_route` and `test_facades` on the composed `L_Lunden`: [docs/verification/2314/](../verification/2314/README.md).

## Furnishing and pictures (#2289)

G11's release-1 part: L1007's furniture, appliances, lamps, curtains and every picture in `textures/` stand in Unreal
where the web puts them, with the web's own images. #2289 owns `tests/test_furnishing.py`, the `furnishing` block of
the export and the pictures section of `notices.mjs`.

- **Images travel with the export (decision #2289, can be overturned in one sentence).** The issue planned hand-made
  textures and materials in `/Game/Lunden/Furnishing/` with `build_furnishing.py`. The export already carries every
  furniture mesh and its UVs, so the shorter route is to keep the web's base-colour image on the furnishing materials:
  furniture, appliance and lamp nodes (`FURNISH_KINDS` in `export-scene.js`) and the curtain and blind cloth keep
  `map` in the GLB, GLTFExporter writes the image (flipped for glTF, with `KHR_texture_transform` for repeat and
  offset), and Interchange imports it with the zone as `Generated/<zone>/Textures/T_<file or canvas>_t<id>` on a
  `MI_Default_Opaque`-based instance (`BaseColorTexture`). That covers the 10 picture files and the web's 77 canvas
  textures (upholstery, rugs, bedding, towels, curtains, printed labels, the "THIS KITCHEN IS FOR DANCING" print) at
  once, nothing is modelled twice, and the owner's photos are never versioned as `.uasset`s (they are rebuilt with
  the generated assets, [below](#generated-assets-rebuilt-not-versioned-decided)). `/Game/Lunden/Furnishing/` and
  `build_furnishing.py` therefore stay empty until something hand-made is needed. Not ported: normal, bump,
  roughness and alpha maps, emissive maps other than printed curtain cloth, the web's `onBeforeCompile` tweaks, video and animated canvases (the TV
  and the smart display show their first frame). The lighting and material comparisons below cover the upholstery and other furnishing surfaces.
- **Furnishing colours and source display pools (#2322, verified Linux diagnostic profile).**
  The rug, sofa and oak table import their actual sRGB image textures. The table retains the exported
  linear base tint (0.565, 0.332, 0.153) and UV scale (2, 6); the sofa retains its texture and vertex colours.
  These facts do not establish a gamma, double-vertex-multiplication or clamped-factor defect. In particular,
  an effective `BaseColorFactor` getter and an unchanged image do not prove which branch of Interchange's
  serialized material function uses that parameter. Keep shader-cause hypotheses separate from measured output.
  The solid walnut cabinet leaves have no colour texture. The source `Curtain.glow` coefficients and all six
  original print textures, opacity, roughness and two-sided state remain exported in `furnishing.curtains`.

  `furnishing.displayPools` now records every actual L1007 `ShadePools` floor/ceiling field, independent of
  the nearest PointLight slot selection: three source lamps and five fields (dining copper floor, living-room
  Silvia floor and ceiling, Sovrum 2 paper floor and ceiling). Each field carries its stable lamp ID, actual
  world-space UV corners in native centimetres, full-on linear vertex colour, opacity and original depth
  provenance. The shared 128 × 128 mask remains linear, `flipY=true`. `rugLamp` and `rugReceivers` bind the
  exceptional original rug to its own source lamp and exported top surface. The older optional
  `furnishing.rugFloorPool` remains available for legacy exports and their historical regressions.

  Full sync still calls `build_rug_pool.py` after curtains and cabinet washes. With the new data it dispatches
  to `build_display_pools.py`, then `build_furnishing_profile.py`. They save only their own
  `Generated/Interaction` assets and the actual generated apartment interaction level. The current path restores
  the original rug PBR material and retires the former rug emissive controllers. One Generated unbound
  post-process material composites all source fields **after tonemapping**, priority 20, with pre-exposure
  scaling disabled. The web uses a `toneMapped=false`, fog-free additive MeshBasic material: lamp fade `K`
  multiplies linear vertex colour before output sRGB transfer, and opacity multiplies that encoded result
  afterwards. The native pass therefore adds `OETF(mask * sourceColour * K * PowerAvailable) * opacity`
  to the already encoded scene colour. No fitted pool RGB, exposure compensation or source intensity gain is used.
  A separate driver per stable source lamp updates the Generated `MPC_DisplayPools`; capture helpers explicitly
  settle it in editor worlds that do not tick. Hidden source lamps and a missing source owner contribute zero.

  The pass intersects the real camera ray with each exported quad and rejects a field behind the visible surface,
  preserving furniture occlusion without adding an overlay mesh or depth bias. Only the original upward rug top
  may cross its source's actual 2 mm plane gap: the field must have the same `rugLamp` and matching exported
  floor height. Another lamp or the upper-floor field cannot inherit that exception. Ordinary original textures,
  roughness, alpha, UVs, static switches, geometry and collision remain inherited. Strict graph checks bind the
  source code, sampler, collection parameter IDs and blendable placement; native tests inspect the actual composed
  actor/material binding and real lamp/power/visibility values rather than accepting the existence of an asset.
  `test_display_pool_data.py` guards invalid geometry/masks and cross-storey exception leakage. Run the actual
  `display-pools.mjs` source fixture/export checks, then `test_rug_floor_pool.py` after a full sync.

  #2372 adds the optional `site.livingWallCeilingAO` snapshot: the **actual built** `wall-ao` triangles and
  their four `aDist` attributes, original uniform pairs and depth/blend flags. It covers only the painted
  east wall's ceiling band, selected by the existing `site.livingWallLight.wall` bounds; other wall, floor
  and ceiling AO remains unported under #2489. It copies the source's 1 mm offset and corner trim, not a fitted light field.
  `build_rug_pool.py` invokes `build_wall_ao.py` before the existing display-field builders. The Generated
  `LivingWallAO` material/Blueprint and apartment interaction actor retain the original wall's PBR unchanged.
  Its post-process runs after tonemapping at priority 10, before ShadePools priority 20. The source fragment
  decodes its scalar then `colorspace_fragment` encodes it again, so the resulting source DstColor blend is
  exactly `sceneDisplayRGB * product(1-strength*exp(-distance/radius))`. No exposure, lamp gain or window
  irradiance is changed. Camera-ray/triangle projection preserves source front faces and depth-tested foreground
  occlusion; the actual source offset is used without another depth bias. The source's raster polygon-offset flags
  remain provenance; the post-process uses the already offset real plane and analytic scene depth instead of
  inventing a native raster bias. Native foreground/edge/distance stability still needs rendered verification.
  Shared triangle edges multiply once,
  and overlapping triangles are rejected rather than silently approximated. Source stamps include both new Python
  files through the existing `builderInputs` rule. Older exports without the optional field retire an existing
  owned actor. Run `wall-ao.mjs` and `test_wall_ao.py` for source geometry/schema and depth/falloff checks;
  native compilation, actual composed actor binding and the unchanged #2372 crop/shape gates are still required
  before accepting a build. These source tests do not establish rendered parity.

  #2489 ports the rest of the fixed contact AO. `site.surfaceAO` (`export-surface-ao.js`) copies every built
  `wall-ao` mesh (positions + `aDist`) and every `buildAO` floor/ceiling canvas (PNG, quad vertices/UVs) of L1007
  and the visitable flats L1004/L1201, minus the 6 triangles the #2372/#2484 post-processes already own (counted in
  `ported`). `build_surface_ao.py` (after `build_indoor_halos` in `sync-import.ps1`, `--check` too) packs the
  1,494 wall quads (source distances at their corners), a 0.5 m xz lookup grid and the 12 canvases into the float32
  `Generated/Interaction/SurfaceAO/T_SurfaceAOData` (`surface_ao.data_layout`) and binds `M_SurfaceAO`, an
  after-tonemap post-process at priority 11 (after LivingWallAO at 10, before ShadePools at 20), in one unbound
  volume of `Level_l1007_interaction`. It multiplies the displayed colour by the source `v` like the web's DstColor
  overlay: floor/ceiling pixels whose GBuffer normal faces up/down and whose height is at or below a floor overlay
  (at or above a ceiling overlay, within 3 cm) sample that canvas bilinearly; wall pixels within −8…+4 mm of a quad's
  overlay plane with a facing normal get its interpolated floor/ceiling/corner terms; pixels with nearer cloth in
  CustomDepth are skipped as in LivingWallAO. Clean edges (#2833) need four things: the surface is taken at the pixel's
  centre and not at the frame's jittered sample (`CENTRE`), a pixel just outside a quad takes its border value, walls
  never take the floor's or ceiling's canvas, and `fill_walls` gives the canvas' white cells under walls the shade beside
  them. To see `v` itself, set `DEBUG` in `build_surface_ao.py` (PowerShell keeps a `--debug` argument for itself). A first trial drawing the overlays as Modulate translucency was
  dropped: most interior light is composited after that pass. DXC rejects `int(x)` casts in multi-declarators and
  `a--1.0` from negative literals; `test_surface_ao.py [measurements.json]` guards both, the quads and the canvases.
  [Measurements and images](../verification/2489/surface-ao/README.md).

  The legacy rug-only path copied the complete original master/MIC chain and added raw source emission before
  exposure/tonemapping. Its bounded API/depth results remain in the
  [historical verification](../verification/2322/README.md#mattans-pendelfält-källcheckpoint-2026-11-27), including
  the failed coplanar extra plane and the later PBR-preserving replacement. That emission path is not the current
  display-space compositor and is not evidence of final web colour parity. Runtime moved/alternative rugs remain
  under #2339. Sovrum 4's upper-camera dome has no ShadePools field: the exported paper lamp is in Sovrum 2.
  Missing `IndoorHalos` and other lamp-display effects are tracked separately in #2481, and Silvia's reflected copper
  in #2482; the weak emissive inner/dome materials also overlap #2460. Do not claim the five exported quads fixed
  an unrelated room's entire ceiling-light distribution.

  Material-side approximations are explicitly **guess** profile calibrations, permitted by #2322, not web
  constants or a universal PBR fix. `build_furnishing_profile.py` creates local child MICs parented to the real
  imported materials. `test_furnishing.py` (#2768) checks the imported key on the parent of a tagged profile child,
  requires the recorded source to match it and checks the inherited texture size. The profile cannot override the image.
  The wood factor is (1.19, 1.11, 1.07), with `SpecularFactor=0`; removing native
  environment highlights also removes legitimate direct glints. It covers the oak table and named teak/trim keys.
  Tilly's desktop has been retired from that shared guess; rebuilding restores only this builder's tagged child
  to its original StaticMesh material, leaving other builders' overrides intact. The solid sofa-frame factor is
  (1.05, 1.03, 1.02), with original specular inherited. #2508 rescaled both on Windows D3D12/SM6: the first Linux
  candidates (wood 1.34/1.27/1.15, sofa 1.30/1.22/1.04) left the table top and the sofa about 1.2 times the web
  in the locked fruit-bowl view; the wood value keeps both that and the living-room day view within 0.9–1.1 ([verification](../verification/2508/README.md)). Actual source raycasts show that the locked sofa crop
  hits `std_a7b39a_r95_m0`; the earlier textured-cushion calibration could not affect that field and is retired
  with the same guarded restoration. Every other effective scalar/vector/texture/static-switch value
  remains inherited; metadata records the source and assumption. A successful parameter readback is not itself
  a rendered response or colour acceptance.

  `build_curtains.py` changes only each room's real panel MIDs through its existing controller. It reads actual
  `Daylight` and `DuskLight`, gates lamp emission at `PowerAvailable > 0.5`, and checks visible room lamps' `IsOn`.
  `DAY_GAIN=(22.6,20.85,19.0)` is the Linux diagnostic gain `(19.32,17.41,15.04)` divided by the living-room print's
  Windows shortfall in the #2508 fruit-bowl view. Verified Linux diagnostic gains are `LAMP_GAIN=(13.37,16.89,24.68)` and the separate
  violet evening gain `(80,130,180)`. The living-room print supplies the common reference; four other
  fabrics use an unmeasured shared conversion. The violet gain was selected from five actual fixed-pose trials;
  the selected value was subsequently confirmed in the actual saved-source three-view Linux run. Warm Blueprint rebuilds
  retire the old caller before replacing its visibility-library function,
  avoiding a transient missing-function compiler error. Capture scripts refresh the real room controllers.

  The cabinet retains five actual non-colliding wash planes, original mask/UVs and source owner. Its radiance
  `(7.35,4.95,3.9)`, edge exponent 0.55 and point multiplier 3.65 are separate guesses, not source-derived units.
  #2484: the multiplier 3.65 now reaches only the cabinet's own parts. The lamp's ordinary point light keeps 2.1 of
  it for the room (`ROOM_GAIN`, a guess measured so the lamp's own share of the wall above the cabinet, the ceiling, the
  wine rack and the floor in front matches the web's at 21 June 22:00, docs/verification/2484/cabinet-light/), and a
  second shadowless point light at the same emitter carries the remaining 1.55 on lighting channel 1, which only the
  cabinet's part actors take besides channel 0. The first wash controller drives both from the lamp's fade and supply.
  The four walnut leaves use a local Generated child with zero specular. The existing first wash controller
  interpolates original-base-colour factors between day `(1.265,1.259,1.267)` and night `(0.755,0.560,0.155)` using
  actual MPC `Daylight`, updating only those four MIDs independently of the lamp-fade cache. This day/night
  reflectance change is an explicit visual approximation, not a claim that the source wood changes physically.
  The other wash controllers receive no veneer targets. Native readback must verify each real panel's RGB and
  preserved alpha; all three existing illuminated cone-centre crops remain required, not just the cabinet front.
  The wash candidate was selected from four actual runtime-MID palettes against a source reference with verified
  full point-light-pool shares. The older evening capture omitted pool settling (#2485); its raw image, locked
  contract and failed comparisons remain historical diagnostics. The corrected whole evening image uses the same
  camera, crops and thresholds; day and upper references remain byte-identical. This is a reference-harness
  correction, not a relaxation of material acceptance.

  The actual final verification is in [the Linux furnishing result](../verification/2322/linux-final/README.md): use the fixed
  matched day/evening cameras and the additional upper violet curtain crop. All eleven original luminance fields
  must remain within 0.8–1.25, with actual same-hue review of the five families, the existing curtain/cabinet hue
  guards, the cabinet's three spotlight fields and whole-image floor/ceiling inspection. Keep all raw originals,
  source/export bindings, actual MID/controller values and process/log results. A Python commandlet result 0
  does not override a Blueprint compiler error or nonzero native exit. An interrupted outer wrapper such as
  #2473 is reported separately from the durable native result; never infer wrapper success. Current Linux work uses CPU
  Vulkan, 640 × 360, conventional shadows 3/1024/three cascades, Lumen off and actual FXAA method 1.
  `r.PostProcessAAQuality` is unavailable to the queried getter: its returned zero is a fallback, not a measured
  quality setting. The final source `c1de028d` passed all eleven primary crops and three existing cabinet spots,
  existing curtain/cabinet hue guards, real PBR/controller checks and full-image review, native exit 0 in 324.88 s.
  All 247 authored packages remained byte/mode exact and read-only; the external wrapper exit 143 is separate.
  Windows and the full rendering profile remain unverified.
- **Signs and labels (#2400).** The same route carries every unlit web material (`MeshBasicMaterial`) that has a colour
  map, whatever node it is on: the flats' number signs and name plates (Hus A, B and C paint one `flat-door-atlas` each,
  Hus L a fourth), the garage's sign plates, exit pictograms, floor markings and wall plans, and the stairwells' floor
  numbers. Before, all of them shared the plain key `bas_ffffff_r100_m0_tex` (or `bas_353535_r100_m0_vc_tex` in the
  garage) without a `baseColorTexture`, so the A1004 sign rendered white in Unreal. Each canvas now has its own
  `<key>_t<id>` and is listed in `furnishing.textures`, so `tests/test_furnishing.py` checks it on its mesh actors.
  `node tools/unreal-engine/tests/sign-textures.mjs <export dir>` fails when an unlit
  textured key loses its image or the four houses' atlases collapse into one. `tests/sign-views.mjs` writes paired
  web/Unreal cameras in front of the A/B/C/L number signs and the garage plate for `capture-web-views.cjs`
  (`LUNDEN_CAPTURE_VIEWS`) and `tests/capture_flat_signs.py` (PIE, `-RenderOffScreen`); see
  [the sign pictures](../verification/2400/README.md).
- **Unlit signs and labels (#2435).** The web draws those materials unlit: a plate shows whiter than the wall beside it
  and reads as well in the dark. Exported lit (`MeshStandardMaterial`, roughness 1) they took the wall's light, so the
  plate's edge hardly showed and a dark room darkened the sign. The export now writes every such key (a `bas` key with a
  texture) as a `MeshBasicMaterial`, which GLTFExporter turns into `KHR_materials_unlit`, and marks it in
  `measurements.json` `materials[]` with `unlit: true` and `powerCut`: the share of its colour a power cut leaves on the
  web. Hus A/B/C's number signs and door leaves dim to `POWER.emergency` (`corehouse.js` `setPower`); Hus L, the floor
  numbers, pictograms and screens keep theirs (1). The garage's signs, floor markings and plans follow their area's tubes
  (`garage.js` `setLevel`, sensor-lit while the player is there): the export writes them at the lit level (white
  factor, before #2435 the dark `0x353535` of the unlit area) and with the off level's share, 0.035, for a power cut.
  Interchange gives each an instance of its unlit master `M_Unlit`; after the rules and the vertex colours,
  `import_world.py` re-parents it onto `Generated/LabelMaterials/M_LundenGltfUnlitLabel` (graph `gltf-unlit-label`,
  material-map.json `unlitLabel`): a copy of `M_Unlit` whose EmissiveColor (texture × factor × vertex colour) is
  multiplied by 2^-`EXPOSURE_BIAS` (the web's picture at the game's locked exposure, as the stairwells' baked light) and
  by `PowerCut` + (1 − `PowerCut`) × `MPC_LundenWeather.PowerAvailable`, with the instance's `PowerCut` set from the
  export. `prepare_generated_materials` builds it with the stairwell masters before any zone import (Git-ignored, no LFS
  lock). `import_world.py --check` fails when a label instance is not unlit on that master, lost its texture or has
  another power share; `tests/test_materials.py` (point 11) and `tests/sign-textures.mjs` fail when such a key is exported
  lit, lacks `KHR_materials_unlit` or its image, or a rule would replace it. The tap water keys `build_interaction.py`
  draws with its own `tap_visuals` material (the roles in `interaction.tapVisuals` on the taps' meshes: the Basic splash
  ring) are not labels: the test requires them *without* `unlit`/`powerCut`, as `check-export.mjs` does (#2561,
  `tests/test_tap_splash_label.py`). The interaction zones' other Basic keys, named by `nameInteractionMaterial` (the hob's glow
  ring and digit, the pan's smear, the paddock shelter's winter bulbs), are labels like the scene's own: the export marks
  them `unlit` with `powerCut` 1, and the importer takes a named key's `textured` for its image (#2801; before, they kept
  Interchange's plain `M_Unlit`, about 2.55 EV too dark, #2964). `label_signature` stamps the named labels, so only
  `l1007-hob` and `paddock` import again. *Not carried:* the garage's sensor fade
  (the labels always show the lit level), and the web's `toneMapped: false` screens get the same gain as tone-mapped
  labels. `tests/capture_flat_signs.py` takes optional lighting rounds (`Saved/sign-shots.json`: hour and power);
  see [the #2435 pictures](../verification/2435/README.md).
- **All source Basic materials (#2453; #2424 prerequisite).** The exporter now preserves `MeshBasicMaterial`
  without requiring a texture. Plain colours, vertex colours and existing mapped labels retain
  `KHR_materials_unlit`; Standard/Physical source materials stay lit. The normal importer routes plain and mapped
  Basic instances through the existing unlit-label master, or the existing garage vertex-colour master for
  untextured vertex colours. Source colours, maps, alpha and power shares are retained; the stairwell baked-light,
  garage and patio-bulb routes remain separate. A missing or invented base-colour map fails import.
  Normal all-zone import/check and loaded-world readback passed for 278 imported slots, 566 component slots and
  113 effective unlit material chains. See [the actual Linux result](../verification/2453/basic-unlit/README.md).
  This fixes the Basic export/import prerequisite; global source ambient remains disabled and #2424 stays open.
- **Keys.** A furnishing material's key gets the texture id: `<key>_t<10 hex>` (a hash of the image file path, or a
  canvas's pixels at collection time, plus its repeat, offset, rotation, wrap and flip). Building and ground surfaces
  keep their plain keys, so #2282's rules are untouched; the rugs and the cleaning cupboard no longer fall under the
  tile and parquet rules they used to share a key with. `material-map.json`'s `_tex` default covers the tagged keys.
- **Deterministic.** The export waits for every image the page started loading (and for canvases painted from them)
  before writing the GLBs, and `canonicalImages` puts the image buffer views back in image order (GLTFExporter appends
  them as its async encodes finish), so two exports of one commit stay byte-identical. `textures/*.jpg` are export
  sources (`sources.mjs`). `l1007.glb` grew from 80.8 MB to 108.3 MB.
- **`measurements.json` `furnishing`.** `items`: every exported furniture/appliance/lamp node with its web world
  transform and the same in Unreal terms (location in cm; the actor's forward / right / up = the web's local x / z /
  y; scale). `textures`: each kept texture with the repository images it shows (a canvas: the files drawn into it, so
  the matted "Till mamma" is traced to `textures/teckning-till-mamma.jpg`), its keys, nodes and mesh nodes with their
  world centres. Furniture placement corrections belong in the web data or the export, never in a generated level. `patioBeers` (#2406): the slat table's two pints, each glass's base and the world centres of its
  four meshes, with their date and hour window; `test_furnishing.py` checks the meshes within 1 cm and their season tags.
  `snowman` (#2445): the snowman's node id, zone, origin and date window; `test_furnishing.py` checks it within 1 cm and
  its season tags, and that the export holds it (its `source` among the loose furnishings).
- **Notices.** `notices.mjs` `PICTURES` names each picture file, what it shows and its source photo, and fails when a
  file in `textures/` has no entry; `THIRD_PARTY_NOTICES.md` states the owner's approval for the original Windows
  version only. Nothing of this goes to the public downstream copy.
- **Patio.** `l1007-uteplats` (patio furniture, paving, fences, screen walls, hedge, lamps) is a sub-level of
  `L_Lunden` (#2289's line in `world-levels.json`). The parasol and the string lights are built by `main.js`, not
  `buildWorld`, so they are not exported.

```text
copy tools\unreal-engine\tests\test_furnishing.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_furnishing
(or directly) powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/tests/test_furnishing.py
```

The test loads the two imported L1007 zone levels, every built level of `world-levels.json` and `L_Lunden` itself
(which must hold every item and textured mesh) and checks each
`furnishing` item where its id appears (1 cm, 1°, 0.1 % scale), each texture on each of its mesh actors (centre within
1 cm, the key's instance with a Texture2D of the exported size) and that every picture file is on a mesh and in the
notices. Since #2395 it also checks every `material-map.json` rule whose `mesh` selector picks a furnishing mesh (the
fruit bowl's copper wire). In every level that mesh must wear the rule's material, not the key's generic instance. The
material's colour, roughness, metalness and two-sided setting must equal the export key's, and a `raster` material's
mesh must be off Nanite. Results: [docs/verification/2289/](../verification/2289/README.md).

## Rearranging furniture (#2339, #2647)

`furniture_layout.py` (called by `build_interaction.py`) spawns one `BP_LundenFurnitureLayout` receiver per bound L1007
piece; `furniture_preview.py`, `furniture_edit_graph.py` and `furniture_fabric_graph.py` build its graphs. The launcher
(`unreal/Launcher/FurnitureLayoutBridge.cs`) reads and writes the shared layout and exchanges it with the game through
`furniture.csv` and `furniture-edit.csv` in the presence bridge folder.

- **Rules from the web's source.** `web_rules` reads `src/furniture.js` (`picture`: the wall pieces) and
  `src/rearrange.js` (`crossesLevels`, `usesSupport`, `NAMES`). Anchor 0 stands on the floor (10 cm grid, inside the
  plan, a base box clear of walls), 1 hangs on a wall (a horizontal normal on a `kind:wall`/`kind:collision`/`kind:structure`
  actor, 0.8 cm out, inside one storey with 2 cm to spare, on the player's own storey; only `crossesLevels` pieces may
  change storey), 2 stands on a support and so far only moves with the piece below it. `/möblera vrid` turns a floor
  piece 45° about the vertical and a wall piece 45° about the wall normal, both like the web.
- **Groups.** When a floor piece is selected, every other receiver whose base (`BaseDrop` below its origin) lies inside
  the selected piece's top box (`SupportMin`/`SupportMax`, local, ±`REARRANGE.supportGap`) joins it
  (`src/furnituregroups.js` `onTop`). Members keep their pose relative to the carrier's preview and every row is sent
  as one `moves` write (`FurnitureMove.ManyFromUnreal`, up to 32 rows, distinct ids).
- **One hub.** The controller's E (`TryFurniture`) and the chat's `/möblera` (`FurnitureCommand`) reach whichever
  receiver `GetActorOfClass` returns; both forward to the receiver marked `IsHub`, which dispatches to `Receivers`.
  Only the hub requests and reads the shared snapshot; every receiver applies its own row only when the row's revision
  is newer. `Notice` writes the status to every receiver. `/möblera återställ` sends the selected piece's exported pose
  with its group (src/rearrange.js `restoreOriginal`).
- **Bound so far (`PORTED`).** The wardrobe plant (#2339), the wine rack, the string shelf, the living-room painting,
  the pineapple mirror, the TV bench and the TV on it (#2647); the armchair, the two stools, the eight chairs, the sofa, the double bed, the bunk beds, the daybed, the coffee table, the side table, the dining table, the floor lamp, the tube lamp, the rattan lamp, the four wall lamps, the Christmas tree, the nightstands and night lamps, the chests of drawers, the ALEX desk drawers, the Hue Go, the display cabinet, the wardrobe and the vanity with their mirrors, the desks, the secretary, the palm, the hooks and racks, the cleaning cupboard, the smart speakers, the bedrooms' wall TVs, the laptop, the SYMFONISK speakers, the basketball holder and the six rugs (#2845). A wall-mounted TV moves as a floor piece at its height, as on the web (`usesSupport` leaves it out; `web_rules` reads `mount: 'wall'` from src/config.js); its screen, Ambilight lights and caption are attached to it (`build_lounge_tv.py`).
  `furniture_seats.py` keeps each of those pieces' places to sit in the piece's own frame; after every layout row `FollowSeats` writes them
  to `BPC_LundenRest` (`SpotEye`, `SpotAim`, yaws) and `BPC_LundenNetwork` (`RootBases`), the points to stand up on to `ExitCandidates` and a plant's watering box on the piece to
  `BPC_LundenWatering` `PlantCentres` (the wardrobe plant's had stayed behind since #2339); `FollowCat` moves the indoor cat's
  seat and bed places (`SpotCm`, `SpotYaw`) and the soft tops a carried cat may go down on (`SoftMin`/`SoftMax`, axis-aligned:
  exact at quarter turns, the largest box of the same shape inside the turned top otherwise). A rumpled duvet's overlay
  (`build_bedcare.py`) is attached to its duvet before the layout can move a bed. `FollowTops` moves the hand's put-down tops on
  the piece (`TopMin`/`TopMax`, fitted like the soft tops), the hand's things lying on them where the piece stood (`LastFrame`;
  not held, not in a slot) and fixed decoration listed at build time (`Decor`: the fruit bowl); a moved thing is saved as
  placed (`RememberHome`), so a restart, which replays the layout from the export pose, finds it there. A top belongs to the
  smallest bound piece whose box holds it, not at that piece's foot (`top_owners`: the tree's wide box holds the side table's
  top, a dresser's highest point is its lamp, a night lamp's box starts on the nightstand's top); the cat's warm places
  follow the piece owning their top. A thing of the hand whose export home is inside a piece but on none of the tops (the
  basketball in its wall holder; the web's `furnitureHome` is the thing's scene parent, not exported) belongs to the smallest
  bound piece holding it (`item_owners`) and follows while it is still inside. A rug moves the hand's rug place
  (`RugCentre`, and `RugYaw` the other way: `FindSpot` turns the offset by it). The light pools on rugs and floors belong to
  the fixed ceiling lamps and lie in world space, so they need nothing. Groups follow `groupFor`: `GatherMembers` walks the
  growing group (what stands on what stands on the piece), a rug carries nothing, and a piece's support is its highest own
  top (the gaming desk's, not its screen) when it has one. A floor piece placed in Unreal stands at `FloorRest` (its rest over
  the floor without the rug under it at export) plus `RugLift` at the new place (`src/rearrange.js` `rugFor`/`rugSupport`: the
  highest rug on the storey holding all four footprint corners, 2 cm slack); a rug itself gets none. Actors built after the interaction level follow by tag (`DecorTags`: the display
  cabinet's own light and its five washes, `build_cabinet_washes.py`). The mirrors' live picture reads the glass where it is
  (`BP_LundenMirror` `PickMirror`), so it needs nothing. `FollowLamps` moves the
  piece's `BP_LundenLamp` actors (lighting level, `lamp:<id>`); away from the export pose a lamp's light drops its plan mask
  (#2732, baked for that place) and casts real shadows instead, an intended difference from the web's wash (#2952); back home
  it gets its mask again and no shadows. So E, the own figure, getting up, the cat and the others' view follow
  ([pictures](../verification/2845/README.md)). A rug placed in Unreal sends, in the same write, a row for every other
  floor piece whose rug lift changes and for what stands on it (`AddRugRows`, `src/rearrange.js` `reconcileRugSupport`; one
  level of the group; loose things on the floor are not reconciled). Shadows and ambient occlusion follow by themselves: the project has no baked lighting (Lumen only) and the
  web's contact shadows are not exported.
- **Last accepted layout without a connection (#2885).** As the web's `lunden.furniture.layout` (`src/rearrange.js`
  `CACHE`: the whole accepted state, written whenever one is applied, applied at start before the first `/furniture`
  answer), the hub stores every new `furniture.csv` packet and every new `furniture-materials.csv` packet from the
  launcher in the save's shared settings (`BFL_LundenSave` `SetSetting`, keys `FurnitureLayoutCache` and
  `FurnitureMaterialsCache`). At its first sync (`RestoreLayoutCache`, before the bridge is read) the hub replays the
  cached layout, and each textile receiver its cached choices (`RestoreFabricCache`), so a game started with no bridge
  (launcher `--offline`, or none at all) shows the last accepted poses and textiles. The ordinary revision rules decide
  afterwards: a row or surface replaces the cached one only with a newer revision, and the next accepted packet from
  the bridge replaces the cache. Deviations from the web: the cache lies in the shared settings, so it is the same
  for every local player (the shared home is the same for them all) and "Återställ hemmet" keeps it, while the web's
  copy is per player and goes with "Återställ"; both only show the shared state until the server answers. Test:
  `tests/test_furniture_offline.py` (three game starts on one isolated save: bridge, no bridge then a newer answer,
  no bridge; pictures with an RHI). Results: [docs/verification/2885/](../verification/2885/README.md).
- **Test.** `tools/unreal-engine/tests/test_furniture_rearrange.py` (RHI, isolated bridge folder) selects with E, turns,
  cancels, places and saves the painting and the TV bench with its TV, rejects the floor and furniture for the
  painting and a wall for the bench, ignores an older snapshot, replays the saved poses after a second game start,
  loads the newer layout after a conflict and resets the bench. `FurnitureLayoutTests`
  `GroupMoveIsAtomicAndAStaleWriteCannotOverwriteItInTheLocalWorker` sends the bench and TV through two launcher
  bridges to a private local Worker (`cloudflare/dev.mjs` on loopback): one revision for the group, a stale group write
  gets a conflict and leaves the newer poses. `tools/rearrange2647browser.cjs` photographs the web from the same cameras
  with the same poses. Results: [docs/verification/2647/](../verification/2647/README.md).

## Avatars: skeleton and movement (#2290)

G15's first half: human figures stand, walk, run, crouch, jump and sit on Epic's Mannequin, as other players (#2292)
and in the mirror (#2291). #2290 owns `/Game/Lunden/Avatar/Rig/`, `/Game/Lunden/Avatar/Animation/`,
`build_avatar_rig.py`, `avatar-contract.mjs`/`.json`, the format of `avatar-extensions.json`, `tests/test_avatar_rig.py`
and `tests/capture_avatar_rig.py`.

- **Mannequin from the engine.** The builder copies the Third Person template's `Characters/Mannequins` folder
  (`Templates/TemplateResources/High`, part of the installed 5.8.4 engine, under the engine licence; no Fab content
  and no new notice) to its own package path, moves `SK_Mannequin`, `SKM_Manny_Simple`, `PA_Mannequin` and the
  `MM_Idle`, `MF_Unarmed_Walk_Fwd`, `MF_Unarmed_Jog_Fwd` and `MM_Jump` clips into `Avatar/` (references fixed by
  the move) and deletes the rest of the copy. The mesh wears `M_LundenAvatarNeutral` (grey) until #2291's looks dress
  it, so the template's 30 MB of textures stay out of LFS. About 21 MB of LFS in all, 16 MB of it the mesh.
  `SK_Mannequin` keeps an editor-only retarget-source path to the template's `SKM_Quinn_Simple`, which is not in the
  project; no Python API edits that list, and the builder fails if anything the game loads reaches a package outside
  `Avatar/` (the web rig included).
- **Retargeting.** `models/avatar-rigged.glb` is imported to `Rig/Web/` as the source (its 15-bone rig and the `sit`
  clip). `IK_LundenWeb` has six chains named like the template's (Spine, Head, Left/RightArm, Left/RightLeg),
  `IK_LundenMannequin` uses the engine's auto-generated Mannequin definition, and `RTG_LundenWebToMannequin` maps the
  six chains and aligns the Mannequin's A-pose arms to the web's hanging arms. The batch retarget makes
  `AS_LundenSit`. The imported web rig faces -Y and the Mannequin +Y, and the retargeter keeps the chains' global
  directions, so the sit branch of the ABP turns that pose half a turn about the pelvis.
- **Movement, as the web does it.** `ABP_LundenAvatar` (no state machine; Blueprint-built nodes):
  idle (`MM_Idle`) or, above the web's `AVATAR.walkSpeed` (25 cm/s), walk/jog clips on explicit clocks advanced by
  `DeltaTime × Speed / the clip's own ground speed`. That speed comes from the clip's root motion (walk 300, jog 600
  cm/s; the clips play root-locked because #2292 moves the actor), so the planted feet keep the ground speed at any
  pace. The jog takes over at 255 cm/s, the middle of the web's walk-to-run blend `AVATAR_GAIT.run` (2.1–3.0 m/s), so
  the player's walk (160) walks and sprint (320) runs. The crouch is the web's own rule rather than a clip: hips down
  by `hipDrop × Crouch` and back by `hipForward × Crouch`, the spine leaned by `crouchLean × Crouch`, the feet held on
  the template's `ik_foot_*` bones by two-bone IK with knee poles ahead of the knees, so crouch-walking works at any
  `Crouch` between 0 and 1. Airborne plays `MM_Jump` (restarting each jump) and `Pose` > 0 the sitting pose.
- **`BP_LundenAvatar` (Actor) is the interface.** `SetMotion(Speed cm/s, Crouch 0..1, Airborne, Pose)` takes the web's
  wire values (`c`, `pose`: 0 none, 1 sit, 2 lie, 3 long sit); #2292 also sets the actor's location (the feet) and
  yaw (the way the figure faces). `Body` is the Mannequin `SkeletalMeshComponent`, scaled to the web's standard
  1.75 m (`AVATAR_HEIGHT.base`, 0.969 × the 180.5 cm mesh), yaw −90 so its +Y faces the actor's +X, posed off screen
  too. `LookCode`, `HeightScale` and `WidthScale` are for #2291, whose look component is the `Look` row of
  `avatar-extensions.json` (`formatVersion` 1, rows `{name, class, owner, what}`, added and removed by the builder
  like `player-extensions.json`).
- **Hit zones follow the shared contract, not the skeleton** ([storage.md](storage.md#current-shared-head-contract-974-893-894-979)).
  `HitZones/HeadPivot` holds `HeadLower`, `HeadMiddle`, `HeadTop` (boxes from `PVP_HEAD_BOXES`) and
  `HitZones/BodyPivot/BodyZone` the body capsule (`COMBAT.body` 0.25–1.75 m, `hitRadius` 0.4 m). `SetMotion` puts the
  pivot at the contract's hip and lean for standing/crouched, seated or lying, exactly as `rifleBoxPose` does;
  `HitZones` scales by `WidthScale`/`HeightScale`. The zones are query-only overlaps tagged `hit:head`, `hit:head:<i>`
  and `hit:body`, hidden in game. The rendered head is about 7 cm ahead of the boxes' centre when standing (the
  Mannequin's idle stance) and slightly lower when crouched; the zones are deliberately independent of it.
- **Values come from data.** `node tools/unreal-engine/avatar-contract.mjs` imports `src/config.js` (no browser) and
  writes `avatar-contract.json`: the boxes, crouch and rest frames (sit/lie read back from `playerBodySegment`),
  gait thresholds and the web's own answers (`rifleBoxHeadContact`, `playerBodySegment`, `rifleHeadBaseY`) for 710
  rays through a standard figure in five states. `--check` fails when the file no longer matches `src/config.js`.
  The builder hashes the script, the contract, the extension rows and the GLB (`Lunden.SpecHash`).

```text
node tools/unreal-engine/avatar-contract.mjs [--check]
node tools/unreal-engine/avatar-lie.mjs
node tools/unreal-engine/avatar-longsit.mjs
git lfs lock <every .uasset under unreal/Lunden/Content/Lunden/Avatar/>
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_avatar_rig.py [--force | --check]
copy tools\unreal-engine\tests\test_avatar_rig.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_avatar_rig
```

The looks, height and mirror came in #2291. The ordinary lying pose came in #2348. Gestures, carrying, facial
motion, the web's foot IK on stairs and slopes (`avatarfootik.js`; the stair lean came in #2669), turning steps and idle sway
remain in the porting backlog. The template walk is a brisk 3 m/s stride, so at the web's 1.6 m/s the steps
are longer and slower than the web's (`AVATAR_GAIT.stepHz`); stride warping would need another Epic plugin.
Results: [docs/verification/2290/](../verification/2290/README.md).

## Avatars: looks (#2291)

G15's second half: a web look code gives the same figure in Unreal. #2291 owns `/Game/Lunden/Avatar/Looks/`,
`build_avatar_looks.py`, `avatar-looks.mjs`/`.json`, `avatar-parts.mjs`/`.json`, `avatar-looks.html`,
`capture-avatar-looks.cjs`, `tests/test_avatar_looks.py`, `tests/capture_avatar_looks.py` and the `Look` row of
`avatar-extensions.json`.

- **The code, bit for bit.** `avatar-looks.mjs` imports `src/config.js` and writes `avatar-looks.json`: the digit
  ranges, the extension tags in the encoder's order (the wire tags `d`, `s` are read, never written) and a field table
  (digit or tag, multiplier, radix, value when absent; 55 fields), checked against the web's own `decodeAvatarLook` /
  `encodeAvatarLook` for 4000 random looks, 16 fixed samples and 16 malformed codes. `BPC_LundenLook` keeps the digits
  and the raw tag values, so `ParseLook` + `EncodeLook` give the web's re-encoding exactly (a 7-digit code gains `00`);
  `LookField(Name)` reads one field. Exact for every code a web client writes; a hand-written extension the web's
  decoder would normalise (a zero or out-of-range tag value) is kept as written.
- **The web's own figure, in pieces.** `avatar-parts.mjs` runs the web's figure builder (`avatarModelGeometry`, three.js
  in Node) for 735 looks and records every part it merges (a loader hook wraps `mergeGeometries`; nothing in `src/`
  changes). A part's rule is the set of looks it is built for (style, sleeves, gender, facial hair and its cut, trouser
  and top model, shoe model, socks), found from every pair of choices plus a counter-check of each value a part was not
  seen with, and verified to reproduce the builder's part list for all 735 looks; the accessory a vertex shader keeps
  (glasses, earrings, hat, headphones, necklace, ring, bracelet, watch) mirrors `faceShape` in `src/avatar.js`.
  Parts with one rule form a piece: 97 GLBs (164k vertices, 14 MB) on the bones and bind of `models/avatar-rigged.glb`,
  UV0 = (colour region, shade), UV1/UV2 = a fixed colour. `avatar-parts.json` keeps the rules, the GLB hashes and,
  per sample, the web's pieces, region colours (read back from the builder's output), scale and bind-pose height.
- **Assets.** `BP_LundenMirror`, `M_LundenMirror`, `WBP_LundenLookMenu`, `Level_LundenMirror`, `Pieces/SKM_LundenLookPiece_NNN` on `SK_LundenLook` (the looks' own skeleton: `Rig/Web/` stays
  editor-only, which `build_avatar_rig.py` enforces), `M_LundenLook` (one vector parameter per region, a Custom node
  picks it), `IK_LundenLook` (a copy of #2290's `IK_LundenWeb`), `RTG_LundenMannequinToWeb`, `ABP_LundenLook`
  (Retarget Pose From Mesh from the parent component, then the head bone scaled by `HeadScale`).
- **`Look.ApplyLook(Code)`** on `BP_LundenAvatar`: parses the code (an invalid code changes nothing and returns false),
  attaches `Figure` (the core piece, always shown) to `Body`, which keeps animating hidden, shows the pieces the rules
  pick (a pooled `SkeletalMeshComponent` each, leader pose `Figure`; spare ones get no mesh), sets the region colours
  as `avatarModelGeometry` does (lips from the skin and `lipTint`, then a lipstick; brows and beard), scales the figure
  as the web (`avatarProportions(height)`: body and head bone; without a height the wire's seeded `tall`, else 1) and
  sets the avatar's `LookCode`, `HeightScale`, `WidthScale` and hit zones. #2292 calls it for other players.
- **The player's own figure, the menu and the save.** `SelfAvatar()` (in `BP_LundenMirror` and the menu) finds or
  makes the player's `BP_LundenAvatar`: its `Look.CaptureOnly` makes the figure (and the hidden Body) visible to scene
  captures only, so the first-person view never sees it; no collision; it wears `BFL_LundenSave.GetLookCode()` (#2288),
  or the samples' plain look `012340100` without one (*assumption*: the web seeds a missing look from the player's
  name or id). The menu button **Utseende** (`ui-extensions.json` row `Look`, #2286's `OpenExtension`) opens
  `WBP_LundenLookMenu`: a code field (a pasted web code works), Föregående/Nästa through the 16 sample looks,
  **Använd koden** (`ApplyLook` on the figure, then `SetLookCode` with the code as the web re-encodes it; an invalid code
  changes nothing) and **Klar**. Under the code box two rows step through the **choices** (#2670): `‹ Del ›` (for
  example "Hår – Frisyr") and `‹ Värde ›` (for example "Långt (2 av 5)"); clicking the words steps forward too. See
  [Avatars: look choices (#2670)](#avatars-look-choices-2670). The web's sliders and colour pickers themselves are not
  ported.
- **The mirror** (`BP_LundenMirror`, sub-level `Level_LundenMirror`, placed by the builder at the web's hall NISSEDAL:
  `HALL_WALL.tall` through `avatar-looks.mjs` and `coordinates.mjs`, 1 mm in front of the imported glass). At BeginPlay
  a plane the size of the glass gets `M_LundenMirror` (unlit; the render target at the screen position, mirrored left to
  right, taken back to scene light) and a `SceneCaptureComponent2D` (clip plane at the glass; its target is fitted to the viewport by `FitTarget`, see below). Every frame, after the camera
  (`TG_PostUpdateWork`), the player's figure stands at the player's feet with the control yaw and walking speed, and the
  capture takes the player's camera reflected in the glass (the same view, converted to the capture's horizontal angle,
  #2620); it renders only while the glass was on
  screen in the last 0.25 s, plus 30 frames after another glass takes over or the eye jumps. **Size (#3137):** `FitTarget`
  runs before each capture and resizes the one render target to the viewport, at Medel and up (overall scalability 2..4 or
  a custom mix) the full viewport, at Lägsta and Låg half of it (`MIRROR_FULL_LEVEL`, `MIRROR_LOW_SCALE`). It used to be sized
  once, at BeginPlay, from half the viewport; a packaged game's viewport can still be 0 x 0 then, so the target stayed at
  the 64 px floor and the glass showed a smear (the user's 92 FPS report). `tests/test_mirrors.py` shrinks it to 64 px and
  requires the refit. **Cost:** one extra scene render at the target's size while the mirror is seen, and
  `r.AllowGlobalClipPlane=True` (#2291's own commented section in `DefaultEngine.ini`), which adds the clip-plane test
  to every base-pass vertex shader; without it the wall behind the glass would hide the reflection.
- **The room's light in the mirror (#2904, #2948).** The glasses were black indoors because the ambient and window
  light is a post-process material (`M_LundenWindowDaylight` on the sky's `Weather` component), not light in the scene;
  the game uses no Lumen at any graphics level. A capture's default source (`SCS_SceneColorHDR`) is copied before
  post-processing, and without a view state Unreal skips every post-process material. The capture therefore takes
  `SCS_FinalColorLDR` with `bAlwaysPersistRenderingState` into an RGBA8 target, as `render_view` does: the displayed
  picture, so the glass also shows the weather and the AO and lamp-pool layers. `M_LundenMirror` undoes the display
  encoding and the Neutral curve (`mirror_glass.SCENE_HLSL`) and multiplies by `EyeAdaptationInverse`, so the player's own
  exposure and tone mapping show it once. Colours beyond 99.5 % white are held there. A change of
  `neutral_tonemap.py`'s curve must be made in `SCENE_HLSL` too; `tests/mirror_glass_test.py` compiles both and checks the
  round trip to 1/255. The extra render includes the post-process passes, at the target's size (#3137: full viewport from Medel; rough GPU
  times in docs/verification/3137/README.md).
- **The flat's other mirrors (#2904).** The web hides every `Reflector` but the one in use, so the export carries only
  the pale glints glass under it, and Unreal had a live picture in the hall alone. The same actor now serves them all
  with its one capture and one render target, as the web's shared target does. `mirror_glass.py` finds the glasses in
  `Import/l1007.glb` by material key: the downstairs bathroom's oval, the bathroom cabinet upstairs, LINDBYN, the
  upstairs NISSEDAL, the closet, the vanity and the pineapple. Each frame `PickMirror` takes the best glass in front of
  the eye (within 4 m, the web's `MAX_DIST`; near and head-on wins; within 2 m in height, a *guess*, for the web's level
  rule). `Activate` puts `M_LundenMirror` on that imported mesh, so the picture keeps the glass' shape and follows the
  cabinet door and moved furniture, and gives the previous glass its own material back. Still at most one extra scene
  render per frame. SKOGSGRÄNSEN keeps its tint without a picture (#2490, #3111). The visitable flats' mirrors are plain metal on the web too
  (`src/standardinterior.js`, #3110), and houses A, B and C have none in the export. Not carried: the web's dimmer picture in
  the lit mirrors and the fog after a shower. `tests/mirror_glass_test.py <export>` checks the table without Unreal;
  `tests/test_mirrors.py` (`-WithRhi`) checks each glass in play and fails unless its middle is 0.6–1.6 times as bright as the
  player's whole own view of the room from the same eye (*guess*; a true copy is about 1). After an import that changes a mirror, run `build_avatar_looks.py --mirror-only`.
- **Not carried** (the web shapes them in its vertex shader; Unreal keeps the bind shape): face and head sliders, the
  gender's face form, body build, hair length and tucking under a hat, finger poses and ring bends, cloth, age,
  freckles, make-up other than lipstick, patterns, metal colours, clear lenses (see-through on the web) and the phone.
  A legacy code without a height takes 1 where the web uses the player's seeded `tall`. 10–21 draw calls per figure.
- **Head scale.** `ABP_LundenLook` reads `Look.HeadScale` at every update (a look applied before the anim instance
  existed lost it before; the play test checks the child's head bone, 1.326).
- **No Root Motion op** (#2367). `RTG_LundenMannequinToWeb` keeps UE's default ops except Root Motion. The web rig's
  root bone is `hips` itself, so that op put `hips` on the ground under the pelvis after the FK chains had placed the
  legs. The pieces rigid on `hips` (the briefs, the fly) then showed as a grey patch at the feet, and the trousers'
  waist, blended with `hips`, stretched into a dark sliver on the inner thigh.

```text
node tools/unreal-engine/avatar-looks.mjs [--check]
node tools/unreal-engine/avatar-parts.mjs [--check] --out <Windows clone>/unreal/Lunden/Saved/avatar-parts
git lfs lock <every .uasset under unreal/Lunden/Content/Lunden/Avatar/Looks/>
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_avatar_looks.py [--force | --check]
copy tools\unreal-engine\tests\test_avatar_looks.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_avatar_looks
```

`test_avatar_looks` round-trips the samples (all 55 fields), answers the malformed codes as the web and, on a
`BP_LundenAvatar`, checks every sample's pieces, region colours (within 0.002), scale and bind-pose height (within
1 cm) against the web. Its play part (PIE on `L_Lunden`, the save slot set aside by `save_isolation`; it adds
`Level_LundenMirror` in memory when the map does not list it yet) opens the menu through the Utseende button, applies
and saves codes, refuses an invalid one, checks the child's head bone, the figure at the player's feet and the capture
at the reflected camera, and that the chosen look is back after a second PIE start. After `build_avatar_rig.py` rebuilds `BP_LundenAvatar`, rebuild the looks with `--force` (the
component calls the avatar's functions). Results: [docs/verification/2291/](../verification/2291/README.md).

## Avatars: look choices (#2670)

The look menu's choices are the web customizer's (`index.html`, `src/customizer.js`) for every part the Unreal figure
draws: 25 choices, 161 values, in the web's order and words. `avatar-looks.mjs` writes them to `avatar-looks.json`
`choices` (key, group, title, values with names), with `choiceRule` (the tables of the edit) and `choiceSamples`.

- **Kropp:** Figur, Längd (100–210 cm in 5 cm steps, a *guess*: the web's slider is per cm; a typed height between the
  steps is shown and kept), Hudfärg (the ten tones). **Hår:** Frisyr, Hårfärg, Ansiktshår (the web's six: none, beard,
  moustache, both, stubble, short beard). **Ansikte:** Ögonbryn (as the hair or a colour), Ögon, Läppfärg.
  **Kläder:** Tröja (eleven), Modell, Ärmar, Byxor och kjol, Byxfärg, Skor, Skofärg, Strumpor. **Tillbehör:**
  Huvudbonad, Glasögon, Örhängen, Hörlurar, Halsband, Ring (finger and hand), Armband and Klocka (model and wrist).
- **The edit.** `BPC_LundenLook.SetChoice(Code, Choice, Value) -> Result` writes the field into its digit or tag and
  drops a tag back at its value when absent, as the web's encoder does; the skin tone writes the old tone's digit and
  the extended tone, the top its digit, facial hair the beard's cut too (`setBeardChoice`); then the `u` tag (a top
  beyond the digit's ten, an extended tone) and the `z` tag (no metal without a ring, bracelet or watch) are
  re-derived. `ChoiceValue(Choice)` reads a choice back; `SetField(Name, Value)` is the generic write.
  `avatar-looks.mjs --check` runs the same edit for every choice and value on 600 looks (96,600 edits) and compares
  it with the web customizer's own setter followed by `encodeAvatarLook`: the code must be identical.
- **The menu.** `WBP_LundenLookMenu` keeps `Choice` and the flattened table (`ChoiceKeys`, `ChoiceTitles`,
  `ChoiceStart`, `ChoiceCount`, `ValueList`, `ValueNames`); `StepValue` sets the next or previous value through
  `SetChoice` and then `Apply`, so a choice dresses the figure and is saved exactly as a typed code. The widget tree
  carries the metadata `Lunden.MenuTree`; an older tree is made again by the builder. `--choices-only` rebuilds the
  component's functions and the menu from the existing pieces.
- **Not offered** (the figure keeps the bind shape, see the looks section): face and head sliders, nose form, body
  build, hair length, age, freckles, birthmarks and uneven skin, eye make-up, blush, metal, pattern and outerwear. A
  code that carries them keeps them through every choice.
- `tests/test_avatar_choices.py` checks `SetChoice` against `choiceSamples`, then in PIE steps every choice with the
  menu's own `ValueNext` from the samples' "everything at once" look to the web-checked code of each step, and
  compares the own body, the mirror figure, the presence frame and a synthetic peer (code, pieces, colours, scale).
  Results: [docs/verification/2670/](../verification/2670/README.md).

## Avatars: lying down (#2348)

`avatar-lie.mjs` samples the web's `applyRestPose` with pose 2 on the web rig. It writes the transient `AvatarLie.glb`
and source receipt under `unreal/Lunden/Saved/avatar-lie/`. Run it before rebuilding the avatar rig. The Unreal rig
builder imports the clip, retargets it through the existing Web-to-Mannequin chains and saves `AS_LundenLie`.
`--lie-only` and the looks builder's `--mirror-only` rebuild this slice from current rig and looks packages.
Both builders' `--check` modes validate the regular package set.

The L1007 bed keeps the existing rest action. `E` lies down and a second `E` restores walking. The mirror and the
first-person body use the published resting anchor and the chosen appearance. The first-person body hides the head
and arms from its own camera. Peers use pose 2 with the same rig and appearance path. `test_avatar_lie.py` opens the
ordinary map with an isolated save and checks the real E input, the three bodies and the return to walking.

## Avatars: own body, long sit and stairs (#2669)

- **Own body.** `BP_LundenMirror`'s `FirstPersonRest` figure is the player's own body at all times it fits the
  view (`src/avatarselfview.js`): settled on a sit or lie spot, and standing, walking or crouching on the ground
  (`IsMovingOnGround`, not attached to anything). Standing, it is rooted `SELF_STAND.back` (+`crouchBack` at full
  crouch) times the height scale behind the eye (`avatar-looks.json` `mirror.selfStand`). Head and arms stay hidden
  from the own camera and the body is hidden in scene captures; the mirror keeps its full figure. One actor carries
  every pose, so getting up plays the ABP's 0.3 s sit-to-stand blend instead of a cut.
- **Long sit.** `avatar-longsit.mjs` bakes the web's pose 3 (#1237, legs out on the furniture) like `avatar-lie.mjs`
  into `Saved/avatar-longsit/`; the rig builder retargets it to `AS_LundenLongSit` and the ABP plays it for pose 3.
  Run `node tools/unreal-engine/avatar-longsit.mjs` before the rig builder; `--long-sit-only` rebuilds the ABP (and the
  clip only when it is missing or with `--retarget`). `export-player.js` exports `spawn.restLegsUp.legsUp`, one flag per
  `spawn.rest.spots` index (the sofa's chaise, sitting up in bed, the sun loungers), beside `spawn.rest` so the player's
  and the rest exit's hashes stay. The mirror (`LongSitSpots`, own body and mirror figure) and `BPC_LundenNetwork`'s
  `LocalFrame` (`LongSitSpots`, what other players see) turn those spots into pose 3.
- **Stairs and slopes.** `ABP_LundenAvatar` derives each figure's climb gradient from its own frame-to-frame motion
  (cm up per cm along the ground, filtered over `STAIR_FILTER` 0.25 s, a *guess* that spans one step) and applies
  `stairTerms` from `avatar-contract.json` `stairs` (`AVATAR_STAIRS`): the lean and hip sink on top of the crouch's
  pelvis and spine modifiers, and the stride shrink as a faster walk/jog clock (shorter steps at the same ground speed).
- **Feet on the ground.** Per foot the ABP traces the ground under the clip's `ik_foot_*` bone, from `maxRise` over
  the root down to `maxDrop` under it, and eases the foot onto it at `rate` (swinging) or `rateStance` (planted, never
  under a reached tread, #2208) from `footIK` (`AVATAR_FOOT_IK`, `src/avatarfootik.js`); a swinging foot also rises by
  the stair gait's `lift`. The offsets move the `ik_foot_*` bones before the leg IK; the hips follow by `hipFollow`.
  Whether a foot swings is read from its clip height (`FOOT_PLANTED` 13 cm, full at +`FOOT_SWING` 6 cm, *guesses*).
  The sole's slope pitch and the handrail hand (the web's registered rail polylines, not exported) remain unported.
- `test_avatar_selfbody.py` checks the standing root, walking speed against the mirror, the bed's long sit for the own
  body, mirror and presence frame, the visible stand-up blend, a walk up the flat's own winder stair (gradient, lean,
  stride, foot offsets), a pose-3 peer beside the player and a peer climbing and descending an 18/28 cm stair.

## Avatars: gaze, expressions, talking, breathing and weather reactions (#2671)

`avatar-life.mjs` writes `avatar-life.json` from `src/config.js` (`AVATAR_BLINK`, `AVATAR_GAZE`, `AVATAR_LIDS`,
`AVATAR_EXPR`, `AVATAR_MOUTH`, `AVATAR_TALK`, `AVATAR_BREATH`, `AVATAR_CHEST`, `AVATAR_WET`, `AVATAR_OUTERWEAR`) and
the web's pure helpers (`src/avatargaze.js`, `src/avatarface.js`, `src/avatarbreath.js`, `src/avatarchest.js`,
`src/avatarweather.js`, `src/avataroutwear.js`). `avatar-parts.mjs` also extracts outerwear top models `cut = 3`
(jacket) and `cut = 4` (coat) (103 pieces total) and packs `facePart + 256 * bare + 512 * headRole` in `UV2.y`,
bind-pose coordinates in `UV3` / `UV4.x`, and the talking jaw weight in `UV4.y`.

- **Material (`M_LundenLook`, `M_LundenBreathPuff`, built by `avatar_life.py`).** Base colour and roughness apply
  exertion cheek flush and forehead/nose sweat sheen, rain soaking (darkening and wet gloss) and snow patches on
  upward-facing upper surfaces. World Position Offset deforms the bind-pose face and torso using `head`/`torso`
  socket basis vectors for iris gaze shift, lid/lash blinking, talking jaw drop, facial expressions (`smile`,
  `surprise`, `grimace`) and chest/belly/shoulder breathing. Cold outdoor exhales emit soft pooled translucent planes
  (`M_LundenBreathPuff`, 4 slots per avatar, created lazily).
  **Four UV sets at most (#3100).** A skeletal mesh keeps `MAX_TEXCOORDS = 4` and the GPU-skin vertex factory
  refuses a material that reads a fifth. A material that did so was left without shaders and hung the shipping cook.
  `avatar-parts.mjs` therefore packs UV0 = (region, bind z), UV1 = (red, green; red is also the shade),
  UV2 = (blue, the integer facePart/bare/headRole code plus half the talking jaw weight) and UV3 = (bind x, bind y).
- **State and animation (`BPC_LundenLook`, `ABP_LundenLook`, `BP_LundenMirror`, `BP_LundenPeer`).** `BPC_LundenLook`
  ticks `StepLife(Delta)`: reading the shared sky weather (`BP_LundenSky` driven by `BP_LundenRealWeather`, #2608) and
  outdoor state (`BPC_LundenStepSurface.StepInfo`), updating wetness/snow and automatic jacket/coat (`OuterWorn`,
  switching `ChoosePieces` + `ColourLook` to `cut = 3/4` and `outerColour` outdoors in cold/rain/snow and removing it
  after 4 s indoors), random blinking (suppressed under sunglasses), target-seeking gaze (`SolveGaze`, preferring
  talking avatars within 6 m), facial expressions, talking mouth and head nod/tilt, and breathing/exertion.
  `ABP_LundenLook` applies additive `HeadRot` and `TorsoRot` every frame. `BP_LundenMirror` forwards camera pitch to
  the mirror figure and syncs weather/outerwear/breath state to the first-person own body (`SyncSelfState`);
  `BP_LundenPeer` forwards network `HeadYaw`/`ViewPitch` and exposes `StartTalking`. A chat line from a peer
  (`BPC_LundenSharedRoom.ReadRoomEvent`, row `m`, field 2 = the sender's id) calls `BPC_LundenNetworkPeers.TalkPeer`,
  so the speaker's figure talks as the web's `ghosts.talk` → `avatar.talk` does.
- **Face-part ids.** `avatar-life.mjs` reads `FACE_PART` from `src/avatar.js` (not exported, parsed from the source), so
  the material's eye (3) and iris (26) tests match the ids `avatar-parts.mjs` packs into `UV2.y`.
- **Verification.** `node tools/unreal-engine/avatar-life.mjs --check`, `test_avatar_gaze_weather.py` (unit parity vs
  web reference vectors + PIE check across own body, hall mirror and remote peer with identical look code), and matched
  web/Unreal renders via `capture-avatar-gaze-weather.cjs` and `capture_avatar_gaze_weather.py`. Results:
  [docs/verification/2671/](../verification/2671/README.md). Run the test with `run-tests.ps1 -WithRhi`: under NullRHI
  `BPC_LundenDrawings` logs Blueprint runtime errors that fail any PIE test on `L_Lunden`. Tests set component variables
  with `PropertyAccessChangeNotifyMode.NEVER`: a notified change on an editor-world actor reruns its construction script
  and replaces its components, so a later `call_method` runs on the discarded component and changes nothing. In a checkout
  without the imported world the test adds two floor slabs (hall mirror view, start spot) and a `BP_LundenSky`; the peer
  comes through the production receiver (`BPC_LundenNetworkPeers.ApplyPeers`) and talks through `TalkPeer`.

## Avatars: greeting, talking to and hugging another player (#2672)

The web's player-to-player gestures (`src/ghosts.js` greet / wave, `src/main.js` greetPlayer and
onGreet; the room's `{ t: 'g' }` in `cloudflare/players.js`). `avatar-social.mjs` writes `avatar-social.json` from
`GHOSTS.hello` / `greetEvery` / `wave`, `armTarget.up`, the wave's phase rate (a literal in `src/ghosts.js`, read from the
source), `HUG.phrase` / `KISS.phrase` and `PLAYERS.greetPhrases`, with reference samples of the web's hand target; the
player menu's words (`src/ghosts.js` choices, `src/conversation.js` rows and reasons, `HOLD.reach`), the conversation
(`CONVERSATION`, `conversationwire.js` kinds, labels and lines) and the hug (`HUG`, samples of `hugAmount`).

- **Lines that stay at home (#2837).** `shared_commands.py` gives `BPC_LundenSharedRoom` `RunLine`, which `SendChat` asks before
  it sends: what the web runs at home (`src/cheats.js isCommand`), and every line that starts with `/`, is answered as the
  chat's notice and never reaches the other players. An hour for the clock goes to the room as `shared tm <hour>`; the launcher
  (`RoomClock.Set`) asks for it on the room's present date, as `src/timesync.js`. Lines whose feature Unreal lacks say so.
  The chat's own `/tysta namn` and `/prata namn` (src/chat.js `command`) work as on the web: `MuteLine` keeps the names
  (lowercase, until the game restarts; nothing is sent or stored), `ReadRoomEvent` drops a muted player's line and figure
  talk (`IsMuted`), and `ShownTyping` leaves them out of "skriver…".
  `test_network_shared` writes such lines in PIE, including a muted and an unmuted player's line; `RoomClockTests` and the local Worker test check the request and its answer.
  The two cleaning codes (`src/cheatclean.js`) run `CleanHome(Everything)`, which calls `CleanUp(Everything)` on each
  system in `shared_commands.py` `CLEANERS`; each system's own builder decides what it cleans and saves it. The smaller
  code: `BP_LundenMess` (every spot, the dust clock and the dishcloth's wipes), `BPC_LundenDishes` (every thing clean),
  `BP_LundenHob` (the pan clean), `BP_LundenWaste` (the bins empty with their bags, the tied bags gone; a bag in the hand
  goes home first), `BP_LundenDrinks` (a glass that is not full emptied, the empty carton thrown away), `BP_LundenDishwasher`
  (a running or paused programme stopped, nothing washed: `dishProg.cancel()`, #2892). The larger code
  also: `BP_LundenLaundry` (the machines idle, every garment clean, dry and folded) and `BPC_LundenBedCare` (every bed
  made but the one lain in). A shared Blueprint interface was the plan, but the editor's Python cannot make a Blueprint
  implement one and the project has no C++ module, so the casts sit in that one list. *Not ported (deviations):* the
  cups (no dirt in Unreal), washed things sent home (needs the hand to move things), and the web's spills,
  broken glass and toilet paper have no Unreal counterpart. `test_cleanup` makes mess in every system in PIE on
  `L_Lunden` and runs both codes through `RunLine`.
- **The player menu** (`shared_social.py` on `BPC_LundenSharedRoom`, `WBP_LundenPlayerChoices`). While the view rests on
  another player's `Pick` box within `HOLD.reach` (`RefreshPlayerMenu`, every 0.1 s), the web's list shows under the
  crosshair: "1  Prata med Klara  ◀ E", "2  Krama Klara – gå närmare", and the hint. Pages as the web: main (prata med,
  krama), talk (hälsa på, konversera, svara while their line may be answered, tillbaka), conversation (flörta,
  kallprata, skämta, säg hejdå, tillbaka), each blocked row with the web's reason. E (and a click, `TryUse` →
  `peer_hand.py`) runs the marked row; while the menu shows, `BPC_LundenHand`'s tick lets the room take 1–5, the wheel
  (the pad's D-pad down) and Backspace (`ReadMenuKeys`) before its inventory keys. The Sarah/Olof kiss row is not offered.
- **Conversations** (`src/conversation.js`). `SendConversation` writes `shared\tcv\t<id>\t<kind>` or
  `…\treply\t<ref>`; the launcher numbers them (`q`) and sends `{ t: 'cv', v: 1, to, q, k[, r] }`, and passes the room's
  lines as `cv from to id kind ttl ref` and its `why: 'context'` as `cvx ref`; the welcome's `conversation.v` becomes the
  row `conv v` (an old room: "samtal kräver uppdaterad server"). One line waits for the room's receipt at a time
  (`pendingMs`, then "Samtalet kunde inte bekräftas – försök igen"), one every `everyMs`, within `CONVERSATION.range` of
  the other. Every line the room passes goes to the chat ("Name: line") and the speaker's mouth; a line to us may be
  answered for its `ttl`. Only fixed line ids travel.
- **The hug** (`src/hug.js`, `src/ghosts.js` greet 'hug' / startHug / poseHug). `SendHug` asks the room
  (`shared\tg\t<id>\t14`, the launcher adds the replay counter `q`) within `HUG.range`, at the greeting's pause; nothing
  happens until the room's receipt (the launcher's row `hug from to id`, once per id, both within `HUG.serverRange`).
  Then the hugger says `HUG.line` and both figures embrace (`HugPeer` → `BP_LundenPeer.StartHug` →
  `BPC_LundenLook.StartHug`/`StepHug`): for `HUG.duration` s at the web's envelope both hands reach `HUG.hands` (in the
  figure's frame from its feet, as the web holds them; the web rig's component space is +X left, +Y forward, +Z up)
  (`ABP_LundenLook` has a two-bone IK on each hand now), the elbows go towards `HUG.pole`, the head bows `HUG.head`
  (`GestureHeadPitch`), the face shows the hug cue, and a remote figure turns to the partner and steps
  (distance − `HUG.gap`) / 2 in (the avatar actor relative to the peer, put back afterwards), as the web moves only the
  drawn body.

- **Greeting.** E (`BPC_LundenHand.TryUse`, `peer_hand.py`) aimed at another player's figure greets them: `BP_LundenPeer`
  has a `Pick` box (torso and head, query only, blocks only Visibility; it starts 50 cm up so the figures' foot IK traces
  never land on it). `BPC_LundenSharedRoom.SendGreet` (`shared_greet.py`) keeps the web's pause (`greetEvery` s), picks
  a random phrase and writes `shared\tg\t<id>\t<phrase>`; our own line ("Hej Avatarprov!") goes into the chat, as the web
  shows it in our speech bubble. "Hälsa på" is the talk page's first row in the player menu (below).
- **Launcher.** `SharedRoom.cs` sends `{ t: 'g', to, k }` (`HUG.phrase` 14 with its counter `q`; `KISS.phrase` 15 is
  refused) and passes another player's plain greeting on as the row `g`, sender, to, phrase, and an accepted hug's
  receipt as `hug`; a kiss's receipt stays out.
- **Being greeted.** `ReadRoomEvent` row `g` → `ReadGreet`: the sender's figure waves (`BPC_LundenNetworkPeers.WavePeer`
  → `BP_LundenPeer.StartWave` → `BPC_LundenLook.StartWave`), says the line (`TalkPeer`, the mouth) and the chat shows
  "Name: Hej <our name>!" (`GreetLine`, `{n}` = the greeted player, us when it is not another figure).
- **The wave.** `BPC_LundenLook.StepGesture` (`avatar_social.py`, run by `StepLife`) counts `WaveT` down from
  `GHOSTS.wave` and puts `armTarget.up(-1, (wave - waveT) × rate)` in the figure's component space relative to its own
  right shoulder joint (`HandRTarget`, the elbow towards `HandRPole`); `ABP_LundenLook` reaches it with a two-bone IK on
  `handR` (`elbowR`, `shoulderR`), the web's own arm IK, at `HandRAlpha` (the wave's `WaveAlpha`, or the hug's envelope). The web snaps the arm up and down; Unreal eases
  the IK over 0.15 s (*guess*, a more natural start and end). The face smiles while it waves (`CueWave`, #2671).
- **Verification.** `dotnet test unreal/Launcher.Tests --filter Greeting` (the packet rules, and both directions over a
  local Worker room: the launcher greets a web player, a web player greets the launcher's game), and
  `test_social_greet.py` (`run-tests.ps1 -WithRhi`): three players through `ApplyPeers` with the player's look code,
  standing, seated (pose 1) and lying (pose 2); an incoming greeting waves only the greeter (hand within 3 cm of the
  target, above the head), smiles, talks and shows its line; E on the standing figure writes the greeting packet and our
  line. `dotnet test unreal/Launcher.Tests --filter "Greeting|Conversation"` also checks the hug and conversation rows and
  sends a hug and a conversation line with its reply both ways through a local Worker room. `test_player_menu.py`
  (`-WithRhi`, at the start spot outdoors) walks the menu with the keyboard's own presses: main page, talk, konversera,
  skämta (the `cv` packet, "vänta på bekräftelse", the receipt's chat line), their line to us (chat, mouth, "svara",
  the reply packet), Backspace, krama (the hug packet), the room's receipt (both hands within 3 cm of `HUG.hands`, the
  step in within 3 cm, the line once for a duplicate receipt, back on its feet after `HUG.duration`) and a hug between
  two other players (face to face, `HUG.gap` apart). Results: [docs/verification/2672/](../verification/2672/README.md).
- **Two real game clients (#2998).** `PlayerBridgeTests.TwoGameClientsGreetTalkAndHugThroughTheLocalWorker` (opt-in:
  `LUNDEN_TEST_UE_EDITOR` + `LUNDEN_TEST_SOCIAL_LIVE=1`, Windows `dotnet`; two editors at once, so two editor slots) starts
  a loopback `cloudflare/dev.mjs`, two launcher `PlayerBridge`s and two editors (`LiveNetworkEditor`, each with its own
  `-UserDir` and save slot) that run `tests/test_social_live.py` in PIE on `L_Lunden` as Anna (role `a`, at the start
  spot) and Bertil (role `b`, 1.1 m ahead, facing her). Nothing is injected: figures, lines and receipts come through the
  network component, the launcher and the Worker; the scripts only pace each other with marker files. Anna greets with E
  and "hälsa på" (Bertil sees her figure wave and talk and her line), jokes (the room's receipt in both chats, her mouth
  for Bertil), Bertil answers with "svara" on his own menu (both chats, his mouth for Anna), and Anna's hug makes the
  other's figure embrace on both sides with the hug line once. `LUNDEN_TEST_SOCIAL_LIVE_OUT=<empty folder>` keeps both
  sides' `result.json` and pictures. Results: [docs/verification/2998/](../verification/2998/README.md).
- **The last web rules (#2997).** The conversation's rows say "gå närmare utan vapen" while the other player holds a
  weapon (`ConvReason`: `BPC_LundenNetworkPeers.PeerArmed`, the web's `p.armed`). With a Nerf blaster in our own hand
  (`OwnArmed`) the menu's rows do nothing but "tillbaka": no greeting, no page change, and `SendConversation` refuses
  (`src/main.js` greetPlayer's `weaponKey()` guard and the conversation's `allowed`); the hug and kiss rows already
  carried their reason (#2995). The first greeting of each player in a session counts `greets` once (`SendGreet` →
  `CountGreet`, `BPC_LundenStats.Bump`; `GreetedNames`, the web's `greetedPlayers` and `bump('greets', 1,
  'player:<name>')`). *Deviations:* the Windows game has no score yet, so `SCORE.first.greets` is kept as the count only,
  without the web's first-time badge; the touch buttons' short labels (`shortButtonLabel`) do not apply, as the Windows
  game has no touch buttons (G08). `test_player_menu_rules.py` (`-WithRhi`) checks all three in PIE.
  The BIO reactions came with #2996, the kiss, our own part of a hug and the early let-go with #2995 (below).

## Avatars: the kiss, our own body in an embrace, letting go (#2995)

- **The kiss** (`src/kiss.js`, `src/ghosts.js` choices / greet 'kiss' / startKiss / updateKisses). A complementary
  Sarah/Olof pair (`KissRole`/`KissPair` on `BPC_LundenSharedRoom`: the name holds exactly one of "sarah" and "olof", any
  case; *approximation:* without the web's NFKC normalisation) gets "pussa <namn>" after "krama" on the menu's main page,
  "gå närmare" beyond `KISS.range` or while either holds a weapon. `SendKiss` writes `shared\tg\t<id>\t15`; the
  launcher numbers it like the hug (`q`) and passes the room's accepted kiss as `kiss from to id`. `ReadKiss` checks the
  receipt once (the hugs' `HugSeen`), the pair and `KISS.serverRange`, and both figures run `BPC_LundenLook.StartKiss`
  (`avatar_social.py`): the hug's embrace at `kissAmount` (`KISS.duration`, `contact`, `release`) without the arms
  (`HugArms` 0), the kiss cue on the face, the torso `KISS.lean` × reach forward (`GestureLeanDeg`, added to
  `ABP_LundenLook`'s `TorsoRot` by `PushLifeMaterial`), the head `KISS.head` × reach up, and a remote figure turned to
  the partner with its body `KISS.forward` × reach nearer (reach = (distance − `faceGap`) / (range − `faceGap`)). Nothing
  is said. `UpdateEmbraces` plays `SW_LundenKiss` (`kiss_effects.py`: `sfx.kiss` baked, hum then smack and pop, with
  `ATT_LundenKiss`'s inverse 1.2 m distance) `KISS.hum` s before contact at the pair's mouths (the feet's midpoint by
  `VLerp`, the shorter figure's `BP_LundenAvatar.HeightScale` × `mouthHeight` up: `EmbraceTall`, ours from
  `BP_LundenMirror.Avatar`, a peer's from its figure) and at contact spawns `BP_LundenKissHearts` there (Spawn Actor From
  Class) and bursts it (the ponies' heart, `KISS.hearts` at `KISS.scale`), both only within `KISS.soundRange` of the
  eye; the kisser counts `love` once (`BPC_LundenStats.Bump`, the web's `awardLove`). (The midpoint was first
  `Add_VectorVector` fed into `Multiply_VectorFloat`, which read 0 as in #2659: the point sat at the world origin, the
  eye was never near and no hearts came.)
  *Not ported (deviations, #3207):* the pouting mouth (`uKiss`'s muzzle: Unreal's face has no such shape yet) and
  the taller partner's hips sinking (`kissLift`); also the love receipts kept across sessions (one per receipt within
  the session).
- **Our own body.** When we are one of the pair, `BP_LundenMirror.StartOwnEmbrace` (`build_avatar_looks.py`) starts the
  hug or kiss on the mirror image's and the first-person body's looks without moving their actors; the mirror's
  `Update` places both through `BPC_LundenLook.EmbraceOffset(Feet, Yaw)`, so they turn to the partner and step in from
  where they stand, as the web poses `selfGhost`. The camera stays where the player looks (the web's does too).
- **Letting go early** (`updateHugs` / `updateKisses`). Every accepted hug or kiss is kept as a row (`EmbFrom`, `EmbTo`,
  `EmbStart`, `EmbKiss`, `EmbStage`, `EmbId`); `UpdateEmbraces` (every 0.1 s, from `RefreshPlayerMenu`) ends one when a
  partner is gone, stands past the `serverRange` or holds a weapon (`BPC_LundenNetworkPeers.PeerArmed`: the peer's
  `Holding` 'nerf'; ours: `BPC_LundenNetwork.HeldState`): `EndEmbrace` calls `StopEmbrace` on both figures (and
  `StopOwnEmbrace`), and the next `StepHug` puts them back on their feet. The menu's hug row also needs nobody armed.
- **Verification.** `dotnet test unreal/Launcher.Tests --filter "Greeting|Kiss"` (the packet rules and a kiss both ways
  between the launcher's Olof and a web Sarah through a local Worker room) and `test_player_kiss.py`
  (`run-tests.ps1 -WithRhi`): the menu row for the pair only, the kiss packet, the receipt's pose on both sides (lean,
  head, step, no arms), sound stage, the hearts at the shorter figure's mouth height and one `love`, our mirror image and first-person body kissing and hugging
  (stepped in within 6 cm), a non-pair receipt ignored, a hug ended by walking off and by a drawn blaster, and a kiss
  between two other players. Results: [docs/verification/2995/](../verification/2995/README.md).

## Avatars: the BIO reactions (#2996)

- **The keys** (`src/main.js` doReact / bioHere, `REACT.kinds`). In the clubhouse's BIO (`BPC_LundenSharedRoom.InBio`: the
  pawn inside `BP_LundenCinema`'s `RoomCentre` / `RoomExtent`) Y cries, U laughs and I screams (`ReadReactKeys`, every
  frame from `ReadMenuKeys`, so also while the player menu shows). On entering the BIO the HUD's notice line says which key
  does what (the web's reaction buttons; `ReactHint`). `SendReact` keeps `REACT.every` s between reactions, writes
  `shared\trx\t<k>` (the launcher sends `{ t: 'rx', k }`; the room passes it on only from the BIO and within
  `PLAYERS.soundRange`), shows our line in the chat and plays the reaction on our mirror image and first-person body
  (`BP_LundenMirror.StartOwnReact`). Another player's reaction arrives as the launcher row `rx <id> <k>`: `ReadReact`
  shows the line in the chat, moves the figure's mouth (`TalkPeer`) and runs `BPC_LundenNetworkPeers.ReactPeer`
  (`BP_LundenPeer.StartReact`).
- **The pose** (`src/reactpose.js` reactionPose, `avatar_social.py` `StartReact` / `StepReact` / `ReactMouthStep` on
  `BPC_LundenLook`): `REACT.duration` s blended in and out over `REACT.ease`; the face's cue (`CueCry` / `CueLaugh` /
  `CueScream` at the blend), the torso's lean and the head (`GestureLeanDeg` / `GestureHeadPitch`, with each kind's
  wobble at its `hz`), both hands to the web's targets around the hips (the cry's at the face, the laugh's at the belly,
  the scream's up beside the head) with their elbows' poles, and the open mouth over the talking one. A hug or kiss
  holds it off, as the web's `react` is null while either runs. Values: `avatar-social.json` `react`
  (`avatar-social.mjs`, with reference poses).
  *Approximations:* the hips are found from the right shoulder joint (the web's standing shoulder offset) so the hands
  follow the leaning torso; the hips' shake (`dy`) and the small per-phase wobble of the cry's and the scream's hands
  are left out. *Not ported (#3210):* the web's third-person reaction camera (`startReactionCam`, #1869), the lines'
  voice, the touch/gamepad buttons and the hips' shake.
- **Verification.** `dotnet test unreal/Launcher.Tests --filter Reaction` (the packet bounds, and a reaction both ways
  between the launcher and a web player through a local Worker room) and `test_player_react.py` (`run-tests.ps1
  -WithRhi`). Results: [docs/verification/2996/](../verification/2996/README.md).

## Courtyard boule: the lectern's buttons (#2680)

The web's lectern (`src/boule.js`) has two buttons under its scoreboard: "Ny omgång" (`newMene`, `BouleRules.restartMene`)
and "Nytt parti" (`newGame`, `reset`). `boule-contract.mjs` exports them as `lectern`: the labels (read from `drawBoard`),
the board's size, the buttons' strip (`desk.buttonY`, `buttonH`), the reach (`HOLD.reach`) and four cases played on the
real web rules (a new round with balls out, after a scored round and after a won game; a new game with balls out).

- **Board.** `courtyard_boule.py` (`build_site.py`, SiteWorld) puts two thin buttons (`M_BouleButton`, the canvas's
  #3d5a45) with white labels in the board's bottom strip, "Ny omgång" on the reader's left; the board's rows sit above
  the strip. `BP_LundenBoule` keeps the board's centre, normal, up and right (`DeskCentre` …).
- **The web's board (#3001).** `courtyard_boule.py` builds `drawBoard`'s canvas (512 × 330, `BOARD` keeps its rows as
  fractions of the height) on the board's face: a gold frame (`M_BouleFrame`), the headline "Boule · Omgång N · till 13",
  a column per team with its highlight while that team throws (`M_BouleTurn`, the canvas's gold at 0.18 over the green),
  its name in the team colour ("vinner!" on the winner), its points and a dot per ball (filled while still to throw, a
  ring once thrown or the round is scored: a board-green `boule:dot-hole` disc over the team disc), the turn line and the
  message line. `UpdateBoard` writes the seven `BoardTexts` and the highlights' and holes' visibility. The message
  line rebuilds `BouleRules.message` from the state (the jack, an invalid jack, the first boule, who lies nearest, the
  scored or tied round, the won game); `MessagePrefix` adds "Nytt parti: " (`BeginEnd` with a new game) or
  "Omgång N: " (`RestartRound`). Deviation: the turn line names the use key ("Tur: Lag 1 – E kasta lillen", #2818) and
  a scored round says "Tryck E på banan för nästa omgång". The board's materials are lit paint (#2952: a real board in
  the courtyard's light), not the web's unlit canvas, so the colours follow the shade and the sun. Text colours go in
  by name (`unreal.Color`'s positional order is b, g, r).
- **Use.** E (and the pad's X) first tries `UseDesk`: the view ray meets the board's plane within reach on a button
  (the web's pick boxes: half the board less 2 cm, the strip's height) and `CanPlay` allows it; otherwise E goes on to
  the throwing circle (`UseCourt`) as before.
- **Rules.** `RestartRound` (not in a won game): stops any flight or rolling (`StopPlay`), clears the court and starts the
  round again with the same jack team; the score stays, and the round number only moves on when the round was already
  scored. `NewGame` stops play and resets to 0-0, round 1. The board redraws at once.
- **Verification.** `tests/test_boule_lectern.py` (`run-tests.ps1 -WithRhi`, the keyboard's own E): a whole end from the
  circle (3-0, collected), a "Ny omgång" while a boule is still in the air (nothing busy, every ball hidden, 3-0 and round
  2 kept, Lag 1 throws the jack again), "Ny omgång" and "Nytt parti" with balls at rest, a won game that only takes a new
  game, E on the board off the buttons, and E from the circle afterwards. `capture-boule-lectern.cjs` takes the web's
  three board views. Results: [docs/verification/2680/](../verification/2680/README.md).

## Campus football: two balls, the air and headers (#2683)

#2351's local ground football (`build_football.py`, `BPC_LundenFootball` on the player) now plays the web's whole local
game (`src/footballphysics.js advanceFootball`, `footballCommand`):

- **Contract.** `football-contract.mjs` writes `football-contract.json` from the real web code: the constants in the
  pitch's own frame (cm: `u` along `pitch.side`, `v` along `pitch.forward`, `h` up), the two home spots, four kicks
  (power and loft) and ten fixtures played by `advanceFootball` at checkpoints. The fixtures cover a ground roll, two
  ball collisions, a lofted shot under the bar (a goal), a shot over the bar (no goal, out, home), the crossbar, a post,
  a header, a ball over the head, and a bounce. `--check` fails when the web code or the contract changes.
- **Port.** `football_roll.py` keeps the web's state per ball (`Spots`, `Velocities`, `Heights`, `Climbs`, `ResetAts`,
  `HeaderAts`) and one 10 ms tick per step:
  - `StepBall` handles gravity, landing and bounce, air drag or ground friction, the local player's header, the posts
    and the crossbar, the goal (only under the bar), the run-off and the stop;
  - `Collide` resolves the two balls (a dribbled ball does not give way);
  - `DribbleTo` keeps the dribbled ball at the feet.

  `PlayFrame` runs the ticks from the game clock and draws both balls on the traced ground plus their height. E takes
  the aimed ball, if it is low and not on its way home. A click kicks or passes with the view's upward share as loft,
  as `footballCommand` does. The local player heads a ball when on the ground and on the pitch. The second ball is
  tagged `football:campus-ball-2`. `Dribbling`, `Velocity` and `ResetAt` stay as views of the ball being played, for
  the HUD and #2351's tests. Shared matches with the web are #2684.
- **Verification.** `tests/test_football_air.py` (`-WithRhi`):
  - every contract fixture runs on the component's own ticks (`Manual`, `RunTicks`), with no measurable difference
    from the web;
  - live, with E and the mouse: a ball shot into the other ball, a lofted shot under the bar (goal) and one over it (no
    goal, out, home), and a header along the view.

  `capture-football-air.cjs` takes the web's views of the same states. `test_gamepad_features.py` (pad E, kick, pass,
  reset) still passes. `test_football.py` (#2351, run with a `FootballStage/measurements.json` and an empty
  `SaveGames`) fails before the ball part with main's own assets too (the hand holds an item). Results:
  [docs/verification/2683/](../verification/2683/README.md).

## Campus football shared with the room (#2684)

The web shares its campus match through the room (`cloudflare/football.js` RoomFootball, `src/footballwire.js`,
`src/football.js`). The room moves the balls, counts the goals and keeps the score. A client sends only `take`, `drop`,
`kick` and `q` for a ball, each with a rising `n`, and predicts from the last snapshot (`{ t: 'ft', p: 1, s }`, also the
welcome's `football`). The room moves only when a message arrives, so a client asks with `q` once its own prediction has
seen a goal, an out or a stop. The game joins the same protocol:

- **Launcher.** `unreal/Launcher/SharedFootball.cs`, hooked into `SharedRoom` by one-liners, does three things:
  - turns `shared ft k b [dx dz w loft]` from the game into the room's commands;
  - follows the players' presence;
  - keeps one Shared row: `football key ageMs score0 score1` + 2 × `u v du dv h climb owner resetIn`, in cm in the
    pitch's frame. `key` is epoch:v:at. `owner` is 0 free, 1 ours or 2 another player's; for 2 the row carries that
    player's feet now, as `footballFeet` would.
- **Game.** `football_shared.py`, installed into `BPC_LundenFootball`, reads the row every frame from
  `BPC_LundenSharedRoom`.
  - A new key loads the room's state, takes its score, gives back the balls the room says we hold, and plays the
    state's age forward on the fixed ticks.
  - A ball another player holds follows their feet and cannot be taken.
  - E, the kick (with its loft) and the pass are told to the room as well as predicted.
  - A goal is never counted locally in a room (`Crossing`); the board says "Delat spel". After a predicted goal, out,
    stop or return home, the game asks the room (`Ask`, `shared ft q`).
  - Out of a room the pitch plays locally again.
- **Verification.**
  - `Launcher.Tests/SharedFootballTests.cs`:
    - commands;
    - rows against `wire/football-shared.json`, made by the real `RoomFootball` (`football-shared-fixture.mjs --check`);
    - a live match against a local Worker with a web player on the web's own wire code
      (`tests/football-web-client.mjs`): both platforms hold a ball, the web ball at the web player's feet in the
      game's row, a game goal and a web goal each counted once (0-0, 1-0, 1-1, also on the web), a repeated kick
      refused, a late joiner's welcome with the same match, and a reconnect after the goals with the same score.
  - `tests/test_football_shared.py` (`-WithRhi`) feeds the rows through the bridge's `peers.csv`:
    - the welcome match, a ball at another player's feet, that player's kick flying on the game's own physics with no
      local goal, the question to the room;
    - the room's goal once, also through a repeat, a later state and a reconnect;
    - E and click sent to the room, and offline play.
  - Results: [docs/verification/2684/](../verification/2684/README.md).

## Courtyard boule shared with the room (#2681)

The web shares its court through the room (`cloudflare/roomboule.js`, `src/boulesync.js`, `src/bouleclient.js`): the room
plays every command with its own seed, stores the result before it answers and sends everybody `{ t: 'bl', v, e: { q,
rules, objects }, seats, action? }` (also in the welcome as `boule`); a client never plays a shared throw on its own.
The game joins the same protocol without a second rule set.

- **Launcher.** `unreal/Launcher/SharedBoule.cs` (hooked into `SharedRoom` by three lines) turns `shared bl k q [x y]`
  from the game into the room's `{ t: 'bl', k, q, aim? }` (the aim from Unreal cm to web metres) and keeps two rows in the
  Shared table: `boule q phase turn jackTeam round left0 left1 score0 score1 invalidJack roundPoints` + 7 × `active x y`
  (Unreal cm), and, while a throw is still running, `boulea q index from to velocity flight arc elapsedMs ms`: the
  throw's flight computed from the room's seed exactly as `playBoule` does. A refusal becomes the event `blw why`.
  A welcome replaces both rows, so a reconnect or a late join gets the room's current round.
- **Game.** `boule_shared.py` (installed into `BP_LundenBoule` by `courtyard_boule.py`) reads the rows every tick from
  `BPC_LundenSharedRoom`'s last packet. In a room, E in the circle sends a throw (or `c` for a scored round), the
  lectern's buttons send `m` / `r`, one command at a time until the room answers (`BOULE.sync.pendingMs`). A revision
  that directly follows the court's flies and rolls on the court's own physics from the room's landing point and speed,
  then snaps to the room's end state; any other revision (late join, reconnect, missed revision) is applied at once.
  Refusals show the web's reason in the chat line. Out of a room the court plays locally again.
- **Verification.** `Launcher.Tests/SharedBouleTests.cs`: commands, the flight against the web's own replay
  (`tests/boule-landing.mjs`), the rows against `wire/boule-shared.json` (`boule-shared-fixture.mjs --check`), and a live
  game against a local Worker with a web player run by the web's own `BouleClient` (`tests/boule-web-client.mjs`): a whole
  round thrown in turn from both sides with the same turn, balls left, score and round on both, a late spectator's
  welcome, a mid-round reconnect with an identical court, a stale repeat refused, every revision once. `tests/
  test_boule_shared.py` (`-WithRhi`) feeds the fixture through the bridge's `peers.csv`: welcome court, E sends, a peer's
  throw flies and ends on the room's state, refusal notice, missed revisions, lectern, offline play.
  Results: [docs/verification/2681/](../verification/2681/README.md).


## Home TVs shared with the room (#2688)

The web shares each home TV through the room (#2257: `cloudflare/cinema.js` RoomCinema for every `TV_MEDIA` screen,
`src/tvmedia.js`, `src/cinemaplayer.js`). The room sends a screen's state `{ q, owner, name, video, playing, position, at,
tv: { on, ch } }` to the players its own presence check counts in front of that TV (`tvViewer`), at once when a player
arrives, so a late join or a reconnect gets the TV as it stands. Only the controller changes it; the remote and E share an
ordinary switch as a short claim, `tv`, release (`CinemaPlayer.shareTv`). The room silently drops what exceeds
`PLAYERS.perSecond`, so both the web (`CinemaPlayer.retryRelease`) and the launcher (`SharedRoom.Released`, also for the
BIO and the computers) send a `release` again after one second while the room still says they control the screen (#3022).
The game joins the same packets:

- **Launcher.** `unreal/Launcher/SharedHomeTv.cs` (hooked into `SharedRoom` by one-liners; it takes only the
  messages that name a home screen, so the BIO's screen-less cinema messages stay with the BIO, #2678) turns `shared tv screen k q [on ch | v | p]` into the
  room's `{ t: 'cinema', screen, k, q, … }` and keeps one Shared row per screen it has heard about:
  `hometv screen q owner on ch video playing position name` (owner 0 / 1 us / 2 another player, on -1 before any ordinary
  picture, the position moved on to now). A refusal is the event `tvno screen why`.
- **Game.** `tv_shared.py`, installed into `BP_LundenLoungeTV` by `build_lounge_tv.py`, reads the set's row every tick.
  A new revision sets the room's on/off and programme (`TVMedia` onState); E, the wheel and the remote ask the room
  (claim, then `tv` and release once in control; another player's control is refused with the web's notice). An approved
  film covers the screen with its picture from the launcher's `CinemaBridge` check (#2677) and an on-screen caption with
  the room's time position, playing or paused, and who controls; a film that cannot be shown leaves the screen dark with
  the web's YouTube error. Out of a room the sets stay local. The film itself is not played (the same decision as the
  BIO, [Film playback](#film-playback-the-picture-stays-3020)).
- **Film chooser (#3016).** `tv_chooser.py` (installed with `tv_shared.py`): on a set the room shares, the held remote's
  click opens the BIO's film dialog (`WBP_LundenCinema`) titled with the web's screen name ("TV · Vardagsrummet",
  "TV · Sovrum 1", "TV · Sovrum 3"), as `Remote.press` -> `TVMedia.show`; so does its power button while the room shows a
  film (`TVMedia.power`). Opening claims the TV and keeps control while the dialog is open; the search and suggestions go
  to the launcher's CinemaBridge (`search`), a picked film is `select`ed in control (picked before control came, it waits
  for it, `pendingChoice`), Spela / Pausa / 10 s / Stäng av send `play`, `pause p`, `seek p` and `stop`, and closing lets
  control go once (`LetGo`, also after a shared on/off). The room's film then shows on every viewer's set. *Deviations:*
  E stays the ordinary on/off in Unreal (the web's E opens the chooser in the room), and the dialog has no "Vanliga
  TV-kanaler" button (E, the wheel and the power button do that).
- **Verification.** `Launcher.Tests/SharedHomeTvTests.cs`: commands, the rows against `wire/hometv-shared.json` (played by
  the real RoomCinema, `tests/hometv-wire.mjs`), and a live run against a local Worker with web players on the web's own
  `CinemaPlayer` (`tests/tv-web-client.mjs`; three.js comes from `node_modules`, installed by the launcher workflow): the
  web's switch, the game's programme once (claim, tv, release, no duplicate), the game's switch-off, control held by the
  web (the game refused, then the web refused while the game controls), an approved film followed playing and paused,
  a late joiner, a second TV in Sovrum 1, a reconnect and (#3016) the game's chooser packets in Sovrum 1 (claim,
  `select`, release) reaching the web player there as a playing film. `tests/test_home_tv_chooser.py` (#3016,
  `-WithRhi`) shares Sovrum 1 and Sovrum 3 through `peers.csv` (the room's picture on that set only, the wheel's claim,
  `tv` and release, E refused under another player's control) and drives the chooser in Sovrum 1 with the real remote. `tests/test_home_tv_shared.py` (`-WithRhi`) feeds the fixture
  through the bridge's `peers.csv`. Results: [docs/verification/2688/](../verification/2688/README.md).
## Computers shared with the room (#2691)

The web shares each computer through the room (#1577: `cloudflare/cinema.js` RoomCinema for every `COMPUTER_MEDIA`
station, `src/computerhub.js` ComputerHub, `src/cinemaplayer.js`): `{ q, owner, name, power, app, … }` goes to the players
the room counts in that computer's room (`computerViewer`), at once on arriving or after a reconnect. Anybody in reach
switches it on or off while nobody else controls it; only the controller chooses the app (`menu`, `youtube`, `snake`,
`blocks`, `meteors`, `nes`). A single-player game's picture reaches the onlookers as the controller's compact snapshots
(#2241: `src/screenshare.js` codecs, `src/screenwire.js`; relayed only from the owner of a powered computer for its app).
The game joins the same packets. In Unreal the clubhouse's four computers are playable Klossar stations (#2353 Lime;
#2693 Turkos, Rosa and Guld):

- **Launcher.** `unreal/Launcher/SharedComputers.cs` (one-liners in `SharedRoom`, beside the home TVs and the BIO) turns
  `shared pc screen k q [on | app]` into the room's `{ t: 'cinema', screen, k, q, … }` and keeps one Shared row per
  computer it has heard about, `pc screen q owner power app name` (owner 0 / 1 us / 2 another player); a refusal is the
  event `pcno screen why`. The game's Klossar picture `shared scr screen blocks cells piece turn x y next score lines level
  mode` becomes the web's `encodeBlocks` text, sent at most `SCREEN_SHARE.hz` a second (the same picture every `keyMs`),
  numbered like `ComputerHub.frameSeq`, only while the game controls a powered computer running Klossar, somebody else
  stands in its room (`watchers`) and the round's socket slot has no presence message (`PLAYERS.perSecond`). The owner's
  relayed picture comes back decoded as strictly as `decodeBlocks` (`ScreenFeed`: rising numbers, fresh for `staleMs`)
  as `pcscr screen n cells piece turn x y next score lines level mode`.
- **Stations (#2693).** `export-clubhouse-blocks.js` exports `interaction.clubhouseBlocks.stations` (every clubhouse
  `COMPUTER_MEDIA` station: id, name, accent and its screen, Lime first); `build_clubhouse_blocks.py` puts one
  `BP_LundenLime` per station with its own screen plane, button and pick (`Station`, `Portal`, `Label`, `Accent`; the
  other three stand 1 cm in front of the clubhouse export's off-glass on its desks). Lime keeps its `clubhouse-blocks:*`
  tags; the others are `clubhouse-blocks:<id>:*`, and every part carries `computer:<id>`. The screens use
  `M_LundenClubScreen` (the canvas times `Glow` 1.7, *guess*) and larger, lighter words so the first picture reads from a
  standing position; the station's colour draws its bar, frame and title. The "Nästa" preview uses a whole-number cell
  (#3025: the promotable multiply typed itself from the int column pin and a fractional cell drew all four cells at 0).
- **Game.** `lime_shared.py`, installed into `BP_LundenLime` by `build_clubhouse_blocks.py`, reads its station's rows every
  tick. Switched off in the room the monitor is dark; E switches it on (`requestPower`, one request per room state), takes
  control when it is free and opens Klossar there, and leaves and lets go again (`CinemaPlayer.close`); another player's
  control is refused with the web's words. In control 1 / 2 ask for the start page or Klossar and 0 switches off; the
  room's answer changes the monitor (another app ends a running round). Another player's Klossar is drawn from their
  picture with Lime's own drawing; other apps show their card and who uses the computer. Without the room Lime is the
  local Klossar computer it was.
- **No renderer (#2724).** Under `-nullrhi` the monitor's render target has no resource and
  `BeginDrawCanvasToRenderTarget` gives no canvas: `DrawMonitor` then only closes the draw, and `MDraw` and `DrawRounds`
  stop at an invalid canvas, so headless tests on `L_Lunden` log no `BP_LundenLime` errors. The other two canvas draws
  have the same guard: `BPC_LundenDrawings`' desk canvases (`drawing_hand.py` `canvas_on`) and the lift indicator's
  `Show` (`lift_control.py`).
- **Home computers (#3024).** `build_home_computers.py` (`home_computers.py`) gives Speldatorn (`pc-home`, the gaming
  desk's curved monitor) and Laptopen (`laptop-home`, Tilly's laptop on the vanity) the same `BP_LundenLime` on the L1007
  Interaction level: power, control, app choice and the controller's Klossar/Meteoriter picture through the room, a local
  Klossar computer without it. The picture plane stands on the imported set's screen glass (found by its exported
  material, as the TVs' screens are), facing the room: in front of the curve's edges on the gaming monitor (the web's
  `COMPUTER_MEDIA.desk.homePlaneOffset`), leaning back 20 degrees with the laptop's open lid (`LAPTOP.open`). The sizes are
  read from `src/furniture.js` / `src/config.js`. The canvas keeps the clubhouse's 512 x 299 aspect, so on the 0.8 x 0.34 m
  ultrawide it is 0.58 m wide in the middle (the rest of the curve stays dark glass; the web stretches its canvas over the
  whole curve). Every part (surface, button and pick, receiver; tags `computer:<id>`, `home-computers:3024`) is attached to
  the furniture's root, so a rearranged desk or laptop takes its computer along; the button's Open/Closed pose is its pose
  relative to that root (the interactable sets it as a relative pose). The launcher already knew all seven
  stations (`SharedComputers.Stations`).
- **Not ported.** `pc-olof` (its monitor is inside the Berdi secretary's writing flap, which does not open in Unreal),
  YouTube on a computer, Ormstriden with its server-written list, and NES (#3221).
- **Verification.** `Launcher.Tests/SharedComputersTests.cs`: commands and the picture's encoding, the rows against
  `wire/computers-shared.json` (the real RoomCinema and its relay of a real `BlocksGame`, `tests/pc-wire.mjs`), and a live
  run against a local Worker with a web player on the web's own `CinemaPlayer` and `screenshare.js`
  (`tests/pc-web-client.mjs`): the game's power once, the web's control and Klossar picture on the game's rows (the very
  frame), the game refused (claim, power, app), the game's control and picture on the web (no duplicate), the web refused,
  Turkos held by the web while the game keeps Lime, the game's app choice, and a reconnect while the web switches off.
  `tests/test_computers_shared.py` (`-WithRhi`) feeds the fixture through the bridge's `peers.csv` and reads the game's
  packets back. Results: [docs/verification/2691/](../verification/2691/README.md). `tests/test_club_stations.py`
  (`-WithRhi`, #2693): every station's screen against the web's monitor, its first picture from a standing position, E
  opening that station alone, the "Nästa" preview read back from the canvas, and power, access and app choice through
  the room naming that station only. Results: [docs/verification/2693/](../verification/2693/README.md).
  `Launcher.Tests/SharedHomeComputersTests.cs` (#3024): live against a local Worker with a web player on the web's own
  code, for Speldatorn and then Laptopen (both players in that room): the game's power, the web's control and Klossar
  picture on the game's rows, the game's control and picture on the web, release and power off. `tests/test_home_computers.py`
  (`-WithRhi`): each station's plane, aspect, facing and lean; E opens it alone, Space plays, E leaves; power, claim, app
  and release through the room naming that station only; another player's Klossar drawn on it; moving the furniture moves
  the station. Results: [docs/verification/3024/](../verification/3024/README.md).

## Rental e-scooters (#2703)

The web places its Ryde-style rental e-scooters on the pavements round the block (`src/scooters.js` buildScooters,
`src/scootermotion.js` scooterSpots: SCOOTER.count within SCOOTER.area, `spacing` apart, off roads and parked
vehicles) and rides them through the bicycle's Player path with their own speed profile (SCOOTER.untuned: 20 km/h,
the motor's acceleration, brake and drag in `bikemotion.js` bicycleSpeed). In Unreal:

- **Export.** `export-scooters.js` writes the model zone `scooter-model` (one node, `scooterGeometry` with its vertex
  colours) and `interaction.scooters`: every scooter's home, yaw and pick by the web's own placement, the rider's view
  and the profile with the bicycle's hull, in centimetres.
- **Contract.** `scooter-contract.mjs` (`--check`) hashes `buildScooters`, `scooterGeometry`, `scooterSpots`,
  `scooterProfile`, `bicycleSpeed` and SCOOTER, and writes the web's own speed fixtures (W from rest, letting go, S to a
  stop at 60 steps a second) that the PIE test compares with the game.
- **Game.** `build_scooters.py` builds `BP_LundenScooter` with the bicycle's ride (`build_yard_bicycle.py`
  `use_blueprint`, `yard_bicycle_ride.py`) and the scooter's profile and view pitch, and puts every scooter into
  `Level_kvarteret_interaction` (tag `scooter:2703`): the parked model (solid to walk into), its ride copy, the pose, the
  E pick and the controller. E mounts it where it stands (no rack; the web's extraction starts at 0 m); W/S, A/D ride and
  brake it; a held thing is stowed and comes back; both wheels follow the ground; E puts the rider down beside it and it
  stays there until the level loads again.
- **Jumps, slow motion, chase camera, speedometer and eye (#3040).** `scooter_ride.py` adds to `BP_LundenScooter` what
  `main.js` scooterFrame / scooterChase add to the bicycle's ride. The scooter takes off over crests as the bicycle
  (#3033), with its own launch speed and lift cap (`scooter-contract.json` launch). Once a flight is `jump.slowmo` clear
  of the ground (`Clear`, the web's `r.clear`) the slow motion latches until the landing (`SlowOn`); `SlowK` eases toward
  it at `jump.ease` per second of real time and `RideFrame` scales only this ride's step by
  `1 + (jump.scale - 1) * SlowK`, so the world keeps its time (slowMoStep). While `SlowK > 0` the `ChaseCamera`
  component is the view target, blended from the first-person eye by smoothstep(SlowK) to `chase.back` behind the
  scooter and `chase.up` over its ground, looking at `chase.look` (chaseCamera). `WBP_LundenSpeedo` (buildSpeedo) shows
  the whole km/h at the bottom centre with "MAX 20" under it while riding. The eye stands at `SCOOTER.eye` (1.72 m) over
  the ground (`BaseEyeHeight` while riding, the walking eye back after); the web's 2 cm `cameraBack` is left out.
- **Not ported.** Tuning with the screwdriver at the hatch (SCOOTER.tuned, 90 km/h, "Trimmad · max 90" on the
  speedometer; Unreal has no screwdriver yet), the scooter statistics and the record-jump badge (`scooterJumps`,
  `scooterJumpCm`, `scooterMetres`, `scooterTopKmh`).
- **Verification.** `tests/test_scooters.py` (`-WithRhi`): the scooter with the longest open pavement, mounted with the
  basketball in the hand; W from rest, coasting and S braking against the contract's web fixtures; a block in the way
  stopping it at the web's hull distance; the dismount, the ball back, walking, and a restart. Results:
  [docs/verification/2703/](../verification/2703/README.md).
  `tests/test_scooter_motion.py` (#3040, `-WithRhi`): the eye over the ground and the speedometer's words on the
  pavement, then a take-off off a kicker over a lower test deck: the slow motion starting at `jump.slowmo` clearance, the
  ride's step at `jump.scale` of the frame, the chase camera's position, the first-person view back after the landing,
  and the walking eye and hidden speedometer after the dismount. Results:
  [docs/verification/3040/](../verification/3040/README.md).

## Our car (#3039)

The web's car is the white Renault Megane (`src/car.js`, `models/car-megane.glb` through `src/carmodel.js`). It lives in
its stall in the garage. The key in the hall's key cabinet calls it: it backs out, drives through the garage and out of
the garage door, which opens for it, and comes round to our door. Pressed again, the key sends it back into the stall.
In Unreal:

- **Export.** `export-car.js` builds a `new Car()` at the origin and writes the model zone `car-model`, with one node per
  visible mesh and a row saying what it hangs on: the body, one of the four doors or one of the four wheels. It also
  writes `interaction.car`: the doors' hinges, opening yaw and pick boxes, the wheel hubs, the front seats' eye points,
  the size and speeds (`CAR.speed`, `brake`, `garage.slow`), the key's place in the hall and the garage door's opening.
  The four routes are sampled by the web's own `route` and `place`: x, y, z, yaw, pitch, in the garage and distance per
  point. The glow decal, contact shadow, reverse lamps and learner plate are left out.
- **Game.** `build_car.py` builds `BP_LundenCar` and puts the car into `Level_kvarteret_interaction` (tag `car:3039`).
  It hangs the copied parts on the body, four door pivots and four wheel hubs, adds a parked collision box that blocks
  only the pawn, an E button on each door and one on the key, and places the car in its stall.
  - `Call()` is the key. The key cabinet (`nyckelskåpet`) is one static node in Unreal, and its door does not open, so
    the key's E box lies over the cabinet's front. From the stall the car drives the garage arrival. At our door it first shuts any open door (`LeaveWhenShut`) and then drives the garage
    departure. While it drives, the key does nothing.
  - `Drive()` is `update`'s speed rule: cruise, braking to the end, the slow reverse to the cusp, slow in the garage and
    within 14 m of its door, a stop short of the door until it is up (`GateOpen`, 3 % of its swing) and a stop for the
    visitor ahead (`Blocked`; a simplified cone along the heading instead of the web's path sweep). It also turns the
    wheels and tells `BP_LundenGarageControl.SetVehicleState` whether the car is in the opening, wants the door, or
    needs it opened 0–90 m ahead.
  - `Place()` puts the car between the two exported points round `D`, with that segment's yaw and the interpolated
    pitch and height.
  - A door opens and shuts with E while the car stands (`DoorTarget`, eased at `dt · 7`).
  - The two front seats join `BPC_LundenRest` once per pawn (`Inject`, with network roots and an exit beside each door).
    They are offered while their door is open and the car stands. The driver's seat is not offered while Olof drives,
    which is from the call until the car is back in the stall. A seated player rides along: the eye stays on the seat,
    the view turns with the car and `ApplyLimits` follows. The player gets up beside the door, or behind or in front
    of the car when a wall is beside it in the stall.
- **Not ported (#3229).** Olof at the wheel and his greeting (#599, #663; the flag only keeps the driver's seat taken), the car
  radio and screen (#268), the lamps and blinkers, the steering wheel's turn, the hum, beep and door sounds, the
  weather in the cabin, the save across restarts, the street routes (`&car`), other players in the car, and the key
  cabinet's door (on the web E opens it first and the key inside is pressed).
- **Verification.** `tests/test_car.py` (`-WithRhi`) checks these steps in order:
  - the car stands in its stall;
  - E on the key cabinet calls the car;
  - the garage door opens and the car stops at our door within 2 cm of the web's last point;
  - E opens the passenger door and E sits on the seat;
  - the key shuts the door and the car drives back into the stall with the passenger on the seat;
  - Space gets up out of the car.

  Results are in [docs/verification/3039/](../verification/3039/README.md).

## The jetpack (#3041)

The web's jetpack (`src/jetpack.js`, #359; its flight is `src/player.js` update's jet branch, `JETPACK` and `jetThin` in
`src/config.js`) hangs on a hook in the portik's small room. E puts it on your back, Space lifts, C / Ctrl pushes down
faster, WASD steer across, and E with nothing else to use stands it down where you stand. In Unreal:

- **Contract.** `jetpack-contract.mjs` (`--check`) writes `jetpack-contract.json` from the web's own code: every triangle of
  `packGeometry` (grouped by paint colour) and `flameGeometry` in Unreal cm, the hook's bars, the sign's words, the home
  pose, the pick box, the flames' place on the back, every `JETPACK` number in cm and main.js's words. It also samples three
  flights every 0.05 s on open level ground with the web's own `Jetpack.prototype.lift` and `jetThin` and a transcription
  of the jet branch: `climb` (Space 3 s, then 1.5 s let go), `cruise` (Space 2 s, then Space and W 2 s) and `hop` (Space
  0.6 s and the soft landing). The transcribed bodies are hashed, so a web change fails `--check`.
- **Game.** `build_jetpack.py` (after `build_car.py` in `sync-import.ps1`) builds `SM_LundenJetpack` (one mesh, a material
  slot per paint colour of `M_LundenJetpack`: roughness 0.45, metalness 0.35), `SM_LundenJetpackFlames` with the additive
  `M_LundenJetpackFlame` (the nozzle-to-tip gradient, the opacity in custom primitive data 0), the heat bar
  `WBP_LundenJetpackHeat` and `BP_LundenJetpack`. It puts the hook, the sign, the pack with its E button and the flames into
  `Level_kvarteret_interaction` (tag `jetpack:3041`).
  - E on the pack puts it on (`putOn`): the hands stay free, `JumpMaxCount` is 0 so Space is only the thrust, and the heat
    bar shows.
  - `Fly` runs every frame while it is worn. It ticks after the controller's keys and before the movement component.
    `Jetpack.lift` gives the thrust and the heat (it cuts out at 1 until `resume`). Off the ground, or lifting, the
    character is in `MOVE_Flying` with its braking friction at 0 and the volume's fluid friction made up for. The graph
    integrates the web's vertical rule (thin air by the height over what is under the feet, the climb and sink caps, the
    ceiling) and steers towards `JETPACK.speed` with `JETPACK.accel`'s inertia, from the WASD / stick input it consumes
    before the movement component reads it. Walls and roofs take the speed: the next frame starts from the velocity the
    movement component actually moved by.
  - Landing hands the last centimetre to an ordinary fall whose start is set so the player's own fall damage gets the
    web's impact² / 2g.
  - Indoors (the step surface's `indoor`) there is no thrust, and the web's "Här inne går det inte att flyga" shows once
    (under a stairwell's or the garage's roof "Inte inomhus").
  - E with nothing to use, standing outside, stands it down a step in front of the feet when that is level and clear,
    else at the feet. The E counts only when the hand and the rest spots did not take it the same frame (a pick box in the
    view ray takes it too).
  - A death (the player's `Revives`) sends it home to its hook. Each take-off counts `flights`, each whole metre of rise
    `jetpackMetres`.
- **Not ported (#3232).** The smoke, the roar and the warning beeps, the orange glow at the bottom of the view, the touch
  buttons, the sign's gull, other players' jetpacks, the save across restarts, the lift out of the river, F sending it
  home, the `jetpack` cheat and the help page's row.
- **Verification.** `tests/test_jetpack.py` (`-WithRhi`, the fixed 20 fps step) checks these steps in order:
  - the pack hangs on its hook, and E on it puts it on;
  - in the courtyard, the real keys fly the contract's three flights, compared with the web's samples frame by frame (feet
    height, distance along the cruise's clear direction), with soft landings in between;
  - the hop lands with the web's impact and fall drop and no damage;
  - the flames show while it thrusts;
  - E stands it down in front of the feet, and E puts it on again;
  - indoors gives no flight and one hint;
  - a death sends it home.

  Results are in [docs/verification/3041/](../verification/3041/README.md).

## Parked bicycles to ride (#2357, #2702)

The web lets the player ride every parked bicycle in the yard racks (`src/streetlife.js`), the courtyard rack
(`src/courtyard.js`) and the bike rooms' racks in the garage (`src/garage.js`, CYKELPARKERING rows `rideableBikeRows`),
through `Player.mountBicycle` / `dismountBicycle` (`src/player.js`). In Unreal:

- **Export.** `export-yard-bicycle.js` writes `interaction.yardBicycle` (#2357: the bike by Hus L and the shared handling
  in centimetres) and `interaction.bicycles` (#2702): every yard, courtyard and bike-room bicycle with its exported
  parked parts, home, yaw, rack and the way out of the rack (backwards as `mountBicycle` extracts, past the rack's own
  footprint by half the bike, its radius and 0.18 m) and its pick point. The storage cages' bikes are not in it.
  The exporter splits the courtyard and bike-room batches at the web's existing vertex ranges (#3032). Each bicycle
  has independent parked nodes. The web and export use the same occupied slots: two in each of the two yard racks,
  two in the courtyard rack and two in each of the five garage parking areas. Rack stands and other triangles remain stationary.
- **Contract.** `bicycle-contract.mjs` (`--check`) hashes the web bodies the port follows (`mountBicycle`,
  `dismountBicycle`, `bikeStanding`, `bikeSupport`, `stowBicycleHand` / `restoreBicycleHand`, BICYCLE, the rideable
  rows, the garage bike's `restore`) and writes `bicycle-contract.json`: the mount reach and extraction, the wheel
  positions and `maxTilt` for the ground contact, the dismount distances and the words.
- **Game.** `build_yard_bicycle.py` puts one `BP_LundenYardBicycle` per bike with parked parts of its own into
  `Level_kvarteret_interaction` (`bicycle:controller`, `bicycle:<id>`; the Hus L bike keeps #2357's `yard-bicycle:*`
  tags), with copies of its imported parts. The current export has independent parts for the four yard bikes, two
  courtyard bikes and ten garage bikes. Older exports may still share parts and the builder skips those bikes.
  E with the view on a bike takes it out of its
  rack to the measured exit (only that bike's parts move); a held thing leaves the hand while riding and is back after
  the dismount (`HideHeld`, then `Take` of the same item); W/S, A/D ride as #2357; each step traces the ground under
  both wheels (`wheelRear` / `wheelFront`) and pitches the frame between them up to `maxTilt`; E puts the rider down at
  `BICYCLE.stand` either side where the ground is safe (between the courtyard ramp's walls it keeps the rider on the
  bike, as the web) and the bike stays where it was left until the level loads again.
- **Turning parts, crests and the line (#3033).** `bicycle_parts.py` cuts each bike's ride copy at build time: the
  exported triangles are welded by position into connected pieces, and each piece goes whole to the rear wheel, the
  front wheel, the crank or a pedal by the web's hub, axle and pedal positions (`bikeride.js` bikeVertexParts; the bike
  rooms' bikes have a left arm and pedal too), or stays with the frame. The turning pieces are meshes of their own
  (`/Game/Lunden/Generated/YardBicycle/Parts`, cut from a scratch copy because a mesh hands out its own description),
  hung on pivots at the hubs, the crank axle and the pedal centres (the pedals on the crank). `TurnParts` follows
  `stepBikeRide` once a frame: the wheels by the travel over the wheel radius, the crank at the cadence of the
  auto-shifting gear, still when freewheeling, and the pedals counter-turned so they stay level. The crank turns the
  way the wheels do (pedalling forward); the web turns it the other way (#3223). The ride now travels in `BICYCLE.step`
  substeps, has the web's slope and air terms in its speed (`bicycleSpeed`), and takes off where the ground falls away
  faster than gravity after rising (`bicycleTakeoff`: launchSpeed, minLift, maxLift); in the air it falls under gravity,
  turns the frame toward its path at `airPitch` and lands on the ground below. A drop beyond `maxDrop` without a take-off
  still stops the bike, as before (the web lets it fall). E in the air, or with no safe side, keeps the rider on and puts
  "Här finns ingen säker plats att kliva av." on the badge (the web says it in the rider's bubble). The scooters share
  the substeps, the speed terms and (#3040) the take-off.
- **Not ported.** The storage cages' bikes (their cage doors and
  `restoreOnDismount`), the steered fork and handlebar, the lean and standing climb (#3226), the bell, other players'
  bikes.
- **Verification.** `tests/bicycles-export.test.mjs` (the exit and pick against a rack, the contract current) and
  `tests/test_bicycles.py` (`-WithRhi`): three other yard bikes (one with the basketball in the hand, one also taken
  down the courtyard ramp): the stock pick and E, the measured exit, only that bike moving, the ride with both wheels'
  ground gap measured against a trace, the pitch on the ramp, the refused dismount between the ramp's walls, the
  dismount distance, walking again, the held thing stowed and back, and a restart putting every ridden bike back.
  `tests/test_yard_bicycle.py` (#2357) keeps the Hus L bike's route. Results:
  [docs/verification/2702/](../verification/2702/README.md). `tests/test_bicycle_motion.py` (#3033, `-WithRhi`): the
  wheels turned by the distance over the wheel radius, the crank turning and the pedals level on the Hus L bike's
  aisle, then a jump off a kicker on a test strip above the map (take-off at the ramp's top, the flight's clearance and
  landing), E in the air and E on the narrow strip both refused with the line. Results:
  [docs/verification/3033/](../verification/3033/README.md).

## Roof picnic shared with the room (#2700)

The web's roof picnic stands on Karpvägen 6–8's roof (`src/config.js` ROOF_PICNIC, `src/roofpicnic.js` RoofPicnic): a
woven blanket, two cushions, a board with six cheese and six charcuterie portions, two wine glasses, a bottle and three
lanterns lit at dusk. Its state is the room's (#1864: `cloudflare/picnic.js`, `src/picnicwire.js`, `src/picnicclient.js`):
the welcome's `picnic` (`r`, `food`, three objects with place, turn, ml, used and holder, two seats); requests
`{ t: 'pc', k, key, n, r, i, p, q }` for get / take / put / sip / pour / bite / sit / stand, each answered to its sender and
announced to everybody. In Unreal:

- **Contract.** `tools/unreal-engine/picnic-contract.mjs` (`--check`; hashes of the picnic's web files and ROOF_PICNIC)
  writes `picnic-contract.json`: the site in Unreal centimetres and degrees as RoofPicnic's rotated group places it (the
  blanket and its stripes, the cushions, the board, every portion, the food's pick boxes, the glasses' and the bottle's
  homes = `picnicHome`, the lanterns), the drink rules (a sip 37.5 ml, a full glass 112.5 ml, the bottle 750 ml) and the
  web's words. `tests/picnic-contract.test.mjs` checks it against `picnicHome` / `newPicnic` and the launcher's caps.
- **Launcher.** `unreal/Launcher/SharedPicnic.cs` (one-liners in `SharedRoom`) keeps the room's picnic from the welcome and
  every `pc` message, asks `get` after each welcome, and turns `shared pk k [i] [x y z yaw]` into the web's request with
  one key per launcher process (the room's lease holder) and rising `n`; one request at a time, sent again after 1.8 s
  without an answer. A put's point and turn go through `ThingSpace.WebPlace` / `WebTurn`. Rows: `pk ready r food0
  food1`, `pko i x y z pitch yaw roll ml used held mine` (Unreal units) and `pks i held mine`; answers are the events
  `pkok k` / `pkno k why`. Before the room's picnic is known a request is refused with "Picknicken väntar på rummet".
- **Game.** `build_picnic.py` puts the site into `Level_kvarteret_interaction` (tag `picnic:2700`) with
  `BP_LundenPicnic`, which reads the rows every tick and shows the room's picnic: each item where the room has it (in front
  of the camera while we hold it, hidden while another player does), each glass (foot, stem and a translucent bowl lit as a surface) with its wine as its ml of the glass, the
  portions left, the lanterns (with a real candle light each, #2952, where the web draws a glow decal) while MPC
  `Daylight` is under `nightAt`. E on a glass or the bottle takes it, E on the board's cheese or charcuterie eats a
  portion, E on a glass while holding the bottle pours, E on a flat place in reach puts the held item there turned as one
  looks, and the left button (pad RT) sips; only the room's answer changes anything, and a refusal shows under the board.
- **Seats, eating and drinking (#3029).** The contract adds the two cushions as RoofPicnic's rest target (the blanket's
  pick through `src/rest.js` `restTarget` at the roof: the seated eye, the way it faces, the start view toward
  `ROOF_PICNIC.look`, the network's sitting root by `restAnchor`), `REST.reach.sit` and the words ("sätta dig på",
  `rest.js`'s "Upptaget"). `BP_LundenPicnic.Inject` appends them to the player's `BPC_LundenRest` spots once per pawn, as
  `BP_LundenClubhouseUse` does, with their aim points parked 1 km up, out of `PickSpot`'s reach (up, since
  `build_santa.py`'s `SeatTick` moves aims parked below), so only the room seats anybody. E on the blanket with empty
  hands asks `sit i` for the free cushion whose seated eye lies nearest the view ray (`chooseSpot`); the room's yes calls
  `BeginRest`. `Seating` keeps our rest and the room's `pks` rows together: getting up (E with nothing to use, Space,
  Ctrl) sends `stand` while the room still seats us, a seat the room gives us after a reconnect is taken again, and one
  it no longer gives stands us up after 1.5 s (*guess*: room rows may lag the answer). Seated, the aim reaches
  `REST.reach.sit` (1.7 m). While the picnic has a use for E (its hint line) it turns on the collision flag of a
  `TargetPoint` tagged `lunden:use-claim`; `picnic_hand.py` ends `BPC_LundenHand.TryUse` on such a marker (found by tag, so the versioned hand
  holds no reference to the generated picnic Blueprint), and with it the controller's `BPC_LundenRest.Use`: a seated
  player eats, drinks and puts things down without getting up, as the web's focused thing comes before `standUp`. E on
  the food runs the web's timed action (`biteSeconds` 0.8 s, the line shows its label) and then asks `bite`; the room's
  yes plays `sfx.chew(at, .7)` at the food (the hob's baked `SW_LundenHobChew`). A sip's yes plays `sfx.gulp` (the
  drinks' baked `SW_LundenDrinksGulp`, its own 0.25 s lead) and `Glass.tick`'s lift: sin(π sipT) of (−14, +15, +16) cm
  in the camera's frame and +1.1 rad tip as Unreal +Pitch, sipT falling 1.6 a second.
- **Not ported.** The rustle on sitting down and getting up (#2830, for every seat), the long-sit pose of a seated figure
  (`legsUp`; peers sit as on any seat), the arm to the mouth that other players see (`sfx.mouth` / the room's `snd`,
  #2160, not in Unreal at all: #3224), the glass's tipping when knocked, the woven fabric's fine weave.
- **Verification.** `Launcher.Tests/SharedPicnicTests.cs`: the request JSON, and a live run against a local Worker with web
  players on the web's own `PicnicClient` (`tests/picnic-web-client.mjs`): the game lays the table (take, put, two sips,
  a pour, a refused pour, bites), a second web player reads the exact contents (places, turns, ml, used, food), the web's
  take / put / bite reach the game, and the game's held bottle survives a reconnect. `tests/test_picnic.py` (`-WithRhi`)
  feeds the launcher's rows through the bridge's `peers.csv` and reads the game's requests back: no request without the
  room, take / put at the aimed point / pour / sip / bite, the wine level, a refusal, another player's glass, the
  lanterns at night, and (#3029) sitting on the nearest cushion on the room's yes, a timed bite, a take, a sip that lifts
  and tips the glass with its gulp and a put while seated, E getting up with `stand`, both cushions taken, and a seat
  the room gives back and takes away. Results: [docs/verification/2700/](../verification/2700/README.md).

## Spray paint shared with the room (#2992)

The web's spray paint (#1707 `src/graffiti.js`, #1724 `src/graffitisync.js`, `src/graffitiwire.js`, `cloudflare/graffiti.js`)
is gossip: the room keeps the union of its players' spots in memory only, and every client keeps the union it has seen in
its own store for SPRAY.hours (72 h) from when each spot was painted, at most SPRAY.max (1200; the oldest go). A spot is
the wire record `[x, y, z, nx, ny, nz, can, size cm, t s]` in web metres. In Unreal:

- **Launcher.** `unreal/Launcher/SharedGraffiti.cs` (one-liners in `SharedRoom`, `PlayerRoom`, `PlayerBridge`) is the
  web's GraffitiSync: after each welcome it waits for the room's `{ t: 'gf', w: 1, s }` snapshot, merges it and every
  relayed `{ t: 'gf', s }`, answers `{ t: 'gf', k: 'ask' }` with everything again, and sends only what the room lacks in
  blocks of SPRAY.share.block (120), newest first, at most every SPRAY.share.every (1.2 s) and within the room's 8192
  characters. The store is `graffiti.json` in the launcher's user data in the web's localStorage record (`{ v: 1, s }`),
  written at most every 2 s and on close, so the paint lasts a new game and a new launcher. The game paints with
  `shared gf { x y z nx ny nz can cm } × n` (Unreal cm and axes, n ≤ 32; a spot within SPRAY.gap of the last one of the
  same can is skipped, as `Graffiti.add`). The bridge writes every spot to `graffiti.csv` (only on a change):
  `gf count`, then `x y z nx ny nz can cm` per spot. Removal is the web's: expiry and the cap (the web has no eraser).
- **Game.** `build_graffiti.py` mounts `BP_LundenGraffiti` (tag `graffiti`) in `Level_kvarteret_interaction`: one
  InstancedStaticMeshComponent `Spots` (one draw call, as the web's InstancedMesh) with `M_LundenGraffiti`, translucent
  and lit as a surface, the web's spot texture drawn from the UVs and the can's colour (SPRAY.cans, linearised by the
  builder from `src/config.js`) in per-instance custom data. `ReadGraffiti` (every 0.25 s) rebuilds the instances when
  `graffiti.csv` changes. `AddSpot(Location, Normal, Can, Size)` is the painter's entry: the spot shows at once, 4 mm off
  the surface, and goes to the launcher. The spray cans themselves (the grey electrical cabinet, aim and spray) are #3078.
- **Verification.** `Launcher.Tests/SharedGraffitiTests.cs`: the record, limits and axes; nothing sent before the room's
  snapshot and only what it lacks; and a live run against a local Worker with web players on the web's own
  `GraffitiSync` (`tests/graffiti-web-client.mjs`): the web's spots reach the game in Unreal cm, the game's spot reaches
  the web, a reconnect sends and relays nothing twice, a new launcher keeps the paint, and a later web player gets all of
  it. `tests/test_graffiti.py` (`-WithRhi`, `-LundenPlayersBridge=<dir>` with `graffiti-2992-fixture`) feeds
  `graffiti.csv` and reads the game's `shared gf` packet. Results: [docs/verification/2992/](../verification/2992/README.md).

## SYMFONISK music and room levels (#2689)

The web plays six channels of licensed recordings in L1007's three SYMFONISK speakers (`src/sonos.js` Sonos, `src/music.js`,
`music/CREDITS.md`, `src/keep.js` sonos). The game plays the same files with the same rules:

- **Contract.** `sonos-contract.mjs` writes `sonos-contract.json` from the real web code:
  - the channels and their recordings, each checked against its file and its `music/CREDITS.md` row;
  - the volume steps and `Sonos.gain` (`SONOS.gain × (volume / steps)^1.5`, times the web's unmuted master gain);
  - the panner (inverse, refDistance 1 m, rolloff 1.1, 0.15 m over the speaker) and the speakers' furniture ids;
  - the room rule of `Sonos.update` with `main.js` `behindWall` / `throughSlab` for our flat: `SONOS.floor` on another
    level, `SONOS.wall` behind a wall or slab, L1007's wall segments, slab faces and stair hole;
  - fixtures: five rooms against every speaker, with the room factor and the whole web level;
  - the panel's Swedish lines.

  The bodies it transcribes are hashed, so `--check` fails when the web changes them.
- **Game.** `build_sonos.py` writes everything into the ignored `Generated/Sonos` folder, so no audio goes into LFS:
  - the twelve recordings imported from their `.ogg` (the web's first choice) into `SC_LundenMusic` (the menu's Musik)
    and a submix of their own, `SM_LundenSonos`;
  - `ATT_LundenSonos`: the web's inverse law in UE's form, as `peer_audio.py`, spatialised by Unreal (#2952);
  - the panel `WBP_LundenSonos`;
  - `BP_LundenSonos` in `Level_Sonos` (`world-levels.json`, `sync-import.ps1`).

  One voice per speaker at the speaker's actor plays the channel's recording. All three start together, and with
  `PlayWhenSilent` a far, quiet one is not culled. Every tenth of a second each voice eases (0.15 s) to the gain times
  its room factor. A speaker is aimed at when the view ray meets its box (`sonos-speaker:<i>` in `Level_Sonos`, the web's
  sizes in the contract), which also keeps the same E from the blind behind it (#3018). E on a speaker plays and opens the panel: walking stops and the rest picks no seat while a speaker is
  aimed at or the panel is open. A D change channel, W S the volume, Space plays or pauses, and E closes (the music
  plays on). The pad uses the left stick, A and X. A recording that ends gives the channel's next one. Playing, channel
  and volume are kept per profile in the save's number map.
- **Life around the music (#3017).** `sonos-contract.json` also carries the rules below (`duck`, `led`, `roof`,
  `counter`), each checked against the web's line, so `--check` fails when one changes:
  - *Status light.* Each speaker's LED (`furniture.js` `sonosLed`, exported as the speaker's own `<id>__<n>` primitive
    with `bas_4a4a4a_r100_m0`, found by `led_ids` in `l1007.glb`) is set to white while the music plays and back to
    0x4a4a4a when it stops (`SetLed`: `BaseColorFactor` on the LED actor's materials, only when it changes).
  - *Ducking.* While Kaffeturbo runs (`BP_LundenTurbo.Active`) the music ducks to 0.3, eased over 0.3 s (`DuckNow`,
    `Sonos.setDuck`, `Gain` x `Duck`). The car radio, Tilly's laptop clips and Nest have no source in the game yet. On the
    web a running vacuum never ducks, because `vacuum.nearSonos` asks the speaker targets for a `pos` they lack (#3218),
    so the port does not duck for it either.
  - *Counter.* Every play by E or Space and every channel change while playing bumps `songs` through
    `BPC_LundenStats.Bump` (`sonos.onPlay`); a restored play counts nothing. The row "Musik spelad" needs the Stats
    assets and is not shown yet.
  - *Roof.* Up on our flat's roof (`player.aloft` over its footprint: the feet within 0.3 m of `UNIT_TOP`) the listener's
    level is -1 and every speaker counts as on another level and behind the roof (`ListenerLevel`, `BehindWall`).
  - *Load failure.* `StartTrack` takes the channel's next loadable recording; when none can be loaded the channel stays
    quiet and the panel says "Spelas nu: Musiken kunde inte laddas" (`Composer.startTrack`, `trackName`).
- **Not ported.** The car radio (our car's cabin is not in the game), a visited flat's muffling (its own walls and slabs,
  `visitunit.js`), aloft over other roofs than ours, and the laptop/Nest/car ducks. The web's E on the lamp speaker's
  glass is the lamp; here the whole lamp speaker plays music.
- **Verification.** `tests/test_sonos.py` runs with `run-tests.ps1 -WithRhi -WithSound`. `-WithSound` is the silent
  mixer of "Listening without the speakers" (#2320). The test records `SM_LundenSonos` alone:
  - every volume gain and every room factor of the five rooms equal the web's;
  - real E, D, S and W: Bossa Antigua on Jazz, the voices' levels as the web's;
  - the recorded level from volume 2 to 8 rises about 18 dB, as the web's law says;
  - Sovrum 2 upstairs is far quieter than the living room;
  - Space pauses to silence;
  - E does not also seat the player on the sofa.

  Results: [docs/verification/2689/](../verification/2689/README.md). `tests/test_sonos_life.py`
  (`-WithRhi -WithSound -FixedFps 20`) checks the status lights off and on, the counter for E and D, the Kaffeturbo duck
  (levels and recording), the roof's factors, the load-failure line and a restart that plays the same channel and
  volume again without counting. Results: [docs/verification/3017/](../verification/3017/README.md).

## Clubhouse posters, neon signs and disco spots (#2988)

- **Posters.** Every wall poster in the hall, BILJARD and SPEL is the web's own design. `export-clubhouse-textures.mjs` paints
  src/posterdesigns.js `posterDesigns()` into `clubhouse-textures/PosterNN.png`, one per design, as src/playroomposters.js
  paints its atlas cells. `export-clubhouse.js` gives each poster of src/posterlayout.js as an `interaction.clubhouse.panels`
  row: its texture, the slab face's centre, the Unreal yaw the face looks to and its size. `clubhouse_panels.py` puts an
  Engine Plane there with `M_LundenClubPoster`. The poster uses the picture as base colour, roughness 0.75 (*guess*).
- **Neon signs.** The hall's LET'S PLAY!, BIO, BILJARD and SPEL are src/clubhouse.js `clubhouseSigns` atlas rows
  (`HallSignN.png`). The wall signs 8-BALL, GAME ON and SPEL PÅ are `neonSignCell` (`NeonSign_<name>.png`). Both carry
  the web's own glow. They are unlit planes (`M_LundenClubNeon`, emissive × `NEON_BOOST` 3, *guess*), so the bloom glows
  round the tubes. Each has a small rect light of its tube colour, 6 cm in front and facing into the room. The light is
  6 cd (*guess*). The TextRender versions of these seven signs are gone. POPCORN and the four
  NÖDUTGÅNG signs are still TextRenders.
- **Disco spots.** src/playroom.js `disco()` puts 26 spots where fixed rays from the ball meet the room. The rays form a
  golden-angle spiral; ray i has hue (i × 0.137) mod 1. They turn round the ball 0.35 times a second.
  `BP_LundenDiscoSpots` (`interaction.clubhouse.disco`) does the same in its `Step` each tick: it turns the rays 126°
  a second and line-traces each from the ball to the first surface. The trace uses the `BlockAll` profile, so the E pick
  boxes, which block only visibility, let it through. That surface can be a wall, the floor, furniture or a player. A small real spot light of the ray's hue then sits 10 cm in front of the hit point. Its cone is the web's
  spot size, 0.1 + 0.035 × t m across at distance t, with the inner cone at 0.55 of it. Each light is 6 cd
  (*guess*), unshadowed, and reaches 20 cm, so the far face of a 12 cm wall stays dark: no spot shines through a wall.
  A literal on `Multiply_VectorFloat` came out as zero (#3208), so the graph feeds such numbers as float pins.
  The first version had 26 shadowed narrow spot lights round the ball. They made PIE so slow that the walking tests
  overshot their waypoints. `BP_LundenClubhouseUse.Apply` hides the actor when the disco light is switched off.
  The walking tests overshot at a low frame rate anyway (#3206), so `reach()` in `test_clubhouse.py` and
  `test_clubhouse_use.py` releases W early by the last frame's travel plus the braking distance
  (`braking_deceleration_walking`). A pawn that settles more than 45 cm off walks again, within the same 10 s.
  `test_clubhouse_use.py` gets up from the computer chair with Space, not E (#3212): seated at a computer, E is the
  station's, as on the web (main.js: E uses what is in focus, and only with nothing in reach stands you up).
  The walk is shared in `tools/unreal-engine/tests/pie_walk.py` (#3213), which `test_billiards.py` uses too.
  `test_clubhouse.py` presses E through `tests/pie_input.py` (#3214): a one-tick console E that the controller's
  `HandUses` did not count within 1 s is pressed again, at most three times (the #3211 pattern), and its latent limit is
  420 s, as PIE can take minutes to start.
- **Neon light.** The neon signs' rect lights are unshadowed with a 1.5 m reach. Each faces away from its own wall,
  and no other wall is that close in front of it.
- **Deviations (#2952).**
  - The posters are lit paper, not the web's unlit picture at the zone's tint times the room's ambient.
  - The neon spill is real light; the web has none.
  - The spots are real coloured light on whatever the ray meets first, furniture and players included. The web's are
    additive quads on the room's walls, floor and ceiling only.
  - The ball itself does not turn: it is a plain sphere, so a turn would not show.
  - A film running in the BIO does not hide the spots. The web hides them while the film dims the room.
  - The web's real online posters (#1670) are not fetched.
- **Tests.** `test_clubhouse.py` takes the hall, BILJARD and SPEL pictures. `test_clubhouse_use.py` checks that the
  spots are hidden with the disco off and shown again with it on. `build_clubhouse.py --check` counts the panels and
  the spots actor. Both PIE tests can overshoot a walking waypoint at a low frame rate (#3206).
  [#2988 verification](../verification/2988/)

## Billiards: numerals, the cue in the hand, sounds and the power meter (#3000)

The rest of the web's table (`src/billiards.js`, `src/playroomcues.js`, `src/playroomsound.js`, `src/audio.js` sfx.billiard,
`index.html` `#cue-power`, `src/main.js` updateCuePower) on top of #2679's game. `billiard-contract.mjs` adds `look` (the
#1638 shader's constants, read from its source), `held` (BilliardCue's heldPose turned into Unreal camera space), `sound`
(`PLAYROOM.sound` and the web's onSound calls for three physics fixtures) and `hud` (the meter's words).

- **Numerals and stripes.** `billiard_look.py` builds one material, `M_LundenBilliardBall`, that draws each ball as the web's
  stripe shader: the colour, the white caps of a stripe ball beyond 0.4 × the radius, and two numeral discs on ±local X
  (0.5 sphere radii, where |x| > 0.3) that sample the ball's cell of the web's own 4×4 atlas and fade into the colour at the
  rim. The colour (linear), number and stripe flag are each ball's custom primitive data, set in the level: one material, no
  instances. A racked ball's local X runs along the table's length (`NewRack`), as the web's balls inside the table's group.
  *Deviation (#2952):* the web's cheap overhead-lamp specular term is left out; Unreal lights the glossy ball (roughness
  0.1) itself.
- **The roll (the issue's "skruv").** The web has no spin in its physics; its balls turn as they roll (`update`: distance /
  radius about the horizontal axis across the motion). `DrawBalls` does the same with `K2_AddActorWorldRotation`; in
  Unreal's left-handed frame the axis is (−dy, dx, 0), and the PIE test checks that the top turns towards the motion.
- **Sounds.** `billiard_audio.py` bakes `sfx.billiard`'s four impacts at out() gain 1: a triangle tone gliding to
  `pitchDrop` × its frequency plus band-pass noise, and for a pocket the rattle after `pocketRattleDelay`. The physics port
  calls `Sound(Kind, Spot, Speed)` where the web calls onSound: the stroke, a ball on a ball (the closing speed at their
  middle), a rail (the bounced speed) and a pocket. `Sound` applies `PlayroomSound.hit`: nothing under `minSpeed` except a
  pocket, one hit per kind per `hitInterval`, and the volume `impactGain` × max(`minGain`, √(speed / `strokeSpeed`)), with
  the storage attenuation (inverse within 1.2 m, as out()). *Deviation:* the web's voice budget (`voices.take`) is not
  modelled. `LogSounds` records every call for the tests.
- **The cue in the hand.** Taking a cue from the rack shows `Billiard held cue`, attached to the camera manager at the
  web's heldPose (butt 42 cm ahead, 22 cm right and 32 cm down, the tip pointing ahead and a little up). It hides while the
  table's own cue shows (`BilliardCue.tick`). The rack gives a cue only to an empty hand ("Lägg ifrån dig det du håller
  först"). Both cues are `SM_LundenBilliardCue` (`billiard_look.py cue_mesh`): the web's 8-sided shaft tapering from
  0.9 cm at the butt to 0.4 cm, with a light tip of 4 % of the length (`buildCueGeometry`, parsed into the contract's
  `held.mesh`). The hand holds it (`cue_hand.py`): the billiards set `BPC_LundenHand.CueHeld` while a cue is taken, the
  arm closes round it at the contract's `held.hand` (`export-hand.js` handPose for the cue at its heldPose, the same
  pose every carry item gets: round the right edge of its box, low, curl `HAND.boxCurl`), one more entry after the carry
  items' (`CueHandIndex`), and the hand refuses everything else as the web's hand does with a cue that is not pocketable:
  no take and no inventory place, and E on a carry item says "Lägg ifrån dig det du håller först" on the badge line.
  *Deviation:* the web shows that refusal as the aimed thing's prompt; Unreal's takes are simple actions (#3154), so it
  comes as the badge when E is pressed.
- **The table's prompts.** Without a cue the table's door is blocked (`Blockers` is the hidden `billiard-cue-state`
  door, open while `HasCue` is false), so the HUD shows "Hämta en kö i stället först" (`build_ui.py` UpdateUsePrompt) and E
  does nothing, as the web's blocked target. Otherwise the table is a simple action (#3154: only the dot). A refused stroke
  and the room's refusal show on the web's badge (`WBP_LundenBasketBadge`, `Notice`, 2.6 s). The board's last line is the
  web's again: the seat or "Stöt genom att sikta på biljardbordet".
- **The power meter.** `WBP_LundenCuePower` shows "Kraft", the bar, "NN %" and "E stöt · Esc avbryt" low in the middle
  while a stroke charges, and goes when it is struck or cancelled. The controller ticks while the game is paused only
  to cancel a charge (the web's Esc frees the mouse and cancels) and keep the HUD right. *Deviations:* one amber fill instead
  of the web's green-to-orange gradient, plain words instead of key caps, and the keyboard's words also with a pad.
- **Verification.** `test_billiards.py` (`-WithRhi`), the web pictures from `docs/verification/3000/web-capture.cjs`.
  Results: [docs/verification/3000/](../verification/3000/README.md).

## Billiards with other players: their cues, the seats' names and a new table's notice (#3002)

The rest of the web's shared table (#1637, #1355, #1495; `src/billiards.js` cueState, updateRemoteCues, seatLabel, onNet;
`src/main.js` state `cq`, net.name) on top of #2682:

- **Our cue on the wire.** While the table's cue shows and no stroke plays, `billiard_peers.py` SendCue writes
  `BPC_LundenNetwork.CueWire` as "dx,dz,w" (the table-local aim and the charge, 0 while only aiming), else empty. The game
  sends it as the presence frame's sixteenth row and the launcher as the web's `cq` (`PlayerRoom.cs` `PresenceFrame`,
  `PeerCue.Read`: about unit length, the charge 0..1, two decimals as `players.js` cleanCue). `HeldState` says `cue` while
  `BPC_LundenHand.CueHeld` (#3000), the web's `hi`.
- **Their cues.** The launcher gives the game one "cq" row per shown figure (shown, dx, dz, w; `PeerCue.Row`).
  `BPC_LundenNetworkPeers.ReadCue` keeps the aiming ones in `Cues` (id -> dx, dz, w; cleared with every packet).
  `DrawRemoteCues` lays one `Billiard remote cue` per aiming player behind our cue ball along their aim while the balls rest,
  drawn back by their charge × `chargePull` and eased between the 5 Hz states (`dt × 8`), at most three (`REMOTE`, *guess*;
  the table has two seats). `PlaceCue` is the table cue's placement, shared by both.
- **Names on the board.** `SeatLabel` gives "name (Spelare n)" for a seat whose player has a name (our `DisplayName` for our
  own seat, else `PeerName` of the figure), else "Spelare n", in the turn, the winner and the two score columns. `WatchSeats`
  draws the board again when a name changes (a figure's name can come after the table).
- **A new table's notice.** A `T` that is not the first (a new rack, a mode, a reconnect) shows the table's message on the
  badge, as the web's onEvent.
- *Deviation:* the other figures' arms do not hold their cue while they aim (`src/ghosts.js` cueRig drives the ghost's arms);
  their figure keeps its own pose. The board keeps one line for both seats' scores where the web has two columns.
- **Verification.** `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~Cue` (the wire both ways over a local
  Worker with `tests/cue-web-client.mjs`, the web's own presence rules) and `tests/test_billiards_shared.py` (PIE through the
  real receiver).

## Basketball: dribble, catch, free throws, statistics, sounds and the shared ball (#3007)

The rest of the web's ball (`src/basket.js` `Basketball.useAlt`, `idle`'s catch, `shootFreeThrow`, `isWalkable`, `score`;
`src/main.js` `onBasket`, `onDribble` and `thingShare.register('o0')`; `src/audio.js` sfx.bounce, sfx.swish) on top of #2685.
`basket-contract.mjs` adds the dribble and catch constants, the free throw line's box (`freeThrow`), the quarter blocks
(`blocks`), the sfx bodies' hashes (`sounds`) and two fixtures: a free throw (one point) and a dribble from a standing player
(caught on its way up at frame 26).

- **Dribble.** A right click or the pad's LT with the ball in the hand (`basket_hand.tick`, not paused or in a menu) calls
  `BP_LundenBasketball.DribbleHeld`: the ball leaves the web's hand spot downwards at `B.ball.dribble` with 0.25 m/s ahead plus
  the walk's speed (`CamV`, the camera's speed while the ball is held, at most 12 m/s), at most one per 0.3 s; the hand
  releases it there.
- **Catch.** `Fly` and `ReturnStep` set `CatchNow` while the ball is within `B.ball.catch` of the hand spot after 0.15 s in the
  air (a dribble only on its way up). The hand's tick then takes it as E would (`TryTake` on its grab box, which also pockets
  a pocketable thing in the hand, the web's `handBusy`); never with a billiard cue in the hand. A dribble caught this way counts
  `dribbles`.
- **Free throw.** An invisible box on the free throw line (the web's `ftTrigger`, 3.6 × 0.8 × 0.5 m, seen only by Visibility
  traces; the ball's own traces skip it) is `FreeLine`. E on it (`basket_hand.try_use`) takes the ball from wherever it lies
  (or selects its inventory place) and shoots it at the rim's centre without the cap and the jitter; a basket is one point,
  "Straffkast · 1 poäng". *Deviation:* the web shoots even when the hand could not take the ball; Unreal does nothing then,
  and there is no E hint for the line (the Nerf target has none either). As on the web, the return spot is on the line, so a
  ball that has rolled back lies inside the box and E there shoots a free throw rather than taking it.
- **Statistics.** `Score` counts `baskets`, one of `freeThrows`, `threes` or `twoPointers`, and `basketPoints` through
  `CountStat` (`build_stats.count_function`), as `main.js` `onBasket`. *Not yet:* the "Korgar" and "Studsar" rows of the
  statistics window, which need `stats-contract.json` and a locked rebuild of `BPC_LundenStats`/`WBP_LundenStats` (#3217).
  The counters and the dribble medal are already kept.
- **Sounds.** `basket_audio.py` bakes sfx.bounce (at gain 1; the ball plays it at the web's k: a bounce at min(1, |vn| / 6 m/s),
  none under 0.05, a knock on the hoop over 1 m/s at 0.8 of that, 0.3 when it comes into the hand, 0.2 at the end of the return),
  sfx.swish at a basket and the shot's sfx.nerf, with the Nerf's attenuation and the master gain. `build_basketball.py` refuses
  to build when the web bodies' hashes differ from `TRANSCRIBED`. The tests run `-nosound`, so `Bounces` and `Swishes` count them.
- **Out of bounds.** `Bounds` also treats the ball as outside while it is in a quarter block below 15 m (`SITE.blocks`, but Hus
  A, B and C, whose stair cores and flats the web answers first as walkable). *Not yet:* the web's other early answers and
  checks of `isWalkable` (the flat's levels, the garage, the visited units, walkable roofs, below the ground, the strip beside
  the flat, and a ball resting more than 2.2 m above the ground on no roof; #3217).
- **Shared ball.** `BPC_LundenSharedThings.LocalMode` asks `BP_LundenBasketball.Airborne`: a ball in the air or rolling back is
  still its thrower's (`held`), so the room hears one put where it comes to rest, as the web's `mode` for `o0`; `Place` calls
  `Laid`, so a ball the room puts down stops there (the web's `lie`). The launcher is unchanged: it relays `take` and `put` as
  before (`SharedThingsTests`), and the room's `putReach` for `o` (60 m) lets a ball lie far from its thrower.

`test_basketball` checks the free throw fixture, the blocks, a dribble and its catch with a real right click, a free throw with
a real E on the line, the statistics' counters, the counted sounds, the shared mode in the air and at rest, and a put from the
room that stops the ball. Building it changes `basket_flight.py`, which `build_nerf.py` hashes, so `BP_LundenNerf` is rebuilt
with it.

## Clubhouse DJ booth shared with the room (#2690)

The web's DJ booth in BILJARD (`src/playroomdj.js` PlayroomDJ, `src/playroommusic.js` PlayroomMusic, `src/djstate.js`)
has two decks with a track, play/pause and a gain fader each, an equal-power crossfader, a master volume, STOP and
shuffle. The room owns the booth while players are inside the playroom (`cloudflare/players.js` musCmd: `{ t: 'mus', k:
'd', c, s?, v? }` in, the state `{ t: 'mus', …, dj }` with every deck's elapsed position out, at most one command per
connection each 0.4 s). The game joins the same protocol:

- **Contract.** `dj-contract.mjs` writes `dj-contract.json`: the 24 licensed tracks (checked against `music/CREDITS.md`;
  the twelve #2689 already imports are marked `sonos`), the controls in the panel's frame, the gain law
  (`SONOS.gain × (volume / steps)^1.5`, the master gain, 1/√4 for the four speakers, the room level), the panners
  (`PLAYROOM.speakers`), the labels, and a fixture of actions through the real `applyDJ` / `snapshotDJ`. The web bodies
  it transcribes are hashed, so `--check` fails when they change.
- **Launcher.** `unreal/Launcher/SharedDj.cs` (one-line hooks in `SharedRoom`) turns `shared dj c [s] [v]` into the room's
  command and keeps one Shared row, `dj rev mode ix0 ix1 on0 on1 pos0 pos1 gain0 gain1 cross volume shuffle`
  (positions in ms now; mode 0 is the web music menu's single transport on deck A; after a welcome the room's fresh
  booth until a state comes, as the room sends nothing while its music is off).
- **Game.** `build_dj.py` (all 24 tracks as its own SoundWaves in the ignored `Generated/Dj`, in its submix `SM_LundenDj`;
  #3026: the twelve the Sonos channels also play are copies, as a wave has one submix) puts `BP_LundenDj` on the booth in the clubhouse's Interaction level with an E target
  and Visibility pick per control, the panel's labels as flat TextRenders, the faders' handles and the buttons (active
  ones pressed). E on a control is the web's (the faders and crossfader to the view point's tenth); ←/→ steps an aimed
  control. Each deck plays in the four corner speakers (`ATT_LundenDj`, the web's inverse panner) from its position,
  looping as the web's `MusicFile`. In a room every action goes to the room and the room's state is applied when it
  comes: a deck that stays playing keeps playing, one more than a second off the room's position starts again at it
  (late join, reconnect). Out of a room the booth applies the action itself (`applyDJ`).
- **Records and tonearms (#3026).** Each deck's record turns at the web's ~33 RPM (`updateTurntables`, 198 degrees a
  second, the web's +y turn as Unreal's -yaw) while that deck plays (`On`, the web's `isDeckSpinning` for the booth): a
  pivot carries the web's white cue stripe, the label's white dot and the spindle over the clubhouse export's plain vinyl
  and label (a plain disc's turn would not show). The tonearms (base and arm, steel) stand still, as on the web.
- **Lights.** The web's booth has no light that follows the music's level: its music lights are the lit PLAY buttons
  (ported in #2690) and the DANSA lamp (with DANSA, below). The podium's LED strips in the export are static on the web too.
- **Not ported.** DANSA (the avatars' floss dance and its lamp), the web music menu's crossfade (`mx`), which shows on
  deck A without its fade, and ←/→ driven by real key presses in PIE (console-injected arrow keys do not reach
  `IsInputKeyDown` in automation PIE; the test calls `Adjust` as `Arrows` does); see #3026.
- **Verification.** `Launcher.Tests/SharedDjTests.cs`: commands, rows, and a live run against a local Worker with a web
  player on the web's own `PlayroomMusic` (`tests/dj-web-client.mjs`): both decks, gain and crossfader from both sides,
  the time positions within 0.4 s, every game command one room state (no duplicate), a reconnect while the web pauses a
  deck and turns the master, the game's control after it, a late joiner and STOP. `tests/test_dj_shared.py`
  (`run-tests.ps1 -WithRhi -WithSound`) runs the booth in PIE through the bridge's `peers.csv`. Results:
  [docs/verification/2690/](../verification/2690/README.md).
  #3026 adds to it: deck A's record turns at the web's speed while B's stands, and every DJ wave is in `SM_LundenDj`.
  Results: [docs/verification/3026/](../verification/3026/README.md).

## The computers' game catalogue and Meteoriter (#2694)

The web's computers offer a start page, YouTube and four games (`src/computerhub.js` ComputerHub and ARCADE): Ormstriden
(a shared arena the room runs), Klossar, Meteoriter and NES with the cartridges of `src/nestitles.js`. The finished rounds
of a game stay with the profile (`src/gameboards.js`: `lunden.gameBest.<board>`, the best `GAME_BOARDS.local` rounds).

- **Contract.** `game-catalogue.mjs` writes `game-catalogue.json` from the web code. It lists every app in the panel's
  order with its rights and Unreal's decision and reason:
  - our own code, with its source files: the start page, Ormstriden, Klossar and Meteoriter;
  - explicit external rights: jsnes 1.2.1 (Apache-2.0, `src/vendor/jsnes/LICENSE`) and every cartridge's licence, notice,
    source and ROM digest (MIT for the project's own Fånga ljuset, GPL-3.0-or-later for Thwaite, public domain for
    LAN Master and Lawn Mower);
  - candidates without clear redistribution rights stay out; #2238's selection record lists them;
  - Unreal: Klossar and Meteoriter are ported; Ormstriden is later (it needs the room's arena), NES and its cartridges
    are later (they need a native emulator with its own review); YouTube is not a game.

  It also holds the storage rule and Meteoriter's rules with a seeded fixture. The bodies it transcribes are hashed, so
  `--check` (and `tests/game-catalogue.test.mjs`) fails when they change.
- **Game.** In `BP_LundenLime` (`build_clubhouse_blocks.py`):
  - `lime_meteors.py` is `MeteorsGame` in Blueprint at the web's fixed 60 Hz and draws it as `drawMeteors`;
  - `lime_catalogue.py` keeps the choice on every clubhouse station (#2693): 2 and 3 choose Klossar or Meteoriter (the D-pad right and down), also off the
    room. In a room they choose the room's app.
  - Switching or leaving ends a running round and keeps it (`arcadeEnd`).
  - The profile's rounds are in `SG_LundenArcade` (slot `LundenArcade-<profile>`): rounds above 0, highest first, ten
    per list. They are read when the computer is taken and listed on Meteoriter's card.
- **Not ported.** Ormstriden, NES and the cartridges (as above); Meteoriter's picture for onlookers on a shared computer
  (the launcher relays Klossar's picture only); the room's top lists.
- **Verification.** `tests/test_lime_catalogue.py` (`-WithRhi`): the contract's seeded Meteoriter game replayed tick by
  tick; E, 3, Space and the held keys play a round; 2 switches to Klossar and keeps the round; a new play session for the
  same profile reads the rounds back. Results: [docs/verification/2694/](../verification/2694/README.md).


## Onlookers and shared records on the computers (#2695)

The web shows a controller's single-player game to the others in the computer's room (#2241 `src/screenshare.js`) and
keeps a top list per game on the Worker (#1577 `src/gameboards.js`, `cloudflare/games.js`). Unreal now does both for
Klossar and Meteoriter:
- **Pictures.** The launcher encodes the game's state as the web's frame text (`SharedComputers.cs` for Klossar,
  `SharedMeteors.cs` for Meteoriter, the vector or grid form), paced at `SCREEN_SHARE.hz`. Another controller's frame comes
  back decoded the same strict way (`pcscr` / `pcmet` rows). `lime_screens.py` draws a watched Meteoriter with the game's
  own drawing; a watcher never runs the game. Another app or another controller drops the picture.
- **Records.** A finished round above 0 is posted once to `/games/<game>` with a per-installation, per-profile id
  (`SharedGames.cs`; HMAC of the profile with a random key in the launcher's user data), the presence name and look.
  The lists are read when the computer is taken, at most every `GAME_BOARDS.cacheMs`. While a list has come, Meteoriter's
  card shows it under "Topplista" with our own row marked; otherwise the profile's own rounds (#2694).
- **Budget.** The room loop never sends more than `PLAYERS.perSecond` (6) messages in any second (`PlayerRoom.cs`).
- **Not ported.** Klossar's card has no room for the list in its sidebar (the round is still posted); Ormstriden's
  server-written list (with Ormstriden, #3024).
- **Verification.** `SharedScreensTests` (the web's frames both ways, the Worker's lists, and a live test against
  `cloudflare/dev.mjs` with a web player from the web's own code) and `tests/test_lime_screens.py` (`-WithRhi`).
  Results: [docs/verification/2695/](../verification/2695/README.md).
## Outdoor gym at Karpvägen (#2686)

The web builds its outdoor gym in `src/main.js` (`new OutdoorGym` on `parkGround`), outside `buildWorld`, so the
export builds it the same way:

- **Export.** `export-outdoor-gym.js` writes the zone `utegym` (last in `export-scene.js`, so every earlier zone keeps
  its bytes): the gravel pad (walkable), the stations, the course, benches, bin and lamps, and hidden BlockAll boxes
  from the gym's own obstacle outlines (`OutdoorGym.polys`). `measurements.json` `interaction.outdoorGym` has one row per
  station used in one place (räckhäv, bänkpress, step-up, the two sit-up benches and dips): the invisible pick box, the
  rest kind, the approach point, the view `Rest.begin` turns to, and the eye at five effort levels sampled by the web's
  own `OutdoorGym.update` (straight for räckhäv and step-up, an arc for the sit-ups). Bänkpress names its log node and
  lift. The four course routes (armgång, sidoklättring, balansgång, stubbar) are listed in `notPorted`.
- **Contract.** `gym-contract.mjs` writes `gym-contract.json`: `OUTDOOR_GYM.effort`, the HUD's Swedish lines (checked
  against the source text) and five frame sequences played by `src/gymeffort.js` itself (steady presses, presses
  inside `pulseGap`, two repetitions, too slow to reach the top, a frame over `maxStep`). `--check` fails when the web
  code or the contract changes.
- **Game.** `build_outdoor_gym.py` copies `Level_utegym` to `Generated/OutdoorGym/Level_OutdoorGym` (in
  `world-levels.json`, built by `sync-import.ps1`) and adds `BP_LundenOutdoorGym`. Aiming at a station within the hand's
  reach shows "Träna – <station> · E", or the web's blocked line when the hand holds something or the player is not on
  the ground. E (pad X) starts an ordinary rest of the station's kind: walking and collision stop, the eye glides over
  `REST.move`, and the view is clamped like `BPC_LundenRest`. F (pad RT) is `GymEffort.push`, and every frame is
  `GymEffort.update`. A full rise and release counts a repetition and bumps the statistics counter `gymReps` (the medal
  Utegymmare), as `main.js` `onRep` does. The eye or the press's log follows the effort level. The HUD (bottom
  centre, as `src/gymeffort.css`) shows the status, the meter, the hint and the exit line. E, Space or C (pad X, A,
  B) end the session: back where you stood, walking again, the log down. An unfinished lift counts nothing. A start
  and an end need 0.25 s between them, and the actor ticks after the player controller, so one E never starts and
  ends at once.
- **Course routes (#3011).** Armgång, sidoklättring, balansgång and steg på stubbar (the export's `notPorted`) come from
  `gym-contract.json` `routes`, written by `gym-contract.mjs` from the web's own `OutdoorGym` (with a minimal Node page
  for the wood grain's canvas): each route's pick box, approach point and yaw, its length, and the eye at every 5 cm of
  the way out sampled by the web's `moveApparatus` (with the arm/net body offsets), plus, for the two routes that turn
  with the walker (`followHeading`), the heading of the leg under each sample. `course` holds `use.stride`, `speed` and
  `turn`. The builder appends the routes to the stations (their effort eyes all at the route's start, the glide's goal),
  and the actor runs them as the web does: a successful F push also moves the walk's goal one stride further, at most
  out and back (`Advance`, `advanceApparatus`); every valid frame the walk moves 100 cm/s towards it and a
  `followHeading` route turns its heading (`CurrentYaw`, round on the way back) towards the leg's at 171.89 °/s, with
  the view turned by the same amount and clamped round it (`Course`, `Rest.update`); the eye is the sampled eye at the
  walk's distance (`RouteEye`). A completed effort cycle counts only once the round is walked, then a new round starts
  (`OutdoorGym.update`, cycles before the end are lost as on the web). The HUD's status adds `· <n> % av rundan`, and the
  hint is the web's course line (`Tryck F för aktiva steg ut och tillbaka; E avslutar.`, with a pad `RT … X`) or
  `Rundan klar! …`. `Course` turns the view before it sets `CurrentYaw`: the turn is a pure chain on `CurrentYaw`, so
  the other order made the last, shorter step onto a leg turn the walker but not the view. The web's balance beam legs start at different heights, so the leg change has a 10 cm vertical piece
  whose heading the web reads as straight north; the contract keeps that as the web does.
- **Not ported.** The visible arm pump (`src/gympump.js`), the daily-capped exercise points (`creditGym`; the Windows
  statistics have no score yet), the statistics row "Repetitioner på utegymmet" (both need the Stats assets, held by
  #2876's paused work), other players' exercise poses (`gymposewire.js`), the touch stroke and Nordic Wellness /
  Realgymnasiet's indoor gyms.
- **Verification.** `tests/test_outdoor_gym.py` (`-WithRhi`, real keyboard input in `L_Lunden`) replays the contract's
  sequences through the actor's `Push` and `Decay`; walks at the gym and into the step-up's collision; does räckhäv
  (E, F to the top, one repetition, `gymReps` +1, E back where you stood); does step-up (eye along the board, two
  repetitions, Space); and does an interrupted bänkpress (log part way, C, nothing counted, log down, then walking
  away hides the prompt). `capture-outdoor-gym.cjs` takes the web's views of the same stations.
  Results: [docs/verification/2686/](../verification/2686/README.md). `tests/test_gym_course.py` (`-WithRhi -FixedFps 20`, #3216: at real time a shared GPU's frames over `maxStep` freeze
  the walk, as on the web) walks
  armgång a full round with F (the eye along the bar to its far end, "Rundan klar!", one repetition and `gymReps` +1
  after letting go, a new round at 0 %, E back where you stood) and half of balansgång (the eye on the contract's path,
  heading and view turned together onto the middle leg, Space ends with nothing counted).
  Results: [docs/verification/3011/](../verification/3011/README.md).

## Rug textiles in the shared home (#2339, #2648)

The web's material library (#991) offers each L1007 rug's textile from `MATERIAL_CHOICES` (`src/materialcatalog.js`,
`src/furniture.js` `bindRugMaterials`). Unreal offers the same flat choices on all six rugs.

- **Export.** `export-scene.js` `editableRugs` walks `RUG_MATERIAL_IDS` after the GLBs are written, applies every
  choice through the rug's own surface and stores its canvas map (PNG) and UV repeat in
  `measurements.interaction.furnitureMaterials.surfaces` (one row per rug, original first). The choice that replaces the
  flat mesh, the living-room rug's `rug-longpile-bluegrey`, and the separate `pile` surface are the row's `pile` (#2860,
  the long pile below); `unported` stays empty.
- **Assets.** `furniture_fabric_assets.py` imports one sRGB texture per choice (`Generated/Interaction/FurnitureTextile/Swatches`),
  copies each rug's imported material chain once with a texture parameter on the measured repeat and makes one instance
  per choice. All rugs go to one `BP_LundenFurnitureLayout` receiver in parallel arrays (`FabricMeshes`, `FabricIds`,
  `FabricLow/High`, `FabricChoices`, `FabricRevisions`); `FabricMaterials` is keyed `<webId>/<choice>`.
- **Play.** `/möblera tyg <namn>` previews on the rug under the aim (the floor point inside the rug mesh's own box, 5 cm
  up or down; the rugs have no simple collision). Aiming at another rug first returns the previous rug's preview to its
  accepted choice. E sends the rug's id, `textile`, the choice and that surface's own base revision; `/möblera avbryt`
  restores the accepted choice. `SyncFabric` applies a row only when its surface revision is newer, so an older
  revision never replaces a newer one, and never touches a pose.
- **Tests.** `tools/unreal-engine/tests/test_furniture_fabric.py` (RHI, isolated bridge folder) replays two rugs' state,
  ignores an older revision, previews, cancels, switches rugs and saves the living-room rug, the bath mat and the
  zigzag rug, and checks that every furnishing keeps its pose. `FurnitureMaterialSharingTests` runs two launcher
  clients against the repository's real `cloudflare/layout.js` (`cloudflare/dev.mjs`): unlock, conflict on a stale
  surface revision, independent surfaces, refused foreign choices and an untouched plant pose.
  `tools/fabric2648browser.cjs` photographs the web from the Unreal cameras. Results:
  [docs/verification/2648/](../verification/2648/README.md).

## Upholstery textiles in the shared home (#2860)

The web's `klädsel` catalogue (`UPHOLSTERY_MATERIAL_CHOICES`, 15 choices) dresses every `upholsterySurface` in
`src/upholstery.js`: the upholstered seats, the sofa's and armchair's cushions and throws, the bed and bunk linen, the
daybed's linen, the speaker fabric, the Dani lamp's shade and the hanging towels. Unreal offers it on every such
surface in the L1007 zone (53 surfaces in the export of 2026-12-16), and the `gardin` catalogue on the curtains.

- **Export.** `export-scene.js` `upholsteryOwners` finds each surface's own material clones before the GLBs are written
  (two plain choices; the materials that follow both belong to the surface; plain colours make no textures, so the seeded
  export sequence is untouched) and keeps the web's pattern channel `uv1` as TEXCOORD_1 on their meshes only.
  `upholsteryRows` writes `measurements.interaction.furnitureMaterials.upholstery`: per surface the exported nodes and
  material keys it owns (`slots`), whether its meshes carry uv1, and the catalogue once (linear colour factors; the two
  patterns as the web's canvas with their repeat per metre of uv1). A surface the web keeps local (`validMaterialChoice`
  false: the batman chair) is left out.
- **Assets.** `furniture_fabric_assets.py` `upholstery_variations` makes one instance per choice under each slot's own
  imported glTF material (`Generated/Interaction/FurnitureTextile/Upholstery`): a plain choice turns Interchange's
  `bHasBaseColorTexture` off and sets `BaseColorFactor` (the web's `map = null`, colour); a pattern samples the web's
  canvas on `BaseColorTexture_TexCoord` 1 with `BaseColorTexture_OffsetScale` = the repeat and a white factor.
- **Receiver.** The rugs' receiver (above) holds all surfaces: `FabricSurfaces` and `FabricCatalogues` beside the ids, and
  the material slots in `FabricSlotMeshes/Elements/Of/Keys` (a rug has one slot). Aliases are keyed `<catalogue>|<name>`,
  so `Blågrå` means the rug or the upholstery choice depending on what is aimed at. `/möblera tyg <namn>` aims with the
  furniture ray first (the part actor it hits names the surface) and falls back to the rugs' floor box. `SyncFabric`
  finds a row by id and surface (`FabricRow`), so the sofa's six surfaces keep their own revisions.
- **Curtains.** The `gardin` catalogue (`CURTAIN_MATERIAL_CHOICES`) dresses all six L1007 curtains. `curtainMaterialRows`
  writes `furnitureMaterials.curtains`: every choice as the web's canvas (`fabricMap`; plain choices are canvases too) and
  per curtain its cloth key and nodes (from `furnishing.curtains`) and the repeat `spec.tile / MATERIAL_LIBRARY.curtainTile`
  on the print's uv. `curtain_variations` makes one instance per choice under the cloth's imported material with the
  canvas on both `BaseColorTexture` and `EmissiveTexture` (the web's `map = emissiveMap`). Because the moving alternate
  panels and the pick boxes exist only after `window_coverings.build`, `build_curtains.py` appends the curtains to the hub
  (`bind_curtains`, after dropping earlier `gardin` rows) with every panel as a slot and the pick boxes in
  `FabricAimActors`/`FabricAimOf`, which `FabricAt` checks after the part slots (the cloth has no collision). The curtain
  light controller re-applies its emissive whenever the shown material changes (`Shown`), so a new choice glows like the
  old one.
- **The patio.** The patio zone's surfaces live in `Level_l1007-uteplats`, which the L1007 receiver may not reference: the
  three Verona modules' fixed cushions, the corner module's decorative cushions and the parasol's canopy (5 surfaces; the
  fleece throw in the cushion box is not exported). `upholsteryOwners` scans both zones and marks each row's `zone`.
  `furniture_fabric_late.py` binds the patio rows on the same receiver after the L1007 ones. It makes each choice's
  instance under the slot's imported material (`Generated/l1007-uteplats/Materials/<key>`) and keeps the node's actor tag
  and that material in `FabricLateTags/Materials/Of/Keys`. `ResolveFabricLate`, once at the start of `SyncFabric`, finds
  every element of the tagged node's meshes that shows the material, appends it to the slot arrays and shows the surface's
  accepted choice. The patio level is always loaded with the map, so this happens before the first choice applies.
- **The long pile.** Both web looks that replace a rug's flat mesh (`src/furniture.js` `longPileMesh`, `bindRugMaterials`)
  are ported: every rug's own surface *Lugg* (`pile`: Kort lugg = Original, Lång lugg) and the living-room rug's textile
  *Blågrå långlugg*. `export-rug-pile.js` lets each rug's own surfaces build the shag and the plush after the zone GLBs
  are written (its own seeded `Math.random`), copies them into the zone `l1007-rug-pile` (`lunden_rug_shag_<n>_vc`, the
  flat original's map times the tufts' vertex shade, two-sided; `lunden_rug_longpile_vc`, the plush's tint in its vertex
  colours) and adds `pile` to each rug's row (`shag`, `tall`, `lift` = `LONG_PILE.fiberHeight` in cm). `build_interaction.py`
  reads the meshes and `bind_piles` puts them, hidden and without collision, on the rug (attached, so they follow a moved
  rug); the shag's choices are `<rug>|shag/<choice>`, the imported shag material for Original and the rug's swatches times
  the vertex colour (`variations(..., vertex=True)`) for the others. Each rug's Lugg is a receiver row of its own after the
  rugs (catalogue `lugg`, no slot and no floor box); the living-room rug's textile row has the catalogue
  `matta|rug-longpile-bluegrey`, which adds the plush. `/möblera tyg Lång lugg` on an aimed rug moves to its Lugg row
  (`PileOf`); E saves `pile` with that row's own revision. `SetFabricOn` records every surface's shown choice
  (`FabricShown`, previews included) and calls `RenderPile`: the flat mesh, the shag in the shown textile or the plush
  shows, and when the long pile comes or goes `ReliftRug` moves the rug's top by `PileHeight` for the hand (the rug
  receiver's `RugAt` and the hand's `RugCentre`, `LiftRugTop`) and raises every floor piece that stood on the rug, with
  what stands on it (`RaisePiece`, the Follow steps), like `src/rearrange.js` `reconcileRugSupport`. As on the web this is
  local: the shared poses are not rewritten. Not ported: the web also re-lifts loose things lying on the rug itself.
- **Not yet.** With `replaceDetails` the web also drops a cushion's vertex colours under a pattern; Unreal's textured
  branch still multiplies them.
- **Tests.** `tools/unreal-engine/tests/test_furniture_upholstery.py` (RHI, isolated bridge folder) checks that every
  exported surface, the patio's included, is bound with all slots and choices, replays three surfaces and a patio one, ignores an older revision, previews,
  cancels and saves on the sofa, saves the double bed's duvet, checks that every curtain is bound on all its panels,
  previews, cancels and saves the living room's curtain through its pick box, and checks that no furnishing moved.
  `tools/fabric2860browser.cjs` photographs the web from the Unreal cameras. `test_furniture_fabric.py` step 6 covers the
  long pile (preview, cancel, E, a shared revision and a newer one back) and `tools/fabric2860pile.cjs` its web views.
  Results:
  [docs/verification/2860/](../verification/2860/README.md).

## Pilot camera references (#2246)

Use the [shared five-camera list](../../unreal/Lunden/Tests/views.json) when framing
the L1007 pilot in Unreal. The [web reference images and capture instructions](../verification/2246/README.md)
record the lighting, web-to-Unreal camera conversion and projection for each pair. The [packaged pilot measurements](../verification/2246/performance.md) cover both desktop resolutions with High and Epic settings.

## Build location (decision #2244)

**Decision (agent's recommendation, alternative 1; can be overturned in one sentence):** Unreal is built **locally
with scripts on the Windows development PC**; signing and publishing happen later in **GitHub Actions** (#2250).

- Why: GitHub-hosted Windows runners have 14 GB SSD — too little for the engine, project and Derived Data Cache.
  The repository is public, and a self-hosted runner on a public repository can be made to run code from other
  people's pull requests (booster-ai avoids it for the same reason). A cloud GPU VM costs money per hour and is not
  justified now.
- Security boundary: keep all signing keys and Azure credentials off the build PC. The local step retains the vendor signatures in the archive. A separate handoff to a draft release or artifact and signing/publication belong to #2248/#2250.
- Derived Data Cache: use the local Zen DDC on a fast disk outside the checkout. The default on Windows is
  `%LOCALAPPDATA%\UnrealEngine\Common\Zen\Data`. Set `UE-ZenDataPath` for a different local disk.
  [Epic documents the Zen data location and overrides](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-zen-storage-server-as-cooked-output-store-for-unreal-engine).
- Another Windows PC can take over by following the install steps above, cloning the repository, running
  `git config lfs.fetchexclude " "` (#2795: not `""`) + `git lfs pull` and `check-environment.ps1`.

#### Apartment and garage doors (#2328)

The 56 apartment leaves in the three stairwells (19 in A, 12 in B, 25 in C) use `CoreHouse.doors`, including the
dark entrance cells the web already builds behind them. Each floor has a separate interaction ID. The 37 storage
cages, 30 steel doors and two park doors select their actual `Garage.cageDoors` mesh instance. A park leaf moves
its separate glass pane with its frame. The two yellow gate caps use the actual positions of `GarageDoor.targets`.
All leaves and both buttons use the existing `BP_LundenSwingDoor` events, IDs and change counts.
The storage cages' wire mesh (walls and the 37 leaves) keeps `meshTexture()`'s 64 × 64 cut-out (`garage-cage-mesh`,
alpha mask 0.5, double-sided) through the export and the import; `tests/check_site_details.py` fails when it falls
back to an opaque or untextured material ([#2399 verification](../verification/2399/README.md)).

The `garage-control` actor counts the 25 seconds only while the overhead door is fully open. A visitor's feet inside
the opening reset the timer. A visitor or active car obstructing a closing gate makes it reverse at its current angle.
The #2357 vehicle builder can use the generated controller's `SetVehicleState(InOpening, WantsDoor, RequestOpen)` with
the route state from `src/car.js`. Its visible moving car supplies `inOpening()`. The route holds the timer while
`wantsDoor()` is true, asks to open when departing from the garage or the gate lies 0–90 m ahead, and clears all
three flags when it disappears. The vehicle itself belongs to #2357.

WSL checks on the complete export are `node tools/unreal-engine/tests/check-door-export.mjs` (with the web's Three
package) and `python3 tools/unreal-engine/tests/garage-rules.py`. The closed and open latch checks use web builder
positions and allow 1 cm and 1°. On Windows run a full `sync-import.ps1`. Register the three editor tests using
the existing temporary-copy convention in a local Windows checkout:

```powershell
$tests = 'test_interaction', 'test_exterior_route', 'test_facades'
foreach ($name in $tests) {
    Copy-Item "tools/unreal-engine/tests/$name.py" unreal/Lunden/Content/Python/
    .\tools\unreal-engine\run-tests.ps1 -Filter "Editor.Python.Lunden.$name"
    if ($LASTEXITCODE -ne 0) { throw "$name failed" }
}
```

This runs the native automation filters `Editor.Python.Lunden.test_interaction`, `Editor.Python.Lunden.test_exterior_route` and
`Editor.Python.Lunden.test_facades` on the composed world. The interaction test checks every leaf's two poses,
the listener event counts, both buttons through E, timeout, obstruction and the vehicle hook.

### Building a local Shipping archive

Use Windows Git to check out the intended commit with all Unreal LFS objects. Verify
`check-environment.ps1 -SkipToolchain` on that checkout. The stock Shipping cook uses the
prebuilt Epic target and needs the locked engine version. From Windows PowerShell run

```powershell
.\tools\unreal-engine\release.ps1 -Version 0.1.0 -Content 12 -OutputRoot D:\LundenBuilds
```

`-Version` is the app version and `-Content` is its accompanying content version
(nonnegative integer). The default output root is `%LOCALAPPDATA%\Lunden\Builds`.
The script checks for staged, modified and untracked files and runs the import gate
([Automatic export and import](#automatic-export-and-import-2305); `-SyncImport` brings a stale import up to date
first) before calling
`RunUAT.bat BuildCookRun` for a Win64 Shipping cook, stage, IoStore package and
archive. It uses the installed target with `-nocompileuat -nocompile -skipbuild`
and omits the locally customized bootstrap with `-nobootstrapexe`. The MCP and
toolset plugins are enabled for Editor, and AndroidFileServer stays disabled in
Editor. Shipping uses the plugins compiled into Epic's stock UnrealGame.
Changing the runtime plugin set makes UAT generate a temporary native target.
The script checks HEAD and worktree cleanliness again after UAT. Each invocation
creates a separate directory under the output root containing `BuildCookRun.log`
and `archive/Windows/`. The script passes that exact archive path to AutomationTool. UE can skip adding the
platform directory when an earlier component of the output path starts with Windows or Win64.
All invocations stage at the one fixed path
`<OutputRoot>\stage`, which the script empties before UAT; a named mutex lets only
one release build per PC run at a time (see [Pak repeatability](#pak-repeatability-2248)).
UAT can also use the engine's ordinary ignored
intermediate files in the project.

A completed archive contains the Shipping executable and `build-info.json` beside
the packaged `Lunden/` folder. The metadata contains `appVersion`, `contentVersion`,
the full Git `commit`, the actual `engineVersion`, the committed script blob ID
(`releaseScriptBlob`), completion time in UTC (`builtUtc`) and the verified
`runtime.path`, `runtime.sha256` and `runtime.publisher`. The archived
`Engine/Binaries/Win64/UnrealGame-Win64-Shipping.exe` must match the SHA-256
of the installed runtime and have a valid Epic Games Inc. Authenticode signature. A failed build
can leave files and its log in its own build directory. Hand off only a completed
archive. For #2248, build twice from one commit and compare the resulting program
and container files across the two archives.

**Verified end to end (#2244, 2026-11-20).** Two real `release.ps1` runs from the clean revision `c70a0bd2` in the
Windows clone (UE 5.8.4, content-only project) both exited 0 in 58 s and 31 s, each with its own build directory,
`BuildCookRun.log` and `build-info.json`. Both records hold the same `commit`, `engineVersion` 5.8.4,
`releaseScriptBlob` `d4164443` and runtime SHA-256 `E083AD2F…95953` (Epic Games Inc.); only `builtUtc` differs. Of the
26 archived files, 22 are byte-identical across the two runs, including every `.ucas`/`.utoc` container and all
executables. The other differences are `build-info.json` (time), UAT's two `Manifest_*UFSFiles_Win64.txt` (file
timestamps and order) and `Lunden-Windows.pak`. Extracting both paks with `UnrealPak -Extract` gives the same 1,730
files with identical SHA-256. The pak did not differ in entry order, as first assumed, but in its path-hash seed;
[Pak repeatability](#pak-repeatability-2248) has the cause and the fix.
With an untracked file in the checkout, the script stops with `Release requires a clean Git worktree` (exit 1) and
creates no build directory.

The Windows PowerShell execution policy on the build PC is unset (`Undefined` in every scope), which means the
Windows default `Restricted`. That refuses every `.ps1` started without an explicit policy. It is not Smart App
Control: the language mode is `FullLanguage`, and Code Integrity logged no script block. Start the scripts with
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File …`. That applies to the one process only and changes no
machine or user policy.

The [Windows build-script tests](../../.github/workflows/unreal-build-tools-tests.yml)
exercise the release wrapper against temporary Windows Git and UAT fixtures and
check the editor wrapper’s exit codes against synthetic Automation reports.
For the #2268 real stock-map cook on UE 5.8.4, BuildCookRun completed in 164 s.
It packaged the engine map `/Engine/Maps/Templates/OpenWorld`; the imported L1007
pilot and its zone comparisons are tracked in #2246/#2248. Both the installed
and archived Shipping game had SHA-256
`E083AD2F827B2FBAB8EB4E04D6D1D541BE3D42D4883AADDF26BAB3DF62195953`.
All 14 staged EXE/DLL files had valid Authenticode signatures. Six were signed by
Epic Games Inc., six by Microsoft Corporation, one by Microsoft Windows Publisher
and one by NVIDIA Corporation.

The runtime takes `..\..\..\Lunden\Lunden.uproject` as its first argument, as
in Epic's Windows bootstrap for content-only games. UE switches to the executable
directory on initialization. The stock cook stores `Lunden/Lunden.uproject` in
`Lunden/Content/Paks/Lunden-Windows.pak`, mounted at `../../../`.
From the archive root, the signed game ran headlessly for 46 s with that first
argument, `-UserDir=<fresh directory> -nullrhi -nosound -unattended`. The process
had 37 threads, accumulated 63 s of CPU time and created its configuration under
the supplied directory. Shipping ignores `-seconds=10`, so the test ended its own
headless process at the timeout. A normal user shutdown and a rendered pilot view
are separate tests.

#### Local playable L1007 pilot (#2246)

Use a separate Windows staging copy with its Git LFS game assets hydrated. Run
the #2245 web export and importer for `l1007` and `l1007-uteplats`, including
the persisted Nanite settings. Preserve the checked-in pilot map as the reusable
base. The following steps compose a writable copy with the first-person GameMode,
ten hinged doors, collision, street approach and patio. Use a short, space-free checkout and output path for the Unreal Python commandlet.

Set the following keys under `[/Script/EngineSettings.GameMapsSettings]` in the
staging copy's `unreal/Lunden/Config/DefaultEngine.ini`:

```ini
GameDefaultMap=/Game/Lunden/Maps/Pilot_L1007.Pilot_L1007
GlobalDefaultGameMode=/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C
```

From the staging repository root, select a fresh output directory, assemble the
playable map, and cook it with the installed Epic Win64 Shipping runtime:

```powershell
$project = (Resolve-Path unreal/Lunden/Lunden.uproject).Path
$measurements = (Resolve-Path unreal/Lunden/Import/measurements.json).Path.Replace('\', '/')
$build = "C:/LundenBuilds/Pilot-$([guid]::NewGuid().ToString('N'))"
New-Item -Type Directory $build | Out-Null
node tools/unreal-engine/pilot-scene.mjs $measurements "$build/scene.json"
if ($LASTEXITCODE) { throw "Pilot scene input failed" }
.\tools\unreal-engine\run-python.ps1 tools/unreal-engine/python/prepare_playable_pilot.py $measurements "$build/scene.json"
if ($LASTEXITCODE) { throw "Pilot preparation failed" }
$uat = "C:/Program Files/Epic Games/UE_5.8/Engine/Build/BatchFiles/RunUAT.bat"
& $uat BuildCookRun "-project=$project" -platform=Win64 -clientconfig=Shipping `
  -nocompileuat -nocompile -skipbuild -cook "-map=/Game/Lunden/Maps/Pilot_L1007" `
  "-AdditionalCookerOptions=-NullRHI -NoSplash -NoLogWindow -NoDialog" `
  -stage -pak -iostore -package -nodebuginfo -nobootstrapexe -archive `
  "-stagingdirectory=$build/stage" "-archivedirectory=$build/archive" -unattended -nop4 -utf8output
if ($LASTEXITCODE) { throw "Pilot cook failed" }
Copy-Item unreal/LocalPilot/* "$build/archive/Windows/"
Copy-Item unreal/Lunden/THIRD_PARTY_NOTICES.md "$build/archive/Windows/"
Rename-Item "$build/archive/Windows" "Lunden-L1007"
Compress-Archive "$build/archive/Lunden-L1007" "$build/Lunden-L1007-Win64.zip"
```

`LUNDEN_PLAYABLE_PILOT_OK` confirms that the saved map uses the player GameMode
and the door and patio streams after collision preparation. Extract the zip in
a fresh directory and double-click **Starta Lunden.cmd**. The stock executable
mounts the descriptor from the project pak, and writes its settings to
`Pilotdata` next to the start file. Check the signed runtime against the installed
engine before handing out a local test build.

### IoStore repeatability (#2248)

Two successful Windows Shipping cooks with Epic UE 5.8.4 (CL 58902052) used the same
stock OpenWorld level and Lunden material fixture. The second started from a fresh
project directory, with identical project descriptor, engine-version file, Config and
Content bytes. The SHA-256 over the sorted Config/Content file checksums followed by the descriptor and engine-version checksums was
`66adea0af851e638608b0a082442ab04ed6ed9bcd00bdc4b7e03efcb92f1d889`.
The source snapshot paired the 24d416d2 fixture with the content-only descriptor and
test from 4e1e8a4b. Both runs used the host's existing derived-data cache. UAT elapsed
time was 163.66 s and 59.66 s respectively.

| File in Lunden/Content/Paks | First cook (bytes) | Second cook (bytes) | SHA-256 |
| --- | ---: | ---: | --- |
| global.ucas | 3,330,560 | 3,330,560 | Identical |
| global.utoc | 806 | 806 | Identical |
| Lunden-Windows.pak | 11,226,745 | 11,226,745 | Different |
| Lunden-Windows.utoc | 216,347 | 216,347 | Different |
| Lunden-Windows.ucas | 223,615,936 | 223,619,008 | Different |

The stock game executable was byte-identical in both archives. This run did not
configure separate chunks. Matching source files and file sizes alone cannot identify
reusable downloads across independent cook directories. Hash final files individually.
The measurements do not isolate the cause of the differences.

#### Pak repeatability (#2248)

UnrealPak seeds the pak index's path-hash table with `FCrc::StrCrc32` of the lowercase
**full output `.pak` path** (`FPakFile::EncodePakEntriesIntoIndex` in
`Engine/Source/Runtime/PakFile/Private/PakFile.cpp`). It stores that seed in the primary index, so the
runtime reads any value. Before the fix, `release.ps1` staged every build in its own GUID directory. The two
#2244 paks from `c70a0bd2` had the same entry list, offsets, sizes, SHA-1 values and data in
`UnrealPak -List`. Only three byte ranges after the last entry differed: the seed and the path-hash index hash in the
primary index, 20,756 bytes of the path-hash index (1,730 × 12-byte hash entries) and the footer's index hash.
The stored seeds `0xe6fc0ff4` and `0x15851533` equal the CRC-32 of each run's staged pak path.

`release.ps1` now stages at `<OutputRoot>\stage` for every build. Two runs of commit `74dd7a82` in a fresh
Windows worktree (exit 0, 75 s and 33 s) gave the same `Lunden-Windows.pak` SHA-256
`bf2fdbc5e700fd2b9a4aacd7c8eefe7d441abf4408d439622859988865d0af8d` (11,226,745 bytes); all five containers
and 23 of the 26 archived files were identical. Only `build-info.json` and UAT's two `Manifest_*UFSFiles_Win64.txt`
differed, and `make-manifest.mjs` ignores all three. Keep the same `-OutputRoot` (the default
`%LOCALAPPDATA%\Lunden\Builds`) for successive releases. A different root changes the seed and re-sends the
roughly 11 MB chunk-0 pak, even when its content is unchanged.

Run `node tools/unreal-engine/compare-cooks.mjs FIRST_PAKS SECOND_PAKS` against each
archive's `Lunden/Content/Paks` directory. It streams each container and reports its
relative name, size and SHA-256. [Full five-file comparison](../verification/2248/stock-cooks.json).

With two independently assigned zones in a fixed project directory, the two clean baseline
cooks matched byte for byte across all 11 containers. Moving one actor in Zone A changed
its chunk 1 UCAS and UTOC and chunk 0's PAK (the embedded `AssetRegistry.bin` changed).
The other eight containers, including Zone B's entire chunk, remained identical. A client
running the original signed stock executable displayed the moved actor after replacing
those three files (11,224,531 bytes). [Two-zone experiment, images and all hashes](../verification/2248/zone-spike.md).

#### Verify published package files before promoting a manifest

After uploading immutable versioned assets, check the proposed manifest and its detached
signature locally against the public P-256 SPKI key embedded in the launcher. Run from
the repository root (Node.js 22 or later).

```sh
node tools/unreal-engine/verify-published.mjs --channel test \
  --manifest lunden-manifest-test.json --signature lunden-manifest-test.json.sig \
  --public-key manifest-public.pem
```

The verifier checks the signature over the exact manifest bytes, the
[v1 schema](../../shared/schema/release-manifest.schema.json), Windows install paths,
content ABI, launcher versions and the stock runtime inventory where applicable. It then
streams one anonymous GET per unique asset URL (including the launcher), follows CDN
redirects and checks the final byte count and SHA-256. Repeated URLs must agree on both.
A successful exit completes the local preflight. Use `--channel stable` for the stable manifest. HTTP loopback is supported
only on the test channel. Run the offline delivery fixture with
`node --test tools/unreal-engine/tests/verify-published.test.mjs`.

#### Sign a release manifest in Actions

The manifest key is an ECDSA P-256 pair (decision on #2248, 2026-11-20). The private key
was never written to disk. It exists only as the secret `LUNDEN_MANIFEST_PRIVATE_KEY` in
the protected `signing` environment, so it never reaches the build PC (#2244). The public
SPKI PEM is the repository variable `LUNDEN_MANIFEST_PUBLIC_KEY`. Launchers embed it, and
promotion verifies against it. A repository admin creates the pair once with
`tools/unreal-engine/create-manifest-key.sh`, which generates the key with `openssl` in shell memory and
pipes it straight into `gh secret set … --env signing`. Only the public key goes to `gh variable set`.
The script refuses if either value already exists. `--dry-run` checks access and
prints a throwaway public key without storing anything.

Upload `lunden-manifest-test.json` (or `lunden-manifest.json`) from `make-manifest.mjs` to the
versioned release, either as a draft or published without **Set as latest release**. Then run
**Sign an Unreal release manifest** ([workflow](../../.github/workflows/sign-manifest.yml)).
The `signing` environment only deploys from tags matching `v*`. A `workflow_dispatch` run
deploys from the ref it was started on, so the run must start from a `vMAJOR.MINOR.PATCH`
launcher tag whose commit contains the workflow. The release to sign is an input:

```sh
gh workflow run sign-manifest.yml --ref v0.2.1 -f tag=content-13 -f asset=lunden-manifest-test.json
```

The tag, release and asset names above are examples. Starting from a branch fails in the
unprivileged preflight job, before the environment is requested. Only tagged code ever sees
the key. The protected job has three steps:

1. `sign-manifest.mjs fetch`, with a token and no key, finds the single release with that tag
   (drafts included). It refuses the current latest release or an existing `.sig`, and
   downloads the manifest after checking its size and GitHub digest.
2. `sign-manifest.mjs sign`, with the key and no token, makes no network requests. It checks that
   the private key matches the public variable and signs the exact bytes as a 64-byte P1363
   signature. It keeps the signature only if the [verifier](../../tools/unreal-engine/verify-published.mjs)
   accepts it with the public key, schema and channel rules.
3. `sign-manifest.mjs upload`, with a token and no key, rechecks the release ID and the
   manifest asset (ID, size, digest and update time), verifies again and uploads
   `<asset>.sig`. It then downloads the uploaded asset and compares the bytes.

The workflow never changes latest. Promotion is still a separate step. The workflow
shares the promotion gate's concurrency group. To sign again, first delete the old `.sig`
asset deliberately. If the repository enables immutable releases, sign before publishing
the draft. Tests: `node --test tools/unreal-engine/tests/sign-manifest.test.mjs` (simulated
release API, throwaway in-memory keys) and `tools/unreal-engine/tests/create-manifest-key.test.mjs`
(fake `gh` on `PATH`; the private key reaches only its stdin). The Windows launcher test
workflow also runs `NodeSignedManifestTests`, so a Node-produced `.sig` must pass the C# reader.

**Rotation needs a launcher transition.** Each launcher embeds one public key (`Lunden.ManifestKey.pem`) at build time and
accepts only manifests signed by that key, including both self-update manifests and the cached `manifest.json` / `manifest.sig`
re-verified on every launch and rollback (`UpdateStore.VerifyInstalled`). `create-manifest-key.sh --rotate` replaces the secret and the variable together. The
old private key is gone, and promotion and the next launcher build immediately use the new
public key. Installed launchers then reject every new manifest and must be reinstalled from a
new installer that embeds the new key. A zero-reinstall transition therefore requires temporary dual-key support in a bridge launcher release (not just a single-key swap) and is deliberately deferred until a planned non-compromise rotation is scheduled; see [Post-release-1 key rotation, profile transition and pak signing](#post-release-1-key-rotation-profile-transition-and-pak-signing-2378). Treat a leaked private key as compromising
every installed launcher until users have replaced it.

#### Promote an existing release to latest

Publish the package files and signed channel manifest pairs under the versioned tag first,
with **Set as latest release** cleared. Sign changed manifests with the workflow above.
Stage [unchanged signed manifest pairs](../../tools/unreal-engine/manifests.md#carry-unchanged-channels-into-a-new-release-2511)
from the current latest release for channels that are not part of this update. In Actions,
select **Verify and promote a published Unreal release**, choose `main` and enter the
exact `app-vMAJOR.MINOR.PATCH` or `content-N` tag. The manually dispatched workflow uses the repository's `LUNDEN_MANIFEST_PUBLIC_KEY`
variable (the launcher's public SPKI key). The candidate must be a published full release.

GitHub maintains one global latest pointer. The workflow checks every manifest pair on
the candidate and preserves every channel present on the current latest release. A first
test-only release can carry `lunden-manifest-test.json` and its `.sig`; once stable and
test are both published, every promotion needs both signed pairs. Each manifest and
payload must be available through anonymous HTTPS. The gate verifies all signed manifests
before fetching payloads, then streams each distinct URL once per run. A shared URL must
have the same byte count and SHA-256 in every manifest that names it (#2512). On a
successful check, a separate job rechecks the release ID, the current latest ID and the
candidate's asset inventory, then
marks the verified release ID as latest. These promotions run one at a time. Keep versioned
assets immutable across the check and promotion, including any referenced from older tags.

Run `node --test tools/unreal-engine/tests/promote-release.test.mjs` for the simulated
release API and CDN cases. [Manual promotion workflow](../../.github/workflows/promote-unreal-release.yml).

## Phase B results (verified 2026-11-20)

These results describe the original native project before the content-only conversion (#2268). The checks ran in `C:\Users\Olof\Documents\lunden-unreal-engine` (i9-10900K, RTX 3080, 32 GB).

1. `check-environment.ps1` → `OK: the Unreal environment matches the project lock.` (exit 0; engine 5.8.4
   CL 58902052; VS Community 2022 and VS Build Tools 2022 17.14, MSVC 14.44.35207; SDK 10.0.22621 + 10.0.26100).
2. `build-editor.ps1` → `Result: Succeeded` (first build 74 s, 8 actions; UBT picked the Build Tools instance).
   `BuildSettingsVersion.Latest`/`EngineIncludeOrderVersion.Latest` resolve to `Unreal5_8` without UBT asking for a
   pin; they stay `Latest` because the engine lock already fixes the version.
3. `run-python.ps1 tools/unreal-engine/python/smoke_create_asset.py` → `LUNDEN_SMOKE_OK …; loaded fixture
   /Game/Lunden/Fixtures/M_LundenFixture.M_LundenFixture (2067 bytes) (engine 5.8.4-58902052+++UE5+Release-5.8)`,
   `Success - 0 error(s), 0 warning(s)`, exit 0. With the fixture replaced by its pointer text: exit 1 and
   `… is a Git LFS pointer, not the asset. In this checkout run: git config lfs.fetchexclude "" && git lfs pull` (since
   #2795 the message gives `" "` instead, which also works in Windows PowerShell 5.1).
4. `run-tests.ps1` → `Automation 'Lunden.': passed 1 (with warnings 0), failed 0, not run 0; editor exit code 0`,
   exit 0. A deliberately failing build of the test → `passed 0 …, failed 1 …; editor exit code 255`, exit 1; a
   filter without tests (`-Filter Lunden.NoSuchTest`) → no report, exit 1.
5. MCP: see [Claude Code and MCP](#claude-code-and-mcp).
6. Git LFS: `git lfs ls-files` lists `e89abbc8bc * unreal/Lunden/Content/Lunden/Fixtures/M_LundenFixture.uasset`;
   `git check-attr` shows `filter: lfs`, `diff: lfs`, `merge: lfs`, `text: unset`, `lockable: set`; the committed
   blob is the pointer (`size 2067`). WSL mirror behaviour: see [Where the Unreal checkout lives](#where-the-unreal-checkout-lives).
   Still open at integration: the first push with only `unreal/` changes must produce no Pages run
   (`gh run list --workflow pages.yml`), and `git lfs push` uploads the object (counts towards the LFS quota).

## Windows launcher (#2249)

The .NET 10 console launcher in `unreal/Launcher/` uses the proposed v1 manifest in #2248.
The signature is a sibling `.json.sig` file containing a 64-byte ECDSA P-256 signature
(IEEE P1363, SHA-256) over the exact UTF-8 manifest bytes. The launcher embeds the **public**
SPKI PEM and the publisher's stable signing identity (see [Publisher identity](#publisher-identity-2277)).
The publisher hashes binaries after signing. The launcher and project-owned executables and DLLs
must pass Windows Authenticode verification and match that identity. The stock engine
uses the separate embedded inventory described below. Every downloaded file must match the size
and SHA-256 in the signed manifest.

The [Windows launcher tests](../../.github/workflows/launcher-tests.yml) run on a
GitHub-hosted Windows runner when the launcher, its tests or the workflow changes
on `main`. The workflow can also be started manually. It runs the .NET 10 xUnit
suite, including Windows file locks and real Start-menu shortcut handling, and
native signature checks against temporary files. Run these tests
through Actions on development hosts protected by Smart App Control, which can
block unsigned test assemblies. The workflow only needs repository read access.

```sh
dotnet publish unreal/Launcher -c Release -r win-x64 --self-contained true \
  -p:PublishSingleFile=true -p:LundenManifestKey=/absolute/path/to/public.pem -o /path/to/build-output
```

A build without the public manifest key supports `--help` and declines updates.

Besides the update and the players' bridge the launcher runs small local bridges for the game's lifetime: shared drawings,
leaderboards, the changelog (`ChangelogBridge`), the fridge's issue post-its (`TodoBridge`, #2717; see
[The fridge's issue post-its](#the-fridges-issue-post-its-2717)), the real weather (`WeatherBridge`, #2608, also offline from its
cache; see [Lighting, sky and weather](#lighting-sky-and-weather-2283)) and the BIO's film choice (`CinemaBridge`, #2677;
see [The BIO's film choice](#the-bios-film-choice-2677)).

### The fridge's issue post-its (#2717)

The web puts the open issues of its published `data/todo.json` (written by `tools/todo.py` when the site is published) on
the fridge door: `src/todo.js` `loadTodo` (a missing priority counts as low, the text is the issue's `Lapp:` line or
`cleanTitle(title)`, bug or new from the title, high → medium → low and oldest first) and `buildTodoNotes` (at most
`TODO_NOTES.cols × rows` = 12 notes, with more issues the last becomes "+ N till …", each with its seeded tilt and offset).
The launcher's `TodoBridge` fetches the same `https://solwation.github.io/lunden-3d-apartment/data/todo.json`, keeps the
last good copy in the profile (`Todo/todo.json`) for an offline start, fetches again every 5 minutes while the game runs,
and writes the projected notes as a string table `todo.csv` into the directory of `-LundenTodoBridge=` (Source, Count,
Total, Stamp and per note `N`, `Text`, `Size` (one of three text sizes, estimated: the web measures and shrinks), `Kind`, `Progress`, `Color`, `X`/`Y` = its centre in the full 3 × 4 block in metres,
`Tilt`, `Url`). Without a download and without a copy there is no table and no notes, as the web with an empty list. A
table is written to a temporary file and moved over the old one, retried while the game has it open (#3046's Windows
race; `SharedFile.WriteAtomic`, which the changelog, cinema, report, boards, weather, furniture, drawing and player bridges use as well since #3093, and
whose `SharedFile.ReadAllBytes` counterpart reads the game's request files shared and retried). `tools/unreal-engine/todo-contract.mjs [--check]` runs the web's own `cleanTitle`,
`byPriority` and the guarded copy of the selection on fixed lists (the committed sample, 15 issues, titles that need
cleaning, none) and writes `todo-contract.json`; `TodoBridgeTests` compares `TodoBridge.Project` with it note for note
and runs the bridge against a loopback copy (fetch, refresh during a visit, offline with and without a copy, the replace
while a reader holds the file).

`build_todo_notes.py` (after `build_interaction.py`, generated content) puts `BP_LundenTodoNotes` on the fridge door of
the L1007 interaction level, attached to the door pivot so the notes swing with it: its top `TODO_NOTES.top` above the
door's foot, its hinge side `TODO_NOTES.fromHinge` from the hinge, on the door's front, from the export's storage row
`kylskåpet`; with fewer than three columns the notes stay at the hinge side as on the web. Its `WidgetComponent` draws
`WBP_LundenTodoDoor` (2000 px per metre; paper colour, tilt, `#n`, the text in the table's size, "✓ pågår", ● for a bug and ★
for something new). It imports the table every second and redraws when its `Stamp` changes, so a publication during a
visit reaches the door. E on the notes (a pick box that is on only while there are notes; otherwise E opens the fridge as
before) opens `WBP_LundenTodoList`: the same notes in the same order as buttons that open the issue on GitHub
(`LaunchURL`), the source ("Publicerade ärenden" or "Senast hämtade ärenden") and the number of open issues; Stäng or
Escape give the game back. The web has no reading view (its notes are only a teaser, #431); the list is the Windows way
to read them up close. `tests/test_todo_notes.py` (-WithRhi, `run-tests.ps1 -ExtraArgs "-LundenTodoBridge=<dir>"` with the
tables `TodoBridgeTests.WritesTheGameFixture` writes) checks no table, a table arriving during the visit, a publication
while the list is open, the links, Stäng and walking, and the door emptying without a table; `tests/todo-web.cjs` takes
the web's pictures of the same lists. Not ported: keeping taped drawings clear of the notes (the web's `posters.js`
`reserved` area, like the changelog note's `overNote`), the web's handwriting font and paper curl.

### The BIO's film choice (#2677)

The web's BIO (`src/playroomdevices.js`, `src/cinemaposters.js`, `src/cinemaplayer.js`) asks the Worker for the day's posters
(`GET /cinema/posters`) and searches (`GET /youtube-search`). The stock runtime has no Blueprint HTTP or JSON, so
`BP_LundenCinema` writes a request table (`cinema-<id>.csv`, Packet `posters`, `search\t<text>` or `film\t<id>`) into the
directory of `-LundenCinemaBridge=` and the launcher's `CinemaBridge` answers with `result-<id>.csv` (Kind, Packet `ok`/`no`,
the web's Swedish Message, Count and rows `I<n>` = id, title, channel, thumbnail file, poster lines). Titles and channels are
cleaned as `cinemaposters.js` does (control characters and emoji out, at most 120/80 characters); unlike the web's search
list, YouTube's HTML entities (`&quot;`) are decoded. Thumbnails come only from `i.ytimg.com` (hqdefault for posters and the
screen, mqdefault for results) and are read with `ImportFileAsTexture2D`. The launcher wraps a poster's title into at most
three lines of 16 characters (world text cannot wrap; the web measures its canvas).

- **Posters.** Entering the BIO (the exported salon box) asks once per visit until a list has come; never at start-up.
  Each face is the web's own canvas: the generic "Snart på bion" poster, or the film poster's frame with the thumbnail
  cropped as `film()` does under the baked overlay ("NU PÅ BION", fade, gold border), and the title and channel as world
  text. E on a film poster chooses its film; a generic poster does nothing.
- **Screen.** At rest the screen is the web's `drawIdle` canvas ("BION / Vad vill du se?"). E on it opens
  `WBP_LundenCinema` (Bion, Tillbaka till rummet, Vad vill du se?, the search box, Sök, the four suggestions, eight
  results with picture and "title · channel", status). It asks for "animerad kortfilm" as "Förslag för filmkvällen" at
  once, as the web does. Enter searches, Escape or Tillbaka till rummet closes; a picked result closes it too.
- **A chosen film** (poster, result, or a YouTube link or id typed in the search) is checked by the launcher with YouTube's
  public oEmbed: 200 shows its picture 16:9 in the middle of the wide screen with its title under it; 401/403 and
  400/404 show the web's YouTube errors ("Ägaren tillåter inte …", "Filmen saknas eller är privat. Välj en annan film.")
  on a dark screen and in an open dialog. The web learns the same from its embedded player's error codes. Without the
  launcher (an editor run) the posters stay generic and the dialog says "Filmsökningen är inte tillgänglig just nu.".
- **Not here:** playing the film itself (see the shared film below). The screen, posters and dialog never block walking: the
  use boxes only answer visibility traces.
- **Checks.** `dotnet test unreal/Launcher.Tests --filter CinemaBridge` (loopback fixture; `LUNDEN_TEST_CINEMA_LIVE=1` adds the
  live hosts), `node --test tools/unreal-engine/tests/cinema-export.test.mjs`, and the PIE test: start the bridge with
  `LUNDEN_TEST_CINEMA_SERVE=%TEMP%\cinema2677-bridge.txt dotnet test unreal\Launcher.Tests --filter ServesAPieRun`, copy
  `test_cinema.py` into `Content/Python`, run `run-tests.ps1 -Filter Editor.Python.Lunden.test_cinema -WithRhi`, then create
  `%TEMP%\cinema2677-bridge.txt.done`. Results: [docs/verification/2677/](../verification/2677/README.md).

### The BIO's shared film (#2678)

The web shares the BIO through the room's `cinema` messages (`cloudflare/cinema.js`, `src/cinemaplayer.js`): one player
controls at a time, the room keeps `{q, owner, name, video, playing, position, at}` and sends it to everyone in the
playroom, also to a late or reconnecting one. `SharedCinema` (hooked into `SharedRoom` by one-liners) carries it:

- **Game → room.** `shared\tci\t<k>\t<q>[\t<v|p>]` for claim, release, get, select (an 11-character id), play, pause
  (position), seek and stop becomes the room's own JSON; anything else is dropped.
- **Room → game.** The `peers.csv` Shared rows carry `cinema q owner video playing position name` (owner 0 nobody, 1 us,
  2 another player; the position runs on while playing) and an event `cin <why>` for the room's refusal. Home screens
  (`screen`, #2354/#2688) are not the BIO and are skipped.
- **Game.** `BP_LundenCinema` reads them every tick through `BPC_LundenSharedRoom`. E on the screen asks for control
  (the web's `wantsControl`); the dialog's Spela / Pausa / ‹ 10 s / 10 s › / Stäng av are enabled only in control and
  its status says who controls. A checked film of our own claims control first and is then selected; while another
  player controls, a poster or result only says "Någon annan styr skärmen just nu." and the screen keeps their film.
  Closing the dialog releases control. The screen shows the room's film picture and "Spelar/Pausad m:ss · <name> styr";
  an unavailable film shows the web's YouTube error. The room's refusals show the web's Swedish texts.
- **Not played:** the film's moving picture and sound. The stock runtime has no web view or YouTube player, so the
  screen shows the film's picture, title, state and time; see [Film playback](#film-playback-the-picture-stays-3020).
- **Checks.** `dotnet test unreal/Launcher.Tests --filter Cinema` (with `THREE_DIR` pointing at a `three` package):
  commands, the rows against `tools/unreal-engine/wire/cinema-shared.json`, and a live test against `cloudflare/dev.mjs`
  where the web's own CinemaPlayer chooses, the game claims and pauses, control changes hands, the game is refused,
  a late joiner and a reconnect get the same state and no revision repeats. The PIE test `test_cinema_shared.py` writes
  the fixture's rows as the launcher would and needs the film bridge as above. Results:
  [docs/verification/2678/](../verification/2678/README.md).

### Film playback: the picture stays (#3020)

**Decision (2026-12-19):** the BIO's screen and the home TVs keep showing the chosen film's picture, title, the room's
time position, playing or paused, and who controls (#2677, #2678, #2688), not the moving film. The web plays the film in
YouTube's embedded IFrame player; Unreal's only way to do the same in the game is a web view, and that does not fit the
content-only stock runtime:

| Point | Finding (UE 5.8.4, `C:\Users\olw\Epic Games\UE_5.8`) |
| --- | --- |
| Plugin | The Web Browser widget (`Engine/Plugins/Runtime/WebBrowserWidget`, on top of the engine's `WebBrowser` module and CEF 128) has `"EnabledByDefault": false`; the project enables only Python, editor scripting, MCP and the default `AndroidFileServer`. |
| Stock runtime | Epic's `UnrealGame-Win64-Shipping.exe` is built without it: its receipt lists no CEF3 dependency and the executable contains no `WebBrowser` or `libcef` symbol names. The editor has `UnrealEditor-WebBrowserWidget.dll`, so a widget would work in PIE and fail only in the packaged game. |
| Code build | UnrealBuildTool treats a content-only project that enables a non-default code plugin as a code project (`NativeProjects.cs` `RequiresTempTargetForCodePlugin`: "WebBrowserWidget plugin is enabled"), so `release.ps1` / `release-linux.py` with `-nocompile -skipbuild` could no longer use the stock runtime. A custom `UnrealGame` target needs Visual Studio and a Linux toolchain on the build PCs and its own signing under `publisher-identity.json`. |
| Launcher | `StockRuntime.cs` accepts only the pinned Epic files of `Unreal-5.8.4-win64.json` and rejects any other program file outside `Lunden/` ("Okänd programfil i Unreal-paketet"), so `libcef.dll` and its helpers would need a new reviewed inventory. |
| Size | `Engine/Binaries/ThirdParty/CEF3/Win64` is 334 MB unpacked (`libcef.dll`, the Chromium `.pak` and ICU data, SwiftShader, ANGLE); Linux needs its own CEF build, which this Windows engine install has only as libraries. |
| Performance | An off-screen Chromium per visible screen (the BIO and up to three home TVs) decodes video on the CPU and copies each frame into a texture, beside the game's own rendering. |
| Licence | CEF and Chromium are BSD-style and Epic ships them with the engine; YouTube allows its IFrame player in apps when it is shown unmodified, so the embed itself is allowed. Fetching the stream directly (for the stock Media Framework, which the runtime does have) is against YouTube's terms and is not an option. |

The licence allows a web view; the cost is the architecture. Playing the film means leaving the stock runtime for a
compiled game target, the same step that the [pak signing decision](#pak-signing-decision-keep-benablepaksigning-off-2378)
names as its own trigger. **Revisit** when Lunden moves to a custom C++ Shipping target for another reason: then enable
`WebBrowserWidget`, put a `WebBrowser` widget on the screen's `WidgetComponent` that loads the web's own embed
(the IFrame player on `youtube-nocookie.com`, `src/cinemaplayer.js`) at the room's position and follows its revisions, and measure it on
the target hardware before shipping. Until then the picture is enough: every viewer sees which film runs, where it is in
time and who controls, and the room's state stays the same as the web players'.

### Publisher identity (#2277)

Azure Artifact Signing issues a new **leaf certificate every 72 hours**, and Microsoft rotates the
issuing CA as well. Pinning a leaf (the earlier `LUNDEN_SIGNER_SHA256`) would make every release
signed after the next rotation fail its own packaging check, and installed launchers would reject
the next update. The launcher therefore trusts the stable identity in the reviewed
[`unreal/Launcher/publisher-identity.json`](../../unreal/Launcher/publisher-identity.json), compiled in
as an embedded resource like the Unreal inventory. A file from the project is accepted only when:

1. Windows `WinVerifyTrust` (Authenticode policy, revocation checked except for the root) returns success;
2. the verified signature carries a timestamp countersignature (RFC 3161), which keeps it valid after the leaf expires;
3. the leaf's subject has exactly one CN equal to `commonName` and exactly one O equal to `organization`;
4. the leaf has the code-signing usage `1.3.6.1.5.5.7.3.3` and the certificate profile's durable identity usage `identityKeyUsage`;
5. the chain Windows built ends at the self-signed root whose certificate SHA-256 is `rootSha256`.

Intermediates are not pinned: they changed between two signings nine days apart. No leaf is pinned;
the protected build record only documents which leaf signed (`signer.leafCertificateSha256`).
`SignerIdentity.cs` implements the check, `Authenticode.cs` reads the chain and timestamp from the same
successful `WinVerifyTrust` call. Reviewed vendor images (below) still pin their exact leaf, because
their bytes, and therefore their signatures, never change.

Observed public certificate data, read on 2026-11-21 from the embedded signatures of booster-ai's
`BoosterAI-Setup-*-win-x64.exe` (same Artifact Signing account and profile as Lunden, #2250). The
three files verified as `Valid` in Windows and were accepted by the launcher's `Authenticode.Verify`
with the identity above; the two expired leaves remain valid through their timestamps.

| Release | Leaf SHA-256 | Leaf validity (UTC) | Issuing CA |
| --- | --- | --- | --- |
| [v0.37.0](https://github.com/solwation/booster-ai/releases/tag/v0.37.0) | `2E11C3B36800FA93CA3EE62D96992381364BB246329178D1E4AB72E78EF70872` | 2026-11-10 04:28:42 → 11-13 04:28:42 | Microsoft ID Verified CS AOC CA 03 |
| [v0.38.2](https://github.com/solwation/booster-ai/releases/tag/v0.38.2) | `BB4A7A9313A522A94CBEA314FAE4F1CF68D3E7D28A1ACDD22F321278155DFAEE` | 2026-11-15 04:26:37 → 11-18 04:26:37 | Microsoft ID Verified CS AOC CA 03 |
| [v0.39.0](https://github.com/solwation/booster-ai/releases/tag/v0.39.0) | `A4B57A9FB4ECE5F088E2A8FE84871CF7958E5F33470DE45760222B0113A3AFE8` | 2026-11-19 04:29:09 → 11-22 04:29:09 | Microsoft ID Verified CS EOC CA 04 |

Identical in all three:

- Subject `CN=Svep Design Center AB, O=Svep Design Center AB, L=Lund, S=Skåne, C=SE`. The identity
  pins CN and O; locality fields are not part of the check.
- Leaf EKUs `1.3.6.1.4.1.311.97.1.0` (Artifact Signing public trust, shared by all customers),
  `1.3.6.1.5.5.7.3.3` (code signing) and `1.3.6.1.4.1.311.97.113607477.134038250.983402513.388203704`,
  the certificate profile's durable identity EKU. Microsoft's
  [certificate management](https://learn.microsoft.com/azure/artifact-signing/concept-certificate-management)
  documentation states that leaves are renewed daily and valid for 72 hours, that pinning a key or
  thumbprint is not durable, and that every certificate issued from the same certificate profile
  carries the same profile EKU for the profile's lifetime. A deleted and recreated profile gets a new one.
- Intermediate *Microsoft ID Verified Code Signing PCA 2021* (SHA-256
  `3D29798CC5D3F0644A7E0DC9CB1CADE523EA5EC83B335109B605BFEAA7D5F5C1`), below it the issuing CA shown above.
  *AOC CA 03* has SHA-256 `ACAA07D57D4274B290D86C156AA0D6C5633E3CD92D43751E6A0F797C5B2DFF4D`,
  *EOC CA 04* `BC309555FA42C563B8EEBFB7117695C6BAE89E4BA19C03CB721979A563A60929`.
- Root *Microsoft Identity Verification Root Certificate Authority 2020*, SHA-256
  `5367F20C7ADE0E2BCA790915056D086B720C33C1FA2A2661ACF787E3292E1270` (valid until 2045-04-16).
  The same page notes that the Artifact Signing CAs are leaving the CCADB but remain on the Windows
  Platform Trust List; the launcher relies only on Windows trust.
- Timestamp by *Microsoft Public RSA Time Stamping Authority* (RFC 3161, `1.3.6.1.4.1.311.3.3.1`).

The launcher tests keep these public chains in
[`Fixtures/artifact-signing-chains.pem`](../../unreal/Launcher.Tests/Fixtures/artifact-signing-chains.pem)
and check that both leaves match the identity, alongside generated chains for rejection cases (another
CN or O, the same names under another root, a missing identity usage, a missing timestamp, a broken chain).
To read the identity of a signed file on Windows (checksum, `Valid`, embedded signature and timestamp
are required; add `-ExpectedSubject`, `-ExpectedOrganization`, `-ExpectedRootSha256` and
`-ExpectedIdentityKeyUsage` to require one):

```powershell
./tools/unreal-engine/get-signer-identity.ps1 -Path ./BoosterAI-Setup-0.39.0-win-x64.exe -ExpectedFileSha256 8a3a68b5672163d45fce48bda7aa72047672dc43626c0f13ad4cfb33aae2c442
```

**Rotation.** A new leaf or a new Microsoft issuing CA within the same certificate profile needs no
change and no migration. Changing the identity does: another or recreated certificate profile (new
profile EKU), another subject name after a new identity validation, or another root.
Because `SignerIdentity.Compiled`, `SelfUpdate`, `launcher-release-inputs.mjs` and `package-signed-launcher.ps1`
currently enforce one single `publisher-identity.json` across both the build artifact and both sides of a launcher
self-update, moving installed launchers without reinstalling requires a temporary dual-identity bridge release first
(trusting both old and new identities while signed by the old profile, before switching `signing` to the new profile).
That dual-identity machinery is deliberately deferred until a profile or identity change is actually planned; see
[Post-release-1 key rotation, profile transition and pak signing](#post-release-1-key-rotation-profile-transition-and-pak-signing-2378).
No Lunden launcher had been released before #2277 (no `v*` tag or release existed on 2026-11-21), so no installed launcher
pins a leaf.

- Start-menu installation by #2250 places `Lunden.exe` in `%LOCALAPPDATA%\Programs\Lunden\`.
  `--channel test` uses a separate `Lunden-Test` installation and user directory and requests
  `lunden-manifest-test.json`. `--manifest <file-or-url> --dry-run` lists the files and bytes
  the manifest requires. Production URLs use HTTPS. The test channel also accepts loopback HTTP.
- `state.json` identifies a complete app/content pair in `versions/<id>/game/`; unchanged files
  are copied into a new tree. Each version stores its signed manifest beside the game tree.
  Partial downloads in `staging/` resume with HTTP Range. A transient transfer failure gets one
  automatic retry. The active pair changes with one state-file replacement after verification.
  The last successful pair is retained. Older generated versions are pruned on launch while the
  game is stopped. A version containing a project-local `Saved` directory is retained.
- The launcher verifies installed bytes and the cached manifest before offline play. The shipping
  executable starts in its complete package tree with `-UserDir=%LOCALAPPDATA%\Lunden` (or
  `Lunden-Test`). An immediate nonzero exit within eight seconds on the new version triggers
  rollback when a previous installation exists. Both supported layouts start from the archive
  root. Legacy manifests retain `Lunden/Binaries/Win64/Lunden-Win64-Shipping.exe`. Content-only
  manifests select `Engine/Binaries/Win64/UnrealGame-Win64-Shipping.exe` and pass
  `..\..\..\Lunden\Lunden.uproject` as the first argument, followed by `-UserDir`. The game
  mounts its project descriptor from the pak. `Lunden.exe --offline` skips the network.
  Uninstallation and pruning guard both executable names and identify a running game by its
  full path inside the current channel's installation.
- A minimum launcher upgrade starts a verified copy of the current launcher as a helper. It
  waits for the parent to exit, acquires the installation lock, rechecks the signed replacement
  and swaps it into place. If starting the replacement fails, it restores the previous verified
  executable and starts it offline. The installed channel and manifest override survive restart.

**Content-only Windows runtime.** The launcher's
[UE 5.8.4 inventory](../../unreal/Launcher/Unreal-5.8.4-win64.json) names all 14 approved vendor
images by case-sensitive archive path, full-file SHA-256, signing method and leaf certificate
SHA-256. Each must appear in `app.files`. A stock update checks all 14 before activation, even
when reusing staged or already installed bytes. Thirteen use embedded publisher signatures.
Microsoft's `DirectML.dll` requires a trusted catalog installed on the target Windows machine, the
bound file member and a Windows component signer for that catalog (below). A missing, untrusted or
non-Windows catalog prevents activation and preserves the prior installation. Every offline launch rechecks the signed
manifest, inventory and actual installed bytes. The launcher's publisher pin continues to apply
to project-owned images in `Lunden/` through the stable publisher identity. An unknown engine executable or DLL rejects the stock update.

**Catalog signer policy (#3131).** Microsoft re-signs installed Windows catalogs when Windows or
Defender updates them. On 2026-12-15 `wd_mpextdeps.cat`, which lists `DirectML.dll`, moved from the
reviewed leaf `Microsoft Windows Publisher` (SHA-256 `27FF1E76…2CBC38`, the inventory's `fingerprint`)
to `Microsoft Windows` (`4378D84D…835D041`) under Windows Production PCA 2023; the DLL's bytes were
unchanged, and the exact-leaf check stopped every Windows update. `CatalogSignature.CheckSigner` now
accepts the chain WinVerifyTrust validated for the catalog when either its leaf equals the inventory
fingerprint, or the chain is linked subject-to-issuer, ends in a self-issued root whose SHA-256 is a
compiled Microsoft root (Microsoft Root Certificate Authority 2010 `DF545BF9…6F3C163E`, which anchors
Windows Production PCA 2011 and 2023, or 2011 `847DF6A7…07ED7C61`) and the leaf carries the Windows
System Component Verification usage `1.3.6.1.4.1.311.10.3.6`. That usage is issued only for Windows'
own components, so an ordinary Microsoft product signature (for example `dotnet.exe`, Code Signing
PCA 2024 under the 2011 root) and any chain under another root are still rejected. Security still rests
on the full-file SHA-256 in the compiled inventory and the signed manifest; the catalog only proves
that Windows itself vouches for those bytes, and only catalogs installed in the system catalog
database are enumerated. A new Microsoft root would need a new launcher. Tests:
`CatalogSignatureTests` (the real re-signed chain in `Fixtures/windows-catalog-chains.pem` accepted
with the old pin, the exact-pin path, a Microsoft product leaf without the usage, a self-made
"Microsoft" root with the usage, another publisher's chain and a broken chain rejected) and
`Test-Authenticode.ps1` on Windows (an installed catalog member accepted without its exact leaf; absent
and altered members rejected). The real `27FF…` leaf no longer occurs in any catalog on SOLWATION-W11,
so the exact-pin path is tested with a generated leaf.

**Delivering a launcher fix to installed launchers.** `Program.Main` compares the signed manifest's
`app.minLauncher` with its own version and self-updates *before* `UpdateStore.Apply` runs
`StockRuntime.Validate` and the per-file vendor checks, and offline play (`VerifyInstalled`) does not
repeat the catalog check. A trust-policy fix in the launcher therefore reaches existing installs with a
new signed `vM.m.p` launcher and a stable manifest whose `launcher` is that release and whose
`app.minLauncher` is raised to it; no new installer is needed.

For an engine update, validate the replacement vendor bytes and signatures independently, review
the inventory and deliver it in a signed launcher first. Raise the manifest's `app.minLauncher`
to that launcher's released version. Retain any approved previous-generation inventory needed for
offline rollback. The original launcher only parses legacy layouts: to migrate existing installations,
publish a signed transition manifest in the legacy layout requiring the new launcher, or use a verified
new installer. A manifest alone cannot change the embedded trust policy.

The real stock archive matched all 14 inventoried PE paths and full-file SHA-256 digests. Its pak
contained the mounted project and the archive had no loose project descriptor. A Windows smoke
launch of the signed Epic executable from the archive root stayed responsive for 45 seconds,
loaded the staged DLLs and created `Saved` below the isolated `-UserDir`. This direct test did
not exercise a signed Lunden update. The target machine must also be able to verify the DirectML
catalog during first installation or update.

**Verification on 2026-11-20.** The isolated loopback fixture covered changed-file-only updates,
interruption and resumption, incompatible ABI, signature/publisher/hash rejection, interrupted
state writes, early failure and offline rollback with preserved fixture user data. A real CLI
dry run read a locally signed test manifest, listed two files totalling six bytes, wrote no
installation state and rejected an edited manifest. The win-x64 self-contained cross-build produced
a PE32+ console executable. Four native Windows checks passed for correct, wrong-publisher,
unsigned and modified signatures. Application Control blocked execution of the unsigned process
fixture on the Windows host, so the Windows file-lock and full helper/restart tests still need an
approved signed build or CI environment. The release-manifest generator, test-channel publishing,
actual IoStore mounting, UE 5.8 user-data location, quick-crash threshold and real signed
N-to-N+1/offline pilot remain to be verified with #2246, #2248 and #2250.

### Crash reports from the launcher (#2360, #2711)

When the game process ends with a nonzero exit code, the Windows launcher (`CrashReports.cs`) sends one report to the
Worker's verified `unreal-windows` contract on `/crash` (`cloudflare/crash.js` `nativeReport`). It sends exactly six
fields: `client`, `typ: "fel"`, `kind`, `build` (the installed app version), a fresh random 32-hex `sig` per event and
`uptimeSec`. The `kind` is `startup-exit` within the launcher's first-start window (8 s) and `game-exit` after it.
Nothing else leaves the computer: no exit code, name, player id, log, file path, dump, hardware or free text. The request
is `text/plain` without a User-Agent or cookies.

- **Consent path (decided in #2711, overturnable).** The Windows privacy text before Play gives clear notice of exactly
  these fields. Reports are on by default, like the web's anonymised crash reports. `--offline` never sends: the
  report waits in `%LOCALAPPDATA%\Lunden[-Test]\crash-reports.json` until an online start. `--no-crash-reports` neither
  keeps nor sends a report. Linux launchers do not report, because the contract is Windows-only. A clean exit (0)
  sends nothing.
- **Delivery.** The launcher sends once right after the game ends. Earlier waiting reports go out at start, beside
  the update check, with their original `sig`, so the Worker counts a retry once (`dup: true`). A report the receiver
  refuses as invalid (400 or 413) is dropped. One it cannot take now (unreachable, timeout, 429 or 5xx) waits, for at
  most 5 attempts (an online start and the game's end each count as one). At most 5 reports wait at a time, the newest kept.
- **Test Worker.** `--worker http://127.0.0.1:PORT/` (test channel, loopback http only) points every Worker route
  (room, drawings, boards, cinema, crash) at a local `cloudflare/dev.mjs`, so tests never reach the production Worker.
- **Tests.** `unreal/Launcher.Tests/CrashReportsTests.cs` checks the exit classification and the exact field list.
  It checks retries with the same `sig` through unreachable and 503 answers, dropping a 400, the attempt and queue
  limits, and the headers. A live test against `cloudflare/dev.mjs` checks the stored fields, the duplicate and the
  public `Windows Unreal` view without `sig`. `tools/unreal-engine/tests/crash-launcher-e2e.mjs` (Windows) runs a
  launcher built from the checkout against the installed test-channel game. The game is ended normally, at start, after
  play, with `--offline`, with the receiver down and with `--no-crash-reports`. `crash-receipt-proxy.mjs` records
  every POST byte for byte. Results: [#2711 verification](../verification/2711/README.md).

### Authorised manual report from the game (#2360, #2712)

The pause/start menu's **Felanmälan** opens `WBP_LundenReport` (`tools/unreal-engine/python/build_report.py`, the
`Report` row in `ui-extensions.json`). It ports the web's admin report (`src/adminreports.js`) to the ordinary Windows
controls and uses the same separate receiver (`cloudflare/reports.js`), so the agent import (`docs/development/report-import.md`)
sees the game's reports like the web's.

- **Sign-in.** The player types the admin code (the private game code) in a password field and chooses Logga in. The
  game writes it once into a request file for the launcher's `ReportBridge` (`unreal/Launcher/ReportBridge.cs`,
  `-LundenReportBridge=`), clears the field and empties its string table. The launcher reads and deletes the request at
  once, normalises the code like the web (`normalizeCode`) and posts it to `/report-session`. The session token (one
  hour) stays in the launcher process; the game only learns "in" or "out". A wrong code shows "Inloggningen
  misslyckades." and an expired or refused session signs the dialog out.
- **Report.** The text (1–4000 characters), the player's shown name and, when "Bifoga skärmbild av spelvyn" is ticked, one
  screenshot go to `PUT /reports/<uuid>` with the session as bearer. The screenshot is a one-shot scene capture from the
  player's camera without menus, 1280 × 720, written by the game as a JPEG beside the request (quality 60, a *guess*
  that keeps it under the receiver's 200 KiB). The launcher checks it against the receiver's JPEG rules and sends it as
  the web's `image` field. The web's own photo uploads (`photos`) are not part of the Windows dialog.
- **Retry.** A failed send keeps the text; sending the same text and picture choice again keeps the report id (and the
  picture), so the receiver stores it once (`200` for the identical retry). Changed text or picture choice is a new report.
- **Origin.** The receiver only accepts writes that name an allowed `Origin` (its browser CSRF guard). The launcher
  names the web's origin `https://solwation.github.io`; the session token is the actual authorisation.
- **Offline.** Without a bridge (`--offline`, or the game started without the launcher) the dialog only says that
  reporting is not available. `--worker http://127.0.0.1:PORT/` (test channel) also points the report bridge at a local
  `cloudflare/dev.mjs`.
- **Tests.** `unreal/Launcher.Tests/ReportBridgeTests.cs` runs the bridge against `cloudflare/dev.mjs` with a test
  session secret: a refused code, a send without a session, a report whose first reply is lost and its retry, a report
  with a test JPEG, a forged session, Logga ut, and the admin read (`GET /reports`) of exactly what was stored, which is
  refused without the admin token. With `LUNDEN_TEST_PRIVATE_CODE` it signs in with the real code (never stored). The
  opt-in `ServesTheGameDialogInPie` serves `tools/unreal-engine/tests/test_report.py`, which drives the real dialog in
  paused PIE through the same steps and saves the dialog pictures. Results: [#2712 verification](../verification/2712/README.md).

### Per-user setup and removal (#2250)

The self-contained launcher also handles setup. The distribution filename
`Kv-Lunden-Unreal-L1007-Setup-<version>-win-x64.exe` (`Lunden-Setup-…` up to 0.1.2) selects installation mode. It contains the launcher;
the first game start downloads the verified packages described above.

**Player-facing name and icon (#2415).** From launcher 0.1.3 the Start menu shortcut, the Apps list entry and the
setup text say **Kv. Lunden Unreal L1007** (`SetupLayout.ProductName`; the test channel adds " (test)"), and
`Lunden.exe` carries `unreal/Launcher/Lunden.ico` (the web app icon, `icons/icon-512.png`, at 16–256 px) and that name
as product and file description. The setup filename comes from `setupName()` in
`tools/unreal-engine/launcher-release-inputs.mjs`, which the packaging, manifest, notes and download tools share.
`Lunden.exe`, the install folder `%LOCALAPPDATA%\Programs\Lunden`, the user folder and the registry key keep the old name, so
saves and updates need no migration. An installation from an older launcher still has `Lunden.lnk`; the installed
launcher renames it (and rewrites the Apps entry) on its next start, and uninstalling removes either name.

**Windows game window identity (#2417).** `Config/Windows/WindowsGame.ini` supplies the display title
**Kv. Lunden Unreal L1007**. After selecting and launching the verified game, the Windows launcher applies its own
large and small icons to the owned `UnrealWindow`. It checks for the stock engine restoring its small icon when
returning from fullscreen and keeps both icon handles alive while the game runs. The Epic binary keeps its
original embedded resources and signature. The [native HWND verification](../verification/2417/README.md) records
both icon sizes, the title and the signed binaries. Explorer taskbar pinning is a separate check.

**Dialogs instead of a console (#2420).** `Lunden.exe` is a GUI-subsystem program (`OutputType` WinExe,
`app.manifest`: Common Controls 6, per-monitor DPI, `asInvoker` so the "...-Setup-..." name never triggers installer
detection). `Ui.Init` decides the mode: with redirected output (scripts, tests, WSL) it writes as before; from a terminal
it attaches to that console; otherwise text goes to `%LOCALAPPDATA%\Lunden\launcher.log` (one run). Dialogs are native
task dialogs (`TaskDialog.cs`, no UI framework, so the Linux `win-x64` build is unchanged) and appear unless the output is
redirected or the command is `--dry-run`, `--help`, `--quiet` or `--dry-run-install`:
the setup and the Apps list's uninstall ask with command links (setup: "Starta spelet när installationen är klar",
checked; uninstall: "Ta även bort sparfiler och inställningar"); a launch shows one progress dialog from the update check
through the download (`UpdateStore.Progress`: "123 av 464 MB · 11,2 MB/s · cirka 30 s kvar") and the file check until the
game's window appears; Cancel stops the download; failures show an error dialog with "Försök igen" and, when a version is
installed, "Spela installerad version". The uninstall helper's `cmd.exe` runs with `CreateNoWindow`.
`tools/unreal-engine/tests/launcher-dialogs.ps1` (launcher-tests workflow, artifact `launcher-dialogs`) checks the PE
subsystem and opens, screenshots and closes the setup, progress and update-error dialogs.

**No download mark on the installed launcher (#2418).** Setup copies itself into the install folder as plain data
(`CopyWithoutStreams`) and deletes `Lunden.exe:Zone.Identifier` after the swap (`File.Replace` merges the old file's
named streams). Before 0.1.4 the installed copy kept the browser's ZoneId=3 mark, and Windows 11 Smart App Control blocked
it from the Start menu ("files of this type from the internet") even though its signature was valid; nothing was logged
in CodeIntegrity/Operational. The setup itself is allowed to run from Downloads. Self-updates write with `File.Move` from
an HTTP download and never carried the mark.
Verified on the build PC with Smart App Control on (2026-11-22): the v0.1.4 setup with an added ZoneId=3 stream,
`--install --quiet --channel test`, left the installed `Lunden.exe` with only `:$DATA`, a `Valid` signature and a shell
start (`Start-Process`) exiting 0; `--uninstall --quiet` removed it. Release `v0.1.4` (run 45004645409) is latest.

| Invocation | Effect |
| --- | --- |
| `Lunden.exe --dry-run-install` | Print the planned executable, Start menu shortcut, HKCU uninstall registration and save location. |
| `Lunden.exe --install [--quiet]` | Install or repair the signed launcher for the current user. The installed and staged images must pass the configured publisher check. |
| `Lunden.exe --uninstall [--quiet]` | Remove the launcher, downloaded packages, shortcut and Apps entry. Interactive removal asks about user data. Enter, quiet and redirected input keep it. |
| `Lunden.exe --uninstall --dry-run-install --channel test` | Preview removal of the separate test installation. |

Setup requires no elevation. The Start menu entry opens the installed executable, and
Windows Settings invokes it with `--uninstall`. Stable and test have separate directories,
shortcuts and HKCU entries. An interrupted registration restores the previous launcher
and its registration. Uninstall leaves unrelated files in the installation directory,
requires the install receipt, and checks for a running game. If an older pilot wrote
project-local saves into a version, default removal moves them into the channel's
`Recovered` folder before removing the package.

When invoked from the installed executable, uninstall verifies a separate temporary
copy, waits for that copy to acknowledge startup and then exits so Windows can release
the executable. The temporary copy finishes removal and its calling shell cleans up.
For automation that must wait until removal has completed, use the downloaded signed
setup executable with `--uninstall --quiet`.

The isolated .NET fixtures install, upgrade and remove both channels, inject failed
registrations, check preservation and explicit deletion of fixture saves, and reject
obsolete uninstall requests. The shell tests use a fake registry and temporary Start
menu folders. A native Windows check saved and reopened a real `.lnk` in a temporary
folder and confirmed its target, working directory and test-channel arguments. No
production registry entry or Start menu shortcut was created. A clean Windows 11 pilot,
VC++ runtime/prerequisite validation, a real timestamped signing run and public
download remain pending. The publisher identity and its rotation policy are described under
[Publisher identity](#publisher-identity-2277).

### Signing launcher artifacts (#2250)

A tag named `vMAJOR.MINOR.PATCH` triggers `.github/workflows/release.yml`. An unprivileged
Linux job validates the public inputs, runs the tests and builds the Win64 single-file launcher.
It checks the bundled managed assembly's version, embedded publisher identity and manifest key. The signing
job on a GitHub-hosted Windows runner downloads the exact artifact ID from that job and checks
its SHA-256 and Windows file version. It uses the protected `signing` environment.

Olof approved **the same Azure Artifact Signing account and certificate profile as booster-ai**.
Lunden reuses booster-ai's existing client-secret login. The protected GitHub
environment `signing` restricts deployment to tags matching `v*` and contains
the existing profile settings. The owner supplies the three environment secrets
from their authorized source. No changes to the Azure tenant are required.
The optional `setup-signing.sh` is for Svep IT if the organization later migrates
to OIDC; agents must not query or change the tenant.


| Scope | Required settings |
| --- | --- |
| Repository variables available to the build | `LUNDEN_MANIFEST_PUBLIC_KEY` (only the PEM-encoded SPKI public ECDSA P-256 key for #2248). The publisher identity is not a variable: it is the reviewed [`publisher-identity.json`](../../unreal/Launcher/publisher-identity.json) of the tagged commit. `LUNDEN_SIGNER_SHA256` is no longer read (#2277); delete it if it was ever set. |
| Protected `signing` environment | Set `SIGNING_ENABLED=true` (environment or repository) and `SIGNING_EXPECTED_SUBJECT=Svep Design Center AB` alongside the approved `SIGNING_ENDPOINT`, `SIGNING_ACCOUNT` and `SIGNING_PROFILE`. `SIGNING_EXPECTED_SUBJECT` must equal the identity's `commonName`. If the public key is also set here, it must exactly match the build input. |
| Protected environment secrets | `AZURE_TENANT_ID`, `AZURE_CLIENT_ID` and `AZURE_CLIENT_SECRET` are passed only to the signing action. `LUNDEN_MANIFEST_PRIVATE_KEY` (#2248) is passed only to the manifest signing step in `sign-manifest.yml`. |

Both jobs derive the release trust (`trust` output) from the tag's version, the publisher identity
file and the manifest key; the signing job refuses a mismatch. Azure certificates are short-lived, but
every leaf of the profile carries the same identity, so leaf rotation needs no configuration change
(see [Publisher identity](#publisher-identity-2277) for what does).

Only the tagged `Lunden.exe` enters the signing action. It uses SHA-256 and an RFC 3161 timestamp.
Packaging requires Windows Authenticode status `Valid`, an embedded signature, a timestamper, the publisher
identity (CN, O, root SHA-256 and identity usage) and successful Windows SDK `signtool verify /pa /all /tw`. Then it copies the
signed executable as `Kv-Lunden-Unreal-L1007-Setup-<version>-win-x64.exe` (#2415) and verifies that copy. The
`signed-launcher-<tag>-<attempt>` Actions artifact contains the two byte-identical executables,
`SHA256SUMS` of their final bytes and `launcher-build.json` with their source commit, the publisher
identity (`signer`, including the leaf that actually signed) and the manifest key's SHA-256.
Disabled/missing signing configuration or a failed check prevents that artifact.
The separately named unsigned build input expires after one day. The workflow has read-only
repository permissions and creates no GitHub Release. [Azure signing action](https://github.com/Azure/artifact-signing-action)

A completed UE Shipping archive and its reviewed inventory of project-owned and third-party program
files are still needed to sign the game. Its independent manifest-signing and publication steps
belong to #2248. **First signed release (2026-11-21).** `v0.1.0` failed in the sign job because `exclude-environment-credential: true`
disabled the client-secret login; `85b80563` removed it, and `v0.1.1` built, signed and timestamped `Lunden.exe` as
Svep Design Center AB ([run 44882237973](https://github.com/solwation/lunden-3d-apartment/actions/runs/44882237973)).
Release `v0.1.1` (test channel) is published and promoted to latest; `app-v0.1.2` is a test-only prerelease for the
upgrade check. Evidence: [signing and install](../verification/2250/signed-launcher-v0.1.1.md),
[publication](../verification/2248/release-v0.1.1.md), [signed upgrade](../verification/2249/signed-upgrade-v0.1.1-to-0.1.2.md).
Release builds on the build PC use `-OutputRoot C:\LundenBuilds\release`; keep it for later releases. A public download also needs the
verified game payload, signed channel manifest, clean Windows 11 install/update/remove test and
preservation of real saves.

Local verification for this workflow used `actionlint`, the release input tests and an actual
Win64 self-contained publish with a temporary public key. The bundle inspection accepted its
compiled inputs and rejected a different certificate pin. In PowerShell on Linux a simulated
signature verifier exercised packaging and rejection of wrong-publisher, unsigned and altered
inputs. Separately on Windows, SDK SignTool accepted an installed, timestamped Microsoft .NET
binary and rejected an altered temporary copy. Local Windows policy blocked running the packaging
script. The protected Windows job repeats the four packaging cases before it attempts Azure login.

### Post-release-1 key rotation, profile transition and pak signing (#2378)

#### Manifest-key and signing-profile transition without reinstall (#2378)

**Decision (2026-12-01):** Keep the single pinned P-256 manifest public key (`Lunden.ManifestKey.pem`) and single
compiled-in `SignerIdentity` (`unreal/Launcher/publisher-identity.json`) in `Lunden.Launcher`, and **deliberately reject**
pre-implementing dormant dual-key/dual-identity machinery or running a live key/profile rotation in the `test` channel now.
Instead, use the concrete two-step bridge rollover plan below if a planned non-compromise rotation is ever scheduled.

**Why a live test-channel rotation and dormant dual-key code are rejected now:**

1. **Shared channel/key state:** `LUNDEN_MANIFEST_PRIVATE_KEY` (environment `signing`) and `LUNDEN_MANIFEST_PUBLIC_KEY`
   (repository variable) are shared across both `test` and `stable` channels and both Windows and Linux (`sign-manifest.yml`,
   `promote-unreal-release.yml`, `release.yml`, `carry-release-manifests.mjs`). Running `create-manifest-key.sh --rotate` for
   a `test`-channel drill immediately invalidates existing installed `stable` Windows and Linux launchers unless dual-key
   verification has already shipped to `stable` first.
2. **Protected Azure profile boundary:** Switching `SIGNING_PROFILE`, `SIGNING_ACCOUNT` or `SIGNING_EXPECTED_SUBJECT` in the
   `signing` environment requires repository-owner/tenant administration outside agent scope ("agents must not query or change
   the tenant").
3. **No rotation is currently needed:** Azure Artifact Signing replaces leaf certificates every 72 hours and Microsoft
   rotates issuing CAs transparently without touching `publisher-identity.json` (`SignerIdentity.cs`), and
   `LUNDEN_MANIFEST_PRIVATE_KEY` stays isolated inside the `v*`-tag-restricted `signing` environment.
4. **Compromise recovery never uses soft rollover:** If the manifest private key or signing profile is actually compromised,
   an overlap window lets the attacker keep signing malicious manifests or binaries until users upgrade. Compromise recovery
   intentionally requires an immediate hard rotation (`create-manifest-key.sh --rotate`) and a fresh signed installer.
5. **Minimal trusted computing base:** Keeping one key and one publisher identity avoids unused verification branches and
   keeps `ReleaseBundleTests` and `launcher-release-inputs.mjs` strict until a transition is needed.

**Why a single-key/single-identity swap cannot migrate existing installs without code changes:**

- **Manifest key (`Program.cs`, `ReleaseManifest.cs`, `UpdateStore.cs`):** `Lunden.Launcher.csproj` embeds one
  `Lunden.ManifestKey.pem`, `Program.cs` passes that single `ECDsa` key to `ReleaseManifest.Read` (fetching one 64-byte
  `.sig` via `SignatureSource`), and `Program.cs` (`RunInstalled`) calls `UpdateStore.VerifyInstalled` on **every** launch
  to re-verify the cached `versions/<id>/manifest.json` and `manifest.sig` for `state.Active` (and `state.Previous` on
  rollback). Even a launcher signed by the old key that embedded *only* a new key would fail to start or roll back the
  already-installed game version whose cached `manifest.sig` was signed by the old key. On Linux x86_64, `Program.cs`
  explicitly forbids launcher self-update (`app.minLauncher` higher than the binary prints a manual-download error), so
  Linux users always replace `Lunden-linux-x64` manually across a launcher-minimum bump.
- **Authenticode identity (`SignerIdentity.cs`, `SelfUpdate.cs`, `launcher-release-inputs.mjs`, `package-signed-launcher.ps1`):**
  `Program.cs`, `SelfUpdate.Start` and `SelfUpdate.Activate` pass a single `SignerIdentity.Compiled` to `Authenticode.Verify`
  for **both** the running/previous executable (`oldHash`) and the replacement (`newHash`), and `StockRuntime.Verify` uses it
  for any project-owned PE files under `Lunden/`. At the same time, `release.yml`, `launcher-release-inputs.mjs`,
  `ReleaseBundleTests.cs` and `package-signed-launcher.ps1` require the signed `Lunden.exe` of a tag to match the exact
  `publisher-identity.json` compiled into that same tag (`SIGNING_EXPECTED_SUBJECT === signer.commonName`). A single-identity
  launcher signed by the old profile therefore cannot embed only the new profile without failing CI checks and breaking later
  self-updates/rollbacks.

**Two-step bridge rollover plan (when a planned non-compromise rotation is needed):**

1. **Step 1 — Ship a bridge launcher (`vBridge`) signed/verified by the `OLD` trust anchor that trusts `[OLD, NEW]`:**
   - *Manifest key touchpoints:* Keep `LUNDEN_MANIFEST_PRIVATE_KEY` (`OLD`) active while adding a secondary public key input
     (e.g. `LUNDEN_MANIFEST_PUBLIC_KEY_NEXT` alongside `LUNDEN_MANIFEST_PUBLIC_KEY`, instead of overwriting with
     `create-manifest-key.sh --rotate`). Update `Lunden.Launcher.csproj`, `Program.cs`, `ReleaseManifest.cs`, `UpdateStore.cs`
     and `ReleaseBundleTests.cs` so `Lunden.Launcher` embeds `[OLD, NEW]` SPKI PEMs and accepts any manifest whose 64-byte
     P-256 `.sig` verifies against either key (still enforcing `manifest.Published > state.Active.Published` in `UpdateStore.Apply`
     to block replay of old-key manifests once a newer release exists).
   - *Signing profile touchpoints:* Extend `unreal/Launcher/publisher-identity.json`, `SignerIdentity.cs`,
     `launcher-release-inputs.mjs` and `package-signed-launcher.ps1` to separate the build's active signing identity (`OLD` for
     `vBridge`) from an optional secondary accepted `SignerIdentity` (`NEW`), so `Authenticode.Verify` accepts either `OLD` or
     `NEW` during `SelfUpdate.Start`/`SelfUpdate.Activate` and `StockRuntime.Verify`, while `release.yml` still checks the
     tagged build against the currently configured `SIGNING_EXPECTED_SUBJECT`.
   - Publish `vBridge` and raise `app.minLauncher` to `vBridge` in manifests signed by `OLD` on `test` first, then `stable`.
     Existing Windows installs auto-update to `vBridge` and keep launching their cached `OLD`-signed game versions. (Linux
     users upgrade `Lunden-linux-x64` manually once `minLauncher` rises.)
2. **Step 2 — Cut over signing to `NEW`:**
   - *Manifest key:* Switch `LUNDEN_MANIFEST_PRIVATE_KEY` / `LUNDEN_MANIFEST_PUBLIC_KEY` (and `sign-manifest.mjs`,
     `verify-published.mjs`, `promote-release.mjs`, `carry-release-manifests.mjs`, `make-manifest.mjs`,
     `make-linux-manifest.mjs`) to `NEW`, re-signing carried manifests if needed so all four channel pairs on `latest` verify
     under `NEW`. `vBridge` clients accept `NEW`-signed manifests, update `state.Active` to a `NEW`-signed `manifest.sig`, and
     can still roll back to an `OLD`-signed `state.Previous`.
   - *Signing profile:* Update `SIGNING_ACCOUNT`, `SIGNING_PROFILE`, `SIGNING_EXPECTED_SUBJECT` (and Azure credentials if the
     account changed) to `NEW` and build `vNew` signed by `NEW`. `vBridge`'s `Swap.exe` helper accepts both `oldHash` (`OLD`)
     and `newHash` (`NEW`) during `SelfUpdate.Activate`.
3. **Step 3 — Cleanup after the transition window (`vClean`):**
   - Once `app.minLauncher` is at least `vBridge` and players have received at least two `NEW`-signed releases (or no
     `OLD`-signed `state.Active` / `state.Previous` needs to be retained), publish `vClean` embedding only `NEW` and raise
     `app.minLauncher` to `vClean`.
4. **Verification plan in the `test` channel (if ever implemented):**
   - Run automated unit/integration tests for dual-key and dual-identity acceptance/rejection (`dotnet test unreal/Launcher.Tests`
     covering `ReleaseBundleTests`, `SelfUpdateTests`, `SignerIdentityTests`, `UpdateStoreTests`, `NodeSignedManifestTests`, plus
     `tools/unreal-engine/tests/sign-manifest.test.mjs`, `verify-published.test.mjs`, `promote-release.test.mjs`,
     `launcher-release-inputs.test.mjs`).
   - Run an isolated loopback `test`-channel upgrade chain `vOld -> vBridge (OLD-signed) -> vNew (NEW-signed) -> vClean`
     confirming preserved `Saved/` data, working offline launch before and after `vBridge`, and rollback behaviour.
   - Publish `vBridge` and `vNew` in the real `test` channel (preserving `stable` manifests via `carry-release-manifests.mjs`
     until `stable` also ships `vBridge`) and verify end-to-end Windows install + self-update before touching `stable`.

#### Pak signing decision: keep `bEnablePakSigning` off (#2378)

**Decision (2026-12-01):** Keep Unreal Engine's built-in pak/IoStore signing (`bEnablePakSigning`) **disabled** (left unset at
the engine `False` default in `unreal/Lunden/Config/DefaultGame.ini`, with no `DefaultCrypto.ini`) for both release 1 and
post-release-1 under the content-only stock-runtime architecture.

**Evaluation against the current architecture:**

| Dimension | Existing launcher + P-256 manifest verification | Unreal `bEnablePakSigning` |
| --- | --- | --- |
| **Runtime binary model** | `unreal/Lunden/` has no `Source/` directory; `DefaultGame.ini` (`bUsePakFile=True`, `bUseIoStore=True`) packages content-only archives run by Epic's stock `UnrealGame-Win64-Shipping.exe` / `UnrealGame-Linux-Shipping` (`release.ps1`, `release-linux.py`, `-nocompileuat -nocompile -skipbuild`). | Authentic runtime verification of `.pak`/IoStore `.sig` files requires embedding the RSA public key into a **compiled native C++ game binary**; in a content-only stock-runtime build, `.ini` config sits in the same content tree as the `.pak` files and cannot act as an independent trust anchor. |
| **Stock runtime pin (`StockRuntime.cs`)** | `StockRuntime.cs`, `Unreal-5.8.4-win64.json` and `verify-published.mjs` explicitly require Epic's 14 signed stock binaries on Windows and reject custom game executables (preserving Windows Smart App Control compatibility via Epic's Authenticode signature). | Compiling a custom `Lunden-Win64-Shipping.exe` to hold embedded crypto keys breaks the stock-runtime invariant and would require signing the UE executable itself with `publisher-identity.json` plus shipping a non-stock engine build. |
| **What is verified and when** | Every file in `Lunden/Content/Paks/` (`.pak`, `.utoc`, `.ucas`, `global.utoc`/`global.ucas`) has its exact byte size and full-file **SHA-256** inside the ECDSA P-256 signed manifest (`ReleaseManifest.Read`). `UpdateStore.Apply` verifies on download/reuse and `UpdateStore.VerifyInstalled` + `CheckTree` re-verify every file (and forbid stray files or reparse points) immediately before **every** online and offline launch. | Verifies per-block RSA signatures inside `FPakPlatformFile`/IoStore at runtime read time. That adds protection only if `.pak` files were shipped without a verifying launcher or tampered with on disk *after* launcher verification — which under `%LOCALAPPDATA%\Programs\Lunden` requires write access to the user's own account anyway. |
| **Build-PC key boundary (`#2244`)** | All signing secrets stay exclusively in GitHub Actions' `signing` environment (`sign-manifest.yml`, `release.yml`); build PCs hold zero signing keys. | `BuildCookRun` signs `.pak`/IoStore containers during local packaging, which would put a third private signing key (RSA pak key) on the Windows/Linux build PCs or force full Shipping cooks into a protected signing runner. |
| **Manifest compatibility** | `make-manifest.mjs` and `make-linux-manifest.mjs` already match `\.(?:pak\|sig\|utoc\|ucas)` in `groupFor()`, so the manifest tooling does not block `.sig` sidecars if architecture ever changes. | Adds `.sig` sidecar assets and a third key lifecycle (generation, custody, rotation) for no additional security in the launcher-verified stock-runtime model. |

**When to revisit:** Only reconsider enabling `bEnablePakSigning` if Lunden transitions away from Epic's stock `UnrealGame`
runtime to a custom C++ Shipping target (signed under `publisher-identity.json` with packaging or pak-signing moved into a
key-isolated environment) or begins distributing standalone `.pak` mods/updates outside `Lunden.Launcher`.

## Shared data: web → Unreal (#2245)

Web changes in ported groups are carried into Unreal under CLAUDE.md "Carry web changes into Unreal" (#2304); the
[inventory](unreal-inventory.md#keeping-unreal-in-step-with-the-web-2304) describes the procedure and the list of
affected Later groups. Changes that reach Unreal through this export only need the [staleness check](#staleness-check).

The web and Unreal versions are built from the same sources; nothing is modelled twice. The contract — what is
canonical where, formats, versions and ids — is [`shared/README.md`](../../shared/README.md) with JSON Schemas in
`shared/schema/`. `data/`, `models/`, `textures/` and `music/` stay where they are (the web's publishing relies on
those paths).

### Axes and units

Web/plan: metres, right-handed, x = east, y = up, z = south (north = −z) ([architecture](architecture.md#geometry-pipeline)).
Unreal: centimetres, left-handed, X forward, Y right, Z up. **Target mapping:** `Unreal X = 100·x`, `Unreal Y = 100·z`,
`Unreal Z = 100·y` (an axis swap, determinant −1: right-handed becomes left-handed without mirroring the plan; north is
Unreal −Y). Yaw: `unrealYaw = −90° − yawDeg` for `?at=`/`START` (web 0 north, 90 west, 180 south, −90 east, verified against
`src/player.js` `spawn`: `camera.rotation.y = yaw`, a camera looks down local −z); an object's `rotation.y` a
(radians) → `unrealYaw = 90° − a`; pitch unchanged. Implemented in `tools/unreal-engine/coordinates.mjs`;
`node tools/unreal-engine/coordinatestest.mjs` checks L1007's four outer corners (`data/plan.json`), the stair foot, START at eye
height and Övre plan's floor within 1 cm, a north arrow → Unreal −Y, and the yaw formula against the camera's real view
direction for 97 yaws. **Verified in phase B (5.8.4):** Interchange's glTF translator converts glTF (metres, +Y up,
the web's axes) into exactly this mapping (`X = 100·x`, `Y = 100·z`, `Z = 100·y`): all seven fixture points and both
arrow tips land with 0.000 cm error and the north arrow points to Unreal −Y. Neither the exporter nor the importer
applies an axis correction, so there is no second place to keep in step.

### Export

```text
PLAYWRIGHT_MODULE=/path/to/node_modules/playwright BROWSERTEST_MEM=8G tools/browsertest.sh node tools/unreal-engine/export-world.mjs [--out DIR] [--zones l1007,l1007-uteplats,fixture]
```

The complete export peaks at about 4.3 GB (measured in #2737), which is above the wrapper's default 4G ceiling. It
therefore needs `BROWSERTEST_MEM=8G`. A partial `--zones` export stays below 3.3 GB.

(On Windows without WSL: `node tools/unreal-engine/export-world.mjs` with Playwright installed; `browsertest.sh` only adds the
shared memory ceiling and browser slots of the WSL agent machine.) The driver serves the repository on a private
127.0.0.1 port, opens `tools/unreal-engine/export.html` in headless Chromium and runs `tools/unreal-engine/export-scene.js`, which calls the
real `buildWorld(plan)` plus `src/lights.js` (ceiling lamps, pendants, switches) — no renderer, no `main.js`, so no
detail culling, phone LOD proxies or quality tiers. The world's own static bake (`mergeStatic` with a cell function in
`src/world.js`: one mesh per material and level) is skipped by serving `src/merge.js` wrapped for the export page only;
doors, furniture pieces and small models keep their per-object merge. **Nothing in `src/` changes and no URL parameter
was added** — the published site and players are unaffected (tools/ is not published; `stamp.sh`'s `CONTENT` hash
does not cover `tools/unreal-engine/`, `shared/` or `unreal/`). Pages ignores pushes that only touch `unreal/**`,
`tools/unreal-engine/**`, `shared/schema/**` or `*.md` (`paths-ignore` in `pages.yml`, kept by #2243).

What is exported:

- **Zones** (a node belongs to the first zone whose box holds the centre of its world bounding box and whose `from`
  accepts the builder it comes from): `l1007` (L1007's two floors: walls, structure, doors, windows,
  cabinets/appliances, lamps, furniture, plus simple collision boxes from `world.levels[i].wallRects` and the floor
  plates; since #2310 also the fruit bowl and Tilly's basketball, see below), `l1007-uteplats` (patio paving, fences, hedge, patio furniture), `fixture` (the position test), and since
  #2279 the buildings round L1007: `l1007-entre` (the street, pavement and terrain in front of L1007 up to START),
  `hus-l` (Hus L: façades, loftgång, roofs and terraces, the neighbours' patios, the portik, the stairwell/lift core
  and the visitable flats L1004/L1201) and `kvarteret` (Hus A/B/C with their loggias and roofs, their stairwells, lifts
  and entrance shells, and the garage and förråd under the courtyard), and since #2280 the ground: `gard` (the
  courtyard) and `omgivning` (terrain, streets, the Höje å valley). See [Ground](#ground-terrain-streets-courtyard-and-höje-å-2280).
  See [Buildings](#buildings-hus-l-hus-abc-and-the-garage-2279).
- **Patio parasol and string lights (#2373).** The parasol already belongs to the furniture list. The export applies
  the web's clear daytime canopy pose after assigning its stable furniture ID. The fence strings come from
  `buildStringLights` with the same plan fences as the game. Their cable, bulbs and the two pools of light are in
  the patio export and lighting measurements. On import, each bulb receives the `patio:string-bulb` tag. The first
  string light creates a shared unlit material instance on the bulbs and sets its base colour from the same dusk
  fade that drives the point lights. Both pools read raw daylight at the fence string’s exported on/off thresholds.
  The weather collection exposes the sky’s raw `Daylight`, decimal `Hour`, and the external `PowerAvailable` factor
  (1 at startup). A power change scales both point lights and bulb glow while preserving the dusk state.
  Other automatic lamps use cloud-adjusted daylight. The static canopy represents the export date. Reacting to later
  changes of sun, season or manual folding in the Windows game requires runtime interaction.
- **Source floor/ceiling display pools (#2322).** `furnishing.displayPools` records every configured surface from
  the actual L1007 `Lights.shadePools`, independently of the four PointLight pool slots. `export-display-pools.js`
  reads full-on vertex colours and real quad UVs/world positions through `ShadePools.commit`, then restores every
  source lamp K exactly (including values within the runtime setter's 0.001 upload threshold). Actual lamp object
  identity binds each field to its stable `measurements.lights` ID; a missing binding fails the export. Multiple
  anchors may share a fitting ID. Absent floor/ceiling surfaces are the source's degenerate zero-colour quads and
  add no fields. The current configured shaded pendants yield three source lamps and five fields (copper floor,
  Silvia floor/ceiling and upstairs paper floor/ceiling); the full export must confirm the actual world population.
  The original 128×128 linear falloff PNG/flipY, source material opacity and depth/polygon-offset/render-order flags
  travel with the fields, in Unreal cm. `rugReceivers` reuses the exact original rug quads from `rugFloorPool`;
  `rugLamp` binds its receiver exception to that original field's actual stable lamp ID, across no other floor/storey.
  These are untonemapped additive MeshBasic surfaces: mask × full-on linear RGB × owner fade × mains goes through
  the output sRGB OETF; material opacity multiplies the display-space result afterward. They are not PBR albedo or
  linear emission added before the world's tonemapper. Coverage includes all source items, not only selected camera
  lights. Moved/rearranged layouts remain #2339. Run `node tools/unreal-engine/tests/display-pools.mjs [EXPORT_DIR]`
  for real source floor/ceiling geometry/fade/restoration and optional final export binding/mask/rug checks. This
  source contract alone establishes no native colour, occlusion or five-family acceptance.
- **Parasol fold contract (#2403, source portion).** `src/patio.js` exposes read-only `parasolProfiles` handles to the
  actual canopy meshes. `export-parasols.js` records each exported patio furniture ID and its direct canopy part ID
  in `measurements.furnishing.parasols`; no new GLB nodes, importer tags or native controllers are added. Each row
  gives the existing local position (web metres), full-open radius, tilt (radians), exported open fraction, and both
  endpoint poses. The unit cone's apex is local zero and its base is y=-1; the canopy's scale and X rotation produce
  the fold. The fixed source UV1 uses the open-radius cloth metres while folding; the GLB retains the same existing
  UV0, and this contract does not port material-library choices.
  The rule reads the same `PARASOL_FOLD` constants as the unchanged web behavior: smoothstep `f*f*(3-2*f)`, radius
  0.09 to the actual open radius, height 1.15 to 0.38, tilt times smoothstep, the configured months, sun y strictly
  above 0.02 and overcast at most 0.6. Manual choice lasts until the automatic state changes; first arrival snaps to
  target, later animation is 2.5/s manually or 0.5/s automatically. Run
  `node tools/unreal-engine/tests/parasol-export.mjs [EXPORT_DIR]` for actual web boundary/animation checks and,
  with an export, canopy ID/parent, local pose, original cone positions and UV0 checks. Partial exports without the
  patio omit these rows. **Still pending in #2403:** importer tag, Blueprint integration under the Lighting locks,
  PIE and actual matching dusk/overcast images. Source/export checks do not establish native runtime acceptance.
- **Fruit bowl and basketball (#2310).** `main.js` builds them next to the world, so `export-scene.js` constructs the
  same classes with main.js's arguments (`new FruitBowl(scene, camera)` from `src/fruit.js`; `new Basketball(scene,
  camera, { world })` from `src/basket.js`, without the bullet marks and the outdoor hoop, which only matter in play)
  after every other builder, so the seeded random sequence of the other zones is unchanged. Three `furniture` nodes in
  `l1007`: `furn_fruitbowl_l0_x332_z1052` (`source` `src/config.js#FRUIT`, name `fruktskålen`; the copper wires and the
  nine pieces of fruit are its parts), `furn_basketholder_l1_x31_z1108` (`webId` `f-basketholder-1-0.2-0-0` from
  `Basketball.holderMovable()`, the same entry main.js adds to `world.furniture.movable`) and `furn_basketball_l1_x33_z1108`
  (the ball is its own node, although the web hangs it in the holder; `src/config.js#BASKET.ball`). The default state:
  every piece in the bowl, the ball at home. The two modules bring `src/stats.js`, `src/keep.js` and their score
  modules into the [source list](#staleness-check), so a change there also makes the export stale.
- **TV remote (#2429).** The same way, `export-scene.js` builds `new Remote(scene, camera, () => null)` from
  `src/remote.js` (#101) after the bowl, the ball and the patio string lights: one `furniture` node
  `furn_remote_l0_x398_z1072` (`source` `src/config.js#REMOTE`, name `fjärrkontrollen`, its buttons and LED as parts)
  at its home pose on the coffee table, turned 18°. Only the object: pointing it at a TV belongs to the TV group
  (#2354). Its LED is exported unlit (the web lights it only on a press). `test_furnishing` point 6 fails when the
  export loses the bowl, the ball or the remote, and checks the remote's black body material.
- **Book (#2595).** Likewise `new Book(scene, camera, stubPanel, () => {})` from `src/book.js` (#140): one `furniture`
  node `furn_book_l0_x157_z817` (`source` `src/config.js#BOOK`, name `boken`, pages, boards, cover and spine as
  parts) at its home pose on the RANDERS tray table by the armchair, turned 28°, with its canvas cover as a texture.
  A stub stands in for `#book-panel`: reading the book is not exported. The book is built and written on its own
  seeded `Math.random` (as the watering can and the flashlight), so the other zones' GLBs keep their bytes.
  `test_furnishing` point 6 checks that it is exported with its blue cloth (`std_2f4f6b_r70_m0`).
- **Nodes** carry `extras` (`shared/schema/node-extras.schema.json`): stable `id` (= node name; kind + level +
  position in cm), `kind` (`wall | structure | door | window | furniture | interactive | light | collision | fixture |
  part`), `zone`, `level`, `source` (a pointer such as `data/plan.json#/floors/0/doors/0` or
  `src/config.js#FURNITURE[12]`), the web's display `name`, `webId` (furniture's saved-layout id) and `materialKeys`.
  A mesh node whose web mesh casts no sun shadow (three's `castShadow` off, its default) carries `castShadow: false`
  (#2426; absent = it casts). Walls are recognised as the plan's wall polygons; other static building geometry is `structure`.
- **Mesh names:** `export-world.mjs` names every glTF mesh after the first node that uses it and the glTF scene
  `<zone>__scene` (GLTFExporter leaves them unnamed; Interchange would then name assets `<zone>_mesh_<index>`, so one
  added node renamed every later asset). Only the GLB's JSON chunk changes; still deterministic.
- **Materials** are not the web's: canvas textures (except the furnishing images, [#2289](#furnishing-and-pictures-2289), and the unlit signs, [#2400](#furnishing-and-pictures-2289)) and `onBeforeCompile` shader tweaks do not travel. Each mesh gets a
  plain PBR material named by a key built from its look (`std_f1f1ee_r85_m0` = standard, colour f1f1ee, roughness
  0.85, metalness 0; suffixes for opacity, emissive, vertex colours, textures, double-sided). `measurements.json`
  `materials` lists every key; Unreal maps keys to hand-made materials (#2246). One key can stand for several web
  materials (the key leaves the colour map out), so each entry also lists its `looks` (#2318): the web's own surface
  class (`surface`: the weather layers' tag, `userData.wetSurface`/`wetGround`/`snowGround`, e.g. `brick`, `roof`,
  `asphalt`, `paving`), the colour map's name (`map`) and its first-use order in the export (`mapIndex`; canvas maps
  have no name, so an untagged material drawing a tagged one's canvas is recognised by it). A key with more than one
  look lists the node ids showing each (`nodes`). The GLBs do not change; only `measurements.json` does.
- **Left out** (web-only look, not geometry): `wall-ao` and the floor/ceiling AO planes (they reach Unreal as `site.surfaceAO`, #2489), contact shadows, architecture edge lines, glows/halos
  (non-normal blending), invisible pick/surface helpers, lights, hidden objects, instances scaled to zero (the web's way
  of hiding an instance, e.g. seven boule balls; their matrix has no rotation and wrote `null` quaternions). Instanced meshes become one node per
  instance. Seasonal pieces (the Christmas tree) are exported with `extras.seasonal`.
- **`measurements.json`** (`shared/schema/measurements.schema.json`): levels (FFL, RH, next floor, Unreal Z), START
  (feet/eye, Unreal location/yaw/pitch), player sizes and speeds, stair (foot, rise, riser, treads, opening), every door
  (swing: hinge, width, closed/open angle as web radians and Unreal yaw; sliding/wardrobe: centre and size), windows (plan
  rectangle, sill, head, transom, opening sash ids), lights (world lamps and the rooms' ceiling/pendant light points, each with a stable id since #2283),
  the terrain grid reference (`data/elevation.json` origin/step/size/hash and licence), site geo anchor and plan
  north (`site.sky`: the web's sky observer, light and weather numbers, #2283), material keys, and the fixture's expected positions. Points carry `web` (m) and `unreal` (cm).
- **`export-manifest.json`**: `formatVersion`, source commit (+ dirty flag), SHA-256 per file, and every source file
  with its hash.

Determinism: Date is fixed (2026-06-15 12:00 UTC: summer, no Christmas), `Math.random` is seeded (mulberry32, 2245),
three.js is served from `node_modules/three` when it is the pinned 0.170.0 (else the CDN), the build and the
collection run synchronously before any later load, and nothing time-dependent is written. Two runs from the same
commit give byte-identical files. Size (2026-11-20): `l1007.glb` ≈ 81 MB, 2,614 nodes, ≈ 881k triangles (the
furniture is detailed; the ZZ plant alone is 62k), `l1007-uteplats.glb` ≈ 7.5 MB, `fixture.glb` 12 kB; a run takes
about 25 s and peaks near 2.8 GB of browser memory.

**Decision (#2245; can be overturned in one sentence):** the export is rebuilt locally and **not committed**
(`unreal/Lunden/Import/` is ignored). The imported assets are not versioned either: see
[Generated assets](#generated-assets-rebuilt-not-versioned-decided).

### Staleness check

`node tools/unreal-engine/check-export.mjs [--dir DIR] [--allow-missing]` — no Unreal, no browser. It recomputes the source list
(`tools/unreal-engine/sources.mjs`: the import closure of `tools/unreal-engine/export-scene.js` and `src/lights.js`, `data/plan.json`,
`data/elevation.json`, `models/*.glb` and the exporter itself) and compares it with the manifest, verifies each
file's SHA-256, and validates the manifest, `measurements.json` and every GLB node's extras against `shared/schema/`.
Exit 0 current, 1 **STALE** (lists the changed sources: export and import again), 2 no export (0 with
`--allow-missing`), 3 invalid (unknown `formatVersion`, schema error, edited or missing file). It is not wired into the
Pages workflow (no export exists there); the Unreal export workflow and the release gate run it
([Automatic export and import](#automatic-export-and-import-2305)).

### Automatic export and import (#2305)

Web changes reach the Unreal import without anyone running the export and import by hand, in two halves.

**Export in GitHub Actions** (`.github/workflows/unreal-export.yml`, Linux). Every push to `main` checks the versioned
Lighting against its export. A manual run (`workflow_dispatch`, `force`) can also re-export the scene.
Canvas text is baked into the textures with the exporting machine's fonts: the workflow installs `fonts-noto-cjk`, and
`export-world.mjs` stops in CI (warns locally) when Korean syllables come out as identical empty boxes (#3115).

1. the tool tests (`tools/unreal-engine/tests/export-ci.test.mjs`, `check-import.test.mjs`);
2. the export key: `node tools/unreal-engine/export-ci.mjs key` = the source hash of `sources.mjs`. An unexpired artifact
   `unreal-export-<first 16 hex>` means these sources were already exported. The workflow reuses its measurements
   and skips Chromium, the zone comparison and the full export upload;
3. otherwise Playwright 1.58.2 (browser cached) and three 0.170.0 are installed without a lockfile (on `ubuntu-24.04`:
   1.58.2 has no Chromium for `ubuntu-latest`'s Ubuntu 26.04, which failed the first run, #2316), then
   `export-world.mjs`, `check-export.mjs` and `export-ci.mjs compare` against the previous run's
   `unreal-export-manifest` artifact: a zone table (unchanged / changed / new / gone, nodes, triangles, SHA-256) and the
   changed sources in the run summary;
4. uploads the export as `unreal-export-<hash>` (30 days; about 185 MB uncompressed) and the manifest plus
   `export-diff.json` as `unreal-export-manifest` (90 days, the next run's baseline);
5. reads the real `Lunden.SpecHash` metadata on the committed LFS asset `BP_LundenSky` and compares it with
   `build_lighting.py`'s signature of the current measurements and builder sources (#2385). This runs on fresh exports,
   cached exports and pushes that only change a Blueprint or Python file. The small measurements cache is keyed by the
   full export source hash. A cold cache reads `measurements.json` from the matching full artifact. The workflow
   uploads newly exported inputs before this check, so they are available for a Windows rebuild on a failed run;
6. `export-ci.mjs report` keeps **one tracking issue** (marker `<!-- unreal-export-ci -->`, `bug`, `priority: medium`,
   title `Bugg: Unreal-exporten i Actions misslyckas eller avviker`). A failed step or a deviation opens it, or comments
   on it while it is open; the first green run afterwards notes that once. Closing it stays with whoever fixes the
   cause. Deviations: a zone no longer exported, a zone's nodes or triangles at 0 or below half of the previous export
   (`SHRINK_LIMIT`, a *guess*), or other bytes from the same source hash (a forced re-export that is not deterministic).
   A zone that merely changed is the normal case and only appears in the summary. `--dry-run` prints the `gh`
   commands instead of running them.

The Pages workflow is unchanged; this workflow only reads the repository, uploads artifacts and writes that one issue.
Run the same Lighting check locally in WSL from the repository root after exporting or downloading the current scene:

```sh
git lfs pull --include='unreal/Lunden/Content/Lunden/Lighting/BP_LundenSky.uasset' --exclude=''
python3 tools/unreal-engine/check-lighting.py unreal/Lunden/Import/measurements.json
```

WSL can also pass `--sky-asset /path/to/BP_LundenSky.uasset` to read a hydrated copy from another checkout. It must
match this checkout's LFS object. On a stale signature, the Windows Lighting owner takes the LFS locks, runs
`tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_lighting.py <path-to-measurements.json>`
and commits the resulting changes under `unreal/Lunden/Content/Lunden/Lighting`. The generated level's local
`build-stamp.json` is not a substitute for the Blueprint's tag.

**Verify the saved Lighting packages in a fresh editor process (#2492).** Let the builder exit before running
`--check` or Automation. Each of these Windows commands starts its own editor process:

```powershell
& tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_lighting.py
if ($LASTEXITCODE -ne 0) { throw "Lighting build failed" }
& tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_lighting.py --check
if ($LASTEXITCODE -ne 0) { throw "Saved Lighting check failed" }
```

For a gameplay regression check, register the existing `test_lighting.py` and `save_isolation.py` from
`tools/unreal-engine/tests` under `unreal/Lunden/Content/Python` as usual, then run
`tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_lighting` in a separate process.
A new process loads the serialized Blueprint classes and the generated Lighting level from disk.
In Unreal 5.8.4, reloading the packages in the builder process can fail in
`FFindInBlueprintSearchManager::OnAssetLoaded` when the search index still refers to the earlier Blueprint
at the same asset path. The package reload can report success while the editor exits with code 1.
Keep that run classified as a failure and retain its native log. A separate successful process verifies
the files it actually loaded.

**One producer per PC.** The same sources give the same nodes, triangles and `measurements.json` on every machine,
but zones with canvas-drawn pictures (signs, name plate: `l1007`, `hus-l`, `kvarteret`) differ in their embedded image
bytes between the workflow's Linux runner and a WSL or Windows export (fonts and browser build; first comparison on
`9951f5be…`, 2026-11-21). Switching between a workflow artifact and a local export therefore re-imports those zones once;
nothing is wrong, but prefer one producer (the artifact) on a PC.

**Source hashes ignore line endings (#2305).** `sources.mjs` hashes text sources (`.js`, `.mjs`, `.json`, `.html`) with
CRLF read as LF, so an export made on Linux, in WSL or by the workflow counts as current in the Windows clone, whose
Git checks text out with CRLF (`core.autocrlf=true`). Binary sources (`models/*.glb`, pictures) are hashed as they are.

**Import on the Windows PC** (`tools/unreal-engine/sync-import.ps1`, headless, no window):

```text
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\unreal-engine\sync-import.ps1 [-ExportFrom <dir>] [-ImportOnly] [-Zones a,b] [-ChecksOnly] [-SeparateChecks] [-DryRun]
```

1. keeps `unreal/Lunden/Import/` when `check-export.mjs` says it is current; otherwise takes `-ExportFrom <dir>`, the
   workflow's artifact for this source hash (needs an authenticated `gh`: `winget install GitHub.cli`, `gh auth login`),
   or a local export (needs Playwright in the checkout: `npm install --no-save playwright@1.58.2 three@0.170.0` and
   `npx playwright install chromium`), and checks it before it replaces `Import/`. With none of these it stops and
   names all three;
2. `build_seasons.py`, then `import_world.py`. The season assets come first because the river, lawn and leaf
   materials read `MPC_LundenVegetation` (#2380); the step saves nothing while the committed `MPC_LundenVegetation`
   and `BPC_LundenSeasons` match the script. Zones whose GLB is unchanged are skipped by their import stamps, so only
   changed zones cost import time;
3. the derived levels in build order, each skipping itself when its inputs are unchanged: `build_l1007.py`,
   `build_exterior.py`, `build_site.py`, `build_lighting.py`, `build_vegetation.py`, `build_interaction.py`;
4. `compose_world.py --check` (never saves the map; a moved START needs the map owner's locked run);
5. `import_world.py --check` as the quick test (stamps, content fingerprints, ids, collision, fixture positions);
6. writes `Generated/sync-stamp.json` (export manifest hash, steps, builder-script hash) and runs the release gate.

Any failing step stops with exit 1 and its name; each Unreal step's log is under `unreal/Lunden/Saved/Logs`. A builder
that has to save a versioned asset (for example `BP_LundenSky` when the lamps changed) needs its LFS lock and leaves
the worktree changed; commit it before a release. `-ImportOnly`/`-Zones` run steps 1, 2 and 5 only and mark the sync
stamp partial; they still run the seasons step.
#2981: a full sync runs its final checks (each builder's `--check`, `compose_world.py --check` and the quick
`import_world.py --check`, 33 in all) in one editor instead of one editor start each: `python/run_checks.py` runs each
script as `__main__` with `sys.argv = [script, '--check']`, in the old order. Each check keeps its own step name in the
sync stamp and in the step times (plus `checks-editor` for the whole editor). The first check that raises, exits
non-zero or logs a Python error stops the chain (`LUNDEN_CHECK_FAILED <name>`); `run_checks.py` writes its progress to
`unreal/Lunden/Saved/Lunden/check-batch.json` after every check, and `sync-import.ps1` reads it to fail naming that check
(or the one running when the editor died or timed out) and to list the checks not run, before the stamp and the release
gate. `-SeparateChecks` keeps the old one-editor-per-check path; `-ChecksOnly` runs only the checks on an already synced
checkout (no seasons, import or builders, no stamp, no gate), for timing or re-checking. `-ImportOnly`/`-Zones` keep
their separate `import_world.py --check`.
#3059: the builders of committed assets `BP_LundenCoffee` (`build_coffee.py`), `BP_LundenHob` (`build_hob.py`),
`BP_LundenBasketball` and `WBP_LundenBasketBadge` (`build_basketball.py`) stamp them with the signature of their scripts
and save only when it differs. Without the asset's LFS lock (the file read-only) a differing stamp does not stop the
sync: `tracked_assets.keep_committed` logs `LUNDEN_STALE_TRACKED` with both stamps and the builder uses the committed
asset unchanged, so an ordinary clone rebuilds its levels without locks and its worktree stays clean. Commit such an asset
only when built from the committed scripts (its stamp then matches in every clone); a `LUNDEN_STALE_TRACKED` line in a
sync means someone has to rebuild it with the lock. `build_lighting.py` is left as it is: its own bytes are part of
the lighting signature (#3087), and CI's lighting freshness check keeps the committed `BP_LundenSky` current, so it saves
nothing in a clone of `main`.

#### Build PC preparation (#2377)

Byggdatorn behöver Git med LFS, Node.js 22 eller senare och projektets Windowsverktyg. Kontrollera dem med
`check-environment.ps1`. Förbered exporten från samma källor som den rena releasecheckouten:

1. Kör `node tools/unreal-engine/export-ci.mjs key` i checkouten. Hämta artefakten med exakt namnet i fältet
   `artifact` från en lyckad **Unreal export** i Actions. Packa upp den i en separat katalog, med
   `export-manifest.json`, `measurements.json` och GLB-filerna direkt i katalogen. Det går också att göra exporten
   i WSL från samma källor med `BROWSERTEST_MEM=8G tools/browsertest.sh node tools/unreal-engine/export-world.mjs --out <katalog>`.
2. Kör följande från den lokala Windowscheckouten. Provet läser källhash och filhashar även när en tidigare lokal
   import finns. Det ändrar inga filer och startar ingen editor.

   ```powershell
   $export = 'D:\LundenExports\aktuell'
   node tools/unreal-engine/check-export.mjs --dir $export
   .\tools\unreal-engine\sync-import.ps1 -DryRun -ExportFrom $export
   ```

3. När ordinarie releaseägare ska bygga, ge `release.ps1` releaseversionen och innehållsnumret samt
   `-SyncImport -ExportFrom $export`. Om importen är inaktuell körs full synk och importkontrollen upprepas före
   paketering. Den här vägen kräver varken inloggad GitHub CLI eller Playwright på byggdatorn.

**Genomfört prov 2026-11-21.** Linux-PowerShell 7.7 i WSL körde samma `sync-import.ps1 -DryRun -ExportFrom`
mot den fulla [CI-exporten](https://github.com/solwation/lunden-3d-apartment/actions/runs/44920293451). Kontrollen
godkände 11 filer, 9 102 nod-ID:n och 306 källor. En saknad katalog, ändrade GLB-byte, en inkonsekvent källista och
en äldre källhash avvisades före import. En isolerad körning av `release.ps1` skickade vidare sökvägar med blanksteg
och avbröt när synken misslyckades. Full import, paketering och stabil installation behöver köras på Windows.

**Installationslänken för spelare.** Releaseägaren publicerar och provar först den stabila signerade utgåvan enligt
releasekedjan, inklusive installation och uppdatering på Windows. Efter godkänt prov kör ägaren
`node tools/unreal-engine/stable-download.mjs --public-key <godkänd-offentlig-PEM> --write` från projektroten.
Skriptet läser GitHubs aktuella stabila manifest och signatur, kontrollerar den namngivna setup-filens storlek och
SHA-256 mot den signerade startfilen och uppdaterar länken lokalt i både README och webbens inställningsmeny.
Utan `--write` skrivs enbart den verifierade adressen ut. Lägg till svenska versionsnyheter och en spelarnotis
i `data/changelog.json` när länken publiceras. Avpubliceras en installation, ta bort länkarna i båda markerade
områdena och återställ aktuell status i README.

The menu entry that `stable-download.mjs --write` puts into `index.html` names the publisher from
`unreal/Launcher/publisher-identity.json` and links to README's section "Windowsversionen av Lunden" for the
SmartScreen help. Nothing in the marked areas is shown before that run.

#### Swedish release notes (#2377)

Every published Windows release carries Swedish notes as its GitHub release body. The release owner writes
`tools/unreal-engine/release-notes/<tag>.md` with a `## Nytt` and a `## Kända begränsningar` section (plain player
language, as the changelog). `tools/unreal-engine/release-notes.mjs` fills `release-notes/mall.md.tmpl` with the version,
the setup file and its download URL under the tag, the setup's SHA-256 from the protected artifact's `SHA256SUMS`
(it must equal `launcherSha256` in `launcher-build.json`), the publisher (the artifact's signer must equal
`publisher-identity.json`), the source commit, the channel, installation and removal steps, and the SmartScreen help
that README also gives. It refuses missing sections, leftover placeholders, another publisher and a setup that is not
the signed launcher, and it writes a new file only:

```sh
node tools/unreal-engine/release-notes.mjs --tag v0.2.0 --signed-launcher <signed-launcher dir> --channel stable --out notes-v0.2.0.md
gh release create v0.2.0 --draft --verify-tag --notes-file notes-v0.2.0.md   # or: gh release edit v0.2.0 --notes-file …
```

Add a short summary of the same news to README's "Versionsnyheter för Windows". Tests:
`node --test tools/unreal-engine/tests/release-notes.test.mjs` (also in `launcher-tests.yml`). `release-notes/v0.1.1.md`
is the example; rendering it from the real `signed-launcher-v0.1.1-1` artifact gave 2,105 characters.

#### Stable channel dry run (2026-11-21, nothing published)

On the build PC, `make-manifest.mjs --channel stable` used the same inputs as the published test release v0.1.1. These
were the archive `C:\LundenBuilds\release\85b805632097-…` (commit `85b80563`) and the protected artifact of run 44882237973,
with `--published 2026-11-21T08:00:00Z`, the repository key with SPKI SHA-256 `e1af2471…0289` and output to a local folder.
The draft `lunden-manifest.json` (9,686 bytes, SHA-256 `56eba0b4…02b7`) equals the published
[`lunden-manifest-test.json`](../verification/2248/v0.1.1-lunden-manifest-test.json) except `"channel": "stable"`,
and its `upload-plan.json` equals [the published plan](../verification/2248/v0.1.1-upload-plan.json) byte for byte.
Signed locally with a throwaway P-256 key (`sign-manifest.mjs sign --channel stable --private-key-stdin`), then
`verify-published.mjs --channel stable` downloaded and verified every object anonymously: `Verified 24 unique objects,
537565490 bytes (stable).` (69 s). The same pair as `--channel test` fails (`Wrong release channel`).
`stable-download.mjs` against the public release reports `Stable channel unavailable: lunden-manifest.json` and
writes nothing. `promote-release.test.mjs` passes 9 of 9; the new case checks that the first stable release after test-only releases is promoted only with both pairs.
What is left for the release owner: a stable app tag and its signed `lunden-manifest.json`, which needs the real
private key in the `sign-manifest.yml` job. The test pair must be carried on the same release. Then come the
promotion, a real install and update on Windows, the Swedish notes for that tag, the two links via
`stable-download.mjs --write`, and a changelog entry.

#### Stable channel published as beta (2026-11-22)

The first stable release is `app-v0.1.1` (latest since 2026-11-22). It holds only the manifests: `lunden-manifest.json`
(made by `make-manifest.mjs --channel stable --tag v0.1.1 --content-version 1 --published 2026-11-22T12:00:00Z` from the
v0.1.1 archive and launcher, so every URL points at the v0.1.1 assets; identical to the test manifest except channel and
instant) with its signature from `sign-manifest.yml` (run 45001029869, dispatched from `v0.1.1`), and the v0.1.1 test
pair carried over unchanged. `promote-unreal-release.yml` (run 45001140733) verified both channels anonymously
(24 objects, 537,565,490 bytes each) and promoted it. The signed `Lunden.exe --dry-run` resolves the default stable channel
(463,898,610 bytes to fetch) and `--channel test` still works. `stable-download.mjs --write` linked the setup from README and
the web menu; the menu entries carry `windows-only` and `index.html` hides them unless the user agent says Windows, so
phones, iPads and Macs do not offer them while a Surface in touch mode does. README calls it a beta. Not done here: a real
install and update on Windows (it opens the game window), notes rendered with `release-notes.mjs`, and the build PC
preparation; they remain in #2377.

**Lunden 0.2.0 (#2419, #2420, 2026-11-22).** Release `v0.2.0` is latest: the first game build that starts in
`L_Lunden` (`GameDefaultMap`, commit `12e1cf9c`, app 0.2.0, content 2, built with `release.ps1 -SyncImport -ExportFrom`
from a clean worktree in `lunden-ue-wt`) and launcher 0.2.0 with the setup/progress dialogs (`41bf1c17`, run 45006442954).
Both channels' manifests use `--min-launcher 0.2.0 --published 2026-11-22T15:00:00Z`; the 23 blobs (612 MB) live on
`v0.2.0` itself. Promotion run 45007074940.

**Launcher 0.1.3 (#2415, 2026-11-22).** Release `v0.1.3` replaced it as latest: the signed launcher from `release.yml`
(run 45002710146, commit `a381761c`) as `Lunden.exe` and `Kv-Lunden-Unreal-L1007-Setup-0.1.3-win-x64.exe`, both channels'
manifests (`--min-launcher 0.1.3 --published 2026-11-22T13:00:00Z`, app files still on v0.1.1) signed by
`sign-manifest.yml`, notes from `release-notes/v0.1.3.md`, promoted after verification (run 45003309356). A 0.1.1 install
reports "Nytt startprogram krävs: 0.1.3." and self-updates on its next start. While the Windows checkout did not sync,
`make-manifest.mjs` ran from `git archive a381761 tools/unreal-engine unreal/Launcher shared` on the build PC.

**Release gate.** `release.ps1` runs `node tools/unreal-engine/check-import.mjs` before BuildCookRun and builds nothing
unless it exits 0: (1) the export in `Import/` is current for the checkout (`check-export.mjs`); (2) every zone's
`import-stamp.json` names that zone's GLB SHA-256, the checkout's `IMPORTER_VERSION`, material map and locked engine,
and every package file it lists is byte-identical (no lost, edited or stray file); (3) `sync-stamp.json` records a
complete `sync-import.ps1` run for this export manifest with the current `tools/unreal-engine/python/*.py` and
`*.hlsl`, every `tools/unreal-engine/facade/*.hlsl` (#2568), the backdrop canvases, `world-levels.json` and
`material-map.json`, so a value that only reaches `measurements.json` (START, lamps) cannot ship
stale either. Exit 1 lists the stale zones and the current ones that the next import skips; exit 2 means no current
export. Both end with the fix: `sync-import.ps1`, or `release.ps1 … -SyncImport`, which runs it first and checks again.
`build-info.json` records `import` (`gate`, `exportCommit`, `sourceHash`, `exportManifestSha256`). `-SkipImportGate`
exists for the fixture test (`tests/release-test.ps1`) and is recorded as `import.gate = skipped`.

**Optional schedule (not set up by the agents).** Creating a Windows scheduled task changes the PC outside the
repository, so it is left to the user. To keep the import fresh in the background, a hidden task could run, for
example daily or at log-on:

```text
schtasks /Create /TN "Lunden sync-import" /SC DAILY /ST 06:00 /TR "powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File C:\Users\Olof\Documents\lunden-unreal-engine\tools\unreal-engine\sync-import.ps1"
```

Pull the clone first (or add `git -C … pull --ff-only` to the task); a failure only shows as the task's exit code and
the step logs, so `release.ps1` remains the gate that cannot be missed. Remove it with
`schtasks /Delete /TN "Lunden sync-import"`.

### Import into Unreal (verified 2026-11-20)

```text
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/import_world.py [<export dir>] [--zones l1007,fixture] [--force] [--measure <id>,…]
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/import_world.py --check [--measure <id>,…]
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_materials.py [--force | --check]
```

Run in the Windows clone after copying (or writing) the export to `unreal/Lunden/Import/`. Every run reads the
manifest (refusing a newer `formatVersion` or a changed file), imports or skips each zone, then loads each zone level
and checks it: ids, the fixture (zone `fixture`) and, with `--check`, the stamp and content fingerprint without
importing. It ends with `LUNDEN_IMPORT_OK` / `LUNDEN_CHECK_OK`; any failure raises, so `run-python.ps1` exits 1. This
`--check` run is the headless position test (no C++ Automation Test: the project becomes content-only, #2268).
`--measure` logs the world bounds of named objects (`LUNDEN_IMPORT_MEASURE`), for round-trip checks.
Run `build_materials.py` before an import when `material-map.json` changed (see [Surface materials](#surface-materials-2282)).
The generated masters under `/Game/Lunden/Generated/` (backdrop, river and, since #2431, the stairwells' `baked-light`)
are built by the importer itself.

What 5.8.4 does, and what the importer does about it:

- **Scene import, not asset import.** `.glb` goes through Interchange's glTF translator either way. An
  `AssetImportTask` creates static meshes only, with node transforms **baked into the vertices** (every pivot at the
  world origin) and no actors. The importer uses `InterchangeManager.import_scene` with the project's default glTF
  scene stack (`DefaultGLTFSceneAssetsPipeline`, `DefaultGLTFPipeline`, `DefaultSceneLevelPipeline`) into a blank
  map: one actor per glTF node with its transform and attachment (a door's actor pivots at its hinge), StaticMeshes in
  local space under `<zone>/StaticMeshes/`, one MaterialInstanceConstant per material key under `<zone>/Materials/`
  and an `InterchangeSceneImportAsset`. The map is saved as `/Game/Lunden/Generated/<zone>/Level_<zone>` (a plain
  level, not World Partition: generated, one owner). Shared glTF meshes stay one shared asset.
- **Names and tags.** Interchange names actors `<zone>_node_<index>` and labels them with the node name; the importer
  renames each actor object to its id and keeps the id as label. Interchange stores node extras only as asset
  metadata on a StaticMesh (`INTERCHANGE.<node>.id` …, `EditorAssetLibrary.get_metadata_tag_values`), for the first
  node of a shared mesh, never on actors. The importer therefore reads the extras from the GLB and writes actor tags
  `[<id>, kind:<kind>, zone:<zone>, level:<n>, webId:<id>, source:<pointer>, parent:<id>]` (absent values left out).
  A node with `seasonal` extras and all its parts also get `seasonal`, `season:<what>`, `seasonFrom:<MMDD>` and
  `seasonTo:<MMDD>` (importer version 3; [Seasons](#seasons-2295)).
  Tags and object names survive packaging (labels are editor-only); Blueprints find objects with *Get All Actors
  With Tag* on the id.
- **Collision.** `collision` nodes (the web's wall rectangles and floor plates, one shared unit cube) get a single
  simple box on the cube mesh, `BlockAll`, hidden in game (54 in l1007). `get_editor_subsystem(StaticMeshEditorSubsystem)`
  is `None` in the commandlet, and the deprecated `EditorStaticMeshLibrary` there **silently does nothing**: until
  importer version 4 the cube had no box at all, at import or after a restart (#2297; the empty shape set seen in
  [the #2246 route](../verification/2246/route.md)). The importer therefore uses a new `StaticMeshEditorSubsystem`
  instance (`static_mesh_editor()` in `prepare_nanite_materials.py`), and the import and `--check` fail unless every
  collision actor is a hidden `BlockAll` mesh with one simple box (`LUNDEN_IMPORT_COLLISION`). Visible meshes keep
  Interchange's default collision (no simple shapes, so the player's capsule passes them; what the player collides
  with is the derived collision levels). Interchange leaves their complex collision **single-sided**: a trace from
  behind a face went through it (the A/B entrance glass, #2299). Since importer version 6 every imported mesh's
  `BodySetup` has `double_sided_geometry` on, saved with the mesh; the import and `--check` fail on a single-sided mesh
  (`LUNDEN_IMPORT_DOUBLE_SIDED`). The fingerprint does not cover the flag, so version 6 left every zone's fingerprint
  unchanged and derived builds that record it keep skipping. Measured on all nine zones (export of 66b1b6fb): 3,490
  meshes, package bytes +0.05 % (hus-l 119.77 → 119.83 MB), import not slower (l1007 59 s, hus-l 23 s with a warm DDC)
  ([#2299 verification](../verification/2299/README.md)).
- **Shadows (#2426, importer version 7).** The web's sun is its only shadow-casting light, and only meshes with
  `castShadow` on cast into it; Unreal casts from every component by default. The Å-husen (Hus A, B and C share one body
  mesh), their loggia rails and most of Kv. Lunden cast nothing on the web (it darkens their wall feet with the baked
  bands of `src/groundao.js` instead, which do not travel), so in Unreal the 14:00 sun put the courtyard walks and the
  lawn at entrance A in Hus A's shadow (#2392). The importer turns Cast Shadow off on every actor whose node says
  `castShadow: false`; the import and `--check` fail when any mesh actor differs from its node
  (`LUNDEN_IMPORT_SHADOW`), and the content fingerprint counts the switch only where it is off, so a zone without such
  actors (`fixture`) keeps its fingerprint. Hus L, the flat's walls, the patio's screen walls, the vegetation and the
  furniture keep casting as on the web. Export of 2e71144b, mesh nodes without a sun shadow: kvarteret 434 of 442,
  gard 20 of 24, l1007-uteplats 84 of 124 (the string lights), hus-l 143 of 1,195, l1007 444 of 2,117 (lamps, rugs,
  vents, small fittings), fond and omgivning their ground and backdrop. Unreal has no per-component receive-shadow
  switch for opaque surfaces, so `receiveShadow` does not travel. Test: `node tools/unreal-engine/tests/shadow-flags.test.mjs
  <export dir>` ([verification](../verification/2426/README.md)). Intended deviation (#2441): the web's sun shadow map
  covers only ±14 m round a box that follows the visitor, and beyond it `src/groundao.js` draws solid baked discs under
  the crowns (G22, not ported), so on a slope further away the web shows dark, straight-edged shade where Unreal, whose
  shadows reach every distance, shows the crowns' dappled shadows ([#2441](../verification/2441/README.md)).
- **Texture mips (#2498, importer version 12).** Interchange imports a non-power-of-two PNG with `MipGenSettings`
  NoMipmaps (81 of the 203 textures under `Generated/` are non-power-of-two, e.g. the A/B/C window soldier atlas, 256 × 320). Without mips a distant surface
  samples single texels: the soldier courses aliased into bright arcs above the windows wherever no temporal AA hid them
  (FXAA, the Linux profile; with TSR they showed only faintly). The web's WebGL2 builds mips for every canvas, and
  UE 5.8 builds them for these sizes too (the soldier atlas gets 9 levels without being resized), so the importer sets
  every imported texture whose mips Interchange dropped to `FromTextureGroup`; the import and `--check` fail on an
  imported texture without mips (`LUNDEN_IMPORT_TEXTURE_MIPS`) ([#2498 verification](../verification/2498/mips/README.md)).
- **Goal nets (#2630).** The web draws the campus goal nets as 1-pixel GL lines (`football-nets`, `LineSegments`);
  `export-campus.js` turns each strand into a 6 mm four-sided tube, a tenth of a pixel wide from the touchline, so the
  far net all but vanished in Unreal (Nanite off made no difference). The net's key (`std_c6ccc8_r82_m0`, campus only)
  is re-parented (`instanceOverrides`) onto the generated `M_LundenScreenStrand`, a copy of Interchange's `M_Default`
  whose World Position Offset moves each vertex out along its normal until the tube's radius is 0.28 screen pixels
  (never below its own 3 mm, so it is unchanged within a few metres; the net casts no shadow). `tests/test_materials.py` knows the
  `gltf-screen-strand` graph as an override target and checks its `screenStrand` numbers (#2801). The thin pitch lines
  (7 cm strips 2.5 cm above the turf) are a coverage effect, not depth: lifting them 5 cm left the far circle's gaps
  unchanged, and their summed brightness in the locked view is already within 0.85–1.15 of the web's under TSR
  ([#2630 verification](../verification/2630/README.md)).
- **Materials.** `tools/unreal-engine/material-map.json` rules (a regex on the key, first match wins, optionally
  narrowed by a `mesh` regex on the StaticMesh name) replace the imported instances on the mesh slots by hand-made
  materials ([Surface materials](#surface-materials-2282)). Other keys keep Interchange's glTF material instance
  (colour, roughness, metalness, opacity and emissive from the export); a vertex-coloured key's instance is then
  re-parented onto a master that draws the vertex colour ([Vertex colours](#vertex-colours-2321)), and a key listed
  under `instanceOverrides` gets its override and standard lit glTF translucency uses its shared forward master (#2440, #2459, [Surface materials](#surface-materials-2282)).
- **Clearing a zone.** `EditorAssetLibrary.delete_directory` left the `.umap` behind, logged *Error opening file* for
  every package and was still working after 7 minutes on l1007's 2,426 assets (killed). `Generated/<zone>/` belongs to
  the importer alone, so it removes the folder on disk and rescans the asset registry when none of its packages is
  loaded (else the editor deletion). `LevelEditorSubsystem.new_level` saves an empty level at once and then refuses
  the path after a failed import, so the importer builds in a blank map and saves it with `save_map` at the end.

**Nanite materials in cooked builds (#2276).** The importer reads each mesh slot's
effective blend mode, including overrides on glTF instances. Any translucent or
otherwise unsupported slot sends that mesh through the regular raster path, and so does a
hand-made material stamped `Lunden.Raster` (#2395, see [Surface materials](#surface-materials-2282)).
Opaque and masked Nanite meshes use a saved Nanite usage flag on project materials
and an explicit override on imported material instances. Interchange's engine
material stays shared. Importer version 2 regenerates older stamped zones.
The raster switch goes through `StaticMeshEditorSubsystem.set_nanite_settings(mesh, settings, True)`, which rebuilds the
render data at once. Setting `nanite_settings` with `set_editor_property` only flips the flag (measured in the
commandlet, #2297): the session keeps the Nanite fallback mesh until the next editor start, so `get_num_vertices`/
`get_num_triangles` and anything else that reads the render data see the reduced mesh (on l1007, 34 of the 73 raster
furniture meshes, e.g. 370 instead of 992 triangles). The import then stamped a fingerprint that no fresh editor
reproduced. Since #2298 the builders' copies (`build_exterior.py`, `build_site.py`, `build_vegetation.py`) and the
capture scripts' in-memory switch use `set_nanite_settings` too.

**Full Nanite fallback (#2298, importer version 5).** A Nanite mesh's fallback (render LOD 0) is what complex
collision and traces use. The default (`fallback_target` AUTO) simplified the large merged meshes: Hus L's street façade
7.7 cm off, thin loggia rails and parts of the garage shell missing. `prepare_zone` therefore sets every Nanite mesh to
`fallback_target = PERCENT_TRIANGLES`, `fallback_percent_triangles = 1.0` through `set_nanite_settings(..., True)`;
Nanite drawing is unchanged, and `prepare_nanite_materials.py --check` fails on a mesh without it. After a restart,
every imported Nanite mesh's fallback has as many triangles as its raster build (83 meshes, e.g. `mesh_boxrails_…`
2,716 of 3,396 source triangles, are below their source count because the standard build drops degenerate triangles,
exactly as the raster build does). Cost, measured on all nine zones of the 03dda558 export: fallback triangles
655,533 → 1,648,081 (+992,548; l1007 330,269 → 825,904, hus-l 99,158 → 220,839, kvarteret 145,223 → 267,343,
omgivning 35,759 → 191,358); package bytes under `Generated/` +0.15 % (the render data lives in the DDC and the cook,
not in the editor packages; a cooked size was not measured, at roughly 44 bytes per raster triangle about 45 MB more);
import of all zones 4 min instead of about 1.5 (l1007 43 s → 110 s, hus-l 17 s → 44 s, kvarteret 5 s → 31 s).
A one-shot commandlet capture still draws Nanite meshes as coarse loose panels with the full fallback, so the capture
scripts keep switching Nanite off in memory ([pictures](../verification/2298/README.md)). The cause is measured since
#2547: a commandlet never ticks the engine, so Nanite streams no page beyond each mesh's coarse root pages, even after
120 synchronised captures over 5.4 s. The same saved meshes render with straight openings in a ticking hidden editor
once the pages have streamed, so the assets, their build settings and the game are not affected.
Nanite captures in a ticking editor ([Lighting, sky and weather](#lighting-sky-and-weather-2283)) keep the game's geometry.
After a fresh editor start, check the persisted settings without writing assets:

```powershell
.\tools\unreal-engine\run-python.ps1 tools/unreal-engine/python/prepare_nanite_materials.py --check l1007 l1007-uteplats
```

On the measured two-zone import, 1,896 meshes kept Nanite and 73 used raster
for unsupported blends. The clean read-back checked 461 apartment materials and
21 patio materials with zero changes, warnings or errors. The final runtime
check is a new Development cook and camera route with no missing Nanite usage or
default-material substitutions in the packaged process log.

**Idempotency, defined.** `Generated/<zone>/import-stamp.json` records the GLB's SHA-256 and source commit, the
importer version, the engine version, the hash of `material-map.json`, a content fingerprint and the SHA-256 of every
package file. When all of these match and every package file is byte-identical, the zone is **skipped and nothing is
written**; the check for "a second import changes no asset" is a byte comparison of every file under `Generated/`
before and after the run. A changed export, importer version, engine or material map, and any edited or missing
package file (a hand edit), re-imports the zone. A *forced* re-import (`--force`) is never byte-identical: every new
package gets a new persistent GUID (2,501 of 2,501 files differed). Its check is the **content fingerprint**, a SHA-256
over every actor (name, label, class, parent, transform to 0.01, tags, mesh, collision profile, hidden flag) and every
asset (class; for meshes vertices, triangles, bounds to 0.01, slot materials and simple boxes). The import computes
it after the save, and `--check` recomputes it in a new editor process; importer version 4 (#2297) made the two agree
for zones with raster meshes. Version 4 changes the fingerprint only where a mesh left Nanite with a reduced fallback
or a zone has collision nodes: l1007 changed, `fixture` (`70a3715f2b59d0eb`) and `l1007-uteplats`
(`88dbd0aee8ee6a16`, export of e8e7e288) did not, so derived builds that record them stay current; results in
[the #2297 verification](../verification/2297/README.md). Version 5 (#2298) changes the fingerprint of every zone
whose Nanite fallback was reduced (all but `fixture` and `l1007-entre`), so the derived builds rebuild once.

**Results (2026-11-20, UE 5.8.4, export of 3b4b65fe with this change):**

| Zone | Actors | Assets | Bytes on disk | Import |
|---|---|---|---|---|
| `fixture` | 15 | 8 | 0.69 MB | 1 s |
| `l1007-uteplats` | 56 | 64 | 6.7 MB | 2 s |
| `l1007` | 2,615 | 2,426 (1,929 meshes, 497 materials) | 241.4 MB | 80 s |

- Fixture: `LUNDEN_IMPORT_FIXTURE max error 0.000 cm over 9 markers (tolerance 1.0 cm)` (four outer corners, stair
  foot, START at eye height, Övre plan floor; north tip at (0, −100, 50), east tip at (100, 0, 50)).
- Ids: `LUNDEN_IMPORT_IDS zone l1007: 186 ids present as actor name, label and tag {"door": 18, "furniture": 88,
  "interactive": 48, "light": 26, "window": 6}`; l1007-uteplats: 9 furniture.
- Second import: every zone `skipped, unchanged since import of …`; all 2,501 files under `Generated/` byte-identical
  (sha256 list before = after), 28 s. Forced re-import: fingerprints unchanged (fixture `70a3715f2b59d0eb`,
  l1007-uteplats `2f45bb0b2a310c96`, l1007 `6f9231fb7625c1f3`). `--check`: `LUNDEN_CHECK_OK`.
- Round trip: `DOOR_HEIGHT` 2.1 → 2.2 in `src/config.js` (a scratch checkout, reverted, never committed) changed only
  `l1007.glb`; the import skipped `fixture` and `l1007-uteplats` (`changed: glb` for l1007) and the front door
  `door_l0_x80_z0` went from `size [100.39, 13.40, 209.70] cm` to `[100.39, 13.40, 219.70] cm` with the same id.
  Importing the original export again restored 209.70 cm and fingerprint `6f9231fb7625c1f3`.

**Emissive intensity (#2460).** The export writes the web material’s `emissiveIntensity` to the GLB and to
`measurements.json`, and `check-export.mjs` compares the two. `emissive_import.py` multiplies each imported instance by
`river_material.display_gain()` (the locked exposure) and stamps every zone, so a changed helper or `EXPOSURE_BIAS`
re-imports it. A web `FloorLamp`’s shade varies with its switch, so `measurements.json` also carries its source endpoints
and exported nodes (`lights[].sourceEmissive`) and `BP_LundenLamp` writes them to those slots’ dynamic instances only.
Verification: [#2460](../verification/2460/README.md).

### Surface materials (#2282)

The export's keys describe a look (`std_<colour>_r<roughness>_m<metalness>` plus suffixes).
`tools/unreal-engine/material-map.json` holds three lists that map these keys to Unreal materials:

- `materials`: every hand-made asset in `/Game/Lunden/Materials/`. Three masters cover the building and ground
  surfaces: `M_LundenSurface` (plain opaque PBR), `M_LundenTiled` (tiles, slabs, planks, boards, bricks and fine
  aggregate drawn by one Custom HLSL node in the export's metre UVs) and `M_LundenGlass` (translucent glazing, so its
  meshes use the raster path, #2276). Since #2308 `M_LundenGrass` draws the lawns (see [Vegetation](#vegetation-trees-shrubs-and-hedges-2281)). The `MI_Lunden*` instances take their sizes and colours from the web's
  `COLORS`, `FINISH`, `PATIO.paving` and `SCREEN_WALL`. `MI_LundenFacadeBrick`, `MI_LundenAsphalt` and
  `MI_LundenRoofSeam` were prepared for the exterior and ground zones and are wired since #2318 (see below).
  Each entry names its web `source` and an `assumption`; `build_materials.py` writes both into the asset metadata
  (`Lunden.Source`, `Lunden.Assumption`), so plan-material's *guess* markers stay with the material.
- **Screen walls (#2443).** `MI_LundenScreenWall` uses the generated `ScreenWallMaterials/M_LundenScreenWall`
  master, with the actual colour canvas and scalar roughness map from `src/screenwall.js` and
  `src/screenwallsurface.js`. Run `tools/browsertest.sh node tools/unreal-engine/export-screenwall-textures.mjs`
  after changing those sources (`--check` compares the checked-in PNGs). The source already gives the panels
  normalized UV0 and sends the end posts and top faces into the cream rail at v=.995. Preserve these UVs,
  horizontal repeat and vertical clamp; the generic metre-tiled material loses that frame and aliases the boards.
  The normal zone importer prepares the master and its two textures before loading the versioned instance
  (#2506). The importer's `--check` verifies the generated graph against the checked-in PNGs. To rebuild the
  instance after changing its spec, use `build_materials.build_entries` with the instance and its generated master.
  Existing mesh bindings and geometry stay valid. The maps include the original roughness, but the web's
  sub-millimetre bump-normal relief is not ported here. Peab-derived visual dimensions remain *guess*.
- **Visit-flat parquet (#2605).** The Hus L export embeds the colour and roughness canvases from
  `parquetSurface(STANDARD.parquet)` with the source 1.2 × 4.4 m repeat. Interchange keeps them on its imported
  material for the standard three-stave oak floors and stair treads in L1004 and L1201.
- **L1007 parquet (#2487).** Interchange uses the source Ek Chalk colour and roughness canvases on the five L1007
  floor plates, with their existing metre UVs and 1.08 × 4 m texture repeat. The distinct export key keeps the
  stair treads on their existing procedural material and the visit-flat finish on its own source textures.
- `rules`: key → material. The tile key `std_ffffff_r100_m0_tex` is shared by the hall and wet-room floors, the wall
  tiles, the splashback, the patio paving and the screen walls, so its rules add a `mesh` selector (the StaticMesh
  name is the id of the first export node that uses it). The last rule for that key has no selector and catches any
  other surface with white wall tiles. A sibling a selector misses therefore renders as white tiles: until #2416 Hus L's
  patio fences and roof-terrace screens (one merged mesh, `mesh_l0_xm1509_z1425_y563`) did, while L1007's screen walls
  were boards. The coverage check now fails when meshes drawing the same web canvas (a look's `mapIndex` in
  `measurements.json`) reach different materials in any zone; the portik paving and the visitable flats' wet rooms
  have canvases of their own and are #2442.
- **Furnishing rules (#2395).** A rule may also give one furnishing mesh a hand-made material. The fruit bowl's copper
  wire (`std_c8845e_r22_m90_ds`, mesh `^furn_fruitbowl_`) wears `MI_LundenCopperWire`: `M_LundenSurface` with the
  web's colour, roughness and metalness. Two instance fields support it:
  - `"twoSided": true` sets the instance's two-sided override, for the open wires and band seen from inside;
  - `"raster": "<reason>"` is stamped as `Lunden.Raster`, and `prepare_nanite_materials.py` sends every mesh wearing
    such a material to the raster path. At the coffee-table view the 1.7 mm wires are about one pixel wide, and Nanite
    simplified some of them away.

  `tests/test_furnishing.py` checks every such rule in every level (see [Furnishing](#furnishing-and-pictures-2289)).
- `defaults`: keys left on Interchange's instance, each with a reason (plain opaque fittings, transparent and
  emissive fittings, textured fittings that belong to furnishing #2289, grass for #2281).
- **Standard glTF translucency (#2459).** `material-map.json` names a shared generated master under
  `gltfTranslucency`. The importer re-parents each zone-owned, alpha-blended instance of Interchange's lit
  `M_Default` onto `M_LundenGltfSurfaceForward`, a copy with Surface ForwardShading
  (`TLM_SURFACE_PER_PIXEL_LIGHTING`). The source colour, roughness, opacity, maps and blend/two-sided overrides
  remain part of the imported instance. Unlit, masked, opaque and specialist graphs keep their own material
  paths. The patio pint glasses and Bestå crystal shared this rule until #3146 (see Crystal glasses). `import_world.py --check` checks the saved
  instances after reloading each zone. Use a game viewport for colour acceptance. On the fixed June scene
  the SceneCapture2D pass gave much darker glass than the game viewport at the same camera and material.
- **Crystal glasses (#3146).** The web's crystal drinking glasses (`phys_f5fafb_*_ds`: the Bestå cabinet's twelve,
  the life and kitchen-cabinet glasses, the patio pints) wear an `instanceOverrides` copy on
  `M_LundenGltfCrystal`: the common forward master with its diffuse light plus `crystalEdge`, which raises the
  opacity and dims the colour by (1 - |N.V|)^exponent, so rim and silhouette show as on real glass. On the common master
  their lit colour equalled the white cabinet behind them and the Bestå glasses all but vanished. The numbers are a
  *guess* fitted in the game viewport; `tests/test_crystal_glasses.py` checks the slots and takes the cabinet view.
- **Diffuse light on translucent glTF surfaces (#2810).** The game's ambient is a post process
  (`M_LundenWindowDaylight`: the hemisphere cube x `WindowAmbientFill`, and in a flat the web's window light) on the
  GBuffer's opaque pixels; the sky light is off. A translucent surface is not in the GBuffer, so in the shade it got
  only the direct lights: the bread bag's print was black in the shut pantry. `translucent_light.py` adds the same
  irradiance (no screen AO) x BaseColor x (1 - Metallic) x `View.OneOverPreExposure` (the post process's own factor; #2811:
  without it the term was about 6 x too weak and the drinking glasses grey and solid, the bread bag dark; with it twice
  both white) to the emissive of `M_LundenGltfSurfaceForward`, read from
  `MPC_LundenWeather` and the export's `site.windowDaylight` (`set_translucent_light`; the master's spec hash follows
  it; set in code, not in `material-map.json`, whose hash is in every zone's import stamp). The translucent blend weighs it by the surface's opacity. It covers every instance on the common master: the
  bread bag and its print, the textured curtains, the Snorlampan shade, the taps' water, the coffee jar, the
  shower glass and the untextured glass. The portico pane (`M_LundenPorticoGlass`, not in `translucent_light.MASTERS`)
  keeps its #2454 calibration. An existing master gets the term in place, so the imported instances keep their parent.
- **Patio beer (#2440).** `instanceOverrides.entries` keeps the beer's own glTF properties and intentionally
  draws it opaque. The web material is 88% opaque. The two glasses stay translucent through the shared master.
  The importer applies the beer rule before the common master selection and the Nanite step. The export
  coverage check requires at least 85% source opacity for this kind of override. The exposed tint can still
  differ from the web because the web blends the bottom of the glass into the beer.
  [Original patio verification](../verification/2440/README.md).
- **SKOGSGRÄNSEN mirror tint (#2490).** The web draws the copper mirror over the secretary
  (`src/keycabinet.js` skogsgransen) as a planar `Reflector` (an unlit picture of the room, overlaid with `#d6c2b6`)
  under a translucent tint (texture alpha 0.30 at the top to 0.62 at the horizon). The export carries the tint as the
  opaque key `std_ffffff_r15_m0_tex_t<hash>` (alpha only in its texture; the hash of a canvas texture follows the
  browser's `toDataURL` PNG bytes, so it changes between browser builds and the map matches any `_t<hex>`, #3180), which
  Unreal lit opaque with roughness
  0.15: too bright by day (2.8 × the web at the top) and, on older lighting, a white lamp lobe in the evening. An
  `instanceOverrides` entry re-parents it (zone `l1007` only; the key exists nowhere else) onto
  `M_LundenMirrorTint`, a `gltf-mirror-tint` copy of Interchange's `M_Default`: BaseColor = alpha × tint ×
  lerp(`tintNight` 1.01, `tintDay` 0.9, `Daylight`), Emissive = (1 − alpha) × `#c87a46` × lerp(`reflectNight` 0.395,
  `reflectDay` 0.239, `Daylight`) × the display gain, Specular 0. `#c87a46` stands for the web's reflector picture in
  this view (its `#d6c2b6` overlay over the warm room), fitted to the web's orange glass. There is no live mirror image (an intentional
  deviation: the web's picture here is dim and mostly hidden by the tint; a scene capture would cost a second scene
  render). The gains are a calibration (*guess*) in the ordinary Windows game view at Hög against the web's locked
  stairs camera on 21 June; the higher night values make up for Unreal's darker evening room. The shared mirror glass
  key (`std_ffffff_r5_m10_e4a4a4a…`: LINDBYN, NISSEDAL, bathroom mirror cabinet, pineapple) is unchanged.
  [Verification](../verification/2490/fix/README.md).
- **Hus L portico door pane (#2454).** An `instanceOverrides` entry re-parents Hus L's `std_9fb4bf_r5_m30_a35`
  (the moving portico door pane, `src/core.js` makeDoor, opacity 0.35) onto `M_LundenPorticoGlass`, a
  `gltf-surface-forward` copy whose opacity is the imported opacity × lerp(`opacityScale.dark` 1.52,
  `opacityScale.daylight` 0.50, `MPC_LundenWeather.Daylight`): effective 0.175 by day and 0.532 at night
  (*guess*, calibrated). Unreal's forward pane let too much of the lit stairwell through after sunset (1.51 × the
  web's luminance at 18:15) and too little by day (0.79 at 14:00). In the ordinary game view at Hög, the locked
  `door-glass` crop is now 1.02 at 14:00 and 1.03 at 18:15. The same key in Hus A, B and C and the park doors (zone
  `kvarteret`) keeps the shared forward master. [Verification](../verification/2454/windows-game-view/README.md).

The clear window/door glazing master `M_LundenGlass` now uses Surface ForwardShading (#2388). Its existing
`MI_LundenWindowGlass` keeps the web's `#a9cce3`, opacity 0.1 and roughness 0.02, and the native specular choice 0.5.
The material map, imported mesh bindings, exposure and other material graphs are unchanged. A glass-only hash input
invalidates this one master; the builder and `--check` also inspect the actual translucent blend and lighting mode,
so a current metadata stamp cannot hide the old volume setting. Rebuild/save only this master under its LFS lock;
there is no geometry or material-map change requiring reimport.

The no-save mode comparison on the current Linux CPU profile brought the locked patio door and living-room window
regions within ±15% of the web in luminance and mean pixel HSV saturation. The upper-window region still failed
saturation (1.332 of the web, luminance 1.011), so this candidate alone is **not full #2388 acceptance**. This is a
surface-lighting change, with no RGB/exposure fit and no claim to implement the web's room-probe reflection or the
broader transparent-material work in #2459. Saved/reloaded product and furnishing/wall regressions require actual
native verification; source checks are not that evidence.

**Evening layer (#2488).** On the web the glazing (`M.glass`) mirrors the lit room at night (`src/roomprobe.js`
`windowReflect`, `ROOM_PROBE.window`): its opacity rises from 0.1 to 0.34 and the room probe's diffuse irradiance
(× gain 3) makes it a pale veil; the web blends it after tone mapping (it renders straight to the canvas). The
master reproduces it with `build_materials.py` `EVENING`: a Custom node computes the strength from
`MPC_LundenWeather.DuskLight` (the web probe's sky value; `edge` 0.06–0.4, smoothstep), custom primitive data 0 `RoomDark`
(× `unlit` 0.3 when the visitor's room is dark; not a collection: `M_PatioGlass` already reads two, the engine's limit) and whether the camera is inside Hus L (`Box0`; outdoors the glass stays
as it was, #2388). The opacity is `lerp(Opacity, 0.34, s)` (the Custom node "Lunden evening glass opacity", which
`glass_ok` and `patio_glass_runtime.py` require) and the emissive is `EveningGlow × s`. `EveningGlow` (1.2, 1.2, 1.2) is
a *guess*: neutral like the web's measured veil (.84:1:.90; that exact colour left the brick grey, the first green-heavy
(1.3, 1.5, 1.1) gave an olive cast), at the level nearest the living-room crops at 22:00 in the game's locked exposure; a constant in linear HDR
cannot match the web's post-tonemap blend over both dark and bright backgrounds (see the verification).
`build_window_mirror.py` places `BP_LundenWindowMirror` in `Level_l1007_interaction` with that level's glazing actors
(`Panes`): every 0.2 s it writes `RoomDark` 0 to them when a visible, switched-on `BP_LundenLamp` stands within 3.5 m (*guess*) of the player's camera, else 1 (the native
port has no room zones). Glass outside that level keeps 0 (lit), as the web's other units. Captures pass their eye through
`capture_light.settle_furnishing_lights(world, eye)`.
[Verification](../verification/2488/README.md).

`scope` lists the zones and node kinds whose keys count as building and ground surfaces. Before an import, after the
export, run the coverage check (no Unreal needed):

```text
python3 tools/unreal-engine/tests/test_materials.py [<export dir>] [--table]
```

It fails when a key on those nodes has neither a rule nor a default, a rule names an unlisted material, a `mesh`
selector selects nothing (a moved surface changes its id), an instance names an unknown parameter, or an entry that
says *guess* has no assumption, or (#2416) meshes sharing one web canvas reach different materials, or (#2448) a rule
sends a double-sided web surface (GLB `doubleSided`, the export's `_ds`) to a single-sided material. Interchange's own
instance keeps the glTF flag, but a hand-made instance is single-sided unless its entry says `"twoSided": true` (or its
master is two-sided; the river masters always are). The garage box's retaining walls face into the box, so with a
single-sided `MI_LundenBrickHistoric` the park saw the terrain's grass step 4 cm behind them. `MI_LundenBrickHistoric`,
`MI_LundenFacadeBrick`, `MI_LundenRoofFeltAHus` and `MI_LundenRoofSeam` are two-sided for that reason; a rule that
really needs only one side names why in a `singleSided` field. `build_materials.py` skips an asset whose `Lunden.SpecHash` matches its entry, so a
second run writes nothing; `--force` rebuilds in place and `--check` verifies existence, spec hash, metadata,
parameters and the persisted Nanite usage without writing. Take `git lfs lock` on every `Materials/*.uasset` before a
build that writes. Results are in [the #2282 verification](../verification/2282/README.md).

**Collection GUIDs (#2408).** A `CollectionParameter` expression stores its parameter's GUID and looks the name up
through it when it loads. A collection rebuilt with new parameter structs leaves its readers pointing at nothing. Before
#2381 kept the structs, `MPC_LundenWeather` got new ones on every rebuild. The expression then loads as parameter
`None`, and the material either fails to compile or reads 0:
- the river rendered the default grey (#2408);
- the foliage wind read 0 (#2383).

The shared `python/collection_ids.py` gives each builder two rules:
- `ids()`: the GUIDs of the parameters the material reads go into its spec hash or stamp, so a changed GUID rebuilds
  it on the next normal run (no `--force`) and `--check` fails until then;
- `unresolved()`: the material's collection expressions that already name nothing, which `--check` reports and which
  force a rebuild whatever the hash says.

Rebuilds clear the whole graph (`clear_graph`), because `delete_all_material_expressions` can leave an orphaned
collection expression behind.

Where it applies:
- `build_materials.py`: GUIDs in the spec hash of `M_LundenGrass` (`Month`) and the river materials (`SunDir`,
  `Rain`, `Snow`; the edge also reads `Month`), and `unresolved()` in `--check` and the skip test;
- `build_facade.py`: the `MPC_LundenWeather` GUIDs in its stamp. `MPC_LundenFacade` lies in its own folder, so the
  file hashes cover it;
- `build_lighting.py`: `unresolved()` on `M_LundenPrecipitation` and `M_LundenClouds` (their GUIDs stay out of the
  lighting spec hash, which CI recomputes without Unreal);
- `build_vegetation.py`: GUIDs in the master's spec hash since #2383.

The patio compositor's GUID-bearing collection lives in `Lighting/MPC_LundenPatioGlass`, versioned
with the neutral tonemap (#2548). The atlas and AO textures are generated before import or Lighting
first loads its authored dependencies. The saved pose controller includes the collection path in
its build signature so existing generated copies rebuild when that binding changes. Changes to
authored Lighting assets use the Windows LFS build and separate fresh-process check (#2492).
The wall and furniture-contact AO tables live in the generated lossless float32 texture
`Generated/PatioGlass/T_PatioAOData` (256 texels wide, `TC_HDR_F32`, nearest, no mips, never streamed), read
with `AoData.Load`, not in `static const` shader arrays. The arrays gave FXC 5,688 indexable literals against
its 4,096 limit, so `M_LundenNeutralTonemap` had no `PCD3D_SM5` variant (#2555, #2585). The texture holds the
same float32 values as the old literals.

Blueprints read collections by parameter name and are not affected. Verification:
[#2408](../verification/2408/README.md).

**Patterned surfaces: brick, roofs, asphalt and paving (#2318).** Until #2318 the façades of Hus L and A/B/C were
white in Unreal: their keys (`std_ffffff_…_tex`: white times a canvas) fell to Interchange's instance, which keeps the
white and loses the canvas, and the site's asphalt shared the tile key `std_ffffff_r100_m0_tex` and got the wall tiles.
`test_materials.py` now finds every such look from the export itself (`materials[].looks`, never a key list): a look
whose class is `brick`, `roof`, `asphalt` or `paving` (from `surface`, from the map names `roof-surface` and
`asphalt-aggregate-colour`, or from another look drawing the same canvas) and that has a colour map must reach, on every
mesh of every zone that shows it, a material whose `surface` field names that class. Otherwise it fails with the
zone, mesh and the material it reached. A look without a colour map (Hus L's plain brick pilasters, a plain asphalt
path) is drawn in full by Interchange's instance and may stay. The wiring at `7e3faf58`:

| Web surface | Key (mesh selector) | Material | UV unit (measured on the export) |
|---|---|---|---|
| Hus L brick (`exterior.js` brickMat) | `std_ffffff_r100_m0_tex_ds` | `MI_LundenFacadeBrick` | 1.04 m × 0.6 m |
| Hus A/B/C brick (`surroundings.js` facadeTexture(true)) | `std_ffffff_r95_m0_tex` (the Å-husen body) | `MI_LundenFacadeBrickAHus` | 3 m (a bay, a storey) |
| retaining walls, school wall (historicBrick) | `std_ffffff_r95_m0_tex_ds`, `std_ffffff_r95_m0_tex` (school wall) | `MI_LundenBrickHistoric` | 2 m |
| Hus L felt roofs | `std_616870_r90_m0_tex` | `MI_LundenRoofFeltHusL` | 8 m × 9 m (roofUV felt) |
| Å-husen felt roofs | `std_8b9095_r90_m0_tex_ds` | `MI_LundenRoofFeltAHus` | 8 m × 9 m |
| old S:t Lars standing seam | `std_43494e_r70_m15_tex_ds` | `MI_LundenRoofSeam` | 4.8 m × 6 m (roofUV metal) |
| site asphalt | `std_ffffff_r100_m0_tex` (`mesh_site-asphalt_*`) | `MI_LundenAsphalt` | 1 m |
| street asphalt patches | `std_cecece_r75_m0_tex` | `MI_LundenAsphaltPatch` | 1 m |
| Hus L terrace paving, courtyard slabs | `std_ffffff_r100_m0_tex`, `std_ffffff_r95_m0_tex` (by mesh) | `MI_LundenPatioPaving` | 1 m |
| courtyard brick pavers (herringbone) | `std_ffffff_r90_m0_tex` | `MI_LundenCourtBrickPaving` | 1 m |
| cobbled corner | `std_ffffff_r80_m0_tex` | `MI_LundenCobbles` | 1 m |
| street yard and bike place | `std_(f3efe6\|fdfcf8)_r85_m0_tex` | `MI_LundenStreetPaving` | 2.4 m |

`M_LundenTiled` draws in UV units, so these instances give `Size` and `Joint` in the web's own UV units (a Hus L brick is
0.25 × 0.125 units, the 8 px joint 0.0156), which keeps the web's brick and joint proportions on every surface. Colours
are the canvases' (a roof's face and seam are its key colour times the roof map's linear face 0.613 and seam 0.300).
The courtyard pavers' per-brick jitter, the herringbone (drawn as running bond), the cobbles' round stones (square setts), bump relief, moss,
the asphalt's tracks and cracks, and roof mottle are not drawn: *guess* in each entry's `assumption`. Left on the
import default: the old S:t Lars bays' painted window grid (`std_ffffff_r95_m0_tex`, no class) and the school façade.
The three running-bond brick instances use `FilterBrick` to integrate mortar over the pixel footprint. Close up, two
more parameters give the web's softer joints (#2393). The web's 256 px canvases (512 px on Hus L) box-filter their 1.5-2 px
joints, and the GPU then magnifies them bilinearly. `TexelBlur` (UV units) stands for that blur: 1.3 texels, the
canvas's 1.73 less what Unreal's own anti-aliasing adds. It replaces the pixel footprint only while it is the wider of
the two, so distant walls keep the plain integration. A narrower distant footprint brought #2318's moiré back on Hus
L's courtyard façade. `BedJoint` sets the bed joint apart from the head joint: the Å-husen and the retaining walls draw
1.5 px bed and 2 px head joints. Check joint share and lightness against the web with
`PLAYWRIGHT_MODULE=… node tools/unreal-engine/tests/brick-joints.cjs DIR crops.json --check` (web-/unreal-<shot>
pairs, crops that hold only brick; Otsu split of L*): [#2393](../verification/2393/README.md).
**Paving joints (#2497).** `FilterJoint` runs the same footprint filter on a running-bond surface that is not brick,
without the brick's clear-day AO. `MI_LundenExposedPatioPaving` (the courtyard walks and the L1007 and Hus L patios and
terrace) uses it with `Joint` = `TexelBlur` = 1/160 m: `src/patio.js` pavingTexture draws the nominal 8 mm joint as one
pixel of a 160 px/m canvas, which the web then mipmaps. Point-sampled 8 mm joints under a 1–3 cm pixel footprint broke
into a regular raster of dark dots with FXAA (the #2428 Linux profile) and slightly dashed, too dark joints with TSR.
[Verification](../verification/2497/fix/README.md).
**Per-brick colour (#2427).** The web's brick canvases give every brick its own colour with
`THREE.Color.offsetHSL((rand - 0.5) * range, …)`: `src/exterior.js` brickTexture (Hus L: hue 0.02, saturation 0.1,
lightness 0.07) and `src/surroundings.js` facadeTexture and brickCourses (the Å-husen and the retaining walls: 0, 0.1,
0.08). three.js offsets the HSL of the *linear* colour. `M_LundenTiled`'s `HueJitter`, `SaturationJitter` and
`LightnessJitter` are those full ranges, and the shader (`TILED_HSL`) does the same arithmetic per cell on the linear
face colour. The cells therefore get the canvas's distribution, and the linear mean stays the face colour. The three
brick instances keep `Variation` 0; it scaled lightness only. The jitter fades with `FilterBrick`'s `detail`, like
`Variation`. `python3 tools/unreal-engine/tests/test_brick_colour.py` reads the ranges and base colours from the web
source and fails when an instance drifts. It also checks a Python port of `TILED_HSL` against three.js's `offsetHSL`.
`brick-joints.cjs --colour-check shot/crop` compares the per-brick spread of L* and hue in picture pairs, ±20 %:
[#2427](../verification/2427/README.md). The actual court
paint from `src/basket.js` lies across the adjacent `l1007-entre` and `omgivning` zones. Verify its paint and clearance
against the web geometry with `node tools/unreal-engine/tests/court-markings.test.mjs` after exporting both zones.
Verification: [#2318](../verification/2318/README.md).

### Vertex colours (#2321)

Many web materials take their colour from the mesh's vertex colours (`vertexColors: true` on a white or light base
colour): the sill and pot plants' leaves and flowers, the fruit, the river bridges' railings (`src/riverbridge.js`), the
vents, the Weber grill, the Christmas tree, the core stairwells' walls, the door fittings' key slots. The door handles
themselves are brushed steel (`src/doorfittings.js`: `0xc9cdd0`, metalness 0.72, vertex colour 1): they look black on
the web at night only because the web's metals reflect no environment; Unreal's are steel-grey, unchanged by #2321. The
export keeps the colour attribute (`COLOR_0`) and marks the key `_vc`, and Interchange imports the colours onto the
StaticMesh, but its glTF masters (`/InterchangeAssets/gltf/M_Default`, `M_Unlit`; probed on 5.8.4) multiply them only
in `MF_BaseColor`'s base-colour-texture branch (static switch `bHasBaseColorTexture`, on for the furnishing images of
#2289). Every other vertex-coloured key rendered as its plain base colour, so the plants, fruit and railings were
white. Keys whose colour sits in the base colour (Hus L's entrance plants in `exterior.js`, `std_3f7a3a_r80_m0_ds`, and
the hedges, `std_78a64b_…`) were unaffected, which is why they were green.

- **Masters.** `build_materials.py` builds `M_LundenGltfVertexColor` and `M_LundenGltfUnlitVertexColor` (graph
  `gltf-vertex-color`): a duplicate of Interchange's master (`from`) whose `BaseColor` (unlit: `EmissiveColor`) output
  goes through one Multiply with `VertexColor`, with the Nanite usage flag. A copy keeps every parameter name, so an
  imported instance keeps its values on it. Its spec hash includes the engine version, so an engine update rebuilds it
  from the new engine master. `--check` also fails when the output is not multiplied by the vertex colour.
- **Import.** After the rules, `import_world.py` re-parents every imported instance of the zone whose key matches
  `material-map.json` `vertexColor.match` (`_vc`) and whose `bHasBaseColorTexture` is off from its Interchange parent
  (`MI_Default_Opaque`, `…_DS`, …) onto the copy of its master listed in `vertexColor.masters`, and copies the parent
  chain's blend, two-sided and mask overrides onto the instance itself (the asset name, the key, is unchanged). An
  unlisted master fails the import, and `--check` fails on an untextured vertex-coloured instance on a master without
  vertex colour (`LUNDEN_IMPORT_VERTEX_COLOR`). Textured ones stay on Interchange's master: a copy would multiply them
  twice. The map's hash changes with the section, so every stamped zone is imported again; the importer version is
  unchanged.
- **Coverage.** `tests/test_materials.py` reads every zone's GLB: each key with vertex colours (`_vc` or `COLOR_0`)
  must get a rule's material that multiplies the vertex colour in (a `gltf-vertex-color` master, or a grass instance
  with `VertexColorWeight` above 0), have a base colour texture in the GLB, or match `vertexColor.match` with the glTF
  master Interchange gives it (by the material's extensions: unlit, transmission, clearcoat, sheen, else `M_Default`)
  listed in `vertexColor.masters`. The export of `816b695d` has 56 such keys in 7 zones (64 zone instances, 6 of them
  textured), all on `M_Default`. That historical export flattened untextured `MeshBasicMaterial` to lit Standard;
  #2453 now preserves all source Basic keys as unlit, including untextured vertex colours (see above).
  The model zones with their own importers (the cats, mallards, ponies, squirrels and the river's fish and flora:
  `import_skeletal_zone`) are left out: each keeps COLOR_0 on its own generated copy of the vertex-colour master or graph
  and fails its own `--check` without it (#2801).
- Hand-made materials of the rules ignore the vertex colour unless their master reads it; the lawns' grass master has
  `VertexColorWeight` 0 and no lawn key is vertex-coloured. The vegetation's leaf cards keep `MI_LundenLeaf` (#2281),
  which multiplies the vertex AO. Textured keys with vertex colours (`…_vc_tex_t…`: the sofas' upholstery, the garage
  signs) keep Interchange's textured branch, which already multiplied them; their darkness is #2322. Results:
  [the #2321 verification](../verification/2321/README.md).

### Buildings: Hus L, Hus A/B/C and the garage (#2279)

For facade materials and dusk lighting (#2324), `measurements.site.facadeLighting` carries the desktop web scene's
per-pane room boxes and wall fixtures. A/B/C glazing carries its originating building through the shared glass mesh.
The garage retaining wall’s park windows share this draw call; their panes carry house `G` with the web’s rooms behind them (#2456): 14 rooms in seven windows (the eighth, 0.97 m wide, is below the web’s minimum pane size), never dusk-lit, and no lit windows or lenses. Export `hus-l` for House L and `kvarteret` for A/B/C. Positions use Unreal
world centimetres and horizontal unit normals use Unreal X/Y. Pane height and width are half extents. The floor,
ceiling and lateral limits are offsets from the pane centre. Each pane retains the shader's seed, room colours,
dressing and coverage from `src/interiormap.js`. `roomLevels` gives both endpoints of its day/night blend.

House L marks its selected evening glass with `duskLit`. With power, use `facadeGlow.on` as the strict night-fraction
threshold and its window colour and emissive intensity. The same threshold switches House L's wall-lamp glass.
The facade wash and ground pools use `wallLight.on/off` hysteresis and `fade` seconds. A/B/C's loggia lamp glass follows
that hysteresis. `fixtures` gives the emitting face and orientation of each street entrance, gallery, patio and loggia
wall lamp. Native radiance is a *guess* until the paired camera exposures are checked.

A/B/C and the external neighbouring buildings carry the actual `windows` light quads from `buildWindowLights`, including the exact routine shared by the
panes of a detailed opening. The quad’s `routine` indexes `schedule.routines` by the web seed key. Use its local-hour
intervals, fade and TV settings as in `src/windowschedule.js`.
At night fraction `n = 1 − daylight`, hall intensity is `0.85 n` and a residential light scales its scheduled level by
`0.25 + 0.75 n`. Each quad exports `localPower`: true for A/B/C, false with house `external` for neighbouring buildings. A local power cut extinguishes only local quads, matching the source `habit.house` gate. External quads retain their original geometry, routine keys, colours and TV state; no new brightness or schedule is introduced (#2421). The source data can be inspected independently of the Unreal
material and Blueprint build.

`build_facade.py` generates `/Game/Lunden/Generated/FacadeLighting/Level_facade_lighting` after
`build_lighting.py`. Each pane uses its actual facing triangle(s) and per-face material inputs. The four
wall/pool meshes keep the web triangles, opening cut-outs, terrain heights and UVs. One Blueprint drives
their latch and fade. Each `surfaces` entry carries the web material's own `colour` and `peak`, packed with the
falloff as custom primitive data. Since #2397, exporting `gard` adds `courtyardBollardPools`, the courtyard
bollards' ground pools from `src/courtyard.js` (`COURTYARD.bollards.pool`). They are hidden by day and therefore
absent from the gard GLB. They use the same additive material and the wall lamps' latch, because the web fades
both from the same night fraction. `facade_scene.validate` refuses an export whose `bollardLight` on/off/fade
differ from `wallLight`. The web fades the pools into its scene fog (`fadeGlowWithFog`). Unreal relies on its own
translucency fogging, which has not been compared at a distance. Since #2430 `gard` also adds `bollardBands`: the
upright triangles of the band under each bollard's cap (`courtyard.js` keeps the merged mesh in its group's
`userData.bollardBands`), moved 1 mm out along their normals to clear the imported band. `COURTYARD.bollards.band`
holds the switch both versions read: `lit` while the night fraction is strictly above `on` with power, else `off`,
with no latch or fade. `build_facade.py` draws the mesh with the opaque unlit `M_Facade_band`, whose custom primitive
data carry the threshold and both linear colours; it uses the lens materials' exposure-dependent radiance gain.
Since #2450, `gard` exports the pergola bulb switch and both distance meshes as `pergolaBulbs`. Its static
GLB omits the former always-dark copies. The facade level uses the same strict night and power switch as
the web, with its exact source colours. The masked material measures from the camera to each pergola's box
and uses the source's complementary 4×4 Bayer fade over 18–24 m. EyeAdaptationInverse cancels the camera
exposure before the native tonemap. [Windows captures and mesh controls](../verification/2450/README.md).
A capture shot's `power: 0` (`capture_lighting.py`) sets `PowerAvailable` to 0 for a power-cut picture.
The material and Blueprint share `MPC_LundenWeather.Night`, `Hour` and
`PowerAvailable` (1 for normal power, 0 for an outage). The individual panes and lenses have no ticks or collision.
To compare the material code in WSL run `python3 tools/unreal-engine/tests/facade-shaders.py <export>/measurements.json`
with `glslangValidator`, `vkrunner` and a Vulkan device, including Mesa lavapipe. Add `--dxc <path>` to compile
the same functions as Direct3D SM6 pixel shaders.
For native verification, rebuild the lighting and facade with NullRHI (#2504). On Windows use
`tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_facade.py`; on Linux use
`python3 tools/unreal-engine/run-linux.py python tools/unreal-engine/python/build_facade.py`.
Both commands default to NullRHI. Rebuilding existing glow meshes with RHI can crash Unreal 5.8.4
while replacing `SM_doorLampWash` render resources. After the successful build, compose the map under
its asset lock when needed. Run `test_facade_lighting.py` in a fresh editor to check the serialized
faces, wash/pool meshes and controller. Use a separate render process to capture the saved map.
Matched web/Unreal START images at 14:00 and November 18:15 and views of each house are the remaining visual checks.
Inspect the courtyard panes for frame occlusion, the entrance/gallery lanterns for apparent brightness, and the
clipped washes on walls and ground under the same exposure.

**Stairwells and entrance halls (#2431).** The web has no light source in the stairwells. `src/corehouse.js` (Hus
A/B/C, entrance shells included) and `src/core.js` (Hus L) bake the hall lamps into vertex colours and draw walls,
floors and flights with an unlit `MeshBasicMaterial`, so the lobby behind each glazed entrance glows at night. The
export gives them the key `bas_ffffff_r100_m0_vc_ds`, which only these four stairwells use. Imported lit, they were
dark in Unreal after dusk. A `material-map.json` rule now maps that key, and by `mesh` the four white ceiling lamp
discs (`bas_ffffff_r100_m0`, shared with L1007's fittings), to `Generated/StairwellMaterials/M_LundenStairwellLight`
(graph `baked-light`). Its unlit emissive is vertex colour × 2^-`EXPOSURE_BIAS` (`river_material.display_gain`, the
web's picture at the game's locked exposure, as the river in #2410) × (`POWER.emergency` + (1 − emergency) ×
`MPC_LundenWeather.PowerAvailable`). The fixed glazed panes beside the entrance doors (`bas_bfd3dc_r100_m0_a35_ds`, an
unlit 35 % pane on the web; Interchange's lit translucent instance darkened the hall to 0.7 × the web) get
`M_LundenStairwellGlass`, the same graph with `color` and `opacity` (translucent, raster path).
`import_world.py` builds the Git-ignored masters before importing `hus-l` or `kvarteret`. The two base masters read
`PowerAvailable` from the existing weather collection. Verification for the night bake is in [#2431](../verification/2431/README.md).

**Stairwell daylight (#2452).** The export marks the seven untextured stairwell meshes with the web's `dayK` attribute
and writes the per-vertex value to `TEXCOORD_0.u`. The importer gives these meshes full-precision UVs and
`M_LundenStairwellDaylight`. Its vertex shader applies the web blend before interpolation, dimming the lamp bake deep
inside a stairwell by day and adding daylight near the panes with the web's highlight shoulder. Exposure and emergency
power still multiply the interpolated colour. Unreal uses the existing weather collection's `Daylight` and the same
raw cloud-cover proxy as `DuskLight`, `max(Rain, Snow)`. The web can set raw cloud cover independently of precipitation.
`import_world.py --check` validates the saved graph and mesh assignments.

**Stairwell detail (#2521).** The web's fragment step (paint grain, the hand-height wear band on walls, polished patches
on floors and treads) follows in the same master's pixel stage. The export writes `site.stairDaylight.detail`: the
`STAIR_DAYLIGHT` numbers and `detailTexture()`'s seeded 64² RGBA texels as a lossless PNG with their texel hash. It also
writes `floors`, one list of storey floor heights per stairwell material (Hus L and each of A/B/C, as passed to
`patchStairMaterial`). Each stairwell mesh carries its list as `TEXCOORD_0.v` = index + 1; the decode also accepts a
flipped V. `import_world.py` imports `Generated/StairwellMaterials/T_LundenStairDetail` (linear, uncompressed, wrapped,
mipmapped) when its texel hash changes. The `Stairwell detail` Custom node samples it in web metres, with the
derivative wall mask and the same literals as the web. The web switches the detail off at its lowest quality level and
on phones (`minLevel` 1). Unreal draws it at every `graphics.quality`, also Lägsta (*decision*, reversible: two texture
reads per stairwell pixel, no material quality switch).

**Builders and zones.** `export-scene.js` builds, after the world and the room lights, what `main.js` builds next to
the world: the garage (`src/garage.js`, with its door and the park-level basement doors) and the four stairwells
(`src/core.js` for Hus L, `src/corehouse.js` for A/B/C including their entrance shells). Loading them afterwards keeps
the seeded random sequence of the l1007 zones, which stay byte-identical. Every object gets the builder it comes from
(`sourceGroup`): `exterior`, `visit` (L1004/L1201), `core-l`, `portik` (the portik's door), `surroundings` (Kv.
Lunden's own blocks and the garage box's walls in `src/surroundings.js`), `surroundings-site` (the same module's
terrain, streets, paving, trees and backdrops: `SITE_NAME`), `garage`, `core-abc`, and `world` for the rest. The
`l1007` zones take any part of `buildWorld` but never the extra builders. `l1007-entre` takes `surroundings*`, `hus-l`
takes `exterior`, `visit`, `core-l` and `portik`, and `kvarteret` takes `surroundings`, `garage` and `core-abc`. The
boxes (`zoneTable`) are generous guards and `from` does the sorting; the courtyard, parked cars and the rest of the
ground are #2280's zones `gard` and `omgivning`. The parked vehicles use their web near meshes and footprint boxes
in `kvarteret` (garage and storage), `gard` (courtyard bikes) and `omgivning` (street, racks and east parking lots).
Their part anchors and collision corners are recorded in `measurements.json` under `site.parkedVehicles`. The importer
makes the footprint boxes hidden BlockAll actors. Stored bikes have the web's existing cage boundary.
In Unreal (#2374, UE 5.8.4) the import gives 282 parked part actors on 94 meshes, all on the Nanite path, so they add
no per-actor draw calls and need no extra instancing or merging. `tests/test_parked_vehicles.py` is a Play In Editor
test (`run-tests.ps1 -Filter Editor.Python.Lunden.test_parked_vehicles`; a commandlet's editor world traces nothing).
It checks the web's model points against LOD0 within 1 cm and the 82 boxes as hidden BlockAll. It sweeps a standing
capsule onto one box per area and kind, and walks the game's own player into a street car, a street rack and a garage
rack on a flat test slab, because the zone levels alone have no walkable ground. The player stops 0.1 cm outside the
web's stopping line. Evidence: [docs/verification/2374/](../verification/2374/README.md).
The entrance plants use their near models. The `entrance-plants-far` distance stand-in stays in the web renderer.

**Garage baked light (#2404).** `src/garage.js` already bakes the fluorescent tubes' light into vertex colours and
draws the shell, bicycles, storage cages and signs with `MeshBasicMaterial`. Exporting the constructor's off-state
(`setLevel(0)`, colour multiplier 0.035) as a lit PBR material loses both that brightness and its independence from
daylight. `export-garage-lighting.js` observes the real on/off endpoints, restores the exact previous state, and exports
the full-on Basic colour with `KHR_materials_unlit`, vertex colours, maps, cage/spoke cut-outs and instance tints intact.
Garage-only material keys and `materials[].garageBake` keep this rule separate from stairwells and other zones.
The bicycle LOD material clones share their area's actual `Color` object (`src/garagelods.js`); the export follows that
identity to retain the same on/off endpoints rather than treating the restored off colour as an independent material.
`garageAlphaCutoff` records each source `alphaTest`. UE5.8.4's Interchange deliberately omits `AlphaCutoff` for unlit
materials, so the importer sets that existing `MF_Unlit_Body` parameter on the Generated masked instances; `--check`
requires the source value, actual masked mode and wired opacity-mask input. The source thresholds (spokes0.35, cages0.5)
are preserved; neither a new clipping threshold nor an authored master change is introduced.

`import_world.py` applies `garage_materials.py` only to these keys in `kvarteret`. Textured instances use the existing
Generated unlit-label master; untextured vertex-coloured instances use its equivalent built from the existing project
vertex-colour master under `/Game/Lunden/Generated/GarageMaterials/`. Both retain the source colour and apply the existing
display gain `2^-EXPOSURE_BIAS` and `PowerCut + (1-PowerCut)*PowerAvailable`. The actual source off/on ratios are 0.035
for area surfaces, 0.25 for tubes, and 1 for independent Basic materials which the web does not dim with `setLevel`.
The importer checks the source keys, parent graph, vertex-colour multiplication, texture branch and power parameter.
This is a full-on area snapshot, like the existing garage labels; dynamic presence sensors remain outside this port
(Later #2332). Cars keep their PBR materials; no native point-light or exposure calibration is introduced.
The material map and importer version stay unchanged: only a changed `kvarteret.glb` should require re-import, provided
the actual export proves every other zone byte-identical. `node tools/unreal-engine/tests/garage-lighting.mjs` checks
the real source setter and exact restoration; supplying an export directory also checks the actual GLB attributes,
unlit extensions, maps and cut-outs. `python3 tools/unreal-engine/tests/garage-materials.py` checks that missing/stale
or invalid source cut-offs fail before import. It also checks that the commandlet entry point runs once and that
reading an importer helper by module name does not start a second import (#2505). Source checks alone do not
establish native rendering parity.

**The split.** A merged mesh (the web bakes one mesh per material for all of Hus L, all of Hus A/B/C or the whole
terrain) that crosses a split zone's box is clipped at the box sides (vertical planes; attributes interpolated) and
each piece goes to the zone holding its centroid. A triangle is thus in at most one zone. Its node id comes from the
piece's own bounds like any other `structure`. A mesh inside one box stays whole (Hus L's façade batch is one node in
`hus-l`, the Å-husen batches are whole nodes in `kvarteret`). `source` names the builder module. The export prints
the split (at `28b1ad07`: 23 meshes cut, 5 pieces kept: terrain, asphalt and paving into `l1007-entre`, the box walls
into `kvarteret`), what no zone took by builder, and fails when anything of the buildings' builders is left over.
`check-export.mjs` checks that every node id is in exactly one zone and carries its file's zone.

| Zone | Nodes | Triangles | GLB | Import (UE 5.8.4) |
|---|---|---|---|---|
| `l1007-entre` | 4 | 43 | 7.6 kB | 5 actors, 0.6 MB |
| `hus-l` | 1,197 | 235,635 | 21.7 MB | 1,198 actors, 1,205 assets, 119.3 MB |
| `kvarteret` | 349 | 282,367 | 29.4 MB | 350 actors, 307 assets, 33.8 MB |

**Measurement rays.** `buildingProbes` defines 32 rays: per house the façades (north/east/west/south at the spandrel
of storey 2), the roof, the stairwell and the glazed entrance (from the core's `glass` hole), Hus L's two gables and
its portik (`expect: 'clear'`: the through-passage must stay open), and in the garage the floor, the deck soffit and
two walls from inside. The exporter casts them on the exported nodes of their zone, counting every face from both
sides, and writes `buildings` into `measurements.json` (hit point in m and cm, node id, material key).
`tools/unreal-engine/tests/test_exterior.py` traces the same rays in Play In Editor:

```text
copy tools\unreal-engine\tests\test_exterior.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_exterior
```

It opens `Level_hus-l`, streams the other measured zones in memory, and traces each ray with complex collision against
its zone's actors (the others ignored). A ray passes when it hits the same node (or one of its parts) within 1 cm of
the web's point, or nothing for `clear`. Two engine facts made the first run fail. First, a trace's complex collision
is built from the render LOD, which for a Nanite mesh is its fallback, simplified by default: 7.7 cm off on Hus L's
street façade, and thin rails and parts of the garage shell were gone. The importer keeps the full fallback since
version 5 ([Full Nanite fallback](#import-into-unreal-verified-2026-11-20), #2298), so the test leaves Nanite on: all 32
rays within 0.000 cm ([#2298 verification](../verification/2298/README.md)). Second, Interchange leaves complex
collision single-sided, so the A/B entrance glass (raster meshes, so not a Nanite effect) was not hit from the side its
faces turn away from. The importer makes it double-sided since version 6 (#2299), so the test changes nothing in memory
and fails on a single-sided imported mesh. A one-shot commandlet
capture with Nanite on draws Hus L's round stair drum and brick façade as loose panels
([picture](../verification/2279/unreal-start-nanite-fallback.jpg)), also with the full fallback, so the captures switch
Nanite off in memory; then they match the web. See the [#2279 verification](../verification/2279/README.md).
The panels are Nanite's unstreamed root pages in a commandlet, not a mesh fault (#2547).

**In the world map.** `world-levels.json` lists the three zone levels and `Level_exterior_collision`
([World map](#world-map-l_lunden-2278)). `build_exterior.py` builds the collision where the player can now reach:
a complex-as-simple copy of every imported mesh of Hus L's stairwell (`source` src/core.js), of Hus A/B/C's
stairwells, which open onto the garage on våning −1 (src/corehouse.js), and of the garage (src/garage.js), less the
nodes of the door leaves that open (#2314: every `parts` id of a `measurements.json` door row, 35 nodes; until #2314
only the portik's glazed door leaf was left out, by a hand-measured box, so it stood closed but passable), each with
double-sided triangles and Nanite off on the copy (so neither #2298 nor #2299 applies to it), hidden in game on the
imported actor's transform. The street west to the portik and the portik's floor are `build_site.py`'s ground
collision since #2280, which removed the two provisional street-level boxes placed here before. Since #2302 the same
builder also copies the buildings' outsides: Hus L's façades, loftgång, roofs, terraces, the neighbours' patios and the
portik (`source` src/exterior.js, 130 actors, 74 meshes, about 110k triangles) and Hus A/B/C's façades, loggias and
roofs (src/surroundings.js, 19 actors and meshes, about 46k triangles): 522 actors from 376 mesh copies in all. The
copies keep the web's openings, so Hus L's portik stays a through-passage; the garage door and the A/B/C entrances
block while closed and open with E since #2314 ([Doors outside L1007](#doors-outside-l1007-2314)).
Hus L's visitable flats (src/world.js visitFlatParts) get no copy. `tests/test_facades.py` (PIE on `L_Lunden`) places
the character 2.5 m outside each of the export's 16 façade and gable rays (four per house) and walks it towards a point
6 m inside: before #2302 it got inside at 15 of 16 points, now it stops at all 16 (22–30 cm before the ray's
façade point, 1.6 m past it under Hus C's south loggias), and the portik and the drive up to the garage door stay
passable: see the [#2302 verification](../verification/2302/README.md).
The exterior collision cache (#2477) keeps its output when both imports are unchanged. After a material-only
reimport, it can also keep the output if both imported GLBs have identical geometry fingerprints, the source package
hashes match their import stamps, and the collision packages are independent of other generated assets. The builder
checks the output hashes, door exclusions, engine and builder inputs before accepting a cache hit.
`tests/test_exterior_route.py` (PIE on `L_Lunden`) walks START → street → portik → through the stairwell door (opened
by id since #2314) → landing → passage → down the flight to våning −1 → through the basement opening into the garage
under Hus L, each checkpoint on its floor: see the [#2279 verification](../verification/2279/README.md). Since #2314 it
also walks at Hus A's closed entrance and at the closed garage door from outside (both stop the character), opens each
and walks through to a point inside ([#2314 verification](../verification/2314/README.md)).

### Höje å water materials (#2325)

The world export writes the near river's flow frame from `src/riverbridge.js` to the `bridges-water` mesh in
`omgivning.glb`. UV0 stores the integer and fractional parts of chainage / 8 to retain phase in half-precision
UVs. UV1 holds the downstream unit vector and UV2 carries signed distance across the channel and the bank fraction.
The `edge-land` mesh in `fond.glb` keeps its original vertex colours. Its UV0.x selects water-coloured vertices
at either water elevation using `RIVER_SURFACE.levelTolerance`. Roads, fields and riverbanks on that mesh retain
their shading. The export writes the wave, clock, bank, sky and calendar snow parameters to
`measurements.json → site.riverSurface`.

The normal import of either zone builds `M_LundenRiverFlow` and `M_LundenRiverEdge` under
`/Game/Lunden/Generated/RiverMaterials` and binds both keys through `material-map.json`. The standalone
`build_materials.py --check` also checks both graphs. The materials use world-space ripple
normals with distance and pixel-footprint filtering. A front-face Fresnel term adds reflected sky through Emissive
Color. It follows the weather collection's sun, rain and snow at river level. The near-water pattern moves downstream
and takes on the bank tint. The far continuation uses stationary world-space ripples. The far mesh also follows the
web's calendar snow fallback through the vegetation collection's Month. The web’s measured snow-depth driver has no
equivalent input in these collections.

**Display units and one reflection (#2410).** The sky term is in the web's radiance units, so the graph multiplies it by
`river_material.display_gain()` = 2^−`EXPOSURE_BIAS` (read from `build_lighting.py`, part of the spec hash): the game's
locked exposure is the web's exposure × 2^`EXPOSURE_BIAS`, and Unreal shows emissive as three.js does at exposure 1.
Without it the reflected sky reached the screen at 0.17 of the web. The water uses Metallic 0 with the web's metalness
folded into the diffuse colour (`COLORS.water` × (1 − 0.2)). The base water colour measured within ±4 % per channel of
the web in the valley and bridge views ([#2410](../verification/2410/README.md)).

The authored world provides diffuse environment lighting and disables environment reflections (#2424). The near river
uses a dielectric specular response for the existing directional light (#2362). The far water mask keeps Specular 0
and the surrounding land retains its default specular response, including when snow lies. The bank tint and reflected
sky still come from the river graph. The dots and leaves drifting past the bridge belong to the separate river habitat
effect ([#2665](https://github.com/solwation/lunden-3d-apartment/issues/2665)).

Run the two WSL checks after a world export. The first compares both GLBs with the source geometry and material
keys. The second needs Linux DXC and VkRunner. It compiles the generated material bodies to Direct3D SM6 and
SPIR-V, renders normals and reflected sky into a floating-point Vulkan attachment, and compares pixels with the
web helpers. On Windows, build and check the masters, import both zones, and compare views at the bridge, bank
and downstream continuation.

```sh
node tools/unreal-engine/tests/river-water.test.mjs
python3 tools/unreal-engine/tests/river-shaders.py unreal/Lunden/Import/measurements.json --dxc dxc --runner vkrunner
```

### Ground: terrain, streets, courtyard and Höje å (#2280)

**Zones.** `gard` (the courtyard on the garage box, box x −71…14, z 12.1…53 m) and `omgivning` (the rest of the drawn
terrain, `SITE.backgroundGround`) take the builders `world` (courtyard.js, boule.js, streetlife.js, world.js's ground
plates) and `surroundings-site` (terrain, asphalt, paving, street details); `omgivning` also takes what is left of
`surroundings` outside `kvarteret` (the Höje å bridges and water surface, the river park's paths and timber bridge,
the bus stop, street signs). Both are split zones listed after #2279's, so `l1007-entre` keeps the street in front of
L1007 and `kvarteret` the box walls; a merged mesh held by a later zone's box is still cut where it overlaps an
earlier split zone that takes it. All earlier GLBs stay byte-identical. `skip` (`SITE_SKIP` in `export-scene.js`)
leaves out what other issues own: vegetation for #2281 (trees, shrubs, pergola vines, hedges, shore growth, any
leaf-material mesh, the autumn's fallen leaves; since #2281 in the zone `vegetation`, [below](#vegetation-trees-shrubs-and-hedges-2281)), the backdrop houses and the land beyond the terrain (since #2323 in the zone `fond`, [below](#backdrop-houses-2323)), the east campus
car parks, school yards and the football site, the boule balls, the web's `… far` stand-ins and L1007's own outdoor
furniture (G11). Their material keys stay on Interchange's default instances (`material-map.json` is #2282's; its
`scope` does not list these zones yet).

| Zone | Nodes | Triangles | GLB | Import (UE 5.8.4) |
|---|---|---|---|---|
| `gard` | 25 | 62,456 | 5.6 MB | 26 actors, 45 assets, 4.5 MB |
| `omgivning` | 532 | 313,107 | 15.1 MB | 533 actors, 130 assets, 18.0 MB |

**Terrain: the web's mesh, not a Landscape (decision #2280, can be overturned in one sentence).** The terrain is the
web's own triangle mesh (`site-terrain-remainder` and `-southeast`, 4 m lattice near the block, river subdivisions,
holes under Hus C's stair pit), cut by zone. A Landscape would resample it onto a regular height grid: the vertical
steps at the garage box's retaining walls, the ramp's and the river channel's breaks and the holes would be lost or
blurred, and the heights would move away from the web's by up to the grid spacing. The mesh keeps every vertex where
the web has it, is built from the same source as everything else (nothing modelled twice) and needs no
Landscape-specific Python. #2281 reads the ground height by tracing the collision level below.

**Collision.** `build_site.py` reads `measurements.json` `ground.collision` (the export's walkable nodes of
`l1007-entre`, `gard` and `omgivning`: terrain, asphalt, paving, asphalt patches, the cobbled corner, park paths, the
road bridge's asphalt, the timber bridge, the bus platform and world.js's level ground plates under Hus L and its
portik; 31 nodes) and writes `Generated/SiteWorld/Level_site_collision`: a complex-as-simple, double-sided copy of
each mesh with Nanite off (so neither #2298 nor #2299 applies), hidden in game on the imported actor's transform.
The water surface, kerbs, street furniture and parked cars get none. It replaced the provisional street ground of
`build_l1007.py` (#2278) and `build_exterior.py` (#2279). The façades of Hus L and Hus A/B/C are `build_exterior.py`'s
since #2302.

**Control points and route.** `groundProbes` in `export-scene.js` defines ten `elevation` points, on terrain-mesh
vertices where the web's terrain is `data/elevation.json` itself (src/surroundings.js `elevationWeight` 1), and seven
`terrain` points where the web departs from the elevation data by design: the courtyard (model y 0 on the garage box,
`SITE.terrain.ref`) and the carved Höje å valley (`SITE.river`). The exporter measures each on the exported walkable
nodes and writes `ground` into `measurements.json` with the elevation value, the web's `groundY` and drawn terrain.
`tests/test_site.py` (PIE on `L_Lunden`) traces the same points against the collision level (5 cm against the
elevation grid or the drawn terrain, and against the export's own hit on the same node), checks each collision copy's
bounds against its visible actor, and walks the route START → street → ramp → courtyard → back → Sankt Lars väg → park
level → shore path → Höje å valley, each checkpoint within 20 cm of the web's surface. The drawn terrain lies 1 cm under
the elevation grid on purpose (src/surroundings.js `terrainSurface`). Results: [#2280 verification](../verification/2280/README.md).

**Paddock ponies (#2658).** `export-paddock-ponies.js` (with the `paddock` zone) writes one skeletal zone per pony,
`paddock-pony-zoey` and `paddock-pony-princess`: the web's `models/pony-rigged.glb` with its idle, walk, graze and (#2659) pet clips,
and each pony's palette atlas (`createPonyTexture`: coat, mane/points, eyes/hooves, star, muzzle by UV region) multiplied
into COLOR_0, so the generated vertex-colour master `M_PonyCoat` shows the same coat without a texture. It also steps the
web's own `Paddock` (`stepPony`: `decide`, `hop`, `driftPony`, the grass mask) for 300 s at 20 Hz on `parkGround` and
`treeFeet`, in summer daylight without rain and with nobody within `PADDOCK.curious`, and writes 5 samples a second
(position, heading, state) as `site.paddockPonies`; on its own seeded random, so the rest of the export keeps its
sequence. Since #2659 the sample includes the ponies' walks to their hay boxes and their portions (`feed`: the hay slot
while the state is `feed`).
`paddock_ponies.py` imports the zones through `import_skeletal_zone` (like the mallards) and `build_site.py` places both
ponies in `Level_site_collision`: `BP_LundenPaddockPony` follows the samples with its own frame-following `install_tick` (the mallards' patrol before #2662 baked their day; out,
a 3 s turn on the spot, back facing the way it walks, a turn again) and switches the clip per state.
`tests/test_paddock_ponies.py` (PIE on `L_Lunden`) checks both rigs, a walking, grazing and standing stretch (speed
against the web sample, clip, heading, hooves on the Unreal ground) and saves a picture of each from a recorded camera.
**Petting and hay (#2659).** `BP_LundenPaddockPony` is versioned (`/Game/Lunden/Paddock`, LFS) because
`BPC_LundenHand.TryUse` names it (`pony_hand.py`, after the indoor cat): its `Pick` box (the web's invisible pick box,
75 × 150 × 210 cm, query only, blocks only Visibility) follows the pony, so the hand's view ray hits the patrol and E calls
`Pet(From = eye)`, whatever the hand holds (as src/main.js). The patrol waits, the body turns to the visitor at
`PADDOCK.pony.turn` with the rig's pet clip for `PADDOCK.pony.pet` s, then turns back to the sample's heading and walks on.
A fresh pat (not one during a pat) counts in `Pets`, sets `Discovered` (`DiscoveryId` `pony:<name>`: the hook for
the bestiary's **Hittad** (#2667: BPC_LundenBestiary reads `Pets` and `DiscoveryId`; the ponies' cards are **Sedd** by sight since #2666); the score `ponyPets` waits for #2343), whinnies
(`pony_audio.py`: src/audio.js `sfx.whinny` baked per pony pitch, refuses to bake when the web body changed) and sends
ten hearts up (src/pingping.js `Hearts` at the pony scale: StaticMeshActors on the engine plane with the generated
pink `M_LundenPonyHeart` (lit, with a glow), turned to the camera; the web's alpha fade is their size). The hay: `export-paddock.js`
adds the web's two hay boxes (`src/paddockfeed.js`) to the `paddock` zone, `paddock-hay-box-<i>` and the hay
`paddock-hay-<i>` with its origin on the box floor; pony i eats from box i while its sampled state is `feed` and it is
not petted, the hay going down at `PADDOCK.feed.rate` a second, refilled `refillSeconds` after it ran empty, and the hay
actor's height scale follows the amount (the web's `aAmount`). Retraced, a feeding stretch keeps its heading to the box
with a turn on the spot before and after it.
`tests/test_paddock_petting.py` pats Zoey with real E presses and checks the hay.
**Shared clock, rain cover, winter, rugs (#2660).** The patrol plays its day on `BP_LundenSky.Hour` (the launcher's shared
room time), as the ducks and squirrels: the cursor is hour × 3600 × `Rate` wrapped onto the patrol, so every Windows client
sees each pony at the same place and a client that joins or reconnects reads it back from the clock; the hay is the
amount the day has there (`HayAt`, src/paddockfeed.js's rules run over the patrol in `build`). A pat holds the pony
(`Lag` grows) and it then walks `CatchUp` (25 %) faster until it is back on the clock; pats stay local to the client that
gives them. `ClockDriven` off (the older tests) gives #2659's local cursor and hay clock. The patrol ticks after the sky (a tick
prerequisite from `BeginPlay`), so it reads this frame's hour: before #3107 it was a whole frame behind whenever it
ticked first (0.7–1.7 samples at the test's 5 fps); a pony reaching cover plays its idle clip in the same step. `UpdateWeather` (every 0.25 s)
reads the sky's `Rain` and `MPC_LundenVegetation` `SnowLies` (the web's `snowLies`: real snow cover, else the snow
months). Rain: the web's `RainWatch` (`PADDOCK.rain` on/off/dry); when a shower begins each pony seeks cover with `chance`
(at least one), pony 1 after pony 0, and takes the web's best free place (two stalls under the shelter roof and four on a
ring under each shade tree, `PADDOCK.pony.gap` apart, distance plus a random share of 25 m); the random numbers come
from the shower's date and hour, so two clients that see the shower begin decide alike. Dry for `dry` s, it walks back to
where its day will be and rejoins it. Snow lying: both walk into their own stalls and stand facing out (in the first 2 s
of play they are put there at once, as the web's `restInShed` when nobody watches); the rug (`paddock-rug-<i>`, the web's
blanket geometry and colours, #1397) hangs on the pony (snapped to its actor; the static mesh and the rig share their local
axes, `RugYaw` 0) and the shelter's straw, garland and bulbs (`paddock-winter-decor`, `paddock-winter-bulbs`, #1345) show.
The web walks a straight line and its ponies pass through the shelter's plank walls; Unreal walks round them (#2952):
`export-paddock-ponies.js` `weatherRows` lays a 2 m grid over the paddock and, for every place and cell, the next cell of
the shortest clear way, string-pulled (clear: the web's `clear` — inside the fence by `keep` − 0.8 m, 1.6 m off trunks —
plus 0.6 m off the shelter's back and side walls and the trough); the export follows every route and fails on one that
does not arrive. The walks follow the ground by a trace on the camera channel (the pick boxes answer only the view ray).
`tests/test_paddock_weather.py` checks the clock and a reconnect, a shower with the walk on clear ground, the way back and
winter with rugs and decor, and takes the pictures ([#2660 verification](../verification/2660/README.md)).
**Curiosity, head turn and live motion (#2950, `pony_motion.py`).** `export-paddock-ponies.js` `motionRows` adds
`site.paddockPonies.motion`: the curiosity (`PADDOCK.curious`, the paddock's 290 waypoints, the watch times and turn),
the head turn, the 0.2 s clip fade, the grazing step's leg swing, `PONY_MOTION` (#2127) and the site wind's sway and
power curve. On its day (not at the hay, petted, sheltering or in winter) and with the visitor within `curious` the
patrol decides as the web's `decide`: the waypoint nearest the visitor (`apartCm` from the other pony's goal, read by
`ClaimGoal`), walked to by the web's `hop` (straight when the way is clear on the route grid's clear cells, `ClearWay`,
else the clear waypoint within 30 m nearest the goal); there it watches (idle clip, as the web's missing watch clip)
and turns its body to the visitor at 0.8 rad/s, decides again after 5–11 s, and when the visitor has gone walks home
to where its day has got to (`StartHome`, as from rain cover) and rejoins it (modes `curious`, `watch`, `home`). The
choice is local to each client, like a pat. `StepMotion` runs src/ponymotion.js `stepPonyMotion` and src/paddock.js
`animate` every frame (weight shift and resting hind leg, chewing, ears, the flies' tail swats and flattened ears in
the summer months, the tail's spring chain in `MPC_LundenWeather` WindX/Y with src/sitewind.js's sway and gust, the head
turn to a petting or watched visitor, and the slow grazing step's leg swing from the pony's own speed over the ground);
`Bones` turns the numbers into one rotator per bone (the web's local axes x/y/z are Unreal's X/Z/Y on the imported
skeleton, a mirror, so every angle changes sign). `build_site.py` generates `ABP_LundenPony_<name>` per pony skeleton in
`Generated/PaddockPonies`: the four clips through Blend Poses by bool at the web's 0.2 s fade (each restarts as it comes
in), then Transform (Modify) Bone additive in bone space per bone, reading the patrol whose `Bird` owns it; the catch-up
walk sets the figure's `GlobalAnimRateScale`. The rug takes the root's roll. Not ported: the mane in the wind and the
flies' skin twitch (the web's pony material uniforms; #3202). `tests/test_paddock_ponies.py` checks the approach, the
watch, the head turning to a player who steps aside, the crossfade of a pat at a slowed clock and the walk home; the
other paddock and bestiary tests turn `Curiosity` off.
**Shared with web players (#2962, `pony_share.py`).** The web shares its paddock between the players near it (#1644,
`src/paddock.js` `onNet` / `netTick`, room `cloudflare/paddock.js` `RoomPaddock`): the room decides presence from each
player's feet (within `PADDOCK_SYNC.enter`, out beyond `leave`), makes the earliest the leader and relays its snapshot
(`{ t: 'pk', k: 's', p: [[x, z, yaw, state, gone] x 2], h }`, about once a second while somebody else is present) and a
follower's pat to the leader (`{ k: 'pet', i }`, forwarded with the patter's feet). The room has no way to step back, so a
Windows player can lead: then its ponies are the ones shared. The launcher's `unreal/Launcher/SharedPaddock.cs` writes
`pd follow lead others seq` + per pony `x y yaw gait state` (Unreal cm, the actor's yaw, `GAITS`, `PONY_STATES`) + the two
hay amounts + `pet i x y` (a pat the room forwarded to us as leader, shown for 2 s with a rising number).
`BP_LundenPaddockPony.ReadShare` reads it every 0.1 s from `AdvancePatrol`. Following (a snapshot within `NET.stale`
3.5 s, this pony carried): `FollowStep` replaces the day as the web's `followPony` (from where it was drawn to the
snapshot's place over `NET.every` 1 s, the heading the short way, a jump beyond `NET.jump` 6 m; the ground by a trace as
`WalkTo`), plays the snapshot's gait (the pet clip while this player's own pat lasts) and shows the leader's hay; a pony the
leader shows petted that is not petted here whinnies and sends its hearts up without counting (`onNet`'s `petShow`). The
curiosity does not start while following. When the snapshots stop the pony walks home to its day (`StartHome`); under
cover or in winter the shelter logic carries on. Leading for somebody (`lead` 1, `others` > 0): `ReportShare` sends each
pony every second as `shared pd s <i> <x> <y> <yaw> <state> <hay>` (pet while petted, watch while watching, feed while
grazing at its hay box, else its gait), and the launcher sends the snapshot once a second (at once on the room's `need`)
when both ponies have reported within 3 s. A pat the room forwards turns the pony to the patter's feet
(`RemotePat`: it shows, but neither counts nor discovers, as the web's `pet(i, from)`). This player's own pat goes out as
`shared pd pet <i>` (`SendPet`, the first step of `Pet`); the launcher sends it only while it does not lead (a leader's
pats are in its snapshots). *Deviations:* the grass mask (`pkg` and the room's `need` for it) is not carried (#2951), nor
`gone` (the web never sets it now); a Windows leader shares the baked day. Checks: `dotnet test unreal/Launcher.Tests
--filter FullyQualifiedName~Paddock` (the states, stale time and axes against the web, the follow/lead/pat state machine,
and a private local Worker with `tests/paddock-web-client.mjs`: a late Windows arrival that follows and pats, a
reconnection, the web player leaving and coming back to a Windows leader whose ponies it receives and whose pony it pats)
and `tests/test_pony_share.py` (PIE with injected rows).
Not ported here: voices, breath (#2188) and the grass mask's tufts (#2951). [Verification](../verification/2658/README.md).

### Vegetation: trees, shrubs and hedges (#2281)

**Zone.** `vegetation` (last in `zoneTable`, so every earlier GLB stays byte-identical) takes, with `only: VEGETATION`,
what #2280's `SITE_SKIP` leaves out as vegetation: the site's `tree-trunks|birches|crowns <cell>` InstancedMeshes (one
node per trunk and per crown lobe), the river park's understory and the pavement shrubs (lobes in the same batches), the
courtyard plantings and pergola vines, the river bank's growth and the entrance boxwood. Never the web's `… far` LOD
stand-ins, the backdrop's woodland, fallen leaves or furniture. Hus L's patio hedges and the entrance plants stay in
`hus-l`, L1007's own patio hedge in `l1007-uteplats`. At `3c071946`: 4,164 nodes, 341,074 triangles, 2.5 MB, six
shared meshes (crown lobe 3,129 instances, trunk 812, birch trunk 15, courtyard lobe 205, shore growth 1, boxwood 1).

**Measurements.** `measurements.json` `vegetation` (`export-scene.js vegetationData`) lists every exported tree: a
foot of `src/surroundings.js` `treeFeet` whose trunk instance is exported (507: all of them), with its crown radius
(`aoTrees`), its lobes (each lobe goes to the tree whose foot is horizontally nearest in crown radii, within 1.5), its
height (the highest top of the trunk's and its lobes' boxes above the foot) and `heightClass = round(height / 2 m)`;
and every hedge in any zone (`patio-hedge`/`boxwood` by object or material name; 9: Hus L's seven, L1007's, the
boxwood) with box centre, size and `heightClass = round(height / 0.25 m)`. `look` carries the leaf material keys,
the twelve crown colour and cover rows from `SEASON.trees`, the blossom months, and wind settings from
`SITE_WIND` and `WIND.power`. The GLB embeds the ordinary and birch bark colour and roughness textures, with
the web's UV repeat. Interchange keeps these materials on the generated trunks.

**Builder.** Run `build_seasons.py` and import the `vegetation` and `l1007-uteplats` zones before `build_vegetation.py`.

- `M_LundenFoliage` reads the month that `BPC_LundenSeasons.ApplySeason` publishes to `MPC_LundenVegetation`.
  `MI_LundenLeaf` gives deciduous crowns the month's colour and cover, with per-instance variation. A zero-cover
  month masks the whole crown, including its opaque core. `MI_LundenPerennial` keeps the courtyard shrubs green
  throughout the year. The leaf master samples `T_LundenLeafMask` on the original mesh UVs. The export's
  `vegetation.look.atlasMask` carries the linear alpha channel of the web's desktop leaf atlas, including the
  holes in the core, and the web's alpha cutoff. The texture uses averaged mips and trilinear filtering. Older
  exports without the atlas use the procedural mask. The 12 courtyard perennials get their green or flowering
  tint from `vegetation.perennialColors`, which records the web's actual linear RGB by instance ID. Older exports
  use the earlier summer palette. Sway amplitude is visual calibration (*guess*).
- **Lobe size and atlas tint (#2432).** As in `src/seasons.js`, a month with fewer leaves shrinks each lobe about its
  own centre instead of thinning its cards: the web scales a lobe by `leaves × (0.85 + 0.3 r)`, at most 1, and the
  export holds June's size, so the master's world position offset scales the lobe by this month's size over the
  exported one (1 in June, about 0.45 in November and March). The card density no longer follows the month. The web
  also multiplies every leaf colour by its canvas atlas, a linear grey-green mask. For the RGB tint, the export
  gives its mean over the texels kept by `FOLIAGE.alphaTest` (`look.atlasTint`: cards 0.736/0.763/0.658, opaque core
  0.514/0.536/0.461), and the master multiplies the cards and the core by their own mean. The web colours every lobe
  of a tree from that tree's seeds (`r1` hue, `r2` saturation and leaf size, `r3` lightness, `r4` blossom), so a tree
  has one colour. The export lists each lobe's and vine's seeds by node id (`vegetation.seeds`, read through
  `src/seasons.js` `crownSeeds`), and the builder writes them as per-instance custom data 0–3 on the foliage. An
  instance without seeds falls back to its instance random. The pergola's vines take `MI_LundenVine`: seasonal like
  the crowns, without sway (`Amp` and `Flutter` 0). [Autumn crown verification](../verification/2432/README.md).
- **Two Sided Foliage (#2437).** The web lights a crown as one soft, unshadowed volume, while Unreal's virtual shadow
  maps darken the self-shadowed crown interiors (higher HSL saturation than the web). The master therefore uses
  Two Sided Foliage shading with the leaf colour as transmission colour and `OpticalOpacity`
  `LEAF_OPTICAL_OPACITY` 0.02 (*guess*, calibrated on the locked courtyard crowns at graphics profile Hög). Crown
  ground shadows stay. [Verification](../verification/2437/windows-two-sided-foliage/README.md).
- **Radial normal on both card faces (#2516).** `src/foliage.js` keeps a card's radial normal on its back face
  (`faceDirection = 1.0`). Unreal flips a tangent-space normal on the back face of a two-sided material
  (`MaterialTemplate.ush`, `TwoSidedSign`), which darkened the back-facing cards. The master therefore uses a
  world-space normal from `VertexNormalWS` that is not flipped. The courtyard crown's HSL saturation is now 1.03–1.04
  times the web's, compared with 1.26 before, and its green-pixel L* differs by 2%. Unreal still shadows foliage, but
  the web's leaf meshes do not receive shadows. As a result, the courtyard perennial in the garage box (#2516) remains
  about 23% darker than on the web when it stands in a tree crown's shadow.
  [Verification](../verification/2516/README.md).
- The foliage master reads `WindX` and `WindY` from `MPC_LundenWeather`. The downwind vector in m/s drives the
  web's wind-power curve, gust envelope and flutter, with the offset capped at `maxDisplacement`. The builder
  records the GUIDs of both wind parameters and `Month` in `Lunden.SpecHash`. If a collection changes those GUIDs,
  the check reports a stale master and the builder reconnects it. [Wind binding verification](../verification/2383/README.md).
- `Generated/VegetationWorld/` contains the generated mesh copies, foliage types and `Level_vegetation_foliage`.
  Nanite is disabled on the copies (#2298). The foliage type enables world-position offset on every leaf mesh: the
  crowns, the 12 evergreen courtyard perennials and the pergola vines, which follow the season but stay still. The level includes a
  tagged copy of each hedge whose source zone is absent from `world-levels.json` (L1007's patio hedge).
  `vegetation-index.json` records the source, role, leaf slots and instance count for each mesh.
- **Trunk collision (#2308).** The web stops the walker at a trunk only outside the home block (`src/farwalk.js`: a
  diamond of half-width `WALK.trunk[kind]`, big 0.45, tree 0.3, birch 0.2, young 0.15 m, *guess* in the web; trunks
  inside `OUTDOOR` do not block). The export writes that rule (`vegetation.trunkCollision`) and each tree's half-width
  or null (`trees[].blocks`); the builder puts a hidden `BlockAll` engine cube on every blocking foot, turned 45° so its
  corners are the diamond's, up to the tree's height (448 of 507 trees at 8750af3c; tagged `derived:trunk-collision`,
  `tree:<id>`). `test_vegetation.py` checks every cube against the export and walks the character diagonally at a
  sample of trunks (the first blocking trunk of each kind and two home-block trunks).
- The builder regenerates this level from the import under `Generated/VegetationWorld/`. The four assets under
  `/Game/Lunden/Vegetation/` are versioned. Lock the individual packages a rebuild needs to write.
- **Instanced material usage (#2550).** Foliage instances need the InstancedStaticMeshes usage saved on every slot
  material; without it UE logs "missing usage flag InstancedStaticMeshes! Default Material will be used in game" and
  recompiles the instance at every editor start. The leaf master sets it itself. The bark, birch bark, hedge and
  double-sided shrub slots keep the importer's instances under `Generated/vegetation/Materials/`, so
  `import_world.py` persists the usage on that zone's non-leaf materials (`python/instanced_materials.py`: an
  override on each Generated instance, the base usage on a Generated master such as `Generated/HedgeMaterials/M_*`;
  authored and engine materials are never saved). Its signature is the `instancedUsage` stamp of the `vegetation`
  zone only (checked identically by `check-import.mjs`), so a change re-imports just that zone. The importer's
  `--check` and `build_vegetation.py` (build, skip and `--check`) verify every foliage slot read-only. Pure check:
  `python3 tools/unreal-engine/tests/instanced_materials_test.py`.

**Courtyard rails, entrance letters and hedges (#2325).** The export carries the RGBA rail texture from
`src/surroundings.js` on the A/B/C loggias and the courtyard-edge fence. The glTF uses the web's
0.5 alpha cutoff, double-sided panels and existing UVs. Hus L's loftgång and terrace balusters are
already geometry. The white A/B/C plates use the same letter atlas and each plate's original third
of the image. These materials have separate keys in the GLB so the importer can keep their images.

The patio hedge and entrance boxwood retain their original 256 px grey leaf atlas and unwrapped
UVs. The export's material `hedgeClump` profile carries `HEDGE_CLUMP`, the UV-to-cell scale and
`CLUMP_MEAN` from `src/hedgeclump.js`. `python/hedge_material.py` copies the complete Interchange
parent chain under `Generated/HedgeMaterials` and multiplies only its BaseColor output by the
continuous source Worley field, including its distance/pixel fade (#2461). Imported instances,
textures, vertex shading, PBR values, hedge geometry and collision remain intact. The helper and
source profile participate in the separate `hedgeImport` stamp (normalised helper and exact
float64 coefficients, checked identically by Python and `check-import.mjs`); `materialMap` retains
its file hash. Import and `--check` require the exact GLB material keys in each target zone,
including texture suffixes, and validate the actual generated graph and parent chain. This
replaces the old mirrored two-tile bake, which repeated at 1.92 m on the
patio. As in that bake, the reference is a side face (`low=up=0`); the web's extra slope/foot
modulation, fine bump relief and stem shading are not ported by this change. Source clump sizes
(21 cm patio, 13 cm boxwood) and other visual assumptions remain unchanged. Pure contract check:
`node --test tools/unreal-engine/tests/hedge-clump.test.mjs`; rendered January/June acceptance is
a separate requirement, using the `patio-snowman` camera from #2445.

**A/B/C window soldier courses (#2425).** The web draws the upright-brick courses over and under every listed A/B/C
opening as decals 15 mm proud of the brick (`src/surroundings.js` `openingDecals`, canvas `openingTexture`, named
`site-opening-soldiers`); the narrow white frame and sashes are geometry. Their key `std_ffffff_r60_m0_tex` lost the
canvas in Unreal, so each course rendered as a white band and the windows read as a wide white surround. The export now
keeps the canvas like the rails (`std_ffffff_r60_m0_tex_site_opening_soldiers`, one merged node for A, B and C, clamped
and mipmapped), and the key stays on Interchange's textured instance. Hus L has no soldier courses on the web.
`tests/test_materials.py` fails when no key draws that canvas, a key lacks it in its GLB or a rule replaces it, and
`check_site_details.py` checks the imported instance. Results: [#2425 verification](../verification/2425/README.md).

**Stone worktop (#2813, #2903).** `std_ffffff_r55_m0_tex`, the worktop that the kitchen and the laundry share as one merged
mesh, lost its canvas the same way and rendered white. `src/interior.js` names the canvas `worktop-stone` and the export
keeps it (`std_ffffff_r55_m0_tex_worktop_stone`, 0.6 m repeat through KHR_texture_transform). A fixed fitting's canvas
travels only when its texture has a name listed in `exportMaterial`; unnamed ones keep their plain base colour.

**Things built next to the world (#2857, #2861, #2862, #2907).** `src/main.js` builds some L1007 things outside `World`, so
the world's walk never sees them. `export-home-things.js` builds the web's own classes at their home poses and adds them to
`l1007` as still furniture: `furn_wand_0..2` and `furn_unicorn_headband` (Sovrum 3), `furn_airfryer`, `furn_dishcloth`,
`furn_fridge_chicken`, `furn_fridge_beer_0..3`, `furn_freezer_fishfingers` and `furn_freezer_fries`. The beers come from
`data/beer-shelf-default.json` (the web refreshes its shelf daily from the cloud). Taking and using them belongs to the
porting issues (#3063, #2847; the dishcloth is a carry thing since #2901). Check an export with `node tools/unreal-engine/tests/home-things-export.mjs EXPORT_DIR`.

`tests/check_site_details.py` (commandlet, `run-python.ps1`) reads these keys and the river keys from `Import/*.glb` and
fails when any of them falls back to another material in the world levels: the rails, letters and hedges must keep
Interchange's textured instance with the GLB's image size (rails masked and two-sided), the river keys their
`material-map.json` masters. Results and picture pairs: [#2325 verification](../verification/2325/README.md).

**Grass (#2308).** The web has no grass geometry: its lawns are the ground meshes with `src/grass.js`'s detail map. The
export names each material's colour map (`measurements.json` `materials[].map`, `shared-grass-detail` on the lawns), and
`material-map.json` maps the two lawn keys (`std_609548_r100_m0_tex`, GRASS.summer; `std_5f8a3e_r100_m0_tex`, the street
lawns) to `MI_LundenGrassLawn` / `MI_LundenGrassStreet` of the master `M_LundenGrass` ([Surface materials](#surface-materials-2282)):
the canvas map rebuilt in UV metres (blade strokes, dry and lush patches, tussock bases) from `GRASS`'s numbers,
checked by `tests/grass-material.test.mjs` (Node, against `src/config.js`) and `test_materials.py` (every lawn key of
the export on a grass instance with its own colour). The lawn master uses `MPC_LundenVegetation.Month` and
the web's twelve `GRASS.autumnMix` values to mix each instance's summer colour towards `GRASS.autumn`.
The shader approximates the canvas detail and its response to lighting (*guess*).

**River-bed mud (#2441).** The site terrain is `src/grass.js`'s bed variant: `src/surroundings.js bedMud` gives each terrain
vertex a share (0 … 1, a byte) of `MUSSELS.bed`'s mud tone where it lies under Höje å's water line, and the triangles
interpolate it up the bank, so the slopes closest to the water read olive. The export carries the share as COLOR_0 =
(1 − bedMud, 1, 1) on the terrain pieces that hold any mud (`export-river.js riverBedGeometry`; only `omgivning.glb`
changes) and `splitMesh` interpolates it across the zone cuts. `M_LundenGrass` mixes `BedColor` × the web's `bedTone`
patches in by `BedWeight` × (1 − vertex colour red) and keeps the fallen leaves off the mud; `MI_LundenGrassLawn` sets
`BedWeight` 1, and lawns without COLOR_0 read Unreal's white default. Interchange stores COLOR_0 so that the shader reads
the glTF value. `tests/grass-material.test.mjs` checks `BedColor` and the `bedTone` code against the web, `test_materials.py`
accepts the lawn key's COLOR_0 on that instance. The web's whole-material snow switch on the bed is not carried
([#2441 verification](../verification/2441/README.md)).

**Fallen leaves and gravel (#2433).** The web lays autumn leaves on its lit ground (`src/leaflitter.js`, `LEAF_LITTER`):
a fragment step draws two jittered world-space grids of small pinched ellipses, as dense as an 8-bit map over `WALK`
says (sparse everywhere, dense under the crowns and along the kerbs), times the month's share (September 0.2, October
0.6, November 1, none in the other months) and the surface's share (`kinds`). Far away the leaves fade to their mean tone
and a broken mulch. The export bakes that map with the web's own `bakeLitterDensity` and `litterRoads` and writes it, the
monthly tones (linear) and the numbers to `measurements.json` `site.leafLitter`, and the shared gravel map
(`src/gravelsurface.js gravelData`) to `site.gravelSurface`, as base64 PNGs with a hash of the texels.
`build_materials.py` imports the PNGs as `Textures/T_LundenLeafLitter` (linear, clamped, no mips),
`T_LundenGravelColour` (sRGB) and `T_LundenGravelSurface` (linear R relief, G roughness), stamped with that hash, before
it builds the masters. A master with `"litter": <kind>` in `material-map.json` (`M_LundenGrass`: grass; `M_LundenGravel`:
gravel) appends `ground_litter.litter_code` to its Custom node: the same grids and hashes in web metres (Unreal X / 100,
Y / 100), read with `MPC_LundenVegetation.Month`, so the leaves lie where they lie on the web, and every month without
leaves runs only the month lookup. `M_LundenGravel` draws the stone map in world-metre UVs times `Color / mean` (the web's
`gravelColor`; the export key's own colour is clipped at 1), the vertex colour (`MI_LundenGravelCourtyard`: the boule
court's sand tone, `BOULE_TINT`) and the broad tone; the park paths use `MI_LundenGravelPark`. #2457 applies the same
scatter through `M_LundenTiled` to exposed courtyard and patio paving, site sidewalks, street kerbs, cobbles, asphalt
and zebra crossings. `LitterShare` uses the web's paving (0.9), asphalt (0.55) and paint (0.45) shares and defaults to
zero for other tiles. The material rules keep indoor floors, the sheltered portico and the street bike yard on their
original instances. See [#2457 verification](../verification/2457/README.md).
`tests/leaf-litter.test.mjs <export>` checks months, tones, the map and material assignments against `src/config.js`.
`test_materials.py`
(every gravel key on a gravel instance whose colour over the mean is the key's, vertex colour where it has one) and
`build_materials.py --check` (texel hashes, code, Month and texture wiring). After a change to the trees, roads or
`LEAF_LITTER`, re-export, rebuild with `build_materials.py` and commit the textures and masters with their locks. Results:
[#2433 verification](../verification/2433/README.md).

For the optional offscreen perennial motion check, set `LUNDEN_VEGETATION_RENDER=1` and run the same PIE test
with D3D12 and `-RenderOffScreen`. It frames one of the courtyard's actual foliage instances from above, lets
`BP_LundenSky` drive 0 and 13 m/s, then compares its depth silhouette across game frames. The change in wind must
exceed the calm control. `Saved/vegetation-result.json` includes the pixel counts under `perennialMotion`.

```text
copy tools\unreal-engine\tests\test_vegetation.py unreal\Lunden\Content\Python\   (untracked copy, delete afterwards)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_vegetation.py [--force | --check]
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_vegetation
```

Results, pictures and the courtyard frame-time measurement: [#2281 verification](../verification/2281/README.md); grass,
trunk collision and the frame time after them: [#2308 verification](../verification/2308/README.md).

### Outdoor cats (#2344, #2654, #2928)

Kanel walks its courtyard loop with its own patrol (`export-courtyard-cat.js`, `build_courtyard_cat.py`, two clips). The
other eleven cats of `OUTDOOR_CATS.cats` come from `export-outdoor-cats.js`:

- **Models:** one zone per cat, `utekatt-<name>` (ASCII: `snoboll`), with the production puppet (`src/cat.js`
  createCatPuppet, the cat's breed and coat) skinned as Kanel's (`catRig` in `export-courtyard-cat.js`) and nine clips
  sampled from `src/outdoorcats.js` animate: Walk, Creep, Chase, Climb, Look, Wash, Sleep, Sniff, Pounce. The
  importer runs them through `import_courtyard_cat.py` with the coat master `M_OutdoorCatCoat` (vertex colours).
- **Routines:** the web brain is a pure function of the wall clock, so the export samples `OutdoorCatBrain.schedulePose`
  every 0.5 s for whole days per season (a butterfly month, July, and a month without butterflies, April; local
  midnight, so the hour is the time of day; #2928: `VARIANTS` = 3 consecutive days of each, since the web's days differ by
  date), on main.js's ground, walkable and free tests (`outdoorCatSite` in
  `export-scene.js`, the visitor's walls as for a visitor on the street), and keeps only the keys straight interpolation
  needs (2 cm, 2°, a clip change). The day holds the loops, rests and every outing: exploring, the stalk with its creep and
  pounce, the butterfly chase, the tree climb, sleeping and washing (`measurements.interaction.outdoorCats`).
- **Game:** `build_outdoor_cats.py` puts each cat and a `BP_LundenOutdoorCat` on `Level_kvarteret_interaction`. The
  controller plays the summer day in May–September and the spring day otherwise, at the sky's `Hour` (a fixed 18-step
  binary search, then interpolation and the key's clip), and hides the cat in rain above `OUTDOOR_CATS.rain` and while
  `MPC_LundenVegetation` `SnowLies` is set (the web's `snowLies`). Cull distance is the web's `drawDist` (32 m).
- **Varied days and snow days (#2928):** `UpdateWeather` picks variant (day of the year mod 3) of the season's days from
  the sky's `Year`/`Month`/`Day` and loads it when the season or the variant changes. On a snow day the cat is out only in
  its snow-day outings: the web's `catOut` (`src/footprinttrail.js`, `FOOTPRINTS.catOuting`: some 1500 s slots, the first
  480 s, by a hash and the cat's traits) baked per variant as windows of a January day (`cats[].snow`, checked against
  `catOut` every 7 s), played on the spring day (the brain differs by month only in its butterflies, and no snow month has
  any). A variant is a real web day, but the game repeats three of them: the web never repeats a day. *Not ported:* the
  paw prints the outings leave in the snow (#1773).
  The varied days hold some 690 000 keys (about 50 MB of `Level_kvarteret_interaction`); `export-world.mjs` therefore
  takes the measurements back from the page as one JSON string (Playwright's value-by-value hand-over of that many numbers
  ended in "Execution context was destroyed"); #2938: and each GLB (base64) in its own `page.evaluate`, since all of them in one
  hand-over outgrew the page's largest string once the indoor cats gained their Eat clip. Results: [#2928 verification](../verification/2928/README.md).
- **Visitor layer (#2928):** `BP_LundenOutdoorCat` `Visitor` runs each tick for the local player's camera, as the web's
  `OutdoorCatBrain.update` does per client: every 0.25 s on its day or on its way home, on the ground and not chasing,
  a shy cat (`shy` > 0.5) flees a visitor within `brain.shyRange` who has not stood still for `shyCalm` s, any cat
  notices (faces) one within `notice`, and a social one walks up to one within `seekRange · social` (× 0.55 outside the
  stops the brain gave to company: `days[].seek`) on a clear way, stopping `seekStop` short and noticing them. Notice
  ends when the visitor walks off or after 45 s, seek when they are out of range, flee when they are far or stand still
  (then it notices them); then it walks `home` to where its day has it now and the baked day takes over. A blocked or
  over-long way home makes it `away` (hidden 30 s), as the web's `lost`. The web's `clearWay` (walkable, no drop over
  `maxStep`, and `free` as its outings) is the export's walk grid (`cats[].walk`: 0.5 m cells within 14 m of any place of
  its days, each the ground in cm or blocked), which also gives the walking cat its height. The numbers are the export's
  `visitor` row; `React` (instance-editable) turns the layer off for the baked-day tests. Rain and snow end a visit (the
  cat is back on its day). *Differences:* the web keeps an explorer's clock paused during a visit (`pauseAt`), Unreal
  walks it home to where its day has it now; the web hides a visit while the visitor is underground or has no outdoor
  view, Unreal does not check that (a seek still needs a clear way on the grid, so a cat never walks indoors).
- **Becoming the ordinary cat (#2928):** as the web's `promote`, a cat on the ground that notices the visitor within
  `take` (3.2 m) becomes the ordinary cat when that one is free (not out, not carried): `TryTake` calls
  `BP_LundenIndoorCat.Adopt`, which shows the indoor model of its breed and coat (grown; `OrdinaryFigure`, matched by
  `build_outdoor_cats.py` against the indoor export's cats) where it stood, with its name, sitting outdoors (`Outdoor`, so it
  stays `CAT_OUTDOOR.stay`), and the outdoor cat hides (`bound`). Petting, carrying, putting down and the presence packet's
  carried cat are then the ordinary cat's own (#2656). `Bound` asks `OutdoorState(Who)` every tick: left alone outdoors (not
  carried, petted, just put down or walking off), on its walk grid's ground (within `groundSlackCm`) and more than `release`
  (8 m) from the visitor, it takes over again there (`demote`, `Release` hides the ordinary cat): a social one (`social` ≥
  0.6) follows the visitor for `followTime` s, 2 m short, any other goes home. Once the ordinary cat is no longer it (it
  walked off, or a door's draw made it another cat), it is `away` for 30 s (the web's `unbind`). A day change keeps a bound
  cat bound. The numbers are the export's `visitor` row (`takeCm` … `groundSlackCm`). *Unreal difference:* no fade (the coat
  masters are opaque); the bestiary sighting of the web's `promote` is not ported.
- **Found and the hunt (#2928):** becoming the ordinary cat shows the web's found badge once per play session (`FoundBadge`:
  cat.onFound → stats.js catFound, "Katt hittad", a rare breed "Ovanlig katt hittad", through `say_hud.py`). "Hitta alla
  utekatter" (src/outdoorcathunt.js): a cat seen up close, within the web's `near` (7 m) and on screen (`InView`: the
  camera's projection inside the viewport; `WasRecentlyRendered`, so not hidden), or taken, counts once per approach
  (`HuntSeen`, re-armed beyond `near`), Kanel through the first cat's controller (`SightExtra`, by its tag: its patrol has
  no visitor layer). `HuntFind` keeps the round in `BPC_LundenStats` as one counter, `outdoorCatHunt` = rounds × 2^N + one
  bit per cat found (Bump only adds, so the last find's + 1 carries the round over), and says "N av 12 utekatter
  hittade"; the last one bumps `outdoorCatRounds` (the `outdoorcats` medal, "Kattspårare") and says "Alla 12 utekatter
  hittade! Nivå N börjar" (Omgång past the top level). The export's `hunt` row (`names`, `nearCm`, `maxLevel`) and each
  cat's `hunt` index. *Differences:* the web's stats keep the round's names (`outdoorCatsFound`), Unreal the bits; the
  badges leave out the web's emoji (no Unreal notice uses one yet); `stats.cats` / `byBreed` (the web's statistics only) are not counted.
- **Fish (#2928):** as outdoorcats.js `feed` / `eat` and the brain's `food` / `eat`, a roaming cat on the ground (on its
  day, home, noticing, seeking, following or fleeing) within the cull distance of the visitor looks every `foodScan` s
  for a raw caught fish lying loose (`FishFree`: a catch of `BP_LundenRiverFishing`, #2697, used, not in the hand or a
  place of the inventory, not in the pan or on a grill, not cooked, on the walk grid's ground within `foodGroundCm`)
  within `foodReachCm` × (0.8 + 0.4 curious), not more than `foodHomeCm` from its place on the day, on a clear way, and
  not claimed by another cat (`outdoor-cat-food` on the catch's mesh tags, as the web's `outdoorCat` mark). It meows when
  the visitor is within 2 × `near`, hesitates `foodWait` × its personality (foodWait's mix; a shy cat only once the visitor
  stands still or after `foodMaxWait`), turned to the fish, walks there at `foodSpeedCm`, stops `fishStopCm` × its size
  short and eats for `fishEat` s with the new **Eat** clip (the indoor cat's, now also in `CAT_CLIPS`), the fish shrinking
  (actor scale) and the hob's chew every `chewEvery` s at `chewGain`. Then the catch is gone (`KeptPending` = eaten, so
  `TickKeep` frees it as one eaten from the hand, and the room's drop journal with it), counted (`catFishFeeds`, the
  `catfish` medal) and the cat purrs (`cat_audio.py`'s 3 s purr in its voice) and goes home. A fish taken, cooked or gone
  first, rain, or a blocked way ends it (`LetGo`). *Not ported:* a fish held out in the hand (Unreal's held fish rides the
  camera, as for the indoor cat), the bestiary's `feed`.
- **Butterflies (#2926):** the butterfly a cat chases (`src/outdoorcatbrain.js` `bfAt` / `poseAt`: an ellipse about the
  chase spot, a bobbing height with a fast wobble, about from 6 s before the chase to 5 s after it, settling before and
  rising away after) is exported as its chases, not keys (`export-outdoor-cats.js` `flightRows`, `cats[].butterfly`):
  per chase the stretch it is about, the chase's start and end on the day's clock, the ellipse's centre (on the ground
  there) and half axes and the brain's `w1`, `w2`, `ph`; the brain's literal numbers are `FLIGHT`, and the bake checks
  `flightAt` against the brain's own position at every 0.5 s sample. The zone `utekatt-fjarilar` holds `butterflyGeometry`
  once per colour (the courtyard's yellow, the other cats' orange, `BUTTERFLY_SURFACE.colors`; the web's tints times the
  colour as vertex colours, UV0.x its `wing`), imported by `cat_butterflies.py` with `M_LundenCatButterfly`: vertex
  colour, two-sided, and `hingeButterfly`'s wing fold as a World Position Offset on the material's clock (phase per cat in
  custom primitive data 0). `build_outdoor_cats.py` gives every cat a butterfly actor (`outdoor-cat-butterfly:<name>`, no
  shadow, cull distance the web's `near`, 7 m: the web draws it only near); `BP_LundenOutdoorCat` `AdvanceButterfly`
  finds the chase on the day's clock (`FindBfKey`), flies it there by the same sums, heading along the ellipse, and shows
  it while the cat is out. The height is above the ground at the ellipse's centre (the web: under the butterfly).
  *Not ported:* Kanel's own chase (its patrol, `build_courtyard_cat.py`) and the bestiary cards the butterflies give on
  the web (`bestiaryworld.js`).
- **Test:** `tests/test_outdoor_cats.py` (PIE) with the scenes in `tests/outdoor-cats-scenes.json`; the matching web
  pictures come from `tests/outdoor-cats-web.cjs`.
- **Not ported (#2654, #2928):** of the visitor's local layer: nuzzling, chattering at birds, hunting real squirrels
  and birds; the fade (the web fades a cat
  in and out over `fade` s; the Unreal coat masters are opaque); the far LOD (the web draws two baked poses beyond `near`;
  Unreal keeps the skeletal mesh to the cull distance, an intended difference: it costs little and looks better).
- **Coat (#2921):** every cat zone's generated coat master (`M_KanelCoat`, `M_OutdoorCatCoat`, a copy of
  `M_LundenGltfVertexColor`) carries `src/catfur.js` as one Custom step on BaseColor (`import_courtyard_cat.py` `fur_step`):
  strand clumps of the web's value noise on the pre-skinned position along the lie of the coat (`FurDir`, the web's
  `CAT_LIFE.fur.dir` turned into the rig's axes from its body and nose bones), faded by their screen size, and the
  Kajiya-Kay sheen across the strands toward `MPC_LundenWeather` `SunDir` (`MoonDir` at night), the tail along its tube's
  tangent. The numbers are the export's `fur` rows (`freq` … `white` as the master's defaults; per slot `FurStrands`,
  `FurGloss`, `FurTail`: 0.25 on the sphynx, 0 on nose, eyes and pupils); `import_world.py --check` compares them through
  the zone fingerprint and the cat tests through `tests/cat_fur_check.py`. The sheen brightens the base colour, so the
  sun, lamps and shadows scale it through Unreal's own lighting (the web scales it by the surface's direct light; ambient
  light also lifts it a little in Unreal, and a white coat clips at base colour 1). The noise follows the bind pose, not
  each part's own frame. Close-ups: `tests/capture_cat_fur.py` and `tests/cat-fur-web.cjs` (`--shade`: a board puts the cat
  in the sun's shadow; Unreal `--lumen`, `--ev=N`; [#2921 verification](../verification/2921/)). In sun both brighten the
  sunlit flank alike; in shade the web's fur all but vanishes while Unreal's sheen lifts the head and chest by about 2 %
  (the sky light on the base colour). `capture_cat_fur.py` renders one discarded shot first: the first Lumen capture on its
  fresh level comes out before Lumen's scene has settled, which made the furred cat look a quarter darker in shade (#3176,
  [verification](../verification/3176/); `--order=` sets and repeats the shots).
  The cat tests pass with the fur step (2026-12-18).

### River mallards (#2345, #2662)

The four Höje å mallards come from `export-river-ducks.js` (zones `river-duck-female` / `river-duck-male`, exported
with `omgivning`) and live on the derived `SiteWorld` level (`river_ducks.py`, called by `build_site.py`):

- **Models:** the web's `models/duck-rigged.glb` rebound with `duckRigGeometry` per sex, its five clips (idle, swim,
  waddle, flap, eat) and seven clips baked from `src/duckmotion.js` `duckPose` and `src/ducklife.js` `duckSleepPose` on top
  of a rig clip: sleep (tucked neck, breathing), dabble (head under, tail up about the waterline pivot), preen (both
  sides), shake, the take-off (lift, wing beats, flap until 85%) and the swim stroke (#2943). The body's pitch, roll, lift and forward shift,
  which the web puts on the whole mesh, go on `Joint_Root` (its rest is the model origin at the feet).
- **Day:** `river-duck-day.mjs` runs the web's local flock without a player (`DuckFlock.update` with `duckNight(hour)`
  and each bird's seeded `DuckActivity`, `DUCKS.maxStep` steps) from 18:00 the day before through a whole day, samples
  it every 0.25 s and keeps the keys straight interpolation needs (2 cm, 2°, every clip or rate change). Each sample is
  three simulation steps of 0.25 / 3 s (at most `DUCKS.maxStep`), so the flock moves at the web's pace (#3193: three
  steps of 0.1 s per sample had run it 1.2 times too fast). It holds the
  daytime wandering with pairs and grouping, the resting behaviours (dabble, preen, shake) and the dusk walk to the
  dry-bank roosts with the night's sleep (`measurements.site.riverDucks`, version 2). The bake memoises the web's
  `onRoad` on 5 cm cells (one call cost 55 µs) and skips deep-night steps while all four sleep; on the web's analytic
  river ground it takes about 12 s (`node tools/unreal-engine/river-duck-day-test.mjs`).
- **Game:** `BP_LundenRiverDuck` (one per bird) plays the day at `BP_LundenSky.Hour`, the shared room time: binary search
  for the key, interpolated position and yaw, the key's clip at its play rate (a behaviour's seeded duration over the
  clip's fixed length) and at the clip time the hour gives. A player who joins mid-behaviour therefore sees the same bird
  at the same moment of the same behaviour as everyone else at that hour. **Take-off** (live, `Startle`): the player
  pawn within 2.6 m, moving toward the bird faster than 2.2 m/s (below 15 m/s, within 3 m height) starts the take-off
  clip, not while a resting behaviour runs (as `DuckActivity`), with the 25 s cooldown; the bird then stays awake 15 s
  (idle instead of the roost's sleep, `restAlert`). It is local, as on the web: nothing goes over the wire.
- **Clip fades (#3194).** The birds play through `ABP_LundenRiverDuck_<zone>` (one per skeleton, generated in
  `SiteWorld` by `clip_fade.py`, the squirrels' pattern of #2954 made reusable), no longer single-node clips. The
  controller keeps every clip's time (`ClipTimes`, advanced by `ClipRates`; the take-off stops at its end) and says which
  clip shows (`ShowClip`); `AdvanceDay` starts a new clip at the hour's clip time (the take-off from its start). The
  AnimBlueprint evaluates the clips at those times and fades between them in 0.18 s (the web's `fadeOut(0.18)` /
  `fadeIn(0.18)`), by a Blend Poses by bool per clip. The sleep clip is an overlay: while the day sleeps, the idle clip
  shows under it and `OverlayWeight` eases towards 1 at `DUCK_LIFE.poseEase` (1.8/s), as the web's `sleepWeight`, and drops
  to 0 at once when the bird flies, eats or follows the bread. The AnimBlueprint reads its controller through the bird
  actor's owner, which `BeginPlay` sets. The old replay of a clip that stood still after streaming (`Replays`) is gone:
  the controller's clip times never stall.
- **Test:** `tests/test_river_ducks.py` (PIE in L_Lunden): swim, dabble, preen and shake joined mid-behaviour at the
  baked place and clip time (the controller's `ClipTimes`), the stroke-to-eat fade over several frames (slow motion), all
  four asleep before dawn with the sleep pose easing in, and the take-off from a run (not from a walk, cooldown). The
  clip time it expects is timed from the PIE frame that restarted the clip, not from setting the hour: that first frame
  can be a 0.4 s hitch the restarted clip never plays (#3181). The
  web pictures come from the web's own `tools/duckmotion2126browser.cjs` and `tools/ducklife2202browser.cjs`
  ([#2662 verification](../verification/2662/README.md)).
- **Feeding (#2939).** `BP_LundenRiverDuck` is versioned (`/Game/Lunden/Outdoor`, built by `river_ducks.py` from
  `build_site.py`) because the hand names it (`duck_hand.py`, in `BPC_LundenHand.TryUse` after the pony). The controller
  follows its bird and carries the web's pick box (`DUCKS.pick`, a `Pick` box blocking only the view ray). E on a bird calls
  `Feed(From = the eye)` (`src/ducks.js` feed, `measurements.site.riverDucks.feed`): within `reachCm` across and `heightCm`
  up, a plain slice in the hand (`BP_LundenSandwich.FeedBite`: the sandwich in the hand with nothing on it gives one of its
  bites, the last one uses it up, as `feedBread`) makes the bird play the eat clip for `eatSeconds`, refuse further bread
  for `cooldownSeconds` ("Ankan tuggar"), quack (`duck_audio.py` bakes `sfx.quack` per sex; at most every
  `quackCooldownSeconds` per bird, the web's is per flock), say "Ankan åt en bit bröd", count `Feeds` (the bestiary's
  `duck:<sex>` `feed`, `build_bestiary.py` ObserveActs) and bump `duckFeeds` (the Ankmamma medal). Without bread, or with
  something on it: "Håll en brödskiva utan pålägg". `tests/test_duck_feed.py` feeds the first bird a whole slice at noon.
  Deviation: the `duckScore` points (#1827) are not counted (Unreal has no score yet).
- **Lure (#3179).** `duck_lure.py`: a plain slice in the hand (the sandwich's `Exists`, `InHand`, no layers, bites left)
  with the eye within `lure.reachCm` across and `heightCm` up of a bird, and the eye's place inside the habitat, lures the
  bird off its baked day (`DuckBrain.update` with `food`, `duckLureNear`). `river-duck-day.mjs` `lureRows` bakes the
  habitat as `site.riverDucks.lure.grid`: points every 50 cm in Unreal x/y with the surface the bird stands on (cm,
  interpolated between points) and a code (0 outside `duckHabitat.contains`, 1 dry bank, 2 water). `LureStep` runs in
  `AdvanceDay` before the bird is placed. While the lure holds, or the bird is still off its day (`Off`), it heads for the
  eye's place at `swimCmPerSec` on the water or `walkCmPerSec` ashore and stops `stopCm` from it and while it eats. A lured
  step that would leave the habitat tries the web's `bankTurns`, else the bird waits. It plays its own gait (eat, the
  stroke on the water, waddle, idle), so it wakes from its roost and starts no resting behaviour; the take-off waits
  while it is lured (the web's rush needs no bread). When the lure ends it goes back the same way to where the hour puts
  it in its day, turns to the baked heading at `turnDegrees` a second (*guess*) and rejoins the day without a jump.
  `tests/test_duck_lure.py`: noon, bank 3-6 m from the bird, it comes to the player's feet and goes back; at 02:00 the
  roosting bird wakes for the bread and goes back to sleep (`test_duck_feed.py` sets `LureReach` 0, so the fed bird
  stays where its day puts it). Deviations: the bank step's 3D stride limit (`bankStep`) is not ported; the web's duck
  waits for a far drake (`DuckFlock` speed 0), each Unreal bird comes on its own; one lure step covers up to 0.5 s of a
  slow frame (`LURE_STEP_SECONDS`; the web's brain clamps to `DUCKS.maxStep`, 0.1 s), so a slow frame does not slow it.
  Without a usable grid (#3200: `GridCell` 0, fewer than two points a side or `GridCode`/`GridZ` not `nx`×`ny` long,
  as in a site level built from an export before #3179) `LureStep` keeps the baked pose and reads no grid, so it never
  divides by zero or reads an empty array (sequential branches, not AND/OR: #3164).
- **V wake (#2940).** `duck_wake.py`: `site.riverDucks.wake` (`river-duck-day.mjs` `wakeRows`) carries the web's own
  `wakeVertices` ribbon for a bird at the origin (two arms at the Kelvin half-angle, `DUCK_MOTION.wake`), each vertex's place
  `u` along its arm and `buildWake`'s triangles. It becomes `SM_LundenDuckWake` (`Generated/SiteWorld/DuckWake`, local +Y
  ahead as the bird) under `M_LundenDuckWake`: translucent, lit per pixel (Surface ForwardShading, two-sided, no specular),
  the web's colour and its alpha strength x `alpha` x (1 - u)^1.3 x min(1, 6u + 0.2) x the travelling ripple, evaluated per
  pixel from `u` with strength and phase in custom primitive data 0 and 1. Each bird carries one, attached `liftCm` over the water: `sinkCm` + `liftCm` over its
  feet (on water the web's bird stands `DUCKS.habitat.sink`, 12 cm, under the surface; the first attempt at feet + 1.2 cm
  lay under the water and was hidden). `AdvanceDay` eases `WakeStrength` toward 1 while the bird wants its swim
  clip (the baked day's swim is the web's swimming and moving) at `ease` per s (dt clamped to 0.1 s, below 0.002 it is 0)
  and hides the ribbon at 0; the phase is the sky clock x `phasePerSecond` (`DUCKS.swimSpeed` x `DUCKS.phaseSwim`), so it
  is the same for every player. Deviation: the web hides an arm where the drawn ground rises over the water (`maskEvery`);
  in Unreal the bank's surface hides it by the depth test. `tests/test_river_ducks.py` checks the wake on the swimming bird
  and none on the sleeping one, and pictures it (`swim-wake`).
- **Stroke, greeting and calls (#2943).** The swim stroke is a seventh baked clip, `stroke` (`DUCK_POSES`, base `swim`):
  `duckPose`'s surge, neck and head bob and roll of a swimming, moving bird plus the 1.5 cm `DUCKS.bob`, on `Joint_Root`
  and the neck and head. It is five swim cycles (6 s) with two roll periods, so the clip loops; its phase rate is 4.19
  rad/s, 1.4 % under the web's 4.25. The day's swimming birds play it; a greeting bird's approach keeps the plain swim
  clip (`duckPose` gives a kissing bird the neutral pose). The bake now runs the web's `DuckKiss` between the mates, as
  if someone sees the pair (the web's `seen` asks the local camera; the day is shared), with its own seeded chance roll
  (`KISS_SEED`). The pair turns, swims bill to bill and parts in the keys; the burst's time and point are the female's
  `hearts`/`heartCm`. `StepGreet` bursts five hearts there when the hour passes one (the ponies' `Burst`/`StepHearts`
  and heart material, `DUCKS.kiss.heartScale`, `site.riverDucks.greet`). The calls are the brains' quack clock
  (`DuckFlock.update`'s sounds, quiet at night) through the flock's `quackCooldown`, on each bird's `calls`.
  `StepCalls` quacks (`duck_audio.py`) when the hour passes one, at most every `quackCooldownSeconds` per bird.
  `StepWings` plays `sfx.duckWings` (`duck_audio.py` bakes `SW_LundenDuckWingsWater`/`Land` from `site.riverDucks.wings`)
  when the take-off starts and when it ends. The splash is added on water, from the key's `water` flag (a new key field
  that also splits keys). Events are found by binary search (`FindCall`, `FindHeart`) and sound only when the hour
  steps on to the next one: a jump of the hour or midnight passes none. A day has about 230 greetings and 5,100 calls.
  `tests/test_river_ducks.py` checks the stroke's bob, a call, a greeting (the pair under 60 cm apart, hearts shown,
  picture `greeting`) and the wing sound at take-off and landing. The web also only calls within `DUCKS.near` (65 m);
  in Unreal the sound's attenuation covers that.
- **Not ported (#2662, #2943):** wakes from food or a visitor beyond the take-off. Every
  Unreal day is the baked day; the web's flock is random per page load, so web and Unreal birds are not at the same
  places.

### Indoor cat (#2344, #2655, #2937, #2956)

The web's cat that turns up behind a door the visitor opens in L1007 (`src/cat.js` CatSpawner) comes from
`export-indoor-cats.js`:

- **Models:** one zone per breed and coat of `BREEDS` (`innekatt-<breed>-<coat>`, ASCII, spaces dropped; 18 zones), the
  production puppet skinned as the outdoor cats (`catRig`) with four of their clips: Walk, Look, Wash, Sleep. They come
  with `import_world.py --zones l1007` and use the outdoor cats' coat master `M_OutdoorCatCoat`.
- **Spots:** the web draws the spot when the door opens (roomSpot: a rest place, furniture or the floor beyond the door,
  free and seen from the doorway; wardrobeSpot inside a wardrobe). That needs the web's walls, doors, furniture rays and
  windows, so the export runs the production CatSpawner methods (an instance without puppet or sound) on the real world
  for every door except the front door and both sides it can be opened from, on its own seeded random, and keeps up to six
  spots per choice: the floor, furniture (`on`: sit, lie, table), the bed (evening), a radiator, and a sun patch for each
  month (the 15th) and hour (half past) from restSpot's own floor samples and `sunOnFloor`. Set index:
  `(door * 2 + side) * sets + set`, side 0 when the player stands on the door's `normal` side.
- **Game:** `build_indoor_cats.py` makes `BP_LundenIndoorCat` (a child of `BP_LundenInteractionListener`, #2312) and puts it
  and one hidden figure per model on `Level_l1007_interaction`. On a door's change it makes the web's draws: appear 30 %,
  steal 12 %, a reopened door (closed since) vanish 50 % else move; rest (`CAT_REST.chance`) where restPlan says (the sky's
  `SunDirection.Z` and overcast against `minSun`: the month and hour's sun set; evening: the bed; else a radiator) when
  that set has a spot, else furniture (`CAT_FURNITURE.chance`), else the floor; a new cat by pickCat's breed weight and
  coat (Miele left out) and a name. A sleeper (clip Sleep) wakes when the player comes within `CAT_REST.wake` (Look for
  `CAT_LIFE.stretch.secs`), then sits: 18 s blocks of washing or looking about (the first washes, sitChoice's weights).
  Left alone (`CAT_IGNORED.after`, × `stayScale` asleep) it walks off away from the player, the freest of leave()'s nine
  directions by a Visibility trace, and is gone after the fade time; on furniture it turns away where it is.
- **Test:** `tests/test_indoor_cats.py` (PIE, real doors opened with the player on one side) with the scenes in
  `tests/indoor-cats-scenes.json`; the matching web pictures come from `tests/indoor-cats-web.cjs` ([#2655
  verification](../verification/2655/README.md)). Test hooks on the
  controller: `ForceRoll`, `ForceSet`, `ForceSpot`, `ForceFigure` (-1 = the web's own draw).
- **Petting, carrying, putting down (#2656):** `BP_LundenIndoorCat` now lives in the versioned `/Game/Lunden/Cats/` (its
  level actor and figures stay generated) so the hand, the network and the peer can call it. `BPC_LundenHand.TryUse` asks
  it first (`python/cat_hand.py`, right after `Look`): E, X or the left mouse on the cat (the view ray passes within 24 cm of
  its middle, before what the ray hits; the figure has no collision) pets it (`Pet`: `PET_TIME` 4.5 s with the Look clip,
  a cat on its way stays, then `StartLeave`). A second press while it purrs, with a free hand, takes it up (`PickUp`; the
  web's choice list "klappa / ta upp" has no Unreal menu, so *decided* (#2656): petting first, then up). In the arms it is
  a child of the camera at `MIELE.held` (50 cm ahead, 43 cm down, tipped up 17°, facing the player) with the Look clip,
  and every press is the cat's: the hand's `FindSpot`/`OutdoorSpot` answers go to `PutDownAim`, which puts it on the
  nearest bed or sofa (the export's `carry.soft`, the soft `world.cupSurfaces` the carry tops leave out), refuses a hard
  top (`Refusals`, src/main.js `softOnly`), else the floor indoors or the ground outdoors. Put down it faces the player and
  looks for `MIELE.linger` s (`Released`), then walks off (on a bed or sofa it turns away where it is); outdoors it stays
  (`CAT_OUTDOOR.stay`). Something taken into the hand puts it down at the feet (`PutBack`, MieleHeld.putBack); a door
  event never moves a carried cat. `HeldCatState` gives the web's `cat` field ("breed,coat,0", the export's `web` indices
  into `BREEDS`): `BPC_LundenNetwork.FormatFrame` sends it as the presence frame's twelfth row and the launcher
  (`PlayerRoom.cs` `HeldCat`) sends `cat: [breed, coat, false]` and gives the game one `k` row per figure
  (`k, id, breed, coat, kitten`, -1 for none; older games skip five-field rows). `BP_LundenPeer.ShowHeldCat` shows the
  model of that breed and coat (`LookOf`) with its Look clip on its `HeldCat` component at `GHOST_CAT`'s cradle (1.02 m
  up, 0.38 m ahead, looking back at the carrier); a kitten shows the grown model (`LookOf` has no kitten argument), Miele
  her own model (#2937). Since #2957 it plays the Held clip (#2956) and the figure holds it: `CradleCat` sets
  `BPC_LundenLook.CarryCat` and `CarryCatScale` (the cat's size, `LookOf`'s `Size`), and `StepCarryCat`
  (`avatar_social.py`, run by `StepGesture`) puts both hands where src/ghostcat.js `GhostCat.hands` does: the palms beneath
  its sides at ±`GHOST_CAT.gripWidth` × size, `gripY` up and `gripZ` ahead, the elbows towards `elbow` (the right one
  mirrored), through `ABP_LundenLook`'s two-bone arm IK, eased in and out over 0.15 s like the wave. A hug takes both hands
  and a wave the right one, as the web assigns them over the cat's (`avatar-social.json` `carryCat`). `HeldCatState` sends 1 as the third field for a kitten.
  Tests: `tests/test_cat_carry.py` (PIE with real E presses: pet, take up, a table refused, the sofa, the floor, a busy
  hand, and with `-LundenPlayersBridge=<dir>` holding `cat-carry-2656-fixture` another player's cat before and after a
  reconnect, #2957: in their arms, the hands at the cat, and the arms down once it is put down), `HeldCatTests` (the wire and a local Worker, both ways and across reconnects; opt-in
  `LUNDEN_TEST_BROWSER_PEERS=1` runs `tests/held-cat-web.cjs`, the web's own Ghosts client in a page)
  ([#2656 verification](../verification/2656/README.md)).
- **Miele and kittens (#2937):** `exportIndoorCats().extraModels()` (written after Santa, so every earlier zone keeps its
  bytes) adds Miele (`innekatt-miele-miele`) and a kitten of every grown breed and coat (`innekatt-<breed>-<coat>-kattunge`,
  `catRig(..., { kitten: true })`: `createCatPuppet(breed, coat, true)`, so shapeOf's big head, eyes and ears and short
  legs are in the bind pose and the clips). Cat rows: the grown cats, then Miele (`mieleIndex`), then the kittens in the
  grown cats' order (`kittenOf`). A kitten has three more clips, `PlayPounce`, `PlaySpin` and `PlayBat`, sampled from the
  CatSpawner's own `updatePlay` on the sitting pose for `KITTEN.play` s; the controller's `ClipCount` covers them (13 with #2938's clips) and the grown
  cats repeat Look there. Miele's GLB keeps the web's painted `tabbyTextures` (the coat map on body, haunches and head, the
  tail map on the tube) over white vertex colours. She imports as the other cats (`M_OutdoorCatCoat`): the coat master is a
  copy of Interchange's glTF master, which already samples `BaseColorTexture`, and her instances keep the imported maps
  there when they are re-parented. `BP_LundenIndoorCat` draws as `placeBehind`: `KittenNext` first
  (`KITTEN.chance`; a cat that moves keeps it), so `ChooseSet` puts a kitten-to-be up on furniture at
  max(`CAT_FURNITURE.chance`, `KITTEN.furniture`); then the breed by weight with Miele's `MIELE.weight` among them, a huskatt
  instead while she is out (`MieleLock`, opened only when she has walked off, not when she vanishes behind a door), and
  MieleDaily's extra chance clamp((k − grace) / (by − grace), 0, 1) for the day's k-th other cat (`DailyKey`, `DailyCats`)
  until she is seen that day (`CheckMiele`: her head within `MIELE.see`, inside the camera's field of view, a clear
  Visibility trace); then the kitten of that breed and coat (never Miele), her name Miele, a kitten name (`KITTEN.names` or
  "Lilla" + a grown name, `KITTEN.lilla`) or an ordinary one. Sitting, a kitten plays one of its three games after
  `KITTEN.every` s (`PlayStep`; the first wait is `every[0]`), and it walks off `KITTEN.run` times quicker (`Speed`). Figure
  tags gain `cat-age:kitten|adult`. *Unreal difference:* MieleDaily lives in the running game (a restart starts the day's
  count over; the web keeps it in the saved statistics). Test hooks: `ForceKitten`, `ForceMiele`. Test: the Miele and
  kitten parts of `tests/test_indoor_cats.py` ([#2937 verification](../verification/2937/README.md)).
- **An outdoor cat becomes it (#2928):** `Adopt`, `OutdoorState` and `Release` (see [Outdoor cats](#outdoor-cats-2344-2654-2928));
  `OutdoorCat` names the outdoor cat it is (cleared by `HideCat` and a new cat), and `PlaceBehind` makes a moved cat indoor.
- **Fish fingers and meowing (#2938):** sitting on the floor (not up on furniture), the cat looks every `fish.scan` s
  for the one fish finger (#2847) lying loose (`BP_LundenHob.FishOut`, not in a hand, not on the oven's tray or in the
  pan) on its floor (within `floorCm` up or down) within `CAT_FISH.reach` with a clear Visibility trace (`FishLying`,
  `FishStep`, src/cat.js findFish / updateFish): a meow at once, it turns to it for `notice` s, walks there at `speed`
  (Walk) to `stop` × its size short, and eats it in `eat` s with the new **Eat** clip (sampled from the outdoor renderer's
  `eat`: the head down, munching), a chew (the hob's baked `chew` at `chewGain`) every `chewEvery` s, and
  `BP_LundenOven.EatOven` a bite at a time, so the finger shortens and the last bite puts it back in its pack. Taken away
  first, it looks at the player for `look` s. Meanwhile it meows every 6 – 12 s and nothing counts it as ignored. Meowing
  (`Meow`, `MeowEvery`): `cat_audio.py` bakes src/audio.js `meow` once per voice (ordinary, rasp, trill, kitten;
  `TRANSCRIBED` guards the web body) at the middle of the web's random length; the game plays the cat's voice at its
  `pitch` (coat × breed) × 1 ± 0.08 (`PitchMultiplier`, which also scales the length a little). It meows when found
  (0.4 – 1.2 s), on waking (0.5 – 1.5 s), sitting every 8 – 22 s, 0.5 s after being put down, not asleep, petted or
  walking off. The export's `fish` and `meow` rows (version 4) and each model's `pitch`, `voice` and `size`. The clips are
  are Walk, Look, Wash, Sleep, Eat (a kitten's games 5 – 7). Test: the fish part of `tests/test_indoor_cats.py`
  ([#2938 verification](../verification/2938/README.md)). *Not ported:* a fish held out in the hand (#1766: Unreal's held
  fish rides the camera), the per-step wall check on the way (the start needs a clear trace), the head turning before it
  stands up, the bestiary's `feed`, the `catFish` count.
- **Purring, small motions and the hurt cat (#2938):** five more clips after the kitten games (`LIFE_CLIPS`, clips 8 – 12;
  the grown cats repeat Look in the game slots, so the controller's `ClipCount` is 13 and the earlier clips keep their
  bytes), sampled from the same renderer through new `preview` options in `export-courtyard-cat.js`: **Stretch**
  (`stretch`: the renderer's end-of-rest `stretchPose` over `CAT_LIFE.stretch.secs`), **Wrap** (`wrap`: sitLook's tail
  round the paws), **WashFlank** (`flank`: the washing clock started at the cat's first flank cycle, catlife `groomKind`),
  **WalkTail** and **StandTail** (`tailUp`: `tailU` 1, the tail straight up, #262). `BP_LundenIndoorCat` plays Stretch on
  waking; sitting, `SitStep` keeps sitChoice's three choices (`Choice`: wash, wrap, look) and `GroomStep` washes the flank in
  `CAT_LIFE.sit.flank` of the 6 s cycles after the first; `TailStep` (src/cat.js updateTail / raiseTail / tailIdle) raises
  the tail every `CAT_TAIL_UP.every` s for `seconds`: a stretch first after `CAT_LIFE.stretch.after` s sitting, then up on
  its feet (StandTail) turning half to a whole way round in `turn` s; down again it sits. It walks off tail up (WalkTail)
  at `CAT_TAIL_UP.leave`; a pat lowers the tail. Purring (`Purr`, `StopPurr`, `CarryPurr`): `cat_audio.py` bakes src/audio.js
  `purr` per voice at the three lengths the game uses (`PURR_SECONDS`: a pat's `PET_TIME`, 3 s after the fish finger, the
  carried renewal `MIELE.carryPurr`; `PURR_TRANSCRIBED` guards the web body; trill chirps from a seeded draw), played at the
  cat's pitch: a new pat (not a pat while it purrs), after the meal, and in the arms as a 2D sound renewed every
  `carryPurr` s, stopped when put down, hurt or hidden. The hurt cat (src/cat.js `hurt('dart')`; the Nerf dart is the
  game's weapon): `HurtStep` follows build_nerf.py's actors (tag `nerf:2714`) every frame, and a step of 2 – 200 cm (a
  flying dart, not a resting or refired one) passing within `hurt.radiusCm` (18, *guess*) × its size of the cat's middle
  calls `Hurt`: the baked `hiss` (`HISS_TRANSCRIBED`, played at pitch 1), no purr, no fish, `StartLeave` at
  `CAT_HURT.speed` × the leave speed, once per flight, no pat meanwhile, and `AwayFor` = `CAT_HURT.away` s in which no cat
  turns up behind a door (`OnInteractableChanged`). The export's `purr`, `tailUp`, `flank`, `stretchAfter` and `hurt` rows
  (version 5). Test: the `life_checks` part of `tests/test_indoor_cats.py` ([#2938 verification](../verification/2938/README.md)).
  *Unreal differences:* the cat hides at the end of the walk instead of fading (`CAT_LEAVE.fade`: the fur is opaque); the
  ears follow the clips' twitch, not a sound or a door (`hear`), and the tail's spring and mood flicks are the clips' calm
  ones, not driven by its turns (`TailMotion`); the X under the raised tail is not drawn; the dart flies on through the cat
  and any dart counts (also another player's); no score deduction (`catShot`: Unreal has no penalties yet); no `scare`
  (Unreal has no vacuum cleaner).
- **Petting, the hug, the ring and the words (#2956):** four care clips after the small motions (`CARE_CLIPS`, clips 13 – 16,
  so `ClipCount` is 17; export version 6), sampled through new `preview` options in `export-courtyard-cat.js`: **Pet**
  (`pet`: src/cat.js updatePetting at full strength with the visitor straight ahead, the head tipped up into the hand and
  rubbing side to side; two rubs a loop), **Held** (`held`: heldBehave, the front paws over the arm, looking up), **Hug** (the
  same motion with the eyes shut) and **Stand** (`stand`: releasedBehave's wantStand, up on its feet). The rig has bones only
  for the parts visible at bind time, so a shut eye (the web hides the eye and shows a thin dark `shut` line) is the eye's
  lid pivot flattened to the line's height with the pupil stretched across it (`shutEyes`, clip()'s `shut`: true or
  heldBehave's `'blink'`); the indoor Sleep clip now has its eyes shut too. `BP_LundenIndoorCat` (`cat_care.py`) plays Pet
  when petted (the hand's palm strokes it, #2823), Held in the arms, Stand when put down on the floor (a bed, a sofa or
  outdoors: Look), and a click or the pad's RT with the cat in the arms (`cat_hand.click`, first in
  `BPC_LundenHand.TryFlashlightClick`) is the web's "Krama" (`Hug`, MieleHeld.onUse): a carried purr, the Hug clip for
  `hug.seconds` (hugTime × 2.5) swapped at the same clip time (`SwapClip`), pulled in `pullCm` and squashed (`squash`; the
  figure's relative location and scale) in the first `squeeze` of it, and src/pingping.js Hearts(scene, 14) from its head
  (the ponies' `Burst`/`StepHearts` and pink heart material at the hug's 4.5 cm); a click within `cooldown` does nothing. A
  petted rare breed (`FigureRare`: BREEDS `rare`, kittens too, not Miele) has `stars.count` stars rising in a spiral round it
  (`StepStars`, src/cat.js updateStars: 16 – 24 cm out, 12 – 62 cm up, a `cycle` s life, twinkling, eased with the pat),
  plane actors with the generated additive `M_LundenCatStar` turned to the camera. Carried, the hand's tick (`cat_hand.tick`)
  gives its view answers to `AimRing`, which runs `ChooseDown` (#2656's choice, now also behind `PutDownAim`) and lays the
  web's faint ring (`M_LundenCatRing`, src/main.js placeGhost: 3.5 – 5 cm, opacity 0.45) where E would put it down; when the
  view turns to a table it says "Katten får inte vara på bordet" (Kattungen, Miele: the export's `refusal`) once through
  BPC_LundenTasks' notice, and E on the table says it again. Test: `tests/test_cat_carry.py` (the hug, the ring on the sofa,
  the words at the table, Stand on the floor, a rare cat's stars; [#2956 verification](../verification/2956/README.md)).
  *Unreal differences:* the words are the notice badge (2.6 s), not the web's focus label that stays while aiming; the head
  does not turn towards the visitor while petted (the clip looks straight ahead) and the clips loop (Held's faster nods jump a
  little every 12.6 s); the hearts are the ponies' opaque pink, not the hug's dimmer additive pink; the stars are all gold
  (the web mixes in pale pink and blue); the web's choice menu stays the
  #2656 decision (E pets, a second E takes it up).
- **Not ported (#2655, #2937, #2938):** a kitten batting a cup on the floor over (`updateToy`: Unreal's cups cannot tip yet) and
  its pounce at the hand after a pat; Miele's heart fireworks, badge and score when she is found (`checkMiele`); the
  bestiary's kitten cards (a kitten counts on its grown card) (#3183); the fade (a hide instead); the ears and tail life of
  `src/catlife.js` beyond the clips (#2938's differences above). The coat's strands and sheen (`src/catfur.js`) are ported as
  for the outdoor cats (#2921). Follow-up: #3183 (a kitten and a cup, Miele found, the kittens' bestiary cards).

### Squirrels (#2345, #2663)

The web's ten squirrels come from `export-squirrels.js` (one zone per look, `squirrel-<name>` in ASCII, exported with
`omgivning`) and live on the derived `SiteWorld` level (`squirrels.py`, called by `build_site.py`):

- **Models:** the web's `models/squirrel-rigged.glb` with each animal's `squirrelRigGeometry(spec)` (the near look: coat,
  belly, tail and tail tip as vertex colours, roughness 0.85) and the rig's five clips (idle, run, flick, climb, eat). The
  importer keeps COLOR_0 through `M_SquirrelCoat` (a skeletal copy of `M_LundenGltfVertexColor`). The look's `scale` is
  the component's scale and the rig sits `HAUNCH` (6.5 cm × scale) ahead of the actor along the body (the AnimBlueprint's root offset, #2954), as `Squirrels.pose`
  puts the group's origin at the haunch, so sitting up and climbing pivot there. No shadow (the web casts none).
- **Day:** `squirrelDay()` builds the web's own `Squirrels` on the export's site (main.js's arguments: `treeFeet`,
  `southTreeFeet`, `treeForms` with every tree's climbing frame from `src/squirrelclimb.js`, `squirrelWalk`, the nut rule,
  `onVehicle`, `farWalls`) with a seeded random source and nobody near, and drives it as a solo leader's
  `Squirrels.update` does (the NutField out, `focus` then `SquirrelBrain.update` at 20 Hz) from 22:00 the day before
  through 15 July 2027 (`BAKE_DAY`; the brains' wall clock, which drifts the home ranges, is that day's). Sampled every
  0.1 s: the haunch's place and the body's turn as `pose` computes them (yaw, and nose-up pitch plus sitting-up `rise`
  × 1.05 as roll about the nose axis), the clip `pose` would pick (eat/take → eat, on a trunk → climb, running → run at
  `max(0.6, run × speed)` in 0.5 steps, else idle; the drey → −1, hidden). A dash's wary stop or rate step shorter than
  0.45 s between two runs keeps the run's clip (the place still stops); then the keys straight interpolation needs
  (4 cm, 8°). It holds the spiral climbs up and head-first descents on the drawn trunks, the runs along limbs and hops
  between crowns, the ground trips, journeys and the night in the drey (`measurements.site.squirrels`).
- **Loop (#2952):** the whole day at that fidelity is ~170 000 keys per squirrel (a dash stops and starts several times a
  second), too much for a level actor. `loopDay` keeps the drey, the morning out of it and the evening back, and
  repeats one 15–30 min stretch of the squirrel's own day in between: a stretch that starts and ends standing at the same
  spot (< 30 cm) and holds climbs, chosen to keep the fewest keys (~3 000–20 000 per squirrel, ~20× fewer). `day.loop`
  (`start`, `length`, `until`, `source`, `eveningSource`) maps a clock: as is before `start`, `start` + (t − `start`) mod
  `length` until `until` (a whole number of loops after `start`, nearest the evening's real start), shifted back after it.
  `BP_LundenSquirrel.loop_clock` applies it before the key search. Unreal need not replay the web's day key for key.
- **Game:** `BP_LundenSquirrel` (one per animal) plays the day at `BP_LundenSky.Hour`, as `BP_LundenRiverDuck` does:
  the loop's clock, binary search for the key, interpolated place and rotation, the key's clip at its rate and at the clip time the hour
  gives (#2954: the controller keeps the clip times, see below), hidden in the drey and while `MPC_LundenVegetation` `SnowLies` is set
  (the web's `winterMonth`). Every Windows player therefore sees the same squirrel on the same trunk at the same hour,
  also one who joins later.
- **Shared with web players (#2946):** the web shares its squirrels between the players near them (`src/squirrelsync.js`,
  room `cloudflare/squirrels.js`): the earliest to arrive leads, simulates and sends the poses (`{ t: 'sq', k: 's' }` every
  0.5 s), the others follow. Windows only follows. `squirrel_share.py` (installed by `squirrels.py`): the first squirrel's
  `TellNear` (every second) sends `shared sq 1|0` with the web's hysteresis (within `SQUIRRELS.sync.enter` 120 m of the
  nearest squirrel to join, beyond `leave` 160 m to leave, never while snow lies). The launcher's
  `unreal/Launcher/SharedSquirrels.cs` tells the room `on` / `off` (again after a new welcome) and adopts the leader's
  snapshots as `SquirrelSync.adopt` does (velocity from the last pose, capped, for 0.6 s of dead reckoning). It writes
  `sq follow lead on` + 10 × `x y z yaw roll clip rate`: the pose `squirrels.js` `pose` shows, in Unreal cm and degrees,
  with the clip and rate of `export-squirrels.js` `clipOf` (the looks' scale and speed are a table that
  `SharedSquirrelsTests` checks against `src/config.js`), or `-` for an animal no snapshot carried. `follow` is 1 while a
  snapshot came within `SQUIRRELS.sync.follow` (3 s). `BP_LundenSquirrel.Step` reads the row every 0.1 s. While it
  follows and has this animal's pose, `FollowPose` glides there as `SquirrelSync.tick` does (1 − e^(−8 dt) of the way
  and of the turn, a jump when 15 m off), with the roll, clip and rate as given. Otherwise the baked day plays (a jump
  back to the hour's place, as the web's `resync`). A Windows player the room makes leader while somebody else is near
  yields: `off`, then `on` again after 3 s (doubling to at most 60 s when it is led again soon after), so it comes back
  as the newest player and follows. Alone it stays the silent solo leader. *Deviations:* a Windows player never leads,
  so web players never see the baked day. The follower's dead reckoning does not stop at Höje å's bank (the web's
  walkable rule is not in Unreal; at most 0.6 s of the leader's speed). Nuts, feeding and the lure (`n`, `D`, `t`, `p`,
  `F`) are #2947. Checks: `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~Squirrel` (the config table and
  the pose against the web's formulas, the follow/yield/welcome state machine, and a private local Worker with a web
  leader from `tests/squirrel-web-client.mjs`: a late Windows join, a later web join after a silent Windows leader, a
  reconnection, the leader leaving) and `tests/test_squirrel_share.py` (PIE with injected rows).
- **Test:** `tests/test_squirrels.py` (PIE in L_Lunden): every animal with its own look and day; a squirrel's run over
  the ground, its climb up the trunk (nose up) and its place in the crown, each joined mid-behaviour at the baked place,
  clip and clip time; the climb again one loop later; at most 25 000 keys each; all ten in the drey at 03:00; snow keeps them in. The web pictures come from
  `tests/squirrels-web.cjs`, which puts the real app's squirrel at the pose Unreal played (the key at `dayClock`),
  poses it with `Squirrels.pose` and renders the canvas from Unreal's eye (re-baking inside the app gave another day) ([#2663 verification](../verification/2663/README.md)).
- **Scare (#2947, the web's #1698).** `squirrel_scare.py` (installed by `squirrels.py`).
  - **When:** the baked day shows the squirrel out on the ground: an idle, run, flick or eat key with a surface within
    40 cm under it (*guess*). The local player frightens it within `SQUIRRELS.touch` (1.5 m). Within its look's `shy` ×
    `scareReach` the player frightens it when moving faster than `scareSpeed` (1.1 m/s) or after rising from a crouch
    within `roseFor` (1.5 s) (`squirrelbrain.js scared`, `squirrels.js trackVisitor`).
  - **Values:** the export gives these, and each look's speed, shy range and calm, as `site.squirrels.scare`
    (`export-squirrels.js scareRows`).
  - **Order:** `ScareCheck` runs every 0.1 s after `AdvanceDay`. `AdvanceDay` keeps the baked pose in `BakedAt` /
    `BakedRot` and places nothing while `Off`.
  - **`ScareStep` phases:**
    1. Flee to the foot of the nearest trunk the squirrel climbs in its own baked day (`ClimbFrom` / `ClimbTo`: each climb
       from the ground rising at least 1.5 m, one per trunk). It runs straight over the ground at `flee` × its speed, and a
       trace gives its height.
    2. Climb on that climb's own keys.
    3. Cling at the top for `scareTime` × its `calm`, then until its day is on the ground again (in the drey: it goes in).
    4. Climb down the same keys head first.
    5. Run at `run` × its speed to where the hour now puts it, and rejoin the day.
  - **Counting:** each scare counts `Scares` and calls `BPC_LundenBestiary.Record('squirrel:<name>', 'scare')` on the
    player controller.
  - **Shared:** while a web leader is followed (#2946), the leader's brain does the scaring.
  - *Deviations:*
    - Only the local player scares.
    - The flight runs straight, with no walkable rule.
    - The trunk is one of the squirrel's own baked climbs.
    - The way back can end with a jump when the day has climbed a trunk meanwhile.
  - **Test:** `tests/test_squirrel_scare.py` (PIE on a long ground stretch):
    - A still player 3 m off does nothing; a touch frightens the squirrel.
    - It flees to a trunk, climbs, clings, comes down head first and rejoins its day.
    - A launched (running) player within the shy reach frightens it too.
    - The bestiary counts both scares.
  - **Builder note:** a value a later node of the same Blueprint function compares is kept in a variable first (`Gap`,
    `StepCm` in `RunTo`). Comparing the pure nodes directly gave a wrong `Reached`.
- **Life on top of the clips (#2954, the web's #2128 `squirrellife.js` and `squirrels.js pose`).** `squirrel_motion.py`
  (installed by `squirrels.py`).
  - **Clips:** the figure plays its look's `ABP_LundenSquirrel_<zone>` (one per look: each zone has its own skeleton),
    no longer single-node clips. The controller keeps every clip's time (`ClipTimes`, advanced by `ClipRates` each tick
    and wrapped at the clip's length). `AdvanceDay` starts a new clip at the hour's clip time, `PlayClip` (the scare and
    the shared follow) from its start. The AnimBlueprint evaluates the five clips at those times and cross-fades in
    0.15 s (the web's `crossFadeTo(next, 0.15)`), by four bool blends on `ShowClip`. It reads the controller through the
    squirrel actor's owner, which `BeginPlay` sets.
  - **Flick:** a still (idle) squirrel flicks its tail every 2–7 s for 0.6 s, the flick clip over the idle one.
  - **Life layer** (`Motion`, each tick after `Step`, within 20 m of the player, *guess*): the head's jerks (a new look
    every 0.25–0.95 s, eased at 18/s, with the scan's small looks up and down), damped when it sits up; `tailWave` on the
    seven tail joints (the S-wave, the hop's counter-swing, the sit-up curl, the cross wind from `MPC_LundenWeather`);
    `eatPaws` (forearms folded to the mouth, the paws and the nibbling nod, faded in with the clip); the hop's bounce
    and nose wobble while running; on a perch (an idle key with no ground within 40 cm under it, traced every 0.5 s) the
    slow yaw sway and the crown's wind sway (`siteWindOffset`). The bounce, wobble and sways move the rig's root bone
    (`RootRot` / `RootMove`, component space, about the actor's origin), which also puts the body `HAUNCH` ahead of the
    haunch: the figure is the actor's root component, so the builder's old relative offset never applied. The joints turn additively in bone space
    (`Transform (Modify) Bone`), as the web multiplies the bones' quaternions after the mixer: a glTF turn about x is
    Roll +, about y Yaw − (Interchange mirrors the axes).
  - **Far LOD:** beyond 20 m only the clips play; update-rate optimisation thins the figure's animation with distance.
  - *Deviations:* the baked day carries the clip, rate and nose-up roll but not the brain's state, so sitting up is read
    from a still squirrel's roll, every still squirrel looks about with the scan's jerks, there is no leap term, and the
    crown's wind sway follows the weather's wind with the squirrel's own phase (`SQUIRREL_CLIMB.sway` at a mid-limb
    weight, *guess*), not the swaying lobe's. The web's far look (a cheaper mesh) is not ported: the look's one mesh is
    already small.
  - **Test:** `tests/test_squirrel_motion.py` (PIE, a shared `sq` row puts a squirrel in front of the player): the tail
    waves and the head jerks while it stands still, it flicks, idle to eat fades over several frames and the paws come
    to the mouth, the run bounces, the tail waves on a climb; pictures in `Saved/SquirrelMotion2954`.
- **Not ported (#2663):** leading web players with the baked day (see above), nuts, feeding, the lure and the chirp
  (#2947), the scare by other players, and every day other than the baked July day. The birds of `birdflock.js`: see
  below (#2945).

### Small birds, corvids and gulls (#2945)

The web's small-bird flocks and corvids (`src/birdflock.js` SmallFlock, `src/corvids.js` CorvidFlock, drawn by `src/birds.js`)
come from `export-small-birds.js` (zone `small-birds`, exported with `omgivning`) and live on the derived `SiteWorld` level
(`small_birds.py`, called by `build_site.py`):

- **Models:** one static mesh per kind, the web's own geometry at unit size (`sparrowGeometry`; `corvidGeometry` for the
  jackdaw, the hooded crow and the magpie) with its vertex colours and UV0.x = 1 on the wing vertices (the web's `aWing`;
  its side is the sign of x). `M_LundenSmallBird` is lit (#2952: the web's look is the gull shader's flat two-tone shade) and
  does the gull shader's wing as a World Position Offset in the mesh's frame: the folded wing pulled in and swept back
  (`fold`), the wingbeat about the wing root (`flap` × `flapAngle` × sin(time × `flapHz` × 2π + phase)) and the far
  enlargement (`farScale` × the bird's enlarge from `scaleFrom` to `scaleTo` m); flap, fold, phase, `flapHz` and the enlarge
  are custom primitive data 0–4 (the enlarge defaults to the small birds' `farEnlarge`; the gulls set 1, as `writePose`).
  The actor's scale is the kind's `size`. The gull is one more kind (`gullGeometry`, the near model).
- **Loops:** `small-birds-day.mjs` builds the web's flocks as `Birds.setupLife` does, on the perches `collectPerches` finds
  with main.js `birdSources` on the export's site (tree crowns, the built world's roofs, the pergola beams and the park
  bridge's handrails, the courtyard's gravel and lawns, the park's glades): per home area of `BIRD_LIFE.flocks` the small
  birds and each corvid species with July's `corvidCount` (the squirrels' baked month). Each flock is stepped with nobody
  near (1/30 s) from its constructor's start, sitting on its first group. After at least 600 s the next calm departure is
  steered back to that group, each bird to its own first spot (a landed bird then keeps still until the last is down), and
  the loop ends when all sit there: its last pose is its first, apart from the yaw (a sitting bird's turn is instant on the
  web too). Sampled every 0.1 s and reduced to the keys straight interpolation needs (2 cm, 4°, fold 0.1, every flap or
  sitting change): 8 flocks, 30 birds, 600–700 s loops, ~35 000 keys. The rotator is the gull shader's pose (yaw, then
  `tip` by pitch and `roll` by bank in the bird's frame) as FRotator angles for the mesh's axes (`birdRotator`). Each stay
  on a group (`settled`, its next departure `until`, the spots' centre, reach = the perch kind's `flush` distance + the spots'
  spread, height window `flushUp`, + 3 m in a tree) is kept for the flush. `node tools/unreal-engine/small-birds-day-test.mjs`
  checks the loops on a small synthetic site.
- **Game:** `BP_LundenBirdFlock` (one per flock) shows its birds as `Birds.update` does: daylight from `BIRDS.day` (0.3);
  the small birds also only below `BIRDS.rain` (MPC_LundenWeather `Rain`) and without snow (`SnowLies`), the corvids in any
  weather; the eye within the home area's radius + `BIRD_LIFE.wake`. Its clock is `BP_LundenSky.Hour` × 3600 + its own
  `Offset`, wrapped onto the loop. While the flock sits on a group and the eye comes within that stay's reach and height
  window, `Offset` jumps the clock to the stay's departure (`Flushes` counts it; 1.5 s calm): the flock goes up and off,
  locally, as on the web, where every visitor's flock is local. `BP_LundenSmallBird` (one per bird) plays its keys at its
  flock's clock (fixed-step binary search, straight interpolation) and eases over 0.4 s from where it sat after a flush.
  Every Windows player, and one who joins later, sees the same flock at the same place at that hour until someone flushes it.
- **Test:** `tests/test_small_birds.py` (PIE in L_Lunden): the courtyard flock flying in, gliding down and sitting on its
  spots at the baked poses, every other flock at its baked place, a flush when the player walks up (the birds rise and
  leave their spots), none at night. The web pictures come from `tests/small-birds-web.cjs`, which puts the real app's
  flock at the poses Unreal played and renders it from Unreal's eye.
- **Deviations and not ported:** the flush leads to the loop's next group, not to one far from the threat in a tree or on a
  roof, and only from a settled flock (the web also flushes a flock still landing); the outdoor cats do not flush the birds,
  nor stalk or chatter at them (#2654); the corvids' numbers are July's in every month; no bird calls (`src/birdsong.js`).
- **Gulls:** the web's gull is a pure function of its page clock: ten circle `BIRDS.center` on seeded radii, heights and
  speeds (`birds.js` vert: bob, bank sway, the glide gate on the flap), three of them high (hidden under a cloudy sky,
  `SKYLAYER.cloudy`); the seven low ones land now and then (`GullRoost`: a seeded period and offset, a glide from the circle
  point at the cycle's start to a spot, a stand with the wings folded and the head turning, a rise back into the turning
  circle) on `gullSpots`: roof ridges of the built world within `BIRD_LIFE.gull.area` and main.js's river bank points
  (every 9 m on dry ground, now also in the export's `birdSources`). `gull-day.mjs` builds the app's own `Birds` on the
  export's site and writes `site.smallBirds.gulls`: the seeds and every landing cycle of one day (t0, touchdown, take-off,
  end, the circle point at t0, the spot, the glide heading), ~2 900 cycles, plus `checks` (poses from the web's own
  `GullRoost.pose` and circle). `gulls.py` builds `BP_LundenGull` (one per gull, with a gull mesh actor): at
  `BP_LundenSky.Hour` × 3600 (the web's page clock becomes the sky's day clock, so every Windows player sees each gull at the
  same place) it evaluates the circle, finds the cycle (binary search on t0) and the glide, stand or rise as `GullRoost.pose`
  does, turns the pose into a rotator (`Orient`: the bill and up vectors, `MakeRotFromYZ`), and flushes a gull from 1.5 s
  before its touchdown until its take-off when the eye comes within `gull.flush` (9 m) across and 6 m in height: it rises
  away from the eye back into its circle over `gull.takeoff` s and skips that cycle (locally, as on the web). Shown as
  `Birds.update`: daylight, below `BIRDS.rain`, no snow, the eye within `BIRDS.far` of the centre.
  `node tools/unreal-engine/gull-day-test.mjs` checks the rows on a synthetic site; `tests/test_gulls.py` (PIE) puts every
  gull at each web check pose (place and the bill/up axes), flushes a gull standing on the bank and finds none at night;
  `tests/gulls-web.cjs` renders the web halves at the same moment from the same eye. Deviations: no fade in or out, the
  near model at every distance (no `lodNear` switch), no gull calls; the flush threat is the eye only (no cats).

### Fish in Höje å (#2345, #2664)

The web's 18 fish (`RIVER_FISH`, src/riverfish.js) come from `export-river-fish.js` (zone `river-fish`, exported with
`omgivning`, imported by `river_fish.py` through `import_world.py`'s adapter path) and live on the derived `SiteWorld` level
(`river_fish.build`, called by `build_site.py`):

- **Models:** one static mesh per species (`river-fish-<species>` in ASCII): `src/fishsurface.js` `buildFishSurface` at the
  live density, normalised as `riverfishmodel.js` does and scaled to the species' `len`, `w`, `h`, with the species' own
  skin colours as vertex colours. UV0 carries the web's flex (`x` the tail share, `y` the amplitude in m), so
  `M_LundenRiverFish` bends the tail as `fishSpeciesMaterial` does, as World Position Offset. Plus the rise ring
  (`river-fish-ring`, the web's `RingGeometry`). No Nanite, no collision, no shadow, culled at `RIVER_FISH.drawDist`.
- **Loop:** the fish are pure functions of the room's clock on the web (riverfishswim.js `fishAt`, riverfishschool.js
  `presentAt`: loose schools, still moments in the lee of a stone or lily pad from RiverFlora's summer cover, quick takes
  at the surface), and nothing depends on the hour. `river-fish-day.mjs` samples `presentAt` every 0.2 s over one loop of a
  divisor of a day (the one with the smallest seam, 3200 s today), eases its last 60 s into its start along the river (so a
  fish never cuts across a bank) and keeps the keys straight interpolation needs (3 cm, 6°; ~49 000 keys for all 18). The
  loop's rings (each shared rise moved by `moveRing`, each school take) are listed once with their birth and size.
  `node tools/unreal-engine/river-fish-day-test.mjs` checks the species, the loop's closure, every key in open water over
  the drawn bed and under the water line, and the keys against the web within 6 cm.
- **Game:** `BP_LundenRiverFish` (one per fish) plays the loop at `BP_LundenSky.Hour` × 3600 mod the loop length: binary
  search, interpolated place, yaw, speed and water line, the web's body wag (`RIVER_FISH.wag`, faster with speed) about the
  vertical, and the water line handed to the material (custom primitive data 0; 1 = the flex phase). It does nothing while
  the camera is far from the fish's whole stretch. `BP_LundenRiverFishRings` shows the loop's rings alive within the draw
  distance on a pool of 16 ring meshes (`M_LundenRiverFishRing`: additive, the web's glow dimmed at night by the weather
  collection's `Daylight`). Every Windows player, and one who joins later, sees the same fish at the same place.
- **Under the water (#2952):** the web paints a flattened, darkened shape on its opaque water. Unreal draws the fish where
  it swims: `M_LundenRiverFish` is translucent and lit with its own depth test against the scene depth. Seen from above it
  shows the fish where the first opaque thing along the view ray is the water surface (within 10 cm) or further, so banks,
  bridges and piers still hide it; Schlick's Fresnel for water and the path through the water (1/e over 120 cm, *guess*
  for a turbid lowland stream) fade it and shift it toward the water colour. From under the water it is depth-tested as
  usual. The fish therefore look deeper and dimmer than the web's, and fade at grazing angles from far banks.
- **Sharing:** on the web `riverfishsync.js` shares only the room's clock, the seed and the caught fish (fish ids gone until
  their respawn); every client computes the same fish. Unreal plays the deterministic loop on the shared sky clock (the
  same fish for all Windows players, not the web's places at the same instant).
- **Caught fish (#2965, `river_fish_catch.py`):** the launcher's `unreal/Launcher/SharedRiverFish.cs` speaks the room's
  `rf` messages (`cloudflare/riverfish.js`): `on` / `off` as the game's `shared rf 1|0` says (the first fish's `TellNear`,
  every second: within `RIVER_FISH.sync.enter` 70 m of the nearest fish to join, beyond `leave` 90 m to leave; the web
  measures from the river, which the 18 fish line), the room's gone list (`L`, `g`, on the room's clock) as one row
  `rfg` + 18 × the seconds until the fish is back, and our catch as `c` { f, b } in the life the room last named.
  `BP_LundenRiverFish.StepGone` (first in `Advance`) reads the row every 0.5 s: a gone fish is hidden and put far away
  (no float finds it, nobody sees it) until its time is up, then it is back where the loop has it. The rod's `LandCatch`
  (river fishing, #2355) hides the fish it landed; a fish hidden while it is in the river is our own catch: gone for
  `RIVER_FISH.sync.respawn[0]` 300 s (the web's solo catch) and `shared rf c <id>` asks the room, which believes it only
  when the player stands within `sync.reach` 30 m of where the web's fish is (the loop need not agree); an accepted one is
  gone for the web players too (300–600 s). *Deviation:* the web's fish comes back as a new fish (its next life, another
  path); the loop has only the first lives, so the same fish comes back. Checks: `dotnet test unreal/Launcher.Tests --filter
  FullyQualifiedName~River` (the count against the web, the gone list and catches on the room's clock, and a private local
  Worker with `tests/river-fish-web-client.mjs`: a web catch gone in the Windows row, a Windows catch gone for the web, the
  list again after a reconnection) and `tests/test_river_fish_catch.py` (PIE: injected rows and the station's `LandCatch`).
- **Test:** `tests/test_river_fish.py` (PIE in L_Lunden): all 18 fish with their species mesh and material; for each
  view in `site.riverFish.views` (a school or a big lone fish at its best loop moment from the nearest park path 3–25 m
  away, the first school also from the bank top, and the fish nearest the GC bridge from its footway) the first exported
  eyes the game's trace sees through, the fish at the loop's place, under the water line, over the bed and not inside a
  bank, the same one loop later, and the picture with and without the fish from the eye where they change it most; a ring
  of the loop showing; PIE started again (a late joiner) with the fish at the same places. From the park paths the near
  bank's crest hides the water in Unreal, so the school and the pike are seen from the bank top and the GC bridge. The
  web pictures come from `tests/river-fish-web.cjs`, which puts the real app's RiverFish on the same fish clock
  ([#2664 verification](../verification/2664/README.md)).
- **Not ported (#2664):** the shark (#1769), feeding and scaring by a swimmer (`riverfishfeed.js`), the winter cover
  without lily pads (all #2965); a catch counted in the bestiary (`catch`); the web's flattened look (replaced, see above).

### River fishing (#2355, #2696, #2697, #2698)

The web's rod under the road bridge (`src/fishing.js`, `FISHING`) is `BP_LundenRiverFishing` on the always-streamed
`Level_RiverFishing` (`build_river_fishing.py` with `river_fishing_input.py`, `river_fishing_play.py`,
`river_fishing_species.py`, `river_fishing_keep.py`, `river_fishing_ui.py`), from the zone `river-fishing-props` (`export-river-fishing.js`:
the rod, the float and one caught-fish model per species at 1 m) and `interaction.riverFishing` in `measurements.json`.

- **Rod.** E takes it under the bridge; in the hand it goes along the whole river. Laid down away from home it is drawn
  within the web's `drawDist` and is back under the bridge after `respawn` s (the web's `rodWatch`).
- **Cast.** A click or E casts where the eye's ray meets the water, as `aim()` does: the water line where the eye stands,
  2–14 m horizontally (a longer look is shortened), not within `edge` of a bank. `RiverProject` runs the web's
  `riverProject` / `riverPoint` / `waterAt` on the exported centre line (`river.pointsCm` with the water line as Z,
  `river.halfCm`). Walking more than `reach` from the float reels in ("Linan vevades in").
- **Bite (#2696).** From `minSeconds` after the float lands, each frame asks `Appetite`: every river fish (the meshes of
  #2664 tagged `river-fish:<id>`, where the loop has them now) within `radius` of the float that is not shy weighs its
  species' appetite × (1 − distance / radius); the hazard is `rate` × the sum and a draw over the weights picks the fish,
  as the web's `appetite()`. A missed bite makes that fish shy for `shySeconds`; with no fish near the float the web's
  idle hint comes after `idleHint` s. Under the bridge no fish comes within the radius in the loop, so as on the web the
  angler has to walk along the river.
- **Catch (#2697).** The hooked fish becomes one of `FISHING.keep` (6) kept catches (`river-fishing:kept:<n>`, each with a
  `carry:river_fishing_kept_<n>` grab box): its species model at the length the web gives that fish (`catchCm(id, 0)`,
  the room's first life), "Du fick en abborre, 23 cm!", straight into the ordinary hand (`fishing_hand.py` hooks
  `UseCatch` / `EatCatch` into `BPC_LundenHand`, 🐟 in the inventory). It is stowed, taken out, put down and taken like any
  carried thing; with all six used the oldest one neither held nor stowed goes (`Fishing.addFish`). Species, length,
  cooking, bites, pan and a serial identity are saved per profile in `KitchenValues` (`fishing.kept.<n>.<field>`), the
  pose and place by the hand's own save; the hand restores once `Level_RiverFishing` is visible too.
- **Cooking (#2697).** E with an unbitten catch on the pan standing on the hob lays it in ("Slå på plattan så steks fisken"
  when off, "Stekpannan är upptagen" with the egg or another catch); it rides with the pan and cooks at
  `cookRate('caughtFish', 'pan')` up to `burn`, tinted by `CaughtFish.paint` (white → golden → charred × skin / lum, and its
  roughness / metalness) on the glTF material's `BaseColorFactor` / `RoughnessFactor` / `MetallicFactor`. Taken out it
  stops. E with nowhere to put it: raw, "Fisken är rå – grilla eller stek den först"; cooked, a bite (four eat it).
  The grills are not ported and the oven tray takes no catch yet (#2873, #2872), so the pan is the only cooker for it, and every catch is held at the one
  pose of a 30 cm fish.
- **Shared catches (#2698, #3038).** Every catch has the web's drop id (32 lowercase hex digits, `CaughtFish.dropId`;
  saved in `HandItems` `fishing.kept.<n>.drop`) and goes through the room's drop journal (#1855: `cloudflare/sharedfish.js`,
  `src/sharedfishclient.js`) like a web player's. The game reports its catches (`shared df s n …`, `river_fishing_drop.py`
  SendDrop, at most 4 Hz and again every 2 s) and the launcher (`unreal/Launcher/SharedFish.cs`) asks the room for the
  difference, one request at a time: a catch laid down is put, a lying room fish taken into the hand is taken, one held
  across a reconnect is resumed with the launcher's key, a shared one that is eaten or gone is consumed. Its rows
  (`dfo` every live row, `dfx` a catch that is no longer ours) are read by ReadDrop: a web player's fish lying nearby is
  shown in a free catch (KeptForeign: the room's, not saved) and becomes the player's own when the room says it holds it;
  a catch taken by somebody else is let go. The launcher keeps each catch's key in its user data
  (`shared-fish-keys.json`, the web keeps them in keep.js), so a catch held in the room is resumed after a new launcher
  too. Deviations: a room fish is shown only in a free one of the six catches; a refused first put keeps the catch
  unshared.
- **Other anglers (#2698).** The presence frame's fourteenth row (`BPC_LundenNetwork.FishingWire`, set every tick by the
  station's `ShareFloat`, `river_fishing_wire.py`) is "" or "r" (the rod in the hand) or "r,x,y,z,bite" (the float on the
  water at WaterPoint, cm); the launcher (`PlayerRoom.cs` PeerFloat) sends it as the web's `hi: 'rod'` and `fb`, a change
  at once within the 6 states a second. Back to the game every figure gets an "fl" row (float, x y z cm, bite, rod) that
  `BPC_LundenNetworkPeers.ReadFloat` hands to `BP_LundenPeer.ShowFishing` (`peer_fishing.py`): the river's rod in the
  figure's right hand raised as the web's proxy (ROD_UP 0.65 rad; the hand's place is a *guess*), and within the web's
  remoteDist (60 m) the float bobbing at their spot, pulled under on a bite, with the line from the rod's tip (from 1.6 m
  above the feet without a rod), as `src/fishing.js` updateRemote. The meshes are copied from the fishing level's hidden
  rod, float and line props. Deviation: the figure holds the river's full rod model (tip at rodTipCm 188), not the web's
  simpler 1.8 m proxy, and the line is straight (the web sags it a little).
- **Release (#2696, Unreal only).** Aimed at the water with nowhere to put it, E puts the fish back ("Du släppte tillbaka
  en gädda i ån.").
  The web keeps every catch; the issue asked for release. Since #2965 the landed fish is out of the river until it comes
  back (for the web players too when the room believed the catch), so a released fish is not seen again before then.
- **Hidden fishing quest (#2699).** The web's Fiskelycka (`src/fishquest.js`, #1754): nothing shows until it is done; the
  rod taken (UseFishing), a catch landed (LandCatch), a catch taken out of the pan cooked and not burnt (TickKeep) complete
  it, and the last bite of a cooked catch is the optional fourth step (EatCatch). The station's `FishStep`
  (`river_fishing_quest.py`) calls `BPC_LundenTasks.QuestStep` (`fish_quest.py`, see
  [Daily everyday tasks](#daily-everyday-tasks-2645)), which keeps the web's step order and pays once. On completion the
  station says "Hemligt uppdrag klart: Fiskelycka! +150" and Vardagsuppdrag shows the card on top. The steps, texts,
  reward, hooks and fixtures of the web's own `FishQuest.step` come from `fishquest-contract.json`
  (`node tools/unreal-engine/fishquest-contract.mjs [--check]`). Deviations: no emoji, no chime, no score (the 150 points
  are shown, not added: the Windows game has no score yet); there is no grill for fish in Unreal yet, so the pan is the
  only way to cook. Test: `tests/test_fish_quest.py`; [#2699 verification](../verification/2699/README.md).
- **Not here:** bait. The web's rod has no bait; its only bait is the swimmer's cracked mussel that lures a fish to the
  hand (`riverfishfeed.js`), part of #2965. The shark (#1769) is not ported either.
- **Contract.** `node tools/unreal-engine/fishing-contract.mjs [--check]` writes `fishing-contract.json` from the web code
  (source hashes; the species; every fish's species and caught length; the river line; fixtures of the web's own
  `appetite()` on fish lists round a float and of the river frame). `node --test tools/unreal-engine/river-fishing-export.test.mjs`
  checks the export against the web and the contract.
- **Test.** `tests/test_river_fishing.py` (PIE with -WithRhi, real E and mouse input): the rod under the bridge (not while
  measuring), a cast there with nothing near and the idle hint; then three lone fish (perch, roach, pike) at a stopped sky
  clock: the cast 3.5 m from the fish, the game's weight against the web formula, a missed bite and the shy fish, a struck
  bite, the species model and length against the contract, put down and taken again, released; the reach and the rod's
  return. `RateScale` (1 in the game) shortens the waits. Results: [#2696 verification](../verification/2696/README.md).
  `tests/test_river_catch.py` (#2697): two kept catches, stowed and taken out (F1–F6), one put down on the worktop, PIE
  restarted on the same profile (same identity, place and pose), the pan onto the hob, raw refusal, into the pan, the
  cooking rate, the tint and surface against `fishing-contract.json` `keep`, the busy pan, out of the pan, four bites.
  Results: [#2697 verification](../verification/2697/README.md).
  `tests/test_river_drop.py` (#2698, through the real receiver: the bridge's peers.csv and game-*.csv): the drop id, the
  reports in the hand and lying, let go when taken by another player, a web fish shown and taken, the drop id after a
  restart. `Launcher.Tests/SharedFishTests.cs` runs the launcher against the local Worker with a web player on the web's own
  SharedFish (`tests/fish-web-client.mjs`): put, the web's take (owner switch), the web's put, the game's take, a
  reconnect while holding (resume), a new launcher on the same user data (resume with the saved key), consume; and the
  floats both ways (`FloatsBiteAndLinesGoBothWaysAndAfterAReconnect`: rod, float, bite, a reconnect, at most 6 states a
  second, no duplicates). `tests/test_peer_fishing.py` (PIE, -WithRhi, through the real receiver): another player's rod,
  float, line, bite, the 60 m limit and a reconnect, and our own rod, float, bite and reel on the wire and in the bridge's
  packets. Results: [#2698 verification](../verification/2698/README.md).

### Flora, mussels and drift in Höje å (#2345, #2665)

What grows, lies and drifts in the river comes from `export-river-habitat.js` (zone `river-habitat`, exported with
`omgivning`, imported by `river_habitat.py` through `import_world.py`'s adapter path) and lives on the derived `SiteWorld`
level (`river_habitat.build`, called by `build_site.py`):

- **Meshes:** the web's own geometry functions, one static mesh each: a field stone, a ribbon-weed clump (UV0.x = its height
  for the sway), a water-lily pad with its stem, a lily flower (src/riverfloraview.js) and a blue mussel (src/mussels.js
  `musselGeometry`), all with the web's vertex colours; plus the drift ribbon (below). No Nanite, no collision, no shadow.
- **Places:** `measurements.site.riverHabitat` lists every instance the web draws: RiverFlora's 475 stones, 432 weed clumps,
  92 lily pads and 28 flowers on the drawn bed and water line (main.js's `swimBedY` / `swimWater`), and the 343 mussels of
  `musselSpots` with main.js's arguments (`counts`). Each row is the Unreal
  transform (web turn `a` about +Y = Unreal yaw −a; scale (sx, sy, sz) = Unreal (sx, sz, sy)) and, for stones and weed, the
  instance's linear tone. `build` adds them as foliage instances (one instanced draw per kind) and writes the tone (custom
  data 0–2) and the weed's sway phase (3, the web's x × 1.7 + z × 2.3). Cull distances are the web's: `RIVER_FLORA.drawDist`
  (80 m) for the flora, `MUSSELS.near` (9 m) for the mussels.
- **Materials:** `M_LundenRiverStone` / `M_LundenRiverWeed` (vertex shade × tone; the weed leans downstream and sways by its
  height squared as the web's `weedMat`, World Position Offset), `M_LundenRiverLily` / `M_LundenRiverLilyFlower` (masked to
  `RIVER_FLORA.lilies.months` and `bloom` by `MPC_LundenVegetation.Month`, as `floraSeason`), `M_LundenRiverMussel`.
- **Drift:** the web moves 300 flecks of foam (and one leaf in twenty) round the camera every frame. Unreal draws them in the
  material of one ribbon lying `RIVER_DRIFT.surface.lift` over the water along the drift path's smoothed centre line
  (`driftRiver`), whose lanes bend round the bridge piers in its geometry (the web's `DriftField.around`); UV0 = (chainage m,
  lane −1 … 1), UV1.x = the lane's half width. The water's own coordinate (chainage − `speed` × seconds) is cut into cells
  `cellM` (0.64 m) long and four lanes wide; a cell holds a fleck with chance 0.5, the web's 3.1 flecks per metre of river.
  The web's hash gives each its place in its cell, size, stretch, kind, colour and opacity, and the web's soft dot its shape;
  the river's ends fade over `endFade`, the distance over 56–75 m (`drawDist`). Translucent (lit per pixel, as the fish) with the web's
  soft partial opacity, lit like the water. The seconds are the shared room time: `BP_LundenRiverDriftClock` writes
  `BP_LundenSky.Hour` × 3600 into `MPC_LundenRiverHabitat.Seconds` every frame, so every Windows player sees the same flecks
  at the same place. Nothing runs per fleck on the CPU, and the flecks are drawn the whole river long, not only in a window
  round the eye (#2952).
- **Seen from above:** as on the web the stones, weed and mussels lie under the opaque water surface; they show to a camera
  under the water only, and so to a diver (#2706).
- **Test:** `tests/test_river_habitat.py` (PIE in L_Lunden): every instance of the export at its place, turn and scale with
  its material; the drift clock; for `site.riverHabitat.views` (a flowering lily patch from a park path and from the bank
  top, the drift from the GC bridge) the picture with and without the habitat, the lilies gone in January, the flecks moved
  three seconds of the clock later and the same at the same hour. The web pictures come from `tests/river-habitat-web.cjs`
  ([#2665 verification](../verification/2665/README.md)).
- **Not ported (#2665):** the specks under the surface for a diver (`RiverDriftUnder`) and taking, putting down and cracking
  mussels: both need diving (#2969). The web's butterflies exist only as the outdoor cats' chase (ported with them, #2926).

### Diving and air in Höje å (#2358, #2706)

The local swim reach east of the car bridge (`river_swim.py`, `BP_LundenRiverSwim`) also dives. `river_dive.py` adds it to the
same actor and is built with it by `build_site.py` (its source and the contract are in the site stamp). The web's numbers come
from `tools/unreal-engine/dive-contract.json` (`dive-contract.mjs`, `--check` fails when `src/swim.js`'s dive and air functions,
`SWIM.dive` / `SWIM.air`, `src/diveair.js`, `src/divelook.js` or the `#air` CSS change):

- **Dive:** holding the ordinary Crouch input (Left Ctrl, the pad's right face button; `bWantsToCrouch`) while swimming takes
  the eye down at `SWIM.dive.rate` to `eyeOverBed` over the bed traced under the swimmer (`diveMax`), released it rises at
  the same rate (`diveStep`); climbing out always surfaces. Under the surface (`Diving`) = the eye `SWIM.dive.under` below
  its floating height (`isDiving`).
- **Air:** the web's `airRate` / `airStep` / `airWarning`: 60 s still, ×1.6 stroking, up to ×2.4 straight against the current,
  back at 15 s/s anywhere else; the warning is the last `SWIM.air.warn` seconds at the current rate. Out of air the swimmer
  is helped up the nearest bank with full air (`Drown`): the web's drowning is a death through Fall, which Unreal lacks.
- **Meter:** `WBP_LundenAirMeter` (index.html `#air`: top centre, a 120 × 8 bar on a dark rounded panel, "Luft" instead of
  the 🫧 glyph); shown under the surface and until the air is full again, red and blinking in the warning.
- **View under the surface:** `M_LundenDiveLook`, a post-process blendable on an unbound volume weighted in over
  `SWIM.dive.look.fade` while the camera is under the water line: the scene's own height-fog colour × `look.tint` pulled
  in from `near` to `far`, the mask's wash and rim (scaled to the fog's brightness) and the warning's dark edge. It runs in
  the HDR scene before tonemapping (#2952), so it is not a pixel match for the web's DOM wash.
- **Test:** `tests/test_river_dive.py` (PIE, `-WithRhi`): from the bank with W into the water, Left Ctrl down to the bed
  limit, the air still / upstream / downstream, the warning, the rise and the recovery, the meter hiding at full air, and W
  up the far bank. `tests/dive-contract.test.mjs` checks the contract; `tests/dive-web.cjs` takes the web pictures.
  Results: [#2706 verification](../verification/2706/README.md).
- **Stroke, sounds, shake and drowning (#3035).** The contract adds `SWIM.kick`, fixtures of one stroke and of a stroke up
  from the bed (`kickStep` / `kickDepth` at 60 Hz) and hashes of `swim.js`'s stroke functions and `audio.js`'s diver sounds.
  - *Stroke* (`KickStep`): Space or the pad's A while swimming (not climbing out) is `kickStart`: one push the way the eye
    looks under the surface, level along the heading at it, `SWIM.kick.speed` fading linearly over `.time`, the next only
    after `.pause`. Its average velocity over the frame (`KickV`) is part of the swimmer's own stroke (the air's rate, the
    upstream part, `Moving`), and its vertical part works as `kickDepth` in `DiveStep`: against the crouch rule it takes
    that rule's place, fully while at least `.hold` × the dive's rate. Each stroke plays `sfx.swimStroke` (surface or under).
  - *Sounds* (`AirSounds`, baked by `dive_audio.py` into `Generated/DiveAudio`, 2D in the Effects class as the web's
    `out(null)`): `sfx.bubbles(6)` going under and `bubbles(2…5)` at 0.7 every 1.6–3.6 s under the water, heartbeats every
    `beat` (0.95 → 0.38 s) in the warning (the nearest of five baked `heartbeat(k)`), a gasp surfacing with under 35 % air.
    Under the water everything is muffled: `SM_LundenUnderwater`, a SoundMix whose adjuster puts the web's 900 Hz low-pass
    on `SC_LundenMaster` and its children, is pushed going under and popped at the surface (`setMuffled`).
  - *Shake* (`Shake`): in the warning the view rolls by `roll` × warn × (sin a + ½ sin(2.3a + 1)) at `hz` (the control
    rotation's roll) and the eye moves `shift` × warn × sin(1.3a + 2) up and down (`ShakeZ` in `SurfaceView`). *Deviation:*
    the web's 1.2 cm sideways offset is not carried (the pawn's eye view has no sideways offset without a player rebuild).
  - *Drowning:* out of air the swimmer gets full air back and the eye surfaces (`DiveAir.reset`), `sfx.drown` plays and
    `BP_LundenPlayer.Die` starts the death's blackout and wake point, as the web's `onDrown` death through Fall; on the wake
    (`Revives` counted on) the web's notice "Luften tog slut – du lever igen" (without the 🫧). Without that pawn the old
    help up the nearest bank remains. Not carried: the cover text (as every Unreal death) and the web's death report.
- **Test (#3035):** `tests/test_dive_effects.py` (`-WithRhi -WithSound`, the silent mixer recorded from the main submix):
  a stroke at the surface (one, level, at the web's speed; none inside the pause, the next after it), going under (the
  bubbles' burst, muffled: the share of the recording over 2 kHz falls from 0.58 to 0.18), a stroke up from the bed with
  Ctrl held against `kickDepth`'s fixture (58 cm against the web's 54 cm in 0.4 s), the warning's heartbeats, roll and
  shake, the gasp surfacing, and the drowning: the blackout, the wake on land and the notice. Results:
  [#3035 verification](../verification/3035/README.md).
- **Not ported:** the specks under the surface (`RiverDriftUnder`: 220 points drifting with the water between the surface
  and the bed round the eye; they need their own exported layer of the drift path, see #3035). Other players swimming and
  diving: the next section (#2707, #3036).

### Other players swimming and diving (#2358, #2707)

Nothing new travels for a swimmer: the web tells one by its feet `WALK.waterDepth` or more under the river's surface where
one can swim (`main.js` `swim` → `src/ghosts.js`), and a diver by its `c` there (`c: player.crouched || !!player.swim?.dive`).
The launcher carries feet and crouch as on land (no launcher change).

- **Unreal → web:** `river_swim.py` keeps the swimmer's capsule 2 cm over the traced bed, so its feet are under the web's
  water; `BPC_LundenNetwork.LocalFrame` sends crouched while the pawn is in `MOVE_None` (the swim) with the Crouch input held,
  as the web's diver does.
- **Web → Unreal:** `BP_LundenPeer.SwimStep` (`peer_swim.py`, every tick after `Advance`) reads the local swim reach
  (`site.riverSwim`, the only water a player swims in Unreal): `Wet` when the feet are in it, `WALK.waterDepth` under its
  water line and the figure not resting. The speed through the water is the last row's step less the river's current
  (`ThroughCm`). The web's eases give `SwimAmt` (`SWIM.avatar.ease`), `StrokeAmt` (through the water faster than
  `strokeSpeed`, 4/s) and `DiveAmt` (`Crouch` in the water, `SWIM.dive.avatar.ease`), and `BP_LundenAvatar` gets them. The
  figure sinks by the web's `sink`: the clips' water line (mixed as the clips are, × `HeightScale`) at the surface, a
  diver's to `SWIM.dive.eyeOverBed` over its feet. The name tag goes down with it, and its legs neither walk nor crouch.
- **The pose:** `swim-pose.mjs` runs the web's own `Avatar.update` headless at four steady states (treading, stroking, and both
  under water) for one whole period of their motions each (5 s and 100/11 s). It bakes them through the lying pose's
  Web-to-Mannequin retarget into `AS_LundenSwimTread`, `AS_LundenSwimStroke`, `AS_LundenDiveTread` and
  `AS_LundenDiveStroke` (`build_avatar_rig.py --swim-only`). `ABP_LundenAvatar` blends treading ↔ stroking by `StrokeAmt`,
  surface ↔ under by `DiveAmt`, and all of it over the land pose by `SwimAmt`. *#3228:* the retargeter measures each bone
  against `IK_LundenWeb`'s rest, which faces the other way, so `swim-pose.mjs` exports every bone as its web rotation
  followed by half a turn round the vertical in its own frame (the hips `q H`, the others `H⁻¹ q H`, positions `H⁻¹ p`).
  Before that, the Mannequin's pelvis and spine came out turned round: the swimmer lay on its back with its shoulders
  swapped while the arms kept their global directions, so the hands crossed. `swim-pose.json` keeps the clips' water lines
  and the eases, and `--check` fails when `src/avatar.js`, `src/ghosts.js` or `src/config.js` change.
- **Test:** `tests/SharedSwimTests.cs` (live, `cloudflare/dev.mjs`) puts a web player (`tests/swim-web-client.mjs`: the
  web's swimming rules and its probe on the other player) through the bank, swim, dive, surface and ashore. The game's row
  shows each step, and the web sees the game's player dry, swimming, diving, swimming and dry. After a reconnect while
  diving it dives again at once, and each player sends at most 6 states a second. `tests/test_peer_swim.py` (PIE,
  `-WithRhi`) sends the same path through `ApplyPeers`: the amounts, the sink within 2 cm, the head over or under the water
  and the reconnect. Our own player watches from the bank, dives beside the diver and climbs out again.
  `tests/peer-swim-web.cjs` takes the web's pictures of the Unreal player. `tests/swim-pose.test.mjs` checks the contract.
  Results: [#2707 verification](../verification/2707/README.md).
- **Stroke, tempo and mask (#3036).** Still nothing new travels; `swim-pose.json` adds `kick`, `kicks`, `rate` and `mask`.
  - *Stroke:* as `ghosts.js`, a jump in the speed through the water of more than `SWIM.kick.avatar.jump` to over `.over`
    m/s (the ordinary stroke never passes `SWIM.speed`) is another player's jump-button stroke: `SwimStep` starts `KickT`
    at 0 (not again within 0.8 × `SWIM.kick.pause`, `swimStroke`) against `SwimSpeed`, the web's speed eased at 10/s.
    `swim-pose.mjs` bakes one stroke from its start at the surface and under it (`AS_LundenSwimKick`, `AS_LundenDiveKick`,
    0.7 s, the web's own `swimStroke` + `kickHand` + legs). `ABP_LundenAvatar` evaluates them at `KickT` (mixed by `DiveAmt`)
    and lays them over the crawl by `KickAmt` = `kickMix(KickT / time)`. Each clip already holds the web's own mix of the
    stroke over the crawl, so at its edges the result is kickMix² of the stroke (*deviation*, visible only in its first and
    last tenths of a second).
  - *Tempo:* the crawl clips (`AS_LundenSwimStroke`, `AS_LundenDiveStroke`) run on `StrokeTime`, advanced at
    clamp(`SwimSpeed` / `SWIM.speed`, 0.6, 1.4) like the web's `swimPhase`. *Deviation:* the clips also hold the legs'
    flutter, which the web runs on its own clock; here it speeds up and slows down with the arms.
  - *Mask:* `peer_swim.py` builds `SM_LundenDiveMask` from `SWIM.dive.mask` (the skirt, the glass pane and the strap; one
    material per colour, roughness 0.45) in the look's head bone frame: the web rig's bones carry no rotation and face -Y,
    so web (x, y, z) m is Unreal (100 x, -100 z, 100 y) cm. `BP_LundenPeer.DiveMask` is hung on `BPC_LundenLook.Figure`'s
    `head` bone (it follows the head's scale) and shown while diving (in the water and crouched, `setMask`).
  - *Unreal → web:* our own stroke (#3035) moves the pawn, so the rows show the same jump to the web and to other Unreal
    players; no launcher change.
  - *Test:* `tests/test_peer_swim_stroke.py` (PIE, `-WithRhi`): the crawl's clock at 1, at the clamp's 0.6 and at 110/90,
    with no stroke seen; one row with a stroke starts one (`KickAmt` over 0.9, the avatar's within 0.15), a second jump
    inside the pause does not restart it and the hands sweep out to the sides (over 80 cm apart, #3228); diving shows the mask on the head bone, a stroke under the water too, and it
    goes at the surface; our own Space stroke jumps the pawn's speed through the water over the web's threshold, plain
    swimming does not. `tests/peer-swim-web.cjs` (`SHOTS=swim,stroke,dive`) takes the web's pictures. Results:
    [#3036 verification](../verification/3036/README.md).
- **Not ported:** swimming anywhere but the local reach (Unreal has no other swimmable water).

### New Year on the TVs, flutes and fireworks (#2359, #2709)

The web's New Year (`src/newyear.js`, `src/fireworks.js`, #1199/#1200/#1222) runs from the game's civil date and hour, so
Unreal reads the same from the ordinary Sky clock, which carries #2349's shared world time (`build_world_clock.py`).

- **Contract:** `newyear-contract.mjs` runs the web's own `newYearPhase` and `glassesOut` (from the file's text) and writes
  `newyear-contract.json`. It holds the phase times, `drawNewYear`'s texts, places, sizes, colours and Ambilight HSL, and the
  flutes' places and lathe profiles with the poured champagne. It also has the fireworks' parameters, the civil times the
  test visits and a half-second timeline across midnight. `--check` fails when the transcribed web bodies change;
  `tests/newyear-contract.test.mjs` checks it.
- **Game:** `build_new_year.py` (after `build_lounge_tv.py`, on `Level_l1007_interaction`) builds `BP_LundenNewYear`, which
  follows `NewYear.update` every frame:
  - The countdown (the last 10 s of 31 December) and the greeting (the first minute of 1 January) switch on every home TV
    that is off through its own `Toggle`. Power and programme are kept first.
  - Every open set shows the overlay: `M_LundenNewYearScreen`'s gradient, plus two unlit `TextRender`s with
    "Nyårsafton 2026" and the number, or "Gott nytt år!" and the year. The set's Ambilight takes the overlay's colour.
  - Afterwards the sets it switched on go off with their programme back, and the others show their programme again.
  - Entering the greeting starts the fireworks, also after a late start, a jump or a pause over midnight, as on the web.
  - From the countdown until 04:00 the four flutes stand full on the coffee table.
- **Fireworks:** 22 shell meshes, each a rocket and 26 sparks as camera-facing quads. `M_LundenFireworkSpark` (additive)
  moves them from the launch the Blueprint writes into the shell's custom primitive data: the rise, burst, spread, fall,
  fade and crackle of `fireworks.js`. A launch every 0.25–0.55 s (finale 0.1 s) goes into a free shell. Each burst moves
  one unshadowed point light there with the web's flash and decay (#2952: a real light where the web lifts its
  hemisphere light).
- **Test:** `tests/test_new_year.py` (PIE `-WithRhi`) needs `-LundenPlayersBridge=` with a private directory and its
  `new-year-2709-fixture` marker. It writes world-time anchors as `test_season_world_clock.py` does and visits the times in
  the contract, comparing phase, number, year and flutes with the web. It also checks the sets switched on and back, the
  programme material back, one show per midnight passage (including a jump back and a pause over midnight), a restart in
  the greeting and on 2 January, and the ordinary `Toggle` afterwards. `tests/newyear-web.cjs` takes the web's pictures.
  Results: [#2709 verification](../verification/2709/README.md).
- **Flutes as glasses (#3048, `new_year_flutes.py`).** As the picnic's glasses, `BP_LundenNewYear` keeps the four flutes
  itself (glass, champagne and a pick box that blocks only the view's trace). With empty hands, E (pad X) on a flute takes
  it (`sfx.click`, the TV remote's baked click). It is drawn at `things.js` `HELD.glass` in the camera's frame and turns
  with the view. E on a flat place in the hand's reach (normal z ≥ 0.7, *guess* as the picnic's) puts it down there,
  turned as one looks. While E takes or puts a flute, the `lunden:use-claim` marker's collision is on, so
  `BPC_LundenHand.TryUse` ends the press (`picnic_hand.py`); E on a door still opens it with a flute in the hand. The left
  button (pad RT) drinks: `DRINKS.sip` of the glass, at most one per 0.6 s (the glass's cooldown), nothing from an empty
  flute. The glass goes to the mouth and tips (`Glass.tick`), `sfx.gulp` plays (the drinks' baked wave) and the stats
  count a `champagne` sip. The champagne shows the contract's level after each sip (six lathes, full first). The right
  button (pad LT) toasts once the last raise is over (`Glass.useAlt`, `main.js` `toastHandler`): a random line from
  `TOAST.newYear` while the flutes are out, else `TOAST.lines`, the baked `sfx.clink` at the glass (the web's 0.95–1.05
  detune as pitch) and the glass out and up with its clink-jerk for `TOAST.raise` s. Our line is the web's own speech
  bubble; Unreal shows it on the badge line (`say_hud.py`), as the bicycle's lines. The prompt row is a
  `WBP_LundenDrinksHint` of its own ("Tryck E för att ta champagneglaset", "… ställa ner …", "Klicka för att dricka ·
  högerklick: skåla", the pad's buttons when the pad was used last). Taking another thing into the hand sends the flute
  home, full again (the web pockets it; Unreal's pockets hold only carry items, and the web's flute sent home is a fresh
  full flute). Flutes at home show only while the glasses are out and are full again when they come out; one put down
  stays where it is. The flutes are not saved, as on the web.
- **Fireworks' sounds (#3048, `fireworks_audio.py`).** Each launch plays `sfx.firework(…, 'launch')` and each burst
  `'bang'` or, for a crackling shell, `'crackle'` (the web's 14 random cracks as one seeded draw). `QueueSound` runs
  `fireworks.js` `soundPos`: the sound stands at most `FIREWORKS.soundDistance` m from the camera in the shell's
  direction, with gain 25 / (25 + 0.6 d) (at most 1), × 0.45 indoors (`BPC_LundenStepSurface.FeetInfo`), after d / 340 s
  (at most 0.5). `PlaySounds` plays the due ones from 16 slots. `FIREWORKS.volume` is baked into the waves. The waves are
  in the Effects class, so the settings' Ljudeffekter and Huvudvolym control them as the web's mute does. They carry the
  storage attenuation (`out()`'s inverse panner within 1.2 m).
- **Mains (#3048).** The sets switch on for New Year only while `MPC_LundenWeather` `PowerAvailable` is over 0.5 (the
  web's `allowed`: `power.on`). The check is retried while the phase lasts, so mains back on during the countdown still
  switch them on (#1239). The web's other half, `world.furnitureOn` (F hides the furniture and the flutes), has no
  counterpart: Unreal has no F toggle.
- **Test (#3048):** `tests/test_new_year_glasses.py` (PIE `-WithRhi -WithSound`, the same bridge marker as
  `test_new_year.py`, `FIXED_FPS=0` for the recordings). It checks the mains gate in the countdown, then E on a flute
  with the claim on, a sip (the level and the lift), a `TOAST.newYear` toast, six sips to empty and a refused seventh, and
  a put on the coffee table. Over midnight it checks every launch's and burst's queued sound against `soundPos` and that they
  play. With the ambience class at 0 it records the mixer: silence before midnight, the fireworks after it, silence again
  with Ljudeffekter at 0. After 04:00 the flutes at home are gone, the one put down stays, and its toast is `TOAST.lines`.
  It also records the camera poses for `newyear-web.cjs`-style web pictures. Results:
  [#3048 verification](../verification/3048/README.md).
- **Not ported:** the room's toast (other players hear it and toast back once, Olof answers from his car), a second real
  client joining late through the same clock (#2349) (both #3238); the arm and hand round the held flute and the flutes'
  dim look in the dark room (#3237); pouring champagne from a bottle, breaking a flute and washing a used one.

### Christmas Eve: Santa, his gifts and Kalle Anka (#2359, #2710)

The web's Christmas Eve guest (`src/santa.js`, `src/santaconfig.js`, `src/santagifts.js`, `src/santatv.js`) also runs from
the game's civil date and hour, so Unreal reads them from the ordinary Sky clock (#2349's shared world time), as New Year does.

- **Export:** `export-santa.js` writes the zone `santa` (the web's own Santa posed on the real sofa, sitting and asleep, and
  the gift wrapped and as each opened toy) and `measurements.interaction.santa` (nodes, pick boxes, head, the hand's pose
  for a gift, the living-room TV's media id).
- **Contract:** `santa-contract.mjs` runs the web's own `santaState`, `santaTvPosition` and `santaTvDrift` and writes
  `santa-contract.json`: the schedule (sitting 15–16, asleep 16–21 on 24 December), the greeting's words and length, the
  laugh's synthesis, the gift pool and words, the programme's words and title, the civil times the test visits and a
  quarter-hour timeline. `--check` fails when the transcribed web bodies change; `tests/santa-contract.test.mjs` checks it.
- **Game:** `build_santa.py` (after `import_world.py --zones santa` and `build_lounge_tv.py`, on `Level_l1007_interaction`)
  builds `BP_LundenSanta` in `Generated/ChristmasEve` (not `Generated/Santa`: on Windows that is the zone's own folder,
  which `import_world.py` clears). Every frame it follows `santaState`:
  - Away, sitting or asleep, with the web's two poses; "Zzzzz" rises over the sleeper. It ticks after the Sky (as New
    Year does), so it reads the same civil hour the Sky shows.
  - His seat is taken while he sits, and the whole sofa while he sleeps (the web's `Santa.reserves`, #3057). His seat is
    the `BPC_LundenRest` spot whose aim point lies in his sitting pick box, and the sofa is that spot's `SpotItem`. The
    taken spots' aim points are moved out of `PickSpot`'s reach while he is there. Only the sofa's spots are touched: before #3057
    `SeatTick` also lifted spots that other areas park far below (the car's seats at −10 km) 1 km higher every frame (the car parked them again). The controller's E also reaches the rest,
    so without this E on him also sat you down behind him.
  - While the player rests on his seat (when he would sit) or anywhere on the sofa (when he would sleep), he stays away
    and the TV is not his (`Santa.update`'s `rest.target === sofa` rule, `PlayerBlocks`, #3057). He comes when the
    player gets up.
  - E (pad X) on him with empty hands: "HO HO HO" or "God jul" over his head, his laugh (`SW_LundenSantaLaugh`, the web's
    synthesis rendered to a wave) at the end, then a wrapped parcel in the hand. With busy hands he says the web's busy line.
  - The gift has its own life, apart from the tree's decorative parcels: E opens it into a toy drawn once from the pool
    ("Du fick …!"), the left button puts it down, E takes it up again, and it stays where it was put after the visit.
  - The gifts are kept in the profile's `KitchenValues` as `l1007.santa.gift.<slot>.<field>` (used, opened, placed,
    kind, held, x, y, z, yaw), written at every give, open, put and take (`SaveGifts`, the web's
    `christmasGifts.saveState`, #3057). After a restart `RestoreGifts` puts each one back where it lay, opened or not,
    and the one held back in the hand (`loadState`). Återställ hemmet clears them with the rest of `KitchenValues`.
  - While he is there the living-room TV is on and locked to Kalle Anka through the TV's own film path (the launcher's
    CinemaBridge gives the clip's picture), with the web's words when it cannot be shown. Afterwards the TV gets its power
    and programme back.
- **Test:** `tests/test_santa.py` (PIE `-WithRhi`, the silent mixer) needs `-LundenPlayersBridge=` with a private directory
  and its `santa-2710-fixture` marker. It visits the contract's civil times through world-time anchors, compares the state
  with the web's, greets him, opens, puts down and takes up the gift, checks the TV lock and its release, and restarts the
  game asleep and on 25 December. `tests/santa-web.cjs` takes the web's pictures.
  Results: [#2710 verification](../verification/2710/README.md).
- **Test (#3057):** `tests/test_santa_life.py` (PIE `-WithRhi -WithSound`, real time, the same bridge marker) sits the
  player on his seat at 15:30 (he stays away, the TV is not his), stands up (he sits, his seat alone is taken), sits
  beside him (he stays), visits 18:00 with the player on the sofa (away), stands up (he sleeps and every sofa spot is
  taken, and E on a free-looking seat does not sit down). With the ambience class at 0 it records the mixer quiet and over
  a greeting, so the laugh is heard, not only counted. It opens the gift and puts it on the floor, keeps a second one
  wrapped in the hand, restarts the game asleep and finds both back. Results:
  [#3057 verification](../verification/3057/README.md).
- **The clip's moving picture and sound: the still stays (#3057).** The web plays Disney's "Toy Tinkers" from YouTube in
  the IFrame player. As for the films (#3020), the stock Shipping runtime has no web view. The alternatives the
  conductor named, Unreal media or baked frames, need the clip's own picture and sound in the game, and the project has
  no licence for that: fetching the stream from YouTube is against its terms (#3020's licence row), and baking frames
  or a media file of the short into a version tree would redistribute a copyrighted Disney film. The TV keeps the clip's
  still and title through the launcher's CinemaBridge, as the films do. **Revisit** together with #3020's custom Shipping
  target: a web view can then play the same embed.
- **Not ported:** Santa's breathing, head turns, waving, sipping and blush, and his speech bubble (the export bakes each
  pose into fixed world-frame meshes; they need the figure's parts and region weights exported, #3239),
  the hand's five places for a gift (the gift is held by `BP_LundenSanta`, not `BPC_LundenHand`), E through the hand's
  shared use instead of his own key read, and a late-join test with a real second client.

### The courtyard slide ride (#2358, #2708)

The web's height movements: the courtyard slide ride (`src/slidemovement.js`, #1414), the jetpack (`src/jetpack.js`, #359),
the spider suit's wall climbing, web swinging and flinging (`src/spidersuit.js`, `player.climb` / `swing` / `fling` in
`src/player.js`, #597/#600/#636) and sliding down steep ground (`farwalk.js` `slideAt`, #1281). #2708 ports the slide ride;
the jetpack is #3041 ([The jetpack](#the-jetpack-3041)) and the suit #3042 (below).

- **Contract:** `slide-contract.mjs` runs the web's own `slideLayout` and `slideSample` on `COURTYARD.slide` and writes
  `slide-contract.json`: the path's nodes in web metres and Unreal cm, the two pick boxes (`slide-ladder`, `slide-top`), the
  entry rule, the start view (east, `ride.pitch`), exitSpot's candidates, main.js's words and two sampled rides (from the
  ladder and from the deck). `--check` fails when `src/slidemovement.js`, `COURTYARD.slide`, the picks or main.js's slide
  lines change. `tests/slide-contract.test.mjs` checks it.
- **Game:** `slide_ride.py` (called by `build_site.py`, in the site level) builds `BP_LundenSlideRide`. Looking at a pick
  box within `HOLD.reach` shows "Klättra upp och åk rutschkanan · E". E (pad X) starts the ride when the ordinary rules
  allow (empty hands, not resting, on the ground) and the player is on the deck or west of it within `entryReach` of the
  ladder's foot; otherwise the web's blocked line shows. The feet and eye then follow `slideSample` (smoothstep per leg)
  with collision and walking off: up the ladder, the seated eye on the deck, down the chute and the run-out, then off at
  the first exit candidate with level ground and room for the capsule, walking again with the standing eye. The view
  stays free. E, Space or C (pad X, A, B) cancel back to where the ride began; the E that started it counts only once it
  is let go, as the web ignores key repeats.
- **Test:** `tests/test_slide_ride.py` (PIE, `-WithRhi`, stock `L_Lunden`) walks up to the ladder with W, aims and presses
  E. It compares the eye and the camera with the web's ride at the same ride time (within 4 cm), the phases in order, the
  start view, the exit spot, walking and the standing eye again, a Space cancel and the blocked line. The pictures pause
  the game at the web's 1.8 s and 2.2 s; `tests/slide-web.cjs` takes the web's. Results:
  [#2708 verification](../verification/2708/README.md).
- **Not ported (#2708):** the 2D free-path checks from the feet to the ladder and from the run-out to the exit (the capsule
  check at the exit stands in for the last), `life.interrupt`, and a visible body on the slide for other players.
### The Spider-Man suit (#2358, #3042)

The web's Spider-Man suit (`src/spidersuit.js`, #597 / #600 / #636) lies folded in the second drawer of the MALM in
Sovrum 2; with it on, `src/player.js` climbs façades (`climb`, `grab`, `climbStep`), swings on webs (`attach`,
`swingStep`, `arrive`) and flings on after letting go (`release`, `fling`). In Unreal:

- **Contract:** `spider-contract.mjs` (`--check`) hashes those bodies, `SPIDER`, the walk-in grab lines of
  `Player.update` and fall.js's suit lines, and writes `spider-contract.json`: the climb, web and swing values in cm, the
  jump, the drawer and the words.
- **Game:** `build_spider_suit.py` builds `BP_LundenSpiderSuit` (`/Game/Lunden/Generated/SpiderSuit`) and puts it into
  `Level_l1007_interaction` (tag `spidersuit:597`): the folded suit (a red block with two blue folds) on the drawer's
  pivot, its E pick (it answers only while the drawer is open, as `SpiderSuit.reachable`), the strand and
  `SPIDER.web.max` splats (`M_LundenSpiderWeb`: unlit, see-through, the web's splat drawn from its UVs) and the
  controller. E on the suit puts it on: the suit leaves the drawer and Space jumps `SPIDER.jump` (7 m/s). Outdoors
  (`BPC_LundenStepSurface` `FeetInfo`) walking (W) or being flung into a façade holds on when the wall is there at chest
  height and still 2.2 m over the feet (*guess*: the web asks its roofs whether a building is taller than `minWall`; a
  second probe above fences and hedges stands in). On the wall W / S climb at `climb`, A / D move at `side` along it
  (hugging it round bends), Space lets go with a small push, over the edge the player stands on a roof within `reach`, and
  at its foot walks again. A left click with empty hands outdoors shoots a strand to what the view hits within
  `web.range`; a splat sticks there for `web.life` s and the strand pulls the player (`pull`, gravity's `gravity` share,
  the `speed` cap, `reel`); into another façade the player holds on, at its anchor on its façade too, else lets go with a
  quarter of the speed; Space, `max` s or no closer for `stall` s let go and the speed carries on, slowing at `fling` per
  second until the landing. While it is on no fall hurts: `BP_LundenPlayer.FallFromZ` is held within `FALL.hurt` (a soft
  landing, fall.js).
- **Climbing in Unreal:** the web moves a point and pushes it out of the building's outline, so window frames, sills
  and recesses never stop it. `ClimbFrame` does the same without a capsule sweep: up and down a line trace along the
  body's axis stops only at a slab or balcony overhead or at the ground (the feet then stand on it), sideways a trace
  from the body's middle stops only at a wall or pier across the way, and `Grip` looks for the façade at the body's
  middle and `GRIP_CM` (60 cm, *guess*) above and below it, hugging the nearest at the radius + 1 cm. As on the web,
  letting go of W at the wall's foot stands again (`climbStep`: `p.y <= ground && up <= 0`).
- **Status (#3042):** verified in PIE: E opens the drawer, the suit's pick answers only then, E on it puts it on
  (the folded suit gone, `JumpZVelocity` 700 cm/s); W into the façade holds on, W climbs at about `climb`, A moves
  along the wall past the windows, S climbs down to the foot and walks again; a strand up the façade sticks, pulls and
  holds on at its anchor; Space lets go from 4.4 m with no hurt; Space mid-swing flings on with the speed until the
  landing, and W walks again.
- **Test:** `tests/test_spider_suit.py` (PIE, `-WithRhi`): the drawer and the suit with E, the jump, a walk into our
  house's façade at the spawn, the climb rate, sideways, down to the foot, a strand up the façade (stick, pull, hold
  on), Space and a landing without a hurt, a second strand let go of mid-swing (the fling) and walking after it.
  Results: [docs/verification/3042/](../verification/3042/README.md).
- **Not ported (#3233):** the arms (hand.js `suit`: climbing hands, the web-shooter pose, red and blue hands), laying it
  down with E and F home, its keep.js state, the suit on other players (`sp`), the drawn top on the folded suit, webs
  indoors (a splat without a swing) and the loggia slab cap over the head while climbing. **Known deviation (#3234):**
  the strand shows as a thick grey rod and the splat barely shows, where the web draws a thin white line and a clear web.

### Other players on bicycles and e-scooters (#2357, #2704)

The web shares only the vehicle's heading on a rider's presence: `bk` while on a bicycle and `sc` while on an e-scooter
(`main.js` state, `Math.atan2(-Math.cos(riding.yaw), Math.sin(riding.yaw))`, the camera-yaw convention of `r`; the room
drops `sc` next to `bk`). `src/ghosts.js` puts a ghost bike or scooter under that figure (`setBike` / `bikeAt`) and poses
the rider (`poseBike` / `poseScooter`). The vehicles themselves stay local to each client: a ride reserves no seat, moves
no parked bike for the others and has no driver or passenger roles. Car passengers belong to the car (#3039), and the web
has no moving street traffic besides the player's own car (`src/car.js`, also #3039). The bell (#1302, a `snd` event) is
not ported yet.

- **Unreal → web:** `BPC_LundenNetwork.RideState` (`build_network.py`) finds the ride controller that ticks (only a ridden
  one does) among `bicycle:controller` and `scooter:controller`. It reads the heading off the controller's rotation
  (`yard_bicycle_ride.py` `TryRideStep` turns it with the ride), so the tracked component holds no reference to the
  generated Blueprints. `FormatFrame` writes it as a thirteenth row, `b,<yaw>` or `s,<yaw>`, and the launcher
  (`PlayerRoom.cs` `PresenceFrame`, `PeerRide`) sends `bk` or `sc` in radians. Getting on, off or turning by more than
  0.03 rad counts as a change, even when standing still.
- **Web → Unreal:** the launcher writes one `v` row per shown figure (`v`, id, kind 0 none / 1 bicycle / 2 e-scooter, the
  heading as an Unreal yaw). A game from before #2704 skips the row. `BPC_LundenNetworkPeers.ReadRide` calls
  `BP_LundenPeer.ShowRide` (`peer_ride.py`). It copies the mesh from a hidden template actor that `build_peer_rides.py`
  places in `Level_kvarteret_interaction` (tags `peer-ride:bike`, `peer-ride:scooter`), so the tracked Blueprint needs no
  generated asset. The bicycle is the web ghost's own model (`ghostprops.js` `ghostBike`, zone `ghost-bike`, written by
  `export-peer-rides.js`) and the scooter is the rental model (zone `scooter-model`, as `ghostScooter`).
  `RideStep` (every tick after `SwimStep`) turns the vehicle and the body to the heading, not the look. A cyclist sits
  (pose 1), lifted so its hips are at `bikeSeat`'s 0.86 m over `REST.avatarSeat`, scaled with the figure
  (`interaction.peerRides.bike.liftCm`). A scooter rider stands still on the deck (`SCOOTER.deck`). Their legs do not walk.
- **Test:** `tests/RideTests.cs` has a unit test of both conversions and a live test against `cloudflare/dev.mjs`. In
  the live test a web player (`tests/ride-web-client.mjs`, the web's own `bk`/`sc` and `Ghost.push` rules) and the
  launcher see each other get on a bike, turn, switch to a scooter and get off. Two riders take the same seat at once and
  a third player sees both. After a reconnect the rider is still riding, and when the web rider leaves its row goes too.
  Each player sends at most 6 states a second, with no identical state from the game within 2 s.
  `tests/test_peer_rides.py` (PIE, `-WithRhi`) sends the same states through `ApplyPeers`: old launcher, bike, turn,
  scooter, off, a disconnect while riding, and our own scooter ride on the wire (E on the scooter a remote rider stands
  on, a turn, E off). `tests/peer-rides-web.cjs` takes the web's pictures at the same place. Results:
  [#2704 verification](../verification/2704/README.md).
- **Not ported (#2704):** the web rider's pedalling, steering and hands on the grips, the lean into curves and the
  turning wheels and crank (`poseBike`, `bikeshader.js`). The same goes for the scooter rider's planted feet
  (`poseScooter`) and the bell. A plain sit or stand pose stands in.

### The flashlight's click and other players' lamps (#2356, #2713)

- **Click.** `build_flashlight.py` bakes the web's `sfx.click` (`src/audio.js`, the lift buttons' same click through
  `lift_audio.bake("Click")`) into `SW_LundenFlashlightClick` in the Effects class, so the Ljudeffekter and Huvudvolym
  sliders set its level. `BP_LundenFlashlight` plays it once (2D, the web's gain x master) whenever the hand's
  `FlashlightOn` or `FlashlightOwned` changes: E takes the lamp (it switches on), each left click or the pad's RT
  toggles it, putting it down switches it off. Pocketing changes neither and is silent, as on the web
  (`src/holdable.js` `detach` runs no hooks). The cooldown's ignored presses toggle nothing and click not.
- **Switched off (#3052).** A lamp held but off is its own category, `hi: 'flashlightoff'` (`src/heldcategory.js`; the web's ghost
  gets a dark lens). The room and the launcher pass it both ways (`PeerHeld.Categories`); the game does not send it yet,
  and `ShowHeld` hides the lamp for it until its own dark lens is built.
- **Presence.** The web shares only what is held: `hi: 'flashlight'` while the lamp is in the hand, nothing when
  pocketed, put back or while riding (`main.js` state, `src/heldcategory.js`). The game sends a fifteenth frame row (`HeldState`:
  `flashlight` or empty, after #2698's fishing row; #3002 adds a sixteenth, the billiard cue `cq`), the launcher sends `hi` (`PlayerRoom.cs` `PeerHeld`; the rod's
  `hi: 'rod'` wins while fishing), and the game gets one `i` row per figure.
- **The other player's lamp.** `BP_LundenPeer` (`peer_torch.py`) shows the web ghost's lamp (`src/ghostprops.js`:
  dark body, grey head, the pale lit lens, `M_LundenPeerTorch`) in the figure's right hand (the remote rod's hand
  point) pointing with the body's yaw and the look pitch, and a real spot light with the local lamp's beam
  (candelas, range, cone and tint from `measurements interaction.flashlight`). The web lights nothing from another
  player's lamp; Unreal shows the cone its lit lens implies (Unreal may be better, #2952). The remote beam casts
  shadows, so another player's lamp does not light neighbouring rooms through walls (the local lamp keeps the web's
  shadowless beam).
- **Tests.** `unreal/Launcher.Tests/FlashlightPresenceTests.cs` (the rows both ways, and live against
  `cloudflare/dev.mjs` with `tools/unreal-engine/tests/flashlight-web-client.mjs`, which uses the web's own
  `heldCategory` / `cleanHeldCategory`: hold, pocket, hold, put back, reconnect, leave);
  `tools/unreal-engine/tests/test_flashlight_shared.py` (`-WithRhi -WithSound`: one click per press recorded from the
  main submix, silence with the Ljudeffekter slider at 0, pocketing silent, the frame row, and the other player's lamp
  through the real receiver: old launcher, lamp, pocket, other category, pitch, reconnect);
  `tools/unreal-engine/tests/flashlight-web.cjs` (the web page seeing the same player). Results:
  [#2713 verification](../verification/2713/README.md).
- **Left for later.** The web's carry pose that lifts the forearm forward (`src/ghosts.js` `carryPose`): the Unreal
  figure's arm hangs and the lamp points ahead from the hand. Other held categories (`hi`) are carried on the wire
  both ways but shown only for the flashlight.

### Nerf blasters, darts and the Nerf target (#2356, #2714)

- **Contract.** `tools/unreal-engine/export-nerf.mjs` reads the web's own modules into `nerf-params.json`:
  `TOYS.nerf` (board, blasters, dart), `LEVELS` floors, `TARGET`, `TARGET_SCORE`, the target's ground
  (`src/surroundings.js` `groundY`), the muzzle and recoil literals of `src/toys.js` `Blaster`, the score board's
  words and the 0.6 s rise of `src/target.js`, SHA-256 of every web body the Python side transcribes (`stepNerf`,
  `nerfFloor`, `Darts.fire` / `update` / `impact`, `Blaster.onUse`, `Target.points` / `hit` / `reset` / `update` /
  `draw`, `sfx.nerf` / `pling` / `splat` / `click`) and the web's own answers: three `stepNerf` flights at 20 ms
  steps and `Target.points` for 28 hits. `--check` exits 1 when the file is stale; `build_nerf.py` refuses to build
  when a body hash differs from its `TRANSCRIBED` table (and `nerf_audio.py`'s for the sounds).
- **Blasters.** `export-nerf.js` builds the three `Blaster`s and the pegboard (`nerfBoard`) on their own seeded
  random, as loose things of the l1007 zone: `furn_nerf_blaster_0..2` are carry items (E takes, E on the board
  spot hangs back, pocketable as on the web).
- **Darts and target.** `build_nerf.py` puts into the kvarteret Interaction level the target (legs, strut, straw
  backing, the ring face as a masked texture drawn like `faceTexture`, the post and the score board's two
  TextRender lines) on the lawn at `TARGET`, eight darts (foam body and tip) and `BP_LundenNerf`.
  `nerf_hand.py` hooks it into `BPC_LundenHand`: a click or the pad's RT with a blaster in the hand calls
  `FireHeld` (a dart 0.3 m ahead of the blaster along the view, lifted 0.03, the 0.35 s cooldown, the shot sound,
  the recoil), E on the target calls `UseTarget` (score cleared, click). Each frame `Step` runs `stepNerf` in closed
  form (the range cut scales the step instead of bisecting; under 0.5 mm against the web), finds the face crossing
  or a Visibility hit, scores with `Points` (ring x distance bonus), shows "🎯 +N" on the basketball's badge
  widget, the pling (pitch 2 on a bullseye, 1.2 otherwise) and the splat, and bounces the dart off at 0.6 m/s. The
  target rises while a blaster is held and sinks otherwise (smoothstep, hidden at the bottom). The score is kept in
  the SaveGame slot `LundenNerfTarget` (the web's `lunden.target`).
- **Shared Nerf (#2715).** The game's frame carries the weapon: `HeldState` is "nerf" while a
  `furn_nerf_blaster_*` is in the hand, and the launcher sends it as the web's `h` (`PlayerRoom.cs` `PeerHeld.Nerf`;
  other players' `h: 'nerf'` comes back as their "i" row). `peer_torch.py` gives `BP_LundenPeer` the ghost's
  orange pistol blaster (`ghostprops.js` nerf, five boxes and tubes) in the right hand. A shot with an armed figure
  in the room sends ONE `shared a nerf o d s to` (Unreal cm and axes); `SharedRoom.cs` `NerfShot` rounds it as
  `combat.js` does (`o` to cm, `d` to thousandths) into `{ t: 'a', w: 'nerf', o, d, s, to? }`. `to` comes from
  `PredictTarget`: the dart's own `stepNerf` path in 20 ms segments, each sampled five times against the armed
  figures' bodies (`COMBAT.body`, `hitRadius`) and cut at the first wall. The room relays the shot to the other
  armed players (row `a`) and answers the shooter's `to` with `hit` (row `hit to l dead points head`, the award's
  points from `pvpHitPoints`) and the target with `hurt` (the existing life rows, #2293). The game draws another
  player's dart from the blasters' pool (it stops at a wall and goes after `COMBAT.shotLife`), shows "Träff!" /
  "Huvudträff!" on the badge with `sfx.playerHit`, and on a hurt fades the view red for `COMBAT.flash` with "aj".
  The lives and the return after away are the room's (the launcher's away token, `CLOSE.away`).
- **Paint splashes (#3061).** `nerf-params.json` `marks` carries `MARKS.kinds.splash` (size, life), `MARKS.fade`,
  `MARKS.max` and `Darts.impact`'s smaller splash on the target; the contract hashes `Marks.add` and `Marks.update`. A dart
  that meets a surface paints a splash in its blaster's colour (`TOYS.nerf.colors[i]`, as linear colour): a deferred decal
  (`M_LundenNerfSplash`, translucent, the web's `TEXTURES.splash` disc and nine drops drawn once with a fixed seed into
  `T_LundenNerfSplash`) the splash size × 0.75–1.25 across, turned at random about the normal and 3 cm deep each way. It
  fades out over the last `MARKS.fade` s of its life through the decal's own fade (`DecalLifetimeOpacity`). At most
  `MARKS.max` splashes are kept, and the oldest goes. A hit on the face or a target part spawns the decal attached to the
  target, and the target's splashes go as it sinks (`Marks.dropUnder`). As `marks.js` `moving`, a surface whose actor root
  is movable (doors, loose things) takes no splash. Where the two differ: Unreal has no `Marks.fits` edge check (a decal
  projects onto what lies under it, so a splash at an edge wraps instead of halving), and a decal does not show on glass.
  The trace also meets invisible collision proxies (`Exterior collision mesh_*`, `col_*`), and the decal then lands on the
  visible surface they stand for.
- **Target move and day score (#3062).** `nerf-params.json` `target.spotGround` carries `groundY` at each of
  `TARGET.moveSpots`, `targetMove` the web's own answers (`chooseTargetSpot`'s choices from four old spots, turned to a
  shooter; `advanceTarget` at the threshold; `creditTarget` over a capped day and the next), and `bodies` hashes
  `chooseTargetSpot`, `advanceTarget`, `facesShooter`, `creditTarget`, `targetScoreOf`, `localDay`, `Target.move` and
  `Target.place`. `HitTarget` calls `CreditTarget` (`TARGET_SCORE.perPoint` per board point, at most `perDay` per local
  calendar day `LocalDay` "YYYY-MM-DD"; `TargetScore`, `TargetDay`, `TargetDayPts` saved in `SG_LundenNerfTarget`),
  `CountStat("target", pts)` (the statistics counter, `stats.target`) and `AdvanceTarget`. After `TARGET.moveEvery`
  board points `ChooseSpot` picks uniformly among the park spots `moveDist` ± `moveSlack` m from where the target stands
  (none: home), facing the shooter (`atan2(x - from.x, z - from.z)`); `Pending` sinks it at the old spot (no scoring while
  it travels), and once all the way down `Frame` drops its splashes and `PlaceTarget` moves the root (every part rides on
  it, turned by `HomeRot - Rot`) and the face's centre and normal; it rises there while a blaster is held. As on the web
  the spot is not saved. Unreal has no game score total yet (G13 Later), so `TargetScore` is kept for it but not shown.
  The park spots lie about 3 m under the courtyard. A dart's floor (`NerfFloor`, the web's `nerfFloor` since #3241) is
  Övre plan above its split, else the lower of Entréplan's floor and the ground under the muzzle (the first Visibility
  surface straight below, past the darts, the pawn and the blasters; the web uses `groundY`), so darts fly and score
  there. `Fire`, `FireRemote` and `PredictTarget` all use it.
- **Not ported yet.** Darts breaking glasses and cups (`breaking.js`, #3240), the cat's reaction, the shared room's
  target move (`cloudflare/target.js`, the `tg` messages, #3242: in a shared game each Unreal player's target moves on its own),
  the other players' hit flinch, the points into a stats total and the hearts HUD; see the #2714 and #2715 child issues.
- **Tests.** `tools/unreal-engine/tests/test_nerf.py` (`-WithRhi`): the flight and points fixtures, then E on
  blaster 0, a scoring shot from 4 m, a second click inside the cooldown, a splat on the ground, E on the target,
  and E to hang it back. Results: [#2714 verification](../verification/2714/README.md). #3061 adds a shot at a wall of
  Sovrum 2 (a splash in blaster 0's colour and size, where the dart met the wall), the face's smaller splash, a splash on
  the score board riding with the target when the dart meets it, and none left once the target has sunk. Results:
  [#3061 verification](../verification/3061/README.md). #3062 checks `ChooseSpot`, `AdvanceTarget`, `CreditTarget` and
  `LocalDay` against the web's answers, then a hit one point short of the move: the day score and the `target` counter
  rise, the target sinks, rises at a spot 50 ± 5 m away facing the shooter without its splashes, and scores there.
  Results: [#3062 verification](../verification/3062/README.md).
  Shared: `unreal/Launcher.Tests/NerfSharedTests.cs` (a web player through the local `cloudflare/dev.mjs`: the
  weapon both ways, a hit with the award, a miss, the web's hit on us, away and back with the lives kept, unarmed),
  `tests/test_nerf_shared.py` (`-WithRhi`) and `tests/nerf-shared-web.cjs`. Results:
  [#2715 verification](../verification/2715/README.md).

#### G18 inventory (#2714)

| Family | Web files | Where | Unreal |
|---|---|---|---|
| Flashlight | `src/toys.js` `Flashlight` | EL/C cabinet in the hall | Ported (#2713) |
| Basketball | `src/basket.js`, `ballflight.js` | Tilly's room, the car park hoop | Ported (#2685) |
| Nerf blasters, darts, target | `src/toys.js`, `nerf.js`, `target.js`, `targetmove.js`, `targetscore.js` | Pegboard in Sovrum 2; target on the lawn | Ported (#2714), shared darts, hits and lives (#2715), splashes (#3061), move and daily score (#3062); the shared room's move left |
| Paint splashes and breaking | `src/marks.js`, `breaking.js`, `hitmarker.js` | Every dart (the web's balls and arrows make none) | Darts' splashes ported (#3061); breaking #3240 |
| Magic wands and sparkles | `src/toys.js` `Wand` | Wall rack in Sovrum 3 | Not ported |
| Lightsaber | `src/saber.js` | On the Nerf pegboard | Not ported |
| Bow and arrows | `src/bow.js`, `bowflight.js` | Cushion box by Hus C's NW stair | Not ported |
| Harpoon gun | `src/harpoon.js`, `harpoonflight.js` | Höje å south shore | Not ported |
| AK rifle | `src/rifle.js` | NORDLI chest in Sovrum 1 | Not ported (fight weapon) |
| Binoculars | `src/binoculars.js` | The yellow letterbox (`mailbox.js`) | Not ported |
| Spray cans and graffiti | `src/spraycan.js`, `graffiti*` | Grey electrical cabinet on the street | Shared paint shown and stored (#2992); the cans not ported (#3078) |
| Paper balls | `src/paperball.js` | Thrown drawings | Not ported |
| Combat, shark | `src/combat*`, `shark*` | Shared fights, the river | Nerf fights (#2715); other weapons and the shark later |

### Bestiary: species, variant cards and sight (#2347, #2666)

`export-bestiary.js` writes `interaction.bestiary` (version 3 since #2668): src/config.js `BESTIARY` (`observeEvery`, `seenDistance`,
`occlusionChecks`, and for the album `maxPhotos`, `photoGlobalEvery`, `photoQueue`, `photoEveryMs` as `album`), the frame limit and the aim heights of src/bestiaryworld.js `BestiaryObserver.candidates()`
(`aimCm`), Kanel's photo `entry` (#2347) and `cards`: every web registry card of a family with ported animals (cats,
ducks, squirrels, fish, ponies; the modules that register them are imported by the export). `build_bestiary.py`
derives its watch list from the placed animals' own sections and tags: `courtyard-cat:Kanel`, `outdoor-cat:<name>` and
`indoor-cat-model:<zone>` (src/bestiary.js `catEntryId`, adult form), `river-duck:<id>` (`duck:female`/`duck:male`),
`squirrel:<name>`, `paddock-pony:<name>` and `river-fish-species:<node>` (`fish:<name>`). It refuses a placed animal
without a web card; the book shows only the cards the watch list can reach (38 today; kittens, the shark, gulls,
butterflies and figures wait for their ports).

`BPC_LundenBestiary` keeps the profile's `SG_LundenBestiary` open as `Book` (`SeenIds`; a #2347 save with only
Kanel's `SeenEntry` is carried into `SeenIds`, and its one `PhotoBytes` photo into the album, #2668). `Resolve` (every 2 s, as streaming adds actors) collects
the placed actors of the cards not yet seen. `Observe` (every `observeSeconds`) runs the album's photo step (`ObservePhotos`, below) and then
`ObserveAll`: a cursor over the candidates, skipping seen cards, at most `occlusionChecks` sight traces a tick, as the
web. `Visible(Target, Aim)` is the sight rule: not hidden, within `seenDistance`, inside the frame limit, and a complex
Visibility trace from the camera (ignoring the player and the animal) that meets no opaque drawn mesh: as src/marks.js
`sightBlocked`, a hit on a part that draws nothing (the ponies' query-only pick box), on a translucent material or on
Höje å's surface (`RiverMaterials`; the web looks at its fish under it, *guess*) is passed and traced again, at most four
times. `Traced` tells a blocked view from one that never got to the trace. A new card is saved at once (`LundenBestiary-<profile>`), so every profile keeps
its own collection. `WBP_LundenBestiary` shows "Sedda djur: N av M" and a card per variant in a
scroll box: number, family and rarity, then name, **Sedd** and src/catbinder.js's information list with the first two
facts, or **???** and **Oupptäckt**. A source widget cannot be moved or removed, so a book built for a different set
of cards (or without #2668's card page) is deleted and made anew at the same path (the menu's class reference survives). Test: `tests/test_bestiary_species.py` (D3D12 PIE: a hidden and a walled
mallard are not recorded, then it is; a pony, a squirrel and a fish; the book's cards; a second profile's empty book).

**Hittad (#2667).** src/bestiarystore.js `record(id, action)`: an ordinary play action makes the card seen *and* found
and counts the action (`row.found`, `row.actions[action]`). `SG_LundenBestiary` keeps `FoundIds` and the counted actions
as `ActionKeys` (`<card id>|<action>`) with `ActionCounts`; `Record(Id, Action, Times)` adds them and saves at once.
`ObserveActs` (first in every `Observe` tick, also while Kanel's photo encodes) reads the real interactions' own
counters instead of the animals calling the book, so the versioned pony and cat Blueprints are unchanged:
`BP_LundenPaddockPony.Pets` (only a fresh pat by the local player's E counts, as src/paddock.js discovers on `fresh`
and `!from`) with its `DiscoveryId`, and `BP_LundenIndoorCat.Pets` with the shown figure's `cat-breed:`/`cat-coat:` tags
(src/bestiary.js `catEntryId`, adult). Each new pat since the last tick is one `record(id, 'pet')`; a world starts its
counters at nought, so a restart or a profile change (which reloads the world) counts nothing twice, and a pat while the
indoor cat is already gone only moves its counter. The card's state line is **Sedd**, or **Hittad** followed by the
counted actions with src/catbinder.js `actionNames` (`Hittad · Klappningar: 2`), and the count line adds
`Hittade: N av M`. Besides petting, feeding the mallards (#2939) and scaring a squirrel (#2947, `Record` from
`squirrel_scare.py`) count, and so does hugging the carried indoor cat (#2975: `BP_LundenIndoorCat.Hugs`, raised by
`cat_care.py` `Hug`, is one `record(id, 'hug')` per new hug, `Hittad · Klappningar: 1 · Kramar: 1`). `CountPets` keeps one
counter per doer and action (`DoerKeys`: `<actor path>|<action>`), so the cat's pats and hugs are counted apart. Feeding a
squirrel (#2947) and feeding and catching a given fish (#2965) have no Unreal interaction yet, so their cards are found once
those land (each then raises a counter or calls `Record`). Small difference: Unreal's indoor cat
counts a second E while it purrs and the hand is full as a new pat (`Pets`), the web counts only a fresh pat.
Test: `tests/test_bestiary_found.py` (D3D12 PIE: Zoey and the indoor cat petted with the real E; the cat taken up and
hugged with a click; a renewed pat is not counted, a fresh one is (#3204: the renewing E comes before the shot, which a slow frame rate made outlast the 2.6 s pat); the book's lines; PIE restarted with the same collection; a second profile without it).

**Card page and photo album (#2668).** As src/catbinder.js, a card is a button that opens its page in the book: the
card's head, name, family · variant, information and first two facts; "Dina möten" with **Första mötet** (src/catbinder.js
`date()`, "8 dec. 2026", or "Inte ännu"), **Hittad** (the sum of the counted actions, the web's `foundCount`) and each
counted action; and **Mötesfoton**, the card's photos newest first, or "Inga mötesfoton ännu.". A photo opens large
(560 × 420, *Unreal layout*) with "<name> · Mötesfoto k av n · <date>" and steps to the album's other photos
(← Förra fotot / Nästa foto →); ← Förra / Nästa → step between the cards as the web's detail page. Back (the buttons,
Escape or the pad's B) goes photo → card → all animals → closed, as `BinderPanel.back()`. Not ported: the web's "Sedd"
count on the page (Unreal does not count repeated sightings), the 3D model thumbnails and the adjacent next card.

The photos follow src/bestiarystore.js and src/bestiaryphotos.js: a card's first sighting (`MarkSeen`) and every
counted play action (`Record`) ask for a photo (`RequestPhoto`: not within `perEntrySeconds` (30 s) of the card's last
photo, once in the queue, at most `queue` (8) waiting); `ObservePhotos` takes one in all per `globalSeconds` (5 s), of
the first queued card whose placed animal is still in sight (`Locate`: the card's watch rows and `Visible`), with
#2347's camera and encoding (`TakePhoto`, the BMP of `bestiary_photo.py`, `EncodePhoto` over several frames). A card
out of sight leaves the queue, as the web's `continue`; Unreal looks at one queued card per observe tick. `StorePhoto`
writes each photo to its own SaveGame slot `LundenBestiaryPhoto-<profile>-<serial>` (an `SG_LundenBestiary` holding
`PhotoBytes` and the card id as `SeenEntry`), so the book stays small and is saved at once as before; the book lists
`PhotoIds`, `PhotoSlots`, `PhotoTimes` (taking order) and `PhotoSerial`. A card keeps its newest `maxPhotos` (3): the
fourth photo deletes the oldest one's slot. So "taking a photo again" is the web's: meet or pet the animal again after
30 s. `FirstIds`/`FirstTimes` hold each card's first meeting (sighting or action). Removing a player
(`BFL_LundenSave.RemoveBestiary`) deletes every photo slot of the book and then the book. Test:
`tests/test_bestiary_album.py` (D3D12 PIE: Zoey's first sighting and real pats fill three photos, a fourth drops the
oldest slot; the card page, the large photo, browsing and back; PIE restarted with the same album; profile B's own
empty album; removing profile A deletes its book and every photo slot); `tests/test_bestiary.py` (#2347, two editor
processes) reads Kanel's photo from the album.

### Backdrop houses (#2323)

**Zone `fond`** (listed last, so every earlier GLB and id stays byte-identical, verified against the export before it):
the houses and land round the quarter that `SITE_SKIP` leaves out of the ground zones, built by the web's own builders.
`only: BACKDROP` takes objects named (or under a parent named) `west-`, `north-`, `east-`, `south-`, `edge-`, `hepcat-`,
`tower-clock` or `nordic-wellness`: the west, north and east backdrops (`src/sitebackdrop.js`; the east one is the
campus with its façades, arched windows and roofs from `src/campusfacades.js`, nodes `east-schoolBrick|Glass|Roof`),
the south backdrop (`src/southbackdrop.js`), the edge's houses and land beyond the terrain (`src/edgebackdrop.js`, the
web's ground where Unreal showed a dark band at Höje å), HepCat, the clock tower's hands and Nordic Wellness's lettering
(`src/surroundings.js`). It leaves out their trees (instanced `-trunks`/`-crowns`, `tree-`, a leaf material), the web's
far LOD stand-ins (`… far`, `…-far`), the school yards, the football site and the east campus car parks (G02 *Later*).
Not split: each backdrop mesh is one node. The box (±3 km, y −100…300 m) is a guard round the edge land, not a cut.

| Zone | Nodes | Triangles | GLB |
|---|---|---|---|
| `fond` | 42 | 212,516 | 23.3 MB |

Every node's GLB centre equals the web's world-box centre in its id within 0.71 cm (export at `a1c78bf1` + #2323).
The composed world streams `/Game/Lunden/Generated/fond/Level_fond` (world-levels.json, commit `cb0ca795`).
The seven roof draws use the eight-strip canvas and linear tints from `src/roofsurface.js`; the campus and south roofs
also multiply their exported vertex colours. The east and north façades, campus, Karp and HepCat use the web's separate
masonry or shopfront canvases. The arched windows on the white building at the right of the [river
view](../verification/2321/unreal-river.jpg) belong to the nearer Villa in `omgivning`. Its material key is shared
with unrelated paving and brickwork. The mesh-specific rule restores `oldFacadeTexture()` on that building alone.
The exported roof and façade UVs set the pattern scale.

The six source PNGs in `tools/unreal-engine/backdrop-textures` store the original sRGB canvases with the same image
orientation as Three's glTF exporter. After editing a source canvas, regenerate them with
`tools/browsertest.sh node tools/unreal-engine/export-backdrop-textures.mjs` using the project's Playwright and
Three installations. The same command with `--check` compares all six images and the seven roof tints against
the web. Run `python3 tools/unreal-engine/tests/test_materials.py <full export>` to check the actual mesh mappings
and vertex-colour coverage. On Windows, `import_world.py --zones fond,omgivning` builds the texture and material
packages under `/Game/Lunden/Generated/BackdropMaterials` before assigning the mesh slots; `--check` checks their
graphs, sampling, sidedness, per-instance parameters and Nanite settings without writing to disk.

**Native verification (#2323).** `tests/check_fond.py` (commandlet) checks that every mesh node of `fond.glb` is an
actor of `Level_fond`, named by its id, whose visible bounds centre equals the web's world-box centre in the id within
5 cm (41 of 41, worst 0.8 cm). The START, courtyard, Höje å and patio pairs show the backdrop houses with the web's
brick, roofs and arched windows where Unreal had grass, trees or a dark band; the edge land closes the horizon at
Höje å. In the courtyard A/B the backdrop costs no measurable GPU time (11.3 ms with and without it); the frame was held
by a render thread that other processes on the shared PC slowed to 13–19 ms in both conditions, so #2246's 60 FPS
budget still needs a measurement on an idle PC. Results: [docs/verification/2323/](../verification/2323/README.md).

### Generated assets: rebuilt, not versioned (decided)

The three zones import to **249 MB** (248,848,382 bytes) (l1007: StaticMeshes 166 MB, Materials 35 MB, SceneImport asset 30 MB, level
6 MB). A re-import writes every package anew (new GUIDs), so each import that is committed stores the full size again
in Git LFS (GitHub Free: 10 GiB storage, 10 GiB download per month). **Recommendation: do not version generated
assets**; every Unreal checkout rebuilds them (export ≈ 2 min, import ≈ 2 min), and packaging (#2248) runs export +
import before cooking. `/Content/Lunden/Generated/` is Git-ignored. Hand-made content that
references generated assets (#2246 levels/Blueprints) would then reference them by path/tag, which the stable ids
make possible. **Decision (#2245, 2026-11-20; can be overturned in one sentence):** they are not versioned and
`/Content/Lunden/Generated/` stays Git-ignored. Alternatives if that changes: version them in LFS (budget ≈ 250 MB
per committed import), or shrink first (drop the `InterchangeSceneImportAsset`, decimate the heaviest furniture) and
re-measure.

### Screenshots

`tools/unreal-engine/python/screenshot_level.py <out dir> [zone]` renders fixed views of an imported level with a
SceneCapture2D and temporary sun/sky light (nothing is saved). It needs the GPU: run `UnrealEditor-Cmd.exe` directly
with `-run=pythonscript -AllowCommandletRendering` (commandlets otherwise load NullDrv and every render target is
"released"); `run-python.ps1` always passes `-nullrhi`. The first GPU run compiles the editor's SM6 shaders (about
20 minutes on the development PC, cached in the DDC afterwards; later runs take 20 s). The script waits for mesh and
shader compilation (`AutomationLibrary.finish_loading_before_screenshot`), hides the collision boxes (hidden in game
only, so an editor-world capture would draw them) and renders without Lumen and virtual shadow maps, which need many
frames to converge.

```text
"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" unreal\Lunden\Lunden.uproject -run=pythonscript "-script=C:/…/tools/unreal-engine/python/screenshot_level.py C:/…/unreal/Lunden/Saved/Screenshots" -AllowCommandletRendering -unattended -nosplash -nosound
```

Verification pictures (2026-11-20, untuned glTF materials and temporary light, so they show geometry and placement,
not the look): [cutaway of Entréplan](../verification/2245/unreal-cutaway-entreplan.jpg) (everything above 2.45 m
hidden) and [living room at eye height](../verification/2245/unreal-interior-vardagsrum.jpg). **Open observation:** the
`exterior-southwest` view renders the outer wall faces as a grey 0.5 m checker, although the same `M_LundenWallPaint`
walls are white in the cutaway and nothing else lies outside them (checked: no actor's bounds reach past x = 0); with
Lumen, virtual shadow maps and sky-light shadows off it is unchanged. Not investigated further here; the exterior look
belongs to #2246.

### Third-party notices

`unreal/Lunden/THIRD_PARTY_NOTICES.md` is generated by `node tools/unreal-engine/notices.mjs` from `music/CREDITS.md` (CC BY 4.0,
verbatim incl. the CC0 clubhouse tracks), `data/fonts/` (Kalam, SIL OFL 1.1, full text), `data/elevation.json`'s
Copernicus licence, Lantmäteriet (CC BY 4.0, via kart-api.se), OpenStreetMap (ODbL) for the mapped site and the
statement that all models are project-authored. `node tools/unreal-engine/notices.mjs --check` fails when it is out of date;
packaging (#2248) ships it next to the executable. Add a section to `notices.mjs` for every new third-party source.

### Remaining for #2245

The split of the merged exterior meshes exists since #2279 ([Buildings](#buildings-hus-l-hus-abc-and-the-garage-2279)); `gard` and
`omgivning` use it since #2280 ([Ground](#ground-terrain-streets-courtyard-and-höje-å-2280)).

### Standalone source ambient preparation (#2424, disabled)

`source_ambient.py` and `build_source_ambient.py` provide standalone source contracts and Generated-only material
preparation. `source-ambient-policy.json` defaults to **off**; their activation guard unconditionally refuses incomplete
canonical integration even if a coverage file marks every prerequisite complete. This support slice is not a delivered
visual correction. Full #2424 acceptance remains open, and no Windows result is claimed.

Canonical lighting, material, vegetation and curtain builders and `check-lighting.py` do not import or invoke this
support. The separate Basic correction (#2453) changes the normal importer without enabling source ambient.
Saved Lighting signatures and assets therefore need no
rebuild for this slice. No engine shader, saved asset, brick SourceMap or sampler candidate is included. Global pipeline
integration remains unpublished pending dynamic water, live fill/window/curtain integration and
full-scene drawn acceptance.

`sourceAmbientContract()` exports detached linear Ambient/Hemisphere colours, intensity endpoints, night/flash/garage
terms and fill direction. Optional `sourceAmbient` material descriptors retain actual source model/layer data before
GLB Standard flattening; every distinct raw variant is retained. These getters and metadata additions do not change web
lights or the exported GLB materials. Existing exports need no regeneration to use the disabled standalone support.

The pure source module reproduces DayCycle's live inputs and Three's indirect Lambert term:
`(Ambient + lerp(Ground,Sky,.5+.5*N·Up)) * BaseColor * (1-metalness) * sourceAO / pi`.
The Generated material function uses each original material's BaseColor, Metalness and final PixelNormalWS; its window
branch uses that surface's position and normal instead of an opaque GBuffer background. Constant clearcoat/sheen use
Three's attenuation. Missing AO/layer textures, a distinct clearcoat normal, nonzero transmission and unsupported models
are rejected. Source Basic bypasses injection only when its native master is actually unlit.

Standalone preparation copies the original master/MIC chain and adds to its existing emissive graph, preserving native
parameters, static switches and overrides. Dirty source packages and runtime MIDs are rejected. Original/plugin masters
and authored Tile instances are not modified. Owned assets are saved under the support's Generated prefix, and
`saved-copies.json` records their post-save package SHA and provenance. Reuse rejects dirty copies, missing receipts and
changed saved bytes; this does not prove arbitrary unmarked in-memory edits. Slot/controller assignment is separate.
The standalone BP parameter helper is not connected to the canonical sky; its source fill/window/curtain prerequisites
remain integration work rather than an enabled rendering route.

Every supported lit descriptor uses a validated, versioned ambient projection as its binding context. All variants must
support the adapter and agree on model, facing, own-environment identity, texture-presence requirements, AO eligibility
and constant attenuation. The four recorded tile/paving/screen/asphalt variants differ only in a bump-map name unused by
this function and share that context. Raw variants remain intact. Native normal preservation and coefficient equivalence
do not establish parity of omitted source bump normals.

The isolated [rug graph/override/save/reload trial](../verification/2424/rug-function-drawn/README.md) and
[day-only immediate MPC-upload diagnostic](../verification/2424/rug-day-upload/README.md) provide scoped native evidence.
The first day response failed; the later unchanged source math responds with immediate uploads. These private-prefix,
single-component Linux controls prove neither full-scene integration nor source-colour acceptance. Emitted HLSL is
byte-identical to the recorded `2c7d1efe` source. Full coverage and locked whole-image criteria remain unsatisfied.

Pure checks: `THREE_DIR=<pinned three package> node --test tools/unreal-engine/tests/test_source_ambient.mjs` compares real
DayCycle/WebGLLights inputs; `python3 tools/unreal-engine/tests/test_source_ambient.py` checks standalone parameter math,
primitive/source identity, variant equivalence/rejection, saved-copy lifecycle and unconditional activation refusal.
These original-only Unreal support changes require no public downstream transfer or new disabled-behaviour image.

### Linux Shipping and platform-bound updates (#2422)

Current stable Linux is **0.3.4 / content 24**, built from
`a04d9cdefd9ca370f8314a712ffed885f82189c4` and promoted on 2026-11-30.
The optional official Linux launcher is 0.3.3, with minimum 0.3.0 so existing
launchers keep ordinary game updates. Windows 0.2.5/content7 signed channels
are carried unchanged. See the [release and installed-update evidence](../verification/2534/README.md),
including actual private-Xvfb Shipping start, preserved user files, offline
updater restart and all four verified channels. Historical 0.3.0 examples below
describe the original Linux build workflow.

The native Linux route uses Epic's installed Linux **5.8.4** engine. It does not
require Linux support on the unavailable `solwation-w11` machine. The opt-in WSL
editor runner (#2467) remains a development tool: its CPU Vulkan, SM5, low graphics
and offscreen flags are **not** Shipping defaults or ordinary Linux-desktop proof.
`Config/Linux/LinuxEngine.ini` adds Vulkan SM6 while retaining the engine's SM5
fallback; Windows continues to use its DX12/SM6 settings.

From a **clean, completely synced** Linux checkout, with Node and the installed
Epic engine, first inspect the command without starting Unreal:

```sh
python3 tools/unreal-engine/release-linux.py \
  --engine-root /mnt/d/UnrealEngine/5.8.4 --version 0.3.0 --content 20 \
  --output /mnt/d/LundenBuilds/linux-0.3.0 --plan
```

The version/content/output above are examples, not an announced release. After
Root reserves the engine, omit `--plan` to run the actual Linux `BuildCookRun`
Shipping cook. It uses the normal import-freshness gate and shared editor slots;
there is no skip-gate switch or forced reimport. Output must be a new directory
outside the checkout/engine. `result.json` records the actual UAT exit and known
shader-failure diagnostics. `archive/Linux/build-info.json` appears only after
successful cooking, unchanged source/export, and a Shipping runtime byte match
against the installed engine. Failure leaves logs, not a completion marker. The
content-only cook uses the stock `Engine/Binaries/Linux/UnrealGame-Linux-Shipping`.
No signing or network publication occurs here.

Build the self-contained Linux launcher, embedding **only the public** P-256 key:

```sh
python3 tools/unreal-engine/publish-linux-launcher.py \
  --public-key /secure/public/manifest-public.pem --version 0.3.0 \
  --out /mnt/d/LundenBuilds/launcher-linux-0.3.0
```

This compiles a console Linux executable `Lunden` and writes
`launcher-build-linux.json` binding its hash, clean source commit and public-key
hash. This is a local build record, not a signature or evidence that Shipping
started. Linux uses the manifest's P-256 signature and per-file SHA256; Windows
continues its existing Authenticode/vendor checks. The Linux launcher is offered
as `Lunden-linux-x64` at the version-pinned distribution URL in its manifest.
Initial acquisition must be from the reviewed official release, just as the
Windows setup is; a checksum alone is not a trust anchor.

See [Linux manifest generation](../../tools/unreal-engine/manifests.md#linux-x86_64-2422)
for the draft/upload plan and protected signing steps. Linux uses distinct
`lunden-manifest-linux-x64.json` / `lunden-manifest-linux-x64-test.json` assets and
requires explicit `platform: "linux-x64"` inside the signed bytes. Missing platform
means the already published Windows v1 format only. New readers reject the other
platform before payload downloads, activation or offline launch. Windows assets
and Linux assets cannot be mixed by content-only manifest reuse. Release promotion
must carry every previously published platform/channel pair, so introducing Linux
cannot silently remove Windows (or a later Windows release remove Linux).

Linux installs under the platform-specific `Programs/Lunden-linux-x64` (or test)
subdirectory of .NET's local application-data directory. `Saved`/user data remains
outside versioned game trees. The updater retains the existing atomic complete-tree
activation, retries, SHA256 checks, pending-start rollback and previous version.
ELF x86_64 executables get signed-manifest-declared Unix execute bits; offline
verification checks hashes and those bits before launch. A release requiring a
newer Linux launcher stops before game activation and requests the official new
launcher; Windows' Authenticode self-update/helper path is never invoked on Linux.
Linux setup dialogs, desktop registration and automatic launcher self-replacement
are not supplied by this implementation.

**Actual build and startup (2026-11-28):** clean published source
`84e35c47e5b358cea4eedc4e37d77fbd0cd42948` produced app0.3.0/content20:
5807 cooked packages,6496 shader jobs, successful Shipping archive and UAT/outer0.
The content-only build required no separately installed native compiler SDK.
The editor-only installation first needed43 exact original Epic ZIP
`Engine/Intermediate/ScriptModules` records restored for UAT. During staging on
DrvFS, one readonly supplier `TessellationTable.bin` temporarily needed owner-write;
its original bytes and555 mode were restored after the same build completed.
See the [build and raw client evidence](../verification/2422/README.md).

The actual packaged client rendered the START pilot and Swedish welcome menu
under WSLg with explicitly selected CPU Vulkan/SM5, then closed with game/outer0.
A normal `GameUserSettings.ini` using `FullscreenMode=2` produced an actual640×360
window; the existing borderless mode1 instead used2560×1440 even with `-nohighdpi`.
The test profile also used `sg.ResolutionQuality=50`; this is an own-window size
proof, not a full-resolution measurement of every internal rendering stage.
Software Vulkan, SM5 and reduced graphics are diagnostic development settings;
they do not establish ordinary-GPU performance or VulkanSM6/Lumen/VSM parity.
A normal physical Linux GPU and the current Windows build remain untested here.
The required graphics/driver features must be present; WSL software Vulkan success
is not a statement of minimum game requirements.

Local source-bound protocol/fixture checks cover official-format signatures,
wrong platforms, bad payloads, execute bits, rollback/saves, archive validation
and Node-to-C# manifests. Linux CI passed; an unchanged Windows process fixture
failed after memory-resource errors, separately tracked in#2501, with no proven
Linux-caused regression. The existing Windows installer and signed manifests are
retained byte-exact fromv0.2.0 in the Linux release.
This is original-only Unreal work; no public web/downstream port applies.

**Published Linux beta0.3.0:** [official release](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.3.0).
Download `Lunden-linux-x64`, make it executable and run it (a new Linux release updates the link in README and in
the web splash in `index.html`, #2802; `tools/splashtest.cjs` checks that they match):

```sh
chmod +x Lunden-linux-x64
./Lunden-linux-x64
```

The launcher installs the signed Linux game; players need neither Unreal Engine
nor .NET installed. Linux stable/test manifests were signed in protected signing
runs46120371458/46120373175. Promotion run46121486570 verified the complete
Windows/Linux stable/test channel union and every declared downloadable object's
size/hash before marking the release latest. The original Windows0.2.0 installer,
launcher and signed manifests remain unchanged. Actual reduced-graphics WSLg
images and the official-key launcher dry-run are recorded in the verification
directory; no ordinary physical-GPU or current Windows runtime pass is claimed.

The actual public-production updater subsequently downloaded and activated all13
Linux file mappings (847641647 bytes), verified every hash/mode and preserved a
save sentinel when applying the same release again without network. Its private
harness explicitly called Confirm; game-start confirmation and a second real
release rollback were not simulated as successful. See the
[actual installation evidence](../verification/2422/production-install/proof.json).
