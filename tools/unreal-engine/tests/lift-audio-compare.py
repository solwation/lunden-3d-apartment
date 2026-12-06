"""#2598: compare the lifts' sounds in Unreal with the web's own synthesis, silently (numpy + Pillow).

    python3 tools/unreal-engine/tests/lift-audio-compare.py <Unreal Saved/LiftAudio2598> <web render dir> <out dir>

Three takes of each one-shot (click, door, chime_up/down, tick_up/down):
  web    - src/audio.js rendered offline in Chromium (tests/lift-audio-browser.cjs: dry, master gain divided out);
  baked  - lift_audio.bake(), the wave Unreal imports;
  mixer  - the wave played 2D in PIE and recorded from Unreal's main submix (test_lift_audio.py), first channel.
For each: the level (RMS over the web sound's length, dBFS), the peak, the length down to -40 dB under the peak, the
spectral centroid and the 5 ms RMS envelope (dB, the correlation with the web's over the part above -40 dB). baked must
match web within LEVEL_DB, LENGTH, CENTROID and ENVELOPE; the mixer take is reported against baked (its level offset is
the project's Effects class and mix, its shape must still correlate).

The hum: the web's liftHum driven by the V Unreal recorded each frame on Hus A's ride up, against a model of what
BP_LundenLift plays (the baked loops resampled at HumHz/78, the whirr at WhirrGain/0.02, the 0.6 s / 0.5 s linear fades)
and against the submix recording of that ride (ride_up.wav, the hum band below 300 Hz). Compared: the fundamental every
0.25 s and the 50 ms envelope. Writes lift-audio.json and lift-audio.png (rows: the sounds' envelopes, web dark, Unreal
light; the last row the hum's fundamental over the ride).
"""
import json
import math
from pathlib import Path
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "python"))
import lift_audio  # noqa: E402

