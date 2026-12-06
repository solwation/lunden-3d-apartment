param([string]$Exe, [string]$GameArgs, [string]$Script, [string]$Out)
$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot 'KeyShot.cs') -ReferencedAssemblies System.Drawing
[KeyShot]::Run($Exe, $GameArgs, $Script, $Out)
