#!/bin/sh
# Publish the release that the commit at HEAD describes: tag and GitHub release in one call.
#
#   scripts/publish-release.sh --check   validate only; needs git, no network and no token
#   scripts/publish-release.sh           validate, publish and verify; needs gh with write
#                                        access (.github/workflows/release.yml runs this)
#
# HEAD must have the subject "Release vX.Y.Z — <subtitle>", which becomes the title. The
# CHANGELOG section of that version becomes the notes. Exits 1 without publishing when
# something does not match. Safe to run again: a tag already on HEAD only gets the release
# it lacks, and an existing tag is never moved.
set -u
repo=solwation/dirigenten-och-orkestern
cd "$(dirname "$0")/.." || exit 1
stop() { echo "NOT RELEASED: $1" >&2; exit 1; }

subject=$(git log -1 --format=%s)
echo "$subject" | grep -Eq '^Release v[0-9]+\.[0-9]+\.[0-9]+ — .+$' ||
  stop "the subject of HEAD is not 'Release vX.Y.Z — <subtitle>': $subject"
title=${subject#Release }
tag=${title%% *}
version=${tag#v}
head=$(git rev-parse HEAD)

# nothing may be left under Unreleased, or it would be tagged without being listed
first=$(awk '/^## Unreleased$/ { found = 1; next } found && NF { print; exit }' CHANGELOG.md)
echo "$first" | grep -Eq "^## $version — [0-9]{4}-[0-9]{2}-[0-9]{2}\$" ||
  stop "CHANGELOG.md: the line after '## Unreleased' is not '## $version — YYYY-MM-DD': $first"

work=$(mktemp -d) || exit 1
temporary_tag=""
cleanup() {
  [ -z "$temporary_tag" ] || git tag -d "$temporary_tag" >/dev/null 2>&1
  temporary_tag=""
}
trap 'cleanup; rm -rf "$work"' EXIT
awk -v heading="$first" '$0 == heading { found = 1; next } found && /^## / { exit } found' \
  CHANGELOG.md > "$work/notes"
grep -q '[^[:space:]]' "$work/notes" || stop "CHANGELOG.md: the section for $version is empty"

if tagged=$(git rev-parse -q --verify "refs/tags/$tag^{commit}"); then
  [ "$tagged" = "$head" ] || stop "$tag already exists on another commit ($tagged)"
else
  git tag "$tag" || exit 1 # local only, so that check-release.sh can judge the new version
  temporary_tag=$tag
fi
git tag -l 'v[0-9]*.[0-9]*.[0-9]*' > "$work/tags"
[ "$(sort -V "$work/tags" | tail -n 1)" = "$tag" ] || stop "$tag is not newer than every tag"
RELEASES_FILE="$work/tags" sh scripts/check-release.sh > "$work/check" ||
  stop "$(cat "$work/check")"
cleanup
if [ "${1:-}" = --check ]; then echo "READY: $title"; exit 0; fi

gh api --paginate "repos/$repo/releases" --jq '.[].tag_name' > "$work/releases" ||
  stop "could not list GitHub releases"
if grep -qx "$tag" "$work/releases"; then
  echo "$tag already has a GitHub release"
else
  gh release create "$tag" --repo "$repo" --target "$head" --title "$title" \
    --notes-file "$work/notes" || stop "GitHub refused the release"
fi

# read it back; the API can lag a few seconds behind
for delay in 3 6 12 0; do
  git fetch -q origin "refs/tags/$tag:refs/tags/$tag" &&
    [ "$(git rev-parse "refs/tags/$tag^{commit}")" = "$head" ] &&
    sh scripts/check-release.sh && exit 0
  sleep "$delay"
done
echo "PUBLISHED, but the result could not be verified: run scripts/check-release.sh" >&2
exit 1
