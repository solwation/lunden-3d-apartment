#!/usr/bin/env bash
# Classify and remove leftover worker checkouts (git worktrees or clones).
#
#   scripts/prune-worktrees.sh [options] ROOT...
#
# Scans ROOT and its subdirectories (two levels) for git checkouts and prints one
# line per checkout with its class. Nothing is changed unless --apply is given. A
# repository inside another checkout's working tree (a submodule, a vendored clone) is
# part of that checkout and is not listed on its own.
#
#   integrated  clean tree and every local commit (or its patch) is on the remote
#               main branch: removed with --apply
#   active      in use: locked with `git worktree lock` (unlock it to have it judged);
#               carries a claim marker (see below) whose issue is not known to be
#               closed; has no commits of its own and its HEAD changed within --min-age
#               (a fresh worker checkout); or references an open issue (a number ending
#               the branch name, or #N in unmerged commit subjects, looked up with gh):
#               never removed
#   unproven    uncommitted changes, commits whose patch is not on main, merges with
#               edits of their own (not just an automatic merge), or stash entries (in
#               a clone or a nested repository), with no open issue: removed with
#               --apply only together with --archive DIR, which first writes
#               DIR/<name>.bundle (local refs beyond main, each stash entry as
#               refs/orchestra-stash/<n>) and DIR/<name>.patch (tracked and untracked
#               changes), plus DIR/<name>__<subpath>.{bundle,patch} for any nested
#               git repository with unpublished work; when a name is taken in DIR, <name>
#               becomes <name>-2, -3, ... and nothing there is overwritten
#   protected   backs other worktrees or other clones' object stores (alternates), is
#               listed with --protect, or could not be checked (no remote main, failed
#               fetch, failed git status): never removed
#
# Claim marker: whoever creates a worker checkout writes <git-dir>/orchestra-claim
# (`git rev-parse --git-dir`; per worktree, outside the working tree, so it neither
# dirties the tree nor gets committed), for example
#     issue=owner/repo#57
#     session=host-model-20261108
# A marker counts without a GitHub remote or gh. It goes stale only when gh shows its
# issue closed; the checkout is then classified normally. Removing the checkout
# removes the marker.
#
# Options:
#   --apply          remove what the classes above allow
#   --archive DIR    preserve unproven checkouts in DIR before removal
#   --protect PATH   never remove this checkout (repeatable)
#   --no-fetch       use the remote-tracking refs as they are
#   --no-issues      do not consult gh; open issues cannot be detected
#   --min-age MIN    a checkout with no commits of its own whose HEAD changed less
#                    than MIN minutes ago is active (default 120; 0 disables)
#
# Requires bash, git and optionally gh. Exit status 0; failures are reported per line.
set -u

apply=0; archive=""; nofetch=0; noissues=0; minage=120; roots=(); protect=()
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) apply=1 ;;
    --archive) archive=$(realpath -m "$2"); shift ;;
    --protect) protect+=("$(realpath -m "$2")"); shift ;;
    --no-fetch) nofetch=1 ;;
    --no-issues) noissues=1 ;;
    --min-age) minage="$2"; shift ;;
    -h|--help) sed -n '2,/^[^#]/{/^#/p}' "$0"; exit 0 ;;
    *) roots+=("$1") ;;
  esac
  shift
