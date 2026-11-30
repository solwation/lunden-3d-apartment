"""Private read-only sampling and Root-reviewed canonical-3 pressure policy. No service/settings writes."""
from pathlib import Path
import datetime
import os
import time


def sample():
    mem = {k: int(v.split()[0]) for k, v in
           (line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())}
    vm = dict(line.split() for line in Path('/proc/vmstat').read_text().splitlines())
    psi = {}
    for line in Path('/proc/pressure/memory').read_text().splitlines():
        kind, *fields = line.split()
        values = dict(item.split('=', 1) for item in fields)
        psi[kind] = {key: int(value) if key == 'total' else float(value) for key, value in values.items()}
    return {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'monotonic': time.monotonic(),
            'memAvailableGiB': mem['MemAvailable'] / 2**20,
            'swapUsedKiB': mem['SwapTotal'] - mem['SwapFree'],
            'pswpin': int(vm['pswpin']), 'pswpout': int(vm['pswpout']),
            'pageSizeBytes': os.sysconf('SC_PAGE_SIZE'), 'psi': psi}


def baseline_gate(first, second):
    elapsed = second['monotonic'] - first['monotonic']
    if elapsed < 10:
        raise RuntimeError('Baseline sampling interval below 10 seconds')
    for item in (first, second):
        if item['memAvailableGiB'] < 18 or item['swapUsedKiB'] > 1024:
            raise RuntimeError('Prelaunch requires 18 GiB RAM and historical swap at most 1 MiB')
        if set(item['psi']) != {'some', 'full'}:
            raise RuntimeError('Missing actual memory PSI scope')
        if any(item['psi'][kind][average] != 0 for kind in ('some', 'full')
               for average in ('avg10', 'avg60', 'avg300')):
            raise RuntimeError('Prelaunch memory PSI averages are nonzero')
    if first['swapUsedKiB'] != second['swapUsedKiB'] or first['pswpout'] != second['pswpout']:
        raise RuntimeError('Swap usage/out counters changed during the prelaunch baseline')
    if any(first['psi'][kind]['total'] != second['psi'][kind]['total'] for kind in ('some', 'full')):
        raise RuntimeError('Memory stall totals increased during prelaunch sampling')
    return {'first': first, 'second': second, 'seconds': elapsed, 'baseline': second, 'passed': True}


class Health:
    def __init__(self):
        self.previous = None
        self.high_swapout_intervals = 0

    def observe(self, current, baseline):
        record = {'sample': current, 'baseline': baseline, 'swapGrowthKiB': None,
                  'swapoutMiBPerSecond': None, 'swapinMiBPerSecond': None,
                  'consecutiveHighSwapoutIntervals': self.high_swapout_intervals, 'cancelReason': None}
        if current['memAvailableGiB'] < 6:
            record['cancelReason'] = 'observed available WSL RAM below 6 GiB'
        if baseline is not None:
            growth = current['swapUsedKiB'] - baseline['swapUsedKiB']
            record['swapGrowthKiB'] = growth
            if growth >= 64 * 1024:
                record['cancelReason'] = record['cancelReason'] or 'observed swap usage growth at least 64 MiB above prelaunch baseline'
            if self.previous is not None:
                dt = current['monotonic'] - self.previous['monotonic']
                if dt <= 0 or current['pageSizeBytes'] != self.previous['pageSizeBytes']:
                    raise RuntimeError('Invalid health sampling interval/page size')
                if current['pswpout'] < self.previous['pswpout'] or current['pswpin'] < self.previous['pswpin']:
                    raise RuntimeError('Swap activity counters decreased during this run')
                for counter, field in (('pswpout', 'swapoutMiBPerSecond'), ('pswpin', 'swapinMiBPerSecond')):
                    record[field] = ((current[counter] - self.previous[counter]) * current['pageSizeBytes']) / dt / 2**20
                self.high_swapout_intervals = self.high_swapout_intervals + 1 if record['swapoutMiBPerSecond'] >= 16 else 0
                if self.high_swapout_intervals >= 2:
                    record['cancelReason'] = record['cancelReason'] or 'observed swap-out at least 16 MiB/s in two consecutive health intervals'
            self.previous = current
        record['consecutiveHighSwapoutIntervals'] = self.high_swapout_intervals
        return record
