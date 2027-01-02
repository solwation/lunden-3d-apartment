"""Build the clubhouse DJ booth (#2690): the web's two decks on the booth's black panel, played through BILJARD's four corner
speakers and shared through the room (src/playroomdj.js PlayroomDJ, src/playroommusic.js PlayroomMusic, src/djstate.js).

    run-python.ps1 tools/unreal-engine/python/build_dj.py [--check]

Inputs: tools/unreal-engine/dj-contract.json (dj-contract.mjs: the decks' state and operations, the controls in the
panel's frame, the gain law, the speakers' panners and room levels, the licensed tracks), the recordings under music/
(.ogg; CC BY 4.0, credits in music/CREDITS.md) and the clubhouse in Level_kvarteret_interaction (build_clubhouse.py: the
booth's panel and the four djSpeaker boxes).

Assets (Content/Lunden/Generated/Dj, ignored by Git): SW_<basename> for all 24 tracks (#3026: the twelve #2689's SYMFONISK
channels also import get their own copy, so every DJ wave is in SM_LundenDj and none in the speakers' submix), SM_LundenDj,
ATT_LundenDj (the web's PannerNode: inverse distance, refDistance 4 m, rolloff 0.8 as UE's inverse law) and
BP_LundenDj, a child of the stock interaction listener, in the clubhouse's Interaction level with an E target and a
Visibility pick over every control, the panel's labels (TextRender, flat on the panel like the web's label atlas), the
faders' handles and the buttons (the active ones pressed).

Behaviour, as the web:
  * E on a control (OnInteractableChanged; the point under the view for a fader): the record and ◀ ▶ change the deck's
    track (changeDJTrack, the shuffle's random other track), PLAY/PAUSE, the faders and the crossfader set to the point's
    tenth (setAt), MASTER one step down right of centre else up, STOP, SLUMP; ←/→ on a control: its step (PlayroomDJ.step).
  * Each deck plays its track in the four speakers from its time position (looping as the web's MusicFile), at
    masterGain x SONOS.gain x (volume / steps)^1.5 x 1/2 (four sources power-wise) x the room level (full in BILJARD,
    PLAYROOM.speakers.rooms in the hall and BIO/SPEL) x djLevel (the deck's gain and the equal-power crossfader).
  * In a room (the launcher writes the `dj` row, unreal/Launcher/SharedDj.cs) an action is sent to the room
    (`shared dj c [s] [v]`) and the room's state is applied when it comes: a deck that keeps playing keeps playing,
    one more than a second off the room's position starts again at it (a late join, a reconnect). Out of a room the booth
    applies the action itself (applyDJ).
Ends with LUNDEN_DJ_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import sign_font
import build_network as net  # noqa: E402
import dj_dance  # noqa: E402  (#3026)
import river_fishing_input as inputs  # noqa: E402
from build_clubhouse import LEVEL, PROJECT, material  # noqa: E402
from build_drawings import ensure_asset, save  # noqa: E402
from build_interaction import DOOR, LISTENER, KIND_BUTTON, interactable, visibility_pick, yaw  # noqa: E402
from build_network_peers import local_value, split, string_eq, STRINGS  # noqa: E402
from build_stats import local, lget, lset  # noqa: E402
from build_sonos import MUSIC_CLASS, digest  # noqa: E402

REPO = PROJECT.parents[1]
CONTRACT_FILE = REPO / "tools/unreal-engine/dj-contract.json"
FOLDER = "/Game/Lunden/Generated/Dj"
ACTOR = FOLDER + "/BP_LundenDj"
SUBMIX = FOLDER + "/SM_LundenDj"
ATTENUATION = FOLDER + "/ATT_LundenDj"
FLAG = "Lunden.Dj"
TAG = "dj:2690"
ME = pp.class_path(ACTOR) + ":"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
K, S, A = "KismetSystemLibrary:", "KismetStringLibrary:", "KismetArrayLibrary:"
NET = pp.class_path(net.COMPONENT)
ME_DANCE = "DanceButton"  # #3026 (dj_dance.py)
REACH = 220.0         # cm: HOLD.reach, how far E and the arrows reach a control (main.js raycaster.far)
DRIFT = 1.0           # s off the room's position before a playing deck starts again at it (*guess*: the web never re-seeks)
USE_INTERVAL = .18    # one action per press when the controller repeats a dispatch (as the billiards)
TEXT = 1.15           # a TextRender's world size over its em (the sign font's line height; #3027)
LIFT = .15            # cm: the labels over the panel, the button labels over their button (C.labelLift)
FIELDS = 14
VINYL_TOP, LABEL_TOP = 1.6, 2.0  # cm over the panel: the clubhouse export's djVinyl and djLabel tops (export-clubhouse.js)
SPIN = 198.0          # deg/s: src/playroom.js updateTurntables, Math.PI * 1.1 rad/s (#1659: ~33 RPM)


def objects(cls):
    return BP.get_object_reference_type(cls)


def variables():
    actor, text = objects(u.Actor), objects(u.TextRenderComponent)
    return {
        "Waves": pp.array(objects(u.SoundBase)), "Durations": pp.array(pp.REAL), "Titles": STRINGS, "Artists": STRINGS,
        "SpeakerAt": pp.array(pp.VEC), "Origin": pp.VEC,
        "Ix": pp.array(pp.INT), "On": pp.array(pp.BOOL), "Pos": pp.array(pp.REAL), "At": pp.array(pp.REAL),
        "Gain": pp.array(pp.REAL), "Cross": pp.REAL, "Volume": pp.INT, "Shuffle": pp.BOOL, "Mode": pp.INT,
        "Voices": pp.array(objects(u.AudioComponent)), "PlayIx": pp.array(pp.INT), "DeckStarted": pp.array(pp.REAL),
        "RoomLevel": pp.REAL, "Starts": pp.INT,
        "Shared": pp.BOOL, "LastPacket": pp.STRING, "Rev": pp.STRING, "Applied": pp.INT, "SentDj": STRINGS, "Acts": pp.INT,
        "NextUseAt": pp.REAL, "LeftHeld": pp.BOOL, "RightHeld": pp.BOOL,
        "CtlId": STRINGS, "CtlKind": STRINGS, "CtlS": pp.array(pp.INT), "CtlDir": pp.array(pp.INT), "CtlAt": pp.array(pp.VEC),
        "TitleText": pp.array(text), "ArtistText": pp.array(text), "PlayText": pp.array(text), "GainText": pp.array(text),
        "MasterText": text, "MasterPointer": actor, "ShuffleText": text, "CrossHandle": actor, "GainHandles": pp.array(actor),
        "PlayButtons": pp.array(actor), "ShuffleButton": actor, "ButtonZ": pp.REAL,
        # the buttons' faces: their own colour, or lit (C.activeColor, emissive) while active (updateButtons)
        "PlayFaces": pp.array(objects(u.StaticMeshComponent)), "ShuffleFace": objects(u.StaticMeshComponent),
        "OffMaterials": pp.array(objects(u.MaterialInterface)), "LitMaterial": objects(u.MaterialInterface),
        # #3026: each deck's turning record (the web's cue stripe, label dot and spindle on a pivot) and its angle (deg)
        "Platters": pp.array(actor), "PlatterAngle": pp.array(pp.REAL),
        **dj_dance.variables(actor, objects(u.StaticMeshComponent)),
    }


def i2s(g, value):
    return g.pure(S + "Conv_IntToString", InInt=value)


def r2s(g, value):
    return g.pure(S + "Conv_DoubleToString", InDouble=value)


def to_int(g, value):
    return g.pure(S + "Conv_StringToInt", InString=value)


def to_real(g, value):
    return g.pure(S + "Conv_StringToDouble", InString=value)


def aset(g, name, index, value):
    g.run(A + "Array_Set", TargetArray=g.get(name), Index=index, Item=value, bSizeToFit=True)


def clamp01(g, value):
    return g.op("FClamp", Value=value, Min=0.0, Max=1.0)


def tenth(g, value):
    """Math.round(v * 10) / 10"""
    return g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=g.op("Multiply_DoubleDouble", A=value, B=10.0))), B=10.0)


def fmod(g, x, d):
    return g.op("Subtract_DoubleDouble", A=x, B=g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=x, B=d))), B=d))


def side(g):
    """A Sequence in the chain: the returned graph runs first (then_0), `g` goes on after it (then_1)."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)


