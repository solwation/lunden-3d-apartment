# Lunden Unreal tooling (#2243): shared functions, dot-sourced by the tools/unreal-engine/*.ps1 scripts.
# Windows PowerShell 5.1+ (powershell.exe) or PowerShell 7 (pwsh). Nothing here installs, deletes or changes
# anything outside unreal/Lunden/Saved (logs and reports).
#
# Exit codes used by all scripts (docs/development/unreal.md "Scripts"):
#   0 ok | 1 command failed | 2 engine not found | 3 wrong engine version | 4 toolchain (VS/MSVC/SDK) missing
#   5 project files invalid (also: Unreal assets still Git LFS pointers, #2795) | 6 project on an unsupported path (WSL/UNC) | 7 disk full or too little free space (#2794)
#   8 too little free memory to start the editor (#3301)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

$script:UnrealExit = @{ Ok = 0; Failed = 1; EngineMissing = 2; EngineVersion = 3; Toolchain = 4; Project = 5; Path = 6; DiskFull = 7; LowMemory = 8 }

# #2727: unattended runs never wait for a credential dialog or prompt. Git, Git LFS and Git Credential Manager started by
# these scripts or their children (node, the editor's source control) fail at once instead of waiting for a person.
$env:GIT_TERMINAL_PROMPT = '0'
$env:GCM_INTERACTIVE = 'Never'

# Minimums from Epic's UE 5.8 requirements (docs/development/unreal.md "Requirements").
$script:UnrealMinVsVersion = [version]'17.14'     # VS 2022 17.14+, or VS 2026 (18.x)
$script:UnrealMinMsvc = [version]'14.38'          # recommended 14.50
$script:UnrealMinWindowsSdk = [version]'10.0.22621.0'
$script:UnrealVsInstallHint = 'Install Visual Studio 2022 Community with: vs_community.exe --config tools\unreal-engine\lunden-unreal.vsconfig (bootstrapper https://aka.ms/vs/17/release/vs_community.exe), or add the components to an existing install via the Visual Studio Installer (More > Import configuration).'

