#!/usr/bin/env python3
"""Do a queue session's empty polls without waking the conductor.

Polls the open issues (and pull requests) of each repository every --interval
seconds through the GitHub CLI and exits as soon as something changed, so the
conductor spends a model turn only on a change, the idle deadline or a failure:

  exit 0  change: an open item appeared, disappeared or has a newer updated_at
          than the baseline or --since
  exit 3  deadline reached without a change
  exit 4  --max-failures consecutive fetches failed (never an empty queue)

The baseline is the first successful fetch. Pass --since with the time of the
conductor's last complete fetch so an item that changed in between is reported
at once instead of becoming part of the baseline. The script only detects
changes; the conductor still makes its own complete fetch before every
selection, claim and idle exit.

  python3 scripts/wait-queue.py --repo owner/name --interval 300 \
      --deadline 2026-12-04T07:56:00+01:00 --since 2026-12-04T07:00:00+01:00
"""
import argparse
from datetime import datetime, timezone
import subprocess
import sys
import time

CHANGE, DEADLINE, FAILED = 0, 3, 4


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


def wait(repos, interval, deadline, since=None, max_failures=3,
         fetcher=fetch, sleep=time.sleep, clock=time.time, log=print):
    baseline = None
    failures = 0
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
            change = describe(current if baseline is None else baseline, current,
                              since if baseline is None else None)
            if change:
                log(f"CHANGE: {change}")
                return CHANGE
            baseline = current
        remaining = deadline - clock()
        if remaining <= 0:
            log("DEADLINE: no change")
            return DEADLINE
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
    args = parser.parse_args(argv)
    return wait(args.repo, args.interval, args.deadline, args.since,
                args.max_failures)


if __name__ == "__main__":
    sys.exit(main())