def transport(g):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    return pp.cast_component(g, found, net.COMPONENT)


def online(g, t):
    return g.op("BooleanAND", A=g.op("Not_PreBool", A=net.empty(g, g.get("SessionPath", NET, t))),
                B=g.op("Not_PreBool", A=g.get("Away", NET, t)))


# --- graphs ----------------------------------------------------------------------------------------------------------------

def level_graphs(bp, c):
    g, _ = pp.function(bp, "Ms", [], [("Ms", pp.REAL)], pure=True)
    g.ret(Ms=g.op("Multiply_DoubleDouble", A=inputs.game_time(g), B=1000.0))

    # djLevel(d, s): the deck's gain through the equal-power crossfader
    g, p = pp.function(bp, "DeckLevel", [("Side", pp.INT)], [("Level", pp.REAL)], pure=True)
    angle = g.op("Multiply_DoubleDouble", A=g.get("Cross"), B=3.141592653589793 / 2)
    fader = g.op("SelectFloat", A=g.op("Sin", A=angle), B=g.op("Cos", A=angle), bPickA=g.op("EqualEqual_IntInt", A=p["Side"], B=1))
    g.ret(Level=g.op("Multiply_DoubleDouble", A=g.item(g.get("Gain"), p["Side"]), B=fader))

    # the mix gain (setVolume: SONOS.gain (volume / steps)^1.5), audio.js's master, routeMix's 1/sqrt(4) and the room level
    g, _ = pp.function(bp, "MasterLevel", [], [("Level", pp.REAL)], pure=True)
    share = g.op("MultiplyMultiply_FloatFloat", Base=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Volume")),
                                                                                    B=float(c["steps"])), Exp=1.5)
    level = g.op("Multiply_DoubleDouble", A=c["masterGain"] * c["gain"] * c["speakers"]["share"], B=share)
    g.ret(Level=g.op("Multiply_DoubleDouble", A=level, B=g.get("RoomLevel")))

    # snapshotDJ: the deck's position now (ms)
    g, p = pp.function(bp, "DeckPos", [("Side", pp.INT)], [("Ms", pp.REAL)], pure=True)
    running = g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.pure(ME + "Ms", result="Ms"), B=g.item(g.get("At"), p["Side"])))
    g.ret(Ms=g.op("SelectFloat", A=running, B=g.item(g.get("Pos"), p["Side"]), bPickA=g.item(g.get("On"), p["Side"])))


def apply_graph(bp, c):
    """applyDJ(d, a, now) on the booth, out of a room."""
    g, p = pp.function(bp, "ApplyLocal", [("C", pp.STRING), ("Side", pp.INT), ("V", pp.REAL)])
    now = local_value(g, "Now", pp.REAL, g.pure(ME + "Ms", result="Ms"))
    s = p["Side"]
    chain = g
    def play(h):
        on = h.item(h.get("On"), s)
        stop = h.branch(on)
        aset(h, "Pos", s, h.op("FMax", A=0.0, B=h.op("Subtract_DoubleDouble", A=now, B=h.item(h.get("At"), s))))
        aset(h, "On", s, False)
        start = h.fork(stop, h.y + 300)
        aset(start, "At", s, start.op("Subtract_DoubleDouble", A=now, B=start.item(start.get("Pos"), s)))
        aset(start, "On", s, True)
    def track(h):
        aset(h, "Ix", s, h.op("FTrunc", A=p["V"]))
        aset(h, "Pos", s, 0.0)
        aset(h, "At", s, now)
    def stop(h):
        for k in (0, 1):
            aset(h, "On", k, False)
            aset(h, "Pos", k, 0.0)
    actions = (("play", play), ("track", track), ("cross", lambda h: h.set("Cross", p["V"])),
               ("gain", lambda h: aset(h, "Gain", s, p["V"])), ("volume", lambda h: h.set("Volume", h.op("FTrunc", A=p["V"]))),
               ("shuffle", lambda h: h.set("Shuffle", h.op("Not_PreBool", A=h.get("Shuffle")))), ("stop", stop))
    for name, action in actions:
        other = chain.branch(string_eq(chain, p["C"], name))
        action(chain)
        chain = chain.fork(other, chain.y + 600)


def act_graph(bp, c):
    """PlayroomMusic.djAction: to the room when the booth is shared (the room answers everybody inside, us too), else here."""
    g, p = pp.function(bp, "Act", [("C", pp.STRING), ("Side", pp.INT), ("V", pp.REAL)])
    g.set("Acts", g.op("Add_IntInt", A=g.get("Acts"), B=1))
    alone = g.branch(g.get("Shared"))
    sided = g.op("BooleanOR", A=g.op("BooleanOR", A=string_eq(g, p["C"], "play"), B=string_eq(g, p["C"], "track")), B=string_eq(g, p["C"], "gain"))
    whole = g.op("BooleanOR", A=string_eq(g, p["C"], "track"), B=string_eq(g, p["C"], "volume"))
    valued = g.op("BooleanOR", A=g.op("BooleanOR", A=whole, B=string_eq(g, p["C"], "cross")), B=string_eq(g, p["C"], "gain"))
    value = g.op("SelectString", A=i2s(g, g.op("Round", A=p["V"])), B=r2s(g, p["V"]), bPickA=whole)
    head = net.join(g, ["shared", "dj", p["C"]], "\t")
    head = g.op("SelectString", A=net.join(g, [head, i2s(g, p["Side"])], "\t"), B=head, bPickA=sided)
    packet = local_value(g, "Packet", pp.STRING, g.op("SelectString", A=net.join(g, [head, value], "\t"), B=head, bPickA=valued))
    t = transport(g)
    g.branch(g.pure(NET + ":WritePacket", t, result="Written", Packet=packet))
    g.run(A + "Array_Add", TargetArray=g.get("SentDj"), NewItem=packet)
    h = g.fork(alone, g.y + 500)
    h.run(ME + "ApplyLocal", C=p["C"], Side=p["Side"], V=p["V"])
    h.run(ME + "Refresh")