done
[ ${#roots[@]} -eq 0 ] && { echo "usage: $0 [--apply] [--archive DIR] [--protect PATH] [--no-fetch] [--no-issues] [--min-age MIN] ROOT..." >&2; exit 2; }
command -v gh >/dev/null 2>&1 || noissues=1

declare -A issue_state   # "owner/repo#n" -> open|closed|unknown
declare -A fetched       # common git dir -> ok|failed (worktrees share one object store)
declare -A checked_protect

is_protected() { local p=$1; for q in "${protect[@]}"; do [ "$p" = "$q" ] && return 0; done; return 1; }

github_slug() { # from remote URL
  # accepts git@github.com:o/r and ssh:// or http(s):// URLs, with user info and port
  sed -nE 's#/$##; s#\.git$##
    s#^(git@github\.com[:/]|(ssh|https?)://([^@/]+@)?(ssh\.)?github\.com(:[0-9]+)?/)([^/]+/[^/]+)$#\6#p' <<<"$1"
}

lookup_issue() { # slug number -> state
  local key="$1#$2"
  if [ -z "${issue_state[$key]+x}" ]; then
    local s
    s=$(gh api "repos/$1/issues/$2" --jq .state 2>/dev/null) || s=unknown
    issue_state[$key]=$s
  fi
  printf '%s' "${issue_state[$key]}"
}

changes() { # dir -> number of uncommitted changes; fails when git status does
  # name the untracked mode: status.showUntrackedFiles=no would hide new files
  local out
  out=$(git -C "$1" status --porcelain --untracked-files=normal 2>/dev/null) || return 1
  printf '%s' "$out" | grep -c '' || true
}

new_work() { # dir base ref -> number of commits whose content is not on base
  local n m
  n=$(git -C "$1" cherry "$2" "$3" 2>/dev/null | grep -c '^+')
  # git cherry skips merges; one that differs from a clean automatic merge (a resolved
  # conflict, an extra edit) holds work of its own. More than two parents: assume so.
  for m in $(git -C "$1" rev-list --merges "$2..$3" 2>/dev/null); do
    if git -C "$1" rev-parse -q --verify "$m^3" >/dev/null 2>&1 ||
       [ -n "$(git -C "$1" show --no-ext-diff --format= --remerge-diff "$m" 2>/dev/null ||
               git -C "$1" show --no-ext-diff --format= --cc "$m" 2>/dev/null)" ]; then n=$((n + 1)); fi
  done
  printf '%s' "$n"
}

issue_nums() { # dir base head_branch refs -> sorted unique issue numbers
  local dir=$1 rbase=$2 hbr=$3 rrefs=$4 r
  {
    printf '%s\n' "$hbr" | grep -oE '[0-9]{1,6}$'
    for r in $rrefs; do
      case "$r" in refs/heads/*) printf '%s\n' "${r#refs/heads/}" | grep -oE '[0-9]{1,6}$' ;; esac
      if [ -n "$rbase" ]; then
        git -C "$dir" log --format=%s "$rbase..$r" 2>/dev/null
      else
        git -C "$dir" log --format=%s "$r" 2>/dev/null
      fi | grep -oE '#[0-9]+' | tr -d '#'
    done
  } | sort -un
}

nested_repos() { # dir -> nested git checkouts belonging to dir (submodules, nested clones)
  local dir=$1 dir_common=${common_of[$1]:-} g s s_common skip o
  [ -z "$dir_common" ] && dir_common=$(git -C "$dir" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
  while IFS= read -r g; do
    s=$(dirname "$g")
    s_common=$(git -C "$s" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || continue
    [ "$s_common" = "$dir_common" ] && continue
    skip=0
    for o in "${candidates[@]}"; do
      if [ "$o" != "$dir" ] && [ "${o#"$dir"/}" != "$o" ] && { [ "$s" = "$o" ] || [ "${s#"$o"/}" != "$s" ]; }; then skip=1; break; fi
    done
    [ $skip -eq 0 ] && printf '%s\n' "$s"
  done < <(find "$dir" -mindepth 2 -name .git \( -type d -o -type f \) 2>/dev/null | sort)
}

archive_patch() { # dir out [untracked_nested_rel...] -> writes binary patch via temp index
  local dir=$1 out=$2 gd tmpidx tree rc=0
  shift 2
  gd=$(git -C "$dir" rev-parse --absolute-git-dir 2>/dev/null) || return 1
  tmpidx=$(mktemp "${TMPDIR:-/tmp}/orchestra-idx.XXXXXX") || return 1
  if [ -f "$gd/index" ]; then cp -p "$gd/index" "$tmpidx" || { rm -f "$tmpidx"; return 1; }; else rm -f "$tmpidx"; fi
  tree=$(git -C "$dir" rev-parse -q --verify HEAD 2>/dev/null || git -C "$dir" hash-object -t tree /dev/null)
  local specs=(.)
  for ex in "$@"; do specs+=(":(exclude)$ex"); done
  GIT_INDEX_FILE="$tmpidx" git -C "$dir" add -A -- "${specs[@]}" >/dev/null 2>&1 &&
    GIT_INDEX_FILE="$tmpidx" git -C "$dir" diff --cached --binary "$tree" > "$out" 2>/dev/null || rc=1
  rm -f "$tmpidx"
  [ $rc -eq 0 ] && [ ! -s "$out" ] && rm -f "$out"
  return $rc
}

archive_repo_bundle() { # dir out base refs stashes -> writes bundle, cleans temp stash refs
  local dir=$1 out=$2 rbase=$3 rrefs=$4 rstashes=$5 i=0 rc=0 srefs=""
  while [ "$i" -lt "$rstashes" ]; do
    if git -C "$dir" update-ref "refs/orchestra-stash/$i" "stash@{$i}" 2>/dev/null; then
      srefs="$srefs refs/orchestra-stash/$i"
    else rc=1; break; fi
    i=$((i + 1))
  done
  if [ $rc -eq 0 ]; then
    if [ -n "$rbase" ]; then
      git -C "$dir" bundle create "$out" $rrefs $srefs "^$rbase" >/dev/null 2>&1 || rc=1
    else
      git -C "$dir" bundle create "$out" $rrefs $srefs >/dev/null 2>&1 || rc=1
    fi
  fi
  for sr in $srefs; do git -C "$dir" update-ref -d "$sr" 2>/dev/null || true; done
  return $rc
}

# collect candidate checkouts: ROOT itself, ROOT/*, ROOT/*/*
candidates=()
for r in "${roots[@]}"; do
  r=$(realpath -m "$r"); [ -d "$r" ] || continue
  while IFS= read -r g; do candidates+=("$(dirname "$g")"); done < <(find "$r" -mindepth 1 -maxdepth 3 -name .git \( -type d -o -type f \) 2>/dev/null; [ -e "$r/.git" ] && echo "$r/.git")
done
# unique, sorted, never an empty path: `git -C ""` would act on the current directory
if [ ${#candidates[@]} -gt 0 ]; then
  mapfile -t candidates < <(printf '%s\n' "${candidates[@]}" | awk 'NF && !seen[$0]++' | sort)
fi

# a repository nested in another checkout's working tree (a submodule, a vendored clone)
# belongs to that checkout and is never classified or removed on its own; a worktree of
# the enclosing repository (its common git dir) is a separate checkout and stays
declare -A common_of
for d in "${candidates[@]}"; do
  common_of[$d]=$(git -C "$d" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
done
kept=()
for d in "${candidates[@]}"; do
  nested=0
  for o in "${candidates[@]}"; do
    if [ "$o" != "$d" ] && [ "${d#"$o"/}" != "$d" ] && [ "${common_of[$d]}" != "${common_of[$o]}" ]; then nested=1; break; fi
  done
  [ $nested -eq 0 ] && kept+=("$d")
done
candidates=(${kept[@]+"${kept[@]}"})

# main repositories that back worktrees, and clones whose object store another clone
# borrows (git clone --reference/--shared), are protected: removing them breaks the rest
for d in "${candidates[@]}"; do
  [ -n "$d" ] || continue
  common=$(git -C "$d" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || continue
  [ -f "$d/.git" ] && { main=$(dirname "$common"); checked_protect[$main]=1; }
  alt="$common/objects/info/alternates"
  [ -f "$alt" ] && while IFS= read -r a; do [ -n "$a" ] && checked_protect[$(dirname "$(dirname "$a")")]=1; done < "$alt"
done
for m in "${!checked_protect[@]}"; do protect+=("$m"); done

printf '%-10s %6s  %-60s %-30s %5s %5s %4s  %s\n' CLASS MB DIR BRANCH DIRTY AHEAD NEW ISSUES
total_mb=0; freed_mb=0; n_int=0; n_act=0; n_unp=0; n_prot=0; n_removed=0

for d in "${candidates[@]}"; do
  [ -n "$d" ] || continue
  name=$(basename "$d"); parent=$(basename "$(dirname "$d")")
  short=$(printf '%s' "$d" | sed "s#^$HOME#~#")
  mb=$(du -xsm "$d" 2>/dev/null | cut -f1); total_mb=$((total_mb + mb))
  kind=repo; [ -f "$d/.git" ] && kind=wt
  remote=$(git -C "$d" remote 2>/dev/null | grep -m1 -x origin || git -C "$d" remote 2>/dev/null | head -1)
  url=$(git -C "$d" remote get-url "$remote" 2>/dev/null); slug=$(github_slug "$url")
  branch=$(git -C "$d" symbolic-ref --short -q HEAD 2>/dev/null || echo "(detached)")
  class=""; note=""
  if is_protected "$d"; then class=protected; note="protected"; fi

  base=""
  if [ -z "$class" ] && [ -n "$remote" ]; then
    common=$(git -C "$d" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
    if [ $nofetch -eq 0 ] && [ -z "${fetched[$common]+x}" ]; then
      fetched[$common]=ok; git -C "$d" fetch -q "$remote" 2>/dev/null || fetched[$common]=failed
    fi
    # an old remote-tracking main proves nothing about the checkout
    [ "${fetched[$common]:-}" = failed ] && { class=protected; note="fetch failed"; }
    for b in main master; do git -C "$d" rev-parse -q --verify "refs/remotes/$remote/$b" >/dev/null 2>&1 && { base="$remote/$b"; break; }; done
  fi
  if [ -z "$class" ] && [ -z "$base" ]; then class=protected; note="${note:-no remote main}"; fi

  dirty=0; ahead=0; new=0; stashes=0; issues=""
  top_dirty=0; top_ahead=0; top_stashes=0
  sub_dirs=(); sub_dirty=(); sub_ahead=(); sub_stashes=(); sub_base=(); sub_refs=()
  if [ -z "$class" ]; then
    # an unreadable checkout is not a clean one
    top_dirty=$(changes "$d") || { top_dirty=0; class=protected; note="git status failed"; }
    dirty=$top_dirty
    # a clone's stash is lost with it; a worktree's lives in the shared git dir
    if [ $kind = repo ]; then
      top_stashes=$(git -C "$d" stash list 2>/dev/null | wc -l)
      stashes=$top_stashes
      [ "$top_stashes" -gt 0 ] && note="${note:+$note; }$top_stashes stash entries"
    fi
    # a clone owns every local branch; a worktree only its own HEAD
    refs=HEAD; [ $kind = repo ] && refs="$(git -C "$d" for-each-ref --format='%(refname)' refs/heads)$( [ "$branch" = "(detached)" ] && echo " HEAD")"
    for ref in $refs; do
      top_ahead=$((top_ahead + $(git -C "$d" rev-list --count "$base..$ref" 2>/dev/null || echo 0)))
      new=$((new + $(new_work "$d" "$base" "$ref")))
    done
    ahead=$top_ahead
    nums=$(issue_nums "$d" "$base" "$branch" "$refs")
    open=0
    for n in $nums; do
      st=unknown
      if [ $noissues -eq 0 ] && [ -n "$slug" ]; then st=$(lookup_issue "$slug" "$n"); fi
      issues="$issues#$n:${st:0:1} "
      [ "$st" = open ] && open=1
    done

    # nested git repositories (submodules, nested clones) are removed with $d, so inspect them too
    mapfile -t sub_dirs < <(nested_repos "$d")
    for idx in "${!sub_dirs[@]}"; do
      s=${sub_dirs[$idx]}; rel=${s#"$d"/}
      s_remote=$(git -C "$s" remote 2>/dev/null | grep -m1 -x origin || git -C "$s" remote 2>/dev/null | head -1)
      s_url=$(git -C "$s" remote get-url "$s_remote" 2>/dev/null); s_slug=$(github_slug "$s_url"); [ -z "$s_slug" ] && s_slug=$slug
      s_common=$(git -C "$s" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
      if [ -n "$s_remote" ] && [ $nofetch -eq 0 ] && [ -n "$s_common" ] && [ -z "${fetched[$s_common]+x}" ]; then
        fetched[$s_common]=ok; git -C "$s" fetch -q "$s_remote" 2>/dev/null || fetched[$s_common]=failed
      fi
      if [ -n "$s_common" ] && [ "${fetched[$s_common]:-}" = failed ]; then
        class=protected; note="${note:+$note; }nested $rel fetch failed"; break
      fi
      s_b=""
      if [ -n "$s_remote" ]; then
        for b in main master; do git -C "$s" rev-parse -q --verify "refs/remotes/$s_remote/$b" >/dev/null 2>&1 && { s_b="$s_remote/$b"; break; }; done
      fi
      gitlink=$(git -C "$d" rev-parse -q --verify "$base:$rel" 2>/dev/null || true)
      if [ -n "$gitlink" ] && ! git -C "$s" cat-file -e "$gitlink^{commit}" 2>/dev/null; then gitlink=""; fi
      [ -z "$s_b" ] && [ -n "$gitlink" ] && s_b=$gitlink
      if [ -n "$s_remote" ] && [ -z "$s_b" ]; then
        class=protected; note="${note:+$note; }nested $rel no remote main"; break
      fi
      if ! s_d=$(changes "$s"); then
        class=protected; note="${note:+$note; }nested $rel git status failed"; break
      fi
      s_st=$(git -C "$s" stash list 2>/dev/null | wc -l)
      [ "$s_st" -gt 0 ] && note="${note:+$note; }$rel: $s_st stash entries"
      s_br=$(git -C "$s" symbolic-ref --short -q HEAD 2>/dev/null || echo "(detached)")
      s_rf="$(git -C "$s" for-each-ref --format='%(refname)' refs/heads)$( [ "$s_br" = "(detached)" ] && git -C "$s" rev-parse -q --verify HEAD >/dev/null 2>&1 && echo " HEAD")"
      s_ah=0; s_nw=0
      if [ -n "$s_b" ]; then
        for s_ref in $s_rf; do
          if [ -n "$gitlink" ] && git -C "$s" merge-base --is-ancestor "$s_ref" "$gitlink" 2>/dev/null; then continue; fi
          s_ah=$((s_ah + $(git -C "$s" rev-list --count "$s_b..$s_ref" 2>/dev/null || echo 0)))
          s_nw=$((s_nw + $(new_work "$s" "$s_b" "$s_ref")))
        done
      elif [ -n "$s_rf" ]; then
        s_ah=$(git -C "$s" rev-list --count $s_rf 2>/dev/null || echo 0)
        s_nw=$s_ah
      fi
      s_nums=$(issue_nums "$s" "$s_b" "$s_br" "$s_rf")
      for n in $s_nums; do
        st=unknown
        if [ $noissues -eq 0 ] && [ -n "$s_slug" ]; then st=$(lookup_issue "$s_slug" "$n"); fi
        issues="$issues$rel#$n:${st:0:1} "
        [ "$st" = open ] && open=1
      done
      dirty=$((dirty + s_d)); ahead=$((ahead + s_ah)); new=$((new + s_nw)); stashes=$((stashes + s_st))
      sub_dirty[$idx]=$s_d; sub_ahead[$idx]=$s_ah; sub_stashes[$idx]=$s_st; sub_base[$idx]=$s_b; sub_refs[$idx]=$s_rf
    done

    if [ -z "$class" ]; then
      if [ $open -eq 1 ]; then class=active
      elif [ "$dirty" -eq 0 ] && [ "$new" -eq 0 ] && [ "$stashes" -eq 0 ]; then class=integrated
      else class=unproven; fi
    fi

    # in use without evidence in git yet: a lock, a claim marker, or a fresh checkout
    gitdir=$(git -C "$d" rev-parse --absolute-git-dir 2>/dev/null)
    if [ "$class" != protected ] && [ $kind = wt ] && [ -f "$gitdir/locked" ]; then
      class=active; lock=$(head -1 "$gitdir/locked"); note="${note:+$note; }locked${lock:+: $lock}"
    fi
    claim="$gitdir/orchestra-claim"
    if [ "$class" != active ] && [ -n "$gitdir" ] && [ -f "$claim" ]; then
      ci=$(sed -n 's/^issue=//p' "$claim" | head -1 | tr -d '[:space:]')
      cs=$(sed -n 's/^session=//p' "$claim" | head -1 | tr -d '[:space:]')
      cslug=${ci%#*}; cnum=${ci##*#}; [ "$cslug" = "$ci" ] && cslug=""; [ -z "$cslug" ] && cslug=$slug
      st=unknown
      if [ $noissues -eq 0 ] && [ -n "$cslug" ] && [[ "$cnum" =~ ^[0-9]+$ ]]; then st=$(lookup_issue "$cslug" "$cnum"); fi
      if [ "$st" = closed ]; then note="${note:+$note; }stale claim ${ci:-?}, issue closed"
      else class=active; note="${note:+$note; }claim ${ci:-?}${cs:+ $cs}"; fi
    fi
    if [ "$class" != active ] && [ "$ahead" -eq 0 ] && [ "$minage" -gt 0 ] && [ -n "$gitdir" ]; then
      changed=$(stat -c %Y "$gitdir/HEAD" "$gitdir/logs/HEAD" 2>/dev/null | sort -n | tail -1)
      if [ -n "$changed" ] && [ $(( $(date +%s) - changed )) -lt $((minage * 60)) ]; then
        class=active; note="${note:+$note; }fresh, no commits, HEAD changed $(( ($(date +%s) - changed) / 60 )) min ago"
      fi
    fi
  fi

  printf '%-10s %6s  %-60s %-30s %5s %5s %4s  %s %s\n' "$class" "$mb" "$short" "$branch" "$dirty" "$ahead" "$new" "$issues" "${note:+($note)}"
  case $class in integrated) n_int=$((n_int+1));; active) n_act=$((n_act+1));; unproven) n_unp=$((n_unp+1));; *) n_prot=$((n_prot+1));; esac

  # ---- apply ----
  [ $apply -eq 1 ] || continue
  remove=0
  if [ "$class" = integrated ]; then remove=1
  elif [ "$class" = unproven ] && [ -n "$archive" ]; then
    mkdir -p "$archive"
    # an earlier archive (another project, an earlier prune) is never overwritten
    stem="$archive/${parent}__${name}"; k=2
    while [ -n "$(ls "$stem".bundle "$stem".patch "${stem}__"* 2>/dev/null)" ]; do
      stem="$archive/${parent}__${name}-$k"; k=$((k + 1))
    done
    ok=1
    refs=HEAD; [ $kind = repo ] && refs="$(git -C "$d" for-each-ref --format='%(refname)' refs/heads)$( [ "$branch" = "(detached)" ] && echo " HEAD")"
    if [ "$top_ahead" -gt 0 ] || [ "$top_stashes" -gt 0 ]; then
      archive_repo_bundle "$d" "$stem.bundle" "$base" "$refs" "$top_stashes" || ok=0
    fi
    if [ "$top_dirty" -gt 0 ]; then
      top_ex=()
      for s in ${sub_dirs[@]+"${sub_dirs[@]}"}; do
        rel=${s#"$d"/}
        git -C "$d" ls-files --error-unmatch -- "$rel" >/dev/null 2>&1 || top_ex+=("$rel")
      done
      archive_patch "$d" "$stem.patch" ${top_ex[@]+"${top_ex[@]}"} || ok=0
    fi
    for idx in "${!sub_dirs[@]}"; do
      s=${sub_dirs[$idx]}; rel=${s#"$d"/}
      sub_stem="${stem}__${rel//\//__}"
      if [ "${sub_ahead[$idx]:-0}" -gt 0 ] || [ "${sub_stashes[$idx]:-0}" -gt 0 ]; then
        archive_repo_bundle "$s" "$sub_stem.bundle" "${sub_base[$idx]}" "${sub_refs[$idx]}" "${sub_stashes[$idx]}" || ok=0
      fi
      if [ "${sub_dirty[$idx]:-0}" -gt 0 ]; then
        s_ex=()
        for s2 in ${sub_dirs[@]+"${sub_dirs[@]}"}; do
          if [ "$s2" != "$s" ] && [ "${s2#"$s"/}" != "$s2" ]; then
            rel2=${s2#"$s"/}
            git -C "$s" ls-files --error-unmatch -- "$rel2" >/dev/null 2>&1 || s_ex+=("$rel2")
          fi
        done
        archive_patch "$s" "$sub_stem.patch" ${s_ex[@]+"${s_ex[@]}"} || ok=0
      fi
    done
    archived_files=$(ls "$stem".bundle "$stem".patch "${stem}__"*.bundle "${stem}__"*.patch 2>/dev/null | tr '\n' ' ')
    [ -z "$archived_files" ] && ok=0
    if [ $ok -eq 1 ]; then remove=1; echo "           archived -> $archived_files"; else echo "           ARCHIVE FAILED, kept"; fi
  fi
  [ $remove -eq 1 ] || continue
  if [ $kind = wt ]; then
    main=$(dirname "$(git -C "$d" rev-parse --path-format=absolute --git-common-dir)")
    if git -C "$main" worktree remove --force "$d" >/dev/null 2>&1 || { rm -rf "$d" && git -C "$main" worktree prune; }; then
      # integrated: its commits are on main, merged as they are or as patches (rebase, cherry-pick)
      if [ "$branch" != "(detached)" ] && { git -C "$main" merge-base --is-ancestor "$branch" "$base" 2>/dev/null ||
           { git -C "$main" cherry "$base" "$branch" >/dev/null 2>&1 && [ "$(new_work "$main" "$base" "$branch")" -eq 0 ]; }; }; then
        git -C "$main" branch -D "$branch" >/dev/null 2>&1 && echo "           removed worktree and integrated branch $branch"
      elif [ "$branch" = "(detached)" ]; then echo "           removed worktree"
      else echo "           removed worktree (branch $branch kept, not on main)"; fi
      n_removed=$((n_removed+1)); freed_mb=$((freed_mb+mb))
    else echo "           REMOVE FAILED"; fi
  else
    if rm -rf "$d"; then echo "           removed clone"; n_removed=$((n_removed+1)); freed_mb=$((freed_mb+mb)); else echo "           REMOVE FAILED"; fi
  fi
  rmdir "$(dirname "$d")" 2>/dev/null && echo "           removed empty $(dirname "$d" | sed "s#^$HOME#~#")"
done

echo
echo "checkouts: ${#candidates[@]} (${total_mb} MB)  integrated: $n_int  active: $n_act  unproven: $n_unp  protected: $n_prot"
if [ $apply -eq 1 ]; then echo "removed: $n_removed (${freed_mb} MB)"; else echo "dry run; add --apply to remove integrated checkouts, --archive DIR to also preserve and remove unproven ones"; fi
