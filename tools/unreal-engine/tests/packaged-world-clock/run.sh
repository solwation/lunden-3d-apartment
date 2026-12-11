#!/bin/bash
# #2673: End-to-end verification of shared world time across:
#   - Installed signed Windows 0.2.17 (C:\Users\olw\AppData\Local\Programs\Lunden, read-only)
#   - Ordinary desktop web browser client (Playwright Chromium 1280x720)
#   - Mobile web client (Playwright Chromium Pixel 7 touch profile)
# in the same isolated local Worker room (cloudflare/dev.mjs on 8793, relay on 8794, site on 8773).
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$H/../../../.." && pwd)
INSTALL_WIN=${INSTALL_WIN:-'C:\Users\olw\AppData\Local\Programs\Lunden'}
INSTALL_WSL=$(wslpath -u "$INSTALL_WIN")
RUN=${RUN:-/mnt/c/Users/olw/AppData/Local/Temp/L2673-run}
W=$(wslpath -w "$RUN")
WEB_PORT=${WEB_PORT:-8773}
WORKER_PORT=${WORKER_PORT:-8793}
RELAY_PORT=${RELAY_PORT:-8794}
PS=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
DOTNET="/mnt/c/Program Files/dotnet/dotnet.exe"

mkdir -p "$RUN/bin" "$RUN/cues" "$RUN/shots" "$RUN/probe" "$RUN/user/Saved/Config/Windows" "$RUN/user/Saved/SaveGames"
rm -f "$RUN/cues/"* "$RUN/shots/"* "$RUN/probe/run.cmd" "$RUN/probe/run.stop"

# Check free Windows memory (>= 6 GB) before launching packaged Shipping client.
FREE_GB=$($PS -NoProfile -NonInteractive -InputFormat None -Command '[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB, 2)' < /dev/null | tr -d '\r')
echo "Windows free RAM: ${FREE_GB} GB"
awk "BEGIN { exit !($FREE_GB >= 6.0) }" || { echo "Low Windows RAM (${FREE_GB} GB < 6 GB)"; exit 76; }

# 1. Extract Lunden.dll read-only from the installed signed Lunden.exe and build the harness.
python3 "$H/extract-lunden-dll.py" "$INSTALL_WSL/Lunden.exe" "$RUN/signed-dll/Lunden.dll" | tee "$RUN/shots/extract.json"
"$DOTNET" build "$(wslpath -w "$H/harness/Harness.csproj")" -c Release --nologo \
  "-p:SignedLunden=$W\\signed-dll\\Lunden.dll" "-p:OutDir=$W\\bin\\" < /dev/null

# Copy synthetic isolated save (placed at START courtyard looking south at House L + sky + peers).
cp "$H/../packaged-gamepad/save/LundenPlayers.sav" "$RUN/user/Saved/SaveGames/"
python3 "$H/../packaged-gamepad/place_save.py" "$H/../packaged-gamepad/save/LundenSave.sav" \
  "$RUN/user/Saved/SaveGames/LundenSave.sav" 287.5 -1200 95.85 8 90
{
  echo "[ScalabilityGroups]"
  for g in ViewDistance AntiAliasing Shadow GlobalIllumination Reflection PostProcess Texture Effects Foliage Shading Landscape; do
    echo "sg.${g}Quality=2"
  done
  echo "sg.ResolutionQuality=100"
  printf '[/Script/Engine.GameUserSettings]\nResolutionSizeX=1280\nResolutionSizeY=720\nFullscreenMode=2\nLastConfirmedFullscreenMode=2\nPreferredFullscreenMode=2\nVersion=5\n'
} > "$RUN/user/Saved/Config/Windows/GameUserSettings.ini"

# Prepare KeyShot script (reusing packaged-furniture KeyShot.cs / key.ps1).
cp "$H/../packaged-furniture/KeyShot.cs" "$H/../packaged-furniture/key.ps1" "$RUN/probe/"
# SwiftShader web captures take 1-3 min while the Windows player stands still, and the launcher's PlayerRoom
# drops a player that has not moved for StillnessMs (120 s, like the web's GHOSTS.idleMs) to away. Hold each cue
# in 45 s slices (up to 10 min) with a 50 ms A/D strafe nudge between slices so Windows stays present.
hold() { for i in 1 2 3 4 5 6 7 8 9 10 11 12 13; do echo "hold $W\\cues\\$1 45"; [ $((i % 2)) = 1 ] && echo "key A 50" || echo "key D 50"; done; }
{
  echo "wait 4000"; echo "mark ready"
  hold cue-01-escape-pause; echo "key ESCAPE 120"; echo "mark paused-in-game"
  hold cue-02-escape-resume; echo "key ESCAPE 120"; echo "mark resumed-in-game"
  hold cue-03-shot-after-midnight; echo "shot windows-after-midnight"; echo "mark shot-after-midnight"
  hold cue-04-shot-daylight; echo "shot windows-daylight"; echo "mark shot-daylight"
  hold cue-05-done
} > "$RUN/probe/world-clock.steps"

