"""#2352: the popcorn cart in the playhouse entry (src/popcorn.js, #1567), alone in Generated/Clubhouse/Level_klubbhus_popcorn.

Run after `import_world.py --zones klubbhus-popcorn`, build_clubhouse.py and build_hob.py (its chew), before build_hand.py
and compose_world.py:

    run-python.ps1 tools/unreal-engine/python/build_popcorn.py

BP_LundenPopcorn (Lunden/Popcorn, versioned) owns the cart's moving parts: the kernels in the glass case, the nested tubs,
the glass and four loose tubs waiting hidden under the floor. BPC_LundenHand.TryUse asks UsePopcorn (popcorn_hand.py): E on
the button pops the case full, E on the stack gives a new tub to the hand, E on the case fills the tub in the hand (six
portions a batch), E on the bin throws it away. With a tub in the hand the right mouse button or the right trigger takes a
bite (six to a tub), and so does the left button when the hand had no use for the press. An empty tub is package waste for
the flats' bins. The cart and the tubs' popcorn are kept in the profile (KitchenValues `l1007.popcorn.p` portions, `.s` the
stack, `.b<t>` bites left); where a tub was put down is the hand's to keep.
In the shared room the tubs are the web's things m0..m3 (BPC_LundenSharedThings, ShareData / ShareLoad / ShareOther).
Seated with popcorn left, E eats instead of standing up (rest_use.py's Use sets Rest.SnackBite, Snack takes the bite);
standing, E with nothing else to use eats the same way. The prompt is the web's desktop one: seated "Mellanslag – res dig",
standing none (src/main.js updateFocus #3154; the web's "Ät" is its touch button). Not ported: the tub's tilt towards the mouth.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import popcorn_audio  # noqa: E402
import popcorn_hand  # noqa: E402
import say_hud  # noqa: E402
import shared_mouth  # noqa: E402
import tracked_assets  # noqa: E402
from build_chicken_pieces import ACTOR, COMPONENT, HAND, SAVE, SAVE_LIB, at, both, hand_of, index_text, only_if, put, text, valid  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_pilot_doors import attach, blueprint  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
PATH = popcorn_hand.PATH  # versioned: the versioned hand calls it
LEVEL = popcorn_hand.LEVEL
STAMP = "Lunden.PopcornSignature"
REST = "/Game/Lunden/Player/BPC_LundenRest"
BITE = "SnackBite"  # #2352: BPC_LundenRest's flag for seated E's bite (rest_use.py BITE)
CHEW = "/Game/Lunden/Generated/Kitchen/HobAudio/SW_LundenHobChew"
MAP = "/Script/Engine.BlueprintMapLibrary:"
AL = "KismetArrayLibrary:"
S = "KismetStringLibrary:"
M = "KismetMathLibrary:"
SCENE = "/Script/Engine.SceneComponent"
KEY = "l1007.popcorn."
BITES = 6  # kernel meshes per tub (the export's; checked against POPCORN.tub.bites)
TEXTS = ("popping", "full", "handFull", "takeTub", "empty", "tubFull", "filled", "thrown", "binOnly")
FUNCTIONS = ("Say", "Sound", "Pooled", "Show", "MarkWaste", "SavePopcorn", "Restore", "Setup", "Pop", "Fill", "TakeTub",
             "UsePopcorn", "Bite", "ShareData", "ShareLoad", "ShareOther", "Snack", "TickPopcorn")


def build_blueprint(signature):
    old = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if old and tracked_assets.keep_committed(PATH, pp.ASSETS.get_metadata_tag(old, STAMP), signature, "popcorn cart"):
        return old.generated_class()
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    sound = pp.BP.get_object_reference_type(u.SoundBase.static_class())
    wanted = {"Actors": pp.array(ACTOR), "Boxes": pp.array(ACTOR), "Homes": pp.array(pp.VEC), "Bites": pp.array(pp.INT),
              "Order": pp.array(pp.INT), "Kernels": pp.array(COMPONENT), "CaseParts": pp.array(COMPONENT),
              "StackParts": pp.array(COMPONENT), "ButtonPick": ACTOR, "CasePick": ACTOR, "StackPick": ACTOR,
              "BinPick": ACTOR, "Loaded": pp.BOOL, "Profile": pp.STRING, "Portions": pp.INT, "Level": pp.REAL,
              "Popping": pp.BOOL, "Stack": pp.INT, "Others": pp.array(pp.BOOL), "Data": pp.STRING, "NextOrder": pp.INT, "Crackle": pp.REAL, "Biting": pp.INT,
              "BiteT": pp.REAL, "BiteBase": pp.VEC, "ReachCm": pp.VEC, "BiteSeconds": pp.REAL, "Pending": pp.REAL,
              "Chews": pp.INT, "Fills": pp.INT, "PopSeconds": pp.REAL, "StackCount": pp.INT, "StackMin": pp.INT,
              "MostBites": pp.INT, "ChewRate": pp.REAL, "Found": pp.INT, "Grab": ACTOR, "Used": pp.BOOL,
              "Empty": pp.STRING, "ClickSound": sound, "CrackleSound": sound, "PourSound": sound, "PlingSound": sound,
              "ChewSound": sound, **{"T_" + name: pp.STRING for name in TEXTS}}
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    holder = pp.class_path(HAND)
    say_hud.build(bp)

    # Sound(Sound, Pitch): at the cart
    g, p = pp.function(bp, "Sound", [("Sound", sound), ("Pitch", pp.REAL)])
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=p["Sound"], PitchMultiplier=p["Pitch"],
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("CasePick")))

    def say(chain, name):
        chain.run(me + "Say", Text=chain.get("T_" + name))

    def play(chain, name, pitch=1.0):
        chain.run(me + "Sound", Sound=chain.get(name), Pitch=pitch)

    # Pooled(Index) -> Yes: the tub waits in the stack's pool (at its home, in no hand or pocket)
    g, p = pp.function(bp, "Pooled", [("Index", pp.INT)], [("Yes", pp.BOOL)])
    actor = at(g, "Actors", p["Index"])
    loose = g.op("Not_PreBool", A=valid(g, g.pure("Actor:GetAttachParentActor", target=actor)))
    home = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=at(g, "Actors", p["Index"])),
                                            V2=at(g, "Homes", p["Index"])), B=1.0)
    g.ret(Yes=both(g, loose, home))

    # Show(): the case fills from the bottom, the stack loses its top tubs, a tub has as much popcorn as bites left
    g, _ = pp.function(bp, "Show")
    part, index, done = g.loop(g.get("CaseParts"))
    g.run("SceneComponent:SetVisibility", part, bNewVisibility=g.op(
        "Greater_IntInt", A=g.op("Round", A=g.op("Multiply_DoubleDouble", A=g.get("Level"), B=2.0)), B=index), bPropagateToChildren=False)
    g.exec = done
    part, index, done = g.loop(g.get("StackParts"))
    g.run("SceneComponent:SetVisibility", part, bNewVisibility=g.op("Less_IntInt", A=index, B=g.get("Stack")), bPropagateToChildren=False)
    g.exec = done
    part, index, done = g.loop(g.get("Kernels"))
    tub = g.op("Divide_IntInt", A=index, B=BITES)
    g.run("SceneComponent:SetVisibility", part, bNewVisibility=g.op(
        "Less_IntInt", A=g.op("Percent_IntInt", A=index, B=BITES), B=at(g, "Bites", tub)), bPropagateToChildren=False)
    g.exec = done

    # MarkWaste(): an empty tub is package waste for the flats' bins, under its own name (wasteKind)
    g, _ = pp.function(bp, "MarkWaste")
    actor, index, done = g.loop(g.get("Actors"))
    root = g.pure("Actor:K2_GetRootComponent", target=actor)
    owner = "/Script/Engine.ActorComponent"
    empty = g.branch(g.op("LessEqual_IntInt", A=at(g, "Bites", index), B=0))
    g.run(AL + "Array_AddUnique", TargetArray=g.get("ComponentTags", owner, root), NewItem=u.Name("waste:package"))
    g.run(AL + "Array_AddUnique", TargetArray=g.get("ComponentTags", owner, root),
          NewItem=g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="name:", B=g.get("Empty"))))
    f = g.fork(empty, g.y + 300)
    root = f.pure("Actor:K2_GetRootComponent", target=at(f, "Actors", index))
    f.run(AL + "Array_RemoveItem", TargetArray=f.get("ComponentTags", owner, root), Item=u.Name("waste:package"))

    g, _ = pp.function(bp, "SavePopcorn")
    g.branch(g.get("Loaded"))
    saved = g.pure(SAVE_LIB + ":LoadSave", result="Save")
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    values = g.get("KitchenValues", SAVE, saved)
    g.run(MAP + "Map_Add", TargetMap=values, Key=KEY + "p", Value=g.op("Conv_IntToDouble", InInt=g.get("Portions")))
    g.run(MAP + "Map_Add", TargetMap=values, Key=KEY + "s", Value=g.op("Conv_IntToDouble", InInt=g.get("Stack")))
    value, index, done = g.loop(g.get("Bites"))
    g.run(MAP + "Map_Add", TargetMap=values, Key=text(g, KEY + "b", index_text(g, index)), Value=g.op("Conv_IntToDouble", InInt=value))
    g.exec = done
    g.run(SAVE_LIB + ":WriteSave", Save=saved)

    g, _ = pp.function(bp, "Restore")
    saved = g.pure(SAVE_LIB + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    values = g.get("KitchenValues", SAVE, saved)
    found = g.node_of(MAP + "Map_Find", TargetMap=values, Key=KEY + "p")
    g.set("Portions", g.op("Clamp", Value=g.op("Round", A=pp.out(found, "Value")), Min=0, Max=g.get("Fills")))
    found = g.node_of(MAP + "Map_Find", TargetMap=values, Key=KEY + "s")  # (nothing saved: clamped to the minimum below)
    fresh_stack = g.branch(pp.out(found, "ReturnValue"))
    g.set("Stack", g.op("Clamp", Value=g.op("Round", A=pp.out(found, "Value")), Min=g.get("StackMin"), Max=g.get("StackCount")))
    f = g.fork(fresh_stack, g.y + 300)
    f.set("Stack", f.get("StackCount"))
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(f.exec, pp.inp(join, "execute"))
    g.set("Level", g.op("Conv_IntToDouble", InInt=g.get("Portions")))
    _, index, done = g.loop(g.get("Bites"))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("KitchenValues", SAVE, saved), Key=text(g, KEY + "b", index_text(g, index)))
    put(g, "Bites", index, g.op("Clamp", Value=g.op("Round", A=pp.out(found, "Value")), Min=0, Max=g.get("MostBites")))
    g.exec = done

    g, _ = pp.function(bp, "Setup")
    g.run(me + "Restore")
    g.set("Loaded", True)
    g.run(me + "MarkWaste")
    g.run(me + "Show")

    # Pop(): the button: the case is full after PopSeconds (saved as done)
    g, _ = pp.function(bp, "Pop")
    busy = g.branch(g.op("Not_PreBool", A=g.get("Popping")))
    brim = g.branch(g.op("Less_IntInt", A=g.get("Portions"), B=g.get("Fills")))
    g.set("Popping", True)
    g.set("Portions", g.get("Fills"))
    g.set("Crackle", 0.0)
    play(g, "ClickSound")
    g.run(me + "SavePopcorn")
    say(g, "popping")
    say(g.fork(busy, 600), "popping")
    say(g.fork(brim, 900), "full")

    # Fill(Index): E on the glass case (Index: the tub in the hand, -1 none); the web's caseBlock order
    g, p = pp.function(bp, "Fill", [("Index", pp.INT)])
    i = p["Index"]
    hand = hand_of(g)
    other = g.branch(both(g, g.op("GreaterEqual_IntInt", A=g.get("Held", holder, hand), B=0), g.op("Less_IntInt", A=i, B=0)))
    say(g, "handFull")
    g = g.fork(other, 500)
    free = g.branch(g.get("Popping"))
    say(g, "popping")
    g = g.fork(free, 800)
    tubbed = g.branch(g.op("Less_IntInt", A=i, B=0))
    none = g.fork(g.exec, 1100)
    bare = none.branch(none.op("Greater_IntInt", A=none.get("Portions"), B=0))
    say(none, "takeTub")
    none.fork(bare, 1300).run(me + "Pop")
    g = g.fork(tubbed, 1600)
    some = g.branch(g.op("Less_IntInt", A=g.get("Portions"), B=1))
    say(g, "empty")
    g = g.fork(some, 1900)
    room = g.branch(g.op("GreaterEqual_IntInt", A=at(g, "Bites", i), B=g.get("MostBites")))
    say(g, "tubFull")
    g = g.fork(room, 2200)
    g.set("Portions", g.op("Subtract_IntInt", A=g.get("Portions"), B=1))
    g.set("Level", g.op("Conv_IntToDouble", InInt=g.get("Portions")))
    put(g, "Bites", i, g.get("MostBites"))
    play(g, "PourSound")
    g.run(me + "SavePopcorn")
    g.run(me + "MarkWaste")
    g.run(me + "Show")
    say(g, "filled")

    # TakeTub(): E on the stack with an empty hand: a tub from the pool (else the one put down longest ago) -> Grab
    g, _ = pp.function(bp, "TakeTub")
    g.set("Found", -1)
    _, index, done = g.loop(g.get("Actors"))
    yes = pp.out(g.run(me + "Pooled", Index=index), "Yes")
    g.branch(both(g, yes, g.op("Less_IntInt", A=g.get("Found"), B=0), g.op("Not_PreBool", A=at(g, "Others", index))))
    g.set("Found", index)
    g.exec = done
    none = g.branch(g.op("Less_IntInt", A=g.get("Found"), B=0))
    search = g.fork(g.exec, g.y + 300)
    actor, index, searched = search.loop(search.get("Actors"))
    search.branch(both(search, search.op("Not_PreBool", A=valid(search, search.pure("Actor:GetAttachParentActor", target=actor))),
                       search.op("Not_PreBool", A=at(search, "Others", index))))
    older = search.branch(search.op("Less_IntInt", A=search.get("Found"), B=0))
    search.set("Found", index)
    cmp = search.fork(older, search.y + 300)
    cmp.branch(cmp.op("Less_IntInt", A=at(cmp, "Order", index), B=at(cmp, "Order", cmp.get("Found"))))
    cmp.set("Found", index)
    join = g.named("Utilities|FlowControl|Sequence")
    g.exec = none
    g.step(join, exec_out="then_0")
    pp.link(searched, pp.inp(join, "execute"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    put(g, "Bites", g.get("Found"), 0)
    g.set("NextOrder", g.op("Add_IntInt", A=g.get("NextOrder"), B=1))
    put(g, "Order", g.get("Found"), g.get("NextOrder"))
    g.set("Stack", g.op("Subtract_IntInt", A=g.get("Stack"), B=1))
    enough = g.branch(g.op("Less_IntInt", A=g.get("Stack"), B=g.get("StackMin")))
    g.set("Stack", g.get("StackCount"))  # a new pile: it never runs out
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(enough, pp.inp(join, "execute"))
    actor = at(g, "Actors", g.get("Found"))
    g.run("Actor:K2_SetActorLocation", actor, NewLocation=at(g, "Homes", g.get("Found")), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", at(g, "Actors", g.get("Found")), bNewHidden=False)
    attached = g.node_of("Actor:GetAttachedActors", target=at(g, "Actors", g.get("Found")), bResetArray=True,
                         bRecursivelyIncludeAttachedActors=True)
    child, _, done = g.loop(pp.out(attached, "OutActors"))
    g.branch(g.op("NotEqual_ObjectObject", A=child, B=at(g, "Boxes", g.get("Found"))))  # (the grab box stays undrawn)
    g.run("Actor:SetActorHiddenInGame", child, bNewHidden=False)
    g.exec = done
    g.set("Grab", at(g, "Boxes", g.get("Found")))
    g.run(me + "SavePopcorn")
    g.run(me + "MarkWaste")
    g.run(me + "Show")

    # UsePopcorn(Hit) -> Used (the press is the cart's), Grab (a tub's grab box for the hand to take)
    g, p = pp.function(bp, "UsePopcorn", [("Hit", ACTOR)], [("Used", pp.BOOL), ("Grab", ACTOR)])
    g.set("Grab", None)
    g.set("Used", False)
    not_ready = g.branch(g.get("Loaded"))
    hand = hand_of(g)
    held = g.op("GreaterEqual_IntInt", A=g.get("Held", holder, hand), B=0)
    index = g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=g.get("HeldActor", holder, hand))
    g.set("Found", -1)
    empty_hand = g.branch(held)
    g.set("Found", index)
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(empty_hand, pp.inp(join, "execute"))

    def on(chain, pick):
        return chain.branch(chain.op("EqualEqual_ObjectObject", A=p["Hit"], B=chain.get(pick)))

    not_button = on(g, "ButtonPick")
    g.set("Used", True)
    g.run(me + "Pop")
    g.ret(Used=g.get("Used"), Grab=None)
    g = g.fork(not_button, 700)
    not_case = on(g, "CasePick")
    g.set("Used", True)
    g.run(me + "Fill", Index=g.get("Found"))
    g.ret(Used=g.get("Used"), Grab=None)
    g = g.fork(not_case, 1200)
    not_stack = on(g, "StackPick")
    hand = hand_of(g)
    free = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held", holder, hand), B=0))
    g.set("Used", True)
    say(g, "handFull")
    g.ret(Used=g.get("Used"), Grab=None)
    f = g.fork(free, 1700)
    f.run(me + "TakeTub")
    f.ret(Used=False, Grab=f.get("Grab"))
    g = g.fork(not_stack, 2200)
    not_bin = on(g, "BinPick")
    g.set("Used", True)
    nothing = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    hand = hand_of(g)
    g.run(holder + ":Release", hand, Location=at(g, "Homes", g.get("Found")),
          Rotation=g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=0.0), Returned=True)
    g.run("Actor:SetActorEnableCollision", at(g, "Boxes", g.get("Found")), bNewActorEnableCollision=False)
    put(g, "Bites", g.get("Found"), 0)
    play(g, "ClickSound")
    g.run(me + "SavePopcorn")
    g.run(me + "MarkWaste")
    g.run(me + "Show")
    say(g, "thrown")
    g.ret(Used=g.get("Used"), Grab=None)
    f = g.fork(nothing, 2700)
    say(f, "binOnly")
    f.ret(Used=f.get("Used"), Grab=None)
    for pin, y in ((not_bin, 3100), (not_ready, 3400)):
        g.fork(pin, y).ret(Used=False, Grab=None)

    # Bite(Index): the web's use: one kernel layer less, the chew, the mouth, the tub up to the lips and down
    g, p = pp.function(bp, "Bite", [("Index", pp.INT)])
    i = p["Index"]
    g.branch(g.op("Less_IntInt", A=g.get("Biting"), B=0))
    g.branch(g.op("Greater_IntInt", A=at(g, "Bites", i), B=0))
    root = g.pure("Actor:K2_GetRootComponent", target=at(g, "Actors", i))
    g.set("BiteBase", g.get("RelativeLocation", SCENE, root))
    g.set("Biting", i)
    g.set("BiteT", 0.0)
    put(g, "Bites", i, g.op("Subtract_IntInt", A=at(g, "Bites", i), B=1))
    g.set("Chews", g.op("Add_IntInt", A=g.get("Chews"), B=1))
    play(g, "ChewSound", g.get("ChewRate"))
    g.run(me + "SavePopcorn")
    g.run(me + "MarkWaste")
    g.run(me + "Show")
    g = shared_mouth.send(g, "bite")

    # The shared room (BPC_LundenSharedThings): ShareData(Thing) -> Data: the web's `{"b":n}` of a tub with popcorn, as the
    # launcher's bridge takes it (a tab before it, quotes as %22); '' for an empty tub and for any other thing
    g, p = pp.function(bp, "ShareData", [("Thing", ACTOR)], [("Data", pp.STRING)])
    g.set("Data", "")
    g.set("Found", g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=p["Thing"]))
    other = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    bare = g.branch(g.op("Greater_IntInt", A=at(g, "Bites", g.get("Found")), B=0))
    g.set("Data", text(g, "\t{%22b%22:", index_text(g, at(g, "Bites", g.get("Found"))), "}"))
    g.ret(Data=g.get("Data"))
    for pin, y in ((other, 400), (bare, 600)):
        g.fork(pin, y).ret(Data="")

    # ShareLoad(Thing, Data): a tub lies where the room says, with the bites it says (none: empty)
    g, p = pp.function(bp, "ShareLoad", [("Thing", ACTOR), ("Data", pp.STRING)])
    g.branch(g.get("Loaded"))
    g.set("Found", g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=p["Thing"]))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    put(g, "Bites", g.get("Found"), g.op("Clamp", Value=g.pure(S + "Conv_StringToInt", InString=g.pure(
        S + "RightChop", SourceString=p["Data"], Count=9)), Min=0, Max=g.get("MostBites")))  # (after `{%22b%22:`)
    g.run(me + "SavePopcorn")
    g.run(me + "MarkWaste")
    g.run(me + "Show")

    g, p = pp.function(bp, "ShareOther", [("Thing", ACTOR), ("Other", pp.BOOL)])
    g.set("Found", g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=p["Thing"]))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    put(g, "Others", g.get("Found"), p["Other"])

    # Snack(Index): popcorn in the hand tags the pawn's root `lunden:popcorn-held`; seated also `lunden:snack`, so a click at the
    # BIO's screen eats instead of choosing a film (main.js #1567, BP_LundenCinema). E with nothing else to use then eats
    # instead of standing up or doing nothing (main.js keydown: the held useLabel "Ät" before standUp):
    # BPC_LundenRest.Use (rest_use.py) sets its BITE, taken here as one bite; whenever the popcorn ends the request goes too
    g, p = pp.function(bp, "Snack", [("Index", pp.INT)])
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(valid(g, pawn))
    rest = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(REST))
    g.branch(valid(g, rest))
    typed = pp.cast_component(g, rest, REST)
    seated = g.op("GreaterEqual_IntInt", A=g.get("Spot", pp.class_path(REST), typed), B=0)
    eating = g.branch(g.op("GreaterEqual_IntInt", A=p["Index"], B=0))
    full = g.branch(g.op("Greater_IntInt", A=at(g, "Bites", p["Index"]), B=0))
    owner = "/Script/Engine.ActorComponent"

    def tags(chain):
        return chain.get("ComponentTags", owner, chain.pure("Actor:K2_GetRootComponent", target=pawn))
    g.run(AL + "Array_AddUnique", TargetArray=tags(g), NewItem=u.Name("lunden:popcorn-held"))
    g.run(AL + "Array_RemoveItem", TargetArray=tags(g), Item=u.Name("lunden:snack"))
    side, done = only_if(g, seated)
    side.run(AL + "Array_AddUnique", TargetArray=tags(side), NewItem=u.Name("lunden:snack"))
    done()
    g.branch(g.get(BITE, pp.class_path(REST), typed))
    g.set(BITE, False, pp.class_path(REST), typed)
    g.run(me + "Bite", Index=p["Index"])
    for pin, y in ((eating, 400), (full, 600)):
        f = g.fork(pin, y)
        for tag in ("lunden:snack", "lunden:popcorn-held"):
            f.run(AL + "Array_RemoveItem", TargetArray=tags(f), Item=u.Name(tag))
        f.set(BITE, False, pp.class_path(REST), typed)

    g, p = pp.function(bp, "TickPopcorn", [("Delta", pp.REAL)])
    delta = p["Delta"]
    side, done = only_if(g, g.op("Not_PreBool", A=g.get("Loaded")))
    hand = hand_of(side)
    side.branch(side.get("HomeReady", holder, hand))
    side.run(me + "Setup")
    done()
    g.branch(g.get("Loaded"))

    # popping: the case fills, crackling, then the pling
    side, done = only_if(g, g.get("Popping"))
    side.set("Level", side.op("FMin", A=side.op("Add_DoubleDouble", A=side.get("Level"), B=side.op(
        "Divide_DoubleDouble", A=side.op("Multiply_DoubleDouble", A=delta, B=side.op("Conv_IntToDouble", InInt=side.get("Fills"))),
        B=side.get("PopSeconds"))), B=side.op("Conv_IntToDouble", InInt=side.get("Fills"))))
    side.set("Crackle", side.op("Subtract_DoubleDouble", A=side.get("Crackle"), B=delta))
    crack, joined = only_if(side, side.op("LessEqual_DoubleDouble", A=side.get("Crackle"), B=0.0))
    crack.set("Crackle", crack.op("RandomFloatInRange", Min=0.25, Max=0.45))
    play(crack, "CrackleSound", crack.op("RandomFloatInRange", Min=0.85, Max=1.2))
    joined()
    side.run(me + "Show")
    side.branch(side.op("GreaterEqual_DoubleDouble", A=side.get("Level"), B=side.op("Conv_IntToDouble", InInt=side.get("Fills"))))
    side.set("Popping", False)
    play(side, "PlingSound")
    done()

    # the pool: a tub sent home (the bin, a waste bin) is out of sight and out of reach
    value, index, done = g.loop(g.get("Actors"))
    pooled = pp.out(g.run(me + "Pooled", Index=index), "Yes")
    g.branch(pooled)
    g.run("Actor:SetActorHiddenInGame", at(g, "Actors", index), bNewHidden=True)
    attached = g.node_of("Actor:GetAttachedActors", target=at(g, "Actors", index), bResetArray=True, bRecursivelyIncludeAttachedActors=True)
    child, _, _ = g.loop(pp.out(attached, "OutActors"))
    g.run("Actor:SetActorHiddenInGame", child, bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", child, bNewActorEnableCollision=False)
    g.exec = done

    hand = hand_of(g)
    held_now = g.op("GreaterEqual_IntInt", A=g.get("Held", holder, hand), B=0)
    index = g.pure(AL + "Array_Find", TargetArray=g.get("Actors"), ItemToFind=g.get("HeldActor", holder, hand))
    g.run(me + "Snack", Index=g.pure(M + "SelectInt", A=index, B=-1, bPickA=held_now))

    # the bite under way
    idle = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Biting"), B=0))
    bite = g
    still = bite.branch(both(bite, held_now, bite.op("EqualEqual_ObjectObject", A=bite.get("HeldActor", holder, hand),
                                                     B=at(bite, "Actors", bite.get("Biting")))))
    bite.set("BiteT", bite.op("FMin", A=bite.op("Add_DoubleDouble", A=bite.get("BiteT"),
                                                B=bite.op("Divide_DoubleDouble", A=delta, B=bite.get("BiteSeconds"))), B=1.0))
    k = bite.op("Sin", A=bite.op("Multiply_DoubleDouble", A=bite.get("BiteT"), B=3.14159265))
    bite.run("Actor:K2_SetActorRelativeLocation", at(bite, "Actors", bite.get("Biting")),
             NewRelativeLocation=bite.op("Add_VectorVector", A=bite.get("BiteBase"),
                                         B=bite.op("Multiply_VectorFloat", A=bite.get("ReachCm"), B=k)),
             bSweep=False, bTeleport=True)
    bite.branch(bite.op("GreaterEqual_DoubleDouble", A=bite.get("BiteT"), B=1.0))
    bite.set("Biting", -1)
    bite.fork(still, bite.y + 400).set("Biting", -1)  # put down (or swapped) on the way

    # nothing under way: a tub in the hand takes the press (as build_chicken_pieces.py)
    g = g.fork(idle, g.y + 1200)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    g.branch(both(g, held_now, g.op("GreaterEqual_IntInt", A=index, B=0),
                  g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)),
                  g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused"))))

    def pressed(chain, key):
        return chain.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key)
    direct = g.op("BooleanOR", A=pressed(g, "RightMouseButton"), B=pressed(g, "Gamepad_RightTrigger"))
    other = g.branch(direct)
    g.set("Pending", -1.0)
    g.run(me + "Bite", Index=index)
    # the left button is the hand's first (E on what is aimed at): a frame later, a press it had no use for is a bite
    left = g.fork(other, g.y + 500)
    waiting = left.branch(pressed(left, "LeftMouseButton"))
    left.set("Pending", left.pure("GameplayStatics:GetTimeSeconds"))
    later = left.fork(waiting, left.y + 300)
    later.branch(both(later, later.op("GreaterEqual_DoubleDouble", A=later.get("Pending"), B=0.0),
                      later.op("Greater_DoubleDouble", A=later.pure("GameplayStatics:GetTimeSeconds"), B=later.get("Pending"))))
    unused = later.op("Less_DoubleDouble", A=later.get("LastUse", holder, hand), B=later.get("Pending"))
    side, done = only_if(later, unused)
    side.run(me + "Bite", Index=index)
    done()
    later.set("Pending", -1.0)

    events = pp.events(bp)
    tick = pp.event(events, bp, "Add Event|Event Tick", "ReceiveTick", 400)
    events.run(me + "TickPopcorn", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def build_level(cls, spec, sounds):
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
    by_id = {a.get_actor_label(): a for a in actors.get_all_level_actors() if isinstance(a, u.StaticMeshActor)}
    names = [*spec["caseParts"], *spec["stack"], spec["glass"], *(n for t in spec["tubs"] for n in (t["shell"], *t["kernels"]))]
    missing = [n for n in names if n not in by_id]
    if missing or any(len(t["kernels"]) != BITES for t in spec["tubs"]) or spec["bites"] != BITES:
        raise RuntimeError(f"Imported popcorn meshes differ: {missing[:6]}")
    for actor in by_id.values():
        component = actor.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    for name in (*spec["caseParts"], *spec["stack"], spec["glass"]):
        by_id[name].static_mesh_component.set_editor_property("cast_shadow", False)
    control = actors.spawn_actor_from_class(cls, u.Vector(*spec["picks"]["case"]["centre"]))
    control.set_actor_label("Clubhouse popcorn cart")
    control.tags = [u.Name("lunden:popcorn")]
    picks = {key: visibility_pick(actors, control, "Popcorn " + key, "popcorn:" + key, row["centre"], row["halfCm"])
             for key, row in spec["picks"].items()}
    anchors, boxes, homes, kernels = [], [], [], []
    for row in spec["tubs"]:
        anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*row["location"]))
        anchor.set_actor_label(row["id"])
        anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        for name in (row["shell"], *row["kernels"]):
            attach(by_id[name], anchor)
            by_id[name].set_actor_hidden_in_game(True)
        kernels += [by_id[name].static_mesh_component for name in row["kernels"]]
        centre = [row["location"][k] + row["centreCm"][k] for k in range(3)]
        box = visibility_pick(actors, anchor, row["id"] + " grab", "carry:" + row["id"], centre, row["halfCm"])
        box.set_actor_enable_collision(False)
        anchors.append(anchor)
        boxes.append(box)
        homes.append(u.Vector(*row["location"]))
    n = len(anchors)
    values = {
        "Actors": anchors, "Boxes": boxes, "Homes": homes, "Bites": [0] * n, "Order": [0] * n, "Others": [False] * n, "Kernels": kernels,
        "CaseParts": [by_id[name].static_mesh_component for name in spec["caseParts"]],
        "StackParts": [by_id[name].static_mesh_component for name in spec["stack"]],
        "ButtonPick": picks["button"], "CasePick": picks["case"], "StackPick": picks["stack"], "BinPick": picks["bin"],
        "Fills": int(spec["fills"]), "PopSeconds": float(spec["popSeconds"]), "StackCount": int(spec["stackCount"]),
        "StackMin": int(spec["stackMin"]), "Stack": int(spec["stackCount"]), "MostBites": int(spec["bites"]),
        "BiteSeconds": float(spec["biteSeconds"]), "ReachCm": u.Vector(*spec["reachCm"]), "ChewRate": float(spec["chewRate"]),
        "Empty": spec["emptyName"], "Biting": -1, "Pending": -1.0,
        "ClickSound": sounds["Click"], "CrackleSound": sounds["Crackle"], "PourSound": sounds["Pour"],
        "PlingSound": sounds["Pling"], "ChewSound": sounds["Chew"], **{"T_" + k: spec["texts"][k] for k in TEXTS},
    }
    for name, value in values.items():
        control.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    measurements = PROJECT / "Import/measurements.json"
    spec = json.loads(measurements.read_text(encoding="utf-8"))["interaction"].get("popcorn")
    if not spec:
        u.log("LUNDEN_POPCORN skipped, not part of this export")
        return
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Clubhouse/Level_klubbhus_popcorn.umap"
    stamp = level.with_name("build-stamp-popcorn.json")
    files = (Path(__file__), Path(pp.__file__), Path(say_hud.__file__), Path(shared_mouth.__file__))
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in files)
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": hashlib.sha256(code).hexdigest(), "audio": popcorn_audio.SPEC,
              "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    built = stamp.is_file() and level.is_file() and tracked_assets.asset_file(PATH).is_file()
    if built:
        old = json.loads(stamp.read_text(encoding="utf-8"))
        built = old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest()
    if "--check" in argv:
        if not built:
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_POPCORN_CHECK_OK")
        return
    if built and "--force" not in argv:
        u.log("LUNDEN_POPCORN_BUILD_OK (unchanged)")
        return
    sounds = popcorn_audio.build(PROJECT)
    sounds["Chew"] = u.load_asset(CHEW)
    if not sounds["Chew"]:
        raise RuntimeError("Missing " + CHEW + " (build_hob.py)")
    build_level(build_blueprint(inputs["blueprint"]), spec, sounds)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_POPCORN_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
