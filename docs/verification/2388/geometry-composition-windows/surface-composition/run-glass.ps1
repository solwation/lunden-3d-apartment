param([Parameter(Mandatory=$true)][string]$Root, [Parameter(Mandatory=$true)][string]$EngineDir)
$ErrorActionPreference = 'Stop'
. (Join-Path $Root 'tools\unreal-engine\common.ps1')
$env:LUNDEN_GLASS_ROOT = $Root
$env:LUNDEN_GLASS_INPUT = $PSScriptRoot
$project = Join-Path $Root 'unreal\Lunden\Lunden.uproject'
$editor = Join-Path $EngineDir 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$script = (Join-Path $PSScriptRoot 'capture-glass.py').Replace('\', '/')
$log = Join-Path $PSScriptRoot 'glass-windows.log'
$arguments = "$(ConvertTo-UnrealArg $project) -run=pythonscript -script=$(ConvertTo-UnrealArg $script) -d3d12 -sm6 -AllowCommandletRendering -RenderOffScreen -unattended -nosplash -nosound -nop4 -abslog=$(ConvertTo-UnrealArg $log)"
$code = Invoke-UnrealProcess $editor $arguments
$success = Test-Path -LiteralPath $log
if ($success) {
    Select-String -LiteralPath $log -Pattern 'D3D12 RHI|LUNDEN_SCREENSHOT|LUNDEN_LIGHTING_CAPTURE|LUNDEN_GLASS_CAPTURE|LogPython: Error:|Traceback' | ForEach-Object { $_.Line }
    $success = [bool](Select-String -LiteralPath $log -Quiet -Pattern 'LUNDEN_GLASS_CAPTURE_OK')
    if (Select-String -LiteralPath $log -Quiet -SimpleMatch -Pattern 'Failed to compile Material /Game/Lunden/Lighting/M_LundenNeutralTonemap') { $success = $false }
    if (Select-String -LiteralPath $log -Quiet -Pattern 'LogPython: Error:|Traceback') { $success = $false }
}
Write-Host "UnrealEditor-Cmd exit code $code; log $log"
if ($code -ne 0 -or !$success) { exit 1 }