PIDS=()
cleanup() {
  touch "$RUN/cues/cue-05-done" "$RUN/probe/run.stop" 2>/dev/null || true
  $PS -NoProfile -NonInteractive -InputFormat None -Command "Get-CimInstance Win32_Process -Filter \"Name='UnrealGame-Win64-Shipping.exe'\" -ErrorAction SilentlyContinue | Where-Object { \$_.CommandLine -like '*L2673-run*' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }" < /dev/null >/dev/null 2>&1 || true
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT

# 2. Start isolated async Node static web server (8773), local Worker cloudflare/dev.mjs (8793), and relay (8794).
node -e '
const http = require("node:http"), fs = require("node:fs"), path = require("node:path");
const root = process.argv[1], port = Number(process.argv[2]);
const mime = { ".html":"text/html; charset=utf-8", ".js":"text/javascript; charset=utf-8", ".mjs":"text/javascript; charset=utf-8", ".css":"text/css; charset=utf-8", ".json":"application/json; charset=utf-8", ".svg":"image/svg+xml", ".png":"image/png", ".jpg":"image/jpeg", ".jpeg":"image/jpeg", ".webp":"image/webp", ".glb":"model/gltf-binary", ".woff2":"font/woff2", ".webmanifest":"application/manifest+json" };
http.createServer((req, res) => {
  const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
  const rel = urlPath === "/" ? "/index.html" : urlPath;
  const full = path.resolve(root, "." + rel);
  if (!full.startsWith(root)) { res.writeHead(403); return res.end(); }
  fs.readFile(full, (err, buf) => {
    if (err) { res.writeHead(err.code === "ENOENT" ? 404 : 500); return res.end(); }
    res.writeHead(200, { "Content-Type": mime[path.extname(full).toLowerCase()] || "application/octet-stream", "Cache-Control": "no-store" });
    res.end(buf);
  });
}).listen(port, "127.0.0.1", () => console.log("static site on http://127.0.0.1:" + port));
' "$REPO" "$WEB_PORT" > "$RUN/shots/http.log" 2>&1 &
PIDS+=($!)
LUNDEN_DEV_LOOPBACK=1 node "$REPO/cloudflare/dev.mjs" "$WORKER_PORT" > "$RUN/shots/worker.log" 2>&1 &
PIDS+=($!)
node "$H/relay.mjs" "$RELAY_PORT" "$WORKER_PORT" > "$RUN/shots/relay.log" 2>&1 &
PIDS+=($!)

for port in "$WEB_PORT" "$WORKER_PORT" "$RELAY_PORT"; do
  for _ in $(seq 1 40); do
    if bash -c "exec 3<>/dev/tcp/127.0.0.1/$port" 2>/dev/null; then break; fi
    sleep 0.2
  done
done
echo "Servers up: site=$WEB_PORT worker=$WORKER_PORT relay=$RELAY_PORT"

# 3. Start signed launcher harness (read-only VerifyInstalled + Authenticode + PlayerBridge -> relay).
( cd "$RUN" && "$DOTNET" 'bin\Lunden.Launcher.Tests.dll' start "$INSTALL_WIN" "$W\\user" "ws://127.0.0.1:${RELAY_PORT}/players" "$W\\probe\\run.cmd" "$W\\probe\\run.stop" < /dev/null ) \
  > "$RUN/shots/launcher.log" 2>&1 &
PIDS+=($!)

for _ in $(seq 1 120); do [ -s "$RUN/probe/run.cmd" ] && break; sleep 0.25; done
[ -s "$RUN/probe/run.cmd" ] || { echo "Launcher harness failed:"; cat "$RUN/shots/launcher.log"; exit 1; }

GAME_EXE=$(sed -n 1p "$RUN/probe/run.cmd" | tr -d '\r')
GAME_ARGS=$(sed -n 2p "$RUN/probe/run.cmd" | tr -d '\r')
BRIDGE_WIN=$(sed -n 3p "$RUN/probe/run.cmd" | tr -d '\r')
sed -n 4p "$RUN/probe/run.cmd" | tr -d '\r' > "$RUN/shots/install-receipt.json"
BRIDGE_WSL=$(wslpath -u "$BRIDGE_WIN")
echo "Signed Windows verified; bridge=$BRIDGE_WSL"

# 4. Wait until Desktop & Mobile web are booted (cue-00-launch-windows), then launch installed Shipping
#    UnrealGame-Win64-Shipping.exe on private Win32 desktop via KeyShot (no CPU contention during web startup).
(
  while [ ! -f "$RUN/cues/cue-00-launch-windows" ] && [ ! -f "$RUN/cues/cue-05-done" ]; do sleep 0.2; done
  [ -f "$RUN/cues/cue-00-launch-windows" ] || exit 0
  timeout 1500 $PS -NoProfile -NonInteractive -InputFormat None -ExecutionPolicy Bypass -File "$W\\probe\\key.ps1" \
    -Exe "$GAME_EXE" \
    -GameArgs "$GAME_ARGS -LundenNoStartMenu -NoSound -windowed -ResX=1280 -ResY=720 -dx12" \
    -Script "$W\\probe\\world-clock.steps" \
    -Out "$W\\shots" < /dev/null | tr -d '\r' > "$RUN/shots/keys.log" 2>&1
) &
PIDS+=($!)

# 5. Run Desktop + Mobile Playwright verifier synchronized with Signed Windows.
LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$HOME/.local/chromium-libs/usr/lib/x86_64-linux-gnu" \
PLAYWRIGHT_MODULE="$REPO/node_modules/playwright" \
  "$REPO/tools/browsertest.sh" node "$H/verify.mjs" \
  "http://127.0.0.1:${WEB_PORT}" \
  "http://127.0.0.1:${RELAY_PORT}" \
  "$BRIDGE_WSL" \
  "$RUN/cues" \
  "$RUN/shots" \
  "$RUN/shots/world-clock-2673.json"

echo "Done! Artifacts in $RUN/shots"