def use_graphs(bp, c):
    n = len(c["tracks"])
    # changeDJTrack(side, direction): the shuffle's random other track, else the next / previous
    g, p = pp.function(bp, "ChangeTrack", [("Side", pp.INT), ("Dir", pp.INT)])
    cur = g.item(g.get("Ix"), p["Side"])
    shuffled = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=cur, B=1),
                                              B=g.op("FFloor", A=g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"), B=float(n - 1)))), B=n)
    stepped = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=cur, B=p["Dir"]), B=n), B=n)
    to = local_value(g, "To", pp.INT, g.op("SelectInt", A=shuffled, B=stepped, bPickA=g.get("Shuffle")))
    g.run(ME + "Act", C="track", Side=p["Side"], V=g.op("Conv_IntToDouble", InInt=to))

    # E on a control at the view's point (PlayroomDJ's controls and setAt)
    g, p = pp.function(bp, "Use", [("Index", pp.INT), ("Point", pp.VEC)])
    kind = local_value(g, "Kind", pp.STRING, g.item(g.get("CtlKind"), p["Index"]))
    s = local_value(g, "Deck", pp.INT, g.item(g.get("CtlS"), p["Index"]))
    origin = g.get("Origin")
    px, py, _ = (pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=p["Point"]), k) for k in ("X", "Y", "Z"))
    ox, oy, _ = (pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=origin), k) for k in ("X", "Y", "Z"))
    dx = g.op("Subtract_DoubleDouble", A=px, B=ox)
    dy = g.op("Subtract_DoubleDouble", A=py, B=oy)
    gain = tenth(g, clamp01(g, g.op("Add_DoubleDouble", A=0.5, B=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=dy, B=c["faderZ"]), B=c["faderSpan"]))))
    cross = tenth(g, clamp01(g, g.op("Subtract_DoubleDouble", A=0.5, B=g.op("Divide_DoubleDouble", A=dx, B=c["crossSpan"]))))
    master = g.op("Clamp", Value=g.op("Add_IntInt", A=g.get("Volume"), B=g.op("SelectInt", A=-1, B=1, bPickA=g.op("Greater_DoubleDouble", A=dx, B=0.5))),
                  Min=0, Max=int(c["steps"]))
    gain_v = local_value(g, "GainAt", pp.REAL, gain)
    cross_v = local_value(g, "CrossAt", pp.REAL, cross)
    master_v = local_value(g, "MasterAt", pp.INT, master)
    actions = (("record", lambda h: h.run(ME + "ChangeTrack", Side=s, Dir=1)),
               ("play", lambda h: h.run(ME + "Act", C="play", Side=s, V=0.0)),
               ("track", lambda h: h.run(ME + "ChangeTrack", Side=s, Dir=h.item(h.get("CtlDir"), p["Index"]))),
               ("gain", lambda h: h.run(ME + "Act", C="gain", Side=s, V=gain_v)),
               ("cross", lambda h: h.run(ME + "Act", C="cross", Side=0, V=cross_v)),
               ("master", lambda h: h.run(ME + "Act", C="volume", Side=0, V=h.op("Conv_IntToDouble", InInt=master_v))),
               ("stop", lambda h: h.run(ME + "Act", C="stop", Side=0, V=0.0)),
               ("shuffle", lambda h: h.run(ME + "Act", C="shuffle", Side=0, V=0.0)),
               ("dance", lambda h: h.run(ME + "DanceButtonUse")))
    chain = g
    for name, action in actions:
        other = chain.branch(string_eq(chain, kind, name))
        action(chain)
        chain = chain.fork(other, chain.y + 300)

    # ←/→ on a control (PlayroomDJ.step, the record's and MASTER's adjust)
    g, p = pp.function(bp, "Adjust", [("Index", pp.INT), ("Dir", pp.INT)])
    kind = local_value(g, "Kind", pp.STRING, g.item(g.get("CtlKind"), p["Index"]))
    s = local_value(g, "Deck", pp.INT, g.item(g.get("CtlS"), p["Index"]))
    step = g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=p["Dir"]), B=c["step"])
    gain_v = local_value(g, "GainTo", pp.REAL, clamp01(g, g.op("Add_DoubleDouble", A=g.item(g.get("Gain"), s), B=step)))
    cross_v = local_value(g, "CrossTo", pp.REAL, clamp01(g, g.op("Add_DoubleDouble", A=g.get("Cross"), B=step)))
    volume_v = local_value(g, "VolumeTo", pp.INT, g.op("Clamp", Value=g.op("Add_IntInt", A=g.get("Volume"), B=p["Dir"]), Min=0, Max=int(c["steps"])))
    actions = (("record", lambda h: h.run(ME + "ChangeTrack", Side=s, Dir=p["Dir"])),
               ("gain", lambda h: h.run(ME + "Act", C="gain", Side=s, V=gain_v)),
               ("cross", lambda h: h.run(ME + "Act", C="cross", Side=0, V=cross_v)),
               ("master", lambda h: h.run(ME + "Act", C="volume", Side=0, V=h.op("Conv_IntToDouble", InInt=volume_v))))
    chain = g
    for name, action in actions:
        other = chain.branch(string_eq(chain, kind, name))
        action(chain)
        chain = chain.fork(other, chain.y + 300)

    # the control under the view (its Visibility pick) and the point on it
    g, _ = pp.function(bp, "Aim", [], [("Index", pp.INT), ("Point", pp.VEC)])
    eye = inputs.eye(g)
    end = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorVector", A=inputs.forward(g), B=g.op("MakeVector", X=REACH, Y=REACH, Z=REACH)))
    trace = g.node_of(K + "LineTraceSingle", Start=eye, End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=False, bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    local(g, "Found", pp.INT, "-1")
    point = local_value(g, "Spot", pp.VEC, pp.out(hit, "ImpactPoint"))
    who = local_value(g, "Struck", objects(u.Actor), pp.out(hit, "HitActor"))
    miss = g.branch(g.op("BooleanAND", A=pp.out(trace, "ReturnValue"), B=inputs.valid(g, who)))
    ident, index, done = g.loop(g.get("CtlId"))
    tag = g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="dj:pick:", B=ident))
    g.branch(g.pure("Actor:ActorHasTag", who, Tag=tag))
    lset(g, "Found", index)
    tail = g.fork(done, g.y + 500)
    tail.ret(Index=lget(tail, "Found"), Point=point)
    m = g.fork(miss, g.y + 900)
    m.ret(Index=-1, Point=m.op("MakeVector", X=0, Y=0, Z=0))


