"""#2996: the BIO reactions (src/main.js doReact / onSelfReact / ghosts.onReact, src/ghosts.js react / startReact,
cloudflare/players.js { t: 'rx', k }) on BPC_LundenSharedRoom, built by build_network_shared.py:

- InBio() -> In: the pawn stands inside the BIO (src/main.js bioHere: BP_LundenCinema's RoomCentre / RoomExtent, the box
  its posters' visit uses); the cinema actor is looked up at most every 2 s until found.
- ReadReactKeys(): every frame from ReadMenuKeys (BPC_LundenHand's tick): in the BIO, REACT.kinds' keys (Y cry, U laugh,
  I scream) run SendReact; on entering the BIO the HUD says which key does what (the web's reaction buttons, #1639).
  #3210: the gamepad sends them too (PAD_REACT: left stick click cry, Y laugh, right stick click scream; *guess*, the
  web has no gamepad; the three were unused by every other feature), and the HUD line names those buttons instead while
  the pad was used last (PadActive, pad_input.py).
- SendReact(Kind) -> Sent: at most one every REACT.every s (src/ghosts.js react): the kind goes out as its index
  ("shared\\trx\\t<k>", unreal/Launcher/SharedRoom.cs; the room passes it on only from the BIO and to the players within
  PLAYERS.soundRange), our mirror image and first-person body play it (BP_LundenMirror.StartOwnReact) and our own line
  shows in the chat, as the web says it in our speech bubble (src/main.js onSelfReact).
- ReadReact(Fields): the launcher's row "rx", sender, kind: the sender's figure plays the reaction
  (BPC_LundenNetworkPeers.ReactPeer) and says its line (chat and mouth, src/main.js ghosts.onReact).
- #3210: the line's voice (greet.say's speech synthesis): both our own and another player's line play the kind's baked
  wave (ReactVoices, tools/unreal-engine/voice/react-<id>.wav from bake-react-voice.ps1: Windows' Swedish voice at the
  web's pitch and rate) as a 2D sound in the Effects class, as the browser speaks it without a position.
The reaction camera is BP_LundenMirror's (#3210). Values: tools/unreal-engine/avatar-social.json `react`.
"""
import hashlib
import json
from pathlib import Path

import unreal as u

import pad_input
import player_parts as pp
import build_network as net
import say_hud
from build_network_peers import local_value, S, A, STRINGS

CINEMA = "/Game/Lunden/Generated/Cinema/BP_LundenCinema"  # build_cinema.py ACTOR
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror"
FUNCTIONS = ("InBio", "SendReact", "ReadReactKeys", "ReadReact", pad_input.FUNCTION)
# #3210: the gamepad's button per REACT.kinds id, and its name in the HUD line
PAD_REACT = {"cry": ("Gamepad_LeftThumbstick", "vänster spakklick"), "laugh": ("Gamepad_FaceButton_Top", "Y"),
             "scream": ("Gamepad_RightThumbstick", "höger spakklick")}
VARIABLES = {"ReactLines": STRINGS, "ReactKeys": STRINGS, "ReactEvery": pp.REAL, "ReactLast": pp.REAL, "ReactHint": pp.STRING,
             "ReactPadHint": pp.STRING,
             "ReactInBio": pp.BOOL, "ReactVoices": pp.BP.get_array_type(pp.BP.get_object_reference_type(u.SoundBase.static_class())), "ReactSearchAt": pp.REAL, "ReactsSent": pp.INT,
             "Cinema": pp.BP.get_object_reference_type(u.Actor.static_class())}


VOICE_DIR = "tools/unreal-engine/voice"  # bake-react-voice.ps1
VOICE_FOLDER = "/Game/Lunden/Network/Shared"
VOICE_TAG = "Lunden.ReactVoice"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"  # build_audio.py


