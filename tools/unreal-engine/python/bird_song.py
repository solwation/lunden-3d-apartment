"""#2345: the songbirds of src/birdsong.js for build_audio.py: blackbird, chaffinch, great tit and robin singing from the treetops.

The web (main.js, every BIRD_SONG.every s outdoors or in) runs BirdSong.update: songPlan turns the month, the hour, the sun's
rise and set (daycycle.js sunTimes) and the rain into a phrase rate (a dawn chorus in March to July, a smaller evening session,
thin late summer and winter, nearly silent in rain) and a species mix; a Poisson draw per tick decides whether a phrase
starts, pickPerch takes a random treetop within BIRD_SONG.range m (3D) of the eye, and audio.js sfx.birdCall plays the
phrase there (an oscillator through a band-pass, a linear envelope per note) at BIRD_SONG.level.song, with the panner's
inverse distance (refDistance BIRD_SONG.ref, rolloff 1.2), the occlusion of the walls (soundocclusion.js) and at most
BIRD_SONG.maxVoices phrases at once (VoiceCap).

BPC_LundenAudio gets the same scheduler: SongTimeFactor / SongRate are songPlan's formulas (tests/test_bird_song.py compares
them with the web's own answers in audio-params.json birdSong.cases), PickSongPerch is pickPerch's reservoir draw over the
exported tree crowns, TakeSongVoice is the voice cap and UpdateSong the tick. The phrase is played through PlayRoomSound
(room_audio.py: the web's wall, door and facade losses). Every Windows player hears their own birds, as on the web, where
the song is local to each visitor.

*Approximations:* the web draws a fresh phrase per call; here each species has `birdSong.variants` phrases baked from the
web's own songPhrase with fixed seeds (export-audio.mjs), one chosen at random. The perch is the exported crown's top
(foot + height - 0.2 x crown radius) instead of aoTrees' crown centre + 0.8 r. The sun's times come from a table per
(month, day) of a non-leap year. The web's `!player.below` (no song while diving under the river) is not ported.

#2345: the gulls' and corvids' calls and a flushed gull flock's alarm (the rest of BirdSong.update). The waves are baked the
same way from the web's own gullCall / corvidCall (audio-params.json birdCalls: four seeded calls per kind at the kind's
BIRD_SONG.level). CallRates is gullRate / corvidRate, PlayCall plays one of a kind's calls through the same voice cap and
PlayRoomSound. The decision which gull or corvid calls, and the alarm when a gull is flushed, is made in the site level by
BP_LundenBirdCalls (bird_calls.py), which knows the birds; it calls these two functions on the player's component.
"""
import hashlib
import inspect
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
from lift_audio import SAMPLE_RATE, biquad, write

FOLDER = "/Game/Lunden/Audio/Birds"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenBirdSong"
SPEC_TAG = "Lunden.BirdSongSpec"
FUNCTIONS = ("SongTimeFactor", "SongRate", "PickSongPerch", "TakeSongVoice", "PlaySong", "UpdateSong", "CallRates", "PlayCall")
SOUTH_TREES = "mesh_south-trunks"  # build_audio.py: the south backdrop is not in the web's aoTrees
ARR = "KismetArrayLibrary:"


def wave_name(species, k):
    return f"SW_LundenSong_{species}_{k}"


def call_name(kind, k):
    return f"SW_LundenCall_{kind}_{k}"


def asset_paths(B, C=None):
    calls = [f"{FOLDER}/{call_name(kind, k)}" for s, kind in enumerate(C["kinds"]) for k in range(len(C["variants"][s]))] if C else []
    return [f"{FOLDER}/{wave_name(sp, k)}" for s, sp in enumerate(B["species"]) for k in range(len(B["variants"][s]))] + [ATTENUATION] + calls


# The bake ------------------------------------------------------------------------------------------------------------------

GIBBS = 1.0 + 2 * 0.0894898722  # the peak of a full-band square or sawtooth Fourier sum (Wilbraham-Gibbs)