def audio_graphs(bp, c):
    att = ATTENUATION + "." + ATTENUATION.rsplit("/", 1)[1]
    speakers = 4

    g, p = pp.function(bp, "StopDeck", [("Side", pp.INT)])
    k, done = g.count(0, speakers - 1)
    voice = g.item(g.get("Voices"), g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["Side"], B=speakers), B=k))
    g.branch(inputs.valid(g, voice))
    g.run("AudioComponent:Stop", target=voice)
    g.run("ActorComponent:K2_DestroyComponent", target=voice)
    tail = g.fork(done, g.y + 400)
    aset(tail, "PlayIx", p["Side"], -1)

    # the deck's track in the four corner speakers from Offset s (routeMix: one panner per speaker)
    g, p = pp.function(bp, "StartDeck", [("Side", pp.INT), ("Offset", pp.REAL)])
    g.run(ME + "StopDeck", Side=p["Side"])
    track = local_value(g, "Track", pp.INT, g.item(g.get("Ix"), p["Side"]))
    level = local_value(g, "Level", pp.REAL, g.op("Multiply_DoubleDouble", A=g.pure(ME + "DeckLevel", result="Level", Side=p["Side"]),
                                                  B=g.pure(ME + "MasterLevel", result="Level")))
    aset(g, "DeckStarted", p["Side"], g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=p["Offset"]))
    aset(g, "PlayIx", p["Side"], track)
    g.set("Starts", g.op("Add_IntInt", A=g.get("Starts"), B=1))
    k, done = g.count(0, speakers - 1)
    spawned = g.node_of("GameplayStatics:SpawnSoundAtLocation", Sound=g.item(g.get("Waves"), track), Location=g.item(g.get("SpeakerAt"), k),
                        VolumeMultiplier=level, PitchMultiplier=1.0, StartTime=p["Offset"], AttenuationSettings=att, bAutoDestroy=False)
    aset(g, "Voices", g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["Side"], B=speakers), B=k), pp.out(spawned, "ReturnValue"))

    # each voice's level now (the faders, the crossfader, the master and the room)
    g, _ = pp.function(bp, "ApplyLevels")
    voice, i, done = g.loop(g.get("Voices"))
    g.branch(inputs.valid(g, voice))
    level = g.op("Multiply_DoubleDouble", A=g.pure(ME + "DeckLevel", result="Level", Side=g.op("Divide_IntInt", A=i, B=speakers)),
                 B=g.pure(ME + "MasterLevel", result="Level"))
    g.run("AudioComponent:SetVolumeMultiplier", target=voice, NewVolumeMultiplier=level)

    # the decks as the booth's state says (applyManual): stopped, started at the position, or left playing when in step
    g, _ = pp.function(bp, "Sync")
    for s in (0, 1):
        h = side(g)
        playing = h.op("NotEqual_IntInt", A=h.item(h.get("PlayIx"), s), B=-1)
        changed = h.op("BooleanOR", A=h.op("NotEqual_IntInt", A=h.item(h.get("PlayIx"), s), B=h.item(h.get("Ix"), s)),
                       B=h.op("Not_PreBool", A=h.item(h.get("On"), s)))
        keep = h.branch(h.op("BooleanAND", A=playing, B=changed))
        h.run(ME + "StopDeck", Side=s)
        merge = h.g.add_branch_node()
        pp.feed(merge, "Condition", True)
        h.step(merge)
        pp.link(keep, pp.inp(merge, "execute"))
        h.branch(h.item(h.get("On"), s))
        dur = local_value(h, f"Length{s}", pp.REAL, h.item(h.get("Durations"), h.item(h.get("Ix"), s)))
        target = local_value(h, f"Target{s}", pp.REAL, fmod(h, h.op("Divide_DoubleDouble", A=h.pure(ME + "DeckPos", result="Ms", Side=s), B=1000.0), dur))
        idle = h.branch(h.op("NotEqual_IntInt", A=h.item(h.get("PlayIx"), s), B=-1))
        own = fmod(h, h.op("Subtract_DoubleDouble", A=inputs.game_time(h), B=h.item(h.get("DeckStarted"), s)), dur)
        off = h.op("Abs", A=h.op("Subtract_DoubleDouble", A=own, B=target))
        off = h.op("FMin", A=off, B=h.op("Subtract_DoubleDouble", A=dur, B=off))
        h.branch(h.op("Greater_DoubleDouble", A=off, B=DRIFT))
        h.run(ME + "StartDeck", Side=s, Offset=target)
        h.fork(idle, h.y + 300).run(ME + "StartDeck", Side=s, Offset=target)
    g.run(ME + "ApplyLevels")

    # a deck at its track's end starts it again (MusicFile loop); the room level where the listener stands (roomLevel)
    g, _ = pp.function(bp, "Frame")
    for s in (0, 1):
        h = side(g)
        ix = h.item(h.get("PlayIx"), s)
        h.branch(h.op("NotEqual_IntInt", A=ix, B=-1))
        h.branch(h.op("GreaterEqual_DoubleDouble", A=h.op("Subtract_DoubleDouble", A=inputs.game_time(h), B=h.item(h.get("DeckStarted"), s)),
                      B=h.item(h.get("Durations"), ix)))
        h.run(ME + "StartDeck", Side=s, Offset=0.0)
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    at = inputs.location(g, who)
    x, y, _ = (pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=at), k) for k in ("X", "Y", "Z"))
    R = c["speakers"]
    rx = g.op("Subtract_DoubleDouble", A=g.op("Divide_DoubleDouble", A=x, B=100.0), B=R["room"][0])
    rz = g.op("Subtract_DoubleDouble", A=g.op("Divide_DoubleDouble", A=y, B=100.0), B=R["room"][1])
    inside = g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=rx, B=R["bounds"]["x0"]), B=g.op("LessEqual_DoubleDouble", A=rx, B=R["bounds"]["x1"]))
    level = g.op("SelectFloat", A=R["rooms"]["hall"], B=g.op("SelectFloat", A=1.0, B=R["rooms"]["other"], bPickA=inside),
                 bPickA=g.op("Greater_DoubleDouble", A=rz, B=R["front"]))
    g.set("RoomLevel", level)
    g.run(ME + "ApplyLevels")


def face(g, comp, lit, off):
    """A button's face lit (C.activeColor, emissive) or in its own colour; the chain goes on after either."""
    h = side(g)
    dark = h.branch(lit)
    h.run("PrimitiveComponent:SetMaterial", comp, ElementIndex=0, Material=h.get("LitMaterial"))
    h.fork(dark, h.y + 200).run("PrimitiveComponent:SetMaterial", comp, ElementIndex=0, Material=off)


