#!/bin/bash
# usage: run.sh <name> <root> <level 0-4> <dx11|dx12> [wait]
set -e
B=/mnt/c/Users/olw/AppData/Local/Temp/L2591-1205; W='C:\Users\olw\AppData\Local\Temp\L2591-1205'
EXTRA=${EXTRA:-}
name=$1 root=$2 lvl=$3 rhi=$4 wait=${5:-40}
rm -rf $B/users/$name; mkdir -p $B/users/$name/Saved/Config/Windows; cp -r $B/template/Saved/SaveGames $B/users/$name/Saved/
{ echo "[ScalabilityGroups]"; for g in ViewDistance AntiAliasing Shadow GlobalIllumination Reflection PostProcess Texture Effects Foliage Shading Landscape; do echo "sg.${g}Quality=$lvl"; done; echo "sg.ResolutionQuality=100"
  printf '[/Script/Engine.GameUserSettings]\nResolutionSizeX=1280\nResolutionSizeY=720\nFullscreenMode=2\nLastConfirmedFullscreenMode=2\nPreferredFullscreenMode=2\nVersion=5\n'; } > $B/users/$name/Saved/Config/Windows/GameUserSettings.ini
free=$(powershell.exe -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)" | tr -d '\r')
echo "free ${free}GB"; [ "$free" -ge 6 ] || { echo "low memory"; exit 3; }
timeout 300 powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$W\probe\shot.ps1" -Exe "$W\\$root\Engine\Binaries\Win64\UnrealGame-Win64-Shipping.exe" -GameArgs "..\..\..\Lunden\Lunden.uproject -UserDir=$W\users\\$name -LundenNoStartMenu $EXTRA -NoSound -windowed -ResX=1280 -ResY=720 -$rhi" -OutPng "$W\shots\\$name.png" -Wait $wait
grep -h "sg.ShadowQuality\|sg.ReflectionQuality" $B/users/$name/Saved/Config/Windows/GameUserSettings.ini | tr '\n' ' '; echo