def harmonics(kind):
    """Web Audio's band-limited periodic waves as (k, amplitude) for sin(k x phase): sine, triangle, square, sawtooth.
    #2345: the browser normalises a built-in wave to a peak of 1 (PeriodicWave, disableNormalization false): the square's
    and the sawtooth's Fourier sums peak at GIBBS (the calls of the gulls and corvids were 1.43 dB loud without it)."""
    if kind == "sine":
        return lambda top: [(1, 1.0)]
    if kind == "triangle":
        return lambda top: [(k, 8 / math.pi ** 2 * (-1) ** ((k - 1) // 2) / k ** 2) for k in range(1, top + 1, 2)]
    if kind == "square":
        return lambda top: [(k, 4 / math.pi / k / GIBBS) for k in range(1, top + 1, 2)]
    return lambda top: [(k, 2 / math.pi / k / GIBBS * (-1) ** (k + 1)) for k in range(1, top + 1)]  # (the spec's sawtooth sign)


def bake(call, gain):
    """The float samples of sfx.birdCall(call) at out()'s `gain` (the panner's full level within its reference distance):
    the oscillator's frequency set to f0 at each note's start and ramped linearly to f1 at its end, through the band-pass
    (hz, q), with the gain 0 -> g over min(0.012, 0.3 d) and back to 0 at the note's end."""
    notes = call["notes"]
    end = max(n["t"] + n["d"] for n in notes) + 0.05
    count = round(end * SAMPLE_RATE)
    parts = harmonics(call["type"])
    raw, env, phase, hz = [0.0] * count, [0.0] * count, 0.0, notes[0]["f0"]
    k = 0
    for i in range(count):
        t = i / SAMPLE_RATE
        while k + 1 < len(notes) and t >= notes[k + 1]["t"]:
            k += 1
        n = notes[k]
        a, b = n["t"], n["t"] + n["d"]
        if t >= a:
            hz = n["f0"] + (n["f1"] - n["f0"]) * min(1.0, (t - a) / n["d"]) if t <= b else n["f1"]
            att = min(0.012, n["d"] * 0.3)
            env[i] = n["g"] * (t - a) / att if t < a + att else (n["g"] * (b - t) / (b - a - att) if t < b else 0.0)
        top = max(1, int(SAMPLE_RATE / 2 / hz))
        raw[i] = sum(amp * math.sin(phase * h) for h, amp in parts(top))
        phase = (phase + math.tau * hz / SAMPLE_RATE) % (math.tau * 1000)
    shaped = biquad(raw, "bandpass", call["hz"], call["q"])
    return [s * e * gain for s, e in zip(shaped, env)]


# the waves' recipe: only the bake itself, so a change to the scheduler below rebakes nothing
SOURCE = hashlib.sha256((inspect.getsource(harmonics) + inspect.getsource(bake)).replace("\r\n", "\n").encode()).hexdigest()


def attenuation_settings(B):
    # UE inverse is clamp((0.02 x falloff) / (distance - radius), 0, 1); the web's inverse panner is ref / (ref + r (d - ref)),
    # equal when radius = ref - ref / r and 0.02 x falloff = ref / r (as peer_audio.py)
    numerator = 100.0 * B["ref"] / B["rolloff"]
    return {"spatialize": True, "distance_algorithm": u.AttenuationDistanceModel.INVERSE,
            "attenuation_shape_extents": u.Vector(100.0 * B["ref"] - numerator, 0, 0), "falloff_distance": numerator / 0.02,
            "enable_occlusion": False,  # PlayRoomSound applies soundocclusion.js's losses
            "enable_reverb_send": True, "reverb_send_method": u.ReverbSendMethod.MANUAL, "manual_reverb_send_level": 1.0}


def build_assets(project, P, load_or_create, save):
    """The attenuation and one SoundWave per baked phrase (rebaked only when its recipe or this script changes).
    Returns ([song sounds in species-major order], [their lengths in s], [call sounds in kind-major order], [lengths])."""
    from tap_audio import EFFECTS

    B = P["birdSong"]
    assets = u.EditorAssetLibrary
    att = load_or_create(ATTENUATION, u.SoundAttenuation, u.SoundAttenuationFactory())
    settings = att.get_editor_property("attenuation")
    for name, value in attenuation_settings(B).items():
        settings.set_editor_property(name, value)
    att.set_editor_property("attenuation", settings)
    save(att)
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = project / "Saved" / "LundenBirdSong"
    staging.mkdir(parents=True, exist_ok=True)
    gain = B["level"] * P["masterGain"]
    rows = [(wave_name(sp, k), call, gain) for s, sp in enumerate(B["species"]) for k, call in enumerate(B["variants"][s])]
    sounds, lengths = bake_set(rows, staging, effects, att, save)
    C = P.get("birdCalls")
    if C:  # the gulls' and corvids' calls (BP_LundenBirdCalls plays them through PlayCall)
        rows = [(call_name(kind, k), call, C["levels"][s] * P["masterGain"]) for s, kind in enumerate(C["kinds"])
                for k, call in enumerate(C["variants"][s])]
        call_sounds, call_lengths = bake_set(rows, staging, effects, att, save)
    else:
        call_sounds, call_lengths = [], []
    return sounds, lengths, call_sounds, call_lengths


def bake_set(rows, staging, effects, att, save):
    """One SoundWave per (name, call, gain) row, rebaked only when its recipe or this script changes."""
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    sounds, lengths = [], []
    for name, call, gain in rows:
        path = f"{FOLDER}/{name}"
        spec = hashlib.sha256((SOURCE + json.dumps(call, sort_keys=True) + repr(gain)).encode()).hexdigest()
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(call, gain))
            task = u.AssetImportTask()
            for key, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                           "automated": True, "replace_existing": True}.items():
                task.set_editor_property(key, v)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
        sound.set_editor_property("looping", False)
        sound.set_editor_property("sound_class_object", effects)
        sound.set_editor_property("attenuation_settings", att)
        assets.set_metadata_tag(sound, SPEC_TAG, spec)
        save(sound)
        sounds.append(sound)
        lengths.append(float(call["dur"]))
    return sounds, lengths


def perches(measurements):
    """Every exported crown's top in Unreal cm (the web's aoTrees: not the south backdrop)."""
    out = []
    for t in measurements["vegetation"]["trees"]:
        if t["id"].startswith(SOUTH_TREES):
            continue
        x, y, z = t["foot"]["unreal"]
        out.append((float(x), float(y), round(float(z) + 100.0 * (t["height"] - 0.2 * t["crownR"]), 1)))
    return sorted(set(out))


# BPC_LundenAudio ----------------------------------------------------------------------------------------------------------

def variables(bp, sound_type):
    fields = {
        "SongOn": pp.BOOL, "SongEvery": pp.REAL, "SongT": pp.REAL, "Day": pp.INT, "SongRangeCm": pp.REAL,
        "SongPerches": pp.array(pp.VEC), "SongRise": pp.array(pp.REAL), "SongSet": pp.array(pp.REAL),
        "SongChorus": pp.array(pp.BOOL), "SongMonthLevel": pp.array(pp.REAL), "SongMix": pp.array(pp.REAL),
        "SongSounds": pp.array(sound_type), "SongLengths": pp.array(pp.REAL), "SongVariants": pp.INT,
        "SongVoiceEnds": pp.array(pp.REAL),
        # the last draw, for tests
        "SongRateNow": pp.REAL, "SongSeen": pp.INT, "SongAt": pp.VEC, "SongU": pp.REAL, "SongSpecies": pp.INT,
        "SongPick": pp.INT, "SongCount": pp.INT, "SongSkipped": pp.INT, "LastSongAt": pp.VEC, "LastSongSpecies": pp.INT,
        "LastSongSound": sound_type,
        # #2345: the gulls' and corvids' calls (PlayCall; BP_LundenBirdCalls decides who calls)
        "CallSounds": pp.array(sound_type), "CallLengths": pp.array(pp.REAL), "CallVariants": pp.INT, "CallPick": pp.INT,
        "CallCount": pp.INT, "CallSkipped": pp.INT, "LastCallKind": pp.INT, "LastCallAt": pp.VEC,
    }
    pp.variables(bp, fields)
    for name in fields:
        u.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, name, True)


