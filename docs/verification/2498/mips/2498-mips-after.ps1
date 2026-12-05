$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$tools = Join-Path $root 'tools\unreal-engine'
. (Join-Path $tools 'common.ps1')
$p = Get-LundenProject
$env:LUNDEN_VIEWPORT_SIZE = '1440x810'
$report = Join-Path $p.Dir ('Saved\WindowSoldierMips2498-Report-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $report | Out-Null
$log = New-UnrealLogPath 'window-soldier-mips-2498'
$filter = 'Editor.Python.Lunden.test_window_soldier_mips_after'
$argsFor = { param($logPath)
    "$(ConvertTo-UnrealArg $p.UProject) -EnablePlugins=PythonAutomationTest -ExecCmds=`"Automation RunTests $filter; Quit`" -TestExit=`"Automation Test Queue Empty`" -ReportExportPath=$(ConvertTo-UnrealArg $report) -RenderOffscreen -D3D12 -ResX=1440 -ResY=810 -Unattended -NoSplash -NoSound -nop4 -stdout -FullStdOutLogOutput -abslog=$(ConvertTo-UnrealArg $logPath)"
}
$engine = Resolve-UnrealForRun $null 'window-soldier-pie' -SkipToolchain { param($path) Format-UnrealCommand (Join-Path $path 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') (& $argsFor $log) }
Write-Host "Window soldier shadow PIE. Report $report. Log $log."
$code = Invoke-UnrealProcess $engine.Engine.EditorCmd (& $argsFor $log)
$index = Join-Path $report 'index.json'
if (-not (Test-Path -LiteralPath $index)) { throw "No automation index. Log $log" }
$result = Get-Content -LiteralPath $index -Raw | ConvertFrom-Json
Write-Host "Window soldier shadow PIE. Exit $code. Report $index."
if ($code -ne 0 -or [int]$result.failed -gt 0 -or [int]$result.notRun -gt 0 -or ([int]$result.succeeded + [int]$result.succeededWithWarnings) -lt 1) { exit 1 }