def draw_graph(bp, c):
    """PlayroomDJ.update: the LCDs, the buttons' words, the faders' handles and the pressed active buttons."""
    g, _ = pp.function(bp, "Draw")
    T = c["texts"]

    def put(h, comp, words):
        h.run("TextRenderComponent:K2_SetText", comp, Value=h.pure("KismetTextLibrary:Conv_StringToText", InString=words))

    origin = g.get("Origin")
    for s in (0, 1):
        h = side(g)
        ix = h.item(h.get("Ix"), s)
        on = h.item(h.get("On"), s)
        put(h, h.item(h.get("TitleText"), s), h.pure(S + "Left", SourceString=h.item(h.get("Titles"), ix), Count=c["titleLength"]))
        put(h, h.item(h.get("ArtistText"), s), h.pure(S + "Left", SourceString=h.item(h.get("Artists"), ix), Count=c["titleLength"]))
        put(h, h.item(h.get("PlayText"), s), h.op("SelectString", A=T["pause"], B=T["play"], bPickA=on))
        percent = h.op("Round", A=h.op("Multiply_DoubleDouble", A=h.item(h.get("Gain"), s), B=100.0))
        put(h, h.item(h.get("GainText"), s), net.join(h, [i2s(h, percent), "%"], ""))
        handle = h.item(h.get("GainHandles"), s)
        y = h.op("Add_DoubleDouble", A=c["faderZ"], B=h.op("Multiply_DoubleDouble", A=h.op("Subtract_DoubleDouble", A=h.item(h.get("Gain"), s), B=0.5), B=c["faderSpan"]))
        h.run("Actor:K2_SetActorLocation", handle, NewLocation=h.op("Add_VectorVector", A=h.get("Origin"), B=h.op("MakeVector", X=c["faderX"][s], Y=y, Z=1.25)),
              bSweep=False, bTeleport=True)
        button = h.item(h.get("PlayButtons"), s)
        z = h.op("Subtract_DoubleDouble", A=h.get("ButtonZ"), B=h.op("SelectFloat", A=c["pressDepth"], B=0.0, bPickA=on))
        here = h.pure("Actor:K2_GetActorLocation", button)
        bx, by, _ = (pp.out(h.node_of("KismetMathLibrary:BreakVector", InVec=here), k) for k in ("X", "Y", "Z"))
        h.run("Actor:K2_SetActorLocation", button, NewLocation=h.op("MakeVector", X=bx, Y=by, Z=z), bSweep=False, bTeleport=True)
        face(h, h.item(h.get("PlayFaces"), s), on, h.item(h.get("OffMaterials"), s))
    put(g, g.get("MasterText"), net.join(g, ["− ", T["master"], " ", i2s(g, g.get("Volume")), " +"], ""))
    k = c["knob"]
    turned = g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Volume")), B=float(k["turn"])), B=float(c["steps"]))
    g.run("Actor:K2_SetActorRotation", g.get("MasterPointer"), NewRotation=g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.op("Subtract_DoubleDouble", A=float(k["from"]), B=turned)),
          bTeleportPhysics=True)
    put(g, g.get("ShuffleText"), g.op("SelectString", A=T["shuffleOn"], B=T["shuffleOff"], bPickA=g.get("Shuffle")))
    x = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=0.5, B=g.get("Cross")), B=c["crossSpan"])
    g.run("Actor:K2_SetActorLocation", g.get("CrossHandle"), NewLocation=g.op("Add_VectorVector", A=origin, B=g.op("MakeVector", X=x, Y=c["crossZ"], Z=1.25)),
          bSweep=False, bTeleport=True)
    here = g.pure("Actor:K2_GetActorLocation", g.get("ShuffleButton"))
    bx, by, _ = (pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=here), k) for k in ("X", "Y", "Z"))
    z = g.op("Subtract_DoubleDouble", A=g.get("ButtonZ"), B=g.op("SelectFloat", A=c["pressDepth"], B=0.0, bPickA=g.get("Shuffle")))
    g.run("Actor:K2_SetActorLocation", g.get("ShuffleButton"), NewLocation=g.op("MakeVector", X=bx, Y=by, Z=z), bSweep=False, bTeleport=True)
    face(g, g.get("ShuffleFace"), g.get("Shuffle"), g.item(g.get("OffMaterials"), 2))

    # #3026: DANSA lit and pressed while anybody dances (danceActive)
    here = g.pure("Actor:K2_GetActorLocation", g.get(ME_DANCE))
    bx, by, _ = (pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=here), k) for k in ("X", "Y", "Z"))
    z = g.op("Subtract_DoubleDouble", A=g.get("ButtonZ"), B=g.op("SelectFloat", A=c["pressDepth"], B=0.0, bPickA=g.get("DanceLit")))
    g.run("Actor:K2_SetActorLocation", g.get(ME_DANCE), NewLocation=g.op("MakeVector", X=bx, Y=by, Z=z), bSweep=False, bTeleport=True)
    face(g, g.get("DanceFace"), g.get("DanceLit"), g.item(g.get("OffMaterials"), 3))

    g, _ = pp.function(bp, "Refresh")
    g.run(ME + "Sync")
    g.run(ME + "Draw")


def room_graphs(bp, c):
    """The launcher's `dj` row (SharedDj.cs): a new revision is the room's booth now."""
    g, p = pp.function(bp, "ApplyRow", [("Fields", STRINGS)])
    f = p["Fields"]
    now = local_value(g, "Now", pp.REAL, g.pure(ME + "Ms", result="Ms"))
    g.set("Mode", to_int(g, g.item(f, 2)))
    for s in (0, 1):
        aset(g, "Ix", s, to_int(g, g.item(f, 3 + s)))
        aset(g, "On", s, string_eq(g, g.item(f, 5 + s), "1"))
        aset(g, "Pos", s, to_real(g, g.item(f, 7 + s)))
        aset(g, "At", s, g.op("Subtract_DoubleDouble", A=now, B=to_real(g, g.item(f, 7 + s))))
        aset(g, "Gain", s, to_real(g, g.item(f, 9 + s)))
    g.set("Cross", to_real(g, g.item(f, 11)))
    g.set("Shuffle", string_eq(g, g.item(f, 13), "1"))
    g.set("Applied", g.op("Add_IntInt", A=g.get("Applied"), B=1))
    keep = g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(f, 12), B="-1"))
    g.set("Volume", to_int(g, g.item(f, 12)))
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(keep, pp.inp(merge, "execute"))
    g.run(ME + "Refresh")

    g, _ = pp.function(bp, "ReadRoom")
    t = transport(g)
    off = g.fork(g.branch(online(g, t)), g.y + 500)
    off.branch(off.get("Shared"))
    off.set("Shared", False)
    off.set("LastPacket", "")
    packet = local_value(g, "Packet", pp.STRING, g.pure("KismetStringTableLibrary:GetTableEntrySourceString",
                                                         TableId=g.get("PeerTableId", NET, t), Key="Shared"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    g.set("LastPacket", packet)
    local(g, "Seen", pp.BOOL, "false")
    rows = local_value(g, "Rows", STRINGS, split(g, packet, "\n"))
    row, _, done = g.loop(rows)
    fields = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    g.branch(g.op("BooleanAND", A=g.pure(S + "StartsWith", SourceString=row, InPrefix="dj\t"),
                  B=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=FIELDS)))
    lset(g, "Seen", True)
    g.set("Shared", True)
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(fields, 1), B=g.get("Rev")))
    g.set("Rev", g.item(fields, 1))
    g.run(ME + "ApplyRow", Fields=fields)
    d = g.fork(done, g.y + 900)
    d.branch(d.op("Not_PreBool", A=lget(d, "Seen")))
    d.set("Shared", False)