def voice_files(social, root):
    """#3210: the baked waves in REACT.kinds order; fails when the bake no longer matches avatar-social.json's lines, pitch
    and rate or a wave's hash (run bake-react-voice.ps1 again)."""
    folder = Path(root) / VOICE_DIR
    manifest = json.loads((folder / "react-voice.json").read_text(encoding="utf-8-sig"))
    baked = {k["id"]: k for k in manifest["kinds"]}
    files = []
    for k in social["react"]["kinds"]:
        b = baked.get(k["id"])
        if not b or b["line"] != k["line"] or abs(b["pitch"] - k["voice"]["pitch"]) > 1e-6 or abs(b["rate"] - k["voice"]["rate"]) > 1e-6:
            raise RuntimeError(f"The reaction voice for {k['id']} is not baked from avatar-social.json: run tools/unreal-engine/bake-react-voice.ps1")
        wav = folder / b["file"]
        if hashlib.sha256(wav.read_bytes()).hexdigest() != b["sha256"]:
            raise RuntimeError(f"{wav} does not match react-voice.json: run tools/unreal-engine/bake-react-voice.ps1")
        files.append((k["id"], wav))
    return files


def voice_spec(social, root):
    return hashlib.sha256(b"".join(w.read_bytes() for _, w in voice_files(social, root))
                          + Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def build_voices(social, root, check=False):
    """#3210: SW_LundenReactVoice<Id> per kind (2D, Effects class); unchanged waves (Lunden.ReactVoice) save nothing."""
    assets = pp.ASSETS
    stamp = voice_spec(social, root)
    sounds = []
    for kind, wav in voice_files(social, root):
        path = f"{VOICE_FOLDER}/SW_LundenReactVoice{kind.capitalize()}"
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, VOICE_TAG) != stamp:
            if check:
                raise RuntimeError("The reaction voices need rebuilding (build_network_shared.py)")
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": VOICE_FOLDER, "destination_name": path.rsplit("/", 1)[1],
                         "automated": True, "replace_existing": True, "save": False}.items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", False)
            sound.set_editor_property("sound_class_object", assets.load_asset(EFFECTS))
            assets.set_metadata_tag(sound, VOICE_TAG, stamp)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + path)
        sounds.append(sound)
    return sounds


def defaults(social):
    r = social["react"]
    return {"ReactLines": [k["line"] for k in r["kinds"]], "ReactKeys": [k["key"] for k in r["kinds"]],
            "ReactEvery": float(r["every"]), "ReactLast": -1.0e6, "ReactSearchAt": -1.0e6,
            "ReactHint": " · ".join(f"{k['label']} ({k['key']})" for k in r["kinds"]),
            "ReactPadHint": " · ".join(f"{k['label']} ({PAD_REACT[k['id']][1]})" for k in r["kinds"])}


def _side(g, y):
    """A side chain from a Sequence's first output (shared_social.side); `g` goes on from the second."""
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out=None)
    g.exec = pp.out(seq, "then_1")
    return g.fork(pp.out(seq, "then_0"), y)


def _peers(g):
    return net.component(g, g.pure("ActorComponent:GetOwner"), net.PEERS)


