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

At startup, resume, before touching a shared asset and on a stable release notification,
check [DOWNSTREAM.md](https://github.com/solwation/realism-foundry-3d/blob/main/DOWNSTREAM.md)
and the latest official stable release. Review its provenance, code, license and host impact.
Use one issue per update or reuse the pending adoption issue. Adopt compatible stable
releases promptly after checks pass. Use the reviewed tag and Node 24 with Foundry's
`tools/sync.js` and verify the host lock. For initial selection follow
[UPSTREAM.md](https://github.com/solwation/realism-foundry-3d/blob/main/UPSTREAM.md).
No module is installed yet. Pending adoptions are body shape and foot placement (#3428)
and the mug (#3429). Retain private measurements, scene bindings, textures and gameplay
in this host. Compare the avatar on stairs and slopes and the mug in the kitchen against
the pre-import references. Run `node --test tools/{avatarbuild,avatarfootik,avatarbody}test.mjs`
for the avatar and the cup checks for the mug, plus scoped browser and Windows checks.
Record selected modules, adapters, commands and input versions here on adoption.
