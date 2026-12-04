#!/usr/bin/env python3
"""Measure the computer's load and print how many agents may be active now.

The conductor runs this before every new dispatch and starts another agent only while
fewer than `slots` are active; it never stops a running agent because the number fell.
It measures the whole computer, not only the orchestra's own work, and prints one line:

  slots=3 limit=cpu ceiling=4 win_cpu=62% win_free_mem=41% load_per_core=0.35 avail=9.8GB

`limit` names what decided: `ceiling`, `cpu`, `memory` or `fallback`; `?` marks a
source that could not be read. Sources, each skipped when unavailable:

  Windows (natively, or from WSL through powershell.exe): total CPU share averaged over
      a few samples and free physical memory, through the CIM classes
      Win32_PerfFormattedData_PerfOS_Processor and Win32_OperatingSystem, whose names
      are not localized (Get-Counter paths are)
  Linux, WSL, macOS: 1-minute load average per core, counted as a CPU share
      (1.0 per core = 100 %)
  Linux, WSL: MemAvailable from /proc/meminfo
  macOS: kern.memorystatus_level, the share of memory the kernel considers available

The busiest CPU figure and the scarcest memory figure decide. Default thresholds, with
"full" meaning the ceiling and never fewer than 1 slot:

  CPU under 50 / 70 / 85 %          -> full / -1 / -2 slots, otherwise 1
  free memory at least 30 / 20 / 12 % and 6 / 4 / 2.5 GB (where measured)
                                    -> full / -1 / -2 slots, otherwise 1

The memory steps leave room for about one build plus test run per worker. If no
source can be read the result is --fallback, by default the smaller of 2 and the
ceiling and never above the ceiling: with the ceiling set to the host's old fixed
limit, a failed measurement never allows more than before. The exit code is 0
whenever a line is printed.

  python3 scripts/capacity.py --ceiling 4
  python3 scripts/capacity.py --ceiling 3 --cpu 40,60,80 --mem-gb 8,6,4 --fallback 1
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys

DEFAULT_CEILING = 4
CPU_STEPS = (50.0, 70.0, 85.0)  # CPU % must stay under the limit of a step
MEM_PERCENT_STEPS = (30.0, 20.0, 12.0)  # free memory % must reach the limit of a step
MEM_GB_STEPS = (6.0, 4.0, 2.5)  # available GB must reach the limit of a step

# Three CPU samples 0.7 s apart; the first query of a formatted counter can read 0.
WINDOWS_SCRIPT = (
    "$c = 1..3 | ForEach-Object { (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor "
    "-Filter \"Name='_Total'\").PercentProcessorTime; Start-Sleep -Milliseconds 700 }; "
    "$o = Get-CimInstance Win32_OperatingSystem; "
    "'{0} {1}' -f ([math]::Round(($c | Measure-Object -Average).Average)), "
    "([math]::Round(100 * $o.FreePhysicalMemory / $o.TotalVisibleMemorySize))"
)


def step_slots(value, steps, ceiling, under):
    """Slots allowed by one measured value: the ceiling at the first step, one fewer
    for each later step, 1 when no step holds. None (not measured) limits nothing."""
    if value is None:
        return ceiling
    for drop, limit in enumerate(steps):
        if (value < limit) if under else (value >= limit):
            return max(1, ceiling - drop)
    return 1


def decide(values, ceiling, fallback, cpu_steps=CPU_STEPS,
           mem_percent_steps=MEM_PERCENT_STEPS, mem_gb_steps=MEM_GB_STEPS):
    """(slots, limit) for the measured values; a missing value is skipped."""
    ceiling = max(1, ceiling)
    if all(value is None for value in values.values()):
        return max(1, min(fallback, ceiling)), "fallback"
    cpus = [values.get("win_cpu")]
    if values.get("load_per_core") is not None:
        cpus.append(values["load_per_core"] * 100)
    cpus = [cpu for cpu in cpus if cpu is not None]
    by_cpu = step_slots(max(cpus) if cpus else None, cpu_steps, ceiling, under=True)
    free = [values.get(name) for name in ("win_free_mem", "free_mem")]
    free = [percent for percent in free if percent is not None]
    by_mem = min(step_slots(min(free) if free else None, mem_percent_steps, ceiling,
                            under=False),
                 step_slots(values.get("avail"), mem_gb_steps, ceiling, under=False))
    slots = max(1, min(ceiling, by_cpu, by_mem))
    if slots == ceiling:
        return slots, "ceiling"
    return slots, "cpu" if by_cpu <= by_mem else "memory"


def run(command, timeout=60):
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                          check=False).stdout


def windows(runner=run, which=shutil.which):
    """{win_cpu: total CPU %, win_free_mem: free physical memory %}, None if unread."""
    shell = which("powershell.exe")
    if shell:
        try:
            out = runner([shell, "-NoProfile", "-NonInteractive", "-Command",
                          WINDOWS_SCRIPT]).split()
            return {"win_cpu": float(out[0]), "win_free_mem": float(out[1])}
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            pass
    return {"win_cpu": None, "win_free_mem": None}


def load_per_core(getloadavg=getattr(os, "getloadavg", None), cpu_count=os.cpu_count):
    try:
        return getloadavg()[0] / (cpu_count() or 1)
    except (OSError, TypeError):
        return None


def meminfo_available_gb(path="/proc/meminfo"):
    try:
        with open(path) as meminfo:
            for line in meminfo:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1024 / 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def mac_free_percent(runner=run):
    try:
        return float(runner(["sysctl", "-n", "kern.memorystatus_level"], timeout=10))
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def is_wsl(release=None):
    return "microsoft" in (release or platform.release()).lower()


def measure(system=sys.platform):
    """The values of every source expected on this system; None where unread."""
    values = {}
    if system == "win32" or is_wsl():
        values.update(windows())
    if system != "win32":
        values["load_per_core"] = load_per_core()
    if system.startswith("linux"):
        values["avail"] = meminfo_available_gb()
    if system == "darwin":
        values["free_mem"] = mac_free_percent()
    return values


FORMATS = {"win_cpu": "%.0f%%", "win_free_mem": "%.0f%%", "load_per_core": "%.2f",
           "avail": "%.1fGB", "free_mem": "%.0f%%"}


def line(slots, limit, ceiling, values):
    parts = ["slots=%d" % slots, "limit=%s" % limit, "ceiling=%d" % ceiling]
    for name, value in values.items():
        parts.append("%s=%s" % (name, "?" if value is None else FORMATS[name] % value))
    return " ".join(parts)


def steps(order):
    def parse(text):
        try:
            values = tuple(float(part) for part in text.split(","))
        except ValueError:
            raise argparse.ArgumentTypeError("expected comma-separated numbers")
        if list(values) != sorted(values, reverse=order == "descending"):
            raise argparse.ArgumentTypeError("steps must be %s" % order)
        return values
    return parse


def positive(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def main(argv=None, measurer=measure, out=print):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ceiling", type=positive, default=DEFAULT_CEILING,
                        help="host capacity ceiling (default %d)" % DEFAULT_CEILING)
    parser.add_argument("--fallback", type=positive,
                        help="slots when nothing can be measured (default: the smaller "
                             "of 2 and the ceiling; never above the ceiling)")
    parser.add_argument("--cpu", type=steps("ascending"), default=CPU_STEPS,
                        help="CPU %% limits for full, -1, -2 ... slots (default 50,70,85)")
    parser.add_argument("--mem-percent", type=steps("descending"),
                        default=MEM_PERCENT_STEPS,
                        help="minimum free memory %% per step (default 30,20,12)")
    parser.add_argument("--mem-gb", type=steps("descending"), default=MEM_GB_STEPS,
                        help="minimum available GB per step (default 6,4,2.5)")
    args = parser.parse_args(argv)
    fallback = min(2, args.ceiling) if args.fallback is None else args.fallback
    values = measurer()
    slots, limit = decide(values, args.ceiling, fallback, args.cpu, args.mem_percent,
                          args.mem_gb)
    out(line(slots, limit, args.ceiling, values))
    return 0


if __name__ == "__main__":
    sys.exit(main())