RATE = lift_audio.SAMPLE_RATE
LEVEL_DB, LENGTH, CENTROID, ENVELOPE = 1.5, 0.10, 0.10, 0.95
# the mixer take: the baked samples at its start (normalised cross-correlation over 50 ms) and its peak; the project's room
# reverb adds a tail (reported, not judged: the web's dry render leaves its own room send out)
MIXER_MATCH, MIXER_PEAK_DB = 0.75, 4.0
ONE_SHOTS = {"click": "Click", "door": ("Door", 1.4), "chime_up": "ChimeUp", "chime_down": "ChimeDown",
             "tick_up": "TickUp", "tick_down": "TickDown"}


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        n, ch, width = w.getnframes(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    if width != 2:
        raise SystemExit(f"{path}: {width * 8}-bit")
    return np.frombuffer(raw, "<i2").reshape(-1, ch)[:, 0] / 32768.0, w.getframerate()


def onset(x, threshold=0.001):
    """The first sample above -60 dB under the peak."""
    above = np.nonzero(np.abs(x) > threshold * max(1e-9, np.abs(x).max()))[0]
    return int(above[0]) if len(above) else 0


def align(mix, ref):
    """Where the played wave starts in the recording: the cross-correlation peak near the first -30 dB sample (the
    mixer plays the very samples of the baked wave, its reverb only adds)."""
    rough = max(0, onset(mix, 0.03) - 2400)
    probe = ref[:min(len(ref), 2400)]
    seg = mix[rough:rough + 4800 + len(probe)]
    xc = np.correlate(seg, probe, "valid")
    lag = int(np.argmax(xc))
    window = seg[lag:lag + len(probe)]
    return rough + lag, round(float(xc[lag] / (np.linalg.norm(window) * np.linalg.norm(probe) + 1e-12)), 4)


def envelope(x, ms=5):
    n = int(RATE * ms / 1000)
    frames = len(x) // n
    return 10 * np.log10(np.mean(x[:frames * n].reshape(frames, n) ** 2, axis=1) + 1e-14)


def metrics(x, length):
    x = x[:length]
    peak = np.abs(x).max()
    env = envelope(x)
    loud = np.nonzero(env > env.max() - 40)[0]
    spectrum = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    freqs = np.fft.rfftfreq(len(x), 1 / RATE)
    return {"rmsDb": round(10 * math.log10(np.mean(x ** 2) + 1e-14), 2), "peakDb": round(20 * math.log10(peak + 1e-12), 2),
            "lengthS": round((loud[-1] + 1) * 0.005, 3) if len(loud) else 0, "centroidHz": round(float((spectrum * freqs).sum() / spectrum.sum()), 1),
            "peakHz": round(float(freqs[np.argmax(spectrum)]), 1)}, env


def correlation(a, b, within=40):
    """Of the dB envelopes over the part where the reference `a` is within `within` dB of its peak."""
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    keep = a > a.max() - within
    a, b = np.maximum(a[keep], a.max() - 60), np.maximum(b[keep], b.max() - 60)
    return round(float(np.corrcoef(a, b)[0, 1]), 4)


def fundamental(x, step=0.25):
    """The hum's pitch every `step` s: autocorrelation peak between 40 and 110 Hz of the band below 300 Hz."""
    spec = np.fft.rfft(x)
    spec[np.fft.rfftfreq(len(x), 1 / RATE) > 300] = 0
    low = np.fft.irfft(spec, len(x))
    n, out = int(step * RATE), []
    for start in range(0, len(low) - n, n):
        seg = low[start:start + n] - low[start:start + n].mean()
        if np.sqrt(np.mean(seg ** 2)) < 1e-5:
            out.append(None)
            continue
        f = np.fft.rfft(seg, 2 * n)
        ac = np.fft.irfft(f * np.conj(f))[:n]
        lo, hi = int(RATE / 110), int(RATE / 40)
        lag = lo + int(np.argmax(ac[lo:hi]))
        out.append(round(RATE / lag, 2))
    return out


def unreal_hum(track, length):
    """What BP_LundenLift plays: the loops resampled at HumHz/78 (the whirr at its volume), faded in and out."""
    hum = np.array(lift_audio.bake("Hum"))
    whirr = np.array(lift_audio.bake("Whirr"))
    moving = [f for f in track if f["at"] < 0]
    t0 = moving[0]["t"]
    arrive = next(f["t"] for i, f in enumerate(track) if i and f["at"] >= 0 and track[i - 1]["at"] < 0) - t0
    times = np.array([f["t"] - t0 for f in moving])
    pitch = np.interp(np.arange(length) / RATE, times, [f["humHz"] / lift_audio.HUM_BAKED_HZ for f in moving])
    level = np.interp(np.arange(length) / RATE, times, [f["whirr"] / lift_audio.WHIRR_GAIN for f in moving])
    phase = np.cumsum(pitch)
    t = np.arange(length) / RATE
    fade = np.clip(t / lift_audio.FADE_IN, 0, 1) * np.clip(1 - (t - arrive) / lift_audio.FADE_OUT, 0, 1)
    return (np.interp(phase % len(hum), np.arange(len(hum)), hum) + level * whirr[np.arange(length) % len(whirr)]) * fade, arrive


def main():
    unreal_dir, web_dir, out = (Path(a) for a in sys.argv[1:4])
    out.mkdir(parents=True, exist_ok=True)
    report, problems, rows = {"oneShots": {}}, [], []
    for name, effect in ONE_SHOTS.items():
        web = np.fromfile(web_dir / f"web_{name}.f32", "<f4").astype(float)
        baked = np.array(lift_audio.bake(*effect) if isinstance(effect, tuple) else lift_audio.bake(effect))
        # (the offline context starts the sound at sample 0)
        length = min(len(web), len(baked))
        mw, ew = metrics(web, length)
        mb, eb = metrics(baked, length)
        entry = {"web": mw, "baked": mb, "envelopeCorrelation": correlation(ew, eb)}
        mixer_file = unreal_dir / f"oneshot_{name}.wav"
        em = None
        if mixer_file.is_file():
            mix, rate = read_wav(mixer_file)
            if rate != RATE:
                problems.append(f"{name}: mixer {rate} Hz")
            start, entry["mixerWaveformMatch"] = align(mix, baked)  # (normalised, the first 50 ms)
            mix = mix[start:]
            mm, em = metrics(mix, length)
            entry["mixer"] = mm
            entry["mixerPeakOffsetDb"] = round(mm["peakDb"] - mb["peakDb"], 2)
            entry["mixerEnvelopeCorrelation"] = correlation(eb, em, 20)  # (the top 20 dB: the room's tail fills the rest)
            entry["mixerTailS"] = round(mm["lengthS"] - mb["lengthS"], 3)  # (the project's room reverb)
        else:
            problems.append(f"{name}: no mixer recording")
        bad = []
        if abs(mw["rmsDb"] - mb["rmsDb"]) > LEVEL_DB:
            bad.append("level")
        if abs(mw["lengthS"] - mb["lengthS"]) > LENGTH * mw["lengthS"] + 0.006:
            bad.append("length")
        if abs(mw["centroidHz"] - mb["centroidHz"]) > CENTROID * mw["centroidHz"]:
            bad.append("centroid")
        if entry["envelopeCorrelation"] < ENVELOPE:
            bad.append("envelope")
        if "mixer" in entry and (entry["mixerWaveformMatch"] < MIXER_MATCH or abs(entry["mixerPeakOffsetDb"]) > MIXER_PEAK_DB):
            bad.append("mixer")
        entry["ok"] = not bad
        if bad:
            problems.append(f"{name}: {', '.join(bad)} {entry}")
        report["oneShots"][name] = entry
        rows.append((name, ew, em if em is not None else eb, 0.005))

    result = json.loads((unreal_dir / "result.json").read_text(encoding="utf-8"))
    track = result["houses"]["a"]["up"]["track"]
    web = np.fromfile(web_dir / "web_hum.f32", "<f4").astype(float)
    model, arrive = unreal_hum(track, len(web))
    fw, fm = fundamental(web), fundamental(model)
    driving = int(arrive / 0.25)  # whole windows before the arrival
    pairs = [(a, b) for a, b in list(zip(fw, fm))[:driving] if a and b]
    worst = max(abs(a - b) for a, b in pairs)
    ew, em = envelope(web, 50), envelope(model, 50)
    hum = {"arriveS": round(arrive, 3), "webFundamental": fw, "modelFundamental": fm, "worstFundamentalHz": round(worst, 2),
           "webRmsDb": round(10 * math.log10(np.mean(web ** 2)), 2), "modelRmsDb": round(10 * math.log10(np.mean(model ** 2)), 2),
           "envelopeCorrelation": correlation(ew, em)}
    ride = unreal_dir / "ride_up.wav"
    if ride.is_file():
        mix, _ = read_wav(ride)
        t0 = result["houses"]["a"]["up"]["t0"]
        start = int((next(f["t"] for f in track if f["at"] < 0) - t0) * RATE)  # (the recording starts at the press)
        # the recording starts a little before the press and the mixer follows the game thread with its own latency:
        # the shift (0-0.6 s, 20 ms steps) that fits the web's pitch best is reported and used
        best = None
        for shift in range(0, 31):
            begin = start + shift * RATE // 50
            fr = fundamental(mix[begin:begin + len(web)])
            both = [(a, b) for a, b in list(zip(fw, fr))[:driving] if a and b]
            if both:
                worst_here = max(abs(a - b) for a, b in both)
                if best is None or worst_here < best[0]:
                    best = (worst_here, shift / 50, fr, begin)
        hum["mixerShiftS"] = best[1]
        hum["mixerFundamental"] = best[2]
        hum["mixerWorstFundamentalHz"] = round(best[0], 2)
        mix = mix[best[3]:best[3] + len(web)]
        # the hum band's level while cruising (the middle of the ride), both channels' power against the web's mono voice
        with wave.open(str(ride), "rb") as w:
            both_ch = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()) / 32768.0
        lo_s, hi_s = arrive * 0.4, arrive * 0.7
        def hum_band(x):
            spec = np.fft.rfft(x)
            f = np.fft.rfftfreq(len(x), 1 / RATE)
            spec[(f > 300) | (f < 30)] = 0
            return float(np.mean(np.fft.irfft(spec, len(x)) ** 2))
        cut = lambda x, off: x[off + int(lo_s * RATE):off + int(hi_s * RATE)]
        reference = hum_band(cut(web, 0))
        hum["mixerHumBandDb"] = [round(10 * math.log10(hum_band(cut(both_ch[:, k], best[3])) / reference), 2)
                                 for k in range(both_ch.shape[1])]
        hum["mixerHumBandTotalDb"] = round(10 * math.log10(sum(hum_band(cut(both_ch[:, k], best[3]))
                                                               for k in range(both_ch.shape[1])) / reference), 2)
        rows.append(("ride (mixer)", envelope(web, 50), envelope(mix, 50), 0.05))
    if worst > 2.0 or (hum.get("mixerWorstFundamentalHz") or 0) > 3.0 or hum["envelopeCorrelation"] < ENVELOPE or abs(hum["webRmsDb"] - hum["modelRmsDb"]) > LEVEL_DB:
        problems.append(f"hum: {hum}")
    report["hum"] = hum
    rows.append(("hum (model)", ew, em, 0.05))
    report["problems"] = problems
    (out / "lift-audio.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    sheet(out / "lift-audio.png", rows, fw, fm, hum.get("mixerFundamental"))
    for name, e in report["oneShots"].items():
        print(f"{name:11s} web {e['web']['rmsDb']:7.2f} dB {e['web']['lengthS']:.3f} s {e['web']['centroidHz']:7.1f} Hz | "
              f"baked {e['baked']['rmsDb']:7.2f} dB {e['baked']['lengthS']:.3f} s {e['baked']['centroidHz']:7.1f} Hz | "
              f"r {e['envelopeCorrelation']:.3f} | mixer match {e.get('mixerWaveformMatch')} peak {e.get('mixerPeakOffsetDb')} dB "
              f"tail +{e.get('mixerTailS')} s")
    print("hum", {k: v for k, v in hum.items() if not k.endswith("Fundamental")})
    print("PROBLEMS" if problems else "OK", problems)
    return 1 if problems else 0


def sheet(path, rows, fw, fm, fr):
    w, h, pad = 900, 110, 6
    img = Image.new("RGB", (w, h * (len(rows) + 1)), "white")
    d = ImageDraw.Draw(img)
    for r, (name, a, b, step) in enumerate(rows):
        top = r * h
        hi = max(a.max(), b.max())
        for env, colour in ((b, (240, 150, 60)), (a, (30, 60, 120))):
            pts = [(pad + i * (w - 2 * pad) / max(len(a), len(b)), top + pad + (h - 2 * pad - 14) * (hi - max(v, hi - 60)) / 60)
                   for i, v in enumerate(env)]
            d.line(pts, fill=colour, width=2)
        d.text((pad, top + h - 14), f"{name}: {max(len(a), len(b)) * step:.2f} s, 60 dB (web dark, Unreal light)", fill="black")
    top = len(rows) * h
    for series, colour in ((fr, (150, 150, 150)), (fm, (240, 150, 60)), (fw, (30, 60, 120))):
        if not series:
            continue
        pts = [(pad + i * (w - 2 * pad) / len(fw), top + pad + (h - 2 * pad - 14) * (90 - v) / 45) for i, v in enumerate(series) if v]
        if len(pts) > 1:
            d.line(pts, fill=colour, width=2)
    d.text((pad, top + h - 14), "hum fundamental 45-90 Hz over the ride (web dark, model light, mixer grey)", fill="black")
    img.save(path)


if __name__ == "__main__":
    sys.exit(main())