function Get-LundenRepoRoot {
	[System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..')).TrimEnd('\')
}

function Get-LundenProject {
	<# The .uproject, its EngineAssociation and the exact locked version from unreal/Lunden/ENGINE_VERSION. #>
	$root = Get-LundenRepoRoot
	$dir = Join-Path $root 'unreal\Lunden'
	$uproject = Join-Path $dir 'Lunden.uproject'
	$versionFile = Join-Path $dir 'ENGINE_VERSION'
	$problems = @()
	$association = $null
	$locked = $null
	if (-not (Test-Path -LiteralPath $uproject)) { $problems += "missing $uproject" }
	else {
		try { $association = (Get-Content -LiteralPath $uproject -Raw | ConvertFrom-Json).EngineAssociation }
		catch { $problems += "Lunden.uproject is not valid JSON: $($_.Exception.Message)" }
	}
	if (-not (Test-Path -LiteralPath $versionFile)) { $problems += "missing $versionFile" }
	else { $locked = (Get-Content -LiteralPath $versionFile -Raw).Trim() }
	if ($locked -and $locked -notmatch '^\d+\.\d+\.\d+$') { $problems += "ENGINE_VERSION '$locked' is not MAJOR.MINOR.PATCH" }
	if ($locked -and $association -and -not $locked.StartsWith("$association.")) {
		$problems += "ENGINE_VERSION $locked does not match EngineAssociation $association in Lunden.uproject"
	}
	[pscustomobject]@{
		RepoRoot = $root; Dir = $dir; UProject = $uproject; Association = $association; LockedVersion = $locked
		Problems = $problems; IsUncPath = $root.StartsWith('\\')
	}
}

function Get-UnrealBuildVersion([string]$EngineRoot) {
	$f = Join-Path $EngineRoot 'Engine\Build\Build.version'
	if (-not (Test-Path -LiteralPath $f)) { return $null }
	$j = Get-Content -LiteralPath $f -Raw | ConvertFrom-Json
	[pscustomobject]@{ Version = "$($j.MajorVersion).$($j.MinorVersion).$($j.PatchVersion)"; Changelist = $j.Changelist; Branch = $j.BranchName }
}

function Find-UnrealEngine([string]$Association, [string]$Override) {
	<# Candidate engine roots in priority order; the first one with Engine\Build\Build.version wins. #>
	$candidates = New-Object System.Collections.ArrayList
	if ($Override) { [void]$candidates.Add([pscustomobject]@{ Root = $Override; Source = 'parameter/LUNDEN_UNREAL_ENGINE_ROOT' }) }
	foreach ($key in @("HKLM:\SOFTWARE\EpicGames\Unreal Engine\$Association", "HKLM:\SOFTWARE\WOW6432Node\EpicGames\Unreal Engine\$Association")) {
		$v = Get-ItemProperty -LiteralPath $key -Name InstalledDirectory -ErrorAction SilentlyContinue
		if ($v) { [void]$candidates.Add([pscustomobject]@{ Root = $v.InstalledDirectory; Source = "registry $key" }) }
	}
	$dat = Join-Path $env:ProgramData 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
	if (Test-Path -LiteralPath $dat) {
		try {
			foreach ($i in (Get-Content -LiteralPath $dat -Raw | ConvertFrom-Json).InstallationList) {
				if ($i.AppName -eq "UE_$Association") { [void]$candidates.Add([pscustomobject]@{ Root = $i.InstallLocation; Source = 'Epic Games Launcher (LauncherInstalled.dat)' }) }
			}
		} catch { }
	}
	[void]$candidates.Add([pscustomobject]@{ Root = (Join-Path $env:ProgramFiles "Epic Games\UE_$Association"); Source = 'default Launcher path' })
	foreach ($c in $candidates) {
		if (-not $c.Root) { continue }
		$bv = Get-UnrealBuildVersion $c.Root
		if ($bv) {
			return [pscustomobject]@{
				Root = $c.Root; Source = $c.Source; Version = $bv.Version; Changelist = $bv.Changelist
				EditorCmd = Join-Path $c.Root 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
				BuildBat = Join-Path $c.Root 'Engine\Build\BatchFiles\Build.bat'
				RunUAT = Join-Path $c.Root 'Engine\Build\BatchFiles\RunUAT.bat'
				Searched = $candidates
			}
		}
	}
	[pscustomobject]@{ Root = $null; Searched = $candidates }
}

function Get-LundenVsConfigComponents {
	$f = Join-Path $PSScriptRoot 'lunden-unreal.vsconfig'
	if (-not (Test-Path -LiteralPath $f)) { return @() }
	@((Get-Content -LiteralPath $f -Raw | ConvertFrom-Json).components)
}

function Find-VisualStudio {
	<# Every VS 2022/2026 instance with its MSVC toolsets and which tools/unreal-engine/lunden-unreal.vsconfig components it has. #>
	$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
	if (-not (Test-Path -LiteralPath $vswhere)) { return @() }
	$json = & $vswhere -products * -all -prerelease -include packages -format json | Out-String
	# Windows PowerShell 5.1 emits a JSON array as ONE pipeline object, so @(... | ConvertFrom-Json) would wrap the whole
	# array as a single element once two VS instances exist (e.g. Build Tools + Community); assign first, then unroll
	$parsed = $json | ConvertFrom-Json
	$instances = @($parsed)
	$wanted = Get-LundenVsConfigComponents
	foreach ($i in $instances) {
		if (-not $i.installationPath) { continue }
		$ids = @($i.packages | Where-Object { $_.type -in @('Workload', 'Component') } | ForEach-Object { $_.id })
		$msvcDir = Join-Path $i.installationPath 'VC\Tools\MSVC'
		$msvc = @()
		if (Test-Path -LiteralPath $msvcDir) {
			$msvc = @(Get-ChildItem -LiteralPath $msvcDir -Directory | Where-Object { $_.Name -match '^\d+\.\d+\.\d+$' } | ForEach-Object { [version]$_.Name } | Sort-Object -Descending)
		}
		[pscustomobject]@{
			Name = $i.displayName; Version = [version]$i.installationVersion; Path = $i.installationPath
			# Unreal-specific VS components (IDE integration) are optional and never checked.
			Msvc = $msvc; Components = $ids; MissingComponents = @($wanted | Where-Object { $_ -notmatch 'Unreal' -and $ids -notcontains $_ })
			IsBuildTools = $i.productId -eq 'Microsoft.VisualStudio.Product.BuildTools'
		}
	}
}

function Find-WindowsSdk {
	$roots = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows Kits\Installed Roots' -Name KitsRoot10 -ErrorAction SilentlyContinue
	if (-not $roots) { return @() }
	$inc = Join-Path $roots.KitsRoot10 'Include'
	if (-not (Test-Path -LiteralPath $inc)) { return @() }
	@(Get-ChildItem -LiteralPath $inc -Directory | Where-Object { $_.Name -match '^10\.\d+\.\d+\.\d+$' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'um\windows.h')) } |
		ForEach-Object { [version]$_.Name } | Sort-Object -Descending)
}

