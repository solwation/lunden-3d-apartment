[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:LUNDEN_VIEWPORT_SIZE = '1440x810'
$tools = Join-Path $PSScriptRoot 'tools/unreal-engine'
. "$tools/common.ps1"
$p = Get-LundenProject
$report = Join-Path $p.Dir ("Saved\Automation\rail-stock-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$log = New-UnrealLogPath 'rail-stock-rhi'
$build = Test-UnrealEnvironment -SkipToolchain
if ($build.Code -ne 0) { Write-UnrealEnvironment $build; exit $build.Code }
New-Item -ItemType Directory -Force -Path $report | Out-Null
$filter = 'Editor.Python.Lunden.test_2483_rail'
$native = "$(ConvertTo-UnrealArg $p.UProject) -EnablePlugins=PythonAutomationTest -ExecCmds=`"Automation RunTests $filter; Quit`" -TestExit=`"Automation Test Queue Empty`"" +
    " -ReportExportPath=$(ConvertTo-UnrealArg $report) -RenderOffscreen -D3D12 -Unattended -NoSplash -NoSound -NoP4 -ResX=1440 -ResY=810 -ForceRes -stdout -FullStdOutLogOutput -abslog=$(ConvertTo-UnrealArg $log)"
$code = Invoke-UnrealProcess $build.Engine.EditorCmd $native
$index = Join-Path $report 'index.json'
if (-not (Test-Path -LiteralPath $index)) { throw "No automation report, UE exit $code; log $log" }
$result = Get-Content -LiteralPath $index -Raw | ConvertFrom-Json
$passed = [int]$result.succeeded + [int]$result.succeededWithWarnings
Write-Host "Stock START railing: passed $passed, failed $($result.failed), not run $($result.notRun); exit $code. Report $index. Log $log"
if ($code -ne 0 -or [int]$result.failed -gt 0 -or [int]$result.notRun -gt 0 -or $passed -ne 1) { exit 1 }
exit 0
