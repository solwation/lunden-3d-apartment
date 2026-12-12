<#
.SYNOPSIS
  Lunden (#2795): list the tracked Unreal assets that are still Git LFS pointers in this checkout, with the fix.
.DESCRIPTION
  .lfsconfig excludes unreal/** from LFS downloads by default, and `git lfs pull` then skips those files without an error.
  Exit 0 when every LFS-tracked file under unreal/ is checked out (or this folder is no Git checkout), 5 otherwise.
  run-python.ps1, run-tests.ps1, capture-streamed.ps1 and release.ps1 (through Resolve-UnrealForRun) and sync-import.ps1
  run the same check before the engine; LUNDEN_SKIP_LFS_CHECK=1 skips it there, never here.
.EXAMPLE
  powershell.exe -NoProfile -File tools/unreal-engine/check-lfs.ps1
  powershell.exe -NoProfile -File tools/unreal-engine/check-lfs.ps1 -Fix
#>
[CmdletBinding()]
param(
	# opt this checkout in (git config --local lfs.fetchexclude " "), run git lfs pull, and check again
	[switch]$Fix
)
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-LundenRepoRoot
$r = Find-LfsPointers $root
if (-not $r.Checked) { Write-Host "No Git checkout with Unreal LFS rules at $root; nothing to check."; exit $UnrealExit.Ok }
if ($Fix) {
	if (-not (Set-LfsOptIn $root)) { Write-Host "ERROR: could not set lfs.fetchexclude to " " in $root" -ForegroundColor Red; exit $UnrealExit.Failed }
	Write-Host "lfs.fetchexclude is now " " (nothing excluded) in $root (this checkout downloads unreal/**); running git lfs pull"
	& git -C $root lfs pull
	if ($LASTEXITCODE -ne 0) { Write-Host "ERROR: git lfs pull exited $LASTEXITCODE" -ForegroundColor Red; exit $UnrealExit.Failed }
	$r = Find-LfsPointers $root
}
$skip = $env:LUNDEN_SKIP_LFS_CHECK
try { $env:LUNDEN_SKIP_LFS_CHECK = $null; $message = Test-LfsCheckout $root } finally { $env:LUNDEN_SKIP_LFS_CHECK = $skip }
if ($message) { Write-Host "ERROR: $message" -ForegroundColor Red; exit $UnrealExit.Project }
Write-Host "LFS ok: no Unreal asset in $root is a Git LFS pointer (lfs.fetchexclude here: $(if ($r.Excluded) { 'unreal/** excluded' } else { 'opted in' }))."
exit $UnrealExit.Ok