function Test-UnrealEnvironment([string]$EngineDir, [switch]$SkipToolchain) {
	<# Collects everything and returns @{ Code; Errors; Warnings; Info; Project; Engine }. Never throws for a missing tool. #>
	$errors = New-Object System.Collections.ArrayList
	$warnings = New-Object System.Collections.ArrayList
	$info = New-Object System.Collections.ArrayList
	$code = $UnrealExit.Ok
	$project = Get-LundenProject
	[void]$info.Add("Project:        $($project.UProject)")
	[void]$info.Add("Locked engine:  $($project.LockedVersion) (EngineAssociation $($project.Association))")
	foreach ($p in $project.Problems) { [void]$errors.Add($p); $code = $UnrealExit.Project }
	if ($project.IsUncPath) {
		[void]$warnings.Add("The checkout is on a WSL/UNC path ($($project.RepoRoot)). Unreal builds and the editor must run from a Windows-drive checkout (e.g. C:\Users\...\lunden-3d-apartment); see docs/development/unreal.md 'Where the Unreal checkout lives'.")
	}

	if (-not $EngineDir) { $EngineDir = $env:LUNDEN_UNREAL_ENGINE_ROOT }
	$assoc = if ($project.Association) { $project.Association } else { '5.8' }
	$engine = Find-UnrealEngine $assoc $EngineDir
	if (-not $engine.Root) {
		[void]$errors.Add("Unreal Engine $assoc was not found. Install it with the Epic Games Launcher (Unreal Engine > Library > + > $assoc, default C:\Program Files\Epic Games\UE_$assoc), or pass -EngineDir / set LUNDEN_UNREAL_ENGINE_ROOT to an engine root that contains Engine\Build\Build.version.")
		foreach ($c in $engine.Searched) { [void]$info.Add("  searched: $($c.Root)  [$($c.Source)]") }
		if ($code -eq $UnrealExit.Ok) { $code = $UnrealExit.EngineMissing }
	} else {
		[void]$info.Add("Engine:         $($engine.Root)  [$($engine.Source)]  version $($engine.Version) CL $($engine.Changelist)")
		if ($project.LockedVersion -and $engine.Version -ne $project.LockedVersion) {
			[void]$errors.Add("Wrong engine version: found $($engine.Version) at $($engine.Root), the project is locked to $($project.LockedVersion) (unreal/Lunden/ENGINE_VERSION). Install that hotfix in the Epic Games Launcher (and turn off auto-update for it), or upgrade the lock deliberately in its own issue.")
			if ($code -eq $UnrealExit.Ok) { $code = $UnrealExit.EngineVersion }
		}
		if (-not (Test-Path -LiteralPath $engine.EditorCmd)) { [void]$errors.Add("Missing $($engine.EditorCmd) (incomplete engine install?)"); if ($code -eq $UnrealExit.Ok) { $code = $UnrealExit.EngineMissing } }
	}

	if (-not $SkipToolchain) {
		$vs = @(Find-VisualStudio)
		$okVs = @($vs | Where-Object { $_.Version -ge $UnrealMinVsVersion -and @($_.Msvc | Where-Object { $_ -ge $UnrealMinMsvc }).Count -gt 0 })
		foreach ($v in $vs) {
			$m = if ($v.Msvc.Count) { ($v.Msvc | ForEach-Object { $_.ToString() }) -join ', ' } else { 'none' }
			[void]$info.Add("Visual Studio:  $($v.Name) $($v.Version)  MSVC $m  at $($v.Path)")
			if ($v.MissingComponents.Count) {
				[void]$info.Add("  missing from tools/unreal-engine/lunden-unreal.vsconfig: $($v.MissingComponents -join ', ')")
			}
		}
		if (-not $okVs.Count) {
			[void]$errors.Add("No Visual Studio 2022 17.14+ / 2026 with MSVC v143 $UnrealMinMsvc+ found. $UnrealVsInstallHint")
			if ($code -eq $UnrealExit.Ok) { $code = $UnrealExit.Toolchain }
		}
		# .NET Framework 4.6.2 targeting pack (some engine C# tools); the component, or its reference assemblies.
		$refAsm = Join-Path ${env:ProgramFiles(x86)} 'Reference Assemblies\Microsoft\Framework\.NETFramework\v4.6.2'
		if (-not (@($vs | Where-Object { $_.Components -contains 'Microsoft.Net.Component.4.6.2.TargetingPack' }).Count -or (Test-Path -LiteralPath $refAsm))) {
			[void]$errors.Add(".NET Framework 4.6.2 targeting pack not found (Microsoft.Net.Component.4.6.2.TargetingPack). $UnrealVsInstallHint")
			if ($code -eq $UnrealExit.Ok) { $code = $UnrealExit.Toolchain }
		}
		$sdk = @(Find-WindowsSdk)
		if ($sdk.Count) { [void]$info.Add("Windows SDK:    $(($sdk | ForEach-Object { $_.ToString() }) -join ', ')") }
		if (-not @($sdk | Where-Object { $_ -ge $UnrealMinWindowsSdk }).Count) {
			[void]$errors.Add("No Windows SDK $UnrealMinWindowsSdk+ found (the vsconfig installs Windows11SDK.22621).")
			if ($code -eq $UnrealExit.Ok) { $code = $UnrealExit.Toolchain }
		}
		# UnrealBuildTool runs on the .NET SDK bundled with the engine; a system .NET is informational only.
		$dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
		if ($dotnet) { [void]$info.Add(".NET SDKs:      $((& dotnet --list-sdks 2>$null | ForEach-Object { ($_ -split ' ')[0] }) -join ', ')") }
	}
	[pscustomobject]@{ Code = $code; Errors = $errors; Warnings = $warnings; Info = $info; Project = $project; Engine = $engine }
}

function Write-UnrealEnvironment($Report) {
	foreach ($l in $Report.Info) { Write-Host $l }
	foreach ($w in $Report.Warnings) { Write-Host "WARNING: $w" -ForegroundColor Yellow }
	foreach ($e in $Report.Errors) { Write-Host "ERROR: $e" -ForegroundColor Red }
}

