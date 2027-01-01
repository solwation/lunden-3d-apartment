#!/bin/sh
# Save unfinished work where another session can find it: commit it and push it to the
# issue's branch on origin.
#
#   scripts/checkpoint.sh [-m "done so far; next: the next step"] [--branch NAME] [NEW-FILE...]
#
# Run it in the issue's own checkout. Issue and session come from the claim marker,
# <git-dir>/orchestra-claim (issue=owner/repo#57, session=<session ID>). The branch is
# orkester/issue-57 unless --branch, or a branch=NAME line in the marker, names another, such
# as the one a platform assigned.
#
# All changes to tracked files are committed. A new file is added only when it is named:
# a push can make it public, so the others are listed instead. Without changes, and when
# the branch on origin already has every commit, nothing happens; an empty commit is no
# sign of progress. A commit that is only on another branch is pushed to this one too.
# Never forces a push.
#
# After an automatic save by checkpoint-hook.py, -m without changes adds the description that
# the save lacks, as an empty commit.
#
#   exit 0  pushed, or nothing new to push
#   exit 1  not pushed; a commit already made is kept in this checkout
#   exit 2  wrong use, or no claim marker
#   exit 3  the branch on origin has commits that this checkout lacks: reread the claim
set -u
fail() { code=$1; shift; echo "NOT PUSHED: $*" >&2; exit "$code"; }

message=""; branch=""
while [ $# -gt 0 ]; do
  case "$1" in
    -m|--branch)
      [ $# -ge 2 ] && [ -n "$2" ] || fail 2 "$1 needs a value"
      if [ "$1" = -m ]; then message=$2; else branch=$2; fi
      shift 2 ;;
    -h|--help) sed -n '2,/^[^#]/{/^#/p;}' "$0"; exit 0 ;;
    --) shift; break ;;
    -*) fail 2 "unknown option $1" ;;
    *) break ;;
  esac
done

gitdir=$(git rev-parse --absolute-git-dir 2>/dev/null) || fail 2 "not in a git checkout"
field() { sed -n "s/^$1=//p" "$gitdir/orchestra-claim" 2>/dev/null | head -n 1 | tr -d '[:space:]'; }
issue=$(field issue); session=$(field session); number=${issue##*#}
case $number in ''|*[!0-9]*) fail 2 "no issue=owner/repo#N in $gitdir/orchestra-claim" ;; esac
[ -n "$session" ] || fail 2 "no session=<session ID> in $gitdir/orchestra-claim"
[ -n "$branch" ] || branch=$(field branch)
[ -n "$branch" ] || branch=orkester/issue-$number
git check-ref-format "refs/heads/$branch" || fail 2 "$branch is not a valid branch name"
for name in "$branch" "$(git symbolic-ref -q --short HEAD)"; do
  case $name in main|master) fail 2 "unfinished work never goes on $name" ;; esac
done
[ -z "$(git ls-files -u)" ] || fail 1 "resolve the merge conflicts first"

git add -u || fail 1 "could not add the changes"
if [ $# -gt 0 ]; then git add -- "$@" || fail 1 "could not add the named files"; fi
trailer() { git log -1 --format="%(trailers:key=$1,valueonly,separator=%x2C)"; }
describe=""
if [ -n "$message" ] && [ "$(trailer Orchestra-Save)" = automatic ]; then describe=--allow-empty; fi
if [ -n "$describe" ] || ! git diff --cached --quiet; then
  printf 'WIP #%s: %s\n\nOrchestra-Session: %s\n' "$number" "${message:-work in progress}" \
    "$session" |
    git commit -q $describe -F - || fail 1 "the commit was refused, for example by a commit hook"
fi
git ls-files --others --exclude-standard --full-name "$(git rev-parse --show-toplevel)" |
  sed 's/^/not included, name it to add it: /'

# Nothing to save: HEAD is already in the default branch, or in the issue's branch as it is
# on origin now. Another remote branch that holds HEAD does not count: nobody looks there.
saved() {
  for base in HEAD main master; do
    git merge-base --is-ancestor HEAD "refs/remotes/origin/$base" 2>/dev/null && return 0
  done
  git fetch -q origin "refs/heads/$branch" 2>/dev/null &&
    git merge-base --is-ancestor HEAD FETCH_HEAD
}
if saved; then
  echo "Nothing new to push"; exit 0
fi
if output=$(git push origin "HEAD:refs/heads/$branch" 2>&1); then
  echo "PUSHED $(git rev-parse --short HEAD) to $branch"; exit 0
fi
# the commit is safe here; find out whether somebody else has continued on the branch
if git fetch -q origin "refs/heads/$branch" 2>/dev/null &&
   ! git merge-base --is-ancestor FETCH_HEAD HEAD; then
  git log -1 --format="$branch on origin: %h, %cI, %(trailers:key=Orchestra-Session,separator=%x2C)" FETCH_HEAD >&2
  fail 3 "$branch has commits that this checkout lacks. Reread the claim on the issue:" \
    "if it is still yours, merge origin's branch and run this again; otherwise stop"
fi
fail 1 "$output"