def input_graph(bp):
    """←/→ on an aimed control (djinput.js key), one step per press."""
    g, _ = pp.function(bp, "Arrows")
    pc = inputs.controller(g)
    g.branch(inputs.valid(g, pc))
    for key, held, step in (("Left", "LeftHeld", -1), ("Right", "RightHeld", 1)):
        h = side(g)
        down = local_value(h, key + "Down", pp.BOOL, h.pure("PlayerController:IsInputKeyDown", target=pc, Key=key))
        # (kept before `held` changes: a pure node is evaluated again where it is read)
        rising = local_value(h, key + "Rising", pp.BOOL, h.op("BooleanAND", A=down, B=h.op("Not_PreBool", A=h.get(held))))
        h.set(held, down)
        h.branch(rising)
        aimed = h.node_of(ME + "Aim")
        index = local_value(h, key + "Index", pp.INT, pp.out(aimed, "Index"))
        h.branch(h.op("GreaterEqual_IntInt", A=index, B=0))
        h.run(ME + "Adjust", Index=index, Dir=step)


def spin_graph(bp):
    """#3026: Spin(DeltaSeconds): a playing deck's record turns (src/playroom.js updateTurntables: isDeckSpinning is the
    deck's `on`); the web's +y turn is Unreal's -yaw (the export mirrors z into Y)."""
    g, p = pp.function(bp, "Spin", [("DeltaSeconds", pp.REAL)])
    for s in (0, 1):
        h = side(g)
        h.branch(h.item(h.get("On"), s))
        platter = h.item(h.get("Platters"), s)
        h.branch(h.pure(K + "IsValid", Object=platter))
        angle = fmod(h, h.op("Add_DoubleDouble", A=h.item(h.get("PlatterAngle"), s),
                             B=h.op("Multiply_DoubleDouble", A=p["DeltaSeconds"], B=SPIN)), 360.0)
        aset(h, "PlatterAngle", s, angle)
        h.run("Actor:K2_SetActorRotation", platter, NewRotation=h.op("MakeRotator", Roll=0.0, Pitch=0.0,
                                                                     Yaw=h.op("Multiply_DoubleDouble", A=angle, B=-1.0)),
              bTeleportPhysics=True)


def use_event_graph(bp):
    """E on a control: the stock interactable's change event (as the billiards)."""
    BP.compile_blueprint(bp)
    event = "OnInteractableChanged"
    if event in [str(name) for name in BP.list_graph_names(bp)]:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, event)
        graph.remove_nodes([n for n in graph.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
    else:
        graph = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    ident, source = pp.out(entry, "Id"), pp.out(entry, "Source")
    g.branch(g.pure(K + "IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextUseAt")))
    g.set("NextUseAt", g.op("Add_DoubleDouble", A=now, B=USE_INTERVAL))
    index = local_value(g, "Index", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("CtlId"),
                                                    ItemToFind=g.pure(S + "Replace", SourceString=ident, From="dj-", To=""), result="ReturnValue"))
    g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
    aimed = g.node_of(ME + "Aim")
    exact = g.op("EqualEqual_IntInt", A=pp.out(aimed, "Index"), B=index)
    point = g.op("SelectVector", A=pp.out(aimed, "Point"), B=g.item(g.get("CtlAt"), index), bPickA=exact)
    g.run(ME + "Use", Index=index, Point=point)


