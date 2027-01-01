# Exercise the real wrapper's exit codes. The fake editor writes the same report fields as UE 5.8.
$ErrorActionPreference = 'Stop'
$tools = Split-Path $PSScriptRoot
$temp = Join-Path ([IO.Path]::GetTempPath()) ('Lunden editor test ' + [guid]::NewGuid().ToString('N'))
$runner = (Get-Process -Id $PID).Path
$fixture = Join-Path $temp 'tools\unreal-engine'
$engine = Join-Path $temp 'engine'
$project = Join-Path $temp 'unreal\Lunden'
$previous = $env:LUNDEN_TEST_EDITOR
$previousMin = $env:LUNDEN_MIN_FREE_GB
$previousWarn = $env:LUNDEN_WARN_FREE_GB
$previousSkip = $env:LUNDEN_SKIP_LFS_CHECK
$previousMem = $env:LUNDEN_MIN_FREE_MEM_GB
$previousMemWait = $env:LUNDEN_MEM_WAIT_SECONDS
try {
    . "$tools\common.ps1"
    New-Item -ItemType Directory -Path $temp | Out-Null
    $releaseHelper = Join-Path $temp 'release-helper'
    $helperPidFile = Join-Path $temp 'helper-pid'
    $helper = $null
    $helperCommand = @"
`$deadline = (Get-Date).AddSeconds(15)
while (-not (Test-Path -LiteralPath '$releaseHelper') -and (Get-Date) -lt `$deadline) { Start-Sleep -Milliseconds 50 }
"@
    $helperEncoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($helperCommand))
    $editorCommand = @"
`$helper = Start-Process -FilePath '$runner' -ArgumentList '-NoProfile -NonInteractive -EncodedCommand $helperEncoded' -NoNewWindow -PassThru
Set-Content -LiteralPath '$helperPidFile' -Value `$helper.Id
exit 23
"@
    $editorEncoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($editorCommand))
    try {
        $code = Invoke-UnrealProcess $runner "-NoProfile -NonInteractive -EncodedCommand $editorEncoded"
        if ($code -ne 23) { throw "Editor process returned $code, expected 23" }
        $helper = Get-Process -Id (Get-Content -LiteralPath $helperPidFile) -ErrorAction SilentlyContinue
        if (-not $helper) { throw 'Editor wrapper waited for the background helper.' }
        Write-Host 'PASS: editor process exit is independent of its background helper.'
    } finally {
        New-Item -ItemType File -Path $releaseHelper | Out-Null
        if ($helper) { Wait-Process -InputObject $helper -Timeout 5 -ErrorAction SilentlyContinue }
    }

    # #2727: a sync-import step waits for its own process only, and a step past its limit is stopped and reported
    $sleeperPidFile = Join-Path $temp 'sleeper-pid'
    $stepCommand = @"
