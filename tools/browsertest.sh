#!/usr/bin/env bash
# Run one browser test under a memory ceiling, a few browsers at a time when memory allows (#1599, #1985).
# Headless Chrome with SwiftShader keeps textures and geometry in CPU memory; single tests have reached 8–14 GB
# and, before OOMPolicy=continue, an OOM took all of WSL down with every agent in it. This wrapper:
#   - waits for a free slot so parallel agents take turns with the expensive browser run: slot 1 (the original shared lock)
#     whenever it is free, slot 2 … BROWSERTEST_SLOTS only while MemAvailable leaves this test's ceiling plus a reserve (#1985);
#   - runs the command in its own systemd user scope with MemoryMax (no swap), so only this test is killed;
#   - stops a test that runs longer than BROWSERTEST_TIMEOUT, so a hung page cannot hold the lock for everyone;
#   - points CHROME_PATH at Playwright's full Chromium when it is unset: chrome-headless-shell (Playwright's default
#     headless binary, seen with build 1208) leaks ~120 MB/s while the pointer is locked, even on a blank page, and
#     keeps it after unlock; that alone drove playroomtest to 12 GB. Full Chromium in new-headless mode stays flat;
#   - prints the peak memory and a readable line when the ceiling or the time limit was hit, and stops a command that
#     keeps running after an OOM kill in its scope (#2737: Node otherwise waited forever on a killed renderer);
#   tools/browsertest.sh node tools/playroomtest.cjs http://localhost:8137
# BROWSERTEST_MEM (default 4G), BROWSERTEST_TIMEOUT (default 30m, a timeout(1) duration), BROWSERTEST_LOCK (default ~/.local/state/orkester/browser.lock; empty = no lock),
# BROWSERTEST_SLOTS (default 2: at most that many browser tests at once; 1 = the old one-at-a-time), BROWSERTEST_RESERVE (default 1536 MiB kept free beyond the ceiling),
# BROWSERTEST_OOM_GRACE (default 10 s a command may take to exit by itself after an OOM kill). The complete Unreal export needs BROWSERTEST_MEM=8G.
# Without systemd user scopes (CI, macOS) it runs the command directly and says so.
set -u
mem=${BROWSERTEST_MEM:-4G}
limit=${BROWSERTEST_TIMEOUT:-30m}
lock=${BROWSERTEST_LOCK-$HOME/.local/state/orkester/browser.lock}
if [ -z "${CHROME_PATH:-}" ]; then
  full=$(ls -d "${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}"/chromium-*/chrome-linux*/chrome 2>/dev/null | sort -V | tail -1)
  if [ -n "$full" ]; then export CHROME_PATH=$full
  else echo "browsertest: no full Chromium found; headless-shell leaks memory under pointer lock (npx playwright install chromium)" >&2; fi
fi
[ $# -gt 0 ] || { echo "usage: $0 command [args…]" >&2; exit 2; }

# #2737: a cgroup OOM kill of the renderer alone left Node waiting forever in page.evaluate, silent until the time limit.
# The scope watches its own memory.events while the command runs; after an oom_kill it gives the command
# BROWSERTEST_OOM_GRACE seconds (default 10) to fail by itself, then stops it and reports the ceiling.
inner='cg=/sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)
timeout --kill-after=15s '"$limit"' "$@" & pid=$!
oom=
while kill -0 $pid 2>/dev/null; do
  if [ -z "$oom" ] && [ "$(awk "/^oom_kill /{print \$2}" "$cg/memory.events" 2>/dev/null)" -gt 0 ] 2>/dev/null; then
    oom=$(date +%s)
    echo "browsertest: memory ceiling '"$mem"' reached, a process was OOM-killed; stopping the command in ${BROWSERTEST_OOM_GRACE:-10} s unless it exits" >&2
  fi
  if [ -n "$oom" ] && [ $(( $(date +%s) - oom )) -ge ${BROWSERTEST_OOM_GRACE:-10} ]; then
    kill -TERM $pid 2>/dev/null; sleep 5
    for p in $(cat "$cg/cgroup.procs" 2>/dev/null); do [ "$p" != $$ ] && kill -KILL "$p" 2>/dev/null; done
    break
  fi
  sleep 1
done
wait $pid; rc=$?
peak=$(cat "$cg/memory.peak" 2>/dev/null || echo 0)
kills=$(awk "/^oom_kill /{print \$2}" "$cg/memory.events" 2>/dev/null)
echo "browsertest: peak $((peak / 1048576)) MiB of '"$mem"'" >&2
if [ "${kills:-0}" -gt 0 ]; then
  echo "browsertest: FAIL — memory ceiling '"$mem"' reached, $kills process(es) killed; raise BROWSERTEST_MEM only for a measured reason (docs/development/verification.md#browser-memory)" >&2
  [ $rc -eq 0 ] && rc=137
elif [ $rc -eq 124 ]; then
  echo "browsertest: FAIL — time limit '"$limit"' reached (BROWSERTEST_TIMEOUT)" >&2
fi
exit $rc'

run() {
  if command -v systemd-run >/dev/null && systemd-run --user --scope -q true 2>/dev/null; then
    systemd-run --user --scope -q -p MemoryMax="$mem" -p MemorySwapMax=0 -p OOMPolicy=continue -- bash -c "$inner" browsertest "$@"
  else
    echo "browsertest: no systemd user scope here, running without a memory ceiling" >&2
    timeout --kill-after=15s "$limit" "$@"
  fi
}

# #1985: slots. Slot 1 is the original lock file, so an older copy of this script still shares it; slot k ≥ 2 is "$lock.k" and is
# only taken while MemAvailable ≥ this test's ceiling + the reserve (each test may grow to its ceiling; a second one must fit).
slots=${BROWSERTEST_SLOTS:-2}; reserve=${BROWSERTEST_RESERVE:-1536}
mib() { local v=${1^^}; case $v in *G) echo $(( ${v%G} * 1024 ));; *M) echo "${v%M}";; *K) echo $(( ${v%K} / 1024 ));; *) echo $(( v / 1048576 ));; esac; }
roomy() { local avail; avail=$(awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo 2>/dev/null); [ -n "$avail" ] && [ "$avail" -ge $(( $(mib "$mem") + reserve )) ]; }
if [ -n "$lock" ]; then
  mkdir -p "$(dirname "$lock")"
  said=
  while :; do
    got=
    for k in $(seq 1 "$slots"); do
      f=$lock; [ "$k" -gt 1 ] && f=$lock.$k
      exec 9>"$f"
      if flock -n 9; then
        if [ "$k" -eq 1 ] || roomy; then got=$k; break; fi
        flock -u 9
      fi
      exec 9>&-
    done
    [ -n "$got" ] && break
    [ -z "$said" ] && { echo "browsertest: waiting for a browser slot ($slots max; another browser test is running or memory is short)" >&2; said=1; }
    sleep 3
  done
  [ "$got" -gt 1 ] && echo "browsertest: running in browser slot $got of $slots" >&2
fi
run "$@"
