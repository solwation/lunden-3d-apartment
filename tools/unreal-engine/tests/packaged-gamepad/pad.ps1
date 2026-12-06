param([string]$Exe, [string]$GameArgs, [string]$Dll, [string]$Script, [string]$Out)
$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot 'PadShot.cs') -ReferencedAssemblies System.Drawing
[PadShot]::Run($Exe, $GameArgs, $Dll, $Script, $Out)
