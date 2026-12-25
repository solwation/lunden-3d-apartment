<#
.SYNOPSIS
  Lunden (#2243): run Unreal Automation Tests headless and fail unless they all pass.
.DESCRIPTION
  UnrealEditor-Cmd.exe <uproject> -ExecCmds="Automation RunTests <Filter>; Quit" -TestExit="Automation Test Queue Empty"
  -ReportExportPath=<Saved/Automation/<time>> -unattended -nullrhi ... and then reads the exported index.json.
  Runs the project tests under Content/Python with Epic's editor-only PythonAutomationTest plugin. Without a usable engine it
  only prints the command. Logs and reports under unreal/Lunden/Saved. #2794: exits 7 without starting the editor below
  LUNDEN_MIN_FREE_GB free on the project's drive, and 7 when the log reports a full disk.
.EXAMPLE
  powershell.exe -NoProfile -File tools/unreal-engine/run-tests.ps1
  powershell.exe -NoProfile -File tools/unreal-engine/run-tests.ps1 -Filter Editor.Python.Lunden.test_fixture_material
  powershell.exe -NoProfile -File tools/unreal-engine/run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_sonos
  (-WithSound runs the silent mixer for tests that record a submix, #2689: nothing reaches the loudspeakers)
  powershell.exe -NoProfile -File tools/unreal-engine/run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_gym_course
  (-FixedFps N, #3216: every frame advances game time by exactly 1/N s however slowly it renders, so a shared GPU at
  3 FPS no longer makes walks overshoot, key presses vanish or frames exceed a game's longest step; 0 = real time)
#>
[CmdletBinding()]
param(
	[string]$Filter = 'Editor.Python.Lunden.',
	[switch]$WithRhi,
	[switch]$WithSound,
	# #3216: a fixed time step of 1/FixedFps s per frame (-UseFixedTimeStep -FPS=N); 0 keeps real time
	[int]$FixedFps = 0,
	[string]$EngineDir,
	# extra editor arguments for one test, e.g. a bridge directory (#2717: -LundenTodoBridge=<dir>)
	[string]$ExtraArgs
)
. (Join-Path $PSScriptRoot 'common.ps1')

$p = Get-LundenProject
$stamp = '{0}-{1}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), [guid]::NewGuid().ToString('N')
$report = Join-Path $p.Dir "Saved\Automation\$stamp"
$log = '<unreal/Lunden/Saved/Logs/run-tests-TIME.log>'
$argsFor = { param($logPath)
	$a = "$(ConvertTo-UnrealArg $p.UProject) -EnablePlugins=PythonAutomationTest -ExecCmds=`"Automation RunTests $Filter; Quit`" -TestExit=`"Automation Test Queue Empty`"" +
		" -ReportExportPath=$(ConvertTo-UnrealArg $report) -unattended -nosplash -nosound -nop4 -stdout -FullStdOutLogOutput -abslog=$(ConvertTo-UnrealArg $logPath)"
	# The user works on the same PC (docs/development/unreal.md): a GPU run renders off screen and opens no window (#3139)
	if (-not $WithRhi) { $a += ' -nullrhi' } else { $a += ' -RenderOffScreen' }
	if ($FixedFps -gt 0) { $a += " -UseFixedTimeStep -FPS=$FixedFps" }
	if ($ExtraArgs) { $a += ' ' + $ExtraArgs }
	# -WithSound: the silent mixer of docs/development/unreal.md "Listening without the speakers" (#2320): the mixer runs,
	# its final output is scaled to 0 (submix recordings are taken before that), and the hidden editor keeps its volume
	if ($WithSound) {
		$a = $a.Replace(' -nosound', '') + ' -dpcvars=au.LinearGainScalarForFinalOutut=0' +
			' -ini:Engine:[Audio]:UnfocusedVolumeMultiplier=1.0' +
			' -ini:EditorPerProjectUserSettings:[/Script/UnrealEd.LevelEditorMiscSettings]:bAllowBackgroundAudio=True'
	}
	$a }
$envr = Resolve-UnrealForRun $EngineDir 'run-tests' -SkipToolchain { param($root) Format-UnrealCommand (Join-Path $root 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') (& $argsFor $log) }

$low = Test-StepFreeSpace "run-tests $Filter" $p.Dir
if ($low) { Write-Host "ERROR: $low" -ForegroundColor Red; exit $UnrealExit.DiskFull }
$busy = Wait-StepFreeMemory "run-tests $Filter"
if ($busy) { Write-Host "ERROR: $busy" -ForegroundColor Red; exit $UnrealExit.LowMemory }
$log = New-UnrealLogPath 'run-tests'
New-Item -ItemType Directory -Force -Path $report | Out-Null
$code = Invoke-UnrealProcess $envr.Engine.EditorCmd (& $argsFor $log)
$full = @(Find-DiskFullLines $log)
if ($full.Count) { Write-DiskFullReport "run-tests $Filter" $log $full; exit $UnrealExit.DiskFull }
$index = Join-Path $report 'index.json'
if (-not (Test-Path -LiteralPath $index)) {
	Write-Host "ERROR: no test report at $index (editor exit code $code); see $log" -ForegroundColor Red
	exit $UnrealExit.Failed
}
$r = Get-Content -LiteralPath $index -Raw | ConvertFrom-Json
$passed = [int]$r.succeeded + [int]$r.succeededWithWarnings
Write-Host "Automation '$Filter': passed $passed (with warnings $($r.succeededWithWarnings)), failed $($r.failed), not run $($r.notRun); editor exit code $code"
Write-Host "Report $report; log $log"
if ($code -ne 0 -or [int]$r.failed -gt 0 -or [int]$r.notRun -gt 0 -or $passed -lt 1) { exit $UnrealExit.Failed }
exit $UnrealExit.Ok