def make_controller(c):
    parent = u.load_class(None, pp.class_path(LISTENER))
    if not parent:
        raise RuntimeError("The stock interaction listener is required")
    signature = hashlib.sha256(CONTRACT_FILE.read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    for module in (Path(__file__), Path(pp.__file__), Path(inputs.__file__), Path(dj_dance.__file__)):
        signature.update(module.read_bytes().replace(b"\r\n", b"\n"))
    signature = signature.hexdigest()
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == signature:
        return existing.generated_class(), signature, False
    if existing:
        # rebuilt in place: deleting a Blueprint the saved level holds instances of crashes the editor (as the billiards)
        names = [str(name) for name in BP.list_graph_names(existing)]
        for name in ("EventGraph", "OnInteractableChanged"):
            if name in names:
                editor = pp.GRAPH.get_graph_editor_by_name(existing, name)
                editor.remove_nodes([n for n in editor.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "OnInteractableChanged", "UserConstructionScript"):
                BP.remove_function_graph(existing, name)
    bp = existing or BP.create_blueprint_asset_with_parent(ACTOR, parent)
    if not bp:
        raise RuntimeError("Could not create " + ACTOR)
    wanted = variables()
    pp.variables(bp, wanted)
    for name in wanted:  # (the PIE test reads and drives the booth through the instance)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    level_graphs(bp, c)
    apply_graph(bp, c)
    audio_graphs(bp, c)
    draw_graph(bp, c)
    act_graph(bp, c)
    dj_dance.build(bp, c, ME)
    use_graphs(bp, c)
    room_graphs(bp, c)
    input_graph(bp)
    spin_graph(bp)
    use_event_graph(bp)
    g = pp.events(bp)
    pp.event(g, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(A + "Array_Resize", TargetArray=g.get("Voices"), Size=8)
    g.run(ME + "Draw")
    tick = pp.event(g, bp, "Event Tick", "ReceiveTick", 600)
    g.run(ME + "ReadRoom")
    g.run(ME + "Frame")
    g.run(ME + "Arrows")
    g.run(ME + "Spin", DeltaSeconds=pp.out(tick, "DeltaSeconds"))
    g.run(ME + "StepDance", Delta=pp.out(tick, "DeltaSeconds"))
    pp.event(g, bp, "Event EndPlay", "ReceiveEndPlay", 1200)
    g.run(ME + "StopDeck", Side=0)
    g.run(ME + "StopDeck", Side=1)
    pp.compiled(bp)
    # (the stock listener does not tick: the booth reads the room, loops its decks and reads ←/→ every frame)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    ASSETS.set_metadata_tag(bp, FLAG, signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + ACTOR)
    return bp.generated_class(), signature, True


# --- assets and the level -----------------------------------------------------------------------------------------------

def waves(c):
    """Every track's SoundWave here (the .ogg, CC BY 4.0), in the Musik class and the booth's own submix SM_LundenDj."""
    submix = ensure_asset(SUBMIX, u.SoundSubmix, u.SoundSubmixFactory())
    save(submix)
    music = u.load_asset(MUSIC_CLASS)
    if not music:
        raise RuntimeError("Build the audio classes first (build_audio.py: SC_LundenMusic)")
    found = []
    for t in c["tracks"]:
        name = "SW_" + t["basename"].replace("-", "_")
        # #3026: the twelve tracks the Sonos channels also play get their own SoundWave here too: a wave has one submix,
        # and Sonos's (SM_LundenSonos, recorded alone by test_sonos.py) must not carry the booth
        ogg, path = REPO / t["file"], f"{FOLDER}/{name}"
        wave = u.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not wave or ASSETS.get_metadata_tag(wave, "Lunden.Source") != digest(ogg):
            task = u.AssetImportTask()
            for key, value in (("filename", str(ogg)), ("destination_path", FOLDER), ("destination_name", name),
                               ("automated", True), ("replace_existing", True), ("save", False)):
                task.set_editor_property(key, value)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            wave = u.load_asset(path)
            if not isinstance(wave, u.SoundWave):
                raise RuntimeError(f"Could not import {ogg}")
            ASSETS.set_metadata_tag(wave, "Lunden.Source", digest(ogg))
            wave.set_editor_property("sound_class_object", music)
            wave.set_editor_property("sound_submix_object", submix)
            wave.set_editor_property("looping", False)
            wave.set_editor_property("virtualization_mode", u.VirtualizationMode.PLAY_WHEN_SILENT)
            save(wave)
        found.append(wave)
    return found


def attenuation(c):
    """routeMix's PannerNode: inverse distance, refDistance PLAYROOM.speakers.ref, rolloff .rolloff (build_sonos.attenuation)."""
    ref, rolloff = c["speakers"]["ref"], c["speakers"]["rolloff"]
    att = ensure_asset(ATTENUATION, u.SoundAttenuation, u.SoundAttenuationFactory())
    settings = att.get_editor_property("attenuation")
    numerator = 100.0 * ref / rolloff
    for name, value in {"spatialize": True, "distance_algorithm": u.AttenuationDistanceModel.INVERSE,
                        "attenuation_shape_extents": u.Vector(max(0.0, 100.0 * ref - numerator), 0, 0),
                        "falloff_distance": numerator / 0.02, "enable_occlusion": False}.items():
        settings.set_editor_property(name, value)
    att.set_editor_property("attenuation", settings)
    save(att)


def flat():
    """TextRender lying on the panel, read from the DJ's side (north): its face up, reading towards west (the web's -x)."""
    return u.MathLibrary.make_rot_from_xz(u.Vector(0, 0, 1), u.Vector(0, 1, 0))


def label(actors, at, size, words, colour, name):
    """`size`: world size in cm."""
    actor = actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(*at), flat())
    actor.set_actor_label("DJ " + name)
    actor.tags = [u.Name(TAG)]
    comp = actor.get_component_by_class(u.TextRenderComponent)
    rgb = colour if isinstance(colour, tuple) else ((colour >> 16) & 255, (colour >> 8) & 255, colour & 255)
    comp.set_editor_properties({"world_size": size, "text_render_color": u.Color(b=rgb[2], g=rgb[1], r=rgb[0], a=255),
                                "horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER})
    sign_font.use(comp)
    comp.set_editor_property("text", words)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    return comp


def block(actors, cube, centre, size, colour, name):
    actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*centre))
    actor.set_actor_label("DJ " + name)
    actor.tags = [u.Name(TAG)]
    comp = actor.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(cube)
    comp.set_material(0, material(colour))
    comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("cast_shadow", False)
    actor.set_actor_scale3d(u.Vector(size[0] / 100, size[1] / 100, size[2] / 100))
    return actor


def install(actors, c, cls, door, wave_list):
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG) and not actors.destroy_actor(actor):
            raise RuntimeError("Could not replace the previous DJ booth")
    speakers = [a for a in actors.get_all_level_actors() if a.actor_has_tag("clubhouse:djSpeaker")]
    if len(speakers) != 4:
        raise RuntimeError(f"Build the clubhouse first: expected its four DJ speakers, found {len(speakers)}")
    speaker_at = [a.get_actor_bounds(False)[0] for a in speakers]
    ox, oy, oz = c["origin"]
    at = lambda x, y, z=0.0: (ox + x, oy + y, oz + z)  # noqa: E731  (the panel's frame: X = web x, Y = web z, cm)
    cube = ASSETS.load_asset("/Engine/BasicShapes/Cube")
    h, press, lift = c["buttonHeight"], c["pressDepth"], LIFT
    T = c["texts"]
    # the buttons (PlayroomDJ button(): their colours) and the faders' handles
    colours = {"play0": 0xa5323c, "play1": 0x2868ad, "stop": 0x993334, "dance": c["dance"]["color"]}
    buttons = {}
    for ctl in c["controls"]:
        if ctl["size"] == [10, 6.5]:
            x, y = ctl["at"]
            edge = 2 * c["bezel"]
            block(actors, cube, at(x, y, c["bezel"] / 2), (10 + edge, 6.5 + edge, c["bezel"]), 0x22262b, ctl["id"] + " bezel")
            buttons[ctl["id"]] = block(actors, cube, at(x, y, h / 2), (10, 6.5, h), colours.get(ctl["id"], 0x777777), ctl["id"] + " button")
    for s in (0, 1):
        x = c["deckX"][s]
        block(actors, cube, at(x, c["displayZ"], 0.05), (34, 6.6, 0.1), 0x101d23, f"display {s}")
        block(actors, cube, at(c["faderX"][s], c["faderZ"], 0.4), (1.8, c["faderSpan"], 0.8), 0x080a0d, f"fader {s} slot")
    block(actors, cube, at(0, c["crossZ"], 0.4), (c["crossSpan"], 1.8, 0.8), 0x080a0d, "crossfader slot")
    handles = [block(actors, cube, at(c["faderX"][s], c["faderZ"], 1.25), (5.5, 2.8, 2.5), 0xe6e7e9, f"gain {s} handle") for s in (0, 1)]
    cross = block(actors, cube, at(0, c["crossZ"], 1.25), (3.5, 6, 2.5), 0xe6e7e9, "crossfader handle")
    # #3026: the tonearms (src/playroom.js: base and arm in the steel colour, static as on the web) and each deck's turning
    # record: the web's white cue stripe, the label's white dot and the spindle on a pivot over the export's plain vinyl
    cylinder = ASSETS.load_asset("/Engine/BasicShapes/Cylinder")
    # #3027: the master knob and its marker, which Draw turns with the volume
    k = c["knob"]
    block(actors, cylinder, at(*k["at"], (k["low"] + k["high"]) / 2), (k["diameter"], k["diameter"], k["high"] - k["low"]), 0x30343a, "master knob")
    pointer = block(actors, cube, at(*k["at"], k["pointerZ"]), k["pointer"], 0xe6e7e9, "master pointer")
    platters = []
    for s in (0, 1):
        x = c["deckX"][s]
        block(actors, cube, at(x + 13.5, -12, 1.0), (3, 4, 2.0), 0x8b9099, f"tonearm {s} base")
        block(actors, cube, at(x + 7.5, -8, 1.9), (11, 8, 0.4), 0x8b9099, f"tonearm {s} arm")
        pivot = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*at(x, 0, VINYL_TOP)))
        pivot.set_actor_label(f"DJ record {s}")
        pivot.tags = [u.Name(TAG), u.Name("dj:record")]
        pivot.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        keep = u.AttachmentRule.KEEP_WORLD
        parts = [block(actors, cube, at(x, 8, VINYL_TOP + .15), (1.4, 7, .3), 0xffffff, f"record {s} cue stripe"),
                 block(actors, cylinder, at(x, -3.2, LABEL_TOP + .15), (1.8, 1.8, .3), 0xffffff, f"record {s} label dot"),
                 block(actors, cylinder, at(x, 0, VINYL_TOP + .5), (2, 2, 1.0), 0xdcdcdc, f"record {s} spindle")]
        for part in parts:
            part.attach_to_actor(pivot, "", keep, keep, keep, False)
        platters.append(pivot)
    # the labels (PlayroomDJ.update's atlas, sizes in its pixels; #3027)
    titles, artists, plays, gains = [], [], [], []
    px = c["pixel"] * TEXT
    for s in (0, 1):
        x, name = c["deckX"][s], T["deckNames"][s]
        titles.append(label(actors, at(x, c["displayZ"] - 1.0, 0.1 + lift), px * 18, "", 0x91ebd4, f"title {s}"))
        artists.append(label(actors, at(x, c["displayZ"] + 1.5, 0.1 + lift), px * 12, "", 0xa7c7c3, f"artist {s}"))
        plays.append(label(actors, at(x, c["playZ"], h + lift), px * 15, T["play"], 0xedf0f5, f"play {s} label"))
        # the web's ◀ and ▶: the sign font has no triangles, so each is a flattened cone pointing along the panel (the DJ reads towards -x)
        for name_, side_ in (("previous", 1), ("next", -1)):
            size = .77 * 18 * c["pixel"]
            arrow = block(actors, ASSETS.load_asset("/Engine/BasicShapes/Cone"), at(x + 13 * side_, c["playZ"], h + .05), (.1, size, size), 0xedf0f5, f"{name_} {s} arrow")
            arrow.set_actor_rotation(u.Rotator(roll=0, pitch=-90 * side_, yaw=0), False)
        label(actors, at(x + (-22 if s else 22), 0, lift), px * 23, name, 0x81b9ff if s else 0xff9d9d, f"deck {name}")
        label(actors, at(c["faderX"][s], -13, lift), px * 13, name + T["volume"], 0xedf0f5, f"{name} volume label")
        gains.append(label(actors, at(c["faderX"][s], 10.5, lift), px * 12, "100%", 0xedf0f5, f"gain {s} label"))
    label(actors, at(0, c["crossLabelZ"], lift), px * 12, T["cross"], 0xedf0f5, "crossfader label")
    master = label(actors, at(*c["master"], h + lift), px * 10, "", 0xedf0f5, "master label")
    label(actors, at(*c["stop"], h + lift), px * 13, T["stop"], 0xedf0f5, "stop label")
    shuffle = label(actors, at(*c["shuffle"], h + lift), px * 12, T["shuffleOff"], 0xedf0f5, "shuffle label")
    label(actors, at(*next(x["at"] for x in c["controls"] if x["id"] == "dance"), h + lift), px * 12, T["dance"], 0xedf0f5, "dance label")
    # the E targets and their picks (C.pickHeight 2.5 cm over the panel)
    for ctl in c["controls"]:
        x, y = ctl["at"]
        centre = at(x, y, 1.25)
        button = interactable(actors, door, "dj-" + ctl["id"], KIND_BUTTON, centre, yaw(0), TargetOpen=False,
                              OpenLocation=u.Vector(*centre), ClosedLocation=u.Vector(*centre), OpenRotation=yaw(0), ClosedRotation=yaw(0))
        button.tags = [*button.tags, u.Name(TAG)]
        proxy = visibility_pick(actors, button, "DJ " + ctl["id"] + " use", "dj:pick:" + ctl["id"], centre,
                                [ctl["size"][0] / 2, ctl["size"][1] / 2, 1.25], yaw(0))
        proxy.tags = [*proxy.tags, u.Name(TAG)]
    booth = actors.spawn_actor_from_class(cls, u.Vector(ox, oy, oz))
    booth.set_actor_label("DJ booth")
    booth.tags = [u.Name(TAG), u.Name("dj:booth")]
    booth.set_editor_properties({
        "Waves": wave_list, "Durations": [float(w.get_editor_property("duration")) for w in wave_list],
        "Titles": [t["title"] for t in c["tracks"]], "Artists": [t["artist"] for t in c["tracks"]],
        "SpeakerAt": speaker_at, "Origin": u.Vector(ox, oy, oz),
        "Ix": [0, 1], "On": [False, False], "Pos": [0.0, 0.0], "At": [0.0, 0.0], "Gain": [1.0, 1.0], "Cross": 0.0,
        "Volume": int(c["start"]), "Shuffle": False, "PlayIx": [-1, -1], "DeckStarted": [0.0, 0.0], "RoomLevel": 1.0,
        "CtlId": [x["id"] for x in c["controls"]], "CtlKind": [x["kind"] for x in c["controls"]],
        "CtlS": [x["s"] for x in c["controls"]], "CtlDir": [x.get("dir", 1) for x in c["controls"]],
        "CtlAt": [u.Vector(*at(*x["at"], 1.25)) for x in c["controls"]],
        "TitleText": titles, "ArtistText": artists, "PlayText": plays, "GainText": gains, "MasterText": master, "MasterPointer": pointer, "ShuffleText": shuffle,
        "CrossHandle": cross, "GainHandles": handles, "PlayButtons": [buttons["play0"], buttons["play1"]],
        "ShuffleButton": buttons["shuffle"], "ButtonZ": oz + h / 2,
        "PlayFaces": [buttons[k].static_mesh_component for k in ("play0", "play1")], "ShuffleFace": buttons["shuffle"].static_mesh_component,
        "OffMaterials": [buttons[k].static_mesh_component.get_material(0) for k in ("play0", "play1", "shuffle", "dance")],
        "LitMaterial": material(c["activeColor"], lit=False),
        "Platters": platters, "PlatterAngle": [0.0, 0.0],
        ME_DANCE: buttons["dance"], "DanceFace": buttons["dance"].static_mesh_component,
    })


