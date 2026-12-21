# Issue workflow authority

For GitHub projects, follow **Issue workflow instructions** from
[solwation/github-dashboard/public/ISSUEFLOW.md](https://github.com/solwation/github-dashboard/blob/main/public/ISSUEFLOW.md).
This is the guide shown by that dashboard, and the source of truth for priority,
work labels, ownership metadata, reopening and closure semantics. Do not maintain a
competing interpretation in the orchestra or copy the dashboard's own deployment
workflow: its project's internal AI.md and orchestra skill are not this public guide.

At session start, check the current guide once against the bundled snapshot and
record the result. Check the change commit first: it usually settles the question
without loading the guide's text. Use a GitHub connector, an authenticated checkout or
(with GitHub CLI):

```sh
# 1. The file's latest change commit (not main's SHA, which moves on every commit)
gh api 'repos/solwation/github-dashboard/commits?path=public/ISSUEFLOW.md&per_page=1' --jq '.[0].sha'
# 2. Only if that differs from the snapshot's commit below: compare the content in
#    the shell (silent on no difference) instead of reading both texts
gh api -H 'Accept: application/vnd.github.raw+json' \
  'repos/solwation/github-dashboard/contents/public/ISSUEFLOW.md?ref=<sha>' |
  diff - <path to>/issueflow/ISSUEFLOW.md
```

Record "identical to snapshot `<snapshot rev>`" when the commit equals the snapshot's,
or the content does, otherwise the file's change commit. On a difference, follow the
fetched guide and create (or reuse) an issue in `solwation/dirigenten-och-orkestern`
(a consumer may use its upstream proposal channel) to refresh the snapshot, instead of
reinterpreting rules. Read the guide's text when a label, priority or closure rule is
needed, not to perform the check, and then only up to its stop-reading marker unless
the question concerns the dashboard's own detection, timing or custom labels.

The reviewed [bundled snapshot](issueflow/ISSUEFLOW.md) is byte-for-byte from the file's
change commit `b6a600176a8e37d9a2ca4fec1588f4b418359c8a`, with its
[license](issueflow/LICENSE.md).
Use it if the source is temporarily unreachable, disclose the fallback and retry on
resume; do not interpret failure as a policy change. Keep one resolved guide per
session instead of fetching it per label operation. Re-read after an explicit user
policy update. Refresh the snapshot/provenance in a shared release when upstream
changes; consumers then receive the same reviewed offline fallback.

The guide is the home of label, priority, state and timing rules, including the
`integration-ready` handoff and its exact transitions. Follow the orchestra's
[handoff procedure](ORCHESTRA.md#handoff-for-integration) to retain integration ownership
and evidence without holding a worker slot. Host/user constraints such as a
child-priority ceiling still apply; local dashboard settings are not remotely
discoverable workflow permissions.

The cited guide currently documents **GitHub**, not GitLab. Other issue trackers need
an explicit host adapter for their API, states and label mapping; do not claim that
GitHub issue-event timing or endpoints work there. The conductor/worker method itself
is tracker-independent.
