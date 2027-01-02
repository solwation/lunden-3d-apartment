# Agent instructions

Read [CLAUDE.md](CLAUDE.md) before working in this repository. It contains the shared workflow,
verification requirements (including saved result images embedded in an issue comment before closing)
and the requirement to carry relevant improvements over to the public
[downstream project](https://github.com/solwation/kvarteret-lunden) without personal content,
gameplay or Cloudflare integrations. Unreal targets Windows only (#3420). Linux players use
the web version. Older issues mentioning Linux do not require a Linux port or release. Web changes in groups ported to the Windows Unreal version are
carried into Unreal or a linked porting issue under CLAUDE.md "Carry web changes into Unreal" (#2304; original only).

## Queue priority

All `solwation/kvarteret-lunden` issues have `priority: low` unless the user gives a later
explicit exception (user, 2026-11-04). Startable original issues always come first;
original priorities order original work normally, while public low-priority work is
oldest first. Already active work may finish. See [CLAUDE.md](CLAUDE.md) and
[the local orchestra policy](.orchestra/project.md) for correction and selection rules.

When neither Lunden repository has a startable issue, the orchestra always has
permission to help with [Realism Foundry 3D issues](https://github.com/solwation/realism-foundry-3d/issues)
without asking again. Follow the [Foundry queue rule](.orchestra/project.md#helping-foundry).

## Shared orchestra and issue workflow

For issue labels/state, follow [.orchestra/shared/ISSUE-WORKFLOW.md](.orchestra/shared/ISSUE-WORKFLOW.md),
the canonical guide from github-dashboard. Finished handoffs use `integration-ready`,
retain their documented integration owner and consume no active slot; only that owner
or integrator resumes them. See the [handoff policy](.orchestra/project.md#integration-handoffs).
Across both repositories, an agent claims one issue when its work starts. Leave planned
work and independent siblings available under the [claim rules](.orchestra/project.md#claim-only-work-starting-now).
For chat change requests, create/reuse the matching issue and follow
[chat intake](.orchestra/shared/ORCHESTRA.md#turn-chat-requests-into-work) and the
[local intake mode](.orchestra/project.md#scope-queue-and-ownership). When the agent
creates/adds a work issue and no orchestra is active, start the same queue session
as `/orkester`, including after an idle watch ends; otherwise route intake to the
active conductor. An explicit `/orkester` starts or resumes a conductor on the
current computer, even when other computers already run the same queues. Each
conductor selects eligible unclaimed work under the shared priority and ownership
rules, using the capabilities of its computer. Explicit scope, a single-task/pass
request, deferral or stop takes precedence. "Create an issue" alone is not deferral.
Read [.orchestra/project.md](.orchestra/project.md) and its shared core/coordination files.
Reading these files alone starts no work; this rule acts within an active agent
session and installs no external issue listener that starts a new agent.
The core is maintained in [dirigenten-och-orkestern](https://github.com/solwation/dirigenten-och-orkestern).

## Realism Foundry 3D

> **Shared models live in Realism Foundry 3D.** Every new reusable 3D model,
> material, animal or person is built there first, never in this project, even if
> only this project needs it. Before building or improving one, read
> [One shared model per thing](https://github.com/solwation/realism-foundry-3d/blob/main/DOWNSTREAM.md#one-shared-model-per-thing).
> Merge this project's version with the shared one and improve that. Never create
> a parallel or simplified model. Then use the shared one here. Placing, motion,
> sound, light, text, brands and data stay in this project.

### Improve models in Foundry, never here

The user's rule (2027-01-01, #3516): new models are made in Foundry first, and **every improvement of a model
is made there too**. This project helps improve Foundry's models all the time. It applies to the web and to Unreal.

| In Foundry, always | In this project |
| --- | --- |
| New furniture, objects, plants, animals, people, clothes, hair, materials and textures | Personal adaptations, such as Olof's own face map, and names |
| Shape, proportions, fit, seams, detail, detail levels and build cost | Choices, colours and measurements passed as the model's options |
| Skinning, how a body bends and reaches, how a hand grips, how cloth lies | Where a thing stands, the game's motion data and rules |
| Corrections of anything wrong with a shared model | Scene light, wetness, fading, sound, text and brands, and the export to Unreal |

- **Something is missing or looks wrong in a shared model:** file the issue in
  [Foundry](https://github.com/solwation/realism-foundry-3d/issues), make the change there under its own rules, and take
  the release. Keep what this project had until then. Link the two issues.
- **These are local improvements too:** editing the synced files or a generated bundle, a wrapper that reshapes, an extra
  mesh or shader that covers a flaw, and a better version built only for Unreal.
- **A wish for a new piece of furniture** is two steps: the model in Foundry, then placing it here. Say so on the issue.
- **A model this project already had** moves to Foundry through its own issue. Improve it in that move, not here.
  A fault that stops the game may be fixed here at once, with a Foundry issue for the lasting fix.
- **Unsure?** If another project could want it, it belongs in Foundry.

`node --test tools/foundry-only.test.mjs` fails when a synced file has been edited or a new file starts using Foundry's
code without a reason in its list. CI also rebuilds the bundles. It cannot see a new model built from scratch here, so the reviewer checks the rest against the table before delivery.

At startup, resume, before touching a shared asset and on a stable release notification,
check [DOWNSTREAM.md](https://github.com/solwation/realism-foundry-3d/blob/main/DOWNSTREAM.md)
and the latest official stable release. Review its provenance, code, license and host impact.
Use one issue per update or reuse the pending adoption issue.
Compare the installed modules with the release’s models.json as described in DOWNSTREAM.md.
Skip releases that change none of them. Adopt relevant compatible releases promptly after checks pass.
Use the reviewed tag and Node 24 with Foundry's
`tools/sync.js` and verify the host lock. For initial selection follow
[UPSTREAM.md](https://github.com/solwation/realism-foundry-3d/blob/main/UPSTREAM.md).
Read the selections and SHA-256 hashes from `src/realism-foundry-3d/foundry.lock.json`.
The first import uses v0.3.0 (`2ff78676fdfa09a243cc5191b5d408a29d7db64e`).
From a trusted clone at the target release run `node tools/sync.js verify "$HOST"`,
then `node tools/sync.js check "$HOST" "$tag"`. Follow DOWNSTREAM on exit 3.
After updating, verify the entire snapshot including its MIT license again.
Retain private measurements, scene bindings, textures and gameplay in this host.

- `mannequin` (#3428) supplies `body-shape.js` and `foot-contact.js` to
  `src/avatarbuild.js` and `src/avatarfootik.js`. Keep local `AVATAR_BODY_SHAPE`,
  `AVATAR_BUILD`, `AVATAR_FOOT_IK`, skeleton and gait. Compare mirror, stairs and
  slopes using the [offline Chromium check](docs/verification/3428/README.md).
  Run `node --test tools/{avatarbuild,avatarfootik,avatarbody}test.mjs`,
  `node tools/unreal-engine/avatar-contract.mjs --check` and
  `node tools/unreal-engine/avatar-parts.mjs --check`. Check Windows if exports change.
- For `mug` (#3429), trace `src/cups.js` and `tools/unreal-engine/export-coffee.js`.
  Run `bash tools/build-mug.sh --check` and `node --test tools/mugtest.mjs`.
  Repeat the kitchen views and offline checks in `docs/verification/3429/README.md`.
  The gloss is a strip on the second UV channel (`glaze.js`). `tools/unreal-engine/even-glaze.js` carries it to Windows
  as one value; run `node --test tools/unreal-engine/tests/even-glaze.test.mjs`.
- For `bottle` (#3438), trace `src/bottles.js`, `src/furniture.js` and
  `tools/unreal-engine/export-home-things.js`. Run `node --test tools/bottlegeometrytest.mjs`,
  `tools/bottletest.html` and the room, interaction and export checks in
  `docs/verification/3438/README.md`.
- For `loftBed` (#3451), rebuild with `bash tools/build-loft-bed.sh` and check
  with `bash tools/build-loft-bed.sh --check`. Trace `src/loftbed.js`, `src/bedcare.js`
  and `src/materialcatalog.js`. Repeat the saved-variant, cup, bedding and room
  checks in [the verification notes](docs/verification/3451/README.md).
- For `curtain` (#3522), trace `LacePanel` in `src/curtains.js` and `CURTAINS` in `src/config.js`. Rebuild with
  `bash tools/build-curtain.sh`, run `node --test tools/curtainwindtest.mjs` and repeat the
  [room views](docs/verification/3522/README.md), close to the window too.
- For `chest` (#3524), trace `kullen` in `src/furniture.js`. Rebuild with `bash tools/build-chest.sh`, open both
  drawers and repeat the [room views](docs/verification/3524/README.md).
- For `cabinet` (#3564), trace `oakCabinet` in `src/furniture.js` and the `cabinet` options in `src/config.js`. Rebuild with
  `bash tools/build-cabinet.sh`, then run `tools/storage3481browser.cjs … new`.
- For `bookcase`, `desk` and `deskChair` (#3543, #3544), trace `laiva`, `plaindesk` and `deskchair` in `src/furniture.js`. Rebuild with
  `bash tools/build-bookcase.sh`, `build-desk.sh` and `build-desk-chair.sh`, then run `tools/storage3481browser.cjs … new`.
- For `duck` (#3554), trace `src/duckfigure.js` (the only place that turns behaviour into Foundry's movements), `src/ducks.js`,
  `src/bestiarymodels.js` and `tools/unreal-engine/export-river-ducks.js`. Rebuild with `bash tools/build-foundry.sh duck`, run
  `node --test tools/duckfiguretest.mjs` and repeat the [river views](docs/verification/3554/README.md).
- For `wardrobe` (#3510), only the clothes on hangers (`hangers.js`) are used here. Trace `garment` in `src/stuff.js`, its
  rods in `src/world.js` and `src/closet.js`, and `hallWardrobe` in `src/contents.js`. Rebuild with `bash tools/build-hangers.sh`, run `tools/hangtest.html` and repeat
  the [room views](docs/verification/3510/README.md).
- For `winter` (#3444), trace `src/xmastree.js`, `src/christmas.js` and
  `tools/unreal-engine/export-instances.js`. Run `bash tools/build-winter.sh`, then
  `node --test tools/xmastreetest.mjs` and `tools/christmastest.html`. If the crown changed,
  choose a new `XMAS_TREE.tree.seed` that keeps the tips within the tested 5 cm wall tolerance and repeat the
  [room views](docs/verification/3444/README.md). Halos, lamp, season and placement stay here.
- `voicePlayer` and `voices` (#3588) supply Swedish recordings, ranges and playback. Trace
  `src/avatarvoice.js`, `src/voiceplay.js`, `src/greet.js` and `src/nest.js`. Keep the voice slots
  and packing stable for saved accounts. Local speaker lines are in `data/voices`. Run
  `node --test tools/{avatarvoice,nestvoice}.test.mjs tools/olofnametest.mjs cloudflare/accounts.test.mjs`
  and the [mirror and speaker browser checks](docs/verification/3588/README.md).
- `tree` (#3585) grows the site's maples, lindens, oaks, birches and cherries and (#3586) its weeping trees and shrubs. Trace `SITE_TREES` in `src/config.js`, `src/treegrow.js` (one tree
  per species, in a worker), `src/sitetrees.js` (places, months, levels) and `tools/unreal-engine/export-trees.js`. If a shape changed, measure `reach`
  again. Run `node --test tools/treeformtest.mjs tools/squirrelclimbtest.mjs`, `node tools/unreal-engine/tests/vegetation-look.test.mjs <export>` and
  `python3 tools/unreal-engine/tests/vegetation_material_test.py`, and compare with the pictures of [the trees](docs/verification/3585/README.md)
  and [the shrubs](docs/verification/3586/README.md).
- `hair` (#3470, #3518) grows, colours and presses under hats the figures' hair, beard and brows on the game's own head. Trace
  `src/avatarhaircut.js`, `src/avatarwhiskers.js` and `AVATAR_HAIRCUTS` in `src/config.js`, then run `tools/haircut3470.test.mjs`,
  `tools/haircut3470browser.cjs` and `node tools/unreal-engine/avatar-parts.mjs --check`, and look at the
  [hairstyle sheet](docs/verification/3470/README.md) and the [beards](docs/verification/3518/README.md).
- `human` (#3440) supplies the offline hm08 reader, profile weights, mixing and
  triangulation for `tools/build-avatar-heads.mjs`. Keep LHD1, the UV pass and
  player data here. Check both resolutions and skin maps with
  `NO_NETWORK=1 node tools/build-avatar-heads.mjs --skin --check` after populating
  the [asset cache](models/ATTRIBUTION.md). Repeat the [mirror and editor checks](docs/verification/3440/README.md).
- `people` (#3440) supplies `human()` and `child()` for the players (`?figur=lokal` shows the local figure), bundled with `bash tools/build-people.sh`.
  Trace `src/avatarhumanlook.js` (look → options, and the `gaps` that keep the local figure) and `src/avatarhuman.js`. Drop a gap when a
  release covers it, never with a local stand-in. Run `node --test tools/avatarhuman3440.test.mjs`, then
  `tools/avatarhuman3440browser.cjs` and `tools/avatarhuman3440game.cjs`, and compare with [the pictures](docs/verification/3440/figur.md).