def build(bp, me, social):
    kinds = social["react"]["kinds"]
    cinema_class = u.load_class(None, pp.class_path(CINEMA))

    pad_input.add_pad_active(bp)  # #3210: PadActive(), for the HUD line's words

    # InBio() -> In
    g, _ = pp.function(bp, "InBio", outputs=[("In", pp.BOOL)])
    now = g.pure("GameplayStatics:GetTimeSeconds")
    lost = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.pure(net.K + "IsValid", Object=g.get("Cinema"))),
                B=g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("ReactSearchAt")), B=2.0))
    r = g.fork(g.branch(g.op("Not_PreBool", A=lost)), g.y + 300)  # (r: the search, then on as g)
    r.set("ReactSearchAt", r.pure("GameplayStatics:GetTimeSeconds"))
    r.set("Cinema", r.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CINEMA)))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out=None)
    pp.link(r.exec, pp.inp(join, "execute"))
    g.exec = pp.out(join, "then_0")
    missing = g.branch(g.pure(net.K + "IsValid", Object=g.get("Cinema")))
    g.fork(missing, g.y + 600).ret(In=False)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    no_pawn = g.branch(g.pure(net.K + "IsValid", Object=pawn))
    g.fork(no_pawn, g.y + 800).ret(In=False)
    typed = g.cast(g.get("Cinema"), ["CastToActor"], u.Actor.static_class(), cinema_class)
    g.ret(In=g.op("IsPointInBox", Point=g.pure("Actor:K2_GetActorLocation", target=pawn),
                  BoxOrigin=g.get("RoomCentre", pp.class_path(CINEMA), typed), BoxExtent=g.get("RoomExtent", pp.class_path(CINEMA), typed)))

    # SendReact(Kind) -> Sent
    g, p = pp.function(bp, "SendReact", [("Kind", pp.INT)], [("Sent", pp.BOOL)])
    valid = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=p["Kind"], B=0), B=g.op("Less_IntInt", A=p["Kind"], B=len(kinds)))
    bad = g.branch(valid)
    g.fork(bad, g.y + 300).ret(Sent=False)
    soon = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"),
                                                                 B=g.get("ReactLast")), B=g.get("ReactEvery")))
    g.fork(soon, g.y + 500).ret(Sent=False)
    g.set("ReactLast", g.pure("GameplayStatics:GetTimeSeconds"))
    # (the web shows our own reaction whether the room hears it or not)
    g.run(me + "SendShared", Command=net.join(g, ["shared", "rx", g.pure(S + "Conv_IntToString", InInt=p["Kind"])], "\t"))
    g.set("ReactsSent", g.op("Add_IntInt", A=g.get("ReactsSent"), B=1))
    line = local_value(g, "Line", pp.STRING, g.item(g.get("ReactLines"), p["Kind"]))
    g.run(A + "Array_Add", TargetArray=g.get("ChatLines"), NewItem=net.join(g, [g.pure(me + "OwnName", result="Name"), ": ", line]))
    g.run("GameplayStatics:PlaySound2D", Sound=g.item(g.get("ReactVoices"), p["Kind"]))  # #3210: the line's voice
    mirror = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(MIRROR))
    none = g.branch(g.pure(net.K + "IsValid", Object=mirror))
    g.fork(none, g.y + 700).ret(Sent=True)
    typed = g.cast(mirror, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(MIRROR)))
    g.run(pp.class_path(MIRROR) + ":StartOwnReact", typed, Kind=p["Kind"])
    g.ret(Sent=True)

    # ReadReactKeys(): the BIO's keys and pad buttons; the hint once on each entry
    g, _ = pp.function(bp, "ReadReactKeys")
    inside = local_value(g, "In", pp.BOOL, g.pure(me + "InBio", result="In"))
    out_ = g.branch(inside)
    g.fork(out_, g.y + 300).set("ReactInBio", False)
    entered = g.fork(g.branch(g.get("ReactInBio")), g.y + 500)
    entered.set("ReactInBio", True)
    say_hud.notice(entered, pad_input.words(entered, me, entered.get("ReactHint"), entered.get("ReactPadHint")))
    for i, k in enumerate(kinds):
        r = _side(g, g.y + 700 + 200 * i)
        pc = r.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        pressed = r.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=k["key"])
        button = r.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=PAD_REACT[k["id"]][0])  # #3210
        r.branch(r.op("BooleanOR", A=pressed, B=button))
        r.pure(me + "SendReact", result="Sent", Kind=i)

    # ReadReact(Fields): seq, "rx", sender, kind (unreal/Launcher/SharedRoom.cs)
    g, p = pp.function(bp, "ReadReact", [("Fields", STRINGS)])
    f = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=4))
    g.branch(g.pure(S + "IsNumeric", SourceString=g.item(f, 3)))
    k = local_value(g, "Kind", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.item(f, 3)))
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=k, B=0), B=g.op("Less_IntInt", A=k, B=len(kinds))))
    sender = local_value(g, "From", pp.STRING, g.item(f, 2))
    named = g.node_of(pp.class_path(net.PEERS) + ":PeerName", _peers(g), Id=sender)
    g.branch(pp.out(named, "Found"))
    line = local_value(g, "Line", pp.STRING, g.item(g.get("ReactLines"), k))
    g.run(A + "Array_Add", TargetArray=g.get("ChatLines"), NewItem=net.join(g, [pp.out(named, "Name"), ": ", line]))
    g.run("GameplayStatics:PlaySound2D", Sound=g.item(g.get("ReactVoices"), k))  # #3210: the line's voice
    peers = _peers(g)
    g.run(pp.class_path(net.PEERS) + ":ReactPeer", peers, Id=sender, Kind=k)
    g.run(pp.class_path(net.PEERS) + ":TalkPeer", _peers(g), Id=sender, Text=line)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("ChatLines")), B=30))
    g.run(A + "Array_Remove", TargetArray=g.get("ChatLines"), IndexToRemove=0)
