"""#2790: 10 ms energy bins across all output channels, relative to each recording's loudest bin. Python 3, no dependencies.

Run with the directory containing test_lift_room.py's *.wav and lift-room-browser.cjs's *.f32.
"""
from array import array
import json
from math import log10
from pathlib import Path
import sys
import wave


def read(folder, source, name):
    if source == "web":
        data = array("f", (folder / f"web_{name}.f32").read_bytes())
        return 48000, [data[:len(data)//2], data[len(data)//2:]]
    with wave.open(str(folder / f"{name}.wav"), "rb") as wav:
        assert wav.getnchannels() >= 2 and wav.getsampwidth() == 2
        data = array("h", wav.readframes(wav.getnframes()))
        assert max(map(abs, data)) < 32767, f"{name} clips"
        return wav.getframerate(), [data[i::wav.getnchannels()] for i in range(wav.getnchannels())]


def db(relative_power):
    return round(10 * log10(max(1e-12, relative_power)), 1)


def measure(folder, source, mode, name, duration):
    rate, channels = read(folder, source, mode + "_" + name)
    width = rate // 100
    energies = [sum(v*v for v in sample) for sample in zip(*channels)]
    # Locate the direct onset down to one millisecond. Ignore the buffer delay in PIE.
    step = rate // 1000
    ms = [sum(energies[i:i+step]) for i in range(0, len(energies), step)]
    peak = max(ms)
    assert peak > 0, (source, mode, name)
    onset = next(i for i, v in enumerate(ms) if v >= peak * .001)
    offset = step * onset
    bins = [sum(energies[i:i+width]) for i in range(offset, len(energies) - width, width)]
    reference = max(bins)
    levels = [db(v / reference) for v in bins]
    n = duration // 10
    # The silent Unreal submix may stop producing buffers with the final dry voice.
    # Require the full tail on every room take. Report missing dry windows explicitly.
    short_dry = source == "unreal" and mode == "dry"
    assert len(bins) >= (n - 5 if short_dry else n + 55), (source, mode, name, len(bins))
    full = len(bins) >= n + 55
    scale = 1 if source == "web" else 32768
    return {
        "measuredMs": 10 * len(bins),
        "peak10msDbFS": db(reference / (len(channels) * width * scale**2)),
        "lastAboveMinus40Ms": 10 * (1 + max(i for i, v in enumerate(levels) if v >= -40)),
        "earlyAfterEndDb": max(levels[n:n+10]) if len(bins) >= n + 10 else None,
        "lateAfterEndDb": max(levels[n+10:n+55]) if full else None,
        "lateEnergyPct": round(100 * sum(bins[n+10:n+55]) / sum(bins), 5) if full else None,
        "floorDb": max(levels[-10:]) if full else None,
    }


def compare(folder):
    assert json.loads((folder / "render.json").read_text())["zone"] == "concrete"
    result = {}
    for name, duration in (("ClickSound", 40), ("DoorSound", 1460), ("ChimeUp", 920), ("drive", 1500)):
        result[name] = {}
        for source in ("web", "unreal"):
            modes = ("room", "dry")
            if source == "unreal" and name == "drive":
                modes += ("baseline",)
            rows = {mode: measure(folder, source, mode, name, duration) for mode in modes}
            result[name][source] = rows
    motor = result["drive"]["unreal"]
    # Allow for mixer buffer alignment and quantisation. Keep the motor audible during the ride.
    assert abs(motor["room"]["peak10msDbFS"] - motor["baseline"]["peak10msDbFS"]) <= 3, motor
    assert motor["room"]["lateAfterEndDb"] <= motor["baseline"]["lateAfterEndDb"] - 10, motor
    return result


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1])), indent=2))