function ConvertTo-UnrealArg([string]$Value) {
	<# Unreal parses its raw command line itself (-Key="value with spaces"), so arguments are built as one string. #>
	if ($Value -match '[\s;]') { '"' + $Value + '"' } else { $Value }
}

function Format-UnrealCommand([string]$Exe, [string]$ArgLine) {
	'"' + $Exe + '" ' + $ArgLine
}

function Invoke-UnrealProcess([string]$Exe, [string]$ArgLine) {
	<# Wait for the editor itself. Its Trace/Zen services can outlive it. #>
	Write-Host ('> ' + (Format-UnrealCommand $Exe $ArgLine))
	$start = New-Object System.Diagnostics.ProcessStartInfo
	$start.FileName = $Exe
	$start.Arguments = $ArgLine
	$start.WorkingDirectory = $ExecutionContext.SessionState.Path.CurrentFileSystemLocation.ProviderPath
	$start.UseShellExecute = $false
	$proc = [System.Diagnostics.Process]::Start($start)
	try {
		$proc.WaitForExit()
		$proc.ExitCode
	} finally {
		$proc.Dispose()
	}
}

function Stop-OwnProcessTree([int]$Id) {
	<# #2727: stop a step's process and everything it started, except the engine's per-user services (zenserver,
	   UnrealTraceServer), which other editors on this machine share: they outlive an editor by design. #>
	$children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$Id" -ErrorAction SilentlyContinue)
	foreach ($child in $children) {
		if ($child.Name -notmatch '^(zenserver|UnrealTraceServer)') { Stop-OwnProcessTree ([int]$child.ProcessId) }
	}
	Stop-Process -Id $Id -Force -ErrorAction SilentlyContinue
}

function Invoke-StepProcess([string]$Exe, [string[]]$ArgList, [int]$TimeoutSeconds) {
	<# #2727: run one step and wait for its process only (not for pipes or console handles that its children inherit),
	   at most TimeoutSeconds; on a timeout stop its own process tree (Stop-OwnProcessTree). Its output goes straight to
	   this console. Returns Code (-1 after a timeout), TimedOut and Seconds. #>
	$start = New-Object System.Diagnostics.ProcessStartInfo
	$start.FileName = $Exe
	$start.Arguments = (@($ArgList) | ForEach-Object { if ($_ -match '[\s"]' -or $_ -eq '') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ } }) -join ' '
	$start.WorkingDirectory = $ExecutionContext.SessionState.Path.CurrentFileSystemLocation.ProviderPath
	$start.UseShellExecute = $false
	$clock = [System.Diagnostics.Stopwatch]::StartNew()
	$proc = [System.Diagnostics.Process]::Start($start)
	try {
		# WaitForExit(ms) returns when the process exits; it does not wait for redirected streams to reach their end
		$done = $proc.WaitForExit([Math]::Max(1, $TimeoutSeconds) * 1000)
		if (-not $done) {
			Stop-OwnProcessTree $proc.Id
			[void]$proc.WaitForExit(30000)
		}
		[pscustomobject]@{ Code = $(if ($done) { $proc.ExitCode } else { -1 }); TimedOut = -not $done; Seconds = [Math]::Round($clock.Elapsed.TotalSeconds) }
	} finally {
		$proc.Dispose()
	}
}

function Format-Duration([double]$Seconds) {
	$t = [TimeSpan]::FromSeconds([Math]::Round($Seconds))
	if ($t.TotalHours -ge 1) { '{0}h{1:00}m{2:00}s' -f [int][Math]::Floor($t.TotalHours), $t.Minutes, $t.Seconds }
	elseif ($t.TotalMinutes -ge 1) { '{0}m{1:00}s' -f $t.Minutes, $t.Seconds }
	else { '{0}s' -f $t.Seconds }
}

function New-UnrealLogPath([string]$Name) {
	$p = Get-LundenProject
	$dir = Join-Path $p.Dir 'Saved\Logs'
	New-Item -ItemType Directory -Force -Path $dir | Out-Null
	Join-Path $dir ("{0}-{1}.log" -f $Name, (Get-Date -Format 'yyyyMMdd-HHmmss'))
}

function Resolve-UnrealForRun([string]$EngineDir, [string]$What, [scriptblock]$Describe, [switch]$SkipToolchain) {
	<# Checks the environment for a script that runs the engine. On failure prints the problems and what it WOULD run
	   (via $Describe, given a placeholder engine root) and exits with the matching code. Returns the environment. #>
	$envr = Test-UnrealEnvironment -EngineDir $EngineDir -SkipToolchain:$SkipToolchain
	if ($envr.Project.IsUncPath -and $envr.Code -eq $UnrealExit.Ok) {
		[void]$envr.Errors.Add("Refusing to run $What on a WSL/UNC checkout ($($envr.Project.RepoRoot)); use the Windows-drive checkout.")
		$envr.Code = $UnrealExit.Path
	}
	if ($envr.Code -eq $UnrealExit.Ok) {
		# #2795: never start the engine on assets that are still LFS pointers (it saves over them or cannot load them)
		$pointers = Test-LfsCheckout $envr.Project.RepoRoot
		if ($pointers) { [void]$envr.Errors.Add($pointers); $envr.Code = $UnrealExit.Project }
	}
	if ($envr.Code -ne $UnrealExit.Ok) {
		Write-UnrealEnvironment $envr
		$root = if ($envr.Engine.Root) { $envr.Engine.Root } else { "<UE_$($envr.Project.Association) root>" }
		Write-Host ''
		Write-Host "Nothing was run. With a valid environment ${What} would run:" -ForegroundColor Yellow
		Write-Host ('  ' + (& $Describe $root))
		exit $envr.Code
	}
	$envr
}