`$helper = Start-Process -FilePath '$runner' -ArgumentList '-NoProfile -NonInteractive -EncodedCommand $helperEncoded' -NoNewWindow -PassThru
exit 7
"@
    $stepEncoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($stepCommand))
    $quick = Invoke-StepProcess $runner @('-NoProfile', '-NonInteractive', '-EncodedCommand', $stepEncoded) 60
    if ($quick.TimedOut -or $quick.Code -ne 7) { throw "Step returned $($quick.Code) (timed out: $($quick.TimedOut)), expected 7" }
    $hangCommand = @"
`$child = Start-Process -FilePath '$runner' -ArgumentList '-NoProfile -NonInteractive -Command Start-Sleep 120' -NoNewWindow -PassThru
Set-Content -LiteralPath '$sleeperPidFile' -Value `$child.Id
Start-Sleep 120
"@
    $hangEncoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($hangCommand))
    $slow = Invoke-StepProcess $runner @('-NoProfile', '-NonInteractive', '-EncodedCommand', $hangEncoded) 4
    Start-Sleep -Milliseconds 500
    $left = Get-Process -Id (Get-Content -LiteralPath $sleeperPidFile) -ErrorAction SilentlyContinue
    if (-not $slow.TimedOut -or $slow.Code -ne -1 -or $slow.Seconds -gt 40 -or $left) {
        throw "Hung step: timed out $($slow.TimedOut), code $($slow.Code), $($slow.Seconds) s, child still running: $([bool]$left)"
    }
    if ($env:GIT_TERMINAL_PROMPT -ne '0' -or $env:GCM_INTERACTIVE -ne 'Never') { throw 'Git prompts are not turned off' }
    Write-Host 'PASS: a step ends with its own process, a hung step is stopped with its children, Git never prompts.'

    New-Item -ItemType Directory -Path $fixture, $project, "$engine\Engine\Build", "$engine\Engine\Binaries\Win64" | Out-Null
    Copy-Item "$tools\common.ps1", "$tools\run-tests.ps1", "$tools\run-python.ps1" $fixture
    Copy-Item "$tools\..\..\unreal\Lunden\ENGINE_VERSION", "$tools\..\..\unreal\Lunden\Lunden.uproject" $project
    $v = [version](Get-Content "$project\ENGINE_VERSION")
    @{ MajorVersion=$v.Major; MinorVersion=$v.Minor; PatchVersion=$v.Build; Changelist=1; BranchName='fixture' } |
        ConvertTo-Json | Set-Content "$engine\Engine\Build\Build.version"
    New-Item -ItemType File "$engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" | Out-Null
    Add-Content -LiteralPath "$fixture\common.ps1" -Value @'
function Invoke-UnrealProcess([string]$Exe, [string]$ArgLine) {
    if ($env:LUNDEN_TEST_EDITOR -eq 'python-flags') { Write-Host $ArgLine; return 0 }
    if ($env:LUNDEN_TEST_EDITOR -eq 'must-not-run') { throw 'the editor was started despite too little free space' }
    # #2794: a step whose log reports a full disk after saving an asset
    if ($ArgLine -match '-abslog=(?:"([^"]+)"|(\S+))') { $logPath = if ($Matches[1]) { $Matches[1] } else { $Matches[2] } }
    if ($env:LUNDEN_TEST_EDITOR -eq 'disk-full') {
        Set-Content -LiteralPath $logPath -Value @(
            'LogSavePackage: Moving output files for package: /Game/Lunden/Weather/BP_LundenRealWeather',
            'LogFileManager: Error: WriteFile failed: There is not enough space on the disk.')
    }
    # #2867: a finished build during which a caller of the rebuilt Blueprint failed to compile, and the check of that caller
    if ($env:LUNDEN_TEST_EDITOR -like 'callers-*') {
        if ($ArgLine -like '*check_blueprints.py*') {
            if ($ArgLine -notlike '*check_blueprints.py /Game/Lunden/Player/BPC_LundenHand*') { throw "unexpected check: $ArgLine" }
            Set-Content -LiteralPath $logPath -Value 'LogPython: LUNDEN_BLUEPRINTS_CHECKED 1'
            return $(if ($env:LUNDEN_TEST_EDITOR -eq 'callers-broken') { 1 } else { 0 })
        }
        $at = '[2026.12.13-12.36.21:814][  0]'
        $caller = $at + 'LogBlueprint: Error: [AssetLog] E:\x y\unreal\Lunden\Content\Lunden\Player\BPC_LundenHand.uasset: [Compiler] Could not find a function named "UseCatch".'
        $ok = $at + 'LogPython: LUNDEN_DUMMY_OK 1234'
        $summary = $at + 'LogInit: Display: LogBlueprint: Error: [AssetLog] the closing summary repeats it'
        Set-Content -LiteralPath $logPath -Value $(switch ($env:LUNDEN_TEST_EDITOR) {
            'callers-late' { @($ok, $caller, $summary) }
            'callers-unfinished' { @($caller, $summary) }
            'callers-other' { @($caller, ($at + 'LogSavePackage: Error: Could not save the package'), $ok, $summary) }
            default { @($caller, $caller, $ok, $summary) }
        })
        return 1
    }
    if ($ArgLine -like '*-run=pythonscript*') { return 0 }
    if ($ArgLine -notlike '*-EnablePlugins=PythonAutomationTest*' -or
        $ArgLine -notlike '*Automation RunTests Editor.Python.Lunden.; Quit*' -or
        $ArgLine -notmatch '-ReportExportPath="([^"]+)"') { throw "Unexpected editor command: $ArgLine" }
    $index = Join-Path $Matches[1] 'index.json'
    $result = @{ succeeded=1; succeededWithWarnings=0; failed=0; notRun=0 }
    switch ($env:LUNDEN_TEST_EDITOR) {
        'no-report' { return 0 }
        'test-failure' { $result.succeeded=0; $result.failed=1 }
        'not-run' { $result.notRun=1 }
    }
    $result | ConvertTo-Json | Set-Content -LiteralPath $index
    if ($env:LUNDEN_TEST_EDITOR -eq 'editor-failure') { return 255 }
    return 0
}
'@
    $env:LUNDEN_MIN_FREE_GB = '0' # (these cases are about the report, not this machine's free space)
    $env:LUNDEN_MIN_FREE_MEM_GB = '0' # (nor its free memory, #3301)
    foreach ($case in 'success', 'no-report', 'test-failure', 'not-run', 'editor-failure') {
        $env:LUNDEN_TEST_EDITOR = $case
        & $runner -NoProfile -NonInteractive -File "$fixture\run-tests.ps1" -EngineDir $engine
        $expected = if ($case -eq 'success') { 0 } else { 1 }
        if ($LASTEXITCODE -ne $expected) { throw "Editor fixture '$case' returned $LASTEXITCODE, expected $expected" }
    }
    Write-Host 'PASS: editor success, missing report, failed or unrun test, and nonzero editor exit.'

    # #2794: too little free space stops a step before the editor starts; a disk-full log fails it and names the assets
    $env:LUNDEN_MIN_FREE_GB = '0'; $env:LUNDEN_WARN_FREE_GB = '0'
    if (Test-StepFreeSpace 'probe' $temp) { throw 'a 0 GB limit refused the step' }
    $env:LUNDEN_MIN_FREE_GB = '1000000'
    $refused = Test-StepFreeSpace 'build_probe' $temp
    if ($refused -notmatch "GB free on .* below the 1000000 GB needed before step 'build_probe'") { throw "low-space message: $refused" }
    $diskLog = Join-Path $temp 'disk.log'
    Set-Content -LiteralPath $diskLog -Value @('LogInit: ok', 'Error: There is not enough space on the disk.', 'ERROR_DISK_FULL',
        'LogZen: Warning: 507 Insufficient Storage', 'cp: No space left on device',
        'LogSavePackage: Moving output files for package: /Game/Lunden/Maps/Level_kvarteret_interaction',
        'Saved C:\Lunden\unreal\Lunden\Content\Lunden\Weather\ST_LundenRealWeather.uasset')
    $fullLines = @(Find-DiskFullLines $diskLog)
    if ($fullLines.Count -ne 4) { throw "disk-full lines: $($fullLines.Count), expected 4" }
    $saved = @(Get-SavedAssets $diskLog)
    if ($saved -notcontains '/Game/Lunden/Maps/Level_kvarteret_interaction' -or -not ($saved | Where-Object { $_ -like '*ST_LundenRealWeather.uasset' })) { throw "saved assets: $($saved -join ', ')" }
    $dummy = Join-Path $temp 'dummy_step.py'
    Set-Content -LiteralPath $dummy -Value 'print("LUNDEN_DUMMY")'
    $cases = @(
        @{ Script = 'run-tests.ps1'; Args = @(); Editor = 'must-not-run'; Min = '1000000'; Code = 7; Says = 'below the 1000000 GB needed' },
        @{ Script = 'run-python.ps1'; Args = @($dummy); Editor = 'must-not-run'; Min = '1000000'; Code = 7; Says = "before step 'run-python dummy_step.py'" },
        @{ Script = 'run-python.ps1'; Args = @($dummy); Editor = 'success'; Min = '0'; Code = 0; Says = 'exit code 0' },
        @{ Script = 'run-python.ps1'; Args = @($dummy); Editor = 'disk-full'; Min = '0'; Code = 7; Says = '/Game/Lunden/Weather/BP_LundenRealWeather' },
        @{ Script = 'run-tests.ps1'; Args = @(); Editor = 'disk-full'; Min = '0'; Code = 7; Says = 'DISK FULL in step' })
    foreach ($c in $cases) {
        $env:LUNDEN_TEST_EDITOR = $c.Editor; $env:LUNDEN_MIN_FREE_GB = $c.Min
        $scriptArgs = @($c.Args)
        $text = & $runner -NoProfile -NonInteractive -File "$fixture\$($c.Script)" @scriptArgs -EngineDir $engine 2>&1 | Out-String
        if ($LASTEXITCODE -ne $c.Code -or $text -notlike "*$($c.Says)*") {
            throw "$($c.Script) '$($c.Editor)' with $($c.Min) GB: exit $LASTEXITCODE (expected $($c.Code)), output:`n$text"
        }
    }
    Write-Host 'PASS: low free space stops run-python and run-tests before the editor; a disk-full log fails them and names the saved assets.'

    # #3301: too little free memory waits, then stops a step before the editor starts
    $env:LUNDEN_MIN_FREE_GB = '0'; $env:LUNDEN_MIN_FREE_MEM_GB = $null; $env:LUNDEN_MEM_WAIT_SECONDS = $null
    $limits = Get-FreeMemoryLimits
    if ($limits.Min -ne 6 -or $limits.WaitSeconds -ne 600) { throw "memory defaults: $($limits.Min) GB, $($limits.WaitSeconds) s" }
    if ($env:OS -eq 'Windows_NT' -and -not ((Get-FreeMemoryGb) -gt 0)) { throw 'the free memory of Windows was not read' }
    $realFreeMemory = ${function:Get-FreeMemoryGb}
    try {
        # free memory comes back on the third reading: the step waits and then starts
        $script:readings = 0
        function Get-FreeMemoryGb { $script:readings++; if ($script:readings -lt 3) { 1.1 } else { 8.0 } }
        $env:LUNDEN_MIN_FREE_MEM_GB = '6'; $env:LUNDEN_MEM_WAIT_SECONDS = '30'
        $busy = Wait-StepFreeMemory 'build_probe' 1
        if ($busy -or $script:readings -ne 3) { throw "wait for memory: '$busy' after $script:readings readings" }
        function Get-FreeMemoryGb { 1.1 }
        $env:LUNDEN_MEM_WAIT_SECONDS = '2'
        $clock = [Diagnostics.Stopwatch]::StartNew()
        $busy = Wait-StepFreeMemory 'build_probe' 1
        if ($busy -notmatch "only 1.1 GB memory free, below the 6 GB needed before step 'build_probe'" -or $clock.Elapsed.TotalSeconds -lt 2) {
            throw "low-memory message after $($clock.Elapsed.TotalSeconds) s: $busy"
        }
        $env:LUNDEN_MIN_FREE_MEM_GB = '0.5'
        if (Wait-StepFreeMemory 'build_probe') { throw 'the limit from LUNDEN_MIN_FREE_MEM_GB was not used' }
        function Get-FreeMemoryGb { $null }
        $env:LUNDEN_MIN_FREE_MEM_GB = '6'
        if (Wait-StepFreeMemory 'build_probe') { throw 'unreadable memory refused the step' }
    } finally { ${function:Get-FreeMemoryGb} = $realFreeMemory }
    Add-Content -LiteralPath "$fixture\common.ps1" -Value 'function Get-FreeMemoryGb { 1.1 }'
    $env:LUNDEN_TEST_EDITOR = 'must-not-run'; $env:LUNDEN_MIN_FREE_MEM_GB = '6'; $env:LUNDEN_MEM_WAIT_SECONDS = '1'
    foreach ($c in @(@('run-python.ps1', @($dummy), "before step 'run-python dummy_step.py'"), @('run-tests.ps1', @(), "before step 'run-tests "))) {
        $scriptArgs = @($c[1])
        $text = & $runner -NoProfile -NonInteractive -File "$fixture\$($c[0])" @scriptArgs -EngineDir $engine 2>&1 | Out-String
        # (the console wraps the long message: compare without line breaks)
        if ($LASTEXITCODE -ne 8 -or ($text -replace '\r?\n', '') -notlike "*$($c[2])*") { throw "$($c[0]) with 1.1 GB free: exit $LASTEXITCODE (expected 8), output:`n$text" }
    }
    $env:LUNDEN_MIN_FREE_MEM_GB = '0'
    Write-Host 'PASS: too little free memory waits, then stops run-python and run-tests before the editor (exit 8).'

    # #2867: errors in the callers of a rebuilt Blueprint are settled by compiling those callers in a fresh editor; anything else fails
    New-Item -ItemType Directory -Force -Path "$fixture\python" | Out-Null
    Copy-Item "$tools\python\check_blueprints.py" "$fixture\python"
    foreach ($case in @(@('callers-recovered', 0, $true), @('callers-broken', 1, $true), @('callers-late', 1, $false), @('callers-unfinished', 1, $false), @('callers-other', 1, $false))) {
        $env:LUNDEN_TEST_EDITOR = $case[0]; $env:LUNDEN_MIN_FREE_GB = '0'
        $text = & $runner -NoProfile -NonInteractive -File "$fixture\run-python.ps1" $dummy -EngineDir $engine 2>&1 | Out-String
        if ($LASTEXITCODE -ne $case[1] -or ($text -like '*checking the Blueprints*BPC_LundenHand*') -ne $case[2]) {
            throw "run-python '$($case[0])': exit $LASTEXITCODE (expected $($case[1])), output:`n$text"
        }
    }
    Write-Host 'PASS: a finished build passes when the callers that complained compile afterwards; broken callers and other errors fail it.'

    # #2795: Unreal assets left as Git LFS pointers (.lfsconfig excludes unreal/** until the checkout opts in) stop the engine
    $env:LUNDEN_SKIP_LFS_CHECK = $null
    $noLfs = @('-c', 'filter.lfs.clean=', '-c', 'filter.lfs.smudge=', '-c', 'filter.lfs.process=', '-c', 'filter.lfs.required=false')
    function Invoke-TestGit([string[]]$GitArgs) { $o = $ErrorActionPreference; $ErrorActionPreference = 'Continue'; try { & git -C $temp @noLfs @GitArgs 2>&1 | Out-Null } finally { $ErrorActionPreference = $o } }
    if ((Find-LfsPointers $temp).Checked) { throw 'a folder without Git was checked' }
    $content = Join-Path $project 'Content'
    New-Item -ItemType Directory -Force -Path $content | Out-Null
    Set-Content -LiteralPath (Join-Path $temp '.gitattributes') -Value 'unreal/**/*.uasset filter=lfs diff=lfs merge=lfs -text lockable'
    Set-Content -LiteralPath (Join-Path $temp '.lfsconfig') -Value "[lfs]`n`tfetchexclude = unreal/**"
    $pointerText = "version https://git-lfs.github.com/spec/v1`noid sha256:4d7a214614ab2935c943f9e0ff69d22eadbb8f32b1258daaa5e2ca24d17e2393`nsize 12345`n"
    [IO.File]::WriteAllText((Join-Path $content 'M_LundenGrass.uasset'), $pointerText)
    [IO.File]::WriteAllBytes((Join-Path $content 'M_LundenTiled.uasset'), [byte[]](1..200))
    [IO.File]::WriteAllText((Join-Path $temp 'notes.txt'), $pointerText) # (outside unreal/: never an asset)
    Invoke-TestGit @('init', '-q'); Invoke-TestGit @('add', '.gitattributes', '.lfsconfig', 'notes.txt', 'unreal/Lunden/Content')
    $found = Find-LfsPointers $temp
    if (-not $found.Checked -or -not $found.Excluded -or @($found.Pointers) -join ',' -ne 'unreal/Lunden/Content/M_LundenGrass.uasset') {
        throw "pointers: checked $($found.Checked), excluded $($found.Excluded), $(@($found.Pointers) -join ',')"
    }
    $message = Test-LfsCheckout $temp
    if ($message -notlike '*M_LundenGrass.uasset*' -or $message -notlike '*lfs.fetchexclude still excludes unreal/***' -or $message -notlike '*check-lfs.ps1 -Fix*') { throw "LFS message: $message" }
    if (-not (Set-LfsOptIn $temp)) { throw 'Set-LfsOptIn did not leave lfs.fetchexclude blank' }
    if ((Find-LfsPointers $temp).Excluded -or (Test-LfsCheckout $temp) -notlike '*has not fetched them*') { throw 'an opted-in checkout with a pointer' }
    $env:LUNDEN_SKIP_LFS_CHECK = '1'
    if (Test-LfsCheckout $temp) { throw 'LUNDEN_SKIP_LFS_CHECK=1 did not skip the check' }
    $env:LUNDEN_SKIP_LFS_CHECK = $null
    $env:LUNDEN_TEST_EDITOR = 'must-not-run'; $env:LUNDEN_MIN_FREE_GB = '0'
    $text = & $runner -NoProfile -NonInteractive -File "$fixture\run-python.ps1" $dummy -EngineDir $engine 2>&1 | Out-String
    if ($LASTEXITCODE -ne 5 -or $text -notlike '*M_LundenGrass.uasset*' -or $text -notlike '*Nothing was run*') { throw "run-python with an LFS pointer: exit $LASTEXITCODE, output:`n$text" }
    [IO.File]::WriteAllBytes((Join-Path $content 'M_LundenGrass.uasset'), [byte[]](1..200))
    if (Test-LfsCheckout $temp) { throw 'a checked-out asset still reported as a pointer' }
    Write-Host 'PASS: Unreal assets left as LFS pointers are listed with the fix and stop run-python before the editor.'

    $protected = Join-Path $content 'M_LundenGrass.uasset'
    $writable = Join-Path $content 'M_LundenTiled.uasset'
    $untracked = Join-Path $content 'Untracked.uasset'
    Set-Content -LiteralPath $untracked -Value 'untracked package'
    (Get-Item -LiteralPath $protected).IsReadOnly = $true
    (Get-Item -LiteralPath $untracked).IsReadOnly = $true
    foreach ($fail in $false, $true) {
        $failed = $false
        try {
            Invoke-WithWritableUnrealPackages $temp {
                if ((Get-Item -LiteralPath $protected).IsReadOnly) { throw 'tracked package is still read-only' }
                if (-not (Get-Item -LiteralPath $untracked).IsReadOnly) { throw 'untracked package became writable' }
                [IO.File]::AppendAllText($protected, 'package write')
                if ($fail) { throw 'simulated builder failure' }
            }
        } catch {
            if ($_.Exception.Message -ne 'simulated builder failure') { throw }
            $failed = $true
        }
        if ($fail -ne $failed -or -not (Get-Item -LiteralPath $protected).IsReadOnly -or (Get-Item -LiteralPath $writable).IsReadOnly) {
            throw 'unexpected builder result or package attributes'
        }
    }
    Remove-Item -LiteralPath (Join-Path $temp '.git') -Recurse -Force
    Write-Host 'PASS: tracked package is writable during the build and restored on success or failure.'

    # #2379: run the same import command in each project's locked engine.
    $env:LUNDEN_TEST_EDITOR = 'python-flags'
    foreach ($minor in 8, 9) {
        $patch = if ($minor -eq 8) { 4 } else { 0 }
        Set-Content "$project\ENGINE_VERSION" "5.$minor.$patch"
        @{ EngineAssociation="5.$minor" } | ConvertTo-Json | Set-Content "$project\Lunden.uproject"
        @{ MajorVersion=5; MinorVersion=$minor; PatchVersion=$patch; Changelist=1; BranchName='fixture' } |
            ConvertTo-Json | Set-Content "$engine\Engine\Build\Build.version"
        $text = & $runner -NoProfile -NonInteractive -File "$fixture\run-python.ps1" $dummy -Summary -EngineDir $engine 2>&1 | Out-String
        $flags = $text -split '\s+'
        if ($LASTEXITCODE -ne 0 -or $flags -notcontains '-run=pythonscript' -or
            ($flags -contains '-nullrhi') -ne ($minor -eq 8) -or
            ($flags -contains '-AllowCommandletRendering') -ne ($minor -eq 9) -or
            ($flags -contains '-RenderOffScreen') -ne ($minor -eq 9)) {
            throw "Unexpected Python command for 5.$minor (exit $LASTEXITCODE): $text"
        }
    }
    Write-Host 'PASS: Python uses NullRHI on 5.8 and offscreen rendering on 5.9.'
} finally {
    $env:LUNDEN_TEST_EDITOR = $previous
    $env:LUNDEN_MIN_FREE_GB = $previousMin
    $env:LUNDEN_WARN_FREE_GB = $previousWarn
    $env:LUNDEN_SKIP_LFS_CHECK = $previousSkip
    $env:LUNDEN_MIN_FREE_MEM_GB = $previousMem
    $env:LUNDEN_MEM_WAIT_SECONDS = $previousMemWait
    if (Test-Path $temp) { Remove-Item -LiteralPath $temp -Recurse -Force }
}
# The last child may be an expected negative probe. Actions inherits its exit code otherwise.
exit 0