def validate(actors, c, cls):
    live = actors.get_all_level_actors()
    booths = [a for a in live if a.actor_has_tag("dj:booth")]
    picks = [a for a in live if any(str(t).startswith("dj:pick:") for t in a.tags)]
    if len(booths) != 1 or booths[0].get_class() != cls or len(picks) != len(c["controls"]):
        raise RuntimeError(f"Expected one DJ booth and {len(c['controls'])} picks, found {len(booths)} and {len(picks)}")
    if len([p for p in booths[0].get_editor_property("Platters") if p and len(p.get_attached_actors()) == 3]) != 2:
        raise RuntimeError("The DJ booth needs both decks' turning records (#3026)")
    if len(booths[0].get_editor_property("Waves")) != len(c["tracks"]) or len(booths[0].get_editor_property("SpeakerAt")) != 4:
        raise RuntimeError("The DJ booth differs from the contract")
    u.log(f"LUNDEN_DJ_OK tracks={len(c['tracks'])} controls={len(c['controls'])} speakers=4")


def build(check):
    c = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    door = u.load_class(None, pp.class_path(DOOR))
    if not world or not door:
        raise RuntimeError("The clubhouse's Interaction level is required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if check:
        cls = u.load_class(None, pp.class_path(ACTOR))
        bp = ASSETS.load_asset(ACTOR) if cls else None
        if not bp:
            raise RuntimeError("The DJ booth is missing: run build_dj.py")
        validate(actors, c, cls)
        return
    wave_list = waves(c)
    attenuation(c)
    cls, _, _ = make_controller(c)
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    install(actors, c, cls, door, wave_list)
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save the DJ booth in the Interaction level")
    validate(actors, c, cls)


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