# #2794: a full C: made an editor step save truncated assets (BP_LundenRealWeather, a 400 KB umap) and carry on. Each Unreal
# step checks the free space on the project's drive first and the step's log for disk-full errors afterwards.
# Hard stop below LUNDEN_MIN_FREE_GB (default 6: this machine's C: runs the release and three workers with about 8.5 GB
# free, so the issue's 15 GB would stop everyone; 6 GB is a *guess* at room for one step's saves and cache writes), a
# warning below LUNDEN_WARN_FREE_GB (default 15, the issue's figure).
$script:UnrealDiskFullPatterns = @(
	'not enough space on the disk', 'There is not enough space', 'ERROR_DISK_FULL', 'ERROR_HANDLE_DISK_FULL',
	'Insufficient Storage', 'No space left on device', 'disk is full', '0x80070070'
)

function Get-FreeSpaceGb([string]$Path) {
	<# Free space for the current user on the drive of $Path, in GB (one decimal), or $null when it cannot be read. #>
	try {
		$rootPath = [System.IO.Path]::GetPathRoot([System.IO.Path]::GetFullPath($Path))
		$drive = New-Object System.IO.DriveInfo $rootPath
		[Math]::Round($drive.AvailableFreeSpace / 1GB, 1)
	} catch { $null }
}

function Get-FreeSpaceLimits {
	$min = 6.0; $warn = 15.0
	if ($env:LUNDEN_MIN_FREE_GB) { $min = [double]::Parse($env:LUNDEN_MIN_FREE_GB, [Globalization.CultureInfo]::InvariantCulture) }
	if ($env:LUNDEN_WARN_FREE_GB) { $warn = [double]::Parse($env:LUNDEN_WARN_FREE_GB, [Globalization.CultureInfo]::InvariantCulture) }
	[pscustomobject]@{ Min = $min; Warn = [Math]::Max($min, $warn) }
}

function Test-StepFreeSpace([string]$Step, [string]$Path) {
	<# #2794: before an Unreal step. Returns $null when the step may run (printing a warning below the warning level),
	   else the message to fail with: the step, the drive, its free space and the limit. #>
	$limits = Get-FreeSpaceLimits
	$free = Get-FreeSpaceGb $Path
	$drive = [System.IO.Path]::GetPathRoot([System.IO.Path]::GetFullPath($Path))
	if ($null -eq $free) { Write-Host "WARNING: [$Step] could not read the free space on $drive; running anyway" -ForegroundColor Yellow; return $null }
	if ($free -lt $limits.Min) {
		return "only $free GB free on $drive, below the $($limits.Min) GB needed before step '$Step' (LUNDEN_MIN_FREE_GB); nothing was run. Free space first (old clones in %TEMP%, unreal/Lunden/Saved, DerivedDataCache)."
	}
	if ($free -lt $limits.Warn) { Write-Host "WARNING: [$Step] $free GB free on $drive (below $($limits.Warn) GB, LUNDEN_WARN_FREE_GB)" -ForegroundColor Yellow }
	$null
}

# #3301: an editor started while Windows had 1.1 GB free (a cook used 11.7 GB). Every editor start waits for free physical
# memory first: LUNDEN_MIN_FREE_MEM_GB (default 6, the orchestra's rule for one editor; 0 turns it off), for at most
# LUNDEN_MEM_WAIT_SECONDS (default 600, a *guess* at one other editor step or two), then it gives up with exit 8. The
# editor slots and the higher figure for a third editor are the orchestra's own rules, not checked here.
function Get-FreeMemoryGb {
	<# Windows' free physical memory in GB (one decimal), or $null when it cannot be read. #>
	try { [Math]::Round((Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop).FreePhysicalMemory / 1MB, 1) } catch { $null }
}

function Get-FreeMemoryLimits {
	$min = 6.0; $wait = 600.0
	if ($env:LUNDEN_MIN_FREE_MEM_GB) { $min = [double]::Parse($env:LUNDEN_MIN_FREE_MEM_GB, [Globalization.CultureInfo]::InvariantCulture) }
	if ($env:LUNDEN_MEM_WAIT_SECONDS) { $wait = [double]::Parse($env:LUNDEN_MEM_WAIT_SECONDS, [Globalization.CultureInfo]::InvariantCulture) }
	[pscustomobject]@{ Min = $min; WaitSeconds = [Math]::Max(0.0, $wait) }
}

