#!/bin/bash
# Build the #2632 loopback harness from the exact game revision. Record only position and orientation.
set -eu
dest=$1
test ! -e "$dest/unreal/Launcher"
mkdir -p "$dest/unreal/Harness"
git archive 00461523756053229de693478a93a369a9cc689c unreal/Launcher | tar -x -C "$dest"
cp docs/verification/2632/scripts/BridgeHarness.* "$dest/unreal/Harness"
cd "$dest/unreal"
sed -i '/table = room.Table(frame);/a\                        Console.Error.WriteLine(System.Text.Json.JsonSerializer.Serialize(new { ms = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(), frame.Position, frame.Yaw, frame.Pitch }));' Launcher/PlayerBridge.cs
dotnet build Harness -c Release -p:NuGetAudit=false
