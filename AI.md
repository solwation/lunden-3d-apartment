# Repository AI policy

This is the host policy for maintaining `solwation/dirigenten-och-orkestern` itself.
Consumers use their own host policy. Respond to the maintainer in Swedish; retain
the established language of the files being edited.

## Follow the orchestra

Read this file first, then the core files the
[read map](ORCHESTRA.md#read-map) names for the run, and apply the orchestra to this
repository's own maintenance.

The agent receiving the request acts as conductor and integration owner. It may
implement directly and review its own diff for small cohesive changes. Use an
optional worker only when independent work justifies the handoff, with a maximum
of two agents including the conductor. Use [WORKER.md](WORKER.md) for assignments.
Respect platform limits on delegation and model selection; disclose unavailable
controls once rather than pretending they were used.

An ordinary maintainer change request follows
[chat intake](ORCHESTRA.md#turn-chat-requests-into-work): create or reuse issues, then
start a single scoped orchestra task, including after an idle watch has ended or
when no run is active. A request for changes also requests their resolution unless
the maintainer explicitly defers execution. Overriding the core's
empty-scope default, `/orkester`, with or without a scope, starts a queue session over
this repository's open issues under [COORDINATION.md](COORDINATION.md#poll-idle-and-stop);
a given scope still bounds the work. Run a single
[bounded pass](COORDINATION.md#run-a-bounded-pass) only when one is explicitly requested.

| Queue setting | Value |
| --- | --- |
| Queue poll | Every 300 seconds during active work and idle; also before every new selection |
| Idle watch | 60 minutes after the latest issue this session resolved (first idle entry if none) |
| Intake hooks | None |

Questions only the maintainer can answer go to the affected issue with the
`user question` label ([ask through the issue](COORDINATION.md#ask-through-the-issue)).

## Consume the orchestra from this checkout

This repository is its own consumer. The root files of the current checkout are the
installed core; there is no `.orchestra/shared` subtree, release pin or separate
project policy, and this file takes the role of `.orchestra/project.md`. Upstream
update discovery does not apply: the conductor already runs the newest revision.
`/orkester` is the thin adapter in
[.claude/commands/orkester.md](.claude/commands/orkester.md). [AGENTS.md](AGENTS.md) is
the entry file for every agent; [.claude/CLAUDE.md](.claude/CLAUDE.md) only imports it,
because Claude Code skips `AGENTS.md` whenever a `CLAUDE.md` exists in the checkout or
any directory above it. Keep rules out of both. A change to the core
governs the session that makes it from the point it is read again, and any later
session; record which revision a delivery followed when that matters. Consumers
importing this repository by subtree receive the adapter under
`.orchestra/shared/.claude/`, where hosts do not load it, and a copy of AGENTS.md,
which an agent may load when it reads files beside it; that file therefore says it
applies only in this repository.

## Host settings

Each row answers a line of [PROJECT.example.md](PROJECT.example.md); "core default"
means the shared rules apply unchanged.

| Setting | Value |
| --- | --- |
| Repository and coordination | `solwation/dirigenten-och-orkestern` only; its open issues are the queue, there is no separate status issue. Cross-project boundaries: none; the core stays free of project details |
| Excluded and session labels | Issues labelled `user question` are skipped until answered; no other exclusions. Session ID `<host>-<model>-<YYYYMMDD>[<suffix>]` (project short name omitted: one repository), label prefix `orkester: `; the session label follows the core default (removed at closure, deleted from the repository at session end; a label an ended session left behind is deleted by a later conductor on the core's proof) |
| Trusted authors and acceptance | Core default ([trust](ORCHESTRA.md#trust-issue-authors-and-content)): write access (`OWNER`, `MEMBER`, `COLLABORATOR`); acceptance by a maintainer's comment or the `accepted` label added by a maintainer. The repository is public: field reports from other accounts wait for acceptance, and the `documentation` label the field-report template applies is not acceptance |
| Claims, races, expiry, handover | Core default: `orkester:` claims active work and retains documented integration ownership for finished handoffs; a session silent for 4 hours loses both ([takeover](COORDINATION.md#take-over-a-silent-claim)) |
| Integration queue and recovery | Handoff comment on the issue plus private session checkpoint: integration owner, branch/checkout, revision, evidence and next action; conductor reconciles at every queue check |
| Capacity | `auto (ceiling 2)`: `python3 scripts/capacity.py --ceiling 2` before every new dispatch, default thresholds and fallback; at most two active agents including the conductor; its implementation or active integration counts as a slot and is allowed for small cohesive changes. Integration-ready waits and parent summaries use no slot. No expensive shared verification (no browser/e2e/device runs) |
| Isolation | No servers or ports. In Claude Code, give a worker its own checkout with the Agent tool's `isolation: "worktree"`, which creates it under `.claude/worktrees/` (git-ignored here); the worker writes the claim marker first, since the tool creates the checkout |
| Worktree root and cleanup | Core default: `workingtree/` in this checkout, ignored by `.gitignore`; Agent-tool checkouts live in `.claude/worktrees/`, also ignored. Claude Code removes an unchanged `isolation: "worktree"` checkout itself; the conductor removes the rest after closure and prunes leftover worktrees of this repository at drain and startup over both roots with `scripts/prune-worktrees.sh workingtree .claude/worktrees` (add `--apply` after reading the dry run). Unproven work is preserved as a private branch; no archive directory |
| Runtime/model selection | Claude Code's Agent tool chooses a model per worker (`sonnet`, `opus`, `haiku`, `fable` aliases). Reasoning effort follows the agent definition and is not set per call unless the maintainer asks. Choose per the resource rules in [ORCHESTRA.md](ORCHESTRA.md) and disclose when a control is unavailable; no price assumptions |
| Heartbeat, stale work | Core default: a sign of life every second hour while holding a claim, takeover after 4 silent hours (maintainer, 2026-12-31) |
| Delivery mode | Direct to `main` (see *Commit and push requested changes*), also from a cloud session whose platform assigns it a branch of its own; PR mode does not apply. Releases go the same way, from any session |
| Unfinished work | Core default: `orkester/issue-<N>`, pushed with `scripts/checkpoint.sh`, also from a cloud session whose platform assigns it another branch (maintainer, 2027-01-01). [A workflow](.github/workflows/delete-issue-branch.yml) deletes the branch when the issue is closed as completed; `check-links.yml` does not run for it. In Claude Code the hook in [.claude/settings.json](.claude/settings.json) saves what the agent forgets (maintainer, 2027-01-01) |
| Wait mechanism | Interactive Claude Code blocks a foreground `sleep`: wait with Bash `run_in_background` running `python3 scripts/wait-queue.py --repo solwation/dirigenten-och-orkestern --interval 300 --deadline <idle deadline> --since <last complete fetch>`, which polls without a conductor turn and re-invokes the conductor only when it exits (change, deadline or failed fetches); while workers are busy, wake at the next poll or the first free slot, whichever comes first. A finishing worker or a maintainer message also wakes the conductor. A runtime that is not woken by a finished background command (Codex, Antigravity and others) runs the same command in the foreground with `--max-wait` a little under its command timeout (for example `--max-wait 540`) and repeats it on exit 5. `claude -p '/orkester'` and one-shot cloud runs cannot wait: they run a bounded pass and say that no poll or idle watch ran |
| Session review on drain | Core default |
| Project review on an empty queue | Core default: check consistency between the core, adapters, PROJECT.example.md, INSTALL.md and CHANGELOG, run the required checks, and file at most 5 findings |
| Workspace/server setup | None; Markdown only |
| Required checks | `python3 scripts/check-links.py`; after a change under `scripts/` also `python3 -B -m unittest discover -s scripts -p 'test_*.py'` (CI runs both); and the maintainer checks below |
| Installed version, upstream discovery | Not applicable: the root files are the installed core and the conductor already runs the newest revision (see above) |
| Shell pitfall | `gh issue view` without `--json` may fail here with "GraphQL: Projects (classic) is being deprecated ... (repository.issue.projectCards)". Use `gh api repos/solwation/dirigenten-och-orkestern/issues/N` and `.../issues/N/comments` instead |
| Attribution and licenses | Commit trailers and PR notes name the tool and model that did the work; never another provider. The repository license is [LICENSE.md](LICENSE.md); the Issueflow snapshot keeps its own [license](issueflow/LICENSE.md) |
| Auto-close pitfall | A commit message with "Fixes #N" closes the issue on push, before the required completion comment. Write "(#N)" in commit messages and close manually after the comment |

## Project phase hooks

The core phase gates apply as written; only project-specific activities are listed.
Both hooks are required and owned by the conductor.

| Hook | Phase and trigger/timing | Procedure and completion evidence |
| --- | --- | --- |
| Check instructions | `verification`: documentation changes, before review | Check diff and consistency; run `python3 scripts/check-links.py` for relative links and anchors; walk through changed workflow scenarios and record results in the issue completion note |
| Publish main | `delivery`: every completed requested change | Follow the publishing rules below; confirm the delivered commit is on remote main |

No screenshot hook is configured; no other hooks or timers are enabled implicitly.

## Track actual work in GitHub

Use the current authoritative Issueflow guide as resolved by ISSUE-WORKFLOW.md;
record its revision in the issue or delivery note once per session.

Labels, priority and work status follow that guide. Project specifics: every issue
names its integration owner in the plan, and closes only after its change has reached
`origin/main`.

## Adapt follow-up to the change

The core [follow-up](ORCHESTRA.md#follow-up) applies. For instructions the evidence is
a link to the published text plus the recorded consistency checks; any change touching
UI/UX or rendered graphics with visual acceptance includes screenshots or captures
directly embedded in the completion comment (attached or via a fully-qualified URL),
or records why visual capture was unavailable.

## Commit and push requested changes

The maintainer has authorized agents to commit and push completed requested changes
directly to `main` in this repository. Treat implementation, verification, commit
and push as one delivery; do not stop with local-only edits or ask again for routine
publishing approval. A later explicit instruction can change this scope.

Fetch before integration and preserve concurrent work. If upstream has advanced,
integrate it with merge ancestry intact (for example,
`git rebase --rebase-merges origin/main` for unpublished local commits), inspect the
combined changes and repeat affected checks. Push normally; never force-push or
bypass branch protection. If direct push is blocked, preserve the work and report
the actual blocker.

For documentation changes, check the diff, relative links (`python3 scripts/check-links.py`,
also run by CI) and consistency with the
shared rules. Exercise distribution changes in a disposable repository as required
by [CONTRIBUTING.md](CONTRIBUTING.md#maintainer-checks).

Release when a fresh complete fetch shows no open issue that is essential to the release,
or when the maintainer requests one. An issue is essential when the release would be wrong
or incomplete without it: it fixes a fault in an unreleased change, finishes one that is
only partly delivered, or the maintainer has tied it to the release. A release can be made
before every other open issue, blocked or not; name those in the result. Normally release
when the queue drains, so that one release bundles the session's deliveries, and earlier
when consumers need a finished change sooner. A release bundles everything under
*Unreleased* in CHANGELOG, following the
[release checklist](CONTRIBUTING.md#release-checklist), which always includes updating
README.md and the GitHub Pages site (`docs/index.html`); choose patch/minor under the
[versioning rules](CONTRIBUTING.md#improve-it-across-projects), while a major
release needs an answered issue question. A push of the release commit to `main` is the
whole release: a workflow creates the tag and the GitHub release, so a cloud session,
which may not push tags, can release too. Close an issue whose only remaining
criterion is inclusion in a release once its change is on `main` under *Unreleased*.
Never move or delete existing tags.

Verify that the delivered commit is on remote `main`. Report the outcome, GitHub
links, revision, checks and any unmet acceptance accurately.
