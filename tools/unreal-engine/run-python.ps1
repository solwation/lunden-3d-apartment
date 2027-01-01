<#
.SYNOPSIS
  Lunden (#2243): run a Python script in the Unreal editor without opening a window.
.DESCRIPTION
  UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script="<script> <args>" -unattended -nosplash ...
  UE 5.8 uses -nullrhi. UE 5.9 uses -AllowCommandletRendering -RenderOffScreen for material compilation.
  Fails (exit 1) when the editor exits non-zero or the log contains a Python error. #2794: exits 7 without starting the
  editor when the project's drive has less than LUNDEN_MIN_FREE_GB free (default 6), and 7 when the log reports a full
  disk, listing the assets the step saved (they may be truncated). Uses the prebuilt Epic editor. Without a usable engine it only prints the command. Log under unreal/Lunden/Saved/Logs.
  #2867: when the script finished and only other Blueprints' compile errors made the editor exit 1, those Blueprints are
  compiled in a fresh editor (check_blueprints.py) and that run decides the exit code.
.PARAMETER Summary
  Print selected lines from the editor log after exit instead of streaming the editor's console output.
.EXAMPLE
  powershell.exe -NoProfile -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/smoke_create_asset.py
#>
[CmdletBinding()]
param(
	[Parameter(Mandatory = $true, Position = 0)][string]$Script,
	[Parameter(Position = 1, ValueFromRemainingArguments = $true)][string[]]$ScriptArgs = @(),
	[string]$EngineDir,
	[switch]$Summary
)
. (Join-Path $PSScriptRoot 'common.ps1')

$p = Get-LundenProject
$scriptPath = if ([System.IO.Path]::IsPathRooted($Script)) { $Script } else { Join-Path (Get-Location).ProviderPath $Script }
if (-not (Test-Path -LiteralPath $scriptPath)) {
	$alt = Join-Path $p.RepoRoot $Script
	if (Test-Path -LiteralPath $alt) { $scriptPath = $alt } else { Write-Host "ERROR: Python script not found: $Script" -ForegroundColor Red; exit $UnrealExit.Failed }
}
# Forward slashes: with arguments the pythonscript commandlet parses -script as a command line in which a backslash
# is an escape (verified #2243 phase B: C:\...\tools became C:\...<TAB>ools and the script failed to load).
$scriptPath = [System.IO.Path]::GetFullPath($scriptPath).Replace('\', '/')
# #3456: the wrapper tracks the three copied maps without changing the
# versioned door/listener hash. The batched checks use the same entry point.
if ($scriptPath -eq ($PSScriptRoot.Replace('\', '/') + '/python/build_interaction.py')) {
    $scriptPath = $PSScriptRoot.Replace('\', '/') + '/python/interaction_sources.py'
}
$log = '<unreal/Lunden/Saved/Logs/run-python-TIME.log>'
$stdout = if ($Summary) { '' } else { ' -stdout -FullStdOutLogOutput' }
# #2379: the 5.9 material compiler needs a renderer even in the Python commandlet.
$rendering = if ($p.Association -eq '5.9') { '-AllowCommandletRendering -RenderOffScreen' } else { '-nullrhi' }
$argsFor = { param($logPath)
	$inner = (@($scriptPath) + $ScriptArgs) -join ' '
	"$(ConvertTo-UnrealArg $p.UProject) -run=pythonscript -script=$(ConvertTo-UnrealArg $inner) -unattended $rendering -nosplash -nosound -nop4$stdout -abslog=$(ConvertTo-UnrealArg $logPath)" }
$envr = Resolve-UnrealForRun $EngineDir 'run-python' -SkipToolchain { param($root) Format-UnrealCommand (Join-Path $root 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') (& $argsFor $log) }

$step = "run-python $([System.IO.Path]::GetFileName($scriptPath))"
$low = Test-StepFreeSpace $step $p.Dir
if ($low) { Write-Host "ERROR: $low" -ForegroundColor Red; exit $UnrealExit.DiskFull }
$busy = Wait-StepFreeMemory $step
if ($busy) { Write-Host "ERROR: $busy" -ForegroundColor Red; exit $UnrealExit.LowMemory }
$log = New-UnrealLogPath 'run-python'
$code = Invoke-UnrealProcess $envr.Engine.EditorCmd (& $argsFor $log)
$full = @(Find-DiskFullLines $log)
if ($full.Count) { Write-DiskFullReport $step $log $full; Write-Host "UnrealEditor-Cmd exit code $code; log $log"; exit $UnrealExit.DiskFull }
# Verified on 5.8.4 (#2243): a raised exception or an unloadable script makes the commandlet exit -1, and any error in
# the final log summary makes it exit 1. The log is still checked so a swallowed Python error also fails.
$pyErrors = @()
if (Test-Path -LiteralPath $log) {
	if ($Summary) {
		Select-String -LiteralPath $log -Pattern 'LUNDEN_|Error|Traceback' |
			Where-Object { $_.Line -notmatch 'GetLastError' } |
			ForEach-Object { Write-Host "  $($_.Line)" }
	}
	$pyErrors = @(Select-String -LiteralPath $log -Pattern 'LogPython: Error:|Traceback \(most recent call last\)' | Select-Object -First 20)
}
foreach ($e in $pyErrors) { Write-Host "PYTHON ERROR: $($e.Line)" -ForegroundColor Red }
Write-Host "UnrealEditor-Cmd exit code $code; python errors $($pyErrors.Count); log $log"
if ($code -eq 1 -and -not $pyErrors.Count -and [System.IO.Path]::GetFileName($scriptPath) -ne 'check_blueprints.py') {
	# #2867: the build finished, and only the callers of the Blueprint it rebuilt complained meanwhile. Compile those
	# callers as saved, in a fresh editor; that run decides.
	$callers = @(Find-TransientCompileAssets $log)
	# #3296: during sync-import.ps1's build steps a caller may read a class that a later step still has to rebuild (the
	# shared room calls the spider suit's new Cheat): note it, and the sync compiles all of them after the last builder.
	if ($callers.Count -and $env:LUNDEN_DEFER_CALLERS) {
		Add-Content -LiteralPath $env:LUNDEN_DEFER_CALLERS -Value $callers -Encoding UTF8
		Write-Host "The build finished; these Blueprints are compiled again after the last builder: $($callers -join ', ')"
		exit $UnrealExit.Ok
	}
	if ($callers.Count) {
		Write-Host "The build finished; checking the Blueprints that failed to compile while it ran: $($callers -join ', ')"
		$check = @{ Script = (Join-Path $PSScriptRoot 'python\check_blueprints.py'); ScriptArgs = $callers; Summary = $true }
		if ($EngineDir) { $check.EngineDir = $EngineDir }
		& $PSCommandPath @check
		exit $LASTEXITCODE
	}
}
if ($code -ne 0 -or $pyErrors.Count) { exit $UnrealExit.Failed }
exit $UnrealExit.Ok
