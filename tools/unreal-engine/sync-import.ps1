<#
.SYNOPSIS
  Lunden (#2305): bring the local Unreal import up to the web export of this checkout, headless (no window).
.DESCRIPTION
  1. Export: keeps unreal/Lunden/Import/ when tools/unreal-engine/check-export.mjs says it is current for this checkout.
     Otherwise it takes, in order: -ExportFrom <folder>; the "Unreal export" workflow's artifact for this source hash
     (unreal-export-<hash>, needs an authenticated gh); a local export (needs Playwright in node_modules). Every export
     is checked with check-export.mjs before it replaces unreal/Lunden/Import/.
  2. build_seasons.py, then import_world.py. The season assets (MPC_LundenVegetation, BPC_LundenSeasons) come first
     because the river, lawn and leaf materials read the collection (#2380); the step saves nothing when the committed
     assets match the script. Unchanged zones are skipped by their import stamps; only changed zones are imported again.
  3. build_hand_classes.py (#3188) brings the generated classes the versioned hand reads up to date first
     (build_river_fishing.py and build_turbo.py --class-only), so no later step compiles the hand against an old copy.
     Then the derived levels, each skipping itself when its inputs are unchanged: build_l1007.py, build_exterior.py,
     build_site.py, build_lighting.py, build_facade.py, build_vegetation.py, build_interaction.py, build_indoor_cats.py (before the outdoor cats, which become it), build_outdoor_cats.py, build_world_clock.py, build_real_weather.py, build_room_notices.py, build_graffiti.py, build_wall_writing.py, build_clubhouse.py, build_clubhouse_blocks.py, build_clubhouse_use.py, build_billiards.py, build_basketball.py, build_nerf.py, build_saber.py, build_harpoon.py, build_rifle.py, build_spray.py, build_cinema.py, build_curtains.py, build_window_mirror.py, build_cabinet_washes.py, build_contact_shadows.py, build_rug_pool.py, build_indoor_halos.py, build_surface_ao.py, build_patio_glass.py, build_silvia.py, build_coffee.py, build_hob.py, build_popcorn.py, build_waste.py, build_fruit.py, build_drinks.py, build_turbo.py, build_microwave.py, build_mess.py, build_sandwich.py, build_grill.py, build_oven.py, build_chicken_pieces.py, build_sausages.py, build_frozen_meals.py, build_laundry.py, build_dishwasher.py, build_lounge_tv.py, build_home_computers.py, build_santa.py, build_flashlight.py, build_spider_suit.py, build_outdoor_gym.py, build_nest.py, build_sonos.py, build_dj.py, build_yard_bicycle.py, build_scooters.py, build_car.py, build_jetpack.py, build_balloon.py, build_new_year.py (#3296, #3409: Olof and the furniture listener), build_peer_rides.py, build_picnic.py, build_changelog_note.py, build_todo_notes.py, build_task_note.py.
  3b. #3296: while these builders run, a Blueprint that does not compile against a class a later step rebuilds is only
     noted (LUNDEN_DEFER_CALLERS, run-python.ps1); check_blueprints.py compiles all of them after the last builder.
  4. build_rest_exit.py refreshes the authored rest component; compose_world.py --check checks L_Lunden and START.
  4b. The final checks (each builder's --check, compose_world.py --check) and 5. the quick tests: import_world.py --check
     (stamps, content fingerprints, ids, collision, fixture positions). #2981: a full sync runs these checks in one
     editor (run_checks.py), in order, instead of one editor start each; the first failing check stops the chain and
     the sync fails naming it (the others are listed as not run). -SeparateChecks keeps one editor per check.
  6. Writes unreal/Lunden/Content/Lunden/Generated/sync-stamp.json and runs the release gate (check-import.mjs).
  Every Unreal step runs through run-python.ps1 (UnrealEditor-Cmd -unattended -nosplash). Any failure stops
  with exit 1 and names the step; the log of each step is under unreal/Lunden/Saved/Logs. #2727: the script waits for
  each step's process (not for handles its editor's services inherit), stops a step that runs past -StepTimeoutMinutes
  and names it, prints each step's time and a summary, and runs Git and Git LFS without credential prompts. #2794: no
  step starts with less than LUNDEN_MIN_FREE_GB (default 6) free on the project's drive (a warning below
  LUNDEN_WARN_FREE_GB, default 15), and a step whose log reports a full disk stops the sync, listing the assets it saved.
  #3301: each editor start waits for LUNDEN_MIN_FREE_MEM_GB (default 6) free memory, at most LUNDEN_MEM_WAIT_SECONDS
  (default 600) outside the step's time limit, and stops the sync when it does not come free.
  #3187: clears the Windows read-only attribute of untracked files under Content/Lunden/Generated first (the builders
  delete their generated packages before building them again), naming each file.
  #2795: stops before the first Unreal step when tracked Unreal assets are still Git LFS pointers (a clone without
  `git config lfs.fetchexclude " "`; `git lfs pull` then skips unreal/** silently), listing them with the fix.
  A builder that writes a versioned asset (for example BP_LundenSky when the lamps changed) leaves the Git worktree
  changed: commit it with its LFS lock before a release; release.ps1 refuses a dirty worktree.
.PARAMETER ExportFrom
  A folder holding an export (an unzipped workflow artifact, or tools/unreal-engine/export-world.mjs --out from WSL).
.PARAMETER ImportOnly
  Steps 1, 2 (with the seasons) and 5 only. The sync stamp is marked partial, so release.ps1 still refuses until a full run.
.PARAMETER Zones
  Import only these zones (comma separated); implies -ImportOnly.
.PARAMETER Repo
  GitHub repository of the export workflow (default solwation/lunden-3d-apartment).
.PARAMETER StepTimeoutMinutes
  The longest an Unreal step may run (default 60; the zone import three times that). A step past it is stopped with its
  editor (not the shared zenserver / UnrealTraceServer) and the sync fails naming it.
.PARAMETER SeparateChecks
  #2981: run the final checks with one editor start each, as before (slower; for comparing or isolating a check).
.PARAMETER ChecksOnly
  #2981: run only the final checks and import_world.py --check on an already synced checkout (no seasons, import or
  builders); writes no sync stamp and runs no release gate. Combines with -SeparateChecks and -DryRun.
.PARAMETER AllBuilders
  #3388: run every builder, one editor start each, as before. The default runs the builders' own --check in one editor
  first and starts only the stale ones and those without a --check, then asks once more, as a build can make another
  builder stale. Rebuilding Interaction also reruns all later builders on the replaced levels.
  A checkout without a sync stamp, or a survey that fails, runs every builder as well.
.PARAMETER DryRun
  Print what would run; no export, no Unreal.
.EXAMPLE
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools\unreal-engine\sync-import.ps1
#>
[CmdletBinding()]
param(
    [string]$ExportFrom,
    [switch]$ImportOnly,
    [string]$Zones,
    [string]$Repo = 'solwation/lunden-3d-apartment',
    [switch]$DryRun,
    [string]$EngineDir,
    # #2727: the longest an Unreal step may run before it is stopped and the sync fails naming it (the zone import gets
    # three times as long: a fresh checkout imports every zone)
    [int]$StepTimeoutMinutes = 60,
    # #2981: run the final checks the old way, one editor start each (the default runs them in one editor)
    [switch]$SeparateChecks,
    # #2981: run only the final checks (steps 4b and 5) on an already synced checkout; no sync stamp, no release gate
    [switch]$ChecksOnly,
    # #3388: start every builder's editor as before (the default first asks all of them in one editor which are stale)
    [switch]$AllBuilders
)
. (Join-Path $PSScriptRoot 'common.ps1')

$project = Get-LundenProject
$root = $project.RepoRoot
$tools = Join-Path $root 'tools\unreal-engine'
$importDir = Join-Path $project.Dir 'Import'
$ps = (Get-Process -Id $PID).Path
if ($Zones) { $ImportOnly = $true }
$steps = New-Object Collections.Generic.List[string]
$times = New-Object Collections.Generic.List[string]
$clock = [Diagnostics.Stopwatch]::StartNew()

function Write-StepTimes {
    if ($times.Count) { Write-Host "Step times: $($times -join ', '); total $(Format-Duration $clock.Elapsed.TotalSeconds)" }
}

# #3373: the builders' stamps hash their own scripts; an edit to tools/unreal-engine in this checkout while the sync runs
# (another agent working here) makes a later --check call fresh assets stale. Note the state at the start and name it.
function Get-ToolsState {
    try {
        $head = & git -C $root rev-parse HEAD 2>$null
        $diff = (& git -C $root diff HEAD --no-ext-diff --no-color -- tools/unreal-engine 2>$null) -join "`n"
        return "$head`n$diff"
    } catch { return $null }
}

function Fail([string]$step, [string]$message) {
    Write-StepTimes
    if ($script:toolsAtStart -and (Get-ToolsState) -ne $script:toolsAtStart) {
        $names = (& git -C $root diff HEAD --name-only -- tools/unreal-engine 2>$null) -join ', '
        $message += "`n  NOTE (#3373): tools/unreal-engine in this checkout changed while the sync ran (HEAD or uncommitted: $names); " +
            "a builder's stamp then no longer matches what it built. Do not edit a checkout during its sync; run the sync again."
    }
    Write-Host "SYNC-IMPORT FAILED in step '$step': $message" -ForegroundColor Red
    exit $UnrealExit.Failed
}
$script:toolsAtStart = Get-ToolsState

$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) { Fail 'prerequisites' 'Node.js is not on PATH (https://nodejs.org); the export checks need it.' }

function Invoke-Node([string[]]$NodeArgs) {
    # Windows PowerShell 5.1 turns redirected native stderr into error records: capture both, decide on the exit code.
    $old = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $out = & $node.Source @NodeArgs 2>&1 | ForEach-Object { "$_" }
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $old }
    [pscustomobject]@{ Code = $code; Out = @($out) }
}

function Test-Export([string]$dir) {
    $r = Invoke-Node @((Join-Path $tools 'check-export.mjs'), '--dir', $dir)
    $r.Out | ForEach-Object { Write-Host "  $_" }
    $r.Code
}

function Install-Export([string]$from) {
    # replace the export files only (the folder may hold nothing else that matters; it is Git-ignored)
    if (-not (Test-Path -LiteralPath $importDir)) { New-Item -ItemType Directory -Path $importDir | Out-Null }
    Get-ChildItem -LiteralPath $importDir -File | Where-Object { $_.Name -match '\.glb$|^measurements\.json$|^export-manifest\.json$' } | Remove-Item -Force
    Get-ChildItem -LiteralPath $from -File | Where-Object { $_.Name -match '\.glb$|^measurements\.json$|^export-manifest\.json$' } |
        Copy-Item -Destination $importDir
    if ((Test-Export $importDir) -ne 0) { Fail 'export' "the export copied from $from does not check out in $importDir" }
}

function Get-ArtifactExport {
    $gh = Get-Command gh -ErrorAction SilentlyContinue
    if (-not $gh) { return $null }
    $key = Invoke-Node @((Join-Path $tools 'export-ci.mjs'), 'key')
    if ($key.Code -ne 0) { Fail 'export' "export-ci.mjs key failed: $($key.Out -join ' ')" }
    $name = ($key.Out[-1] | ConvertFrom-Json).artifact
    $old = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $run = & $gh.Source api "repos/$Repo/actions/artifacts?name=$name&per_page=20" --jq '[.artifacts[] | select(.expired | not)][0].workflow_run.id // empty' 2>$null
        if (-not $run) { Write-Host "  no workflow artifact $name (yet): the export workflow has not run for these sources"; return $null }
        $tmp = Join-Path ([IO.Path]::GetTempPath()) ("lunden-export-" + [guid]::NewGuid().ToString('N'))
        Write-Host "  downloading artifact $name of run $run"
        & $gh.Source run download $run --repo $Repo --name $name --dir $tmp 2>&1 | ForEach-Object { Write-Host "  $_" }
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $old }
    if ($code -ne 0) { Write-Host "  artifact download failed (gh exit $code)"; return $null }
    $tmp
}

function Invoke-LocalExport {
    $probe = Invoke-Node @('-e', "require.resolve('playwright')")
    if ($probe.Code -ne 0) { return $false }
    Write-Host '  exporting locally (headless Chromium, about 2 minutes)'
    $old = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        Push-Location $root
        & $node.Source (Join-Path $tools 'export-world.mjs') --out $importDir 2>&1 | ForEach-Object { Write-Host "  $_" }
        $code = $LASTEXITCODE
    } finally { Pop-Location; $ErrorActionPreference = $old }
    if ($code -ne 0) { Fail 'export' "tools/unreal-engine/export-world.mjs failed (exit $code)" }
    if ((Test-Export $importDir) -ne 0) { Fail 'export' 'the local export does not check out' }
    $true
}

function Invoke-UnrealStep([string]$name, [string]$script, [string[]]$scriptArgs = @()) {
    $steps.Add($name)
    $line = "run-python.ps1 -Summary tools/unreal-engine/python/$script $($scriptArgs -join ' ')".TrimEnd()
    if ($DryRun) { Write-Host "DRY-RUN [$name] $line"; return }
    Write-Host "[$name] $line"
    # #2794: never start a step on a nearly full drive (a full disk mid-step saved truncated assets)
    $low = Test-StepFreeSpace $name $project.Dir
    if ($low) { Fail $name $low }
    $runArgs = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'run-python.ps1'), '-Summary', "tools/unreal-engine/python/$script") + $scriptArgs
    if ($EngineDir) { $runArgs += @('-EngineDir', $EngineDir) }
    # #2727: wait for the wrapper process itself, never for a pipe or console handle that the editor's services
    # (zenserver, UnrealTraceServer) inherit and keep open, and at most the step's time limit
    $limit = $StepTimeoutMinutes * $(if ($name -eq 'import') { 3 } else { 1 })
    # #3301: wait here, outside the step's time limit; run-python.ps1 checks again (its wait is added to the limit)
    $busy = Wait-StepFreeMemory $name
    if ($busy) { Fail $name $busy }
    Push-Location $root
    try { $run = Invoke-StepProcess $ps $runArgs ($limit * 60 + (Get-FreeMemoryLimits).WaitSeconds) } finally { Pop-Location }
    $times.Add("$name $(Format-Duration $run.Seconds)")
    Write-Host "[$name] finished in $(Format-Duration $run.Seconds) (exit $($run.Code))"
    if ($run.TimedOut) {
        Fail $name "run-python.ps1 $script did not finish within $limit minutes; stopped it and its editor (the shared zenserver and UnrealTraceServer keep running); see the log named above"
    }
    if ($run.Code -eq $UnrealExit.DiskFull) {
        Fail $name "the disk was full or nearly full (run-python.ps1 $script exited $($run.Code)); the assets listed above may be truncated: restore them with git before running again"
    }
    if ($run.Code -eq $UnrealExit.LowMemory) { Fail $name "too little free memory to start the editor (run-python.ps1 $script exited $($run.Code))" }
    if ($run.Code -ne 0) { Fail $name "run-python.ps1 $script exited $($run.Code); see the log named above" }
}

function Get-StaleBuilders([string[]]$builders) {
    # #3388: the builders whose own --check fails, asked in one editor (run_checks.py --survey); $null when the survey
    # itself did not finish, so the caller builds everything
    $report = Join-Path $project.Dir 'Saved\Lunden\check-survey.json'
    Remove-Item -LiteralPath $report -Force -ErrorAction SilentlyContinue
    if ((Test-StepFreeSpace 'survey' $project.Dir) -or (Wait-StepFreeMemory 'survey')) { return $null }
    Write-Host "[survey] run-python.ps1 -Summary tools/unreal-engine/python/run_checks.py --survey ($($builders.Count) builders in one editor)"
    $runArgs = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'run-python.ps1'), '-Summary', 'tools/unreal-engine/python/run_checks.py', '--survey') +
        @($builders | ForEach-Object { "$_=$_.py" })
    if ($EngineDir) { $runArgs += @('-EngineDir', $EngineDir) }
    Push-Location $root
    try { $run = Invoke-StepProcess $ps $runArgs ($StepTimeoutMinutes * 60 + (Get-FreeMemoryLimits).WaitSeconds) } finally { Pop-Location }
    $times.Add("survey $(Format-Duration $run.Seconds)")
    $parsed = $null
    if (Test-Path -LiteralPath $report) { try { $parsed = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json } catch { $parsed = $null } }
    if (-not $parsed -or -not $parsed.done) {
        Write-Host "[survey] did not finish (exit $($run.Code)): every builder runs" -ForegroundColor Yellow
        return $null
    }
    $stale = @($parsed.checks | Where-Object { $_.ok -ne $true } | ForEach-Object { $_.name })
    Write-Host "[survey] finished in $(Format-Duration $run.Seconds): $($stale.Count) of $($builders.Count) stale$(if ($stale.Count) { ": $($stale -join ', ')" })"
    return , $stale
}

function Invoke-Builders([string[]]$builders) {
    # the derived levels, in this order; build_rest_exit keeps its step name
    $stepName = { param($b) if ($b -eq 'build_rest_exit') { 'rest-exit' } else { $b } }
    $stampFile = Join-Path $project.Dir 'Content\Lunden\Generated\sync-stamp.json'
    # #3456: only a complete pass can certify the three copies. An exception,
    # interruption or standalone build leaves no current interaction stamp.
    $publishInteraction = {
        $dir = Split-Path $stampFile
        [IO.File]::Move((Join-Path $dir 'interaction-sources.pending'), (Join-Path $dir 'interaction-sources.json'))
    }
    if ($DryRun -or $AllBuilders -or -not (Test-Path -LiteralPath $stampFile)) {
        foreach ($b in $builders) { Invoke-UnrealStep (& $stepName $b) "$b.py" }
        if (-not $DryRun -and $builders -contains 'build_interaction') { & $publishInteraction }
        return
    }
    $asks = @($builders | Where-Object { Select-String -LiteralPath (Join-Path $tools "python\$_.py") -Pattern '--check' -SimpleMatch -Quiet })
    $stale = Get-StaleBuilders $asks
    $pending = $stale
    foreach ($pass in 1, 2) {
        $replacedLevels = $false
        foreach ($b in $builders) {
            if ($replacedLevels -or $pending -contains $b -or ($pass -eq 1 -and ($null -eq $stale -or $asks -notcontains $b))) {
                Invoke-UnrealStep (& $stepName $b) "$b.py"
                # #3402: Interaction replaces the levels holding later builders' actors. Even a current clock
                # is now gone and must be restored before the clubhouse, not after the next survey.
                if ($b -eq 'build_interaction') {
                    $replacedLevels = $true
                    Write-Host '[survey] Interaction levels replaced: running all subsequent builders in order'
                }
            } elseif ($pass -eq 1) { $steps.Add((& $stepName $b)) }
        }
        if ($replacedLevels) { & $publishInteraction }
        if ($pass -eq 2 -or $null -eq $stale -or -not $stale.Count) { return }
        # A build can make another builder stale. Leave persistently stale builders to the final checks.
        $again = Get-StaleBuilders $asks
        if ($null -eq $again) { return }
        $pending = @($again | Where-Object { $stale -notcontains $_ })
    }
}

function Invoke-UnrealChecks([object[]]$checks) {
    # #2981: the final checks in one editor (run_checks.py runs each script --check as __main__, in this order) instead
    # of one editor start each. Every check keeps its own step name (stamp, step times); the first failing check stops
    # the chain and the sync fails naming it, from run_checks.py's report.
    foreach ($c in $checks) { $steps.Add($c[0]) }
    if ($DryRun) {
        foreach ($c in $checks) { Write-Host "DRY-RUN [$($c[0])] (one editor: run_checks.py) tools/unreal-engine/python/$($c[1]) --check" }
        return
    }
    Write-Host "[checks] run-python.ps1 -Summary tools/unreal-engine/python/run_checks.py ($($checks.Count) checks in one editor: $(@($checks | ForEach-Object { $_[0] }) -join ', '))"
    $low = Test-StepFreeSpace 'checks' $project.Dir
    if ($low) { Fail $checks[0][0] $low }
    $report = Join-Path $project.Dir 'Saved\Lunden\check-batch.json'
    Remove-Item -LiteralPath $report -Force -ErrorAction SilentlyContinue
    $runArgs = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'run-python.ps1'), '-Summary', 'tools/unreal-engine/python/run_checks.py') +
        @($checks | ForEach-Object { "$($_[0])=$($_[1])" })
    if ($EngineDir) { $runArgs += @('-EngineDir', $EngineDir) }
    $busy = Wait-StepFreeMemory 'checks'
    if ($busy) { Fail $checks[0][0] $busy }
    Push-Location $root
    try { $run = Invoke-StepProcess $ps $runArgs ($StepTimeoutMinutes * 60 + (Get-FreeMemoryLimits).WaitSeconds) } finally { Pop-Location }
    $rows = @()
    $done = $false
    if (Test-Path -LiteralPath $report) {
        try { $parsed = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json; $rows = @($parsed.checks); $done = [bool]$parsed.done } catch { $rows = @() }
    }
    foreach ($row in $rows) { if ($null -ne $row.seconds) { $times.Add("$($row.name) $(Format-Duration $row.seconds)") } }
    $times.Add("checks-editor $(Format-Duration $run.Seconds)")
    Write-Host "[checks] finished in $(Format-Duration $run.Seconds) (exit $($run.Code)); $(@($rows | Where-Object { $_.ok -eq $true }).Count) of $($checks.Count) checks passed"
    $bad = @($rows | Where-Object { $_.ok -eq $false }) | Select-Object -First 1
    $running = @($rows | Where-Object { $null -eq $_.ok }) | Select-Object -First 1
    $reached = @($rows | ForEach-Object { $_.name })
    $notRun = @($checks | ForEach-Object { $_[0] } | Where-Object { $reached -notcontains $_ })
    $rest = if ($notRun.Count) { "; not run: $($notRun -join ', ')" } else { '' }
    $current = if ($bad) { $bad.name } elseif ($running) { $running.name } elseif ($notRun.Count) { $notRun[0] } else { 'checks' }
    if ($run.TimedOut) {
        Fail $current "the check editor (run_checks.py) did not finish within $StepTimeoutMinutes minutes; stopped it while '$current' ran$rest; see the log named above"
    }
    if ($run.Code -eq $UnrealExit.DiskFull) { Fail $current "the disk was full or nearly full during '$current' (run_checks.py exited $($run.Code))$rest" }
    if ($run.Code -eq $UnrealExit.LowMemory) { Fail $current "too little free memory to start the check editor (run_checks.py exited $($run.Code))" }
    if ($bad) { Fail $bad.name "$($bad.script) --check failed in the check editor: $($bad.error)$rest; see the log named above" }
    if ($run.Code -ne 0 -and $running) { Fail $running.name "the check editor stopped during $($running.script) --check (run_checks.py exited $($run.Code))$rest; see the log named above" }
    if ($run.Code -ne 0) { Fail $current "run_checks.py exited $($run.Code) after $(@($rows | Where-Object { $_.ok -eq $true }).Count) passed checks$rest; see the log named above" }
    if (-not $done -or $notRun.Count) { Fail $current "run_checks.py exited 0 without finishing every check (report $report)$rest" }
}

# 1. the export
Write-Host "[export] $importDir"
$steps.Add('export')
# Validate an explicitly supplied folder even when Import/ already happens to be current.
if ($ExportFrom -and (Test-Export $ExportFrom) -ne 0) { Fail 'export' "$ExportFrom is not a current export for this checkout (see above)" }
if ((Test-Export $importDir) -eq 0) {
    Write-Host '  the export in unreal/Lunden/Import is current for this checkout'
} elseif ($DryRun) {
    if ($ExportFrom) {
        Write-Host "DRY-RUN [export] would copy the current export from $ExportFrom"
    } else {
        Write-Host 'DRY-RUN [export] would take -ExportFrom, the workflow artifact or a local export'
    }
} elseif ($ExportFrom) {
    Install-Export $ExportFrom
} else {
    $fromArtifact = Get-ArtifactExport
    if ($fromArtifact) {
        if ((Test-Export $fromArtifact) -ne 0) { Fail 'export' "the workflow artifact in $fromArtifact does not match this checkout" }
        Install-Export $fromArtifact
        Remove-Item -LiteralPath $fromArtifact -Recurse -Force
    } elseif (-not (Invoke-LocalExport)) {
        # #2377: the build PC needs neither gh nor Playwright; -ExportFrom is the documented path (unreal.md, Build PC)
        $artifact = Invoke-Node @((Join-Path $tools 'export-ci.mjs'), 'key')
        $want = if ($artifact.Code -eq 0) { ($artifact.Out[-1] | ConvertFrom-Json).artifact } else { 'unreal-export-<source hash>' }
        Fail 'export' ("no current export here. Pass one with -ExportFrom <folder> (documented path, docs/development/unreal.md#build-pc-preparation-2377):`n" +
            "  - download the 'Unreal export' workflow artifact $want for this commit (Actions page in a browser, or from WSL:`n" +
            "    gh run download <run> -R $Repo -n $want -D <folder>), unzip it and run again with -ExportFrom <folder>;`n" +
            "  - or export from WSL at this commit: BROWSERTEST_MEM=8G tools/browsertest.sh node tools/unreal-engine/export-world.mjs --out <folder>.`n" +
            "  Optional instead: the GitHub CLI (gh auth login) or Playwright in this checkout let this script fetch or make it itself.")
    }
}

$times.Add("export $(Format-Duration $clock.Elapsed.TotalSeconds)")

# #2795: no Unreal step on assets that are still Git LFS pointers (a clone without `git config lfs.fetchexclude " "`)
$pointers = Test-LfsCheckout $root
if ($pointers) {
    if ($DryRun) { Write-Host "DRY-RUN [lfs] would stop: $pointers" -ForegroundColor Yellow } else { Fail 'lfs' $pointers }
}
# #3187: a read-only generated file stops the builder that deletes it before building it again; clear the attribute
try { $readOnly = @(Clear-GeneratedReadOnly $root -DryRun:$DryRun) } catch { Fail 'read-only' $_.Exception.Message }
foreach ($f in $readOnly) { Write-Host "[read-only] $(if ($DryRun) { 'would clear' } else { 'cleared' }) the read-only attribute of $f" -ForegroundColor Yellow }
$env:LUNDEN_SKIP_LFS_CHECK = '1' # (checked once here; each step's run-python.ps1 would otherwise list the files again)
# #3296: the Blueprints whose compile errors the build steps put off (run-python.ps1); kept until they compile, so a
# failed sync checks them in the next one
$deferFile = Join-Path $project.Dir 'Saved\Lunden\deferred-callers.txt'
$env:LUNDEN_DEFER_CALLERS = $null

$build = {
    # 2. the season collection the imported materials read (#2380; skips itself when unchanged), then the zones
    #    (unchanged ones are skipped by import_world.py itself)
    $zoneArgs = @()
    if ($Zones) { $zoneArgs = @('--zones', $Zones) }
    if (-not $ChecksOnly) {
        Invoke-UnrealStep 'seasons' 'build_seasons.py'
        Invoke-UnrealStep 'import' 'import_world.py' $zoneArgs
    }
    if (-not $ImportOnly) {
        # 3. derived levels (each skips when unchanged), 4. the world map
        # #3188: BPC_LundenHand (versioned) calls UseCatch/EatCatch on the generated fishing Blueprint and reads the
        # generated turbo's FovHeld; build both before any step loads the hand (the turbo's level placement follows
        # build_interaction in the ordinary build_turbo step).
        if (-not $ChecksOnly -and -not $DryRun) {
            New-Item -ItemType Directory -Force -Path (Split-Path $deferFile) | Out-Null
            $env:LUNDEN_DEFER_CALLERS = $deferFile
        }
        if (-not $ChecksOnly) { Invoke-UnrealStep 'hand-classes' 'build_hand_classes.py' }
        # #3296: a builder that reads another's generated class runs after it (build_new_year reads the car's Olof and the balloon's bottles)
        if (-not $ChecksOnly) { Invoke-Builders @('build_avatar_person', 'build_l1007', 'build_exterior', 'build_site', 'build_lighting', 'build_facade', 'build_vegetation', 'build_interaction', 'build_indoor_cats', 'build_outdoor_cats', 'build_world_clock', 'build_real_weather', 'build_room_notices', 'build_graffiti', 'build_wall_writing', 'build_clubhouse', 'build_clubhouse_blocks', 'build_clubhouse_use', 'build_billiards', 'build_basketball', 'build_nerf', 'build_saber', 'build_harpoon', 'build_rifle', 'build_spray', 'build_cinema', 'build_curtains', 'build_window_mirror', 'build_cabinet_washes', 'build_contact_shadows', 'build_rug_pool', 'build_indoor_halos', 'build_surface_ao', 'build_patio_glass', 'build_silvia', 'build_coffee', 'build_hob', 'build_popcorn', 'build_waste', 'build_fruit', 'build_drinks', 'build_lounge_beer', 'build_turbo', 'build_microwave', 'build_mess', 'build_sandwich', 'build_toaster', 'build_grill', 'build_oven', 'build_chicken_pieces', 'build_sausages', 'build_frozen_meals', 'build_laundry', 'build_dishwasher', 'build_lounge_tv', 'build_home_computers', 'build_santa', 'build_flashlight', 'build_spider_suit', 'build_outdoor_gym', 'build_nest', 'build_sonos', 'build_dj', 'build_yard_bicycle', 'build_scooters', 'build_car', 'build_jetpack', 'build_balloon', 'build_new_year', 'build_peer_rides', 'build_picnic', 'build_changelog_note', 'build_todo_notes', 'build_task_note', 'build_rest_exit') }
        # every class is current now: the put-off Blueprints must compile
        $env:LUNDEN_DEFER_CALLERS = $null
        if (-not $ChecksOnly -and -not $DryRun -and (Test-Path -LiteralPath $deferFile)) {
            Invoke-UnrealStep 'deferred-blueprints' 'check_blueprints.py' @(Get-Content -LiteralPath $deferFile | Sort-Object -Unique)
            Remove-Item -LiteralPath $deferFile -Force
        }
        # 4b. the final checks (#2981: in one editor, in this order; -SeparateChecks starts one editor each)
        $checks = @(
            @('generated-dependencies-check', 'generated_dependencies.py'),
            @('avatar-person-check', 'build_avatar_person.py'), @('interaction-check', 'build_interaction.py'),
            @('rest-exit-check', 'build_rest_exit.py'), @('indoor-halo-check', 'build_indoor_halos.py'), @('surface-ao-check', 'build_surface_ao.py'), @('contact-shadows-check', 'build_contact_shadows.py'),
            @('compose-check', 'compose_world.py'), @('clubhouse-check', 'build_clubhouse.py'), @('clubhouse-blocks-check', 'build_clubhouse_blocks.py'),
            @('clubhouse-use-check', 'build_clubhouse_use.py'), @('billiards-check', 'build_billiards.py'), @('cinema-check', 'build_cinema.py'),
            @('basketball-check', 'build_basketball.py'), @('nerf-check', 'build_nerf.py'), @('saber-check', 'build_saber.py'), @('harpoon-check', 'build_harpoon.py'), @('rifle-check', 'build_rifle.py'), @('spray-check', 'build_spray.py'), @('world-clock-check', 'build_world_clock.py'),
            @('real-weather-check', 'build_real_weather.py'), @('room-notices-check', 'build_room_notices.py'), @('graffiti-check', 'build_graffiti.py'), @('wall-writing-check', 'build_wall_writing.py'),
            @('lounge-tv-check', 'build_lounge_tv.py'), @('home-computers-check', 'build_home_computers.py'), @('new-year-check', 'build_new_year.py'), @('santa-check', 'build_santa.py'),
            @('silvia-check', 'build_silvia.py'), @('flashlight-check', 'build_flashlight.py'), @('river-fishing-check', 'build_river_fishing.py'), @('digging-check', 'build_digging.py'),
            @('outdoor-gym-check', 'build_outdoor_gym.py'), @('nest-check', 'build_nest.py'), @('sonos-check', 'build_sonos.py'), @('dj-check', 'build_dj.py'),
            @('yard-bicycle-check', 'build_yard_bicycle.py'), @('scooters-check', 'build_scooters.py'), @('spider-suit-check', 'build_spider_suit.py'), @('car-check', 'build_car.py'), @('jetpack-check', 'build_jetpack.py'), @('balloon-check', 'build_balloon.py'), @('peer-rides-check', 'build_peer_rides.py'),
            @('picnic-check', 'build_picnic.py'), @('changelog-note-check', 'build_changelog_note.py'), @('todo-notes-check', 'build_todo_notes.py'),
            @('task-note-check', 'build_task_note.py'), @('turbo-check', 'build_turbo.py'), @('lounge-beer-check', 'build_lounge_beer.py'), @('fruit-check', 'build_fruit.py'), @('chicken-pieces-check', 'build_chicken_pieces.py'), @('popcorn-check', 'build_popcorn.py')
        )
        if ($SeparateChecks) {
            foreach ($c in $checks) { Invoke-UnrealStep $c[0] $c[1] @('--check') }
        } else {
            # 5. quick tests, as the last check of the same editor
            Invoke-UnrealChecks ($checks + , @('import-check', 'import_world.py'))
            return
        }
    }
    # 5. quick tests
    Invoke-UnrealStep 'import-check' 'import_world.py' (@('--check') + $zoneArgs)
}
if ($DryRun) { & $build } else { Invoke-WithWritableUnrealPackages $root $build }
if ($DryRun) { Write-Host "DRY-RUN steps: $($steps -join ', ')"; exit $UnrealExit.Ok }
if ($ChecksOnly) { Write-StepTimes; Write-Host 'LUNDEN_SYNC_CHECKS_OK (checks only: no sync stamp written, no release gate)'; exit $UnrealExit.Ok }

# 6. record the sync, then the release gate
$stampArgs = @((Join-Path $tools 'check-import.mjs'), '--write-sync-stamp', '--steps', ($steps -join ','))
if ($ImportOnly) { $stampArgs += '--partial' }
$r = Invoke-Node $stampArgs
$r.Out | ForEach-Object { Write-Host "  $_" }
if ($r.Code -ne 0) { Fail 'sync-stamp' 'could not write Generated/sync-stamp.json' }
$gateStart = $clock.Elapsed.TotalSeconds
$gate = Invoke-Node @((Join-Path $tools 'check-import.mjs'))
$times.Add("release-gate $(Format-Duration ($clock.Elapsed.TotalSeconds - $gateStart))")
$gate.Out | ForEach-Object { Write-Host "  $_" }
if ($ImportOnly) { Write-StepTimes; Write-Host 'Partial sync done (import only): release.ps1 still needs a full sync-import run.'; exit $UnrealExit.Ok }
if ($gate.Code -ne 0) { Fail 'release-gate' 'check-import.mjs still reports the import as stale (see above)' }
$dirty = & git -C $root status --porcelain=v1 --untracked-files=no
if ($dirty) { Write-Host "Note: versioned files changed (commit them with their LFS locks before a release):`n$($dirty -join "`n")" -ForegroundColor Yellow }
Write-StepTimes
Write-Host 'LUNDEN_SYNC_IMPORT_OK'
exit $UnrealExit.Ok
