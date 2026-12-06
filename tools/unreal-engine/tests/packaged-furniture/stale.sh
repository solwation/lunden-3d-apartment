#!/bin/bash
# #2649: the old-base-revision session. Runs rug-stale.steps through run.sh and, once the Unreal client previews from its
# current revision, holds that client's layout reads at the relay and lets "the other client" (a plain HTTP write with
# the web's public layout credential, src/privatecodes.js layoutWriteCredential) save Blågrå on the same rug.
# usage: stale.sh x y z pitch yaw (the rug session's place); WORKER=http://127.0.0.1:8649 RELAY=http://127.0.0.1:8650
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
RUN=${RUN:-/mnt/c/Users/olw/AppData/Local/Temp/L2649-run}; WORKER=${WORKER:-http://127.0.0.1:8649}; RELAY=${RELAY:-http://127.0.0.1:8650}
RUG=f-rug-1-1.65-2.25-0-0; cue="$RUN/probe/other-client-saved"; marks="$RUN/shots/rug-stale/marks.txt"
rm -f "$cue" "$marks"
"$H/run.sh" rug-stale "$H/rug-stale.steps" "$@" & game=$!
until grep -q preview-ready "$marks" 2>/dev/null; do kill -0 $game 2>/dev/null || { wait $game; exit 1; }; sleep 0.5; done
curl -fsS -X POST "$RELAY/__hold"
digest=$(node --input-type=module -e "import { layoutWriteCredential } from '$H/../../../../src/privatecodes.js'; console.log(layoutWriteCredential().digest)")
base=$(curl -fsS "$WORKER/furniture" | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>console.log(JSON.parse(s).materials?.['$RUG']?.textile?.revision ?? 0))")
echo "other client: Blågrå on base $base"
curl -fsS -X PUT -H 'content-type: application/json' "$WORKER/furniture" \
  -d "{\"credential\":{\"version\":1,\"digest\":\"$digest\"},\"materials\":[{\"id\":\"$RUG\",\"surface\":\"textile\",\"choice\":\"rug-bluegrey\",\"base\":$base}]}" \
  | tee "$RUN/shots/rug-stale/other-client.json"; echo
touch "$cue"
sleep 2; curl -fsS -X POST "$RELAY/__release"   # the Worker's 409 reply already carries the accepted state
wait $game
curl -fsS "$WORKER/furniture" > "$RUN/shots/rug-stale/worker-after.json"
