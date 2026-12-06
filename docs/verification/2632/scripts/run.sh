#!/bin/bash
# #2632: one packaged-client session. usage: run.sh <case door|near|far> <tag> [seconds]
# Requires the session's single Unreal slot (taken here) and >= 8 GB free Windows memory.
set -u
H=$(cd "$(dirname "$0")" && pwd)
B=/mnt/c/Users/olw/AppData/Local/Temp/L2632-1205; W='C:\Users\olw\AppData\Local\Temp\L2632-1205'
REPO=/mnt/c/Users/olw/Documents/lunden-3d-apartment
SLOTS=$HOME/.local/state/lunden-editor-slots
kase=$1 tag=$2 secs=${3:-170}
name=$kase-$tag
[ -z "$(ls -A $SLOTS 2>/dev/null)" ] || { echo "slot held: $(cat $SLOTS/*/owner)"; exit 4; }
free=$(powershell.exe -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)" | tr -d '\r')
echo "free ${free}GB"; [ "$free" -ge 8 ] || { echo "low memory"; exit 3; }
mkdir $SLOTS/slot-1 || exit 4
echo "lunden-olw-b-w11-opus-5.5-20261205 #2632" > $SLOTS/slot-1/owner
cleanup() {
  powershell.exe -NoProfile -Command "Get-Process UnrealGame-Win64-Shipping -ErrorAction SilentlyContinue | ? { \$_.Path -like '*L2632-1205*' } | Stop-Process -Force" >/dev/null 2>&1
  [ -n "${hp:-}" ] && kill $hp 2>/dev/null; [ -n "${pp:-}" ] && kill $pp 2>/dev/null; [ -n "${wp:-}" ] && kill $wp 2>/dev/null
  rm -rf $SLOTS/slot-1
}
trap cleanup EXIT
port=$((20000 + RANDOM % 20000))
(cd $REPO && LUNDEN_DEV_LOOPBACK=1 exec node cloudflare/dev.mjs $port) > $B/caps/$name-worker.log 2>&1 & wp=$!
sleep 2
rm -rf $B/users/$name; mkdir -p $B/users/$name/Saved/Config/Windows $B/users/$name/Saved/SaveGames $B/users/$name/bridge
cp $B/saves/$kase/*.sav $B/users/$name/Saved/SaveGames/
{ echo "[ScalabilityGroups]"; for g in ViewDistance AntiAliasing Shadow GlobalIllumination Reflection PostProcess Texture Effects Foliage Shading Landscape; do echo "sg.${g}Quality=2"; done; echo "sg.ResolutionQuality=100"
  printf '[/Script/Engine.GameUserSettings]\nResolutionSizeX=1280\nResolutionSizeY=720\nFullscreenMode=2\nLastConfirmedFullscreenMode=2\nPreferredFullscreenMode=2\nVersion=5\n'; } > $B/users/$name/Saved/Config/Windows/GameUserSettings.ini
# The private desktop never gives the window focus; the engine default mutes an unfocused game (BaseEngine.ini).
printf '[Audio]\nUnfocusedVolumeMultiplier=1.0\n' > $B/users/$name/Saved/Config/Windows/Engine.ini
coproc HARN { dotnet $H/Harness/bin/Release/net10.0/Lunden.Launcher.Tests.dll $B/users/$name/bridge ws://127.0.0.1:$port/players 2>&1; }
hp=$HARN_PID
read -r -t 30 line <&${HARN[0]}; echo "$line"
arg=${line#BRIDGE }
echo 0 > $B/caps/$name-clock.txt  # the peer runs on Windows node: one clock with the capture
cp $H/peer.mjs $B/probe/peer.mjs
"/mnt/c/Program Files/nodejs/node.exe" "$W\probe\peer.mjs" $port $kase "$W\caps\\$name-peer.json" > $B/caps/$name-peer.log 2>&1 & pp=$!
timeout $((secs + 60)) powershell.exe -MTA -NoProfile -ExecutionPolicy Bypass -File "$W\probe\tap.ps1" \
  -Exe "$W\game\root\Engine\Binaries\Win64\UnrealGame-Win64-Shipping.exe" \
  -GameArgs "..\..\..\Lunden\Lunden.uproject -UserDir=$W\users\\$name -LundenNoStartMenu $arg -windowed -ResX=1280 -ResY=720 -dx12" \
  -Out "$W\caps\\$name" -Seconds $secs -Volume 0.0001 -Shots "${SHOTS:-50,70,88}" | tee $B/caps/$name-tap.log
wait $pp; echo "peer exit $?"; cat $B/caps/$name-peer.log
