"""Build the toaster (#2341; src/toaster.js, #401): out of its drawer, plugged in with its cord to a wall socket, a slice of
bread in it, the lever down, the glow, the hum and the pop.

    run-python.ps1 tools/unreal-engine/python/build_toaster.py [<measurements.json>] [--force | --check]

measurements.json interaction.toaster (export-toaster.js) carries the web's toaster at home in the drawer by the corner (body,
chrome ends, front label, lever, the slots' glow, the loose cord and plug), its held pose, the pick boxes of the lever / front
and the plug, the free wall sockets, the cord's numbers, the toast time and the web's texts. This builder copies the imported
l1007-toaster level to Generated/Kitchen/Level_l1007_toaster with one BP_LundenToaster actor. The toaster itself is a carry
item (toaster_hand.py): E takes it from the open drawer, puts it down and back.

  Use(Hit, HasHeld) -> Used   (BPC_LundenHand.TryUse, an empty hand)
      - the slice of bread in the hand (BP_LundenSandwich.InHand), E on the toaster: into the slot (a plain slice only:
        "Mackan har pålägg – rosta bara bröd", "Ställ fram brödrosten först", "Brödrosten rostar redan");
      - the plug: in to the nearest free socket within the cord's reach ("För långt från uttaget"), or out again;
      - the lever or the front: plugged in, down it goes ("Brödrosten är inte inkopplad"); while it toasts, E pops it early.
  Tick: after `seconds` it pops up with the "pling" and the bread is toasted (the web's rule: at least 3 s or 40 % of the
  time). A toaster taken into the hand is unplugged and stops. The cord, plugged in, runs as six straight pieces through the
  web's points (src/sockets.js cordToMouth).
Save: KitchenValues l1007.toaster.plug (and the sandwich's own .t / .tst, build_sandwich.py); the place is the hand's save.
Deviations: one slice (the Unreal sandwich is one), it pops up 3 cm above the slots (the web's stays out of sight inside), no
dial, the cord is straight between its points.
Build after build_sandwich.py and build_stats.py, before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import say_hud  # noqa: E402
import tracked_assets  # noqa: E402
import toaster_audio  # noqa: E402
from build_pilot_doors import attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_clubhouse import material  # noqa: E402
from build_stats import count_function  # noqa: E402

PATH = "/Game/Lunden/Kitchen/BP_LundenToaster"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_toaster"
SANDWICH = "/Game/Lunden/Kitchen/BP_LundenSandwich"
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, AL, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "GameplayStatics:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
SOUND = pp.BP.get_object_reference_type(u.SoundBase)
VOICE = pp.BP.get_object_reference_type(u.AudioComponent)
KEY = "l1007.toaster.plug"
TEXTS = ("unplugged", "far", "topped", "busy", "out")
FUNCTIONS = ("CountStat", "Refuse", "Seen", "IsOut", "InReach", "Save", "Segment", "Cord", "Plug", "Unplug", "Start", "Stop",
             "Use", "TickToaster")


def variables(sandwich):
    return {
        "Anchor": ACTOR, "Body": ACTOR, "LeverBox": ACTOR, "LabelBox": ACTOR, "PlugBox": ACTOR, "Lever": ACTOR, "Glow": ACTOR,
        "LooseCord": ACTOR, "PlugPart": ACTOR, "Segs": pp.array(ACTOR), "Sandwich": pp.BP.get_object_reference_type(sandwich),
        "Sockets": pp.array(pp.VEC), "Mouth": pp.VEC, "CordStart": pp.VEC, "CordBack": pp.VEC, "Reach": pp.REAL,
        "LayZ": pp.REAL, "WallX": pp.REAL, "Radius": pp.REAL, "PlugOut": pp.REAL, "Travel": pp.REAL, "Seconds": pp.REAL,
        "LeverHome": pp.VEC, "PlugHome": pp.VEC, "PlugHomeRot": pp.ROT, "Slot": pp.VEC, "Height": pp.REAL,
        "Plugged": pp.BOOL, "Toasting": pp.BOOL, "Left": pp.REAL, "Elapsed": pp.REAL, "LeverT": pp.REAL, "WantPlug": pp.BOOL,
        "WantUntil": pp.REAL, "Downs": pp.INT, "Pops": pp.INT, "LastRefusal": pp.STRING, "Profile": pp.STRING,
        "Loaded": pp.BOOL, "Texts": pp.array(pp.STRING), "SoundDown": SOUND, "SoundHum": SOUND, "SoundPop": SOUND,
        "SoundClick": SOUND, "Hum": VOICE,
    }


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def either(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanOR", A=first, B=other)
    return first


def same(g, a, b):
    return g.op("EqualEqual_ObjectObject", A=a, B=b)


def join(g, *pins):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def build_functions(bp, me, sandwich):
    sw = sandwich.get_path_name()
    count_function(bp)

    g, p = pp.function(bp, "Refuse", [("Index", pp.INT)])
    g.set("LastRefusal", g.item(g.get("Texts"), p["Index"]))
    g.run(K + "PrintString", InString=g.get("LastRefusal"), bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, g.get("LastRefusal"))

    # Seen(Part, Visible): the mesh's own visibility (the hand shows and hides the toaster's actors)
    g, p = pp.function(bp, "Seen", [("Part", ACTOR), ("Visible", pp.BOOL)])
    g.branch(valid(g, p["Part"]))
    mesh = g.cast(p["Part"], ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    g.run("SceneComponent:SetVisibility", target=g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", mesh),
          bNewVisibility=p["Visible"], bPropagateToChildren=False)

    # IsOut(): standing somewhere, neither in its drawer nor in the hand
    g, _ = pp.function(bp, "IsOut", [], [("Yes", pp.BOOL)], pure=True)
    g.ret(Yes=g.op("Not_PreBool", A=valid(g, g.pure("Actor:GetAttachParentActor", target=g.get("Anchor")))))

    # InReach() -> Yes, Spot: the free socket nearest where the cord leaves its back, within the cord's length
    g, _ = pp.function(bp, "InReach", [], [("Yes", pp.BOOL), ("Spot", pp.VEC)])
    start = g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Anchor")), Location=g.get("CordStart"))
    g.set("Mouth", g.item(g.get("Sockets"), 0))
    socket, _, done = g.loop(g.get("Sockets"))
    g.branch(g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=socket, V2=start),
                  B=g.op("Vector_Distance", V1=g.get("Mouth"), V2=start)))
    g.set("Mouth", socket)
    g.exec = done
    g.ret(Yes=g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=g.get("Mouth"), V2=start), B=g.get("Reach")),
          Spot=g.get("Mouth"))

    g, _ = pp.function(bp, "Save")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    g.run(MAP + "Map_Add", TargetMap=g.get("KitchenValues", SAVE, saved), Key=KEY,
          Value=g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("Plugged")))
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # Segment(Index, From, To): one straight piece of the cord (an engine cylinder, 100 cm long and wide)
    g, p = pp.function(bp, "Segment", [("Index", pp.INT), ("From", pp.VEC), ("To", pp.VEC)])
    seg = g.item(g.get("Segs"), p["Index"])
    run = g.op("Subtract_VectorVector", A=p["To"], B=p["From"])
    g.run("Actor:K2_SetActorLocationAndRotation", target=seg, NewLocation=g.op("VLerp", A=p["From"], B=p["To"], Alpha=0.5),
          NewRotation=g.op("MakeRotFromZ", Z=run), bSweep=False, bTeleport=True)
    thick = g.op("Divide_DoubleDouble", A=g.get("Radius"), B=50.0)
    g.run("Actor:SetActorScale3D", target=seg, NewScale3D=g.op(
        "MakeVector", X=thick, Y=thick, Z=g.op("Divide_DoubleDouble", A=g.op("VSize", A=run), B=100.0)))
    g.run("Actor:SetActorHiddenInGame", target=seg, bNewHidden=False)

    # Cord(): from its back along the worktop to the wall and up the splashback into Mouth (src/sockets.js cordToMouth)
    g, _ = pp.function(bp, "Cord")
    frame = g.pure("Actor:GetTransform", target=g.get("Anchor"))
    a = g.op("TransformLocation", T=frame, Location=g.get("CordStart"))
    mouth = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("Mouth"))
    mx, my, mz = (pp.out(mouth, k) for k in "XYZ")
    lay, wx = g.get("LayZ"), g.get("WallX")

    def vec(x, y, z):
        return g.op("MakeVector", X=x, Y=y, Z=z)

    back = g.op("Subtract_VectorVector", A=g.op("TransformLocation", T=frame, Location=g.op(
        "Add_VectorVector", A=g.get("CordStart"), B=g.get("CordBack"))), B=a)
    b1 = g.op("Add_VectorVector", A=a, B=back)
    s1 = g.node_of("KismetMathLibrary:BreakVector", InVec=b1)
    ab = g.node_of("KismetMathLibrary:BreakVector", InVec=a)
    p1 = vec(pp.out(s1, "X"), pp.out(s1, "Y"), g.op("FMax", A=lay, B=g.op("Subtract_DoubleDouble", A=pp.out(ab, "Z"), B=1.0)))
    near = vec(g.op("Subtract_DoubleDouble", A=wx, B=2.0),
               g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=pp.out(s1, "Y"), B=my), B=0.5), lay)
    points = [a, p1, near, vec(wx, my, g.op("Add_DoubleDouble", A=lay, B=3.0)),
              vec(wx, my, g.op("Subtract_DoubleDouble", A=mz, B=12.0)),
              vec(g.op("Subtract_DoubleDouble", A=wx, B=0.4), my, g.op("Subtract_DoubleDouble", A=mz, B=3.5)),
              vec(g.op("Subtract_DoubleDouble", A=mx, B=3.0), my, mz)]
    for i in range(6):
        g.run(me + "Segment", Index=i, From=points[i], To=points[i + 1])
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("PlugPart"),
          NewLocation=vec(g.op("Subtract_DoubleDouble", A=mx, B=g.get("PlugOut")), my, mz),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=90), bSweep=False, bTeleport=True)
    g.run(me + "Seen", Part=g.get("LooseCord"), Visible=False)

    g, _ = pp.function(bp, "Plug")
    reach = g.node_of(me + "InReach")
    g.branch(pp.out(reach, "Yes"))
    g.set("Plugged", True)
    g.run(me + "Cord")
    g.run(me + "Save")

    g, _ = pp.function(bp, "Unplug")
    g.branch(g.get("Plugged"))
    g.set("Plugged", False)
    seg, _, done = g.loop(g.get("Segs"))
    g.run("Actor:SetActorHiddenInGame", target=seg, bNewHidden=True)
    g.exec = done
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("PlugPart"), NewRelativeLocation=g.get("PlugHome"), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("PlugPart"), NewRelativeRotation=g.get("PlugHomeRot"), bSweep=False, bTeleport=True)
    g.run(me + "Seen", Part=g.get("LooseCord"), Visible=True)
    g.run(G + "PlaySoundAtLocation", Sound=g.get("SoundClick"), Location=g.get("Mouth"))
    g.run(me + "Save")

    def where(h):
        return h.pure("Actor:K2_GetActorLocation", target=h.get("Anchor"))

    g, _ = pp.function(bp, "Start")
    g.set("Toasting", True)
    g.set("Elapsed", 0.0)
    g.set("Left", g.get("Seconds"))
    g.set("Downs", g.op("Add_IntInt", A=g.get("Downs"), B=1))
    g.run(G + "PlaySoundAtLocation", Sound=g.get("SoundDown"), Location=where(g))
    voice = g.node_of(G + "SpawnSoundAtLocation", Sound=g.get("SoundHum"), Location=where(g), bAutoDestroy=True)
    g.set("Hum", pp.out(voice, "ReturnValue"))
    g.run(me + "CountStat", Key="toaster", Amount=1)  # (src/main.js toaster.onToast)

    # Stop(Pop): the lever comes up; with a pop when done or stopped by hand, and the bread is toasted
    g, p = pp.function(bp, "Stop", [("Pop", pp.BOOL)])
    g.branch(g.get("Toasting"))
    g.set("Toasting", False)
    g.set("Left", 0.0)
    silent = g.branch(valid(g, g.get("Hum")))
    g.run("AudioComponent:Stop", target=g.get("Hum"))
    join(g, g.exec, silent)
    g.branch(p["Pop"])
    g.set("Pops", g.op("Add_IntInt", A=g.get("Pops"), B=1))
    g.run(G + "PlaySoundAtLocation", Sound=g.get("SoundPop"), Location=where(g))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Elapsed"), B=g.op("FMin", A=3.0, B=g.op(
        "Multiply_DoubleDouble", A=g.get("Seconds"), B=0.4))))
    g.branch(valid(g, g.get("Sandwich")))
    bread = g.get("Sandwich")
    g.branch(both(g, g.get("InToaster", sw, bread), g.op("Not_PreBool", A=g.get("Toasted", sw, bread))))
    g.set("Toasted", True, sw, g.get("Sandwich"))
    g.run(sw + ":Show", target=g.get("Sandwich"))
    g.run(sw + ":SaveSandwich", target=g.get("Sandwich"))
    g.run(me + "CountStat", Key="toasted", Amount=1)

    g, p = pp.function(bp, "Use", [("Hit", ACTOR), ("HasHeld", pp.BOOL)], [("Used", pp.BOOL)])
    hit = p["Hit"]
    mine = g.branch(both(g, g.op("Not_PreBool", A=p["HasHeld"]), valid(g, hit), either(g, *[
        same(g, hit, g.get(v)) for v in ("Body", "LeverBox", "LabelBox", "PlugBox")])))
    g.fork(mine, 3000).ret(Used=False)

    def refuse(h, name):
        h.run(me + "Refuse", Index=TEXTS.index(name))
        h.ret(Used=True)

    # the bread in the hand: into the slot
    missing = g.branch(valid(g, g.get("Sandwich")))
    s = g.get("Sandwich")
    holding = g.branch(both(g, g.get("Exists", sw, s), g.get("InHand", sw, s)))
    plain = g.branch(g.op("Not_PreBool", A=either(g, g.get("HasButter", sw, s), g.op(
        "Greater_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("CheeseN", sw, s), B=g.get("CucN", sw, s)),
                                 B=g.get("EggN", sw, s)), B=0))))
    standing = g.branch(g.pure(me + "IsOut", result="Yes"))
    idle = g.branch(g.op("Not_PreBool", A=g.get("Toasting")))
    g.set("InHand", False, sw, g.get("Sandwich"))
    g.set("InToaster", True, sw, g.get("Sandwich"))
    g.run("Actor:K2_DetachFromActor", target=g.get("Sandwich"), LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld")
    g.run(sw + ":SaveSandwich", target=g.get("Sandwich"))
    g.ret(Used=True)
    for pin, name, y in ((idle, "busy", 500), (standing, "out", 800), (plain, "topped", 1100)):
        refuse(g.fork(pin, y), name)
    # the plug, the lever and the front, while it stands out
    g = g.fork(holding, 1500)
    join(g, g.exec, missing)
    g.branch(g.pure(me + "IsOut", result="Yes"))
    other = g.branch(same(g, hit, g.get("PlugBox")))
    off = g.branch(g.get("Plugged"))
    g.run(me + "Unplug")
    g.ret(Used=True)
    h = g.fork(off, 1900)
    reach = h.node_of(me + "InReach")
    far = h.branch(pp.out(reach, "Yes"))
    h.run(G + "PlaySoundAtLocation", Sound=h.get("SoundClick"), Location=h.get("Mouth"))
    h.run(me + "Plug")
    h.ret(Used=True)
    refuse(h.fork(far, 2200), "far")
    g = g.fork(other, 2500)
    g.branch(either(g, same(g, hit, g.get("LeverBox")), same(g, hit, g.get("LabelBox"))))
    idle = g.branch(g.get("Toasting"))
    g.run(me + "Stop", Pop=True)
    g.ret(Used=True)
    h = g.fork(idle, 2800)
    loose = h.branch(h.get("Plugged"))
    h.run(me + "Start")
    h.ret(Used=True)
    refuse(h.fork(loose, 3100), "unplugged")

    g, p = pp.function(bp, "TickToaster", [("Delta", pp.REAL)])
    g.branch(valid(g, g.get("Anchor")))
    out = g.pure(me + "IsOut", result="Yes")
    # taken (or gone home): unplugged and stopped
    stays = g.branch(both(g, g.get("Plugged"), g.op("Not_PreBool", A=out)))
    g.run(me + "Unplug")
    join(g, g.exec, stays)
    on = g.branch(both(g, g.get("Toasting"), g.op("Not_PreBool", A=out)))
    g.run(me + "Stop", Pop=False)
    join(g, g.exec, on)
    # plugged in when saved: again once the hand has put it back where it stood
    wanted = g.branch(g.get("WantPlug"))
    late = g.branch(g.op("Less_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=g.get("WantUntil")))
    away = g.branch(g.pure(me + "IsOut", result="Yes"))
    reach = g.node_of(me + "InReach")
    far = g.branch(pp.out(reach, "Yes"))
    g.set("WantPlug", False)
    g.run(me + "Plug")
    ended = g.fork(late, 900)
    ended.set("WantPlug", False)
    join(g, g.exec, wanted, away, far, ended.exec)
    for box in ("LeverBox", "LabelBox", "PlugBox"):
        g.run("Actor:SetActorEnableCollision", target=g.get(box), bNewActorEnableCollision=g.pure(me + "IsOut", result="Yes"))
    running = g.branch(g.get("Toasting"))
    g.set("Left", g.op("Subtract_DoubleDouble", A=g.get("Left"), B=p["Delta"]))
    g.set("Elapsed", g.op("Add_DoubleDouble", A=g.get("Elapsed"), B=p["Delta"]))
    more = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("Left"), B=0.0))
    g.run(me + "Stop", Pop=True)
    join(g, g.exec, running, more)
    g.set("LeverT", g.op("FInterpTo_Constant", Current=g.get("LeverT"), Target=g.op(
        "SelectFloat", A=1.0, B=0.0, bPickA=g.get("Toasting")), DeltaTime=p["Delta"],
        InterpSpeed=g.op("SelectFloat", A=5.6, B=14.0, bPickA=g.get("Toasting"))))  # (down 0.18 s, up 0.07 s)
    home = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("LeverHome"))
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Lever"), NewRelativeLocation=g.op(
        "MakeVector", X=pp.out(home, "X"), Y=pp.out(home, "Y"), Z=g.op("Subtract_DoubleDouble", A=pp.out(home, "Z"), B=g.op(
            "Multiply_DoubleDouble", A=g.get("Travel"), B=g.get("LeverT")))), bSweep=False, bTeleport=True)
    g.run(me + "Seen", Part=g.get("Glow"), Visible=both(g, g.get("Toasting"), g.op(
        "Greater_DoubleDouble", A=g.get("Elapsed"), B=0.8)))
    # the bread standing in the slot, riding the toaster: its top 3 cm over the slots, down with the lever
    g.branch(valid(g, g.get("Sandwich")))
    g.branch(both(g, g.get("Exists", sw, g.get("Sandwich")), g.get("InToaster", sw, g.get("Sandwich"))))
    frame = g.pure("Actor:GetTransform", target=g.get("Anchor"))
    slot = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("Slot"))
    z = g.op("Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Height"), B=2.0), B=g.op(
        "Multiply_DoubleDouble", A=g.get("Travel"), B=g.get("LeverT")))
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Sandwich"), NewLocation=g.op(
        "TransformLocation", T=frame, Location=g.op("MakeVector", X=pp.out(slot, "X"), Y=pp.out(slot, "Y"), Z=z)),
          NewRotation=g.op("ComposeRotators", A=g.op("MakeRotator", Roll=90, Pitch=0, Yaw=0),
                           B=g.pure("Actor:K2_GetActorRotation", target=g.get("Anchor"))), bSweep=False, bTeleport=True)


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("say_hud.py"), Path(toaster_audio.__file__))
    signature = hashlib.sha256(b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class(), signature
    if bp and tracked_assets.keep_committed(PATH, pp.ASSETS.get_metadata_tag(bp, STAMP), signature, "toaster"):
        return bp.generated_class(), pp.ASSETS.get_metadata_tag(bp, STAMP)
    sandwich = u.load_class(None, pp.class_path(SANDWICH))
    if not sandwich:
        raise RuntimeError("Build BP_LundenSandwich (build_sandwich.py) before the toaster")
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    wanted = variables(sandwich)
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    build_functions(bp, me, sandwich)
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.set("Sandwich", g.cast(g.pure(G + "GetActorOfClass", ActorClass=pp.class_path(SANDWICH)), ["CastToActor"],
                             u.Actor.static_class(), sandwich))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    g.set("WantPlug", g.op("Greater_DoubleDouble", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=g.get(
        "KitchenValues", SAVE, saved), Key=KEY), "Value"), B=0.5))
    g.set("WantUntil", g.op("Add_DoubleDouble", A=g.pure(G + "GetTimeSeconds"), B=8.0))
    g.set("Loaded", True)
    tick = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 800)
    missing = g.branch(valid(g, g.get("Sandwich")))  # (the levels stream in their own order)
    g.run(me + "TickToaster", Delta=pp.out(tick, "DeltaSeconds"))
    f = g.fork(missing, 1100)
    f.set("Sandwich", f.cast(f.pure(G + "GetActorOfClass", ActorClass=pp.class_path(SANDWICH)), ["CastToActor"],
                             u.Actor.static_class(), sandwich))
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class(), signature


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def build_level(cls, spec):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    zone = spec["zone"]
    source = f"/Game/Lunden/Generated/{zone}/Level_{zone}"
    if pp.ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not pp.ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    imported = maps.load_map(source)
    if not imported or not maps.save_map(imported, LEVEL):
        raise RuntimeError(f"Could not copy {source} to {LEVEL}")
    world = maps.load_map(LEVEL)
    by_id = {a.get_actor_label(): a for a in actors.get_all_level_actors() if a.tags}
    for actor in by_id.values():
        if isinstance(actor, u.StaticMeshActor):
            component = actor.static_mesh_component
            component.set_mobility(u.ComponentMobility.MOVABLE)
            component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    control = actors.spawn_actor_from_class(cls, u.Vector())
    control.set_actor_label("L1007 toaster control")
    control.tags = [u.Name("lunden:toaster")]
    anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*spec["location"]), rotator(spec["axes"]))
    anchor.set_actor_label(spec["id"])
    anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    parts = {}
    for role, id_ in spec["parts"].items():
        parts[role] = by_id[id_]
        attach(parts[role], anchor)
    parts["glow"].static_mesh_component.set_visibility(False)

    def pick(name, label, tag):
        row = spec[name]
        box = visibility_pick(actors, anchor, label, tag, row["centre"], [max(0.8, a) for a in row["halfCm"]])
        for drawn in box.get_components_by_class(u.PrimitiveComponent):  # (the hand unhides a thing's actors: no wireframe)
            drawn.set_visibility(False)
        return box

    body = pick("pick", spec["id"] + " grab", "carry:" + spec["id"])
    boxes = {n: pick(n + "Pick", f"Toaster {n}", f"lunden:toaster-{n}") for n in ("lever", "label", "plug")}
    cylinder = u.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")
    segs = []
    for i in range(6):
        seg = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*spec["location"]))
        seg.set_actor_label(f"Toaster cord {i}")
        comp = seg.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(cylinder)
        comp.set_material(0, material(0x111111))
        comp.set_collision_profile_name("NoCollision")
        seg.set_actor_hidden_in_game(True)
        segs.append(seg)
    sounds = toaster_audio.build(PROJECT)
    relative = lambda actor: actor.root_component.get_editor_property("relative_location")  # noqa: E731
    cord = spec["cord"]
    values = {
        "Anchor": anchor, "Body": body, "LeverBox": boxes["lever"], "LabelBox": boxes["label"], "PlugBox": boxes["plug"],
        "Lever": parts["lever"], "Glow": parts["glow"], "LooseCord": parts["cord"], "PlugPart": parts["plug"], "Segs": segs,
        "Sockets": [u.Vector(*v) for v in spec["sockets"]], "CordStart": u.Vector(*cord["start"]),
        "CordBack": u.Vector(*[3.0 * v for v in cord["back"]]),  
        # (CordBack: 3 cm straight out of the back first)
        "Reach": float(cord["reachCm"]), "LayZ": float(cord["layZ"]),
        "WallX": float(cord["wallX"]), "Radius": float(cord["radiusCm"]), "PlugOut": float(cord["plugOut"]),
        "Travel": float(spec["leverTravelCm"]), "Seconds": float(spec["seconds"]), "Height": float(spec["heightCm"]),
        "LeverHome": relative(parts["lever"]), "PlugHome": relative(parts["plug"]),
        "PlugHomeRot": parts["plug"].root_component.get_editor_property("relative_rotation"),
        "Slot": u.Vector(*spec["slots"][0]), "Texts": [spec["texts"][t] for t in TEXTS],
        "SoundDown": sounds["Down"], "SoundHum": sounds["Hum"], "SoundPop": sounds["Pop"], "SoundClick": sounds["Click"],
    }
    for name, value in values.items():
        control.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    spec = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]["toaster"]
    cls, signature = build_blueprint()
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_toaster.umap"
    stamp = level.with_name("build-stamp-toaster.json")
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_TOASTER_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_TOASTER_BUILD_OK (unchanged)")
            return
    build_level(cls, spec)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_TOASTER_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
