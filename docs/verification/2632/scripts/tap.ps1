param([string]$Exe, [string]$GameArgs, [string]$Out, [int]$Seconds = 10, [double]$Volume = 0.0001, [string]$Shots = "")
$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot 'AudioTap.cs') -ReferencedAssemblies System.Drawing
[AudioTap]::Run($Exe, $GameArgs, $Out, $Seconds, [single]$Volume, $Shots)
