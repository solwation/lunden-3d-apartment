"""#2643: compare the coffee's sounds in Unreal with the web's own synthesis, silently (numpy + Pillow).

    python3 tools/unreal-engine/tests/coffee-audio-compare.py <Unreal Saved/CoffeeAudio2643> <web render dir> <out dir>

First the transcription: the SHA-256 of src/audio.js's sfx.click, pour, scoop and brew bodies must equal
coffee_audio.TRANSCRIBED (a changed web sound fails here until it is transcribed again).

One-shots (click, pour, scoop, scoop_fill), three takes each as tests/lift-audio-compare.py: web (rendered offline in
Chromium by tests/coffee-audio-browser.cjs, dry, master gain divided out), baked (coffee_audio.bake) and mixer (the wave
played 2D in PIE and recorded from the main submix by test_coffee_audio.py). Same limits as the lift for the click and
the pour. The scoop's ten grains fall at random times with random gains, so one web draw against one baked draw says
little: the baked scoop's level, centroid and length must lie within the spread of 16 web draws (widened by RANDOM_MARGIN), and
its 20 ms envelope must correlate with the draws' mean power envelope at least as well as the least typical web draw
does with the mean of the other draws (leave-one-out; one draw's grains never follow a mean closely).

The brew: the whole sfx.brew(pos, 18) against the baked wave (level, length, centroid, 100 ms envelope). Then the brew
period with a power pause as Unreal ran it (result.json takes.brew_pause): the web's brew, stop() at the cut and a new
sfx.brew(pos, 18 - t) at the resume, against a model of what BP_LundenCoffee plays (the baked wave from its start, a
0.3 s linear fade-out at the cut, the wave from the elapsed time with a 1.5 s linear fade-in at the resume) and against
the submix recording (brew_pause.wav): its 100 ms envelope's correlation after the best shift (0-0.6 s, the recording start and
the mixer's latency), the level while the mains are off against the brewing level before it and the world's floor before the switch, and the level after the
resume. brew_restart.wav (the restored pot to its end and 2 s on) is drawn and its fall at the end measured.
Writes coffee-audio.json and coffee-audio.png (rows: envelopes, web dark, Unreal light).
"""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "python"))
import coffee_audio  # noqa: E402

spec = importlib.util.spec_from_file_location("lift_compare", HERE / "lift-audio-compare.py")
lift = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lift)
RATE = lift.RATE
ONE_SHOTS = {"click": "Click", "pour": "Pour", "scoop": "Scoop", "scoop_fill": "ScoopFill"}
BREW_LEVEL_DB, BREW_ENVELOPE = 1.5, 0.9
RANDOM = {"scoop", "scoop_fill"}
RANDOM_MARGIN_DB, RANDOM_MARGIN = 1.0, 0.10
BREW_ENVELOPE_MS = 100  # the bubbles are random too: the brew's shape (rise, hold, fall, pause) at 100 ms
MIXER_ENVELOPE, OFF_DB, OFF_FLOOR_DB = 0.8, -15.0, 3.0  # the mixer's pause take: envelope r after the shift; the
# mains-off level under brewing, and over the world's own sounds before the switch (weather, the room: ~-66 dBFS)


def transcription():
    text = (REPO / "src/audio.js").read_text(encoding="utf-8")
    out = {}
    for name, want in coffee_audio.TRANSCRIBED.items():
        m = re.search(r"\n {2,4}" + name + r"\(([^)]*)\) \{\n([\s\S]*?)\n  \},\n", text)
        got = hashlib.sha256(m.group(2).encode()).hexdigest() if m else None
        out[name] = {"sha256": got, "ok": got == want}
    return out


def db(x):
    return round(10 * math.log10(float(np.mean(np.asarray(x) ** 2)) + 1e-14), 2)