def graphs(bp, me, P, Expr):
    B = P["birdSong"]
    D, E, N = B["dawn"], B["evening"], B["night"]

    # SongTimeFactor(Month, Hour, Rise, Set) -> Factor: birdsong.js timeFactor
    g, p = pp.function(bp, "SongTimeFactor", [("Month", pp.INT), ("Hour", pp.REAL), ("Rise", pp.REAL), ("Set", pp.REAL)],
                       [("Factor", pp.REAL)], pure=True)
    chorus = g.item(g.get("SongChorus"), g.op("Subtract_IntInt", A=p["Month"], B=1))
    env = Expr(g, {"chorus": chorus, "Hour": p["Hour"], "Rise": p["Rise"], "Set": p["Set"], "nb": N["before"], "na": N["after"],
                   "day": B["day"], "df": D["from"], "dfu": D["full"], "dh": D["hold"], "dto": D["to"], "db": D["boost"],
                   "ef": E["from"], "efu": E["full"], "eh": E["hold"], "eto": E["to"], "eb": E["boost"],
                   "ncb": B["nonChorusBoost"]}).run(
        "dr = Hour - Rise\n"
        "ds = Hour - Set\n"
        "lit = smooth(nb, nb + 0.7, dr) * (1 - smooth(0, na, ds))\n"
        "dawn = smooth(df, dfu, dr) * (1 - smooth(dh, dto, dr))\n"
        "eve = smooth(ef, efu, ds) * (1 - smooth(eh, eto, ds))\n"
        "F = clamp(lit * day + select(chorus, db * dawn + eb * eve, ncb * (dawn + eve)) * lit, 0, 1)")
    g.ret(Factor=env["F"])

    # SongRate(Month, Day, Hour, Rain) -> Rate: songPlan's phrases per minute near a perch
    g, p = pp.function(bp, "SongRate", [("Month", pp.INT), ("Day", pp.INT), ("Hour", pp.REAL), ("Rain", pp.REAL)],
                       [("Rate", pp.REAL)], pure=True)
    month = g.op("Clamp", Value=p["Month"], Min=1, Max=12)
    day_i = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=g.op("Subtract_IntInt", A=month, B=1), B=31),
                 B=g.op("Subtract_IntInt", A=g.op("Clamp", Value=p["Day"], Min=1, Max=31), B=1))
    rise, set_ = g.item(g.get("SongRise"), day_i), g.item(g.get("SongSet"), day_i)
    factor = g.pure(me + ":SongTimeFactor", result="Factor", Month=month, Hour=p["Hour"], Rise=rise, Set=set_)
    level = g.item(g.get("SongMonthLevel"), g.op("Subtract_IntInt", A=month, B=1))
    env = Expr(g, {"factor": factor, "level": level, "Rain": p["Rain"], "peak": B["peak"], "rf": B["rainFrom"],
                   "rt": B["rainTo"], "rl": B["rainLeft"]}).run(
        "R = peak * level * factor * (1 + (rl - 1) * smooth(rf, rt, Rain))")
    g.ret(Rate=env["R"])

    # PickSongPerch(Eye) -> Found: pickPerch, a crown top within SongRangeCm (3D) chosen at random among those that are
    g, p = pp.function(bp, "PickSongPerch", [("Eye", pp.VEC)], [("Found", pp.BOOL)])
    g.set("SongSeen", 0)
    top, _, done = g.loop(g.get("SongPerches"))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=top, V2=p["Eye"]), B=g.get("SongRangeCm")))
    g.set("SongSeen", g.op("Add_IntInt", A=g.get("SongSeen"), B=1))
    g.branch(g.op("Less_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"),
                                               B=g.op("Conv_IntToDouble", InInt=g.get("SongSeen"))), B=1.0))
    g.set("SongAt", top)
    tail = g.fork(done, 600)
    tail.ret(Found=tail.op("Greater_IntInt", A=tail.get("SongSeen"), B=0))

    # TakeSongVoice(Now, Length) -> Taken: audio.js VoiceCap (birdVoices.take(now, call.dur + 0.1))
    g, p = pp.function(bp, "TakeSongVoice", [("Now", pp.REAL), ("Length", pp.REAL)], [("Taken", pp.BOOL)])
    voices = g.get("SongVoiceEnds")
    end, index, done = g.loop(voices)
    g.branch(g.op("LessEqual_DoubleDouble", A=end, B=p["Now"]))
    g.run(ARR + "Array_Set", TargetArray=voices, Index=index,
          Item=g.op("Add_DoubleDouble", A=p["Now"], B=g.op("Add_DoubleDouble", A=p["Length"], B=0.1)))
    g.ret(Taken=True)
    g.fork(done, 550).ret(Taken=False)

    # PlaySong(Species, At): one of the species' phrases at the perch, when a voice is free
    g, p = pp.function(bp, "PlaySong", [("Species", pp.INT), ("At", pp.VEC)])
    g.set("SongPick", g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["Species"], B=g.get("SongVariants")),
                           B=g.op("RandomIntegerInRange", Min=0, Max=g.op("Subtract_IntInt", A=g.get("SongVariants"), B=1))))
    taken = g.node_of(me + ":TakeSongVoice", Now=g.pure("KismetSystemLibrary:GetGameTimeInSeconds"),
                      Length=g.item(g.get("SongLengths"), g.get("SongPick")))
    skipped = g.branch(pp.out(taken, "Taken"))
    g.set("LastSongSound", g.item(g.get("SongSounds"), g.get("SongPick")))
    g.set("LastSongAt", p["At"])
    g.set("LastSongSpecies", p["Species"])
    g.set("SongCount", g.op("Add_IntInt", A=g.get("SongCount"), B=1))
    g.run(me + ":PlayRoomSound", Sound=g.get("LastSongSound"), Location=p["At"])
    tail = g.fork(skipped, 600)
    tail.set("SongSkipped", tail.op("Add_IntInt", A=tail.get("SongSkipped"), B=1))

    # UpdateSong(Dt): BirdSong.update's song part, every SongEvery s
    g, p = pp.function(bp, "UpdateSong", [("Dt", pp.REAL)])
    g.set("SongT", g.op("Add_DoubleDouble", A=g.get("SongT"), B=p["Dt"]))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("SongT"), B=g.get("SongEvery")))
    step = g.get("SongT")
    g.set("SongRateNow", g.pure(me + ":SongRate", result="Rate", Month=g.get("Month"), Day=g.get("Day"),
                                Hour=g.get("Hour"), Rain=g.get("Rain")))
    chance = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Exp", A=g.op("Divide_DoubleDouble", A=g.op(
        "Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("SongRateNow"), B=-1.0), B=step), B=60.0)))
    g.set("SongU", chance)  # (stored before SongT is reset: the pure chain reads SongT again)
    g.set("SongT", 0.0)
    g.branch(g.get("SongOn"))
    g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.get("SongRateNow"), B=0.0),
                  B=g.op("Less_DoubleDouble", A=g.op("RandomFloat"), B=g.get("SongU"))))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera))
    found = g.node_of(me + ":PickSongPerch", Eye=g.pure("PlayerCameraManager:GetCameraLocation", target=camera))
    g.branch(pp.out(found, "Found"))
    g.set("SongU", g.op("RandomFloat"))
    base = g.op("Multiply_IntInt", A=g.op("Subtract_IntInt", A=g.op("Clamp", Value=g.get("Month"), Min=1, Max=12), B=1), B=4)
    species = 3
    for s in (2, 1, 0):  # pickSpecies: the first species whose cumulative share is above u
        below = g.op("Less_DoubleDouble", A=g.get("SongU"), B=g.item(g.get("SongMix"), g.op("Add_IntInt", A=base, B=s)))
        species = g.op("SelectInt", A=s, B=species, bPickA=below)
    g.set("SongSpecies", species)
    g.run(me + ":PlaySong", Species=g.get("SongSpecies"), At=g.get("SongAt"))


