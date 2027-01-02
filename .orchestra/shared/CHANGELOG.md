# Changelog

## Unreleased

## 0.23.2 — 2027-01-02

- Automatic checkpoints preserve the Git index timestamp so that a rapid edit of
  the same size as the previous version is saved too (#136).
- Automatic checkpoints save new files only at exact paths written under the current
  claim. Replacing a file with a directory, using a multiline filename or changing
  claims no longer pulls unrelated files into the issue branch. After upgrading,
  explicitly save any still-untracked files written by the old hook with
  `scripts/checkpoint.sh` after reviewing them (#135).

## 0.23.1 — 2027-01-01

- `scripts/checkpoint-hook.py` leaves out files whose names look like secrets everywhere, not
  only among new files. In 0.23.0 an automatic save included changes to such files when Git
  already tracked them, and commits not yet pushed that contained them. Other changes are
  still saved, the local work is untouched, and the agent is told what was left out. The
  filter looks at names, never at contents. `scripts/checkpoint.sh` works as before when an
  agent runs it. **Consumer hosts:** do not switch the hook on with 0.23.0; if you have, check
  the `orkester/*` branches for such files and replace any real secret in them (#134).

## 0.23.0 — 2027-01-01

- `scripts/checkpoint-hook.py`, a Claude Code hook, saves unfinished work without the agent
  having to remember it: about every 10 minutes while it works, and when a turn or the
  session ends, also because of a usage limit. It leaves alone other sessions' checkouts,
  deliveries, and files that are ignored or look like secrets, and tells the agent when
  somebody else has continued on the branch. `scripts/checkpoint.sh` reads another branch
  from a `branch=` line in the claim marker, and `-m` without changes describes an automatic
  save afterwards. **Consumer hosts:** optional; add the settings in INSTALL.md *Save
  unfinished work automatically*, and name delivery branches `deliver-<N>` (#133).

## 0.22.1 — 2027-01-01

- `scripts/checkpoint.sh` pushes to the issue's branch also when another remote branch, such
  as a cloud session's own, already holds the commits. It used to say "Nothing new to push",
  so the successor found no branch (#131).
- `scripts/check-links.py` accepts an explicit anchor, `<a id="x"></a>` or `<a name="x"></a>`,
  as a link target. GitHub resolves such links, but the checker reported them as missing
  (#132).

## 0.22.0 — 2027-01-01

- ORCHESTRA.md *Push unfinished work*: agents push to `orkester/issue-<N>` after each
  finished step and before about 15 minutes of changes are unpushed. The new
  `scripts/checkpoint.sh` commits with the session and the next step, and stops when
  somebody else has continued on the branch. The pushes count as signs of life, a takeover
  continues on the branch, and the delivery to main is one squashed commit. Agents that
  ran out of tokens had often left their work unpushed, so a successor had to start again.
  **Consumer hosts:** exclude `orkester/**` from CI on push, say whether cloud sessions may
  push there, and copy `.github/workflows/delete-issue-branch.yml` if sessions may not
  delete branches (#130).

## 0.21.0 — 2026-12-31

- COORDINATION.md *Take over a silent claim*: when a session has written nothing for 4
  hours, another session may take over its claims, finished handoffs and quota-paused work,
  and says so on the issue. A session that holds a claim writes something at least every
  second hour and rereads its claim before each push. A returning owner hands its work over
  on a branch. This replaces the status question after 24 hours and the rule that work
  never expires by age: a claim had blocked two projects for 15 hours after its computer
  went quiet. **Consumer hosts:** remove a local rule that forbids takeover, or keep it on
  purpose; name another limit if 4 hours does not fit (#128).

- `scripts/wait-queue.py --ignore-issue N` (or `owner/name#N`, repeatable): a change in
  only those issues does not end the wait. Sessions that shared a queue woke each other
  every time one of them updated its status comment. **Consumer hosts:** a queue session
  with a coordination issue passes it in the host's wait command (#125).

## 0.20.0 — 2026-12-31

- ORCHESTRA.md *Decide and keep moving*: the orchestra settles reversible choices and
  publishes checked work under the host's delivery mode without asking again, and lists
  the few cases that still need an answer. A queue session had finished work and a
  direct-to-main policy, yet stopped to ask whether it could push. **Consumer hosts:** a
  configured delivery mode now counts as standing permission; name any exceptions, and
  say whether it covers cloud sessions that are assigned a branch (#120).

- `scripts/prune-worktrees.sh` counts untracked files even when the Git configuration
  sets `status.showUntrackedFiles=no`, and protects a checkout whose `git status` fails.
  Before, both looked clean and `--apply` deleted work that existed nowhere else.
  **Consumer hosts:** no action needed (#122).

- COORDINATION.md *Investigate a stuck issue*: before an issue is skipped as blocked or
  waiting, the conductor checks the reason at its source and files the part that can be
  done here. A dated note may be reused only while the issue and its blocker are
  unchanged. The project review starts with these issues, and a claim that has been
  silent for 24 hours is asked for its status without being taken over. Several queue
  sessions had copied the same skip note while two missing features had no issue.
  **Consumer hosts:** optional: name another limit, and the other repositories where a
  session may read or file a blocking issue (#124).

- Releases of this repository need only a push to `main`: a workflow validates the release
  commit with `scripts/publish-release.sh` and creates the tag and the GitHub release.
  Cloud sessions may not push tags, so three releases had to wait for another machine.
  **Consumer hosts:** no action needed; the workflow does not run in a consumer (#126).

## 0.19.5 — 2026-12-29

- The conductor checks the backlog during active work, even when all workers
  are busy, and selects again as soon as a slot opens. Long waits and progress
  messages no longer obscure the next poll. **Consumer hosts:** one queue
  interval covers work and idle. Make any different schedules explicit (#119).

## 0.19.4 — 2026-12-25

- PROJECT.example.md names the shared files and scripts by their installed path
  (`.orchestra/shared/…`) instead of links that broke once the template was copied to
  `.orchestra/project.md`. **Consumer hosts:** optional: correct the *Quota pauses* and
  *Capacity* links in a policy copied from an earlier version (#117).

- ORCHESTRA.md *Resume unfinished work first* and *Clean up checkouts*: `git cherry`
  skips merge commits, so the manual proof that a branch is on main now also checks
  merges for a resolved conflict or an extra edit, as `scripts/prune-worktrees.sh` does
  since #107. **Consumer hosts:** no action needed (#116).

- COORDINATION.md *Name the session*: the ID suffix also counts an ID found in an issue
  comment, not only an existing label, and is checked again right before the first
  claim. Labels are deleted at session end and cloud containers share hostnames, so two
  sessions could get the same ID. **Consumer hosts:** no action needed (#115).

- The release checklist in CONTRIBUTING.md pushes the release commit and its tag in one
  atomic push, so a refused tag no longer leaves `main` naming a version that does not
  exist, and says how to hand the release over. **Consumer hosts:** no action needed
  (#114).

- `scripts/prune-worktrees.sh` treats a worktree locked with `git worktree lock` as
  active. Before, it deleted the directory although git refused to remove it.
  **Consumer hosts:** no action needed; run `git worktree unlock` on a leftover locked
  worktree to have it pruned (#113).

## 0.19.3 — 2026-12-25

- A session label left behind by a session that ended without a last turn (a closed
  terminal, an interrupted or one-shot run, an exhausted quota) no longer stays in the
  repository for good. COORDINATION.md *Name the session*: at startup and at session
  end a conductor also deletes another session's label when the complete fetch shows it
  on no open issue or pull request and the date in its ID is at least two days before
  today (UTC). A label on an open issue, a more recent one or one without a readable
  date is left alone, and a conductor whose own label is gone when it claims creates it
  again. **Consumer hosts:** no action needed; a host that keeps session labels on
  closed issues says so in its policy and deletes none (#112).

## 0.19.2 — 2026-12-25

- `scripts/wait-queue.py` exits 4 (failed) instead of 3 ("no change") when its last
  fetch before the deadline failed, as `--max-wait` already did. **Consumer hosts:** no
  action needed (#110).

- `scripts/prune-worktrees.sh` now protects every checkout of a repository whose fetch
  failed, and a checkout holding a nested repository whose fetch failed, as its header
  already said. Before, it judged them against an old remote main and could remove them.
  **Consumer hosts:** pass `--no-fetch` to prune deliberately while offline (#109).

- `scripts/prune-worktrees.sh` recognises `ssh://git@github.com/…` remotes, with or
  without a port and through `ssh.github.com`. Before, such a repository's issues were
  never looked up, so an open issue did not protect its checkout. **Consumer hosts:** no
  action needed (#108).

- `scripts/prune-worktrees.sh` counts a merge commit that differs from a clean automatic
  merge (a resolved conflict, a file added in the merge) as unpublished work. `git cherry`
  skips merges, so such a checkout was classified as integrated and removed with its
  branch. A clean merge of main into a delivered branch is still integrated. **Consumer
  hosts:** no action needed (#107).

- `scripts/prune-worktrees.sh --archive` never overwrites an earlier archive: when
  another project or an earlier prune already used a checkout's name, the new files get
  `-2`, `-3`, … after it. Before, the second archive replaced the first, whose checkout
  was already removed. **Consumer hosts:** no action needed (#106).

## 0.19.1 — 2026-12-20

- The bundled Issueflow snapshot is refreshed to the guide's change commit `b6a6001`,
  which adds a one-line mention of the optional `sp-N` label and a marker after *User
  questions* where an agent using the canonical labels can stop reading (about 6.3 of
  11.9 KB); no requirement changed. ISSUE-WORKFLOW.md says to read the guide up to that
  marker. **Consumer hosts:** no action needed (#105).

- `scripts/check-release.sh` is committed as executable, so the release checklist's
  command runs as written (#104).

## 0.19.0 — 2026-12-20

- Two defaults that hosts could point at but the core never stated. Heartbeat:
  ORCHESTRA.md *Keep progress observable* says there is no timed heartbeat and no
  expiry by age unless the host sets them. Session label: COORDINATION.md *Name the
  session* and ORCHESTRA.md *Follow-up* say it marks ownership of open work, leaves the
  issue when the claim is released or the issue closes, and is deleted from the
  repository by its own conductor at session end unless an open issue still carries
  it, so a repository no longer collects one label per past session. **Consumer
  hosts:** a host that wants session labels kept on closed issues says so in its
  policy; labels left by earlier sessions are not removed by this change (#103).

- The parts are now described as pick-and-choose. README *Use the parts you need* lists
  what each part gives, what it needs and what applies without it. INSTALL.md adds the
  thin adapter as a Codex skill (`.agents/skills/orkester/SKILL.md`, `$orkester`) and a
  section *Work with BoosterAI and the Issueflow dashboard* that states everything the
  two optional tools read from a project: how BoosterAI detects the orchestra, reads the
  installed version and starts each agent, and which labels the dashboard recognises.
  PROJECT.example.md gives the version pin as a bold `**vX.Y.Z**` and notes the
  dashboard's `orkester:` claim prefix. Chat intake says what a host without an issue
  tracker does: its policy names where plans and completion notes are kept, issue steps
  do not apply and queue runs need a tracker. **Consumer hosts:** no action needed;
  compare your own command and skill adapters with the thin ones in INSTALL.md (#102).

- An idle watch no longer has to cost a model turn per minute on runtimes that are not
  woken by a finished background command (Codex `exec`, Antigravity `-p`, headless
  runs). `scripts/wait-queue.py --max-wait SECONDS` returns with exit 5 ("no change
  yet") a little before the caller's command timeout, so the conductor repeats one
  blocking foreground command instead of `sleep 60`; a wait whose fetches all failed
  still exits 4. COORDINATION.md *Poll, idle and stop* and the time-limit row now bound
  only a wait the user cannot interrupt to about 60 seconds: a background wait, an
  interruptible blocking command and a non-interactive run may wait as long as the
  waiter or the command timeout allows. **Consumer hosts:** optional: name the foreground
  form in the policy's wait mechanism, and drop a host note that tells such agents to
  wait with `sleep 60` (#101).

- COORDINATION.md puts what a queue run reads at startup first (terms, bounded pass,
  selection, session name, coordination, polling) and ends it with a marker; the
  project review, the session review and the quota procedure follow it and are read
  when their event occurs. Startup reading drops from about 24.6 KB to about 16 KB; the
  three sections moved unchanged and keep their anchors. *Select and claim* step 1 now
  says to fetch only the fields selection needs, one line per issue, with a GitHub CLI
  example, instead of the whole queue's bodies. **Consumer hosts:** no action needed;
  an adapter that lists core files to read in full should point at the read map
  instead (#100).

## 0.18.1 — 2026-12-14

- A low model quota is no longer a reason to pause: COORDINATION.md *Pause and resume
  when model quota runs out* says to keep working while quota is usable, to pick smaller
  work near the end, to pause only at about 3 % or confirmed exhaustion, and to schedule
  the session's own wake-up after the reset. A conductor had stopped with 15 % left and
  waited for the user to start it again. **Consumer hosts:** no action needed.

## 0.18.0 — 2026-12-12

- Record model quota warnings, confirmed pauses and verified recovery. Hosts
  can keep soon-resuming work reserved or opt into a verified handover to a
  session with quota (#98).

## 0.17.1 — 2026-12-08

- COORDINATION.md: the conductor reconciles a parent's work label at fixed moments (closing, pausing,
  releasing or handing back a child; every complete queue fetch; before idle; session review) and
  removes it when no child is active or `integration-ready`, so parent labels no longer linger after
  the last active child (#97).

## 0.17.0 — 2026-12-04

- Capacity can now follow the computer's load: the new
  [`scripts/capacity.py`](scripts/capacity.py) measures the whole machine (on Windows,
  natively or from WSL through `powershell.exe`, the CPU share over a few samples and
  free memory through non-localized CIM classes; on Linux, WSL and macOS the load
  average per core and available memory) and prints the slots allowed now, from 1 to
  the host ceiling, with the measured values and the deciding limit. Defaults: CPU
  under 50/70/85 % gives full/−1/−2 slots, free memory steps 30/20/12 % and
  6/4/2.5 GB; an unreadable source is skipped and a total failure gives `--fallback`
  (default 2, never above the ceiling). ORCHESTRA.md *Choose the smallest useful
  team* and COORDINATION.md *Dynamic capacity* make it the default evaluation: run it
  before every new dispatch, start another agent only while fewer than its result are
  active, never stop a running agent because the number fell, and note the measured
  line in the status comment when it holds back or widens a dispatch. A host may opt
  out or name its own measurement. **Consumer hosts:** to switch, change the
  Capacity setting in `.orchestra/project.md` from a fixed number `N` to
  `auto (ceiling N)`, adding threshold overrides (`--cpu`, `--mem-percent`,
  `--mem-gb`, `--fallback`) only if the defaults do not fit; with the ceiling at the
  old number, a failed measurement never allows more agents than before. A plain
  number stays a fixed limit. This repository's AI.md uses `auto (ceiling 2)` (#96).

## 0.16.0 — 2026-12-04

- Rules restated across the always-read core now live in one place: dynamic capacity
  in ORCHESTRA.md *Choose the smallest useful team* (COORDINATION.md links to it),
  resuming after an interjection in chat intake, and the image hosting and dashboard
  detail of visual follow-up in PROJECT.example.md, with a short pointer left in
  *Follow-up*. No requirement was dropped (#93).

- ORCHESTRA.md puts everything a conductor reads at startup in one block at the top
  (read map, checklist, *Keep progress observable*, *Default time limits*, *Start and
  resume*), ending with a marker before *Planning*, and the read map says to read only
  that far and to read phase sections by heading on demand. Startup reading drops from
  the whole file (about 32 KB) to about 14 KB; no rule changes (#95).

- The Issueflow check at session start compares the guide's change commit with the
  snapshot's before anything else and, only on a mismatch, compares the content with
  `diff` in the shell. A session no longer loads the guide's text (about 2,500 tokens)
  just to confirm it is unchanged (#94).

- Idle polls no longer need a conductor turn each: the new
  [`scripts/wait-queue.py`](scripts/wait-queue.py) polls the open issues on the host
  interval and exits only on a change (new, closed or updated item, or one changed
  since the conductor's last complete fetch), the deadline or repeated fetch
  failures, each with its own exit code. COORDINATION.md lets a host use such a
  waiter without relaxing the fresh-fetch rules, PROJECT.example.md names it as a
  wait mechanism, and this repository's AI.md uses it for Claude Code, turning a
  60-minute empty idle watch from about 12 conductor turns into one (#92).

## 0.15.5 — 2026-11-30

- `scripts/prune-worktrees.sh` now checks every local branch name and unmerged commit
  subject in a standalone clone (and in nested repositories) for open-issue references,
  not only `HEAD`. A clone checked out on `main` while holding an unmerged branch or
  commit for an open issue was classified as `unproven` and removed by
  `--apply --archive`; worktrees still inspect only their own branch and `HEAD`. A
  regression test covers non-`HEAD` open-issue branches and commits (#89).

- `scripts/prune-worktrees.sh` now inspects and archives nested git repositories
  (submodules and nested clones) inside each candidate checkout instead of losing their
  unpublished work. Uncommitted or untracked submodule files previously produced a
  0-byte superproject patch under `--apply --archive`, unpushed submodule commits and
  nested clones were not bundled, and a submodule holding only a stash classified the
  enclosing checkout as `integrated`. Nested dirty files, stashes, unmerged commits and
  open-issue references now contribute to classification, `--archive` writes
  `__<subpath>.{bundle,patch}` via a temporary index without mutating live checkouts on
  failure, and clean initialized submodules still classify as `integrated`. Regression
  tests cover dirty/untracked submodule edits, unpushed commits, stashes and clean
  submodules (#88).

- Link checker: `scripts/check-links.py` now ignores headings and links inside
  fenced code blocks (`` ``` `` and `~~~`) indented 4+ spaces within list items or
  nested inside blockquotes (including GitHub alerts), closing blockquoted fences
  when the enclosing blockquote ends while preserving nested-fence length/marker and
  info-string rules. Wrapped links in list items and blockquotes outside fenced code
  blocks—including destinations wrapping across `> ` continuation lines—continue to be
  checked, with regression tests covering list-item, blockquote, combined, and wrapped
  cases (#90).

- Link checker: `slug()` in `scripts/check-links.py` now protects inline code spans
  from HTML-tag, link and emphasis stripping (so headings like `` ## Avoid raw `<img>`
  tags `` and `` ## Syntax `[alt](url)` `` keep `img` and `alturl`), strips links and
  linked images in headings using the full `LINK` pattern (bracketed link text,
  angle-bracket destinations with spaces and balanced parentheses), and removes paired
  non-intraword underscore emphasis (`_word_`, `__word__`) while keeping intraword
  `foo_bar` and inline-code underscores, matching GitHub. Regression tests cover all
  three (#91).

## 0.15.4 — 2026-11-28

- Link checker: a destination in angle brackets may now contain spaces,
  `[x](<my file.md>)`, also in a reference definition, and a bare destination keeps
  parentheses balanced one level deep, `[p](a(b).md)`. Before, the first form was not
  matched at all and the second was cut at the first `)` and reported missing.
  Regression tests cover both (#87).

## 0.15.3 — 2026-11-28

- Link checker: link text may now contain balanced brackets one level deep, so both
  targets of a linked image `[![alt](img.png)](target.md)`, the form PROJECT.example.md
  recommends for evidence images, are checked, as is `[text [x]](target.md)`. Before,
  the outer target was skipped and bracketed text matched nothing. Regression tests
  cover both and a stray `[` before a link (#86).

## 0.15.2 — 2026-11-26

- Link checker: a code span that wraps onto the next line of a paragraph is now blanked
  as one span. Since paragraphs are joined (#84), its closing backtick paired with the
  next one in the paragraph instead, so a link after it was silently skipped and a
  link inside it was checked. A regression test covers both (#85).

## 0.15.1 — 2026-11-21

- `scripts/prune-worktrees.sh` no longer treats a submodule or other repository inside
  a checkout's working tree as a checkout of its own. `--apply` classified the
  submodule of a worker checkout as `integrated` and deleted it, even when the
  surrounding checkout was `active` under its claim marker. Such a repository is now
  part of its enclosing checkout and is not listed; worktrees of the enclosing
  repository itself are still listed separately. A regression test covers a submodule
  inside a claimed worktree (#83).

- Link checker: `scripts/check-links.py` now also checks Markdown links whose text
  wraps onto the next line of a paragraph (reported at the line where the target
  starts); it scanned line by line before and skipped them, including two in
  COORDINATION.md and ORCHESTRA.md. Fenced code and inline code stay excluded (#84).

## 0.15.0 — 2026-11-20

- Trusted issue authors: ORCHESTRA.md *Trust issue authors and content* closes the
  gap where anyone able to open an issue in a public repository could queue work that
  an unattended run implemented and published. An issue from an account without write
  access (GitHub `author_association` other than `OWNER`, `MEMBER` or `COLLABORATOR`;
  hosts may change the set) now waits until a trusted person accepts it, by comment or
  by an acceptance label (default `accepted`) whose adding actor the issue events show
  to be trusted, since templates apply labels for any author. Agents never accept an
  issue themselves, as they post with the user's account. Untrusted comments never
  answer a user question or change acceptance, and content-safety rules cover running
  commands from issue text, secrets, outbound data and changes to CI, publishing and
  instruction files. COORDINATION.md (eligibility, selection, questions, project
  review), WORKER.md, PROJECT.example.md and this repository's AI.md follow (#82).

## 0.14.5 — 2026-11-19

- `scripts/prune-worktrees.sh` no longer treats a clone whose only unpublished work is
  a `git stash` as integrated: `--apply` deleted it together with the stash. Such a
  clone is now `unproven` with its stash count shown, and `--archive` bundles every
  stash entry as `refs/orchestra-stash/<n>`; worktrees were not affected, since their
  stash lives in the shared git directory. A regression test covers both (#81).

## 0.14.4 — 2026-11-15

- Platform-created worktree directories: ORCHESTRA.md, PROJECT.example.md and
  INSTALL.md now tell consumers to git-ignore a directory where the platform creates
  checkouts inside the project (such as Claude Code's `.claude/worktrees/`) and to prune
  it as a further worktree root, as this repository's own host policy already does (#80). README and the Pages site show the extra
  `.gitignore` line in their install snippet.

## 0.14.3 — 2026-11-13

- AI.md: Claude Code's Agent tool puts worker checkouts in `.claude/worktrees/`, which
  `.gitignore` now ignores so they no longer show as untracked in the integration
  checkout, and the drain and startup prune runs over both `workingtree/` and
  `.claude/worktrees/` (#78).

- `scripts/prune-worktrees.sh --apply` now also deletes the branch of an integrated
  worktree whose commits reached main as patches (rebase or cherry-pick), as the
  direct-to-main delivery produces; it was kept and wrongly reported as "not on main",
  and no later prune could find it. A regression test covers a cherry-picked delivery (#79).

## 0.14.2 — 2026-11-13

- Add `scripts/test_check_release.py`, run by CI: it exercises
  `scripts/check-release.sh` in a disposable repository through its `RELEASES_FILE`
  hook and covers a consistent release, a stale or missing pin in README.md,
  INSTALL.md and the Pages site, a tag without a release and a missing CHANGELOG
  heading (#77).

- Name the script unit tests as a required check after changes under `scripts/`, in
  AI.md and CONTRIBUTING.md with the command CI runs, and ignore `__pycache__/` so a
  local test run leaves the checkout clean (#76).

- Pages site: the manual install now continues with the project policy, the agent
  entry file and how to start a run, as README does; the hero names PR delivery
  beside direct delivery, and `/orkester` is presented as the Claude Code adapter (#75).

- State when Claude Code actually reads `AGENTS.md` in INSTALL.md: only when no
  `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in the project or any
  directory above it. This repository's own `AGENTS.md` now says it applies only at the
  root of the upstream repository, so the copy a consumer receives under
  `.orchestra/shared` is inert, and `.claude/CLAUDE.md` imports it for Claude Code
  sessions where a parent `CLAUDE.md` would otherwise hide it (#74).

- `scripts/prune-worktrees.sh` now also looks up a one-digit issue number ending a
  branch name. A checkout on `issue-7` with an open issue was classified `unproven`
  and could be archived and removed; it is `active` like any other. A regression test
  covers the open-issue lookup with a stand-in `gh` (#73).

## 0.14.1 — 2026-11-13

- Bring README.md up to date with the core: six phase gates, chat intake, bounded
  pass versus queue session, the project review on an empty queue, the
  `workingtree/` worktree root and its `.gitignore` step, PR delivery, and the
  `scripts/` and `issueflow/` directories (#70).
- Bring the GitHub Pages site up to date: six delivery gates, chat intake and the
  project review, the `workingtree/` root, the v0.14.0 pin with the `.gitignore` step
  and the full file list (#71).
- The release checklist now requires updating README.md and the GitHub Pages site
  (`docs/index.html`) to the released core in every release, and
  `scripts/check-release.sh` also checks the Pages site's version pin (#72).

## 0.14.0 — 2026-11-13

- When a bounded pass or queue session starts with nothing startable, run one
  bounded, read-only project review first. Its concrete findings become triaged
  issues that the same run then delivers. Once per run, deduplicated against
  existing issues, capped at 5 findings by default; hosts can focus or disable it
  (#69).

- Default the worktree root to a git-ignored `workingtree/` directory inside the
  project checkout instead of sibling directories beside the project; document the
  `.gitignore` entry, the `git clean -x` pitfall and that platform-created checkouts
  keep their own location (#68).

## 0.13.1 — 2026-11-12

- Clarify that agent-created or added work issues start/resume the orchestra under
  the host's documented intake run mode, including after an idle watch; reuse the
  active conductor, respect explicit deferral and do not interpret "create an issue"
  alone as a request to stop after registration (#67).

## 0.13.0 — 2026-11-12

- Add guidelines for continuous capacity evaluation and dynamic worker scaling
  in `ORCHESTRA.md`, `COORDINATION.md`, and `PROJECT.example.md`: treat host
  capacity as an upper bound rather than a static quota, scale down on rate
  limits (HTTP 429), resource pressure, or integration backlogs, prioritize
  integrating waiting handoffs before dispatching new workers, and scale up
  cautiously towards host ceiling when the integration pipeline is clear (#66).

## 0.12.1 — 2026-11-12

- Clarify image rules and dashboard compatibility for private repositories in
  `PROJECT.example.md`: revision-pinned blob or raw URLs are the correct format
  but require the reader's dashboard token to have `Contents: Read-only` permission
  (a *View on GitHub* placeholder indicates missing permissions rather than an
  incorrect link format), and note that public hosting alternatives apply only
  when host policy permits publication (#65).

## 0.12.0 — 2026-11-11

- Recommend an optional multi-perspective expert panel review hook when work is
  complete (identifying expert roles, independent analysis, discussion/synthesis,
  and formulating findings as new backlog issues) in `PROJECT.example.md`,
  `COORDINATION.md`, and `ORCHESTRA.md` (#64).

## 0.11.4 — 2026-11-11

- Clarify image embedding compatibility for `github-dashboard` (HTTPS only, Markdown
  syntax instead of HTML `<img>` tags, standalone paragraph for responsive block
  styling) in `PROJECT.example.md` and `ORCHESTRA.md` (#63).

## 0.11.3 — 2026-11-11

- Recommend practical patterns for hosting and embedding images in completion
  comments (dedicated asset branches, release assets, GitHub Pages, or upload
  scripts) in `PROJECT.example.md` and `ORCHESTRA.md` to prevent git subtree bloat
  while keeping visual evidence directly visible (#62).

## 0.11.2 — 2026-11-10

- Prefer directly visible images (attached or embedded via fully-qualified URLs)
  in completion comments for visual acceptance, allowing immediate confirmation
  in GitHub and project dashboards (#61).

- Explicitly require the conductor to resume active orchestration in the same
  turn after answering user questions, providing status, or executing operational
  actions mid-run, rather than pausing or ending the session (#60).

- Add GitHub Pages landing site in `docs/index.html` with responsive presentation,
  architecture diagrams, value comparisons, and quickstart guides; streamline
  `README.md` to be concise and link directly to the website (#59).

## 0.11.1 — 2026-11-08

- `scripts/prune-worktrees.sh` no longer reports the current directory as a checkout
  when a root holds none: an empty candidate list stays empty, and no path runs
  `git -C ""`, `du ""` or `rm -rf ""`. Add `scripts/test_prune_worktrees.py`, run by
  CI, covering an empty root and the claim, fresh and integrated classes (#58).

## 0.11.0 — 2026-11-08

- Keep a worker's fresh checkout from being pruned before its first commit: whoever
  creates a writing checkout writes an `orchestra-claim` marker (issue and session) in
  its git directory, and `scripts/prune-worktrees.sh` classifies a marked checkout as
  active unless its issue is shown closed, and a checkout without commits of its own as
  active while its HEAD changed within `--min-age` (default 120 minutes). Both work
  without a GitHub remote or `gh` (#57, from field report solwation/lunden-3d-apartment#1890).

## 0.10.0 — 2026-11-08

- Remove worker checkouts once their work is proven on main: the integration owner
  at follow-up, and the session review and startup across the host's whole worktree
  root. Add `scripts/prune-worktrees.sh` (dry run by default, archives unproven work,
  never removes a checkout whose issue is open) and a host setting for the worktree
  root and archive (#54).

- Start from current main: fast-forward a clean integration checkout to the remote
  main branch before reading or planning, treat a dirty or diverged one as leftover
  work, compare leftovers only against remote main and confirm a `git cherry` `+`
  with a content comparison before resuming it as unique (#55, from
  solwation-on-twitch).

- Turn messages that arrive during a run into issues before the current task
  continues, update the existing issue for a clarification, and separate operational
  actions (reload, restart, status check, snapshot) from changes: they need no issue
  of their own, but a bug report they relieve still gets one; the hand-back maps
  messages to issues (#56, from solwation-on-twitch).

## 0.9.0 — 2026-11-06

- Keep verification checkouts and relevant inputs stable during a run; invalidate
  and repeat only checks affected by an overlapping edit (#49, from field report #48).

- Feed material review findings back into briefs, topic instructions or checks before
  more assignments with the same risk start; notify affected active owners and let
  independent work continue throughout the run (#50, from field report #48).

- Make worker test setup explicit: verify the assigned server serves the right
  checkout before server-backed checks, and take the shared verification turn and
  any host-required lock before expensive runs (#52, from field report #48).

- Offer an optional host context map from labels, paths or topics to document
  sections; briefs name all matching entries without replacing required core
  reading or adding a new brief block (#51, from field report #48).

- Give the user a ready-to-paste field report and submission link when the runtime
  cannot publish upstream; state that it remains unpublished and respect denied
  access (#53, from field report #48).

## 0.8.2 — 2026-11-05

- Shorten repeated handoff, ownership, worker and follow-up instructions with links
  to their authoritative sections. Distinguish session reading from phase reading;
  preserve existing gates, anchors and fresh queue checks (#47).

- Fix Markdown link checking for nested code fences, closing fences with info text
  and heading anchors that collide with generated suffixes. Add focused standard
  library regression tests to CI (#46).

## 0.8.1 — 2026-11-05

- Clarify chat intake: a request for changes creates or reuses issues and starts or
  resumes the orchestra to resolve them, including before its first run or after an
  idle watch ends. Respect explicit deferral, reuse an active conductor, and preserve
  scope, ownership, timer and publication rules; align host policy and entry guidance
  (#45).

## 0.8.0 — 2026-11-04

- Add the integration-ready handoff and integration queue: finished work retains its
  integration owner and evidence without active time or a worker slot. Align core,
  worker briefs, parent/PR handling, examples and maintainer policy with the canonical
  Issueflow guide; refresh its exact snapshot/provenance to `0e712c3` and document
  adoption from earlier releases (#43).

- Move the project icon to root `icon.svg` so dashboards can discover it; README
  uses the same file (#44).

## 0.7.1 — 2026-11-02

- Clarify screenshot requirements in completion comments: ORCHESTRA.md and AI.md now
  explicitly name UI/UX, styling and 2D/3D graphics/rendering under *Follow-up*, requiring
  screenshots or comparisons in the issue's completion comment (or an explicit statement
  when capture/upload is unsupported); PROJECT.example.md illustrates the lifecycle for
  both UI and graphics/3D scenes (#42).

## 0.7.0 — 2026-10-31

- Add a *Terms* table to COORDINATION.md defining scoped task, bounded pass, queue
  session, eligible, startable, blocker, claim, active label, slot, integration owner,
  resolved and drain; "reservation" is now "claim" throughout (#38).
- Describe waiting per runtime: the core waits with the host's wait mechanism, and a
  runtime that cannot wait finishes as a bounded pass and says so; PROJECT.example.md
  gains a *Wait mechanism* line, and AI.md names background timers or Monitor for
  interactive Claude Code and a bounded pass for `claude -p` and one-shot runs (#32).
- Add `scripts/check-links.py`, a dependency-free check of relative Markdown links and
  heading anchors, and a GitHub Action running it on push and pull request; the
  maintainer "Check instructions" hook points to it. Maintainer tooling only: no
  requirement for consuming projects (#34).
- Align the maintainer host policy AI.md with PROJECT.example.md: add the missing settings
  (model selection, capacity, claims, heartbeat, review), trim the hooks to project-specific
  ones and document the `gh issue view` and "Fixes #N" pitfalls (#31).
- Add a release checklist to CONTRIBUTING.md and `scripts/check-release.sh`, which checks that
  the pins in README.md and INSTALL.md equal the latest tag, that every tag has a GitHub
  release and that CHANGELOG has a heading for it. Maintainer tooling only (#33).
- Record the Issueflow guide's file change commit instead of the repository's main SHA,
  compare the fetched guide with the bundled snapshot (at most two API calls) and open
  an issue to refresh the snapshot on a difference; snapshot provenance is now the file
  change commit `e22d6dc` (#35).
- Restructure ORCHESTRA.md by phase (`planning` … `follow-up`, matching the hook phase
  names) with a read map and a one-screen gate checklist at the top, and give each rule
  one home that other files link to: unattended questions in COORDINATION.md *Ask
  through the issue*, best-guess closure and isolation in ORCHESTRA.md, label rules in
  the Issueflow guide, resume-first in ORCHESTRA.md. An empty scope is now described
  once as a host setting with a bounded pass as default. The anchor
  `#choose-the-smallest-useful-team` no longer holds the isolation list; link
  `ORCHESTRA.md#isolate-concurrent-agents` instead (#28, #29).
- Document agent entry files (Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot) in
  INSTALL.md with a copyable entry snippet and a copyable `/orkester` adapter, as a
  Claude Code command and as a plain prompt, so consumers need not write one (#40).
- Split the worker brief in WORKER.md into a session block written once and a short
  assignment block, recommend a shared batch brief for issues that follow one pattern,
  and group the worker rules by isolation, scope, escalation and reporting (#36).
- Make the core rules project-neutral: verification now says "a partial check is not
  evidence for the whole", "claim performance only for the measured environment" and
  "repeat only the faulty check", with the former camera/emulator/phone wording moved to
  a marked *Examples* section in ORCHESTRA.md; all time limits (update-check reuse,
  verification and progress review points, shared verification turns, wait length) are
  collected in *Default time limits* as host-adjustable review points (#30).
- Add a *Field reports* section to CONTRIBUTING.md and an issue template
  `.github/ISSUE_TEMPLATE/field-report.md` (headings from the Historia-globen report):
  the way in is an issue in this repository, asked for by the maintainer. Maintainer
  and contributor tooling only: no requirement for consuming projects (#39).
- Describe PR delivery mode: a delivery-mode line in PROJECT.example.md, and in the
  core the "PR open, not on main" result, issue closure after merge, paused labels,
  a merge rehearsal of open PRs at session review and refreshing branches per merge (#37).
- Remove the stale verification images and README from `docs/verification` (they show a
  README state that no longer exists); the evidence stays in the v0.1.2 history and is
  linked from #6. Verification evidence goes in the issue or the release, not in the
  repository, since `git subtree` copies every file to each consumer (#41).

## 0.6.1 — 2026-10-30

- Adopt rule suggestions from the Historia-globen field report (#26): distinct
  insertion anchors for parallel additions to one file, keep-both resolution of
  append-only log conflicts, stated merge order for dependent PRs, short turns in the
  shared verification queue, chat answers recorded on the issue, and for workers:
  stop processes by PID and before reporting, commit at each milestone, and never send
  personal data to external services (#27).

## 0.6.0 — 2026-10-28

- Resume unfinished work first: at conductor startup/resume of any run, look for
  uncommitted changes, unpushed commits, leftover worktrees/branches and stale claims,
  resume what is not yet on main and discard what another orchestra or session already
  delivered there, then continue with the next issue. Discard only on proof; never
  touch work a visibly active agent owns (#24).

## 0.5.0 — 2026-10-28

- Define the session ID: `[<project>-]<host>-<model>-<YYYYMMDD>[<suffix>]`, so ownership
  labels such as `orkester: booster-olw-win10-opus-5.5-20261028` show which machine and
  model hold an issue. Includes how to read host and model, shortening to GitHub's
  50-character label limit, model changes and workers on other models; existing labels
  stay valid (#23).

## 0.4.1 — 2026-10-27

- Anchor the idle-watch deadline to this session: the latest issue it resolved, or its
  first idle entry. Resolutions by earlier or other sessions no longer make a fresh
  session stop at once after a quiet period (#21).
- Refresh the bundled Issueflow snapshot to `d7c1f56`, which adds the upstream
  *User questions* and optional story-point rules (#22).

## 0.4.0 — 2026-10-26

- Dispatch before intake: intake hooks run while workers are busy and never delay
  startable work; they still run before a drain, review or idle decision (#20).
- Review the session when the queue drains: one bounded review of all work delivered
  since the last review, optionally split into read-only worker parts; findings become
  issues and the loop resumes. Hosts can configure or disable it (#20).

## 0.3.2 — 2026-10-24

- Rewrite the README around the concept: you talk to the conductor (*dirigenten*),
  which runs the orchestra (*orkestern*) of workers; add a before/after table, a
  who-plays-what diagram, a run walkthrough and a project icon (`docs/icon.svg`) (#19).
- Warn that worktrees share one stash: concurrent agents must not use `git stash`,
  after two workers' `stash pop` swapped each other's changes in a Lunden session.

## 0.3.1 — 2026-10-24

- Explain the name in README and ORCHESTRA.md: *dirigenten* is the conductor thread
  that spawns, briefs, monitors, integrates and reviews; *orkestern* is its workers (#18).

## 0.3.0 — 2026-10-24

- Close device-dependent issues after a best-guess fix by default: when only a physical
  device or the user's own experience could verify the result, diagnose, fix, verify
  what is possible and close with an honest note of what remained untested; the user
  reports again if it persists. Device tests are no longer user-only questions. Hosts or
  issues can still make device acceptance an explicit closing gate (#17).

## 0.2.3 — 2026-10-23

- Rewrite README as a short, concrete introduction with benefits, one diagram, a
  quick start and a file map. Move installation, updates, upstream discovery and the
  distribution rationale verbatim to INSTALL.md, and cross-project improvement,
  versioning and maintainer checks to CONTRIBUTING.md; update links into them.
- Require concurrent agents sharing a filesystem to work in separate checkouts: no
  edits or state-changing git commands in another agent's or the integration checkout,
  separate ports, temporary/evidence/build paths, concurrency-safe shared resources,
  and worktree removal only after integration or preservation.
- Offer a one-line prompt in the README quick start that lets the agent install the
  orchestra by following INSTALL.md.

## 0.2.2 — 2026-10-23

- Let a bounded pass release only under the host's release rule; the template shows
  releasing once no open issues remain rather than per issue.

## 0.2.1 — 2026-10-23

- Make a bounded pass unattended: never ask in the chat; post user-only questions on
  the affected issue with options, a recommendation and the `user question` label,
  skip it until answered and continue with other work. Hosts state whether a pass
  may release. The label's general rule is proposed for Issueflow in
  solwation/github-dashboard#285.

## 0.2.0 — 2026-10-23

- Treat a request without a scope as one bounded pass: select and deliver eligible
  issues without asking which to take, batch user-only decisions at the end and stop
  without polling, idle watching or timers.
- Refresh the bundled Issueflow snapshot to `fec18cc` with its parent/sub-issue rules;
  the worker starting the first sub-issue labels the parent, the conductor removes the
  label and closes the parent, and a parent's label takes no capacity slot.
- Run independent issues concurrently up to host capacity in queue sessions and bounded
  passes; keep the smallest-team rules within one issue, make the conductor's own
  implementation a deliberate slot, queue expensive shared verification and isolate
  ports/servers per worktree. Report active workers/capacity and unused slots.

## 0.1.2 — 2026-10-23

- Shorten and wrap README diagram labels, use SVG text for label layout, and show
  project-defined technical procedures as hooks in every delivery phase.
- Add project hooks across planning, implementation, verification, review, delivery
  and follow-up, with triggers, procedures, ownership, evidence and required/optional
  outcomes; include a project template and an illustrative screenshot lifecycle.
- Check official stable releases/tags at conductor startup/resume with a bounded cache;
  always propose relevant bug fixes, keep other upgrades optional and imports reviewed.
- Document exact-revision comparisons, tag-only releases, mixed upgrades, deduplication
  and offline fallback without installing background automation.
- Define task-specific follow-up with an owner, evidence format, destination and
  timing; include visual, behavioral, documentation and deployment examples.
- Require issue completion evidence before closure and keep unavailable required
  acceptance open without implicitly starting monitoring.

## 0.1.1 — 2026-10-23

- Make resource conservation a default across models and runtimes: choose sufficient
  capability/effort explicitly where supported, keep context and delegation bounded.
- Escalate for a diagnosed gap, preserve existing work and return routine work to an
  economical setting without weakening acceptance, authorization or required checks.
- Include the resource decision and reassessment condition in the compact worker brief.

## 0.1.0 — 2026-10-23

- Extract a provider-independent conductor/worker workflow with local project policy.
- Plan the critical path briefly; delegate only work that saves elapsed time.
- Keep small issues in one delivery; split independently useful outcomes rather than
  splitting by file count, test/docs phase or an elapsed-time threshold alone.
- Choose risk-based checks, reuse valid evidence, review once and stop at acceptance.
- Separate queue coordination and worker briefs from the everyday implementation path.
- Distribute reviewed releases as a pinned, squashed Git subtree; keep improvements central.
- Follow github-dashboard’s canonical Issueflow guide for GitHub label/state semantics.