def model_pause(brew, pause, length):
    """What BP_LundenCoffee plays over the take: from the start, faded out at the cut, resumed at the offset."""
    t = np.arange(length) / RATE
    out = np.zeros(length)
    first = t < pause["cut"] + coffee_audio.STOP_FADE
    idx = np.minimum((t[first] * RATE).astype(int), len(brew) - 1)
    out[first] = brew[idx] * np.clip(1 - (t[first] - pause["cut"]) / coffee_audio.STOP_FADE, 0, 1)
    later = t >= pause["resume"]
    since = t[later] - pause["resume"]
    idx = ((pause["offset"] + since) * RATE).astype(int)
    ok = idx < len(brew)
    gain = np.minimum(1, since / coffee_audio.BREW_RAMP)
    seg = np.zeros(len(since))
    seg[ok] = brew[idx[ok]] * gain[ok]
    out[later] = seg
    return out


def window(x, a, b):
    return x[int(a * RATE):int(b * RATE)]


def sheet(path, rows):
    from PIL import Image, ImageDraw
    w, h, pad = 900, 110, 6
    img = Image.new("RGB", (w, h * len(rows)), "white")
    d = ImageDraw.Draw(img)
    for r, (name, a, b, step) in enumerate(rows):
        top = r * h
        hi = max(a.max(), b.max())
        for env, colour in ((b, (240, 150, 60)), (a, (30, 60, 120))):
            pts = [(pad + i * (w - 2 * pad) / max(len(a), len(b)), top + pad + (h - 2 * pad - 14) * (hi - max(v, hi - 60)) / 60)
                   for i, v in enumerate(env)]
            d.line(pts, fill=colour, width=2)
        d.text((pad, top + h - 14), f"{name}: {max(len(a), len(b)) * step:.2f} s, 60 dB (web dark, Unreal light)", fill="black")
    img.save(path)


