<#
.SYNOPSIS
  #3210: bakes the BIO reaction lines' voice (src/main.js onSelfReact / ghosts.onReact: greet.say, the browser's Swedish
  speech synthesis) into tools/unreal-engine/voice/react-<id>.wav for the Unreal version, which has no speech engine.

.DESCRIPTION
  Reads each REACT kind's line, pitch and rate from tools/unreal-engine/avatar-social.json (avatar-social.mjs) and speaks
  it with Windows' own Swedish voice (Windows.Media.SpeechSynthesis, the OneCore voice a Windows browser's speechSynthesis
  uses for sv-SE, e.g. Microsoft Bengt) at the same pitch and rate (both 0-2 / x1 scales as the web's). Writes the waves
  and tools/unreal-engine/voice/react-voice.json (voice, line, pitch, rate and each wave's SHA-256), which
  shared_react.py checks against avatar-social.json before importing them. Run it again after a changed line, pitch or
  rate; another installed voice can be chosen with -Voice (a part of its display name).

  powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/bake-react-voice.ps1 [-Voice Bengt]
#>
param([string]$Voice = '')
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$social = Get-Content -LiteralPath (Join-Path $root 'tools\unreal-engine\avatar-social.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$out = Join-Path $root 'tools\unreal-engine\voice'
New-Item -ItemType Directory -Force -Path $out | Out-Null

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
		$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$type) { $task = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $task.Wait(-1); $task.Result }

$voices = @([Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.Language -like 'sv*' -and $_.DisplayName -like "*$Voice*" })
if (-not $voices.Count) { throw "No Swedish (sv-*) Windows voice matching '$Voice' is installed (Settings > Time & language > Speech)" }
$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$synth.Voice = $voices[0]
$sha = [Security.Cryptography.SHA256]::Create()
$kinds = foreach ($k in $social.react.kinds) {
	$synth.Options.AudioPitch = [double]$k.voice.pitch
	$synth.Options.SpeakingRate = [double]$k.voice.rate
	$stream = Await ($synth.SynthesizeTextToStreamAsync($k.line)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
	$reader = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
	$size = [uint32]$stream.Size
	$null = Await ($reader.LoadAsync($size)) ([UInt32])
	$bytes = New-Object byte[] $size
	$reader.ReadBytes($bytes)
	$file = "react-$($k.id).wav"
	[IO.File]::WriteAllBytes((Join-Path $out $file), $bytes)
	Write-Host "$file  $($k.line)  pitch $($k.voice.pitch) rate $($k.voice.rate)  $size bytes"
	[ordered]@{ id = $k.id; line = $k.line; pitch = $k.voice.pitch; rate = $k.voice.rate; file = $file
		sha256 = ([BitConverter]::ToString($sha.ComputeHash($bytes)) -replace '-', '').ToLowerInvariant() }
}
$manifest = [ordered]@{ issue = '#3210'; voice = $voices[0].DisplayName; language = $voices[0].Language; kinds = @($kinds) }
$json = ($manifest | ConvertTo-Json -Depth 4) -replace "`r`n", "`n"
[IO.File]::WriteAllText((Join-Path $out 'react-voice.json'), $json + "`n", (New-Object Text.UTF8Encoding $false))
Write-Host "LUNDEN_REACT_VOICE_OK voice=$($voices[0].DisplayName)"
