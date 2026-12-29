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
$project = @{Dir=$tools}
function Test-Path { return $true } # warm sync stamp
function Get-StaleBuilders($asks) {
    $script:surveys++
    $script:checked = $asks
    if ($script:surveys -eq 1) { return ,$first }
    return ,$second
}
function Invoke-UnrealStep($name, $file) {
    $b = $file -replace '\.py$', ''
    $calls.Add($b)
    if ($b -eq 'build_interaction') { $script:clock = 0 }
    if ($b -eq 'build_world_clock') { $script:clock = 1 }
    if ($b -eq 'build_clubhouse' -and $script:clock -ne 1) { throw "clubhouse found $script:clock world clocks" }
}
function Check-Plan($case, $first, $second, $expected) {
    $script:surveys = 0
    $script:clock = 1
    $calls = [Collections.Generic.List[string]]::new()
    $steps = [Collections.Generic.List[string]]::new()
    Invoke-Builders $builders
    $unchecked = @($builders | Where-Object { $script:checked -notcontains $_ })
    $want = & $expected
    if (($calls -join ',') -ne ($want -join ',') -or $script:clock -ne 1) { throw "$case expected $want got $calls" }
    Write-Host "PASS $case ($($calls.Count) builds, $script:surveys surveys)"
}
$after = $builders[$builders.IndexOf('build_interaction')..($builders.Count - 1)]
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