def call_graphs(bp, me, P, Expr):
    """#2345: CallRates and PlayCall (after TakeSongVoice and PlayRoomSound, which PlayCall calls)."""
    C = P.get("birdCalls")
    if not C:
        return
    # CallRates(Month, Day, Hour, Rain) -> Gull, Corvid: birdsong.js gullRate / corvidRate (calls per minute) at the day's sun
    g, p = pp.function(bp, "CallRates", [("Month", pp.INT), ("Day", pp.INT), ("Hour", pp.REAL), ("Rain", pp.REAL)],
                       [("Gull", pp.REAL), ("Corvid", pp.REAL)], pure=True)
    month = g.op("Clamp", Value=p["Month"], Min=1, Max=12)
    day_i = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=g.op("Subtract_IntInt", A=month, B=1), B=31),
                 B=g.op("Subtract_IntInt", A=g.op("Clamp", Value=p["Day"], Min=1, Max=31), B=1))
    env = Expr(g, {"Hour": p["Hour"], "Rain": p["Rain"], "Rise": g.item(g.get("SongRise"), day_i),
                   "Set": g.item(g.get("SongSet"), day_i), "gull": C["gull"], "corvid": C["corvid"]}).run(
        "lit = smooth(0, 0.6, Hour - Rise) * (1 - smooth(-0.6, 0, Hour - Set))\n"
        "G = gull * lit * (1 - smooth(0.03, 0.3, Rain))\n"
        "K = corvid * lit * (1 - 0.7 * smooth(0.1, 0.5, Rain))")
    g.ret(Gull=env["G"], Corvid=env["K"])

    # PlayCall(Kind, At) -> Played: one of the kind's baked calls (birdCalls.kinds) at At, when a voice is free (sfx.birdCall)
    g, p = pp.function(bp, "PlayCall", [("Kind", pp.INT), ("At", pp.VEC)], [("Played", pp.BOOL)])
    g.set("CallPick", g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["Kind"], B=g.get("CallVariants")),
                           B=g.op("RandomIntegerInRange", Min=0, Max=g.op("Subtract_IntInt", A=g.get("CallVariants"), B=1))))
    taken = g.node_of(me + ":TakeSongVoice", Now=g.pure("KismetSystemLibrary:GetGameTimeInSeconds"),
                      Length=g.item(g.get("CallLengths"), g.get("CallPick")))
    skipped = g.branch(pp.out(taken, "Taken"))
    g.set("LastCallKind", p["Kind"])
    g.set("LastCallAt", p["At"])
    g.set("CallCount", g.op("Add_IntInt", A=g.get("CallCount"), B=1))
    g.run(me + ":PlayRoomSound", Sound=g.item(g.get("CallSounds"), g.get("CallPick")), Location=p["At"])
    g.ret(Played=True)
    tail = g.fork(skipped, 600)
    tail.set("CallSkipped", tail.op("Add_IntInt", A=tail.get("CallSkipped"), B=1))
    tail.ret(Played=False)


