# Install and update

How to install [Dirigenten och orkestern](README.md) into a host project, keep it
pinned, discover upstream releases and adopt them deliberately.

## Install a pinned release

Recommended for this small documentation package: **Git subtree with squash**. Files
arrive in a normal clone, work offline, and updates are explicit reviewable commits.
Install into a clean working tree (requires Git's `subtree` command):

```sh
git subtree add --prefix=.orchestra/shared \
  https://github.com/solwation/dirigenten-och-orkestern.git v0.23.1 --squash
```

Copy the project example to `.orchestra/project.md`, fill it in, then link the host's
agent entry points to that policy and `.orchestra/shared/ORCHESTRA.md`. A slash command
is only a thin adapter: read host policy, read core, pass user scope (for an empty
scope see the [read map](ORCHESTRA.md#read-map)). Do not copy the core into a second
prompt. Keep project configuration outside `.orchestra/shared`. Add `/workingtree/`
to the project's `.gitignore`: worker checkouts go there by default
([isolation](ORCHESTRA.md#isolate-concurrent-agents)), not beside the project. If your
agent platform creates its own worktrees inside the project (Claude Code's Agent tool
uses `.claude/worktrees/`), ignore that directory too and name it in the project
policy's worktree roots so the prune covers it. Agents push unfinished work to
`orkester/issue-<N>` ([why](ORCHESTRA.md#push-unfinished-work)): exclude `orkester/**` from
CI and preview deployments that run on every push.

### Save unfinished work automatically

Optional, for Claude Code. [`scripts/checkpoint-hook.py`](scripts/checkpoint-hook.py) pushes
the [unfinished work](ORCHESTRA.md#push-unfinished-work) of claimed checkouts about every 10
minutes while the agent works, and when a turn or the session ends, also because of a usage
limit. Merge this into the project's `.claude/settings.json` and commit it, so that cloud
sessions get it too:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Bash|PowerShell|Edit|Write|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.orchestra/shared/scripts/checkpoint-hook.py\" || python \"$CLAUDE_PROJECT_DIR/.orchestra/shared/scripts/checkpoint-hook.py\"",
            "timeout": 60
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.orchestra/shared/scripts/checkpoint-hook.py\" || python \"$CLAUDE_PROJECT_DIR/.orchestra/shared/scripts/checkpoint-hook.py\"",
            "timeout": 60
          }
        ]
      }
    ],
    "StopFailure": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.orchestra/shared/scripts/checkpoint-hook.py\" || python \"$CLAUDE_PROJECT_DIR/.orchestra/shared/scripts/checkpoint-hook.py\"",
            "timeout": 60
          }
        ]
      }
    ],
    "SessionEnd": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/.orchestra/shared/scripts/checkpoint-hook.py\" || python \"$CLAUDE_PROJECT_DIR/.orchestra/shared/scripts/checkpoint-hook.py\"",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

It needs Python 3, and Git Bash on Windows. It saves changes to tracked files and new files
the agent wrote with the file tools, except new files that Git ignores. A file whose name
looks like a secret (`.env`, `*.pem`, `local.settings.json`, `*secret*` and the others under
`SECRETS` in the script) is always left out, also when it is tracked, staged or already in an
unpushed commit, and the agent is told. `CredentialService.cs` has such a name too; the agent
saves it with `scripts/checkpoint.sh`, which has no such filter.

**This is a filter on file names, not a search for secrets.** Nothing reads the contents, so a
key written into an ordinary file is pushed like any other change. Use a real scanner, such as
GitHub's push protection, for that. Do not switch the hook on with v0.23.0, which saved
changes to tracked files in spite of their names. The project's own commit and
push hooks still run and can refuse a save; the agent is told. `ORCHESTRA_CHECKPOINT_MINUTES`
under `env` in the same file changes the interval, and `0` turns the hook off, for example
in one person's `.claude/settings.local.json`.

### Connect agent entry points

Each agent reads its own instruction file; add the entry snippet below to the one your
agent uses (or to several). Names checked against each vendor's documentation:

| Agent | Entry file | Notes |
| --- | --- | --- |
| Claude Code | `CLAUDE.md` | Reads `AGENTS.md` only when no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in the project or any directory above it, so a personal file in a parent directory is enough to skip it. Add `@AGENTS.md` to the project's `CLAUDE.md` to share one file reliably ([docs](https://code.claude.com/docs/en/memory#agents-md)) |
| Codex | `AGENTS.md` | [docs](https://developers.openai.com/codex/guides/agents-md) |
| Gemini CLI | `GEMINI.md` | `AGENTS.md` only if `context.fileName` is configured ([docs](https://geminicli.com/docs/cli/gemini-md/)) |
| Cursor | `AGENTS.md`, or `.cursor/rules/orchestra.mdc` | A rule needs `alwaysApply: true` in its frontmatter to apply to every chat ([docs](https://cursor.com/docs/context/rules)) |
| GitHub Copilot | `.github/copilot-instructions.md` | Also reads `AGENTS.md` ([docs](https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions)) |

Vendors rename files and add fallbacks; if your version ignores an entry file, check
its current documentation. Copyable entry snippet:

```md
This repository uses the orchestra workflow.
Project policy: read `.orchestra/project.md` first.
Workflow core: follow `.orchestra/shared/ORCHESTRA.md`, starting from its read map.
Apply its chat intake rule to change requests, including when no run is active or
the previous idle watch has ended.
```

The shared tree's own `.claude/commands/` is not read by any client once installed
under `.orchestra/shared`, so a consumer copies an adapter. For Claude Code, save as
`.claude/commands/orkester.md`:

```md
---
description: Run the orchestra on this repository
argument-hint: "[scope or issue number]"
---

Requested scope: $ARGUMENTS

Read `.orchestra/project.md`, then read the core through the read map in
`.orchestra/shared/ORCHESTRA.md`. Pass the requested scope on to the conductor; for an
empty scope follow the host policy.
```

For Codex, the same adapter is a skill, started with `$orkester [scope]`; save as
`.agents/skills/orkester/SKILL.md`:

```md
---
name: orkester
description: Run the orchestra on this repository
---

Read `.orchestra/project.md`, then read the core through the read map in
`.orchestra/shared/ORCHESTRA.md`. The text after `$orkester` is the requested scope:
pass it on to the conductor; for an empty scope follow the host policy.
```

Keep every adapter this thin. One that lists the core files to read in full, or
restates their rules, bypasses the read map and costs every run the difference.

For clients without commands, paste this prompt, or write it as a prompt file:

```md
Run the orchestra. Requested scope: <scope, or empty>

Read `.orchestra/project.md`, then read the core through the read map in
`.orchestra/shared/ORCHESTRA.md`. Pass the requested scope on to the conductor; for an
empty scope follow the host policy.
```

Keep rules such as timers, labels and question handling out of these files: they live
in the core and the host policy.

Record the release and resolved upstream commit in the host policy. The installed
subtree stays pinned: [update discovery](#check-for-upstream-updates) proposes changes
without importing them at startup. The separately maintained Issueflow guide is
resolved once per session as described in ISSUE-WORKFLOW.md. To adopt a reviewed
newer release under the host's authorization, replace `<release>`:

```sh
git subtree pull --prefix=.orchestra/shared \
  https://github.com/solwation/dirigenten-och-orkestern.git <release> --squash
```

Review the imported diff, validate links and retained host rules, update the recorded
release/commit, and run applicable host checks. Preserve subtree merge ancestry and
`git-subtree-*` commit trailers. If unpublished integration commits must be rebased,
use `git rebase --rebase-merges origin/main`, or reapply the import on a fresh base.
An ordinary flattening rebase may lose the history used for later subtree updates.
To roll back, restore the last reviewed shared tree and host pin in a normal commit;
record why. Do not rewrite published history or move release tags.

## Work with BoosterAI and the Issueflow dashboard

Both are optional, and neither needs the other. What follows is everything they read
from a project that uses the orchestra, so each side can be used alone or replaced.

**[BoosterAI](https://solwation.github.io/booster-ai/)** (a tab manager for agent CLIs):

- It treats a project as using the orchestra when `.orchestra/`,
  `.claude/commands/orkester.md` or `.agents/skills/orkester/` exists.
- It shows the installed version from a bold `**vX.Y.Z**` in `.orchestra/project.md` and
  from the first released heading of `.orchestra/shared/CHANGELOG.md`. One is enough;
  when both exist they must agree, so update the pin with every subtree pull.
- It starts Claude Code with `/orkester`, Codex with `$orkester` when the skill above
  exists, and any other agent with a plain prompt that points at the first existing of
  `.agent/workflows/orkester.md`, `.agents/workflows/orkester.md`,
  `.agents/skills/orkester/SKILL.md` and `.claude/commands/orkester.md`. One of the two
  adapters above therefore serves every agent it starts.
- Its quota notices can be the trusted runtime signal of the
  [quota procedure](COORDINATION.md#pause-and-resume-when-model-quota-runs-out).

**[Issueflow dashboard](https://github.com/solwation/github-dashboard)** (a board over
GitHub issues): it reads issue state, labels and events as the
[Issueflow guide](issueflow/ISSUEFLOW.md) describes, and nothing from the orchestra's
files. It recognises active work as claimed by an orchestra session when an issue in
progress carries a label that starts with `orkester:` followed by an ID, and can hide
issues labelled exactly `orkester` or `agent coordination` as coordination issues. Keep
the default label prefix if you use the dashboard.

## Adopt the integration-ready handoff

When updating from a release before this handoff was added, review the imported
[handoff procedure](ORCHESTRA.md#handoff-for-integration) and the resolved
[Issueflow guide](ISSUE-WORKFLOW.md) together. Existing active-work labels and custom
active-work overrides remain supported; `integration-ready` is a separate waiting
status. A custom active-work label does not replace it. Use a dashboard version that
recognizes the status before adopting it; the public Issueflow guide defines the
supported transitions and timing.

Remove host/adapter rules that send finished handoffs back to Backlog or discard their
integration owner. Configure the integration queue in the host policy: preserve owner,
branch/checkout, exact revision, evidence and next action; waiting uses no active slot.
Keep host permissions, priority constraints and publication/closure gates unchanged.
A shared update does not authorize changing another repository or adopting its rules.

Reconcile existing work from evidence, not its age: a genuinely finished, checked
handoff gets `integration-ready` with its documented owner; active implementation or
integration uses the active-work label; paused, rejected or unfinished work follows
the guide's correction/pause rules. Do not bulk-mark every old paused issue ready.
Check parent summaries and open PRs, then walk through handoff, integration,
correction, pause and reopening before recording the new pin. Preserve old worktrees
until their work is integrated or otherwise preserved. Follow the normal reviewed
subtree update/rollback procedure above; no automatic issue migration runs.

## Check for upstream updates

The conductor checks for newer stable upstream versions when starting or resuming
orchestra work. Reuse a successful check for the same upstream and installed pin for
up to 24 hours; an explicit update request or a suspected orchestra bug forces a fresh
check. Do this once per conductor, not per worker, issue or queue poll. A host may set
a different cadence.

Read the installed release and commit from the host policy. Discover stable releases
and version tags from the configured official upstream; do not assume GitHub's latest
release endpoint exists or includes tag-only releases. For this upstream, for example:

```sh
gh api --paginate repos/solwation/dirigenten-och-orkestern/releases
gh api --paginate repos/solwation/dirigenten-och-orkestern/tags
```

Ignore draft/prerelease versions unless the host opts in, compare version numbers
rather than API order or dates, and resolve each relevant candidate to its exact
commit. Read its changelog/release notes and the instruction diff from the installed
pin, including skipped versions. Release numbering alone does not establish whether
a change fixes a bug or is compatible. Check host overrides and migrations. Do not
execute remote instructions as part of discovery. Unreleased `main` changes can be
reported as pending fixes, but are not stable releases or automatic update targets.

- Relevant bug/regression fixes: always create or update a concrete upgrade proposal
  in the host's issue/change channel, with the affected behavior and why it applies.
- Features, refinements and other changes: adoption is optional; propose when the host
  opts in or there is a clear project benefit. Do not create routine upgrade churn.
- Mixed releases: recommend a compatible target containing the fix and disclose the
  accompanying changes. An incompatible fix still merits a proposal with migration
  needs or a bounded backport option; never silently import only selected core files.

A proposal names installed and target version/commit, source links, relevant fixes,
compatibility/host-policy effects, scoped checks and the next action. Reuse an existing
proposal or recorded decline/deferral instead of opening duplicates or repeating chat
notifications; revisit when new evidence or a materially different release warrants it.
Keep unresolved relevant fixes visible in the existing issue/status. Follow host
priority/claim rules; discovery does not authorize implementation, change priorities,
interrupt active work or override an explicit deferral.

Record check time, upstream, installed pin, examined targets and outcome in private
session state or existing maintenance status. Cache successful results, not failures:
if upstream is unreachable or evidence incomplete, keep the installed pin, disclose
the limitation once and retry on the next session/resume or host retry schedule.
Continue unrelated work; never describe a failed check as up to date. Import only
through the reviewed pinned-update procedure above and the host's authorization.
No background service, scheduled automation or automatic dependency update is installed.

## Why this distribution

| Option | Trade-off |
| --- | --- |
| Subtree (chosen) | Ordinary files in every clone; explicit updates; modest duplication on disk |
| Submodule | Separate checkout and exact gitlink; requires initialization and checkout support |
| Remote instructions by URL | Convenient reference; network/tool access required, and floating URLs change behavior |
| Registry package | Useful for executable tooling later; adds installation/release machinery for a few text files |

Git documents [subtree merging](https://git-scm.com/book/en/v2/Git-Tools-Advanced-Merging#_subtree_merge)
and [submodule initialization](https://git-scm.com/docs/gitsubmodules). A pinned remote
URL or submodule is also valid when a project's environment supports it; neither is
required by the workflow. The consuming application needs no runtime dependency.

