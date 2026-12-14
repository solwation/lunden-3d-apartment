#!/bin/bash
# #2649: one session of the installed signed Windows client with the signed launcher's bridge and scripted keyboard.
# usage: run.sh <name> <steps file> x y z pitch yaw
#   ROOM=ws://127.0.0.1:8650/players (default; a loopback relay, proxy.mjs, in front of cloudflare/dev.mjs) or offline
#   RUN=C:\…\L2649-run working folder holding bin/ (the harness), install/ (run "harness install" first) and users/
#   PROFILE=unreal-a: the -UserDir kept between sessions (a restart reuses it); only the save's place and view are set.
#   LUNDEN_LAYOUT_CODE: the unlock code, typed by the steps as $LUNDEN_LAYOUT_CODE; never stored in the repository.
# Takes the shared editor slot and needs >= 8 GB free Windows memory and >= 15 GB free on C:, as #2815's run.sh.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
name=$1 steps=$2; shift 2
RUN=${RUN:-/mnt/c/Users/olw/AppData/Local/Temp/L2649-run}; W=$(wslpath -w "$RUN")
ROOM=${ROOM:-ws://127.0.0.1:8650/players}; PROFILE=${PROFILE:-unreal-a}
SLOTS=$HOME/.local/state/lunden-editor-slots; OWNER=${OWNER:-"packaged-furniture #2649"}
ps=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
dotnet=${DOTNET:-"/mnt/c/Program Files/dotnet/dotnet.exe"}
mkdir -p "$RUN/shots/$name" "$RUN/probe"
cp "$H/KeyShot.cs" "$H/key.ps1" "$RUN/probe/"; cp "$steps" "$RUN/probe/$name.steps"
u="$RUN/users/$PROFILE"; mkdir -p "$u/Saved/Config/Windows" "$u/Saved/SaveGames"
[ -f "$u/Saved/SaveGames/LundenPlayers.sav" ] || cp "$H/../packaged-gamepad/save/LundenPlayers.sav" "$u/Saved/SaveGames/"
# #2841: KEEP=1 plays the profile's own save files as they are (no place arguments)
[ -n "${KEEP:-}" ] || python3 "$H/../packaged-gamepad/place_save.py" "$H/../packaged-gamepad/save/LundenSave.sav" "$u/Saved/SaveGames/LundenSave.sav" "$@"
{ echo "[ScalabilityGroups]"; for g in ViewDistance AntiAliasing Shadow GlobalIllumination Reflection PostProcess Texture Effects Foliage Shading Landscape; do echo "sg.${g}Quality=2"; done; echo "sg.ResolutionQuality=100"
  printf '[/Script/Engine.GameUserSettings]\nResolutionSizeX=1280\nResolutionSizeY=720\nFullscreenMode=2\nLastConfirmedFullscreenMode=2\nPreferredFullscreenMode=2\nVersion=5\n'; } > "$u/Saved/Config/Windows/GameUserSettings.ini"
disk=$(df -BG --output=avail /mnt/c | tail -1 | tr -dc 0-9); [ "$disk" -ge 15 ] || { echo "C: has ${disk} GB free"; exit 77; }
if [ -z "${SLOT_HELD:-}" ]; then
  [ -z "$(ls -A "$SLOTS" 2>/dev/null)" ] || { echo "slot held: $(cat "$SLOTS"/*/owner)"; exit 75; }
  free=$($ps -NoProfile -NonInteractive -InputFormat None -Command '[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)' < /dev/null | tr -d '\r')
  echo "free ${free} GB"; [ "$free" -ge 8 ] || { echo "low memory"; exit 76; }
  mkdir "$SLOTS/slot-1" || exit 75; echo "$OWNER" > "$SLOTS/slot-1/owner"
fi
stop="$RUN/probe/$name.stop"; cmd="$RUN/probe/$name.cmd"; rm -f "$stop" "$cmd"
cleanup() {
  touch "$stop"
  $ps -NoProfile -NonInteractive -InputFormat None -Command "Get-Process UnrealGame-Win64-Shipping -ErrorAction SilentlyContinue | ? { \$_.Path -like '*$(basename "$RUN")*' } | Stop-Process -Force" < /dev/null >/dev/null 2>&1 || true
  wait 2>/dev/null || true
  # release only the slot this script took (its own owner line)
  [ -n "${SLOT_HELD:-}" ] || { [ "$(cat "$SLOTS/slot-1/owner" 2>/dev/null)" = "$OWNER" ] && rm -rf "$SLOTS/slot-1"; } || true
}
trap cleanup EXIT
( cd "$RUN" && "$dotnet" 'bin\Lunden.Launcher.Tests.dll' start "$W\\install" "$W\\users\\$PROFILE" "$ROOM" "$W\\probe\\$name.cmd" "$W\\probe\\$name.stop" < /dev/null ) \
  > "$RUN/shots/$name/launcher.log" 2>&1 &
for i in $(seq 1 120); do [ -s "$cmd" ] && break; sleep 0.5; done
[ -s "$cmd" ] || { cat "$RUN/shots/$name/launcher.log"; exit 1; }
exe=$(sed -n 1p "$cmd" | tr -d '\r'); args=$(sed -n 2p "$cmd" | tr -d '\r'); sed -n 3p "$cmd" | tr -d '\r' > "$RUN/shots/$name/installed.txt"
export WSLENV=${WSLENV:+$WSLENV:}LUNDEN_LAYOUT_CODE
timeout 900 $ps -NoProfile -NonInteractive -InputFormat None -ExecutionPolicy Bypass -File "$W\\probe\\key.ps1" -Exe "$exe" \
  -GameArgs "$args -LundenNoStartMenu ${EXTRA:-} -NoSound -windowed -ResX=1280 -ResY=720 -dx12" \
  -Script "$W\\probe\\$name.steps" -Out "$W\\shots\\$name" < /dev/null | tr -d '\r' | tee "$RUN/shots/$name/keys.log"
touch "$stop"; wait
cat "$RUN/shots/$name/launcher.log"
