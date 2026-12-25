<#
.SYNOPSIS
  Lunden (#2547): capture views with the game's Nanite geometry in a hidden, ticking Unreal editor.
.DESCRIPTION
  Runs tools/unreal-engine/tests/capture_streamed.py through UnrealEditor.exe -ExecCmds="py ..." with -RenderOffScreen
  (no window). A commandlet never ticks the engine, so Nanite would stay at its coarse root pages; the script renders
  each camera once per engine frame until the picture is stable and then runs capture_lighting.py --nanite=keep.
  Join a shot list with "+" (-ExecCmds splits at commas). Fails (exit 1) without LUNDEN_STREAMED_CAPTURE_OK, with a
  Python error in the log, or after -TimeoutMinutes (the editor is then killed before this script returns).
.EXAMPLE
  powershell.exe -NoProfile -File tools/unreal-engine/capture-streamed.ps1 C:/tmp/scene.json C:/tmp/out winter+summer --shadows=virtual
#>
[CmdletBinding()]
param(
	[Parameter(Position = 0, ValueFromRemainingArguments = $true)][string[]]$ScriptArgs = @(),
	[int]$TimeoutMinutes = 30,
	[string]$EngineDir
)
. (Join-Path $PSScriptRoot 'common.ps1')

$p = Get-LundenProject
$script = (Join-Path $PSScriptRoot 'tests\capture_streamed.py').Replace('\', '/')
$argsFor = { param($logPath)
	$inner = (@('py', $script) + ($ScriptArgs | ForEach-Object { $_.Replace('\', '/') })) -join ' '
	"$(ConvertTo-UnrealArg $p.UProject) `"-ExecCmds=$inner`" -RenderOffScreen -unattended -nosplash -nosound -nop4 -abslog=$(ConvertTo-UnrealArg $logPath)" }
$envr = Resolve-UnrealForRun $EngineDir 'capture-streamed' -SkipToolchain { param($root) Format-UnrealCommand (Join-Path $root 'Engine\Binaries\Win64\UnrealEditor.exe') (& $argsFor '<log>') }
$editor = Join-Path $envr.Engine.Root 'Engine\Binaries\Win64\UnrealEditor.exe'
$busy = Wait-StepFreeMemory 'capture-streamed'
if ($busy) { Write-Host "ERROR: $busy" -ForegroundColor Red; exit $UnrealExit.LowMemory }
$log = New-UnrealLogPath 'capture-streamed'
$line = & $argsFor $log
Write-Host ('> ' + (Format-UnrealCommand $editor $line))
$proc = Start-Process -FilePath $editor -ArgumentList $line -WindowStyle Hidden -PassThru
if (-not $proc.WaitForExit($TimeoutMinutes * 60000)) {
	Stop-Process -Id $proc.Id -Force
	$proc.WaitForExit()
	Write-Host "TIMEOUT after $TimeoutMinutes min: editor $($proc.Id) killed; log $log" -ForegroundColor Red
	exit $UnrealExit.Failed
}
$ok = (Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -Pattern 'LUNDEN_STREAMED_CAPTURE_OK' -Quiet)
$pyErrors = @()
if (Test-Path -LiteralPath $log) { $pyErrors = @(Select-String -LiteralPath $log -Pattern 'LogPython: Error:|Traceback \(most recent call last\)|LUNDEN_STREAMED_CAPTURE_FAIL' | Select-Object -First 20) }
foreach ($e in $pyErrors) { Write-Host "PYTHON ERROR: $($e.Line)" -ForegroundColor Red }
Write-Host "UnrealEditor exit code $($proc.ExitCode); streamed capture ok $ok; python errors $($pyErrors.Count); log $log"
if (-not $ok -or $pyErrors.Count) { exit $UnrealExit.Failed }
exit $UnrealExit.Ok
