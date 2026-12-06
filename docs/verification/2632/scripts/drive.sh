#!/bin/bash
# Run the listed sessions one after another, each waiting for the single shared Unreal slot.
H=$(cd "$(dirname "$0")" && pwd)
for spec in "$@"; do
  kase=${spec%%:*}; rest=${spec#*:}; tag=${rest%%:*}; secs=${rest#*:}
  for i in $(seq 1 240); do [ -z "$(ls -A ~/.local/state/lunden-editor-slots)" ] && break; sleep 15; done
  echo "== $kase-$tag start $(date +%T)"
  [ $kase = door ] && export SHOTS=60,85,105 || export SHOTS=35,60
  bash $H/run.sh $kase $tag $secs > /mnt/c/Users/olw/AppData/Local/Temp/L2632-1205/caps/$kase-$tag-run.log 2>&1
  echo "== $kase-$tag exit $? $(date +%T)"; tail -2 /mnt/c/Users/olw/AppData/Local/Temp/L2632-1205/caps/$kase-$tag-run.log
  sleep 20
done
