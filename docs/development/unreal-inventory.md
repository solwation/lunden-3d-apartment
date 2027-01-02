# Unreal inventory and porting plan (#2247)

Read [CLAUDE.md](../../CLAUDE.md) first for shared workflow rules. Paths in code spans are relative to the repository root.

Related: [Unreal Engine version](unreal.md) (project, LFS and parallel-work rules, owned by #2243), [architecture](architecture.md), [storage](storage.md).

This is the feature inventory of the web version, grouped for porting to the Windows Unreal version (#2242), and the release-1 porting plan. The [porting issues](#porting-issues-release-1) #2278–#2293 implement the release-1 groups. Only the original repository is concerned: nothing here is transferred to the public downstream. The web code (JavaScript/three.js) cannot be reused in Unreal. What carries over is data, measurements, IDs and models (shared export, #2245), plus rules and constants that can be exported as data.

The owner answered the six release questions on 2026-11-20. This plan incorporates those decisions, and the [release-1 boundary](#release-1-boundary) is recorded in parent #2242. Issue sizes stay preliminary until the #2246 pilot is finished. [Owner’s answers](https://github.com/solwation/lunden-3d-apartment/issues/2247#issuecomment-7052188642) · [Pilot](https://github.com/solwation/lunden-3d-apartment/issues/2246)

## How to read the table

- **Modules** are `src/` files (representative names; `*` is a family). The count is every file the group owns in `src/`, including CSS and test files; the full list per group is in [the module index](#module-index). `src/main.js` is a 4 732-line integration monolith and belongs to no feature group (G22).
- **Size** uses the module count: S up to 8, M 9-25, L 26-60, XL over 60. Lines of code are shown as a second indicator; neither is an effort estimate, the pilot (#2246) calibrates that.
- **Release**: every group has exactly one status. R1 means first Windows release, Later means after it, Not applicable means the web-only mechanism is replaced by the engine. "R1 (part)" means the group is in release 1 and its group note names the parts that are Later. Changes against the proposal in #2247 are marked **changed** or **new row**.
- Hidden functions and codes are deliberately not listed. The few modules that belong to them are counted only in the module index.

## Inventory

| ID | Group | Main modules | Data and assets | Depends on | Size (modules / LOC) | Release |
|---|---|---|---|---|---|---|
| G01 | Buildings (L1007, Hus L/A/B/C, stairwells, lift, garage) | `src/world.js` `src/core.js` `src/corehouse.js` `src/interior.js` `src/exterior.js` `src/garage.js` `src/southwindows.js` `src/stairs.js` `src/entrancedoor.js` `src/portik.js` `src/rooms.js` | `data/plan.json`, `L1007_mattsatt_planritning.pdf`, `docs/peab/` | none (root) | L (34 / 21666) | R1 |
| G02 | Terrain and surroundings (site, streets, courtyard, river valley) | `src/surroundings.js` `src/courtyard.js` `src/elevation*` `src/streetlife.js` `src/roads.js` `src/street.js` `src/parkinglot1442.js` `src/riverpark.js` `src/schoolyard.js` | `data/elevation.json`, `docs/references/` | G01 | M (25 / 6631) | R1 |
| G03 | Vegetation | `src/foliage.js` `src/plants.js` `src/treeform.js` `src/sitetrees.js` `src/treegrow.js` `src/treeworker.js` `src/grass*` `src/hedge*` `src/entranceplants.js` `src/plantpots.js` `src/riverflora.js` | none (Foundry's trees and procedural plants; positions come from site data) | G02 | M (27 / 3335) | R1 |
| G04 | Surface materials and shaders | `src/brickstyle.js` `src/bricksurface.js` `src/asphaltsurface.js` `src/pavingsurface.js` `src/roofsurface.js` `src/woodgrain.js` `src/railmetal.js` `src/paintsurface.js` | none (procedural shading; palette in `src/config.js`) | G01, G02 | M (13 / 1034) | R1 |
| G05 | Light, sky, day cycle, weather, season | `src/daycycle.js` `src/lights.js` `src/weather.js` `src/realweather.js` `src/seasons.js` `src/snow*` `src/wet*` `src/windsim.js` `src/lightmodes.js` | none (`SITE.geo` in `src/config.js`) | G01, G02 | L (41 / 6172) | R1 (part) |
| G06 | Player, movement and collision | `src/player.js` `src/fall.js` `src/falldamage.js` `src/rest.js` `src/stepsurface.js` | `data/plan.json` (collision segments from G01) | G01, G02 | S (5 / 1376) | R1 |
| G07 | Basic interactions (doors, windows, lights, taps) | `src/actions.js` `src/doors.js` `src/openables.js` `src/water.js` `src/liftpanel.js` `src/drains.js` | none | G01, G06 | S (6 / 963) | R1 |
| G08 | HUD, menus, input and settings | `src/hud*` `src/compass.js` `src/fps.js` `src/menusettings.js` `src/touch*` `src/interactionoutline.js` `src/inventoryhud.js` | `data/fonts/` (note font) | G06, G07 | M (16 / 1813) | R1 (part) |
| G09 | Audio | `src/audio.js` `src/footsteps.js` `src/ambientbed.js` `src/roomreverb.js` `src/soundocclusion.js` `src/spatialsound.js` | none: sound is synthesised with WebAudio (28 oscillator uses in `src/audio.js`) | G01, G05, G06 | S (6 / 1846) | R1 (part) |
| G10 | Storage and profiles | `src/keep.js` `src/resume.js` `src/stores.js` `src/playerprofiles.js` `src/idb.js` `src/layoutmigrations.js` `src/reset.js` | none (browser storage) | G06 (later also G12, G13) | S (7 / 1062) | R1 (part) |
| G11 | Furniture and furnishings | `src/furniture.js` `src/cabinets.js` `src/cushions.js` `src/rugs.js` `src/curtains.js` `src/blinds.js` `src/shelves.js` `src/pendants.js` `src/closet.js` `src/upholstery.js` | `models/`: none; `textures/*.jpg` (wall pictures; owner approved all pictures for original Windows export; preserve source credits); `docs/` product references | G01 | L (27 / 9942) | R1 (static furniture) |
| G12 | Holding, carrying, rearranging, drawings | `src/holdable.js` `src/things.js` `src/contents.js` `src/rearrange.js` `src/drawing.js` `src/customizer.js` `src/posters.js` `src/materialcatalog.js` | `textures/` (pictures) | G06, G07, G11 | M (14 / 3915) | Later |
| G13 | Life simulation, food, chores, quests and score | `src/life.js` `src/items.js` `src/cleaning.js` `src/dishes.js` `src/cooking.js` `src/coffee.js` `src/fridge.js` `src/laundry.js` `src/tasks.js` `src/stats.js` `src/mailbox.js` | `data/beer-shelf-default.json` | G12, G07, G10, G11 | XL (64 / 14990) | Later |
| G14 | Animals | `src/cat*` `src/duck*` `src/squirrel*` `src/bird*` `src/outdoorcat*` `src/paddock*` `src/pony*` `src/riverfish*` `src/bestiary*` | none (Foundry) | G02, G03, G06 | XL (72 / 12015) | Later |
| G15 | Avatars and mirror | `src/avatar*` (about 77 modules) `src/mirror.js` `src/playerportraits.js` `src/reactpose.js` `src/seatlegs.js` | `models/avatar-rigged.glb` | G06, G10 | XL (77 / 10837) | R1 |
| G16 | Multiplayer and shared world | `src/ghosts.js` `src/cloud.js` `src/chat.js` `src/presence.js` `src/remote.js` `src/doorsync.js` `src/lifesync.js` `src/thingsync.js` `src/picnic*` | Worker API in `cloudflare/` (`/players` WebSocket, `/scores`, `/presence`, `/boards`, `/drawings`, ...) | G06, G07, G10, G15; later shared features add G12/G13 | M (24 / 3876) | R1 (shared-world core) |
| G17 | Leisure and games | `src/billiard*` `src/boule*` `src/football*` `src/gym*` `src/playroom*` `src/cinema*` `src/clubhouse*` `src/blocks*` `src/screen*` `src/computer*` `src/music.js` `src/fishing.js` | `music/` (24 tracks as mp3 and ogg, licences in `music/CREDITS.md`), `models/pingping.glb` | G12, G07, G11, G16 | XL (92 / 11172) | Later |
| G18 | Combat, weapons and tools | `src/combat*` `src/rifle.js` `src/nerf.js` `src/bow*` `src/harpoon*` `src/target*` `src/balloon*` `src/shark*` | | G06, G12, G13, G16 | L (27 / 3993) | Later |
| G19 | Extended movement (swim, dive, bicycle, scooter, car) | `src/swim.js` `src/diveair.js` `src/bike*` `src/scooter*` `src/car*` `src/slidemovement.js` | `car-megane.glb`, `car-parked.glb` | G06, G02 | M (16 / 2132) | Later |
| G20 | Seasonal events | `src/christmas.js` `src/newyear.js` `src/santa*` `src/fireworks.js` `src/xmastree.js` | `models/santa.glb` | G05, G11 | M (12 / 1553) | Later |
| G21 | Crash reports and report intake | `src/crashlog.js` `src/report*` | Worker `/crash`, `cloudflare/crash.js` | Worker HTTP contract | S (5 / 600) | Later |
| G22 | Web startup and render infrastructure | `src/bootstrap.js` `src/startup*` `src/warmup.js` `src/lod.js` `src/viewlod.js` `src/merge.js` `src/quality*` `src/lowmemory.js` `src/main.js` (4 732 lines) | `data/changelog.json`, `data/todo.sample.json` | none | L (40 / 9569) | Not applicable |
| G23 | Test, debug and measurement tooling | `*.test.mjs` (21), `src/testmode.js` `src/hitchlog.js` `src/frameintervals.js` `src/roomprobe.js` `src/resourceprofile.js` | none | none | L (31 / 3142) | Not applicable |

The snapshot at [56f0bb65](https://github.com/solwation/lunden-3d-apartment/commit/56f0bb65c56f4086eae2bed6ef81e100e3ccb235) has 694 top-level entries in `src/`, including 16 deliberately unnamed modules and one vendor directory (its third-party implementation is excluded from the top-level LOC counts). Root data: `data/plan.json`, `data/elevation.json`, `data/beer-shelf-default.json`, `data/changelog.json`, `data/todo.sample.json`, `data/fonts/`; models: 12 GLB files in `models/`; pictures: `textures/`; cartridges and their licences: `data/nes/`; music: `music/`. All of these are in the table above or in G22.

## Group notes
- **G01 Buildings (L1007, Hus L/A/B/C, stairwells, lift, garage)** (R1): L1007 both levels and the world map (#2278); Hus L facade, stairwells and lift shaft, Hus A/B/C and garage as static geometry (#2279). Furnishing of the other houses is Later. Doors and openables belong to G07, door fittings to G11.
- **G02 Terrain and surroundings (site, streets, courtyard, river valley)** (R1): Terrain, streets, courtyard and the Höje å valley as environment, and the backdrop houses round the quarter including the campus building's façade, arched windows and roof (zone `fond`, #2323). Parked cars and bicycles from the street, east car parks, courtyard and garage are R1 scenery (#2374). The remaining east campus environment and street life, paddock, school yards and football site follow later.
- **G03 Vegetation** (R1): Trees, hedges and grass with Unreal-native vegetation built from exported meshes. Pot plants and watering follow with G13.
- **G04 Surface materials and shaders** (R1): New row versus the issue: the web shades surfaces in code; Unreal needs the same finishes as master materials and instances. Source/assumption markers from plan-material must be kept.
- **G05 Light, sky, day cycle, weather, season** (R1, part): Day cycle (sun/moon by `SITE.geo`), sky, clouds, simulated rain/snow, lamp light. Real weather (Open-Meteo) through the launcher since #2608; season details and frost later.
- **G06 Player, movement and collision** (R1): Walk/run/jump/crouch, stairs, collision, mouse and keyboard. The shared life and hit semantics belong to G16; later life simulation and equipment use the same contract.
- **G07 Basic interactions (doors, windows, lights, taps)** (R1): Doors, windows, light switches, taps. The #2246 pilot covers at least one door.
- **G08 HUD, menus, input and settings** (R1, part): Start/pause menu, settings (graphics, mouse, sound), compass, FPS, measuring, use prompts and in-game player count. The inventory bar is Later. Touch modules are not applicable on Windows. Chat HUD ships with G16. Windows R1 uses keyboard and mouse; a gamepad is Later. Touch remains supported by the web client. The web `main.js` (4 732 lines, G22) holds much HUD wiring that must be read when porting.
- **G09 Audio** (R1, part): Build surface-specific footsteps, outdoor ambience and wind in MetaSounds from the web synthesis parameters. No purchased samples are required. Music player, Sonos and DJ are in G17.
- **G10 Storage and profiles** (R1, part): Settings, player name, an opaque player id, look code and last position in the user's save folder that survives updates (#2249). Home/life data come with G13.
- **G11 Furniture and furnishings** (R1, static furniture): The owner confirmed static L1007 furniture, curtains, fixtures and original wall pictures for R1. Interaction (open cupboards, move, material library) is later and belongs to G12/G13. The fruit bowl, Tilly's basketball with its holder, the TV remote and the book on the tray table are exported as static `furniture` nodes (#2310, #2429, #2595); eating, carrying and throwing them stay G12/G13/G17.
- **G12 Holding, carrying, rearranging, drawings** (Later): Prerequisite for G13, G17 and G18. Pick up, carry (inventory of five), put down, rearrange, drawings, material library.
- **G13 Life simulation, food, chores, quests and score** (Later): Largest logical group. Suggested split: life core and items; kitchen and food; cleaning, laundry and dishes; hall, beds and mailbox; quests and score.
- **G14 Animals** (Later): Cat first (GLB exists, #2245). Animal rigs are a later task; the owner chose the Mannequin for human avatars. Suggested split: indoor/outdoor cats; ducks and fish; squirrels and birds; paddock and ponies; bestiary.
- **G15 Avatars and mirror** (R1, split in two): skeleton, retargeting and movement (#2290); looks, look codes and the mirror (#2291). Use Epic’s Mannequin with retargeting. Preserve the web’s customisable appearance in the local mirror and on peers, including encoded height and accessory choices. Facial detail beyond the basics is Later.
- **G16 Multiplayer and shared world** (R1, shared-world core, split in two): connection, presence and movement (#2292); chat, door state, hits and life (#2293). Windows players and existing web clients join the same Worker room. Shared objects, chores and games follow their owning groups. Without G18 the Windows player holds no weapon, so it takes no part in fights in release 1.
- **G17 Leisure and games** (Later): Suggested split per game or room: billiards; boule; football; gyms; cinema; playroom and club house; computer games; music, TV and screens; fishing.
- **G18 Combat, weapons and tools** (Later): New row (the issue lists weapons under leisure). Server-validated hit contracts in the Worker make this tightly coupled to G16.
- **G19 Extended movement (swim, dive, bicycle, scooter, car)** (Later): Split out of the issue's player row. Swimming needs the river surface from G02; parked cars are static scenery in G02 for release 1.
- **G20 Seasonal events** (Later): New row. Date-driven decoration and guests; no release-1 value.
- **G21 Crash reports and report intake** (Later): Route native crash summaries to the existing Worker with an explicit Windows-client marker and its anonymised public projection. The owner selected the destination; only G15/G16 were promoted to R1. See the diagnostics acceptance below.
- **G22 Web startup and render infrastructure** (Not applicable): Replaced by Unreal rendering (Nanite/HLOD/streaming, shader compilation). `main.js` is the web integration monolith: read it for wiring, do not port it.
- **G23 Test, debug and measurement tooling** (Not applicable): Web test tooling stays in the web version; Unreal tests are owned by #2243.

## Release 1 boundary

Release 1 contains G01–G11 (with the parts named in the group notes), human avatars G15 and the shared-world core of
G16. G12–G14 and G17–G21 are Later. G22–G23 are Not applicable. The owner's decisions of 2026-11-20 set this boundary:
the Windows client shares one world with the web, uses Epic's Mannequin with the web's looks, sends crash reports to
the Worker's `/crash` when G21 is ported, has keyboard and mouse (gamepad Later), uses procedural MetaSounds, and
shows L1007 furnished with all pictures in `textures/`. Sizes are preliminary until the #2246 pilot is finished.
[Pilot evidence](../verification/2246/README.md)

**What the shared world requires.** Three contracts must hold before a Windows player joins web players:

- **Protocol.** The Windows client speaks the existing `/players` WebSocket protocol, including IDs, coordinates and
  yaw, optional look and pose fields, rate and size limits, heartbeat, away state, reconnect and the monthly cap.
  Every protocol change is additive and backward compatible: current web clients, phone clients and clients that
  omit optional fields keep working unchanged. The Worker and native network suites read the shared fixture file. [Wire cases](../../tools/unreal-engine/wire/players.json) · [Worker test](../../cloudflare/playerswire.test.mjs) · [Unreal network test](../../tools/unreal-engine/tests/test_network.py)
- **Hit and life contract.** The room keeps its authority. It recomputes hits from accepted poses with the shared
  head boxes, counts lives per connection and sends the totals. The Windows pose must give the same results as a web
  pose for the version-2 fixtures, and life and respawn must agree in both clients.
- **Avatar look.** A web look code decodes to the same character on Windows and encodes back unchanged. The rendered
  skeleton (Mannequin) is free, but logical hit boxes and stature follow the shared contract.

**Shared-room transport (#2292).** The owner selected the launcher bridge because UE 5.8.4 exposes no generic WebSocket client to Blueprints. The saved production player and peer avatars ran in Windows PIE alongside desktop Chromium and a touch-emulated phone in the same local Worker room. The Windows renderer and both browsers saw movement in both directions and one avatar per ID after reconnect. The launcher bridge for that session ran under .NET in WSL. Hosted Windows CI separately exercised the Windows launcher transport. The [installed Windows and published desktop session](../verification/2327/README.md) measured movement both ways. Touch play was checked separately. [Three-client views, movement checks and Windows CI](https://github.com/solwation/lunden-3d-apartment/blob/11528ae5a0f8ce2086943c3e999a30ec677fab2a/docs/verification/2292/README.md)

## Cross-platform acceptance

- **Shared world.** Use the existing `/players` WebSocket, `cloudflare/worker.js` route, `cloudflare/players.js` room,
  `src/ghosts.js`, `src/outbox.js` and the [shared state contract](storage.md). Preserve the welcome/peer IDs,
  coordinate and yaw conversion, optional look/pose fields, rate and message budgets, disconnect and reconnect. A
  native connection can omit browser Origin. The existing origin allowlist still guards browser requests. On one local
  Worker, join with native Windows and existing desktop and touch web clients. Test movement in both directions, chat,
  an R1 door from each side and rejoining to recover its current state. Replay the version-2 hit fixtures (the three
  `PVP_HEAD_BOXES` at different heights and in crouch) and legacy messages. The room recomputes hits from accepted
  poses and sends the life total. Both clients must agree on damage and respawn. Preserve existing web-only messages
  and clients that omit optional extensions. Later game, item and chore actors can remain unsupported on Windows
  without disturbing a web peer. [Web-to-Unreal coordinates](../../tools/unreal-engine/coordinates.mjs) ·
  [Room tests](../../cloudflare/players.test.mjs)
- **Human avatars.** Map source and target chains and rest poses to Epic’s Mannequin. Test standing, walking and
  crouching on both peers and the local mirror. Round-trip web look codes through the existing config encoder/decoder
  with legacy and extended samples across the available customisation categories. Compare the same character in both
  clients, including stature, clothing, skin, hair and accessories. Logical hit boxes stay in the shared contract
  regardless of the rendered skeleton. [Web rig and attribution](../../models/ATTRIBUTION.md) ·
  [Epic IK Rig retargeting](https://dev.epicgames.com/documentation/en-us/unreal-engine/ik-rig-animation-retargeting-in-unreal-engine)
- **Diagnostics.** A Windows browser can already produce `Windows Chrome` in `device()`. Add a bounded, optional
  native-client marker, for example `client: "unreal-windows"`, and validate it explicitly in ingestion and
  `publicView()`. Treat unmarked/legacy reports as before. An OS string alone cannot establish native origin.
  Preserve the current accepted report types, 16 KiB ceiling, rate limits, private admin access, public field
  allowlist, hour rounding and duplicate handling. Test an old browser report, a Windows-browser report and a native
  report for the same error through local POST, storage and public GET. Both ingest deduplication and public grouping
  must retain the native distinction, while retries of one native event still deduplicate. Reject or omit unknown
  marker values. Construct the native payload from enumerated fault codes and bounded counters. Keep raw logs, dumps,
  file paths, user names, credentials and attachments out of the upload, and check that no private identifier survives
  the public projection. Personal image export approval does not cover crash payloads.
  [Worker implementation](../../cloudflare/crash.js) · [Existing privacy tests](../../cloudflare/crash.test.mjs)
- **Controls and audio.** Verify walk, look and interact with mouse and keyboard, including after changing settings.
  Gamepad work follows later. The phone browser keeps its touch controls and joins the same room. No Windows touch
  port is planned. Compare MetaSounds footsteps on two known surfaces and outdoor wind/ambience against the web
  references on the same route. R1 uses procedural sound. Licensed music and playback devices remain G17.
  [Footstep synthesis](../../src/footsteps.js) ·
  [Epic MetaSounds](https://dev.epicgames.com/documentation/en-us/unreal-engine/metasounds-in-unreal-engine)
- **Furniture and pictures.** Original Windows can export every picture in `textures/`, including personal pictures.
  Static furniture, fixtures and wall pictures in L1007 must match the source layout and scale. Check references and
  attribution for the files actually included in the package. The permission applies to original Windows assets. The
  public downstream continues to exclude personal content, and user-created uploads and bestiary photos are outside
  this decision. [Export sources](../../shared/README.md) ·
  [Packaging notices](../../unreal/Lunden/THIRD_PARTY_NOTICES.md)

## Dependency graph

Arrows point from a group to what it needs first.

```mermaid
graph TD
  G06[G06 Player] --> G01[G01 Buildings]
  G06 --> G02
  G15 --> G10
  G09 --> G01
  G17 --> G16
  G18 --> G16
  G02[G02 Terrain] --> G01
  G03[G03 Vegetation] --> G02
  G04[G04 Materials] --> G01
  G04 --> G02
  G05[G05 Light and weather] --> G01
  G05 --> G02
  G07[G07 Basic interactions] --> G06
  G07 --> G01
  G08[G08 HUD and menus] --> G06
  G08 --> G07
  G09[G09 Audio] --> G06
  G09 --> G05
  G10[G10 Storage] --> G06
  G11[G11 Furniture] --> G01
  G12[G12 Holding and rearranging] --> G07
  G12 --> G11
  G13[G13 Life simulation] --> G12
  G13 --> G10
  G14[G14 Animals] --> G02
  G14 --> G03
  G15[G15 Avatars] --> G06
  G16[G16 Multiplayer] --> G15
  G16 --> G10
  G16 --> G07
  G17[G17 Leisure and games] --> G12
  G17 --> G11
  G18[G18 Combat and tools] --> G12
  G18 --> G13
  G19[G19 Extended movement] --> G06
  G19 --> G02
  G20[G20 Seasonal events] --> G05
  G20 --> G11
  G21[G21 Crash reports] --> WorkerHTTP[Worker HTTP crash endpoint]
  classDef r1 fill:#cfe8cf,stroke:#2d6a2d,color:#000
  classDef later fill:#f3e3c3,stroke:#8a6a1d,color:#000
  class G01,G02,G03,G04,G05,G06,G07,G08,G09,G10,G11,G15,G16 r1
  class G12,G13,G14,G17,G18,G19,G20,G21 later
```

Green is release 1, brown is Later. Cross-cutting chains worth stating in words: life simulation (G13) needs holding and carrying (G12), which needs interactions (G07) and the player (G06); games (G17) and combat (G18) need G12; everything that is shared between players (G16) also needs avatars (G15) and storage (G10); shared gameplay from G12/G13 can be added to the G16 core when those groups ship.

## Porting issues (release 1)

One issue per release-1 group; the XL group G15 and the protocol-heavy G16 are split in two. Each issue starts with a
Swedish `Lapp:`, is a sub-issue of #2242 with priority medium, and names the only writer of its content folders,
levels and builder scripts. Shared text files (`world-levels.json`, `player-extensions.json`, `material-map.json`,
`Config/*.ini`, `cloudflare/`) change additively by ordinary rebase. The issues follow the
[parallel-work rules](unreal.md#parallel-work-levels-and-blueprints). Content folders are under `/Game/Lunden/`
(`unreal/Lunden/Content/Lunden/`); builders are `tools/unreal-engine/python/build_<area>.py` with tests in
`tools/unreal-engine/tests/`.

| Group | Issue | Sole write area (binary) | Starts after |
|---|---|---|---|
| G01 (1/2) | #2278 L1007 both storeys and the world map | `Maps/L_Lunden` (via `compose_world.py`), `Buildings/L1007/`, `Generated/L1007World/` (not `L1007/`: case-insensitive paths would make it the importer's `l1007/`); owns the format of `world-levels.json`; keeps `Maps/Pilot_L1007` as a test map | #2246 |
| G01 (2/2) | #2279 Hus L, Hus A/B/C, stairwells and garage as static shells | `Buildings/Exterior/`, `Maps/Zones/HusL`, `Maps/Zones/Kvarteret`; the exporter's zone split | #2278 |
| G02 | #2280 Terrain, streets, courtyard and river valley | `Site/`, `Maps/Zones/Gard`, `Maps/Zones/Omgivning` | #2279 (export split), #2278 |
| G03 | #2281 Trees, hedges and grass | `Vegetation/`, `Generated/VegetationWorld/` (not `Maps/Zones/Vegetation`: derived from the import like #2278–#2280's levels) | #2280 |
| G04 | #2282 Surface materials | `Materials/` (including `M_LundenWallPaint`), order of `material-map.json` | #2246 |
| G05 | #2283 Day light, sky and simulated weather | `Lighting/`, generated `Generated/Lighting/Level_lighting` (sun, sky, weather, lamp lights with id tags) | #2278 (#2280 for outdoors) |
| G06 | #2284 Player movement and collision | `Player/` (character, GameMode, PlayerController, movement input; takes over `Blueprints/Pilot/` after #2246); owns the format of `player-extensions.json` | #2246, #2278 |
| G07 | #2285 Doors, windows, light switches and taps | `Interaction/`, `Generated/Interaction/` (takes over `Blueprints/PilotDoors/` after #2246) | #2284, #2278 (#2283 for switches) |
| G08 | #2286 Menu, settings and compass | `UI/` (widgets, HUD class, menu input) | #2284, #2288 |
| G09 | #2287 Footsteps, wind and outdoor sound with MetaSounds | `Audio/`, `Maps/Zones/Audio` | #2284, #2283 |
| G10 | #2288 Saved settings, profile and last position | `Save/` | #2284 (#2249 for the update test) |
| G11 | #2289 Static furniture and pictures in L1007 | `Furnishing/`, `Maps/Zones/L1007Furnishing` if needed; furniture and picture rules in `material-map.json` | #2278, #2282 |
| G15 (1/2) | #2290 Avatar skeleton and movement | `Avatar/Rig/`, `Avatar/Animation/` (Mannequin, IK rigs, retargeter, animation Blueprint, `BP_LundenAvatar`) | #2284 |
| G15 (2/2) | #2291 Avatar looks and the mirror | `Avatar/Looks/` (look meshes, materials, look component and menu) and the mirror actor | #2290, #2288 |
| G16 (1/2) | #2292 Shared world: connection, presence and movement | `Network/` except `Network/Shared/`; wire fixtures in `tools/unreal-engine/wire/`; sole writer of additive `cloudflare/players.js` changes | Launcher bridge (see Shared-room transport above), #2284, #2288, #2290 |
| G16 (2/2) | #2293 Shared world: chat, doors, hits and life | `Network/Shared/` (chat widget, door sync, life component) | #2292, #2285, #2286 |

The first wave after #2246 comprised #2278, #2282, #2284 and the WebSocket check in #2292.
The [release-1 boundary](#release-1-boundary) and [dependency graph](#dependency-graph) describe that release.

## Full port after release 1

The [full-port tracker and its sub-issues](https://github.com/solwation/lunden-3d-apartment/issues/2327) cover the
Later groups, remaining behaviour in partially ported groups, and gaps found in earlier deliveries. Its group table
links each area to implementation or evidence, and [the coverage table](#coverage-of-player-behaviour-2327) links each
behaviour. The tracker also covers player-facing features wired through
`main.js` or grouped with infrastructure, such as the fridge notes and freezer changelog. Browser startup, touch
input on the web and the two engines' test harnesses keep their platform-specific implementations.

The final checks use a signed, installed Windows build and the published desktop and mobile web clients. They cover
a shared session, saved progress across an update, and representative visual, audio and interaction comparisons.
The tracker records the tested revisions, outstanding differences and any agreed platform exceptions.

[Published web checks and Windows comparison route (#3393)](../verification/3393/README.md)
cover the desktop and touch-emulated web profiles. The installed Windows, update and shared-session
checks remain with #2327.

## Coverage of player behaviour (#2327)

The initial reconciliation covered the closing or latest comments for #2243–#2369. The [2026-11-21 matrix](https://github.com/solwation/lunden-3d-apartment/blob/db15bd0c0a94b7de757c4a2966da1b69d750d2fa/docs/development/unreal-inventory.md) is the previous broad audit. The 2026-12-28 update reads the closing comments of the groups under #2327 and the web sources through [a79dff25](https://github.com/solwation/lunden-3d-apartment/commit/a79dff253). **D** records delivery of the listed behaviour, **D+O** a delivered part with work still open or unported, **O** an open behaviour and **P** a deliberate platform difference. Of the 69 behaviours, 65 are delivered as of 2026-12-30, 3 have both a delivery and an open remainder, and 1 is open. "No open issue" marks a remainder stated in a closing comment or topic file that had no open issue or collector line at that date. A delivery rests on a closing comment and tests in the editor; "not tested in a packaged game" rows await the signed build. The [installed route and two-way session](../verification/2327/README.md) and [desktop and touch checks](../verification/3393/README.md) sample the released game. The rows distinguish earlier editor evidence from release checks.

**30 December release boundary.** [Windows 0.2.32](../verification/3439/README.md) was built from `e12312f00`.
[Published web on desktop and emulated touch](../verification/2327/0.2.32/web/README.md) and
[installed Windows](../verification/2327/0.2.32/windows/README.md) used Pages `4d54187` for the comparison.
The previous [0.2.31 run](../verification/2327/README.md) preceded these changes.

- G01–G14. The release includes the [minimap removal](../verification/3400/README.md),
  [pause controls](../verification/3408/README.md), [furniture visibility](../verification/3409/README.md),
  [per-player setting](../verification/3416/README.md) and [resolution selector](../verification/3430/README.md).
  The installed route covered movement, jumping, pause, sound output and reopening a saved game.
- G15–G16. [Head and look codes](https://github.com/solwation/lunden-3d-apartment/issues/3399#issuecomment-8179772681),
  [portrait reset](../verification/3401/README.md), [face choices](https://github.com/solwation/lunden-3d-apartment/issues/3421#issuecomment-8192934650)
  and the [full-screen editor](../verification/3425/README.md) preceded the build. The touch test saved a face after shuffle and undo.
  The installed clients exchanged movement in both directions. Two distinct players nearly coincident at spawn exposed #3445.
- G17–G21. The computer now offers Klossar only (#3356). The newer pocket icons (`4d54187`, #3097)
  and bottle changes (#3438, tracked for Windows in #3096) postdate the build. The head refactor #3440 kept the exported heads identical.
- G22–G23. Windows x64 is the only native target (#3420). The signed test installation updated from 0.2.31 to 0.2.32.
  The D3D11 report #3441 is tracked separately. The test tools remain platform-specific.
  This run covers representative routes. Prior evidence in the table still applies to routes outside this sample.

**30 December, Windows 0.2.33.** The [signed update](../verification/3447/README.md) from
0.2.32 used launcher 0.2.18 and game `ace74bea4`. Compare the [installed run](../verification/2327/0.2.33/windows/README.md)
with [published desktop and emulated touch](../verification/2327/0.2.33/web/README.md).
The following changes supplement the 0.2.32 routes above.

- G01–G14. Closing during movement now flushes the last position (#3446).
  The earlier route covers pause, movement and the settings menu. Weather presentation and
  wet-ground timing remain in #3095. The optional loft bed (#3451) arrived after this release.
  [Windows verification for G11, G12 and bedding](../verification/3452/README.md) covers both bunks and moving a desk with a cup.
- G15–G16. The two clients hide an overlapping visitor locally (#3445).
  The head builder change [#3450](../verification/3450/README.md) retained the same assets.
  Broader Foundry adoption (#3440) depends on upstream work.
- G17–G21. This release includes #3097's pocket icons and refreshed bottle grips.
  Eleven generic icons remain in #3097.
  The shared Christmas tree (#3444, #3448) and its updated light inputs (#3449) landed
  after the build. The next Windows import and December inspection are tracked in #3096.
- G22–G23. The stable game uses DX12 with SM5 and SM6 (#3441). The forced SM5 check ran on
  an RTX 3080. The affected Intel hardware was unavailable for this check.
  Engine 5.9 waits for a stable Windows upgrade (#2379). Linux users play on the web (#3420).

The owner deferred small differences to #3095–#3097 under [#3094](https://github.com/solwation/lunden-3d-apartment/issues/3094).
These release checks sample the supported clients. The behaviour rows retain the scope of each earlier test.

| Behaviour | Group | Status | Delivered (issue, commit) | Open issue / note |
|---|---|---|---|---|
| Walk L1007's two storeys, stairs and rooms in the world map | G01 | D | #2246 `3c0faef2`, #2278 `30e49f93`, [Windows pilot door test passed](https://github.com/solwation/lunden-3d-apartment/issues/2315#issuecomment-7069529910) (#2315) | |
| Hus L, Hus A/B/C, stairwells and garage as solid shells | G01 | D | #2279 `b8c74df1`, #2302 `8750af3c`, #2299 `443c0588`, #2298 `65a0b6ef`; façade materials #2318 | Façade materials delivered. The owner retired the separate weaker PC task in [#2376](https://github.com/solwation/lunden-3d-apartment/issues/2376#issuecomment-7253031792). The packaged route samples visible geometry without profiling Nanite. |
| Entrances of A/B/C, Hus L stairwell doors, garage door open | G01/G07 | D | #2314 `816b695d`; [three Linux functional suites and 16 door images on the composed world](https://github.com/solwation/lunden-3d-apartment/blob/3aa0949f94495bb9c6f340b61518885d1304c30e/docs/verification/2328/README.md) (#2328), including interaction, both garage buttons and obstruction reversal. | Vehicle driving #2357. The Linux captures use the CPU development profile. |
| Backdrop houses round the quarter, campus house | G01/G02 | D | [Native views and measurements](https://github.com/solwation/lunden-3d-apartment/blob/b539527dec01536516f2385bc4a28f239b8f75c2/docs/verification/2323/README.md) for #2323, 41 pieces within 0.8 cm | courtyard GPU time was 11.3 ms both ways. The [closing test](https://github.com/solwation/lunden-3d-apartment/issues/2323#issuecomment-7066660619) left FPS on an idle machine unverified |
| Neighbours' lit windows, entrance and gallery lamps at dusk | G01/G05 | D | [Nine matched clear-November views of Hus L/A/B/C and 29 crop measurements](https://github.com/solwation/lunden-3d-apartment/blob/56f0bb65c56f4086eae2bed6ef81e100e3ccb235/docs/verification/2324/README.md). Windows checked all 1,397 faces and four masks. PIE followed dusk, the power cut and recovery. | The courtyard bollards have their own ground-light issue #2397. |
| Call and ride the lifts | G01/G07 | D | buttons usable #2285 `b43ac06f`, events #2312 `27c6f83a`, riding #2329; lit panels and indicators, sounds and saved position: #2597, #2598, #2599 (closing comment [#2599](https://github.com/solwation/lunden-3d-apartment/issues/2599#issuecomment-7452387668)) | Not tested in a packaged game. |
| Visit flats, furnished other houses, school yards, east campus, street life | G01/G02/G11 | D | [#2330](https://github.com/solwation/lunden-3d-apartment/issues/2330#issuecomment-7463332722) (parts #2601–#2606, #2630, #2634, #2635); its remainders #2880–#2883 are closed | — |
| Terrain, streets, courtyard and river valley at the web's heights | G02 | D | #2280 `d5862d76` | |
| Parked cars and bicycles as scenery (street, garage) | G02/G01 | D | [paired Windows views and collision checks](https://github.com/solwation/lunden-3d-apartment/blob/65f2be1fa0af440410fdefcf3cb1404d52bcf6d7/docs/verification/2374/README.md) (#2374). 68 cars, 69 bicycles and 82 collision boxes. The standing capsule hit the web edge. | Capture used Nanite off. Driving and riding #2357. |
| River water, hedge leaves, balcony and fence slats, house letters | G02/G03 | D | [Windows render pairs and material checks](https://github.com/solwation/lunden-3d-apartment/blob/9f662b65524a3d341c996b8e8f54355f901a3c20/docs/verification/2325/README.md) (#2325). A/B/C loggia slats and letters, Hus L hedges and river water passed. | Remaining material families reviewed and four gaps fixed in [#2362](https://github.com/solwation/lunden-3d-apartment/issues/2362#issuecomment-8155872288). Polish stays in #3095 and #3096. |
| Paddock and ponies | G02/G14 | D | [#2346](https://github.com/solwation/lunden-3d-apartment/issues/2346#issuecomment-8084890016); grass tufts, calls, breath and the riverbank fence #2951, #2970 (closed) | No test with two Windows clients at once. Not tested in a packaged game. |
| Trees, hedges, grass and entrance boxwood with wind; trunks stop the player | G03 | D | #2281 `7b76210c`, #2308 `98f42f51`; [seasonal crowns, bark and rebuilt grass](https://github.com/solwation/lunden-3d-apartment/issues/2317#issuecomment-7076602561) (#2317); [matched courtyard views and Windows vegetation automation](https://github.com/solwation/lunden-3d-apartment/blob/000568fc4d514102562250784fb91d66c75d6828/docs/verification/2449/README.md) (#2449). Courtyard crown L* was 5.09% below web and visible brick 3.44% above.; park shrub accepted under the realism rule of #2952 ([#2516](https://github.com/solwation/lunden-3d-apartment/issues/2516#issuecomment-7481924079)) | — |
| Pot, sill and patio plants, fruit and bridge railings in colour | G03/G04 | D | #2321 `ca992e89` | |
| Watering and plant care | G03/G13 | D | [#2342](https://github.com/solwation/lunden-3d-apartment/issues/2342#issuecomment-8076946240) | No new full run with a Windows and a web client together. Not tested in a packaged game. |
| Mussels and detailed river plants | G03/G14 | D | [#2345](https://github.com/solwation/lunden-3d-apartment/issues/2345#issuecomment-8112847569); mussels, fish feeding and particles #2969 | Not tested in a packaged game. |
| Paint, tiles, parquet, glass and lawns as materials | G04 | D | #2282 `2dcabb34`, #2308 `98f42f51` | Remaining material families reviewed and four gaps fixed in [#2362](https://github.com/solwation/lunden-3d-apartment/issues/2362#issuecomment-8155872288). Polish stays in #3095 and #3096. |
| Brick, roofs, asphalt and paving | G04 | D | [Filtered mortar in START, patio and courtyard Windows pictures](https://github.com/solwation/lunden-3d-apartment/blob/0ea093fb04ded0aefa98aba3c71d458e4b8eba7f/docs/verification/2318/README.md) (#2318), surface mapping for the four houses.; close-range mortar [#2393](https://github.com/solwation/lunden-3d-apartment/issues/2393#issuecomment-7077613144), cream paths [#2392](https://github.com/solwation/lunden-3d-apartment/issues/2392#issuecomment-7078132500) | — |
| Furnishing images as bright as on the web | G04/G11 | D | [fourteen measured material fields in six matched images](https://github.com/solwation/lunden-3d-apartment/blob/5133ef2626e196d7b07e25e5bc88fb34d7afecee/docs/verification/2322/linux-final/README.md) (#2322), all luminances within the specified 0.8–1.25 band. [matched daylight rollout](https://github.com/solwation/lunden-3d-apartment/blob/00892a7a399fe7fa23d965fab684410e053ba199/docs/verification/2394/README.md) (#2394).; fruit-bowl view [#2508](https://github.com/solwation/lunden-3d-apartment/issues/2508#issuecomment-7446644224) | Remaining texture differences were registered as #2746–#2748. |
| Sun and moon on the clock, sky, simulated rain and snow, lamp light | G05 | D | #2283 `19b34b69` | Hail/storm sky states and synchronized flash: [#2439](../verification/2439/README.md) `8b5804e5`; automatic weather remains later |
| Evening light, dusk lamps, clouds, stars, moon phase | G05 | D | #2307 `8971fa42`, web cloud model and GPU comparison [d6380c9a](https://github.com/solwation/lunden-3d-apartment/commit/d6380c9a8f426157511c5965f21d644fd9864ff2); cloud veils and rain cover [#2371](https://github.com/solwation/lunden-3d-apartment/issues/2371#issuecomment-7221510973) | — |
| Indoor daylight and sky brightness, locked exposure | G05 | D | #2313 `443586bd`; [matched daylight rollout](https://github.com/solwation/lunden-3d-apartment/blob/00892a7a399fe7fa23d965fab684410e053ba199/docs/verification/2394/README.md) (#2394); [matched Windows sofa-light view](https://github.com/solwation/lunden-3d-apartment/blob/fdcac7ff431b6f891cc3b67dd143d2d48ac7569f/docs/verification/2447/README.md) (#2447); [Windows night sky at 1.22× web mean luminance](https://github.com/solwation/lunden-3d-apartment/blob/fba02deff5182204c531aa6939d333de042e31fb/docs/verification/2366/README.md) (#2366); [source ceiling shadow and curtain depth on Linux](https://github.com/solwation/lunden-3d-apartment/blob/4ee3fb1850b7767e6b6d41040edaa03ee0d77923/docs/verification/2372/linux-final/README.md) (#2372).; stair view [#2369](https://github.com/solwation/lunden-3d-apartment/issues/2369#issuecomment-7220201320), START night view [#2421](https://github.com/solwation/lunden-3d-apartment/issues/2421#issuecomment-7298108496) | — |
| Real weather (Open-Meteo through the launcher) | G05 | D+O | #2608 ([verification](../verification/2608/README.md)); simulated fallback weather, source crossfade and mist [#2772](https://github.com/solwation/lunden-3d-apartment/issues/2772#issuecomment-8133237428) | Lines in #3095: the mist veils over Höje å, the mist cut for a high camera and the seeded calendar in the wet-ground catch-up are not ported. |
| Snow cover, frost, wet surfaces | G05 | D | snow cover #2609 ([verification](../verification/2609/README.md)); hoar frost on lawns and roofs #2610 ([verification](../verification/2610/README.md)); wet film, puddles and dry shelter #2611 ([verification](../verification/2611/README.md)); rain rings and splashes #2799 ([verification](../verification/2799/README.md)); wetness caught up after a clock jump #2800 ([verification](../verification/2800/README.md)); group [#2331](https://github.com/solwation/lunden-3d-apartment/issues/2331#issuecomment-8133241452); #2782–#2785, #2792 closed | Not tested in a packaged game. |
| Walk, run, jump, crouch, stairs and collision with mouse and keyboard | G06 | D | #2284 `ff425830`, #2294 `3baf1d27`, camera pitch limits [2f8282f5](https://github.com/solwation/lunden-3d-apartment/commit/2f8282f561cfe1df7ff78e5ab97c6c8aed4bf625); look limits [#2370](https://github.com/solwation/lunden-3d-apartment/issues/2370#issuecomment-7069062127) | — |
| Surface sensor, outdoor sprint, rest, death blackout and wake | G06 | D | #2300 `d078366b`. In PIE, two shared-room falls took lives from 10 to 5 and back to 10, with one blackout and wake. [Fall and recovery test](https://github.com/solwation/lunden-3d-apartment/blob/bf9718ae3e862bda6d484050e49fc5381d6c2b6b/docs/verification/2293/README.md) (#2293). Landing feedback (eye dip, thud, ouch, jolt, red cover): [#2719](../verification/2719/README.md).; [#2363](https://github.com/solwation/lunden-3d-apartment/issues/2363#issuecomment-7459343908); rest prompts and rustle #2829, #2830 | Not tested in a packaged game. |
| Swim, dive, climb, glide | G06/G19 | D | [#2358](https://github.com/solwation/lunden-3d-apartment/issues/2358#issuecomment-8110671000); whole river #3335, sliding #3043, the slide #3044 | No gamepad or two-computer test. Not tested in a packaged game. |
| Doors, windows, light switches and taps in L1007 | G07 | D | #2285 `608edc25`, `84650a1d`; #2312 `27c6f83a` | |
| Cupboards, drawers, curtains and blinds, running water, drains, switch movement | G07/G11 | D | [73 storage controls and 13 switch rockers](../verification/2332/README.md), [13 window coverings](../verification/2332/gardiner.md), [six spatial water sources](../verification/2332/water-audio-result.json), [both showers with 36 separate jets](../verification/2332/dusch.md), [four moving mixer handles](../verification/2332/blandare.md), [six splash rings, four translucent streams and static drains](../verification/2332/vatten.md), [matched window and storage views](../verification/2332/inredning.md), [stepless curtains and blinds with E, runner sound and saved position](../verification/2529/README.md) (#2529).; curtain light and draught #2751, #2752, storage sounds #2530, electrical cabinet #2531, appliances and contents [#2341](https://github.com/solwation/lunden-3d-apartment/issues/2341#issuecomment-8102331557), [#2342](https://github.com/solwation/lunden-3d-apartment/issues/2342#issuecomment-8076946240) | — |
| Start and pause menu, settings, compass, frame rate, quit | G08 | D | #2286 `c1a1140f`; the web's look #3122, [pause button, statistics and sound](../verification/3408/README.md) (#3408), [furniture on/off](../verification/3409/README.md) (#3409) | Signed update pending |
| Measuring, use prompts and in-game player count | G08 | D | #2333, [Windows checks](../verification/2333/README.md) | |
| Auto graphics level and 30/60 FPS target | G08 | D | #2525, [checks](../verification/2525/README.md) | |
| Gamepad | G08 | D | #2334 | pad navigation in the menus not tested with a physical pad |
| Footsteps per surface, wind, outdoor ambience | G09 | D | #2287 `b89b1a66`; calibrated footsteps `6f954b65`, rain `276fe7c6` and window wind [bb481c5a](https://github.com/solwation/lunden-3d-apartment/commit/bb481c5a2ab9687f2d8fc01beaafd25db6e728d1); hail and thunder [9a32c241](https://github.com/solwation/lunden-3d-apartment/commit/9a32c241) ([#2402](../verification/2402/README.md)); levels and rebuilt assets [#2320](https://github.com/solwation/lunden-3d-apartment/issues/2320#issuecomment-7069059464), hail and storm [#2439](https://github.com/solwation/lunden-3d-apartment/issues/2439#issuecomment-7236436526) | — |
| Room acoustics, sound through walls, other players' sound | G09 | D | [#2335](https://github.com/solwation/lunden-3d-apartment/issues/2335#issuecomment-7460039807); other positioned sounds #2839 and the lift reverb #2790 closed | — |
| Settings, name, player id, look code and last position saved across updates | G10 | D | #2288 `96ddd108` | |
| Several profiles, saved home, resumed life, reset | G10/G13 | D | #2624 (several players), #2626 (saved home and hand), #2625 (reset, [checks](../verification/2625/README.md)); [#2336](https://github.com/solwation/lunden-3d-apartment/issues/2336#issuecomment-7460209410); per-player doors, windows and lamps #2840, two players through an update #2841 | TV, computer and cooker hood saved per player in [#3381](https://github.com/solwation/lunden-3d-apartment/issues/3381#issuecomment-8153537672). |
| L1007 furniture, curtains, fixtures and all wall pictures | G11 | D | #2289; [fruit bowl and basketball within 1 cm, paired Windows views](https://github.com/solwation/lunden-3d-apartment/blob/b17915b106ffe6c054bc1e38f2c1ca210861c9dd/docs/verification/2310/README.md); [matched patio pictures and 82 string lights in PIE](https://github.com/solwation/lunden-3d-apartment/blob/7ec498bf96345f34ef6fcbeb9da07b9e85660029/docs/verification/2373/README.md) (#2373); [static remote, Windows comparison](https://github.com/solwation/lunden-3d-apartment/blob/01e0b851907c469cd9999bb18fc8f7f1232cfc4a/docs/verification/2429/README.md) (#2429).; remote casing [#2446](https://github.com/solwation/lunden-3d-apartment/issues/2446#issuecomment-7252670247), [kitchen window café set, seating and placement](../verification/3412/README.md) (#3412) | |
| Pick up, carry five things, containers, hand over | G12 | D | #2613 (one thing: basketball, TV remote); [#2337](https://github.com/solwation/lunden-3d-apartment/issues/2337#issuecomment-7498974763); #2614–#2616, #2619, #2623, #2814, #2849 | Not tested in a packaged game. |
| Rearrange furniture, shared layouts, material library | G12/G11 | D | [#2339](https://github.com/solwation/lunden-3d-apartment/issues/2339#issuecomment-7890041958) | — |
| Drawings, paper, posters, shared pictures | G12 | D | [#2340](https://github.com/solwation/lunden-3d-apartment/issues/2340#issuecomment-8046607736); notes over drawings #3074 | Installed build and public server not tested. |
| Cooking, drinks, serving, kitchen appliances | G13 | D | [#2341](https://github.com/solwation/lunden-3d-apartment/issues/2341#issuecomment-8102331557) | [#3380](https://github.com/solwation/lunden-3d-apartment/issues/3380#issuecomment-8153537008) added bag pickup with right click or LT. E still takes one slice. Editor test. |
| Cleaning, laundry, dishes, beds, mail | G13 | D | [#2342](https://github.com/solwation/lunden-3d-apartment/issues/2342#issuecomment-8076946240); hygiene #2653, hand washing #2908 | [#3382](https://github.com/solwation/lunden-3d-apartment/issues/3382#issuecomment-8152012836) covers roll, lid, spare and water. [#3387](https://github.com/solwation/lunden-3d-apartment/issues/3387#issuecomment-8155115543) covers all four toilets in the two visited flats. |
| Daily quests, statistics, medals, leaderboards | G13 | D | [#2343](https://github.com/solwation/lunden-3d-apartment/issues/2343#issuecomment-8105522105); statistics rows #2876 and medal bonus #3160 closed | A live web player and the packaged game not tested; cards in #3097. |
| Indoor and outdoor cats | G14 | D | [#2344](https://github.com/solwation/lunden-3d-apartment/issues/2344#issuecomment-8055965362) | Look in #3095 and #3097. Not tested in a packaged game. |
| Ducks, birds, squirrels, fish | G14 | D | [#2345](https://github.com/solwation/lunden-3d-apartment/issues/2345#issuecomment-8112847569); test fault #3349 and squirrels [#3350](https://github.com/solwation/lunden-3d-apartment/issues/3350#issuecomment-8129301289) | Documented squirrel deviations in unreal.md. Not tested in a packaged game. |
| Discoveries, photos and the bestiary | G14 | D | [#2347](https://github.com/solwation/lunden-3d-apartment/issues/2347#issuecomment-7652828038); details and meetings #2668 | Not tested in a packaged game. |
| Avatar skeleton, walking, crouching, sitting (Mannequin) | G15 | D | #2290 `3fd37a23`; [#2348](https://github.com/solwation/lunden-3d-apartment/issues/2348#issuecomment-8107161515) | Look in #3097. No hand test with a gamepad. Not tested in a packaged game. |
| Look codes, the web's figure parts, look menu, mirror | G15 | D | [PIE look menu, saved code and mirror](https://github.com/solwation/lunden-3d-apartment/blob/cecda5dee0478dfdff2af1c7cf4680dab7e07699/docs/verification/2291/README.md) (#2291), [hip correction and native captures](https://github.com/solwation/lunden-3d-apartment/issues/2367#issuecomment-7066961618) (#2367), [reproducible square rims](https://github.com/solwation/lunden-3d-apartment/issues/2368#issuecomment-7065700537) (#2368); [#2348](https://github.com/solwation/lunden-3d-apartment/issues/2348#issuecomment-8107161515) | New heads #3324, #3399 and #3401 follow 0.2.31. Look in #3097. |
| Join the shared room, presence and movement | G16 | D | [Native player with desktop and touch-emulated Chromium](https://github.com/solwation/lunden-3d-apartment/blob/11528ae5a0f8ce2086943c3e999a30ec677fab2a/docs/verification/2292/README.md) (#2292). PIE checked both peers within 5 cm and 1°, two movements, absence and return with the same ID. | [Installed Windows and published web moved both ways](../verification/2327/README.md). [Signed restarts](../verification/2327/0.2.32/windows/README.md) after play and pause passed (#3406). [Installed 0.2.33 and Pages](../verification/2327/0.2.33/windows/README.md) retested the same-position case (#3445) and exit while moving (#3446). No physical phone in this run. |
| Chat, shared doors, hits and life | G16 | D | Windows PIE and desktop and touch Chromium exchanged chat and door state. A new touch client received the open door. The six pose fixtures covered v2 and legacy compatibility. Both clients confirmed the same fall and recovery outcomes. [Three-client test and HUD capture](https://github.com/solwation/lunden-3d-apartment/blob/bf9718ae3e862bda6d484050e49fc5381d6c2b6b/docs/verification/2293/README.md) (#2293). | The joint release sample covered presence and movement. These interactions retain their earlier PIE evidence. |
| Privacy information on the shared room | G16/G08 | D | The Windows start menu shows the ten shared text blocks and the Windows blocks before Play. PIE verified scrolling, returning to the start menu and the first presence frame after Play. [Web and Windows captures](../verification/2375/README.md) (#2375) | The Windows crash disclosure describes the launcher's reports since #2711. |
| World clock, reconnect, shared state beyond release 1 | G16 | D | [#2349](https://github.com/solwation/lunden-3d-apartment/issues/2349#issuecomment-7655100057) | — |
| Billiards and boule | G17 | D | [#2350](https://github.com/solwation/lunden-3d-apartment/issues/2350#issuecomment-8062443100) | Focus highlight and cue preview in #3097. Not tested in a packaged game. |
| Football, basketball play, gyms | G17 | D | [#2351](https://github.com/solwation/lunden-3d-apartment/issues/2351#issuecomment-8018806843) | Not tested in a packaged game. |
| Playhouse, club house, cinema, posters | G17 | D | [#2352](https://github.com/solwation/lunden-3d-apartment/issues/2352#issuecomment-8078470096) | The two-client cinema test was not run (Smart App Control). Not tested in a packaged game. |
| Computer game and spectator screens | G17 | D | [#3356](https://github.com/solwation/lunden-3d-apartment/issues/3356) | Klossar is the only computer game on both platforms. |
| Music, DJ, Sonos, TV, smart screens | G17/G09 | D | [#2354](https://github.com/solwation/lunden-3d-apartment/issues/2354#issuecomment-8070096743) | Look in #3095 and #3097. No new two-client run of the whole group. |
| Fishing and the roof picnic | G17/G13 | D | [#2355](https://github.com/solwation/lunden-3d-apartment/issues/2355#issuecomment-8087671722) | Documented harpoon deviations in unreal.md. Not tested in a packaged game. |
| Tools, toys, targets and play combat | G18 | D+O | The flashlight: its click and other players' lamps both ways (#2713, [verification](../verification/2713/README.md)); the Nerf blasters, darts and target (#2714, [verification](../verification/2714/README.md), [family list](unreal.md#g18-inventory-2714)), shared with other players (#2715, [verification](../verification/2715/README.md)); [#2356](https://github.com/solwation/lunden-3d-apartment/issues/2356#issuecomment-8104620442); #3240, #3246, #3343 | Two seats on the closed cushion box by Hus C passed in [#3359](https://github.com/solwation/lunden-3d-apartment/issues/3359#issuecomment-8158079128). Pingping's figure card on the first hug, his plush seen by other players and putting him on a bed or sofa: #3383 (done). Left: the arms following the squash (#3097) and the left-click hug (a documented deviation, stated in #3348). |
| Bicycle, scooter, car, passengers, traffic | G19 | D | [#2357](https://github.com/solwation/lunden-3d-apartment/issues/2357#issuecomment-8110088947); [#3229](https://github.com/solwation/lunden-3d-apartment/issues/3229#issuecomment-7912669151) | Look in #3096 and #3097. No gamepad hand test. Not tested in a packaged game. |
| Christmas tree by date | G20 | D | #2295; [June and December Windows views of the same tree corner](https://github.com/solwation/lunden-3d-apartment/blob/118ba96819c0d8ac38f7c31d5ca0a4a95e7a1a9c/docs/verification/2326/README.md) (#2303, #2326); patio cushions #2387, patio beers #2406, [the winter snowman](../verification/2445/README.md) #2445. | The snowman has collision in Unreal, none on the web. |
| Christmas, New Year, Santa and calendar visits | G20 | D+O | [#2359](https://github.com/solwation/lunden-3d-apartment/issues/2359#issuecomment-8100750764) | Parcels stand on each other since #3097 (source only, the build is on #3466). Not tested in a packaged game. |
| Crash reports and the player's report dialog | G21 | D | #2360 verifies the Worker contract for `unreal-windows` with a local synthetic sender. #2711 adds the launcher's sender with notice in the Windows privacy text. [Verification](../verification/2711/README.md). #2712 adds the authorised Felanmälan dialog with an optional game-view screenshot through the launcher to the separate report receiver ([verification](../verification/2712/README.md)). | The web's own photo uploads stay web-only. The report picture's exposure #3050. |
| Fridge notes, freezer changelog with "Nytt", welcome and help | G22/G08 | D | #2361: the freezer changelog ([verification](../verification/2361/README.md)), the fridge notes #2717 ([verification](../verification/2717/README.md)), welcome and help #2716 ([verification](../verification/2716/README.md)) | Taped drawings over the notes #3074. |
| Install, sign and update before play (web: PWA install) | G22 | D | #2248 `956385c3`, #2249 `7767a507`, #2250 `db7326e3`; [signed stable installation and update evidence](https://github.com/solwation/lunden-3d-apartment/issues/2377#issuecomment-7077160492) (#2377); [0.2.0→0.2.1 signed Windows test-channel update and saved marker](https://github.com/solwation/lunden-3d-apartment/blob/9517ab357969cc05f349eedb529a8a0b1811ae72/docs/verification/2509/README.md) (#2509). Full-world install and update #2364 and [0.2.30 to 0.2.31](../verification/3392/README.md). | The separate weaker PC check was waived by the owner in [#2376](https://github.com/solwation/lunden-3d-apartment/issues/2376#issuecomment-7253031792). [0.2.31 to 0.2.32](../verification/3439/README.md) and both signed restarts passed (#3406). Later key rotation #2378 is closed. |
| Content-only Windows build under Smart App Control | G22 | D | #2268 `60ef87fc` | |
| Web export and import kept current | G22 | D | #2245 `3b4b65fe`, `1ed0428b`, #2305 `b2c9dec5`; [fresh Windows sync and 3/3 native suites](https://github.com/solwation/lunden-3d-apartment/blob/adc40860a5af32fc5ced838b3503610d53ca4f31/docs/verification/2381/README.md) (#2380–#2383); [cold Hus L material import and independent readback](https://github.com/solwation/lunden-3d-apartment/issues/2506#issuecomment-7245212856) (#2506). | #2509 synced and checked all ten zones with a matching CI export. |
| Engine version | G22 | O | 5.8.4 (#2243 `b84ac5cd`) | 5.9 when stable #2379 |
| Hidden features (16 undisclosed modules) | — | D | [#2365](https://github.com/solwation/lunden-3d-apartment/issues/2365#issuecomment-7459588216), [#2837](https://github.com/solwation/lunden-3d-apartment/issues/2837#issuecomment-8118746296) | Remaining items checked locally in [#3354](https://github.com/solwation/lunden-3d-apartment/issues/3354#issuecomment-8149261006). Details withheld. |

**Deliberate platform differences.** The web keeps touch controls and the PWA install; Windows uses keyboard and
mouse (gamepad #2334), the signed launcher and installer. Browser startup, loading, quality tiers and low-memory paths
(G22) are replaced by Unreal's own; each engine keeps its own test tooling (G23). Decisions recorded in the closing comments
and kept: Unreal's crouch headroom and fall height (#2284), the mouse speed range (#2286), use via the controller
(#2285), the rest spot by gaze and random wake point (#2300), the save format and its fixture (#2288), the own audio
root class (#2287), the head drawn in front of the shared hit boxes (#2290), grass as a material (#2308), locked
exposure (#2313), the garage door folding up (#2314), the door handles' steel colour (#2321), the TV and smart screens'
still image until #2354, content-only builds (#2268), generated assets not versioned (#2245), no binary delta
patches (#2248), the shared signing profile (#2250).

**Web source changes since the first reconciliation.** `src/furnituregroups.js` (G12) shares group and support bounds with the R1 seasonal export (#2303); arranging furniture was delivered with #2339. Between [000568fc](https://github.com/solwation/lunden-3d-apartment/commit/000568fc4d514102562250784fb91d66c75d6828) and [a79dff25](https://github.com/solwation/lunden-3d-apartment/commit/a79dff253), 73 commits changed `src/`: Unreal deliveries, export sources, web fixes that bring the web to what Unreal already did (#3313, #3319, #3322, #3377) and web-only startup, loading and performance work (G22). No added or changed web behaviour was found without an Unreal delivery, issue or platform reason; this is a review of commit messages and closing comments, not a fresh play comparison. Four modules were added: `clubhouseseats` (G17, delivered with #2676), `fishingmodel`, `mirrortyping` and `shower-stream`. The 682 named entries and 16 undisclosed entries each belong to one group.

**Closing comments of the closed issues.** All closed issues from #2243 to #2321 were read in the first pass. Their open remainders became issues; ten had none and became #2370–#2379, and two were assigned by comment (mussels and river plants to #2345, #2291's look details to #2348). The 2026-12-28 pass read the closing comments of the group issues and searched those of their descendants closed since 2026-12-06 for stated leftovers. The 29 December pass checked the closure evidence for #2362, #3354, #3359, #3380–#3383 and #3387, including the split from #3382. Remaining work includes the deferred #3356, the engine change #2379 and polish in #3095–#3097.

## Keeping Unreal in step with the web (#2304)

The web stays the only place the user changes; agents carry changes over under CLAUDE.md
"Carry web changes into Unreal". For a web change in an R1 or R1 (part) group: make the Unreal change in the same
work, or create a linked porting issue (a comment on the group's open release-1 porting issue is enough while that
issue is open). Data that the shared export carries (geometry, measurements, models, exported `config.js` values)
needs only the export check described in [unreal.md](unreal.md#staleness-check). Not applicable groups (G22, G23)
need nothing.

### Affected Later groups

A web change in a Later group stays web-only at this stage. Record the group, web issue, revision and behaviour
here under the existing carry-over rule. Link the matching open porting issue in
[the full-port tracker](https://github.com/solwation/lunden-3d-apartment/issues/2327) and carry that evidence
into its acceptance. Remove the row once the information is recorded in the porting issue.

| Group | Web issue / commit | What changed |
|---|---|---|
| G20 | #3444 | The Christmas tree is Foundry's shared winter tree (new geometry through the shared export, the needles as one mesh; same node id). The halos round the bulbs and their shimmer are web-only. |
| G14 | #3572 | Hedgehogs on the lawns at night, worms dug up with the sandbox's spade, toys to take. #3581: all of it is ported as text; not built in Unreal yet. |
| G14 | #3590 | Joining a shared room lays out the sandbox toys an older room lacks, and a spade that another player keeps is replaced (`Digging.refill`/`spades`). Web only; take it along when the sandboxes are built in Unreal. |
| G20 | #3471 | The kitchen calendar's strip has an "Idag" button (key N): date and time back to now. Unreal has no date strip yet; take the button along when it is ported. |
| G20 | #3448 | Foundry v0.18.0 adds pile to the tree skirt and parcel ribbons. Windows exports the mean linear roughness for each fabric. Normal and roughness map parity and a Windows image check remain in #3096. |
| G12 | #3491, #3492 | Möblera om: what lies on a moved piece keeps its height when the rug under it changes and takes its home along; every pot plant is a piece of its own (its home is the pose). Take both along with the furniture move (#2339). |
| G12 | #3484 | The sofa and the armchair are Foundry's shared model (new geometry through the shared export, same ids, names and measurements). Shape, size and materials are chosen in one view, Konfigurera; ported in #3496 (not built on Windows yet). |
| G12 | #3494 | Möblera om: the wheel turns the piece being placed freely (2° per notch), and ↻ held down turns it steadily. Unreal turns in `TurnStep` steps of 45° (`RotatePreview`); add a free turn there when the furniture move is worked on next. |
| G12 | #3529 | Möblera om: a TV aimed at a wall hangs there without a foot, aimed at a top or the floor it stands on one; the form follows from the saved pose (`Rearrange.hangs`). Unreal still moves a wall TV as a floor piece at its height and keeps the form it was exported with, so a shared pose with the other form shows the wrong one. It needs both bodies per TV, the wall aim for TVs and the same rule for the pose. |
| G12 | #3545 | Möblera om: more than one of a piece. A copy is a layout entry `f-copy-<n>-<original id>` with its own pose and choices; the view Förrådet lists everything in the home with how many there are. Unreal's layout holds only the pieces that were built in, so a copy has no counterpart there. Port both with the next work on the furniture move. |
| G12 | #3561 | Konfigurera: 6 neutrals, 19 colours and 7 patterns more in each textile family, listed under three headings. The choices reach Unreal with the next export (rugs, upholstery and curtains are read from the web's own lists); the headings in its list remain. |
| G13 | #3540 | "Återställ" forgets the hidden tasks' discovery (`TasksManager.forgetHome`), so the hall is clean again; the score and the rest of today's set stay. By reading the code, Unreal has the same fault (not run): `LundenTasks-<id>` and its `Shown` survive `ResetHome`, and `hall_hand.py` lays the things out from `IsShown`. |
| G13, G14 | #3575 | A package that gives one thing at a time (bread, eggs, sausages, buns, frozen meals) does so while carried, from the hand or the inventory, and its inventory box shows how many are left. A duck eats a whole slice out of a carried bread bag. Take both along with the kitchen and the duck feeding; the gamepad's use button does what E does. |

## Coverage of the topic files

| Source | Groups |
|---|---|
| [README](../../README.md) | Walkthrough and feature descriptions span G01–G21. Styrning maps to G06/G08/G19. Köra lokalt and Hur det funkar cover G22–G23, the Unreal section links #2242, and Gemensam orkester covers coordination. |
| [architecture](architecture.md), [plan-material](plan-material.md) | G01, G04, G11 (verified facts) |
| [environment](environment.md) | G02, G03, G14 (site, neighbours, cars, paddock, river) |
| [plants](plants.md) | G03 |
| [graphics](graphics.md) | G04, G05, G11 (curtains, reflections) |
| [furniture](furniture.md) | G11 |
| [interactions](interactions.md) | G06, G07, G08, G12, G18 |
| [life](life.md), [food](food.md) | G13 |
| [animals-audio](animals-audio.md) | G14, G09, G17 (music, smart devices) |
| [storage](storage.md) | G10, G16, G15 (identity, shared contracts), G21 |
| [deployment](deployment.md), [performance](performance.md), [local-development](local-development.md) | G22 (not applicable) |
| [verification](verification.md), [test-mode-inventory](test-mode-inventory.md), [frame-intervals](frame-intervals.md), [orchestra](orchestra.md) | G23 and process (not applicable) |
| [report-import](report-import.md) | G21 |
| [unreal](unreal.md), this inventory | the Unreal project itself (#2243) |
| `cloudflare/README.md` | G16 (`/players`, `/scores`, `/presence`, `/boards`, `/drawings`, `/paper`, shared layouts), G17 (`/games`, `/cinema/posters`, `/playroom/posters`), G13 (`/beer-shelf`), G21 (`/crash`) |

## Module index

The index assigns each named top-level `src/` entry to one group. Names without extension are `.js` files; `.css` and `.test.mjs` are shown with their extension. Sixteen intentionally undisclosed entries are included only in the total. `shower-stream` (G07, #2332) and `fishingmodel` (G17, #2355) were added after the 000568fc baseline and were indexed in the #2365 audit, `mirrortyping` (G16, #2348: the mirror's typing atlas split out of `ghosts`) later, and `clubhouseseats` (G17, #2676) in the 2026-12-28 pass; the group table above keeps its baseline sizes.

- **G01** (34): architectureedges, buildingroofs, busstop, busstopgeo, campusfacades, config, core, corehouse, entrancedoor, exterior, garage, glasspanes, interior, interiormap, karpfacade, l1201plan, neighborglass, pavilionroof, polygoncut, portik, randers, roofs, rooms, schoolfacade, schoolwall, segmentopenings, sitegeo, southannex, southwindows, stairs, standardinterior, stlars41, visitunit, world
- **G02** (26): bridgeconcrete, courtyard, eastlot, elevation, elevationgrid, farwalk, nordicground, parkinglayout, parkinglot1442, riverbridge, riveredge, riverpark, roadends, roads, sandbox, schoolyard, sitebackdrop, southbackdrop, southbank, southgardens, street, streetlife, streetsigns, streetwear, surroundings, terraincells
- **G03** (24): boxwood, entranceplants, foliage, grass, grassdetail, hedgeclump, hedgeform, leaflitter, leafrgb, musselfield, mussels, nutpaths, patiohedge, plantpots, plants, plantwind, riverflora, riverfloraview, shademoss, sillplants, treeform, watering, wateringmodels, zzplant
- **G04** (13): asphaltsurface, barksurface, brickstyle, bricksurface, gravelsurface, paintsurface, pavingsurface, railmetal, riversurface, roofsurface, solarsurface, tilesurface, woodgrain
- **G05** (42): aerialhaze, cloudshadow, curtainwind, daycycle, flare, frost, groundglow, indoorhalo, lamphalo, lamplit, lampshade, lampwash, lightmodes, lights, moon, pathlamps, power, rainsurface, realweather, roadlamps, roofsteam, seasons, shadepools, shadowtiles, shelterwinter, showermoisture, sitewind, snowcap, snowcover, snowground, stairdaylight, sunbounce, sundust, valleymist, visitlights, weather, wetground, wetsurface, windowlight, windowschedule, windsim, windsound
- **G06** (5): fall, falldamage, player, rest, stepsurface
- **G07** (7): actions, doors, drains, liftpanel, openables, shower-stream, water
- **G08** (15): clockinput, compass, football.css, fps, gymeffort.css, hudicons, hudicons.css, interactionoutline, inventoryhud, marks, measure, menusettings, rowkey, touch, touchlayout
- **G09** (6): ambientbed, audio, footsteps, roomreverb, soundocclusion, spatialsound
- **G10** (7): idb, keep, layoutmigrations, playerprofiles, reset, resume, stores
- **G11** (27): aborg, benchwood, blinds, cabinets, closet, curtains, cushions, doorfittings, elcabinet, elcabinetbody, furniture, hallmodels, hooks, keycabinet, outdoorseats, parquet, patio, patiodecor, pendants, rugs, shelves, signs, stuff, terracedecor, towerclock, upholstery, wallclock
- **G12** (14): contents, customizer, drawing, furnituregroups, groundplacement, heldcategory, holdable, materialcatalog, posterdesigns, posterlayout, posters, rearrange, thingcontents, things
- **G13** (64): airfryer, basket, bedcare, bedding, beer, beercan, beershelf, beershelfdata, beershelfschema, book, bottles, calendar, cleaning, coffee, coffeejar, cooking, cookrules, cookstores, cups, dishes, dishwasher, drinks, fishfingers, fridge, fries, frozenmealmodels, fruit, grill, hallcare, handwash, hob, hood, icecreammodels, items, kitchenstuff, laundry, laundrymodels, laundryprogramme, life, lifemodels, mailbox, mailboxbody, mess, microwave, miele, milk, movementstats, ovens, oventray, pan, pineapple, sausagemodels, sausages, sponge, statcount, stats, statspanel, tablesetting, tasks, toaster, toilet, toiletpaper, vacuum, waste
- **G14** (75): bestiary, bestiaryevents, bestiaryimages, bestiarymetadata, bestiarymodels, bestiaryphotos, bestiarystore, bestiaryworld, birdflock, birdmodel, birds, birdsong, butterflymodel, cat, cataffordances, catbinder, catbinderprop, catcards, catclimb, catexploration, catfigure, cathabitat, catlife, catnuzzle, catnuzzlepose, catphoto, catrest, chicken, chickenpiece, corvids, digging, duckbrain, duckfigure, duckhabitat, duckkiss, ducklife, duckmotion, ducks, duckscore, eggmodels, eggs, footprints, footprinttrail, ghostcat, hedgehogbrain, hedgehogs, hepcat, nest, outdoorcatbrain, outdoorcathunt, outdoorcatprey, outdoorcatroute, outdoorcats, paddock, paddockfeed, paddockgeo, paddockshelter, ponymodel, ponymotion, ponysound, riverdrift, riverdriftview, riverfish, riverfishfeed, riverfishmodel, riverfishschool, riverfishswim, riverfishsync, sandpitmodels, squirrelbrain, squirrelclimb, squirrellife, squirrels, squirrelsync
- **G15** (79): avatar, avatarage, avataraim, avatararmfix, avatarbeard, avatarbreath, avatarbrow, avatarbuild, avatarcarry, avatarchest, avatarcloth, avatarclothpicker, avatarcontour, avatarcue, avatarcurls, avatarear, avatarenv, avatareyes, avatarfabric, avatarface, avatarfacegender, avatarflyaway, avatarfootik, avatargaze, avatarglasses, avatargrip, avatarhairgloss, avatarhairline, avatarhand, avatarhit, avataridle, avatarjump, avatarknock, avatarlean, avatarlids, avatarlight, avatarlips, avatarlonghair, avatarmakeup, avatarmotion, avatarmouth, avatarnose, avataroutwear, avatarpattern, avatarphone, avatarpreview, avatarreach, avatarsculpt, avatarseam, avatarselfshadow, avatarselfview, avatarshadow, avatarshoes, avatarshorthair, avatarsideburn, avatarskin, avatarskinvar, avatarskirt, avatarsleep, avatarstairs, avatarsway, avatartalk, avatarteeth, avatartone, avatartrainers, avatartype, avatarwear, avatarweather, avatarwind, cloth, conversation, conversationwire, hand, mirror, playerportraits, reactpose, remote-pose, seatlegs, smallfigures
- **G16** (25): awaypresence, chat, chatfilter, choresync, cloud, doorsync, ghostbadge, ghostfar, ghostinterp, ghostprops, ghosts, greet, joinnotice, lifeshare, lifesync, mirrortyping, outbox, picnicclient, picnicwire, presence, remote, shareddropwire, sharedfishclient, thingshare, thingsync
- **G17** (92): arcadeview, billiardphysics, billiardrules, billiards, billiardscore, billiardsync, blocks, boardcatalog, boards, boule, bouleclient, boulephysics, boulerules, boulesync, cinemacurtains, cinemaplayer, cinemaposters, cinemasurface, clubhouse, clubhouseexit, clubhousefinish, clubhousefurnishings, clubhouseleds, clubhousematerials, clubhouseseats, clubhouseshelves, computerfurniture, computerhub, dancescore, djinput, djstate, escape, fishing, fishingmodel, fishquest, football, footballcredit, footballgeo, footballlife, footballmodel, footballphysics, footballwire, gameboards, gymapparatus, gymbodypose, gymeffort, gymefforthud, gymposewire, gympump, gymscore, huego, laptop, leaderboard, medalcatalog, medals, meteors, music, nes, nesboards, nestitles, nordicgym, nordicgymsign, outdoorgym, outdoorgymdecor, pingping, pingpingsurface, playroom, playroomcinema, playroomcues, playroomdevices, playroomdj, playroommusic, playroomphotos, playroomposters, playroomsound, popcorn, realgym20, respawn, roofpicnic, screens, screenshare, screenspill, screenwall, screenwallsurface, screenwire, snakearena, snakeview, sonos, tillydesk, toys, tvmedia, tvsound
- **G18** (27): ballflight, balloon, balloonbeer, balloongeo, binoculars, bow, bowflight, breaking, combat, combatcold, combatworld, harpoon, harpoonflight, hitmarker, nerf, paperball, rifle, saber, shark, sharkattack, sharkfigure, sharkhunt, sharkswim, spraycan, target, targetmove, targetscore
- **G19** (16): bikemotion, bikeride, bikemodel, car, carfinish, carlights, carmodel, carvariants, diveair, divelook, scootermotion, scooters, slidemovement, swim, turbo, vehicleshadow
- **G20** (12): christmas, fireworks, newyear, santa, santaconfig, santagiftconfig, santagifts, santalife, santasurface, santatv, santatvconfig, xmastree
- **G21** (5): crashlog, reportattachments, reportauthor, reportcapture, reportphoto
- **G22** (40): ao, bootstrap, ceilingbatchgate, changelog, contactshadow, detail, dialogclose.css, edgebackdrop, entranceplantbatch, garagelods, groundao, install, loadingstep, lod, lowmemory, main, merge, modelurl, occlusion, quality, qualitysetting, reflections, rendersurface, siteinstancebatch, sockets, startup, startupcache, startuprecovery, tightfrustum, timesync, todo, trigrid, vendor/, version, vertexcompile, viewlod, viewport, warmup, welcome, worldtime
- **G23** (31): chickenpiece.test.mjs, cookrules.test.mjs, doorsync.test.mjs, fishquest.test.mjs, footprinttrail.test.mjs, frameintervals, ghostfar.test.mjs, harpoonflight.test.mjs, heldcategory.test.mjs, hitchlog, inventory.test.mjs, lifeshare.test.mjs, longtasks, nes.test.mjs, outbox.test.mjs, outdoorcathunt.test.mjs, outdoorcatprey.test.mjs, outdoorcatroute.test.mjs, resourceprofile, riverdrift.test.mjs, riverfishfeed.test.mjs, riverflora.test.mjs, roomprobe, screenshare.test.mjs, sharkattack.test.mjs, swim.test.mjs, testmode, thingcontents.test.mjs, thingshare.test.mjs, thingsync.test.mjs, valleymist.test.mjs

## Verification

Compare the named entries once each with `git ls-tree --name-only 000568fc:src` ([000568fc](https://github.com/solwation/lunden-3d-apartment/commit/000568fc4d514102562250784fb91d66c75d6828)) and count the remaining entries without listing them; `shower-stream`, `fishingmodel` and `mirrortyping` are checked against the current tree instead. The original group LOC totals count newline characters in named top-level files and exclude the contents of the vendor directory. The editor, packaged-game and device checks are recorded in the behaviour table.
