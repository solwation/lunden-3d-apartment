# #2365 · Module audit of G06, G12, G15, G16, G19 and G21 (2026-12-06)

This audit covers every named entry of the six groups in the [module index](../../development/unreal-inventory.md#module-index) and the index's unnamed entries. For each named entry it records the web entry path, the Windows counterpart, its status and either evidence or an open implementation issue. It extends the earlier group-level [coverage](coverage.md) from 2026-12-04, which stays as it was.

- **Web revision:** [9f7c7c4a](https://github.com/solwation/lunden-3d-apartment/commit/9f7c7c4a) (`main`, 2026-12-06).
- **Windows build:** the published Windows 0.2.15 (`app-v0.2.15`, built from [a417cd3d](https://github.com/solwation/lunden-3d-apartment/commit/a417cd3d004fd31ea9f9075a52f68a2a6228699d)). Every delivery cited below is in that build, except the name-tag score and life from #2720 (`74964557`) and the landing feedback from #2719 (`1e881068`). Those two are on `main` and wait for the next release (#2825).
- **Status:** **D** means the behaviour is delivered in both clients. **D+O** means part is delivered and the rest has an open issue. **O** means it is not yet ported and has an open issue. **P** means a deliberate platform difference that needs no port: Unreal's engine does the job the web module works around.

## Method

1. **Web entry.** A static import walk from `src/bootstrap.js` and `src/main.js` (the page's only entry) gives the shortest import path to each entry that runs through named entries only. It counts literal `import` statements and literal `./x.js` strings (dynamic imports). The *Web entry* column shows that path. All 141 named entries and all 18 unnamed entries are reachable. Two report helpers, `reportattachments` and `reportauthor`, are imported only through an unnamed entry, so their path is shown as `(unnamed entry)`.
2. **Ordinary entry, played.** Headless Chromium opened `index.html` without test parameters and clicked **Spela online** on the start page. It waited for the game and saw the player dialog. It then opened the look dialog through the game's own open function (`openAvatarCustomizer`), so the preview that loads only on demand was requested as well. Every request the page made was recorded. All 159 entries (141 named, 18 unnamed) were requested and there were no page errors. Results: [entry-load.json](entry-load.json), script: [entry-load.cjs](entry-load.cjs). The script reads its entry list from a local file, which is not committed because that list contains the unnamed entries.
3. **Windows counterpart.** The builders in `tools/unreal-engine/python/`, the launcher bridges in `unreal/Launcher/` and the shared export closure (`tools/unreal-engine/sources.mjs`) were read against each module. So were the delivered issues' verification records. The avatar exporter's header (`tools/unreal-engine/avatar-parts.mjs`) lists which look features are carried as geometry and which are not carried.
4. **Issues.** Every row's open issue was confirmed open on 2026-12-06. Gaps without an issue became [#2835](https://github.com/solwation/lunden-3d-apartment/issues/2835) (coffee boost), [#2836](https://github.com/solwation/lunden-3d-apartment/issues/2836) (portraits in the top lists) and [#2837](https://github.com/solwation/lunden-3d-apartment/issues/2837) (the unnamed remainder). All three are linked under #2327.
5. **No new Unreal run.** Every D and D+O row cites an existing Windows verification of that path from the ordinary entry. No path that is claimed as delivered lacks evidence, so no hidden editor play-through was needed.

## Summary

| Group | Modules | D | D+O | O | P |
|---|---:|---:|---:|---:|---:|
| G06 | 5 | 3 | 2 | 0 | 0 |
| G12 | 14 | 0 | 11 | 3 | 0 |
| G15 | 77 | 5 | 28 | 41 | 3 |
| G16 | 24 | 8 | 6 | 9 | 1 |
| G19 | 16 | 1 | 7 | 7 | 1 |
| G21 | 5 | 0 | 1 | 4 | 0 |
| **All** | **141** | **17** | **55** | **64** | **5** |

## Modules

### G06

| Module | Web entry from `main` | Unreal counterpart | Status | Delivered (evidence) | Open issue | Note |
|---|---|---|---|---|---|---|
| `fall` | main → fall | `BP_LundenPlayer` fall, `BPC_LundenLanding` | D | [#2284](../2284/README.md), [#2293](../2293/README.md), [#2719](../2719/README.md) | — | free fall, life damage, blackout and landing feedback |
| `falldamage` | main → combat → falldamage | `BP_LundenPlayer` fall rule (`player-extensions.json`) | D | [#2284](../2284/README.md), [#2293](../2293/README.md) | — |  |
| `player` | main → player | `BP_LundenPlayer`, `BP_LundenPlayerController`, `IMC_LundenPlayer` | D+O | [#2284](../2284/README.md), [#2294](../2294/README.md), [#2300](../2300/README.md), [#2357](../2357/README.md), [#2358](../2358/README.md) | [#2702](https://github.com/solwation/lunden-3d-apartment/issues/2702), [#2703](https://github.com/solwation/lunden-3d-apartment/issues/2703), [#2706](https://github.com/solwation/lunden-3d-apartment/issues/2706), [#2708](https://github.com/solwation/lunden-3d-apartment/issues/2708) | walk, run, jump, crouch, stairs, collision; yard bicycle and surface swimming delivered; other vehicles, diving and height routes open |
| `rest` | main → rest | `BPC_LundenRest` | D+O | [#2300](../2300/README.md), [#2363](../2363/README.md) | [#2829](https://github.com/solwation/lunden-3d-apartment/issues/2829), [#2830](https://github.com/solwation/lunden-3d-apartment/issues/2830), [#2669](https://github.com/solwation/lunden-3d-apartment/issues/2669) | sit/lie, stand-up spot; prompts, rustle and long-seat body open |
| `stepsurface` | main → stepsurface | `BPC_LundenStepSurface` | D | [#2300](../2300/README.md) | — |  |

### G12

| Module | Web entry from `main` | Unreal counterpart | Status | Delivered (evidence) | Open issue | Note |
|---|---|---|---|---|---|---|
| `contents` | main → world → contents | cupboard contents in the shared export; `BPC_LundenHand` storage | D+O | [#2615](https://github.com/solwation/lunden-3d-apartment/issues/2615) | [#2809](https://github.com/solwation/lunden-3d-apartment/issues/2809), [#2814](https://github.com/solwation/lunden-3d-apartment/issues/2814) | pantry, plates and glasses delivered; fixed cupboard contents, fridge, freezer and drawers open |
| `customizer` | main → customizer | look menu (`Avatar/Looks/`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | look code and menu delivered; remaining editor fields |
| `drawing` | main → drawing | — | O | — | [#2637](https://github.com/solwation/lunden-3d-apartment/issues/2637) | drawing at the desk |
| `furnituregroups` | main → rearrange → furnituregroups | `BP_LundenFurnitureLayout` (seasonal export uses the bounds) | D+O | [#2339](../2339/README.md) | [#2647](https://github.com/solwation/lunden-3d-apartment/issues/2647) | first movable piece delivered; groups and wall anchors open |
| `groundplacement` | main → groundplacement | `BPC_LundenHand` indoor placement | D+O | [#2613](../2613/README.md) | [#2623](https://github.com/solwation/lunden-3d-apartment/issues/2623) | outdoor placement, preview and turning open |
| `heldcategory` | main → heldcategory | `BP_LundenPeer` (held thing is hidden, not shown in the hand) | O | — | [#2776](https://github.com/solwation/lunden-3d-apartment/issues/2776) | what other players see in a hand |
| `holdable` | main → holdable | `BPC_LundenHand`, `WBP_LundenInventory` | D+O | [#2613](../2613/README.md), [#2614](../2614/README.md), [#2619](../2619/README.md) | [#2714](https://github.com/solwation/lunden-3d-apartment/issues/2714), [#2713](https://github.com/solwation/lunden-3d-apartment/issues/2713) | one thing and five places delivered; toys, tools and the shared flashlight open |
| `materialcatalog` | main → materialcatalog | `FurnitureEdit.cs`, `BP_LundenFurnitureLayout` | D+O | [#2339](../2339/README.md) | [#2648](https://github.com/solwation/lunden-3d-apartment/issues/2648) | bedroom rug fabric delivered; remaining fabrics open |
| `posterdesigns` | main → playroom → playroomposters → posterdesigns | — | O | — | [#2675](https://github.com/solwation/lunden-3d-apartment/issues/2675) | playhouse poster motifs |
| `posterlayout` | main → furniture → screenspill → posterlayout | static placement in the shared export | D+O | [#2289](../2289/README.md) | [#2675](https://github.com/solwation/lunden-3d-apartment/issues/2675), [#2676](https://github.com/solwation/lunden-3d-apartment/issues/2676) | static furnishing exported; drawn motifs, neon and lamps open |
| `posters` | main → posters | `BPC_LundenDrawings`, `DrawingBridge.cs` | D+O | [#2340](../2340/README.md) | [#2637](https://github.com/solwation/lunden-3d-apartment/issues/2637), [#2638](https://github.com/solwation/lunden-3d-apartment/issues/2638) | shared wall and ceiling drawings shown; hanging, editing, removing and fridge display open |
| `rearrange` | main → rearrange | `BP_LundenFurnitureLayout`, `FurnitureLayoutBridge.cs` | D+O | [#2339](../2339/README.md) | [#2647](https://github.com/solwation/lunden-3d-apartment/issues/2647), [#2649](https://github.com/solwation/lunden-3d-apartment/issues/2649) | first movable piece delivered; more furniture and signed reopen open |
| `thingcontents` | main → thingcontents | `BPC_LundenSharedThings` row data | D+O | [#2615](https://github.com/solwation/lunden-3d-apartment/issues/2615), [#2616](../2616/README.md) | [#2774](https://github.com/solwation/lunden-3d-apartment/issues/2774), [#2775](https://github.com/solwation/lunden-3d-apartment/issues/2775) | fruit bites and coffee contents open |
| `things` | main → things | `BPC_LundenSharedThings`, `ThingSpace.cs` | D+O | [#2616](../2616/README.md) | [#2773](https://github.com/solwation/lunden-3d-apartment/issues/2773), [#2774](https://github.com/solwation/lunden-3d-apartment/issues/2774), [#2775](https://github.com/solwation/lunden-3d-apartment/issues/2775), [#2781](https://github.com/solwation/lunden-3d-apartment/issues/2781) | remote, ball, flashlight and fruit shared; live three-client test and further things open |

### G15

| Module | Web entry from `main` | Unreal counterpart | Status | Delivered (evidence) | Open issue | Note |
|---|---|---|---|---|---|---|
| `avatar` | main → ghosts → avatar | `BP_LundenAvatar`, `ABP_LundenAvatar`, look pieces | D+O | [#2290](../2290/README.md), [#2291](../2291/README.md) | [#2669](https://github.com/solwation/lunden-3d-apartment/issues/2669), [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670), [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671), [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | skeleton, walk, crouch, sit, look codes delivered |
| `avatarage` | main → ghosts → avatar → avatarage | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | age |
| `avataraim` | main → ghosts → avataraim | — | O | — | [#2715](https://github.com/solwation/lunden-3d-apartment/issues/2715) | aiming pose |
| `avatararmfix` | main → ghosts → avatar → avatararmfix | — | O | — | [#2669](https://github.com/solwation/lunden-3d-apartment/issues/2669) | shoulder corrective in motion |
| `avatarbeard` | main → ghosts → avatar → avatarbeard | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | beard geometry |
| `avatarbreath` | main → paddock → avatarbreath | — | O | — | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | cold breath and flushed face |
| `avatarbrow` | main → ghosts → avatar → avatarbrow | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | brow geometry |
| `avatarbuild` | main → ghosts → avatar → avatarbuild | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | body build |
| `avatarcarry` | main → ghosts → avatarcarry | — | O | — | [#2776](https://github.com/solwation/lunden-3d-apartment/issues/2776), [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | carry pose for held things |
| `avatarchest` | main → ghosts → avatar → avatarchest | — | O | — | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | visible breathing |
| `avatarcloth` | main → ghosts → avatar → avatarcloth | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | cloth folds |
| `avatarcontour` | main → ghosts → avatar → avatarcontour | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | head silhouette; face sliders not carried |
| `avatarcue` | main → ghosts → avatarcue | — | O | — | [#2682](https://github.com/solwation/lunden-3d-apartment/issues/2682) | billiard cue pose |
| `avatarcurls` | main → ghosts → avatar → avatarcurls | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | curly hair geometry |
| `avatarear` | main → ghosts → avatar → avatarear | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | ear geometry |
| `avatarenv` | main → ghosts → avatar → avatarenv | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | metal and glass reflections |
| `avatareyes` | main → ghosts → avatar → avatareyes | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | wet eyes |
| `avatarfabric` | main → ghosts → avatar → avatarfabric | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | fabric finish |
| `avatarface` | main → ghosts → avatarface | — | O | — | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | facial expressions |
| `avatarfacegender` | main → ghosts → avatar → avatarfacegender | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | gendered face form |
| `avatarflyaway` | main → ghosts → avatar → avatarflyaway | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | flyaway hairs |
| `avatarfootik` | main → ghosts → avatar → avatarfootik | — | O | — | [#2669](https://github.com/solwation/lunden-3d-apartment/issues/2669) | feet on the real ground |
| `avatargaze` | main → ghosts → avatargaze | — | O | — | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | blinking and gaze |
| `avatarglasses` | main → ghosts → avatar → avatarglasses | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | glasses frames; clear lenses not carried |
| `avatargrip` | main → ghosts → avatargrip | — | O | — | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | fingers round held things |
| `avatarhairgloss` | main → ghosts → avatar → avatarhairgloss | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | hair gloss |
| `avatarhairline` | main → ghosts → avatar → avatarhairline | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | hairline geometry |
| `avatarhand` | main → ghosts → avatar → avatarhand | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | hand forms; finger poses not carried |
| `avatarhit` | main → ghosts → avatarhit | hit boxes in `avatar-contract.json` | D+O | [#2290](../2290/README.md), [#2293](../2293/README.md) | [#2715](https://github.com/solwation/lunden-3d-apartment/issues/2715) | flinch on a hit open |
| `avataridle` | main → ghosts → avatar → avataridle | `ABP_LundenAvatar` (`MM_Idle`) | D+O | [#2290](../2290/README.md) | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | living rest details open |
| `avatarjump` | main → ghosts → avatarjump | `ABP_LundenAvatar` (`MM_Jump`) | D | [#2290](../2290/README.md) | — |  |
| `avatarknock` | main → ghosts → avatarknock | — | O | — | [#2715](https://github.com/solwation/lunden-3d-apartment/issues/2715) | knockout seen by onlookers |
| `avatarlean` | main → ghosts → avatar → avatarlean | `build_avatar_rig.py` crouch and turn lean | D+O | [#2290](../2290/README.md) | [#2669](https://github.com/solwation/lunden-3d-apartment/issues/2669) | head lead and curve lean open |
| `avatarlids` | main → ghosts → avatar → avatarlids | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | lid and iris geometry |
| `avatarlight` | main → avatarlight | Unreal lights the figure with the scene lights | P | [#2290](../2290/README.md) | — | web light-probe workaround for unshadowed figures |
| `avatarlips` | main → ghosts → avatar → avatarlips | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | lip geometry |
| `avatarlonghair` | main → ghosts → avatar → avatarlonghair | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | long hair geometry; hair length not carried |
| `avatarmakeup` | main → ghosts → avatar → avatarmakeup | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | make-up |
| `avatarmotion` | main → ghosts → avatarmotion | `ABP_LundenAvatar` (Mannequin walk and run) | D | [#2290](../2290/README.md) | — |  |
| `avatarmouth` | main → ghosts → avatarmouth | — | O | — | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | drink, bite and toast moves |
| `avatarnose` | main → ghosts → avatar → avatarnose | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | nose geometry; nose sliders not carried |
| `avataroutwear` | main → customizer → avataroutwear | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | outer layer geometry |
| `avatarpattern` | main → ghosts → avatar → avatarpattern | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | fabric patterns |
| `avatarphone` | main → ghosts → avatarphone | — | O | — | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | phone in the hand while typing or away |
| `avatarpreview` | main → customizer → avatarpreview | mirror and look menu preview | D | [#2291](../2291/README.md) | — |  |
| `avatarreach` | main → ghosts → avatarreach | — | O | — | [#2776](https://github.com/solwation/lunden-3d-apartment/issues/2776) | reach for a door or thing |
| `avatarsculpt` | main → ghosts → avatar → avatarsculpt | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | sculpted face forms |
| `avatarseam` | main → ghosts → avatar → avatarseam | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | seam details |
| `avatarselfshadow` | main → ghosts → avatar → avatarselfshadow | Unreal casts the figure's own shadow | P | [#2290](../2290/README.md) | — | web analytic self-shadow |
| `avatarselfview` | main → ghosts → avatarselfview | — | O | — | [#2669](https://github.com/solwation/lunden-3d-apartment/issues/2669) | own body in view |
| `avatarshadow` | main → ghosts → avatarshadow | Unreal casts the figure's own shadow | P | [#2290](../2290/README.md) | — | web blob contact shadow |
| `avatarshoes` | main → ghosts → avatar → avatarshoes | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | shoe models |
| `avatarshorthair` | main → ghosts → avatar → avatarshorthair | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | short hair and bun geometry |
| `avatarsideburn` | main → ghosts → avatar → avatarbeard → avatarsideburn | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | sideburn geometry |
| `avatarskin` | main → ghosts → avatar → avatarskin | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | living skin |
| `avatarskinvar` | main → ghosts → avatar → avatarskinvar | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | freckles and marks |
| `avatarskirt` | main → customizer → avatarskirt | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | skirt and dress geometry |
| `avatarsleep` | main → ghosts → avatarsleep | `AS_LundenLie` | D+O | [#2363](../2363/README.md) | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | lying pose delivered; sleep details open |
| `avatarstairs` | main → world → avatarstairs | — | O | — | [#2669](https://github.com/solwation/lunden-3d-apartment/issues/2669) | stair gait |
| `avatarsway` | main → ghosts → avatar → avatarsway | — | O | — | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | secondary hair and hem motion |
| `avatartalk` | main → ghosts → avatar → avatartalk | — | O | — | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | talking gestures |
| `avatarteeth` | main → ghosts → avatar → avatarteeth | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | teeth and mouth cavity |
| `avatartone` | main → ghosts → avatar → avatartone | not carried: the web shapes it in its avatar shader (`avatar-parts.mjs` header) | O | — | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | skin undertones |
| `avatartrainers` | main → ghosts → avatar → avatartrainers | web geometry carried in the look pieces (`SKM_LundenWebAvatar`, `build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2670](https://github.com/solwation/lunden-3d-apartment/issues/2670) | trainer details |
| `avatartype` | main → ghosts → avatartype | — | O | — | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | typing pose seen by others |
| `avatarweather` | main → avatarweather | — | O | — | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | wet and snowy hair and clothes |
| `avatarwind` | main → ghosts → avatar → avatarwind | — | O | — | [#2671](https://github.com/solwation/lunden-3d-apartment/issues/2671) | wind in hair and hem |
| `cloth` | main → cloth | — | O | — | [#2652](https://github.com/solwation/lunden-3d-apartment/issues/2652) | the dishcloth by the kitchen sink (grouped in G15 by file name) |
| `conversation` | main → conversation | — | O | — | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | fixed conversation lines |
| `conversationwire` | main → conversation → conversationwire | — | O | — | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | conversation wire |
| `hand` | main → hand | `BPC_LundenHand` | D+O | [#2619](../2619/README.md) | [#2823](https://github.com/solwation/lunden-3d-apartment/issues/2823), [#2821](https://github.com/solwation/lunden-3d-apartment/issues/2821) | holding delivered; other hand moves and colours open |
| `mirror` | main → furniture → mirror | mirror actor (`build_avatar_looks.py`) | D+O | [#2291](../2291/README.md) | [#2536](https://github.com/solwation/lunden-3d-apartment/issues/2536), [#2770](https://github.com/solwation/lunden-3d-apartment/issues/2770) | mirror delivered; pixel and living-room mirror bugs open |
| `playerportraits` | main → playerportraits | `WBP_LundenBoards` shows names without portraits | O | [#2343](../2343/README.md) | [#2836](https://github.com/solwation/lunden-3d-apartment/issues/2836) | portraits in the top lists |
| `reactpose` | main → remote-pose → reactpose | — | O | — | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | cinema reactions |
| `remote-pose` | main → remote-pose | `BP_LundenPeer` pose wire | D | [#2292](../2292/README.md), [#2293](../2293/README.md) | — | seat fit for remote poses |
| `seatlegs` | main → ghosts → seatlegs | `AS_LundenSit` | D+O | [#2290](../2290/README.md) | [#2669](https://github.com/solwation/lunden-3d-apartment/issues/2669) | legs from the real seat height open |
| `smallfigures` | main → furniture → smallfigures | static figurines in the shared export | D | [#2289](../2289/README.md) | — |  |

### G16

| Module | Web entry from `main` | Unreal counterpart | Status | Delivered (evidence) | Open issue | Note |
|---|---|---|---|---|---|---|
| `awaypresence` | main → ghosts → awaypresence | `BP_LundenPeer` away state, `PlayerRoom.cs` | D | [#2292](../2292/README.md), [#2720](../2720/README.md) | — |  |
| `chat` | main → chat | `WBP_LundenSharedChat` | D | [#2293](../2293/README.md) | — |  |
| `chatfilter` | main → chat → chatfilter | room filter (`cloudflare/players.js`) | D | [#2293](../2293/README.md) | — |  |
| `choresync` | main → choresync | — | O | — | [#2646](https://github.com/solwation/lunden-3d-apartment/issues/2646) | shared chore goals |
| `cloud` | main → cloud | `DrawingBridge.cs`, `BoardsBridge.cs`, `FurnitureLayoutBridge.cs` | D+O | [#2340](../2340/README.md), [#2343](../2343/README.md), [#2339](../2339/README.md) | [#2637](https://github.com/solwation/lunden-3d-apartment/issues/2637) | reading drawings, boards and layouts delivered; writing drawings open |
| `doorsync` | main → doorsync | `BP_LundenSharedDoorListener` | D | [#2293](../2293/README.md) | — |  |
| `ghostbadge` | main → ghosts → ghostbadge | `BP_LundenPeer` name tag | D+O | [#2292](../2292/README.md), [#2720](../2720/README.md) | [#2826](https://github.com/solwation/lunden-3d-apartment/issues/2826) | name, score and life delivered; dark plate open |
| `ghostfar` | main → ghosts → ghostfar | Unreal level of detail | P | [#2292](../2292/README.md) | — | web far-figure merge for draw calls |
| `ghostinterp` | main → ghosts → ghostinterp | `BP_LundenPeer` interpolation (`build_network_peers.py`) | D | [#2292](../2292/README.md) | — |  |
| `ghostprops` | main → fishing → ghostprops | — | O | — | [#2776](https://github.com/solwation/lunden-3d-apartment/issues/2776), [#2715](https://github.com/solwation/lunden-3d-apartment/issues/2715) | things and tools in other players' hands |
| `ghosts` | main → ghosts | `BPC_LundenNetworkPeers`, `BP_LundenPeer` | D+O | [#2292](../2292/README.md), [#2293](../2293/README.md), [#2720](../2720/README.md) | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672), [#2704](https://github.com/solwation/lunden-3d-apartment/issues/2704), [#2707](https://github.com/solwation/lunden-3d-apartment/issues/2707) | presence, movement, life and tags delivered; gestures, vehicle and swim poses open |
| `greet` | main → greet | — | O | — | [#2672](https://github.com/solwation/lunden-3d-apartment/issues/2672) | greeting between players |
| `joinnotice` | main → ghosts → joinnotice | room notices (`build_room_notices.py`, `RoomNotices.cs`) | D | [#2365](README.md) | — |  |
| `lifeshare` | main → lifeshare | — | O | — | [#2650](https://github.com/solwation/lunden-3d-apartment/issues/2650), [#2652](https://github.com/solwation/lunden-3d-apartment/issues/2652), [#2651](https://github.com/solwation/lunden-3d-apartment/issues/2651), [#2653](https://github.com/solwation/lunden-3d-apartment/issues/2653) | shared life-simulation state |
| `lifesync` | main → lifeshare → lifesync | — | O | — | [#2650](https://github.com/solwation/lunden-3d-apartment/issues/2650), [#2652](https://github.com/solwation/lunden-3d-apartment/issues/2652) | shared life-simulation wire |
| `outbox` | main → ghosts → outbox | launcher bridge send queue (`SharedRoom.cs`) | D | [#2292](../2292/README.md) | — |  |
| `picnicclient` | main → picnicclient | — | O | — | [#2700](https://github.com/solwation/lunden-3d-apartment/issues/2700) |  |
| `picnicwire` | main → picnicclient → picnicwire | — | O | — | [#2700](https://github.com/solwation/lunden-3d-apartment/issues/2700) |  |
| `presence` | main → presence | in-game player count | D | [#2333](../2333/README.md) | — |  |
| `remote` | main → remote | TV remote as a held and shared thing | D+O | [#2613](../2613/README.md), [#2616](../2616/README.md) | [#2687](https://github.com/solwation/lunden-3d-apartment/issues/2687) | buttons and channels open |
| `shareddropwire` | main → sharedfishclient → shareddropwire | — | O | — | [#2698](https://github.com/solwation/lunden-3d-apartment/issues/2698) | shared catch |
| `sharedfishclient` | main → sharedfishclient | — | O | — | [#2698](https://github.com/solwation/lunden-3d-apartment/issues/2698) | shared catch |
| `thingshare` | main → thingshare | `BPC_LundenSharedThings`, `ThingSpace.cs` | D+O | [#2616](../2616/README.md) | [#2773](https://github.com/solwation/lunden-3d-apartment/issues/2773), [#2775](https://github.com/solwation/lunden-3d-apartment/issues/2775), [#2781](https://github.com/solwation/lunden-3d-apartment/issues/2781) |  |
| `thingsync` | main → thingshare → thingsync | `BPC_LundenSharedThings`, `ThingSpace.cs` | D+O | [#2616](../2616/README.md) | [#2773](https://github.com/solwation/lunden-3d-apartment/issues/2773), [#2781](https://github.com/solwation/lunden-3d-apartment/issues/2781) |  |

### G19

| Module | Web entry from `main` | Unreal counterpart | Status | Delivered (evidence) | Open issue | Note |
|---|---|---|---|---|---|---|
| `bikemotion` | main → player → bikemotion | yard bicycle (`yard_bicycle_ride.py`) | D+O | [#2357](../2357/README.md) | [#2702](https://github.com/solwation/lunden-3d-apartment/issues/2702) | other bicycles open |
| `bikeride` | main → player → bikeride | yard bicycle (`yard_bicycle_ride.py`) | D+O | [#2357](../2357/README.md) | [#2702](https://github.com/solwation/lunden-3d-apartment/issues/2702), [#2704](https://github.com/solwation/lunden-3d-apartment/issues/2704) | pedals and remote riding pose open |
| `bikeshader` | main → garage → bikeshader | parked bicycles as scenery | D+O | [#2357](../2357/README.md) | [#2702](https://github.com/solwation/lunden-3d-apartment/issues/2702) | moving wheels and pedals open |
| `car` | main → car | parked cars as scenery | D+O | [#2374](../2374/README.md) | [#2703](https://github.com/solwation/lunden-3d-apartment/issues/2703), [#2704](https://github.com/solwation/lunden-3d-apartment/issues/2704) | driving and traffic open |
| `carfinish` | main → viewlod → carfinish | parked car paint | D+O | [#2374](../2374/README.md) | [#2798](https://github.com/solwation/lunden-3d-apartment/issues/2798), [#2792](https://github.com/solwation/lunden-3d-apartment/issues/2792) | wet and frosted cars open |
| `carlights` | main → car → carlights | — | O | — | [#2704](https://github.com/solwation/lunden-3d-apartment/issues/2704) | lights of the moving car |
| `carmodel` | main → car → carmodel | parked car models in the shared export | D+O | [#2374](../2374/README.md) | [#2703](https://github.com/solwation/lunden-3d-apartment/issues/2703) | driving open |
| `carvariants` | main → viewlod → carvariants | parked car body types in the shared export | D | [#2374](../2374/README.md) | — |  |
| `diveair` | main → diveair | — | O | — | [#2706](https://github.com/solwation/lunden-3d-apartment/issues/2706) |  |
| `divelook` | main → divelook | — | O | — | [#2706](https://github.com/solwation/lunden-3d-apartment/issues/2706) |  |
| `scootermotion` | main → scootermotion | — | O | — | [#2703](https://github.com/solwation/lunden-3d-apartment/issues/2703) |  |
| `scooters` | main → scooters | — | O | — | [#2703](https://github.com/solwation/lunden-3d-apartment/issues/2703) |  |
| `slidemovement` | main → slidemovement | — | O | — | [#2708](https://github.com/solwation/lunden-3d-apartment/issues/2708) | guided travel on ladder, deck and chute |
| `swim` | main → swim | surface swimming (`river_swim.py`) | D+O | [#2358](../2358/README.md) | [#2706](https://github.com/solwation/lunden-3d-apartment/issues/2706), [#2707](https://github.com/solwation/lunden-3d-apartment/issues/2707) | diving and remote swim poses open |
| `turbo` | main → turbo | — | O | — | [#2835](https://github.com/solwation/lunden-3d-apartment/issues/2835) | coffee boost after several cups |
| `vehicleshadow` | main → car → vehicleshadow | Unreal casts the vehicles' own shadows | P | [#2374](../2374/README.md) | — | web contact-shadow pools |

### G21

| Module | Web entry from `main` | Unreal counterpart | Status | Delivered (evidence) | Open issue | Note |
|---|---|---|---|---|---|---|
| `crashlog` | main → crashlog | Worker `unreal-windows` contract | D+O | [#2360](../2360/README.md) | [#2711](https://github.com/solwation/lunden-3d-apartment/issues/2711) | receiving contract delivered; Windows sender open |
| `reportattachments` | main → (unnamed entry) → reportattachments | — | O | — | [#2712](https://github.com/solwation/lunden-3d-apartment/issues/2712) |  |
| `reportauthor` | main → (unnamed entry) → reportauthor | — | O | — | [#2712](https://github.com/solwation/lunden-3d-apartment/issues/2712) |  |
| `reportcapture` | main → reportcapture | — | O | — | [#2712](https://github.com/solwation/lunden-3d-apartment/issues/2712) |  |
| `reportphoto` | main → reportcapture → reportphoto | — | O | — | [#2712](https://github.com/solwation/lunden-3d-apartment/issues/2712) |  |

## Unnamed entries

The index has 18 unnamed entries. Two were added after the index's baseline and are now named in it. One is `shower-stream` (G07), delivered through the shared export in #2332. The other is `fishingmodel` (G17), delivered in the local fishing from #2355. The other 16 are intentionally undisclosed. Following #2247 they are counted but not named. The local check found the following:

| Undisclosed entries | Count | Where |
|---|---:|---|
| Reachable from the ordinary entry and requested after **Spela online** | 16 | [entry-load.json](entry-load.json) |
| Delivered in both clients | 0 | — |
| Covered by existing open issues | 9 | #2672, #2708, #2712, #2714, #2715 |
| Collected in a new neutral issue | 7 | [#2837](https://github.com/solwation/lunden-3d-apartment/issues/2837) |

## Notes

- `cloth` is the kitchen dishcloth. It sits in G15 only because of its file name, and it is tracked with cleaning in #2652.
- `remote` is the TV remote, not the remote players. Carrying it and sharing it are delivered. Its buttons are tracked in #2687.
- The five P rows (`avatarlight`, `avatarshadow`, `avatarselfshadow`, `ghostfar`, `vehicleshadow`) are web render workarounds that the engine's own lighting, shadows and LOD replace. This matches the platform differences recorded in the inventory.
- [#2826](https://github.com/solwation/lunden-3d-apartment/issues/2826) (dark plate behind the name tag) says *Del av #2365 och #2327* in its body. It is a visual-parity remainder of the name tag and is listed here as the open issue for `ghostbadge`.