def main():
    unreal_dir, web_dir, out = (Path(a) for a in sys.argv[1:4])
    out.mkdir(parents=True, exist_ok=True)
    report, problems, rows = {"transcription": transcription(), "oneShots": {}}, [], []
    for name, entry in report["transcription"].items():
        if not entry["ok"]:
            problems.append(f"src/audio.js sfx.{name} changed: transcribe it again in coffee_audio.py")
    for name, effect in ONE_SHOTS.items():
        web = np.fromfile(web_dir / f"web_{name}.f32", "<f4").astype(float)
        baked = np.array(coffee_audio.bake(effect))
        length = min(len(web), len(baked))
        mw, ew = lift.metrics(web, length)
        mb, eb = lift.metrics(baked, length)
        entry = {"web": mw, "baked": mb, "envelopeCorrelation": lift.correlation(ew, eb)}
        if name in RANDOM:
            draws = [np.fromfile(f, "<f4").astype(float)[:length]
                     for f in sorted(web_dir.glob(f"web_{name}_draw*.f32"))]
            stats = [lift.metrics(x, length)[0] for x in draws]
            spread = {k: [min(st[k] for st in stats), max(st[k] for st in stats)] for k in ("rmsDb", "centroidHz", "lengthS")}
            powers = [10 ** (lift.envelope(x, 20) / 10) for x in draws]
            mean = 10 * np.log10(np.mean(powers, axis=0))
            loo = [lift.correlation(10 * np.log10(np.mean(powers[:k] + powers[k + 1:], axis=0)), lift.envelope(x, 20))
                   for k, x in enumerate(draws)]
            entry["webDraws"] = {"count": len(draws), **spread, "leaveOneOutCorrelation": [min(loo), max(loo)],
                                 "meanEnvelopeCorrelation": lift.correlation(mean, lift.envelope(baked[:length], 20))}
        em = None
        mixer_file = unreal_dir / f"oneshot_{name}.wav"
        if mixer_file.is_file():
            mix, rate = lift.read_wav(mixer_file)
            start, entry["mixerWaveformMatch"] = lift.align(mix, baked)
            mm, em = lift.metrics(mix[start:], length)
            entry["mixer"] = mm
            entry["mixerPeakOffsetDb"] = round(mm["peakDb"] - mb["peakDb"], 2)
            entry["mixerEnvelopeCorrelation"] = lift.correlation(eb, em, 20)
            entry["mixerTailS"] = round(mm["lengthS"] - mb["lengthS"], 3)
        else:
            problems.append(f"{name}: no mixer recording")
        bad = []
        if name in RANDOM:
            d = entry["webDraws"]
            if not d["rmsDb"][0] - RANDOM_MARGIN_DB <= mb["rmsDb"] <= d["rmsDb"][1] + RANDOM_MARGIN_DB:
                bad.append("level")
            if not d["centroidHz"][0] * (1 - RANDOM_MARGIN) <= mb["centroidHz"] <= d["centroidHz"][1] * (1 + RANDOM_MARGIN):
                bad.append("centroid")
            if d["meanEnvelopeCorrelation"] < d["leaveOneOutCorrelation"][0]:
                bad.append("envelope")
        else:
            if abs(mw["rmsDb"] - mb["rmsDb"]) > lift.LEVEL_DB:
                bad.append("level")
            if abs(mw["centroidHz"] - mb["centroidHz"]) > lift.CENTROID * mw["centroidHz"]:
                bad.append("centroid")
            if entry["envelopeCorrelation"] < lift.ENVELOPE:
                bad.append("envelope")
        if name in RANDOM:  # the last grain sets the length: within the draws' spread
            if not entry["webDraws"]["lengthS"][0] * (1 - lift.LENGTH) <= mb["lengthS"] <= \
                    entry["webDraws"]["lengthS"][1] * (1 + lift.LENGTH) + 0.006:
                bad.append("length")
        elif abs(mw["lengthS"] - mb["lengthS"]) > lift.LENGTH * mw["lengthS"] + 0.006:
            bad.append("length")
        if "mixer" in entry and (entry["mixerWaveformMatch"] < lift.MIXER_MATCH or
                                 abs(entry["mixerPeakOffsetDb"]) > lift.MIXER_PEAK_DB):
            bad.append("mixer")
        entry["ok"] = not bad
        if bad:
            problems.append(f"{name}: {', '.join(bad)} {entry}")
        report["oneShots"][name] = entry
        rows.append((name, ew, em if em is not None else eb, 0.005))

    # the whole brew
    render = json.loads((web_dir / "web-render.json").read_text(encoding="utf-8"))
    seconds = render["brewSeconds"]
    web = np.fromfile(web_dir / "web_brew.f32", "<f4").astype(float)
    brew = np.array(coffee_audio.bake("Brew", seconds))
    length = min(len(web), len(brew))
    mw, ew = lift.metrics(web, length)
    mb, eb = lift.metrics(brew, length)
    ew50, eb50 = lift.envelope(web[:length], BREW_ENVELOPE_MS), lift.envelope(brew[:length], BREW_ENVELOPE_MS)
    whole = {"web": mw, "baked": mb, "envelopeCorrelation": lift.correlation(ew50, eb50)}
    if abs(mw["rmsDb"] - mb["rmsDb"]) > BREW_LEVEL_DB or whole["envelopeCorrelation"] < BREW_ENVELOPE or \
            abs(mw["centroidHz"] - mb["centroidHz"]) > lift.CENTROID * mw["centroidHz"]:
        problems.append(f"brew: {whole}")
    report["brew"] = whole
    rows.append((f"brew {seconds:g} s", ew50, eb50, BREW_ENVELOPE_MS / 1000))

    # the power pause
    result = json.loads((unreal_dir / "result.json").read_text(encoding="utf-8"))
    pause = render["pause"]
    web = np.fromfile(web_dir / "web_brew_pause.f32", "<f4").astype(float)
    model = model_pause(brew, pause, len(web))
    ew, em = lift.envelope(web, BREW_ENVELOPE_MS), lift.envelope(model, BREW_ENVELOPE_MS)
    segments = {"brewing": (2.0, pause["cut"]), "off": (pause["cut"] + 0.4, pause["resume"]),
                "resumed": (pause["resume"] + coffee_audio.BREW_RAMP, pause["end"])}
    p = {"timeline": pause, "envelopeCorrelation": lift.correlation(ew, em),
         "webDb": {k: db(window(web, *v)) for k, v in segments.items()},
         "modelDb": {k: db(window(model, *v)) for k, v in segments.items()}}
    if p["envelopeCorrelation"] < BREW_ENVELOPE or any(
            abs(p["webDb"][k] - p["modelDb"][k]) > BREW_LEVEL_DB for k in ("brewing", "resumed")):
        problems.append(f"pause model: {p}")
    rows.append(("brew + power pause (model)", ew, em, BREW_ENVELOPE_MS / 1000))
    take = result["takes"]["brew_pause"]
    recording = unreal_dir / "brew_pause.wav"
    if recording.is_file():
        mix, _ = lift.read_wav(recording)
        start = int((take["start"] - take["recordStart"]) * RATE)
        best = None
        for shift in range(-10, 31):
            begin = max(0, start + shift * RATE // 50)
            em_mix = lift.envelope(mix[begin:begin + len(web)], BREW_ENVELOPE_MS)
            r = lift.correlation(em, em_mix, 30)
            if best is None or r > best[0]:
                best = (r, shift / 50, begin, em_mix)
        mix = mix[best[2]:best[2] + len(web)]
        p["mixerShiftS"] = best[1]
        p["mixerEnvelopeCorrelation"] = best[0]
        p["mixerDb"] = {k: db(window(mix, *v)) for k, v in segments.items()}
        floor_end = take["start"] - take["recordStart"] - 0.05  # the world's own sounds before the switch
        p["mixerFloorDb"] = db(window(lift.read_wav(recording)[0], 0, floor_end))
        p["mixerOffOverFloorDb"] = round(p["mixerDb"]["off"] - p["mixerFloorDb"], 2)
        p["mixerOffUnderBrewingDb"] = round(p["mixerDb"]["off"] - p["mixerDb"]["brewing"], 2)
        p["mixerResumedVsBrewingDb"] = round(p["mixerDb"]["resumed"] - p["mixerDb"]["brewing"], 2)
        if best[0] < MIXER_ENVELOPE or p["mixerOffOverFloorDb"] > OFF_FLOOR_DB or p["mixerOffUnderBrewingDb"] > OFF_DB or \
                abs(p["mixerResumedVsBrewingDb"]) > 2.0:
            problems.append(f"pause mixer: {p}")
        rows.append(("brew + power pause (mixer)", ew, best[3], BREW_ENVELOPE_MS / 1000))
    else:
        problems.append("no brew_pause.wav")
    report["pause"] = p

    restart = unreal_dir / "brew_restart.wav"
    if restart.is_file():
        mix, _ = lift.read_wav(restart)
        r = result["takes"]["brew_restart"]
        done = r["done"] - r["recordStart"]
        env = lift.envelope(mix, 50)
        report["restart"] = {"offsetResume": r["offsetResume"], "doneS": round(done, 3),
                             "beforeEndDb": db(window(mix, max(0, done - 3.5), done - 2.0)),
                             "lastHalfSecondDb": db(window(mix, done - 0.5, done)),
                             "afterDoneDb": db(window(mix, done + 0.35, done + 0.6)),
                             "settledDb": db(window(mix, done + 1.4, done + 1.9))}
        rows.append(("restored pot to its end (mixer)", env, env, 0.05))
    report["problems"] = problems
    (out / "coffee-audio.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    sheet(out / "coffee-audio.png", rows)
    for name, e in report["oneShots"].items():
        print(f"{name:11s} web {e['web']['rmsDb']:7.2f} dB {e['web']['lengthS']:.3f} s {e['web']['centroidHz']:7.1f} Hz | "
              f"baked {e['baked']['rmsDb']:7.2f} dB {e['baked']['lengthS']:.3f} s {e['baked']['centroidHz']:7.1f} Hz | "
              f"r {e['envelopeCorrelation']:.3f} | mixer match {e.get('mixerWaveformMatch')} peak {e.get('mixerPeakOffsetDb')} dB")
    print("brew", whole)
    print("pause", {k: v for k, v in p.items() if k != "timeline"})
    print("restart", report.get("restart"))
    print("PROBLEMS" if problems else "OK", problems)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
