#!/bin/bash
# #2815: one packaged-client session with the scripted test pad.
# usage: run.sh <archive Windows dir> <name> <steps file> x y z pitch yaw
#   e.g. run.sh /mnt/c/LundenBuilds/release/<rev>-<id>/archive/Windows sofa sofa.steps 432.33 1049.5 95.85 -21 90
# Copies the archive once to $RUN/game (default C:\Users\olw\AppData\Local\Temp\L2815-1206-run), puts the test-only
# xinput1_4.dll next to the copy's executable (never into the archive or an installed game), writes a fresh -UserDir
# with the synthetic save placed at x y z / pitch yaw, and plays the steps on a private desktop (PadShot.cs).
# Takes the first free editor slot (as #2632's packaged runs; #2330: any of the three) and needs >= 8 GB free Windows memory and >= 15 GB free on C:.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
archive=$1 name=$2 steps=$3; shift 3
RUN=${RUN:-/mnt/c/Users/olw/AppData/Local/Temp/L2815-1206-run}; W=$(wslpath -w "$RUN")
SLOTS=$HOME/.local/state/lunden-editor-slots; OWNER=${OWNER:-"packaged-gamepad #2815"}
ps=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
mkdir -p "$RUN/shots" "$RUN/users" "$RUN/probe"
if [ ! -f "$RUN/game/Engine/Binaries/Win64/UnrealGame-Win64-Shipping.exe" ]; then
  rm -rf "$RUN/game"; cp -r "$archive" "$RUN/game"
fi
# NOPAD=1 (#2330): keyboard steps only, without the stand-in DLL, for a PC whose application control refuses it
if [ -n "${NOPAD:-}" ]; then rm -f "$RUN/game/Engine/Binaries/Win64/xinput1_4.dll"; dll=none
else "$H/build-dll.sh" "$RUN/game/Engine/Binaries/Win64" | tee "$RUN/shots/$name-dll.sha256"; dll="$W\\game\\Engine\\Binaries\\Win64\\xinput1_4.dll"; fi
cp "$H/PadShot.cs" "$H/pad.ps1" "$RUN/probe/"; cp "$H/$steps" "$RUN/probe/$name.steps" 2>/dev/null || cp "$steps" "$RUN/probe/$name.steps"
u="$RUN/users/$name"; rm -rf "$u"; mkdir -p "$u/Saved/Config/Windows" "$u/Saved/SaveGames"
cp "$H/save/LundenPlayers.sav" "$u/Saved/SaveGames/"
python3 "$H/place_save.py" "$H/save/LundenSave.sav" "$u/Saved/SaveGames/LundenSave.sav" "$@"
{ echo "[ScalabilityGroups]"; for g in ViewDistance AntiAliasing Shadow GlobalIllumination Reflection PostProcess Texture Effects Foliage Shading Landscape; do echo "sg.${g}Quality=2"; done; echo "sg.ResolutionQuality=100"
  printf '[/Script/Engine.GameUserSettings]\nResolutionSizeX=1280\nResolutionSizeY=720\nFullscreenMode=2\nLastConfirmedFullscreenMode=2\nPreferredFullscreenMode=2\nVersion=5\n'; } > "$u/Saved/Config/Windows/GameUserSettings.ini"
# The private desktop never gives the window focus: let Slate take pad input without it (a focused player's window
# has it anyway) and re-read the pad state every frame.
printf '[ConsoleVariables]\nSlate.RequireFocusForGamepadInput=0\nXInput.ForceControllerStateUpdate=1\n' > "$u/Saved/Config/Windows/Engine.ini"
# CLOCK=2026-06-21T14:00 (#2330, as #2591): a paused world clock through the launcher's players bridge folder
# (world-time.csv, a string table as test_world_clock.py writes it: 1, revision, civil stamp in ms read as UTC,
# received at (UTC ms), paused, spool, joined by a literal \t).
if [ -n "${CLOCK:-}" ]; then
  b="$RUN/bridge/$name"; rm -rf "$b"; mkdir -p "$b"
  printf '\xef\xbb\xbfKey,SourceString\n"Packet","1\\t1\\t%s\\t%s\\t1\\t0"\n' "$(date -u -d "${CLOCK}Z" +%s)000" "$(date -u +%s)000" > "$b/world-time.csv"
  EXTRA="${EXTRA:-} -LundenPlayersBridge=$(wslpath -w "$b")"
fi
disk=$(df -BG --output=avail /mnt/c | tail -1 | tr -dc 0-9); [ "$disk" -ge 15 ] || { echo "C: has ${disk} GB free"; exit 77; }
# #2330: the first free PC-wide editor slot (1..3); a third concurrent one needs >= 10 GB free memory.
free=$($ps -NoProfile -NonInteractive -Command '[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)' | tr -d '\r')
echo "free ${free} GB"; [ "$free" -ge 8 ] || { echo "low memory"; exit 76; }
mkdir -p "$SLOTS"; slot=
for n in 1 2 3; do
  [ "$n" = 3 ] && [ "$free" -lt 10 ] && break
  mkdir "$SLOTS/slot-$n" 2>/dev/null && { slot=$SLOTS/slot-$n; break; }
done
[ -n "$slot" ] || { echo "no free slot: $(cat "$SLOTS"/*/owner 2>/dev/null)"; exit 75; }
echo "$OWNER" > "$slot/owner"; echo "slot $slot"
cleanup() {
  $ps -NoProfile -NonInteractive -Command "Get-Process UnrealGame-Win64-Shipping -ErrorAction SilentlyContinue | ? { \$_.Path -like '*$(basename "$RUN")*' } | Stop-Process -Force" >/dev/null 2>&1 || true
  rm -rf "$slot"
}
trap cleanup EXIT
timeout 900 $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$W\\probe\\pad.ps1" \
  -Exe "$W\\game\\Engine\\Binaries\\Win64\\UnrealGame-Win64-Shipping.exe" \
  -GameArgs "..\\..\\..\\Lunden\\Lunden.uproject -UserDir=$W\\users\\$name -LundenNoStartMenu ${EXTRA:-} -NoSound -windowed -ResX=1280 -ResY=720 -dx12" \
  -Dll "$dll" -Script "$W\\probe\\$name.steps" -Out "$W\\shots\\$name" \
  | tr -d '\r' | tee "$RUN/shots/$name.log"
