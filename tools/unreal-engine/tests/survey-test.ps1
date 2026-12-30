# #3402: run the production planner and order without an editor. Simulate the shared level's lifetime.
$ErrorActionPreference = 'Stop'
$tools = Split-Path $PSScriptRoot
$source = Get-Content -Raw -LiteralPath (Join-Path $tools 'sync-import.ps1')
$ast = [scriptblock]::Create($source).Ast
$planner = $ast.Find({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Invoke-Builders'}, $true)
. ([scriptblock]::Create($planner.Extent.Text))
$order = [regex]::Match($source, 'Invoke-Builders @\(([^)]*)\)').Groups[1].Value
$builders = @([regex]::Matches($order, "'(build_\w+)'") | ForEach-Object { $_.Groups[1].Value })
if ($builders.Count -lt 60 -or $builders -notcontains 'build_clubhouse') { throw 'Missing sync order' }
$project = @{Dir=(Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))}
$generated = Join-Path $project.Dir 'Content\Lunden\Generated'
$sync = Join-Path $generated 'sync-stamp.json'
$stamp = Join-Path $generated 'interaction-sources.json'
$pendingFile = Join-Path $generated 'interaction-sources.pending'
$abort = $false
function Get-StaleBuilders($asks) {
    $script:surveys++
    $script:checked = $asks
    if ($script:surveys -eq 1) { return ,$first }
    return ,$second
}
function Invoke-UnrealStep($name, $file) {
    $b = $file -replace '\.py$', ''
    $calls.Add($b)
    if ($b -eq 'build_interaction') {
        $script:clock = 0
        [IO.File]::Delete($sync)
        [IO.File]::Delete($stamp)
        [IO.File]::WriteAllText($pendingFile, 'sources')
    }
    if ($b -eq 'build_world_clock' -and $abort) { throw 'interrupted' }
    if ($b -eq 'build_world_clock') { $script:clock = 1 }
    if ($b -eq 'build_clubhouse' -and $script:clock -ne 1) { throw "clubhouse found $script:clock world clocks" }
}
function Check-Plan($case, $first, $second, $expected) {
    [IO.File]::WriteAllText($sync, 'warm')
    $script:surveys = 0
    $script:clock = 1
    $calls = [Collections.Generic.List[string]]::new()
    $steps = [Collections.Generic.List[string]]::new()
    Invoke-Builders $builders
    if ($calls.Contains('build_interaction') -and ([IO.File]::ReadAllText($stamp) -ne 'sources' -or (Test-Path $pendingFile))) {
        throw "$case failed to publish completed copies"
    }
    $unchecked = @($builders | Where-Object { $script:checked -notcontains $_ })
    $want = & $expected
    if (($calls -join ',') -ne ($want -join ',') -or $script:clock -ne 1) { throw "$case expected $want got $calls" }
    Write-Host "PASS $case ($($calls.Count) builds, $script:surveys surveys)"
}
$after = $builders[$builders.IndexOf('build_interaction')..($builders.Count - 1)]
try {
    [IO.Directory]::CreateDirectory($generated) | Out-Null
    Check-Plan 'Lift stale, clock current, clubhouse stale' @('build_interaction','build_clubhouse') @() {
        $builders | Where-Object { $_ -in $unchecked -or $_ -in $after }
    }
    Check-Plan 'warm unchanged' @() @() { $unchecked }
    Check-Plan 'interaction first stale in second survey' @('build_clubhouse') @('build_interaction') {
        $builders | Where-Object { $_ -in $unchecked -or $_ -eq 'build_clubhouse' }
        $after
    }
    Check-Plan 'unrelated change' @('build_lighting') @() {
        $builders | Where-Object { $_ -in $unchecked -or $_ -eq 'build_lighting' }
    }
    Check-Plan 'survey unavailable' $null @() { $builders }
    $abort = $true
    try { Check-Plan 'aborted after Interaction' @('build_interaction') @() { $after }; throw 'missed interruption' }
    catch { if ($_.Exception.Message -ne 'interrupted') { throw } }
    if ((Test-Path $sync) -or (Test-Path $stamp) -or -not (Test-Path $pendingFile)) { throw 'published incomplete build' }
    $abort = $false
    $calls = [Collections.Generic.List[string]]::new()
    $steps = [Collections.Generic.List[string]]::new()
    Invoke-Builders $builders
    if (($calls -join ',') -ne ($builders -join ',') -or -not (Test-Path $stamp)) { throw 'incomplete recovery' }
    Write-Host "PASS interrupted; rebuilt all $($calls.Count) steps"
} finally {
    if (Test-Path $project.Dir) { Remove-Item -Recurse -Force -LiteralPath $project.Dir }
}