function Wait-StepFreeMemory([string]$Step, [int]$PollSeconds = 15) {
	<# #3301: just before an editor start. Returns $null when the editor may start (after waiting, if need be), else the
	   message to fail with: the step, the free memory, the limit and how long it waited. #>
	$limits = Get-FreeMemoryLimits
	if ($limits.Min -le 0) { return $null }
	$clock = [System.Diagnostics.Stopwatch]::StartNew()
	$said = $false
	while ($true) {
		$free = Get-FreeMemoryGb
		if ($null -eq $free) { Write-Host "WARNING: [$Step] could not read the free memory; running anyway" -ForegroundColor Yellow; return $null }
		if ($free -ge $limits.Min) {
			if ($said) { Write-Host "[$Step] $free GB memory free after $(Format-Duration $clock.Elapsed.TotalSeconds); starting" }
			return $null
		}
		$left = $limits.WaitSeconds - $clock.Elapsed.TotalSeconds
		if ($left -le 0) {
			return "only $free GB memory free, below the $($limits.Min) GB needed before step '$Step' (LUNDEN_MIN_FREE_MEM_GB) after waiting $(Format-Duration $clock.Elapsed.TotalSeconds) (LUNDEN_MEM_WAIT_SECONDS); the editor was not started. Close other editors, cooks or builds first."
		}
		if (-not $said) {
			Write-Host "[$Step] $free GB memory free, below $($limits.Min) GB (LUNDEN_MIN_FREE_MEM_GB); waiting up to $(Format-Duration $limits.WaitSeconds)" -ForegroundColor Yellow
			$said = $true
		}
		Start-Sleep -Milliseconds ([int][Math]::Ceiling([Math]::Min([double]$PollSeconds, $left) * 1000))
	}
}

function Find-DiskFullLines([string]$LogPath) {
	<# #2794: the log lines of a step that say the disk was full (empty when none or no log). #>
	if (-not $LogPath -or -not (Test-Path -LiteralPath $LogPath)) { return @() }
	@(Select-String -LiteralPath $LogPath -SimpleMatch -Pattern $script:UnrealDiskFullPatterns | Select-Object -First 20 | ForEach-Object { $_.Line })
}

