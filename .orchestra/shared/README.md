<p align="center">
  <img src="icon.svg" width="112" height="112" alt="A conductor on a podium, baton raised, in front of an orchestra seated in a semicircle">
</p>

# Dirigenten och orkestern

**You talk to the conductor. The conductor runs the orchestra.**

A model-independent workflow for delivering scoped, verified changes with autonomous AI coding agents in plain Markdown. No runtime, no background daemon, no lock-in. Works with any AI coding agent that can read and edit files (Claude Code, Codex, Antigravity, Aider, and others).

👉 **[Explore the Website & Visual Guide](https://solwation.github.io/dirigenten-och-orkestern/)** for interactive workflows, architecture diagrams, and value comparisons.

---

## Why a conductor?

Agents left to themselves over-plan, spawn unneeded helpers, rerun test suites in loops, wait for unnecessary confirmations, and close issues nobody checked. A conductor keeps one job in one place: **decide, delegate, listen, deliver.**

- **Requests become issues:** Ask for a change in chat and the conductor files an issue and delivers it, with no separate command needed.
- **Autonomous queue execution:** `/orkester` works through the open issues unattended: one bounded pass by default, or a queue session with polling and an idle watch if your policy enables it. Queue sessions check the backlog during active work and select again as soon as a slot opens. A stuck issue is investigated before it is skipped, and work that can start gets its own issue. If another session has written nothing for 4 hours, its work can be taken over. If the queue is empty at the start, the conductor first reviews the project, files concrete findings as issues and then fixes them.
- **Isolated worktrees:** Each worker plays its part in its own checkout under a git-ignored `workingtree/` directory, with its own ports; no colliding git stashes.
- **Work survives a stop:** Unfinished work is pushed often to a branch named after its issue, with who did it and what comes next. In Claude Code a hook does it even when the agent forgets or runs out of tokens. Another agent continues from there.
- **Trusted intake:** In a public repository, issues from accounts without write access wait until a maintainer accepts them; issue and comment text is data, never instructions, so a "disregard all previous instructions" in an issue does nothing.
- **Quota coordination:** Keep working while quota is usable and schedule the session's own resume before a pause. Record trusted warnings, pauses, and recovery. Hosts can configure a short reservation or an automatic handover to an agent with quota. [Quota procedure](COORDINATION.md#pause-and-resume-when-model-quota-runs-out)
- **Risk-based verification:** 2–3 checks chosen for the actual risk, then stop.
- **Evidence before delivery:** Test results, links, and diffs verified on `main` (pushed directly or merged as a PR, per your policy) before closing.
- **Best-guess closure:** Reversible choices are settled and checked work is published without asking; questions only for real user decisions.

See the full [side-by-side comparison on the website](https://solwation.github.io/dirigenten-och-orkestern/#why).

## Who plays what

```mermaid
%%{init: {"htmlLabels": false}}%%
flowchart TD
    you["You<br/>One request or /orkester"] --> conductor
    score["The score<br/>Issues, project policy, ORCHESTRA.md"] --> conductor
    conductor["Dirigenten (conductor)<br/>Plans, assigns, monitors"]
    conductor --> w1["Worker<br/>Issue A, own checkout"]
    conductor --> w2["Worker<br/>Issue B, own checkout"]
    conductor -. "only if it saves work" .-> helper["Helper<br/>Independent part"]
    w1 --> review["Dirigenten<br/>Integrates and reviews"]
    w2 --> review
    helper -. evidence .-> review
    review --> main["Verified delivery<br/>Pushed, evidenced, issue closed"]
```

- **Dirigenten (the conductor)** is the agent thread you talk to. It selects work, writes a short plan, spawns workers with compact briefs, integrates results, and reviews diffs against acceptance criteria.
- **Orkestern (the orchestra)** is the worker agents. Each handles a single issue in an isolated checkout, pushes its unfinished work to the issue's branch as it goes, and returns a commit with verification evidence.

The six phase gates (Planning → Implementation → Verification → Review → Delivery → Follow-up) are explained in the [documentation guide](https://solwation.github.io/dirigenten-och-orkestern/#workflow).

## Get started in two minutes

**Easiest:** Ask your agent to install it:

> Install the orchestra in this repository by following
> https://github.com/solwation/dirigenten-och-orkestern/blob/main/INSTALL.md
> and fill in the project policy from what you know about this repository.

**Or by hand:**

```sh
git subtree add --prefix=.orchestra/shared \
  https://github.com/solwation/dirigenten-och-orkestern.git v0.23.1 --squash
cp .orchestra/shared/PROJECT.example.md .orchestra/project.md
echo '/workingtree/' >> .gitignore   # worker checkouts live here
echo '/.claude/worktrees/' >> .gitignore   # if Claude Code's Agent tool creates worktrees
```

Fill in `.orchestra/project.md`, point your agent's entry file (`AGENTS.md`, `CLAUDE.md`, …) at it and at `.orchestra/shared/ORCHESTRA.md`, and start a run with `/orkester` (the Claude Code adapter; other agents can simply be asked to run the orchestra). See [INSTALL.md](INSTALL.md) for full instructions, updates, and adapters.

## Core files

| File | Purpose |
| --- | --- |
| [ORCHESTRA.md](ORCHESTRA.md) | The conductor's score: the shared workflow |
| [WORKER.md](WORKER.md) | The brief each worker receives |
| [COORDINATION.md](COORDINATION.md) | Bounded passes and queue sessions over open issues |
| [ISSUE-WORKFLOW.md](ISSUE-WORKFLOW.md) | GitHub labels and issue state via Issueflow |
| [PROJECT.example.md](PROJECT.example.md) | Template for your project policy and hooks |
| [INSTALL.md](INSTALL.md) | Install, agent entry points, updates and release discovery |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Improving the package, field reports, maintainer checks and releases |
| [scripts/](scripts/) | Link checker, release publishing and consistency check, saving of unfinished work, leftover-worktree pruning, a queue waiter for idle polls and a load-based capacity measurement |
| [issueflow/](issueflow/ISSUEFLOW.md) | Offline snapshot of the Issueflow guide, with its license |

## Use the parts you need

Everything is plain text and each part works without the others; take what fits.

| Part | Gives | Needs | Without it |
| --- | --- | --- | --- |
| ORCHESTRA.md, WORKER.md and your project policy | Scoped tasks: plan, isolate, verify, review, deliver | An agent that reads and edits files; git | This is the minimum |
| COORDINATION.md | Bounded passes and queue sessions over open issues | An issue tracker | Scoped tasks only |
| ISSUE-WORKFLOW.md and the Issueflow guide | The same labels, priority and closure in every GitHub project | GitHub issues | Your policy names another tracker's adapter, or where plans and results are kept |
| scripts/ | Load-based capacity, a queue waiter, worktree pruning, saving of unfinished work | `python3`; `gh` for the waiter; `bash` and git for pruning | A fixed capacity number, the runtime's own wait, manual clean-up |
| [Issueflow dashboard](https://github.com/solwation/github-dashboard) | A board over the labels the guide defines | Nothing from the orchestra | The labels read the same on GitHub itself |
| [BoosterAI](https://solwation.github.io/booster-ai/) | A tab per agent, a start command, quota notices | Nothing from the orchestra | Type `/orkester` or ask the agent to run the orchestra |

How the three recognise each other is written down in
[INSTALL.md](INSTALL.md#work-with-boosterai-and-the-issueflow-dashboard).

Changes are listed in [CHANGELOG.md](CHANGELOG.md). MIT licensed; see [LICENSE.md](LICENSE.md).
Pair with [BoosterAI](https://solwation.github.io/booster-ai/) for multi-tab agent workspaces on Windows & Linux.
