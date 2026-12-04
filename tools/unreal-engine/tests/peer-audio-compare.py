"""Measure the silent Windows WAV captures and the matched browser renders from #2335."""

import array
import json
import math
from pathlib import Path
import statistics
import sys
import wave

WINDOW_SECONDS = 0.75
# Windows PCM export order uses front, centre/LFE, back, then side.
LEFT = {2: (0,), 8: (0, 4, 6)}
RIGHT = {2: (1,), 8: (1, 5, 7)}


def measure(path):
    with wave.open(str(path), "rb") as wav:
        frames, rate, channels = wav.getnframes(), wav.getframerate(), wav.getnchannels()
        if wav.getsampwidth() != 2 or channels not in LEFT:
            raise ValueError(f"{path}: expected a stereo or 7.1 PCM16 capture")
        samples = array.array("h", wav.readframes(frames))
    if sys.byteorder != "little":
        samples.byteswap()
    peak = max(abs(min(samples)), max(samples))
    if not peak:
        raise ValueError(f"{path}: no signal reached the recording submix")
    first = next(i // channels for i, x in enumerate(samples) if abs(x) >= peak * 0.01)
    samples = samples[first * channels:(first + int(WINDOW_SECONDS * rate)) * channels]
    levels = [sum(x * x for x in samples[i::channels]) for i in range(channels)]
    total = sum(levels)
    left = sum(levels[i] for i in LEFT[channels])
    right = sum(levels[i] for i in RIGHT[channels])
    tail = sum(x * x for x in samples[int(0.30 * rate) * channels:int(0.65 * rate) * channels])
    return {"rms": math.sqrt(total / (2 * rate * WINDOW_SECONDS)) / 32768,
            "rightFraction": right / (left + right), "tailFraction": tail / total}


def db(ratio):
    return 20 * math.log10(ratio)


def report(cases):
    return {
        "farVsNearDb": db(cases["far_left"]["rms"] / cases["near_left"]["rms"]),
        "closedVsOpenDb": db(cases["door_closed"]["rms"] / cases["door_open"]["rms"]),
        "leftCaseLeftPercent": (1 - cases["near_left"]["rightFraction"]) * 100,
        "rightCaseRightPercent": cases["near_right"]["rightFraction"] * 100,
        "frontLeftCaseLeftPercent": (1 - cases["near_front_left"]["rightFraction"]) * 100,
        "wetTailPercent": cases["door_open"]["tailFraction"] * 100,
        "dryTailPercent": cases["door_open_dry"]["tailFraction"] * 100,
    }


def main(native_dir, web_path, output):
    params = json.loads((native_dir / "render-params.json").read_text())
    web = json.loads(web_path.read_text())
    assert params.keys() == web.keys()
    assert len({params[k]["profile"] for k in ("near_left", "near_right", "near_front_left", "far_left")}) == 1
    assert len({params[k]["profile"] for k in ("door_open", "door_closed", "door_open_dry")}) == 1
    assert len({params[k]["distanceCm"] for k in ("door_open", "door_closed", "door_open_dry")}) == 1
    native = {}
    for case in params:
        takes = [measure(native_dir / f"{case}_{n}.wav") for n in (1, 2, 3)]
        native[case] = {key: statistics.median(t[key] for t in takes) for key in takes[0]}
        web[case]["rightFraction"] = 1 / (1 + 10 ** (-web[case]["stereoBalanceDb"] / 10))
    result = {"observations": {"web": report(web), "windows": report(native)},
              "positions": params, "renders": {"web": web, "windows": native}}
    output.write_text(json.dumps(result, indent=2) + "\n")
    for renderer, v in result["observations"].items():
        assert v["farVsNearDb"] < -8, (renderer, v)
        assert v["closedVsOpenDb"] < -3, (renderer, v)
        assert v["leftCaseLeftPercent"] > 70 and v["rightCaseRightPercent"] > 70, (renderer, v)
        assert v["frontLeftCaseLeftPercent"] > 70, (renderer, v)
        assert v["wetTailPercent"] > v["dryTailPercent"] * 1.4, (renderer, v)
    print(json.dumps(result["observations"], indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: peer-audio-compare.py <native WAV dir> <browser JSON> <output JSON>")
    main(*(Path(x) for x in sys.argv[1:]))