function Find-TransientCompileAssets([string]$LogPath) {
	<# #2867: while a builder recreates a Blueprint's functions, the Blueprints that call them log compile errors, and the
	   commandlet then exits 1 although the build finished. Returns those callers' packages (/Game/...) when that is all that
	   went wrong: the builder logged its LUNDEN_..._OK line, and every error is a Blueprint compile error before it.
	   Empty otherwise (no OK line, any other error, or an error after the OK line), and the step then fails as before. #>
	if (-not $LogPath -or -not (Test-Path -LiteralPath $LogPath)) { return @() }
	$ok = @(Select-String -LiteralPath $LogPath -CaseSensitive -Pattern 'LogPython: LUNDEN_\w*OK\b' | Select-Object -Last 1)
	if (-not $ok.Count) { return @() }
	$found = New-Object System.Collections.Generic.List[string]
	# (the editor's closing summary repeats every error as "LogInit: Display: ...")
	foreach ($m in (Select-String -LiteralPath $LogPath -CaseSensitive -Pattern '^(\[[^\]]*\]\[[^\]]*\])?\w+: (Error|Fatal)\b|Fatal error|Traceback \(most recent call last\)')) {
		$asset = [regex]::Match($m.Line, 'LogBlueprint: Error: \[AssetLog\] (?:.*?[\\/]Content[\\/]|/Game/)(?<path>[^:]+?)(?:\.\w+)?: \[Compiler\]')
		if (-not $asset.Success -or $m.LineNumber -gt $ok[0].LineNumber) { return @() }
		$package = '/Game/' + $asset.Groups['path'].Value.Replace('\', '/')
		if (-not $found.Contains($package)) { $found.Add($package) }
	}
	@($found)
}

function Get-SavedAssets([string]$LogPath) {
	<# #2794: the packages a step's log says it saved (LogSavePackage, "Saving package", the builders' own "saved" lines):
	   after a disk-full error any of them may be truncated. #>
	if (-not $LogPath -or -not (Test-Path -LiteralPath $LogPath)) { return @() }
	$found = New-Object System.Collections.Generic.List[string]
	foreach ($m in (Select-String -LiteralPath $LogPath -Pattern 'LogSavePackage|Saving package|[Ss]aved')) {
		foreach ($a in [regex]::Matches($m.Line, '(/Game/[\w/.\-]+|[A-Za-z]:[\\/][^\s"'']+\.(uasset|umap))')) {
			$v = $a.Value.TrimEnd('.', ',', ')')
			if (-not $found.Contains($v)) { $found.Add($v) }
		}
	}
	@($found | Select-Object -First 40)
}

function Write-DiskFullReport([string]$Step, [string]$LogPath, [string[]]$Lines) {
	Write-Host "DISK FULL in step '$Step': the log reports a full disk; this step's saved assets may be truncated (log $LogPath)" -ForegroundColor Red
	foreach ($l in $Lines) { Write-Host "  $l" -ForegroundColor Red }
	$assets = @(Get-SavedAssets $LogPath)
	if ($assets.Count) {
		Write-Host 'Assets this step saved (check or restore them with git before going on):' -ForegroundColor Red
		foreach ($a in $assets) { Write-Host "  $a" -ForegroundColor Red }
	} else { Write-Host 'The log names no saved assets; check git status in unreal/Lunden for changed .uasset/.umap files.' -ForegroundColor Red }
}

# #2795: .lfsconfig excludes unreal/** from LFS downloads (agent and cloud clones, quota). A Windows Unreal checkout must opt
# in with `git config lfs.fetchexclude " "`; without it `git lfs pull` exits 0 and leaves every Unreal asset as its pointer
# text (the exclusion also covers checkout, so objects already in .git/lfs are not used either), and the editor then
# reports "Package is unloadable" or a builder overwrites the pointer. The scripts that run the engine refuse to start then.
# The opt-in used to be documented as `git config lfs.fetchexclude ""`, which silently does nothing in Windows PowerShell
# 5.1: it drops the empty argument, so git only reads the key (exit 1, no output). A single space works in cmd, Git Bash,
# PowerShell 5.1 and 7 alike (git lfs trims it to no pattern; verified with a file:// LFS remote).
$script:LfsPointerMark = 'version https://git-lfs.github.com/spec/v1'
$script:LfsFixCommand = 'git config lfs.fetchexclude " "   then   git lfs pull   (or: powershell -NoProfile -File tools\unreal-engine\check-lfs.ps1 -Fix)'

function Set-LfsOptIn([string]$RepoRoot) {
	<# #2795: git config --local lfs.fetchexclude " " (a space, which every shell passes on; see above). True when this
	   checkout then excludes nothing. #>
	$git = (Get-Command git -ErrorAction Stop).Source
	$old = $ErrorActionPreference
	try {
		$ErrorActionPreference = 'Continue'
		& $git -C $RepoRoot config --local lfs.fetchexclude ' ' 2>$null
		if ($LASTEXITCODE -ne 0) { return $false }
		$value = & $git -C $RepoRoot config --local --get lfs.fetchexclude 2>$null
		$LASTEXITCODE -eq 0 -and -not "$value".Trim()
	} finally { $ErrorActionPreference = $old }
}

function Find-LfsPointers([string]$RepoRoot) {
	<# Tracked files under unreal/ that .gitattributes routes through LFS but whose working copy is still the pointer text.
	   Returns @{ Checked; Pointers; Excluded } (Checked $false when the folder is not a Git checkout or Git is missing). #>
	$result = [pscustomobject]@{ Checked = $false; Pointers = @(); Excluded = $false }
	$git = Get-Command git -ErrorAction SilentlyContinue
	$attributes = Join-Path $RepoRoot '.gitattributes'
	if (-not $git -or -not (Test-Path -LiteralPath (Join-Path $RepoRoot '.git')) -or -not (Test-Path -LiteralPath $attributes)) { return $result }
	$extensions = @(Get-Content -LiteralPath $attributes | ForEach-Object {
		if ($_ -match '^\s*unreal/\*\*/\*\.(\w+)\s.*\bfilter=lfs\b') { '.' + $Matches[1].ToLowerInvariant() } })
	if (-not $extensions.Count) { return $result }
	$old = $ErrorActionPreference
	try {
		$ErrorActionPreference = 'Continue'
		$files = @(& $git.Source -C $RepoRoot -c core.quotepath=false ls-files -- unreal 2>$null)
		$code = $LASTEXITCODE
		$local = & $git.Source -C $RepoRoot config --local --get lfs.fetchexclude 2>$null
		$hasLocal = $LASTEXITCODE -eq 0
	} finally { $ErrorActionPreference = $old }
	if ($code -ne 0) { return $result }
	$result.Checked = $true
	$result.Excluded = if ($hasLocal) { [bool]("$local".Trim()) } else {
		[bool]@(Get-Content -LiteralPath (Join-Path $RepoRoot '.lfsconfig') -ErrorAction SilentlyContinue | Where-Object { $_ -match '^\s*fetchexclude\s*=\s*\S' }).Count }
	$markLength = $script:LfsPointerMark.Length
	$found = New-Object System.Collections.Generic.List[string]
	foreach ($f in $files) {
		if ($extensions -notcontains [System.IO.Path]::GetExtension($f).ToLowerInvariant()) { continue }
		$path = Join-Path $RepoRoot $f
		$info = New-Object System.IO.FileInfo $path
		if (-not $info.Exists -or $info.Length -gt 1024 -or $info.Length -lt $markLength) { continue } # (sparse: not here)
		$head = New-Object byte[] $markLength
		$stream = [System.IO.File]::Open($path, 'Open', 'Read', 'ReadWrite')
		try { [void]$stream.Read($head, 0, $head.Length) } finally { $stream.Dispose() }
		if ([Text.Encoding]::ASCII.GetString($head) -ceq $script:LfsPointerMark) { $found.Add($f) }
	}
	$result.Pointers = @($found)
	$result
}

function Test-LfsCheckout([string]$RepoRoot) {
	<# #2795: $null when the Unreal assets are checked out (or this is no Git checkout), else the message to fail with. #>
	if ($env:LUNDEN_SKIP_LFS_CHECK -eq '1') { return $null }
	$r = Find-LfsPointers $RepoRoot
	if (-not $r.Checked -or -not $r.Pointers.Count) { return $null }
	$shown = ($r.Pointers | Select-Object -First 15 | ForEach-Object { "  $_" }) -join "`n"
	$more = if ($r.Pointers.Count -gt 15) { "`n  … and $($r.Pointers.Count - 15) more" } else { '' }
	$why = if ($r.Excluded) { 'lfs.fetchexclude still excludes unreal/** here (.lfsconfig; the Unreal checkout must opt in locally), so git lfs pull skipped them without an error' } else { 'git lfs pull has not fetched them (or failed)' }
	"$($r.Pointers.Count) Unreal asset(s) in $RepoRoot are still Git LFS pointers, not the assets: $why.`n$shown$more`nFix, in this checkout: $script:LfsFixCommand"
}

function Clear-GeneratedReadOnly([string]$RepoRoot, [switch]$DryRun) {
    <# #3187: the builders delete their generated packages (unreal/Lunden/Content/Lunden/Generated, unversioned) before
       building them again, and EditorAssetLibrary.delete_asset fails on a file with the Windows read-only attribute.
       Clears that attribute on every untracked file there and returns their paths (relative to the repository). A
       versioned file keeps it (Git LFS sets it on lockable packages without their lock). Throws naming the file when
       the attribute cannot be cleared. #>
    $dir = Join-Path $RepoRoot 'unreal\Lunden\Content\Lunden\Generated'
    if (-not (Test-Path -LiteralPath $dir)) { return @() }
    $readOnly = @([IO.Directory]::EnumerateFiles($dir, '*', [IO.SearchOption]::AllDirectories) |
        Where-Object { ([IO.File]::GetAttributes($_) -band [IO.FileAttributes]::ReadOnly) })
    if (-not $readOnly.Count) { return @() }
    $base = [IO.Path]::GetFullPath($RepoRoot).TrimEnd('\') + '\'
    $relative = @($readOnly | ForEach-Object { $_.Substring($base.Length).Replace('\', '/') })
    $tracked = @(& git -C $RepoRoot -c core.quotepath=false ls-files -- 'unreal/Lunden/Content/Lunden/Generated')
    $cleared = New-Object Collections.Generic.List[string]
    for ($i = 0; $i -lt $readOnly.Count; $i++) {
        if ($tracked -contains $relative[$i]) { continue }
        if (-not $DryRun) {
            try { (New-Object IO.FileInfo $readOnly[$i]).IsReadOnly = $false }
            catch { throw "$($relative[$i]) is read-only and the attribute could not be cleared ($($_.Exception.Message)): clear it (attrib -R) or delete the file, then run again" }
        }
        $cleared.Add($relative[$i])
    }
    @($cleared)
}

function Invoke-WithWritableUnrealPackages([string]$RepoRoot, [scriptblock]$Build) {
    # Git LFS sets the local read-only bit on lockable packages. Restore that bit after
    # import, even if a builder fails; remote LFS locks are unaffected.
    $path = [IO.Path]::GetFullPath($RepoRoot).TrimEnd('\').ToUpperInvariant()
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $key = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($path))).Replace('-', '') }
    finally { $sha.Dispose() }
    $mutex = New-Object Threading.Mutex($false, "Local\Lunden-Unreal-Packages-$key")
    $acquired = $false
    try {
        try { $acquired = $mutex.WaitOne(0) }
        catch [Threading.AbandonedMutexException] { $acquired = $true }
        if (-not $acquired) { throw "Another Unreal import is using $RepoRoot." }

        $packages = @(& git -C $RepoRoot -c core.quotepath=false ls-files -- `
            ':(glob)unreal/Lunden/Content/**/*.uasset' ':(glob)unreal/Lunden/Content/**/*.umap')
        if ($LASTEXITCODE -ne 0) { throw "Could not list versioned Unreal packages in $RepoRoot." }
        $restore = New-Object Collections.Generic.List[string]
        try {
            foreach ($package in $packages) {
                $file = New-Object IO.FileInfo (Join-Path $RepoRoot $package)
                if (-not $file.Exists -or -not $file.IsReadOnly -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
                $restore.Add($file.FullName)
                $file.IsReadOnly = $false
            }
            & $Build
        } finally {
            $failed = New-Object Collections.Generic.List[string]
            foreach ($filePath in $restore) {
                try {
                    $file = New-Object IO.FileInfo $filePath
                    if ($file.Exists -and -not ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) { $file.IsReadOnly = $true }
                } catch { $failed.Add("$filePath ($($_.Exception.Message))") }
            }
            if ($failed.Count) { throw "Could not restore the read-only attribute: $($failed -join '; ')" }
        }
    } finally {
        if ($acquired) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
    }
}
