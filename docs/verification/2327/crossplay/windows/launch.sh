#!/bin/bash
# WSL. Run after prepare.py and building the #2632 BridgeHarness. Requires a local dev Worker.
set -euo pipefail
name=$1
bridge=$2
port=${3:-28144}
seconds=${4:-180}
[[ $name =~ ^[a-z][a-z0-9]*$ ]]
root=/mnt/c/LundenBuilds/test2327
local_app_data=$(powershell.exe -NoProfile -Command '$env:LOCALAPPDATA'|tr -d '\r')
i=$(wslpath "$local_app_data")/Programs/Lunden-Test
version=$(jq -er 'select(.pending == null or .pending == false)|.active|select(.appVersion=="0.2.31")|.directory' "$i/state.json")
exe=$i/versions/$version/game/Engine/Binaries/Win64/UnrealGame-Win64-Shipping.exe
test -f "$exe"
powershell.exe -NoProfile -Command 'if (Get-Process -Name Lunden,UnrealGame-Win64-Shipping -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }'
cd "$root"
for suffix in cmd events frames levels done; do test ! -e "$name.$suffix"; done
mkdir -p profile/Saved/Config/Windows
if ! test -f profile/Saved/Config/Windows/Engine.ini; then
  printf '[Audio]\nUnfocusedVolumeMultiplier=1.0\n' >profile/Saved/Config/Windows/Engine.ini
  printf '[/Script/Engine.GameUserSettings]\nResolutionSizeX=1280\nResolutionSizeY=720\nFullscreenMode=2\nLastConfirmedFullscreenMode=2\nPreferredFullscreenMode=2\nVersion=5\n' >profile/Saved/Config/Windows/GameUserSettings.ini
fi
coproc SESSION { exec dotnet "$bridge" "$root/bridge" "ws://127.0.0.1:$port/players" 2>"$name.frames"; }
session=$SESSION_PID
trap 'echo quit >&"${SESSION[1]}"; wait "$session"' EXIT
read -r -t 25 line <&"${SESSION[0]}"
[[ $line == BRIDGE* ]]
arg=${line#BRIDGE }
echo "$arg"
win=$(wslpath -w "$root")
free=$(powershell.exe -NoProfile -Command '[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB)'|tr -d '\r')
echo "Free $free GiB"
test "$free" -ge 6
date -u
powershell.exe -MTA -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$win\tap.ps1" -Exe "$(wslpath -w "$exe")" \
 -GameArgs "..\..\..\Lunden\Lunden.uproject -UserDir=$win\profile -LundenNoStartMenu $arg -windowed -ForceRes -ResX=1280 -ResY=720 -nosplash -unattended" \
 -Out "$(wslpath -w "$root/$name")" -Seconds "$seconds" -Volume 0.0001
date -u