def tick(ev, me, dt):
    ev.run(me + ":UpdateSong", Dt=dt)


def defaults(d, P, perch, sounds, lengths):
    B = P["birdSong"]
    d.set_editor_property("SongOn", True)
    d.set_editor_property("SongEvery", float(B["every"]))
    d.set_editor_property("Day", 15)
    d.set_editor_property("SongRangeCm", 100.0 * B["range"])
    d.set_editor_property("SongPerches", [u.Vector(*p) for p in perch])
    d.set_editor_property("SongRise", [float(v) for v in B["sun"]["rise"]])
    d.set_editor_property("SongSet", [float(v) for v in B["sun"]["set"]])
    d.set_editor_property("SongChorus", [bool(v) for v in B["chorus"]])
    d.set_editor_property("SongMonthLevel", [float(v) for v in B["monthLevel"]])
    d.set_editor_property("SongMix", [float(v) for row in B["mix"] for v in row])
    d.set_editor_property("SongSounds", list(sounds))
    d.set_editor_property("SongLengths", list(lengths))
    d.set_editor_property("SongVariants", len(B["variants"][0]))
    d.set_editor_property("SongVoiceEnds", [-1.0] * int(B["maxVoices"]))


def call_defaults(d, P, sounds, lengths):
    C = P.get("birdCalls")
    d.set_editor_property("CallSounds", list(sounds))
    d.set_editor_property("CallLengths", list(lengths))
    d.set_editor_property("CallVariants", len(C["variants"][0]) if C else 1)
