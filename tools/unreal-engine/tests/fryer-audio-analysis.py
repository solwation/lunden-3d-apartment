"""Measure the live Windows submix WAVs from test_fryer_audio.py."""
from array import array
import json
import math
from pathlib import Path
import statistics
import sys
import wave

BEEP_HZ = 2350
FAN_HZ = 700


def read(path):
    with wave.open(str(path)) as clip:
        if clip.getsampwidth() != 2:
            raise ValueError(f"{path} is not a 16-bit mixer recording")
        samples = array("h", clip.readframes(clip.getnframes()))
        if sys.byteorder != "little":
            samples.byteswap()
        channels = clip.getnchannels()
        return [sum(samples[i:i + channels]) / (channels * 32768) for i in range(0, len(samples), channels)], clip.getframerate()


def windows(samples, rate):
    """10 ms spacing and a 20 ms window, giving exactly 47 periods at 2350 Hz."""
    width, step = round(rate * 0.02), round(rate * 0.01)
    phase = math.tau * BEEP_HZ / rate
    sin = [math.sin(phase * i) for i in range(width)]
    cos = [math.cos(phase * i) for i in range(width)]
    # One low-pass pole for the fan band, with DC removed using a separate 100 Hz pole.
    settle = 1 - math.exp(-math.tau * FAN_HZ / rate)
    dc = 1 - math.exp(-math.tau * 100 / rate)
    low = base = 0.0
    filtered = []
    for sample in samples:
        low += (sample - low) * settle
        base += (low - base) * dc
        filtered.append((low - base) ** 2)
    for i in range(0, len(samples) - width, step):
        span = samples[i:i + width]
        tone = math.hypot(sum(x * y for x, y in zip(span, sin)), sum(x * y for x, y in zip(span, cos))) * 2 / width
        fan = math.sqrt(sum(filtered[i:i + width]) / width)
        yield ((i + width / 2) / rate, tone, fan)


def bursts(rows, threshold):
    found, group = [], []
    for second, tone, _ in rows:
        if tone > threshold:
            if group and second - group[-1][0] > 0.045:
                if len(group) >= 3:
                    found.append(max(group, key=lambda row: row[1]))
                group = []
            group.append((second, tone))
    if len(group) >= 3:
        found.append(max(group, key=lambda row: row[1]))
    return found


def band(rows, lo, hi):
    return statistics.median(fan for sec, _, fan in rows if lo <= sec <= hi)


def measure(folder):
    result = json.loads((folder / "result.json").read_text())
    rows = {kind: list(windows(*read(folder / (kind + ".wav")))) for kind in result["recordings"]}
    natural = rows["natural-finish"]
    completion = result["recordings"]["natural-finish"]["natural finish"]
    # Find the actual 2350 Hz peaks close to the observed completion, then use one common threshold across all takes.
    peak = max(tone for sec, tone, _ in natural if abs(sec - completion) < 1.5)
    quiet = max(tone for kind, take in rows.items() if kind != "natural-finish" for _, tone, _ in take)
    threshold = max(peak * 0.10, quiet * 2, 0.00015)
    found = {kind: bursts(take, threshold) for kind, take in rows.items()}
    beeps = found["natural-finish"]
    spacings = [round(second[0] - first[0], 3) for first, second in zip(beeps, beeps[1:])]

    pause_marks = result["recordings"]["pauses"]
    pauses = rows["pauses"]
    fan_windows = {
        "idle": (0.25, 0.92),
        "started": (pause_marks["E start"] + 1.30, pause_marks["E open basket"] - 0.14),
        "basket paused": (pause_marks["basket open"] + 0.70, pause_marks["basket open"] + 1.30),
        "basket resumed": (pause_marks["basket shut"] + 1.10, pause_marks["power off"] - 0.14),
        "power paused": (pause_marks["power off"] + 1.05, pause_marks["power on"] - 0.16),
        "power resumed": (pause_marks["power on"] + 1.27, pause_marks["end of recording"] - 0.10),
    }
    fan = {label: band(pauses, *span) for label, span in fan_windows.items()}
    counts = {kind: len(take) for kind, take in found.items()}
    report = {
        "toneHz": BEEP_HZ,
        "clipSeconds": {kind: round(take[-1][0], 3) for kind, take in rows.items()},
        "naturalFinishSeconds": completion,
        "peakAmplitude": round(peak, 6),
        "thresholdAmplitude": round(threshold, 6),
        "beepCount": counts,
        "beepPeakSeconds": [round(sec, 3) for sec, _ in beeps],
        "beepSpacingSeconds": spacings,
        "fanBandRms": {label: round(value, 6) for label, value in fan.items()},
    }
    report["passed"] = (
        counts == {"pauses": 0, "natural-finish": 3, "reload-and-cancel": 0}
        and all(abs(spacing - 0.32) <= 0.035 for spacing in spacings)
        and abs(beeps[0][0] - completion) < 0.55
        and min(fan["started"], fan["basket resumed"], fan["power resumed"])
        > 1.25 * max(fan["idle"], fan["basket paused"], fan["power paused"])
    )
    return report


if __name__ == "__main__":
    report = measure(Path(sys.argv[1]))
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["passed"] else 1)
