#!/usr/bin/env python3
"""Do a queue session's empty polls without waking the conductor.

Polls the open issues (and pull requests) of each repository every --interval
seconds through the GitHub CLI and exits as soon as something changed, so the
conductor spends a model turn only on a change, the idle deadline or a failure:

  exit 0  change: an open item appeared, disappeared or has a newer updated_at
          than the baseline or --since
  exit 3  deadline reached without a change
  exit 4  --max-failures consecutive fetches failed, or the last fetch before the
          deadline or --max-wait did (never an empty queue)
  exit 5  --max-wait seconds passed without a change, before the deadline:
          run the same command again

The baseline is the first successful fetch. Pass --since with the time of the
conductor's last complete fetch so an item that changed in between is reported
at once instead of becoming part of the baseline. The script only detects
changes; the conductor still makes its own complete fetch before every
selection, claim and idle exit.

  python3 scripts/wait-queue.py --repo owner/name --interval 300 \
      --deadline 2026-12-04T07:56:00+01:00 --since 2026-12-04T07:00:00+01:00

A runtime that is woken when a background command exits runs this in the
background. A runtime that is not runs it in the foreground with --max-wait a
little under its command timeout and repeats the unchanged command on exit 5,
so the wait costs one model turn per command instead of one per minute. Keep
--since in that form: every call starts with a new baseline, and --since is
what reports an item that changed between two calls. An item closed between
two calls is not reported; that never hides startable work.

  python3 scripts/wait-queue.py --repo owner/name --max-wait 540 \
      --deadline 2026-12-04T07:56:00+01:00 --since 2026-12-04T07:00:00+01:00

Pass the coordination issue with --ignore-issue: sessions that share a queue keep their
status comments there, and each update would otherwise wake every other session. A change
in only ignored issues does not end the wait; with another change they are named too.
"""
import argparse
from datetime import datetime, timezone
import subprocess
import sys
import time

CHANGE, DEADLINE, FAILED, WAITING = 0, 3, 4, 5


def parse_time(value):
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.astimezone()
    return moment.timestamp()


def fetch(repo):
    """Return {(repo, number): updated_at} for every open issue and PR."""
    output = subprocess.run(
        ["gh", "api", "--paginate",
         f"repos/{repo}/issues?state=open&per_page=100",
         "--jq", '.[] | "\\(.number) \\(.updated_at)"'],
        check=True, capture_output=True, text=True, timeout=120,
    ).stdout
    items = {}
    for line in output.splitlines():
        number, updated = line.split()
        items[(repo, int(number))] = updated
    return items


def snapshot(repos, fetcher):
    items = {}
    for repo in repos:
        items.update(fetcher(repo))
    return items


def describe(old, new, since):
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    updated = sorted(key for key in set(old) & set(new) if old[key] != new[key])
    if since is not None:
        updated += sorted(key for key in set(new) - set(updated) - set(added)
                          if parse_time(new[key]) > since)
    parts = []
    for label, keys in (("new", added), ("closed", removed), ("updated", updated)):
        if keys:
            parts.append(label + " " + ", ".join(f"{r}#{n}" for r, n in keys))
    return "; ".join(parts)


def parse_ignored(values, repos):
    """{(repo, number)} for values such as 12 or owner/name#12."""
    ignored = set()
    for value in values:
        repo, separator, number = value.rpartition("#")
        if not number.isdigit():
            raise ValueError(f"--ignore-issue {value}: expected N or owner/name#N")
        if not separator:
            if len(repos) > 1:
                raise ValueError(f"--ignore-issue {value}: with several --repo, "
                                 "write owner/name#N")
            repo = repos[0]
        if repo not in repos:
            raise ValueError(f"--ignore-issue {value}: {repo} is not a --repo")
        ignored.add((repo, int(number)))
    return ignored


def without(items, ignored):
    return {key: updated for key, updated in items.items() if key not in ignored}


def wait(repos, interval, deadline, since=None, max_failures=3,
         fetcher=fetch, sleep=time.sleep, clock=time.time, log=print,
         max_wait=None, ignored=frozenset()):
    baseline = None
    failures = 0
    started = clock()
    while True:
        try:
            current = snapshot(repos, fetcher)
        except (subprocess.SubprocessError, OSError, ValueError) as error:
            failures += 1
            log(f"fetch failed ({failures}/{max_failures}): {error}", file=sys.stderr)
            if failures >= max_failures:
                log(f"FAILED: {failures} consecutive fetches failed")
                return FAILED
        else:
            failures = 0
            old = current if baseline is None else baseline
            after = since if baseline is None else None
            if describe(without(old, ignored), without(current, ignored), after):
                log(f"CHANGE: {describe(old, current, after)}")
                return CHANGE
            # the first baseline stays: only ignored issues can differ from it
            baseline = old
        remaining = deadline - clock()
        if remaining <= 0:
            if failures:
                log(f"FAILED: deadline reached, the last {failures} fetches failed")
                return FAILED
            log("DEADLINE: no change")
            return DEADLINE
        if max_wait is not None:
            left = max_wait - (clock() - started)
            if left <= 0:
                if failures:
                    log(f"FAILED: the last {failures} fetches failed")
                    return FAILED
                log("WAITING: no change yet, run the same command again")
                return WAITING
            remaining = min(remaining, left)
        sleep(min(interval, remaining))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", action="append", required=True,
                        help="owner/name; repeat for several queues")
    parser.add_argument("--interval", type=float, default=300,
                        help="seconds between polls (default 300)")
    parser.add_argument("--deadline", required=True, type=parse_time,
                        help="ISO 8601 time at which to stop waiting")
    parser.add_argument("--since", type=parse_time,
                        help="ISO 8601 time of the conductor's last complete fetch")
    parser.add_argument("--max-failures", type=int, default=3)
    parser.add_argument("--max-wait", type=float,
                        help="return with exit 5 after this many seconds without a "
                             "change; for a foreground wait under a command timeout")
    parser.add_argument("--ignore-issue", action="append", default=[],
                        metavar="N or owner/name#N",
                        help="coordination issue whose changes alone do not end the "
                             "wait; repeatable")
    args = parser.parse_args(argv)
    try:
        ignored = parse_ignored(args.ignore_issue, args.repo)
    except ValueError as error:
        parser.error(str(error))
    return wait(args.repo, args.interval, args.deadline, args.since,
                args.max_failures, max_wait=args.max_wait, ignored=ignored)


if __name__ == "__main__":
    sys.exit(main())
