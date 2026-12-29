"""Build L1007's Moccamaster with the kitchen tap, cupboard and carryable tools.

The kitchen export stores the web models as named mesh parts. This builder
copies their imported level and attaches each tool to one movable actor. The
actual input remains the player's existing trace and carry controls.
"""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coffee_audio
import coffee_brew
import coffee_milk
import coffee_save
import coffee_share  # #2775
import coffee_steam
import player_parts as pp
import shared_mouth  # #3224
import room_audio
import tracked_assets  # #3059
from build_stats import count_function  # #2876
from build_pilot_doors import DOOR, attach


PATH = "/Game/Lunden/Kitchen/BP_LundenCoffee"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_coffee"
STAMP = "Lunden.SpecHash"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
TURBO_CONTRACT = REPO / "tools/unreal-engine/turbo-contract.json"
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
ACTOR = pp.BP.get_object_reference_type(u.Actor)
SOUND_FUNCTIONS = ("LogSound", "Sound", "SoundIf", "SoundBrew")
FUNCTIONS = ("CountStat", "FindFixtures", "UpdateCoffee", "RefreshMovedCoffee", "RestoreCupVisuals", "UseCoffee",
             "DrinkHeldCoffee", "SoilCup", "RefuseDirtyCup", "PourOutCup", "RefreshCupRing", "RefillBroken") + SOUND_FUNCTIONS + \
    coffee_brew.FUNCTIONS + coffee_save.FUNCTIONS + coffee_steam.FUNCTIONS + coffee_milk.FUNCTIONS + coffee_share.FUNCTIONS
REFS = ("TapBox", "CabinetDoor", "CabinetBox", "MachineBox", "SwitchBox", "JarBox",
        "JarLid", "Scoop", "ScoopBox", "ScoopGrounds", "Jug", "JugWaterMesh",
        "JugCoffeeMesh", "TankWaterMesh", "FilterGrounds", "SwitchOff", "SwitchOn")
VARIABLES = {**{name: ACTOR for name in REFS},
             "OriginalTag": pp.NAME, "OriginalPartsTag": pp.NAME, "TapTag": pp.NAME, "DoorYaw": pp.REAL,
             "CabinetOpen": pp.BOOL, "Refilled": pp.INT, "CupBoxes": pp.array(ACTOR), "CupLiquids": pp.array(ACTOR),
             "Cups": pp.array(ACTOR), "CupIds": pp.array(pp.STRING),
             "CupHomes": pp.array(pp.VEC), "CupAmounts": pp.array(pp.REAL), "JugHome": pp.VEC, "ScoopHome": pp.VEC,
             "SipAmount": pp.REAL, "SipSeconds": pp.REAL, "NextSip": pp.REAL,
             "CoffeeSips": pp.INT, "CoffeeDrunkTotal": pp.REAL, "LastSipAmount": pp.REAL, "FoundCup": pp.INT}
# #2643: the baked waves (coffee_audio.py), the brew's voice and the log the audio test reads (the last HEARD_MAX)
SOUNDS = {"Click": "ClickSound", "Pour": "PourSound", "Scoop": "ScoopSound", "ScoopFill": "ScoopFillSound",
          "Brew": "BrewSound"}
AUDIO = {**{name: pp.BP.get_object_reference_type(u.SoundBase) for name in SOUNDS.values()},
         "BrewVoice": pp.BP.get_object_reference_type(u.AudioComponent), "MachineSpot": pp.VEC,
         "BrewOn": pp.BOOL, "BrewOffset": pp.REAL, "BrewStarts": pp.INT,
         "Heard": pp.array(pp.STRING), "HeardAt": pp.array(pp.VEC), "HeardTime": pp.array(pp.REAL)}
HEARD_MAX = 200


def visibility_pick(actors, parent, label, tag, center, half):
    pick = actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*center))
    pick.set_actor_label(label)
    pick.tags = [u.Name(tag)]
    shape = pick.get_component_by_class(u.BoxComponent)
    shape.set_mobility(u.ComponentMobility.MOVABLE)
    shape.set_box_extent(u.Vector(*half))
    shape.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    shape.set_editor_property("generate_overlap_events", False)
    response = u.CollisionResponseType
    shape.set_collision_response_to_all_channels(response.ECR_IGNORE)
    shape.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, response.ECR_BLOCK)
    attach(pick, parent)
    return pick


def tagged(g, tag, body):
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=tag)
    actor, _, done = g.loop(pp.out(found, "OutActors"))
    body(g, actor)
    g.exec = done


def find_fixtures(bp):
    g, _ = pp.function(bp, "FindFixtures")

    def hide(h, actor):
        h.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=True)
        h.run("Actor:SetActorEnableCollision", target=actor, bNewActorEnableCollision=False)

    tagged(g, g.get("OriginalTag"), hide)
    tagged(g, g.get("OriginalPartsTag"), hide)
    tagged(g, g.get("TapTag"), lambda h, actor: h.set("TapBox", actor))


def powered(g):
    power = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable")
    return g.op("Greater_DoubleDouble", A=power, B=0.5)


def at_home(g, actor, home):
    position = g.pure("Actor:K2_GetActorLocation", target=actor)
    distance = g.op("Vector_Distance", V1=position, V2=home)
    return g.op("Less_DoubleDouble", A=distance, B=1)


def hide_when(g, actor, hidden):
    g.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=hidden)


def show_level(g, mesh_name, amount_name, length):
    mesh, amount = g.get(mesh_name), g.get(amount_name)
    hide_when(g, mesh, g.op("LessEqual_DoubleDouble", A=amount, B=0.01))
    # The source volumes are centred when full. Shrink around their base.
    height = g.op("Multiply_DoubleDouble", A=length, B=amount)
    shift = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=height, B=length), B=0.5)
    g.run("Actor:K2_SetActorRelativeLocation", target=mesh, NewRelativeLocation=g.op(
        "Add_VectorVector", A=g.get(mesh_name + "AtFull"), B=g.op("MakeVector", X=0, Y=0, Z=shift)),
        bSweep=False, bTeleport=True)
    z = g.op("FMax", A=height, B=0.1)
    scale = g.op("MakeVector", X=g.get(mesh_name + "ScaleX"), Y=g.get(mesh_name + "ScaleY"), Z=g.op(
        "Multiply_DoubleDouble", A=g.get(mesh_name + "ScaleZ"), B=g.op("Divide_DoubleDouble", A=z, B=length)))
    g.run("Actor:SetActorRelativeScale3D", target=mesh, NewRelativeScale=scale)


def update_visuals(bp, spec):
    g, _ = pp.function(bp, "UpdateCoffee")
    show_level(g, "TankWaterMesh", "Water", spec["machine"]["tank"]["height"])
    show_level(g, "JugWaterMesh", "JugWater", spec["jug"]["height"])
    show_level(g, "JugCoffeeMesh", "JugCoffee", spec["jug"]["height"])  # (#2643: Moccamaster.setFill)
    lit = g.op("BooleanAND", A=g.get("Brewing"), B=powered(g))
    hide_when(g, g.get("SwitchOff"), lit)
    hide_when(g, g.get("SwitchOn"), g.op("Not_PreBool", A=lit))
    hide_when(g, g.get("FilterGrounds"), g.op("EqualEqual_IntInt", A=g.get("Grounds"), B=0))
    hide_when(g, g.get("ScoopGrounds"), g.op("Not_PreBool", A=g.get("ScoopFull")))
    home = at_home(g, g.get("Scoop"), g.get("ScoopHome"))
    # CoffeeJar.animate rotates -1.45 rad about the web Z axis (native pitch).
    pitch = g.op("SelectFloat", A=0, B=-math.degrees(1.45), bPickA=home)
    g.run("Actor:K2_SetActorRotation", target=g.get("JarLid"),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=pitch, Yaw=0), bTeleportPhysics=False)


def location(g, actor):
    return g.pure("Actor:K2_GetActorLocation", target=actor)


def sound_functions(bp):
    """#2643: src/audio.js's coffee sounds through the game's ordinary path: positional one-shots at the web's places
    (PlaySoundAtLocation; the wave carries the Effects class and the storage attenuation) and the brew's voice."""
    me = pp.class_path(PATH)
    sound_type = pp.BP.get_object_reference_type(u.SoundBase)

    # LogSound(Label, At): Heard/HeardAt/HeardTime keep the last HEARD_MAX
    g, p = pp.function(bp, "LogSound", [("Label", pp.STRING), ("At", pp.VEC)])
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Heard"), NewItem=p["Label"])
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("HeardAt"), NewItem=p["At"])
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("HeardTime"), NewItem=g.pure("GameplayStatics:GetTimeSeconds"))
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Heard")), B=HEARD_MAX))
    for var in ("Heard", "HeardAt", "HeardTime"):
        g.run("KismetArrayLibrary:Array_Remove", TargetArray=g.get(var), IndexToRemove=0)

    # Sound(Sound, Label, At): play and log
    g, p = pp.function(bp, "Sound", [("Sound", sound_type), ("Label", pp.STRING), ("At", pp.VEC)])
    g.run(room_audio.PLAY, Sound=p["Sound"], Location=p["At"])
    g.run(me + ":LogSound", Label=p["Label"], At=p["At"])

    # SoundIf(Play, Sound, Label, At): the same when Play (keeps the callers' chains straight)
    g, p = pp.function(bp, "SoundIf", [("Play", pp.BOOL), ("Sound", sound_type), ("Label", pp.STRING), ("At", pp.VEC)])
    g.branch(p["Play"])
    g.run(me + ":Sound", Sound=p["Sound"], Label=p["Label"], At=p["At"])

    # SoundBrew(Powered), every frame: Moccamaster.toggle()/mains()/update(). Brewing under power wants the voice:
    # a fresh pot plays the wave from its start, a resumed one (mains back, or a restored save) from Elapsed with the
    # 1.5 s fade-in of the web's new sfx.brew(pos, BrewSeconds - t). Off or a power cut: stop()'s 0.3 s fade (the end
    # lets the voice go in TickBrew, coffee_brew.py).
    g, p = pp.function(bp, "SoundBrew", [("Powered", pp.BOOL)])
    # BrewOn, not the voice's validity, says whether it was started: a wave that ends a little before the pot (a hitch
    # slows the game clock, not the mixer's) must not start again at the end.
    want = g.op("BooleanAND", A=g.get("Brewing"), B=p["Powered"])
    idle = g.branch(want)
    g.branch(g.op("Not_PreBool", A=g.get("BrewOn")))
    g.set("BrewOn", True)
    fresh = g.op("LessEqual_DoubleDouble", A=g.get("Elapsed"), B=0)
    g.set("BrewOffset", g.op("FMin", A=g.get("Elapsed"), B=g.op("Subtract_DoubleDouble", A=g.get("BrewSeconds"), B=0.5)))
    g.set("BrewStarts", g.op("Add_IntInt", A=g.get("BrewStarts"), B=1))
    g.run(me + ":LogSound", Label=g.op("SelectString", A="brew", B="brew-resume", bPickA=fresh), At=g.get("MachineSpot"))
    voice = g.pure("GameplayStatics:SpawnSoundAtLocation", Sound=g.get("BrewSound"), Location=g.get("MachineSpot"),
                   bAutoDestroy=True)
    g.set("BrewVoice", voice)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("BrewVoice")))  # none without an audio device (-nosound)
    g.run("AudioComponent:FadeIn", target=g.get("BrewVoice"),
          FadeInDuration=g.op("SelectFloat", A=0, B=coffee_audio.BREW_RAMP, bPickA=fresh), FadeVolumeLevel=1.0,
          StartTime=g.get("BrewOffset"), FadeCurve="Linear")
    g = g.fork(idle, 700)
    g.branch(g.get("BrewOn"))
    g.set("BrewOn", False)
    g.run(me + ":LogSound", Label="brew-stop", At=g.get("MachineSpot"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("BrewVoice")))
    g.run("AudioComponent:FadeOut", target=g.get("BrewVoice"), FadeOutDuration=coffee_audio.STOP_FADE,
          FadeVolumeLevel=0.0, FadeCurve="Linear")
    g.step(g.g.add_set_member_variable_node("BrewVoice"))  # cleared: the faded voice destroys itself


def sound(g, me, name, label, at, play=None):
    """One of the coffee's one-shots at `at` (only when `play`, a bool pin, if given)."""
    if play is None:
        g.run(me + ":Sound", Sound=g.get(SOUNDS[name]), Label=label, At=at)
    else:
        g.run(me + ":SoundIf", Play=play, Sound=g.get(SOUNDS[name]), Label=label, At=at)


def cup_visual(g, index, liquid=None):
    """#2913: coffee_milk.py ShowCup shows the cup's coffee disc (hidden when empty, its level, the colour of the mix)."""
    g.run(pp.class_path(PATH) + ":ShowCup", Index=index)


def refresh_moved(bp):
    me = pp.class_path(PATH)
    g, inputs = pp.function(bp, "RefreshMovedCoffee", [("Thing", ACTOR)])
    thing = inputs["Thing"]
    # The common carry system shows every mesh when an item is moved into
    # the active slot. Restore the selected item's contents immediately.
    jug = g.op("EqualEqual_ObjectObject", A=thing, B=g.get("Jug"))
    scoop = g.op("EqualEqual_ObjectObject", A=thing, B=g.get("Scoop"))
    other = g.branch(g.op("BooleanOR", A=jug, B=scoop))
    emptied = g.op("BooleanAND", A=scoop, B=at_home(g, thing, g.get("ScoopHome")))
    old = g.op("BooleanAND", A=g.get("ScoopFull"), B=g.op("Not_PreBool", A=emptied))
    g.set("ScoopFull", old)
    g.run(me + ":UpdateCoffee")
    g.run(me + ":SaveCoffee")
    g = g.fork(other, 450)
    cup, index, _ = g.loop(g.get("CupLiquids"))
    g.branch(g.op("EqualEqual_ObjectObject", A=thing, B=g.pure("Actor:GetAttachParentActor", target=cup)))
    cup_visual(g, index, cup)


def restore_cup_visuals(bp):
    g, _ = pp.function(bp, "RestoreCupVisuals")
    # #2913: one dynamic instance of each coffee disc's own material, for the colour of the mix
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("CupLooks"))
    cup, index, _ = g.loop(g.get("CupLiquids"))
    mesh = g.pure("Actor:GetComponentByClass", target=cup, ComponentClass="/Script/Engine.StaticMeshComponent")
    look = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=mesh, ElementIndex=0)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("CupLooks"), NewItem=look)
    cup_visual(g, index, cup)


def refill_broken(bp):
    """#3240: cups.js refill for a cup a Nerf dart broke (nerf_break.py BreakCup: hidden with what hangs under it, no
    collision): opening the cabinet brings it back to its shelf spot, empty and shown (the web takes a spare cup)."""
    me = pp.class_path(PATH)
    g, _ = pp.function(bp, "RefillBroken")
    # #3419. The furniture switch temporarily disables collision on every
    # cup. While it is off, opening the fixed cupboard must leave them alone.
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.op("Not_PreBool", A=g.pure("Actor:ActorHasTag", pc, Tag="lunden:furniture-off")))
    cup, index, _ = g.loop(g.get("Cups"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=cup))
    g.branch(g.op("Not_PreBool", A=g.pure("Actor:GetActorEnableCollision", target=cup)))
    g.run("Actor:K2_SetActorLocation", target=cup, NewLocation=g.item(g.get("CupHomes"), index), bSweep=False, bTeleport=True)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupAmounts"), Index=index, Item=0.0, bSizeToFit=False)
    g.run("Actor:SetActorEnableCollision", target=cup, bNewActorEnableCollision=True)
    g.run("Actor:SetActorHiddenInGame", target=cup, bNewHidden=False)
    box = g.item(g.get("CupBoxes"), index)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=True)
    # (the cup's own meshes again; the box's shape stays hidden as built)
    g.run("SceneComponent:SetHiddenInGame", target=g.pure("Actor:K2_GetRootComponent", target=cup), NewHidden=False, bPropagateToChildren=False)
    child, _, done = g.loop(g.pure("Actor:GetAttachedActors", target=cup, result="OutActors"))
    g.branch(g.op("Not_PreBool", A=g.op("EqualEqual_ObjectObject", A=child, B=box)))
    g.run("Actor:SetActorHiddenInGame", target=child, bNewHidden=False)
    g.run("SceneComponent:SetHiddenInGame", target=g.pure("Actor:K2_GetRootComponent", target=child), NewHidden=False, bPropagateToChildren=True)
    g = g.fork(done, 600)
    cup_visual(g, index)
    g.set("Refilled", g.op("Add_IntInt", A=g.get("Refilled"), B=1))


def machine_use(g, hit, jug, scoop, me):
    tank = g.branch(g.op("EqualEqual_ObjectObject", A=hit, B=g.get("MachineBox")))
    not_jug = g.branch(jug)
    poured = g.pure(me + ":PourWater", result="Changed")
    sound(g, me, "Pour", "pour", location(g, g.get("TankWaterMesh")), poured)  # Moccamaster.pourWater
    g.run(me + ":SaveCoffee")
    g.run(me + ":UpdateCoffee")
    g.ret(Used=poured)
    add = g.fork(not_jug, 600)
    no_grounds = add.branch(scoop)
    add.fork(no_grounds, 900).ret(Used=False)
    added = add.pure(me + ":AddGrounds", result="Changed")
    sound(add, me, "Scoop", "scoop", location(add, add.get("FilterGrounds")), added)  # Moccamaster.addScoop
    add.run(me + ":StartPuff", Play=added)  # #2875: and its puff of coffee dust
    add.run(me + ":SaveCoffee")
    add.run(me + ":UpdateCoffee")
    add.ret(Used=added)
    return g.fork(tank, 1250)


def player_dishes(g):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    component = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=DISHES)
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=component))
    return pp.cast_component(g, component, DISHES.rsplit(".", 1)[0]), absent


def cup_dish_functions(bp):
    me = pp.class_path(PATH)
    g, p = pp.function(bp, "SoilCup", [("Index", pp.INT)])
    dishes, _ = player_dishes(g)
    g.run(DISHES + ":Soil", target=dishes, Id=g.item(g.get("CupIds"), p["Index"]), Level=1)

    g, p = pp.function(bp, "RefuseDirtyCup", [("Cup", ACTOR)], [("Dirty", pp.BOOL)])
    dishes, absent = player_dishes(g)
    g.fork(absent, 350).ret(Dirty=False)
    index = pp.out(g.run(DISHES + ":Find", target=dishes, Thing=p["Cup"]), "Index")
    unknown = g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
    g.fork(unknown, 650).ret(Dirty=False)
    clean = g.branch(g.op("Greater_IntInt", A=g.item(g.get("Levels", DISHES, dishes), index), B=0))
    g.fork(clean, 900).ret(Dirty=False)
    g.run(DISHES + ":Refuse", target=dishes, Text="Diska den först")
    g.ret(Dirty=True)

    g, p = pp.function(bp, "PourOutCup", [("Cup", ACTOR)], [("Poured", pp.BOOL)])
    index = coffee_steam.local_value(pp, g, "CupIndex", pp.INT,
        g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("Cups"), ItemToFind=p["Cup"]))
    not_cup = g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
    empty = g.branch(g.op("Greater_DoubleDouble", A=g.item(g.get("CupAmounts"), index), B=0.01))
    g.fork(not_cup, 500).ret(Poured=False)
    g.fork(empty, 750).ret(Poured=False)
    for prop in ("CupAmounts", "CupMilk", "CupWhisky", "CupHeat"):
        g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(prop), Index=index, Item=0.0, bSizeToFit=False)
    sound(g, me, "Pour", "pour-out-cup", location(g, p["Cup"]))
    cup_visual(g, index)
    g.run(me + ":SaveCoffee")
    g.ret(Poured=True)


def cup_ring_function(bp):
    g, p = pp.function(bp, "RefreshCupRing", [("Index", pp.INT), ("Fill", pp.REAL)])
    dishes, _ = player_dishes(g)
    g.run(DISHES + ":CoverCupRing", target=dishes, Cup=g.item(g.get("Cups"), p["Index"]), Fill=p["Fill"])


def use_coffee(bp, tap_class):
    me = pp.class_path(PATH)
    g, p = pp.function(bp, "UseCoffee", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Used", pp.BOOL), ("GrabOverride", ACTOR), ("PutBack", pp.BOOL)])
    hit, held = p["Hit"], p["Held"]
    landed = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=hit))
    g.fork(landed, 450).ret(Used=False)
    # E at the basin pours out a filled cup. With an empty cup it falls through to the hand's wash action.
    pour = g.branch(g.op("BooleanAND", A=p["HasHeld"], B=g.op("EqualEqual_ObjectObject", A=hit, B=g.get("TapBox"))))
    emptied = g.run(me + ":PourOutCup", Cup=held)
    left = g.branch(pp.out(emptied, "Poured"))
    g.ret(Used=True)
    next_action = g.at(g.g.add_branch_node())
    pp.feed(next_action, "Condition", True)
    for unused in (pour, left):
        pp.link(unused, pp.inp(next_action, "execute"))
    g = g.fork(pp.out(next_action, "then"), 100)
    jug = g.op("BooleanAND", A=p["HasHeld"], B=g.op("EqualEqual_ObjectObject", A=held, B=g.get("Jug")))
    scoop = g.op("BooleanAND", A=p["HasHeld"], B=g.op("EqualEqual_ObjectObject", A=held, B=g.get("Scoop")))
    tap = g.op("EqualEqual_ObjectObject", A=hit, B=g.get("TapBox"))
    fill = g.branch(g.op("BooleanAND", A=jug, B=tap))
    tap_actor = g.pure("Actor:GetAttachParentActor", target=hit)
    typed = g.cast(tap_actor, ["CastToActor"], u.Actor.static_class(), tap_class)
    tap_path = tap_class.get_path_name()
    running = g.get("TargetOpen", tap_path, typed)
    full_jug = g.op("GreaterEqual_DoubleDouble", A=g.get("JugWater"), B=0.98)
    filling = g.branch(g.op("BooleanAND", A=running, B=full_jug))
    # Once full, the same control shuts the tap using its ordinary action.
    g.run(tap_path + ":ToggleDoor", target=typed)
    g.ret(Used=True)
    g = g.fork(filling, 750)
    changed = g.pure(me + ":FillJug", result="Changed", TapRunning=running)
    sound(g, me, "Click", "click-fill", g.get("MachineSpot"), changed)  # Moccamaster.fillJug: at the brewer, as the web
    g.run(me + ":SaveCoffee")
    g.run(me + ":UpdateCoffee")
    g.ret(Used=changed)

    g = g.fork(fill, 850)
    g = machine_use(g, hit, jug, scoop, me)
    switch = g.branch(g.op("EqualEqual_ObjectObject", A=hit, B=g.get("SwitchBox")))
    sound(g, me, "Click", "click-switch", g.get("MachineSpot"))  # toggle(): also when it refuses (no water, coffee or mains)
    g.run(me + ":ToggleBrew", Powered=powered(g), JugAtHome=at_home(g, g.get("Jug"), g.get("JugHome")))
    g.run(me + ":SaveCoffee")
    g.run(me + ":UpdateCoffee")
    g.ret(Used=True)

    g = g.fork(switch, 1750)
    cabinet = g.branch(g.op("EqualEqual_ObjectObject", A=hit, B=g.get("CabinetBox")))
    cup_back = g.branch(g.op("BooleanAND", A=g.get("CabinetOpen"), B=g.op("BooleanAND", A=p["HasHeld"],
        B=g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("Cups"), ItemToFind=held))))
    dirty = g.run(me + ":RefuseDirtyCup", Cup=held)
    clean = g.branch(pp.out(dirty, "Dirty"))
    g.ret(Used=True)
    g.fork(clean, 1950).ret(Used=False, PutBack=True)
    g = g.fork(cup_back, 2050)
    g.set("CabinetOpen", g.op("Not_PreBool", A=g.get("CabinetOpen")))
    shut = g.branch(g.get("CabinetOpen"))
    g.run(me + ":RefillBroken")  # #3240: a cup a dart broke is back on its shelf
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(shut, pp.inp(join, "execute"))
    sound(g, me, "Click", "click-cupboard", location(g, g.get("CabinetDoor")))  # cups.js: the wall cabinet's door
    angle = g.op("SelectFloat", A=g.get("DoorYaw"), B=0, bPickA=g.get("CabinetOpen"))
    g.run("Actor:K2_SetActorRotation", target=g.get("CabinetDoor"),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=angle), bTeleportPhysics=False)
    g.ret(Used=True)

    g = g.fork(cabinet, 2150)
    jar = g.op("EqualEqual_ObjectObject", A=hit, B=g.get("JarBox"))
    scoop_box = g.op("EqualEqual_ObjectObject", A=hit, B=g.get("ScoopBox"))
    miss = g.branch(g.op("BooleanOR", A=jar, B=scoop_box))
    hands_free = g.op("Not_PreBool", A=p["HasHeld"])
    allowed = g.branch(g.op("BooleanOR", A=hands_free, B=scoop))
    g.fork(allowed, 2750).ret(Used=False)
    full = g.branch(g.get("ScoopFull"))
    jar_at = location(g, g.pure("Actor:GetAttachParentActor", target=g.get("JarBox")))
    sound(g, me, "Click", "click-jar", jar_at, scoop)  # CoffeeJar.press: a full scoop hung back
    g.ret(Used=False, PutBack=scoop)
    refill = g.fork(full, 2950)
    refill.run(me + ":FillScoop")
    sound(refill, me, "ScoopFill", "scoop-fill", location(refill, refill.pure("Actor:GetAttachParentActor",
                                                                             target=refill.get("JarBox"))))
    refill.run(me + ":SaveCoffee")
    refill.run(me + ":UpdateCoffee")
    refill.ret(Used=scoop, GrabOverride=refill.get("ScoopBox"))

    g = g.fork(miss, 3300)
    box, index, done = g.loop(g.get("CupBoxes"))
    g.branch(g.op("EqualEqual_ObjectObject", A=hit, B=box))
    cup = g.pure("Actor:GetAttachParentActor", target=box)
    home = at_home(g, cup, g.item(g.get("CupHomes"), index))
    closed = g.op("BooleanAND", A=home, B=g.op("Not_PreBool", A=g.get("CabinetOpen")))
    visible = g.branch(closed)
    g.ret(Used=True)
    g = g.fork(visible, 3650)
    carrying_jug = g.branch(g.op("BooleanAND", A=jug, B=g.op("Not_PreBool", A=home)))
    g.fork(carrying_jug, 3800).ret(Used=False)
    # #2341: the jug on a full cup falls through to BP_LundenDrinks.UseDrinks, which runs it over (Cup.overflow)
    over = g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=jug, B=g.op("BooleanAND", A=g.op(
        "GreaterEqual_DoubleDouble", A=g.item(g.get("CupAmounts"), index), B=coffee_milk.FULL),
        B=g.op("GreaterEqual_DoubleDouble", A=g.get("JugCoffee"), B=coffee_milk.OVERFLOW_JUG)))))
    g.fork(over, 3950).ret(Used=False)
    filled = g.run(me + ":ServeCoffee", CupFill=g.item(g.get("CupAmounts"), index))
    served = pp.out(filled, "Changed")
    sound(g, me, "Pour", "pour-cup", location(g, cup), served)  # Cup.pourFrom(jug); too little in the jug: a click
    sound(g, me, "Click", "click-cup", location(g, cup), g.op("Not_PreBool", A=served))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupAmounts"), Index=index, Item=pp.out(filled, "Fill"), bSizeToFit=False)
    g.run(me + ":SaveCoffee")
    cup_visual(g, index, g.item(g.get("CupLiquids"), index))
    g.ret(Used=True)
    g.fork(done, 4150).ret(Used=False)


def drink_held_coffee(bp):
    """#2835: sip coffee from a held mug (src/cups.js Cup.use, CUPS.sip per click/RT).

    Called by BP_LundenDrinks.DrinkHeld when the held actor is not a drinking glass, so left-click / RT
    drinks without modifying BPC_LundenHand. Records CoffeeSips / CoffeeDrunkTotal for BP_LundenTurbo.
    """
    me = pp.class_path(PATH)
    g, p = pp.function(bp, "DrinkHeldCoffee", [("Held", ACTOR)], [("Used", pp.BOOL), ("Drunk", pp.REAL)])
    held = p["Held"]
    g.set("FoundCup", -1)
    invalid = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=held))
    g.fork(invalid, 450).ret(Used=False, Drunk=0.0)
    box, index, done = g.loop(g.get("CupBoxes"))
    cup = g.pure("Actor:GetAttachParentActor", target=box)
    g.branch(g.op("EqualEqual_ObjectObject", A=cup, B=held))
    g.set("FoundCup", index)
    g = g.fork(done, 700)
    not_cup = g.branch(g.op("GreaterEqual_IntInt", A=g.get("FoundCup"), B=0))
    g.fork(not_cup, 1000).ret(Used=False, Drunk=0.0)
    now = g.pure("GameplayStatics:GetTimeSeconds")
    busy = g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextSip")))
    g.fork(busy, 1250).ret(Used=True, Drunk=0.0)
    fill = g.item(g.get("CupAmounts"), g.get("FoundCup"))
    empty = g.branch(g.op("Greater_DoubleDouble", A=fill, B=0.01))
    g.fork(empty, 1500).ret(Used=True, Drunk=0.0)
    # Store the sip amount before changing CupAmounts (pure pins re-evaluate after Array_Set).
    g.set("LastSipAmount", g.op("FMin", A=g.get("SipAmount"), B=g.item(g.get("CupAmounts"), g.get("FoundCup"))))
    was = coffee_steam.local_value(pp, g, "SipFill", pp.REAL, g.item(g.get("CupAmounts"), g.get("FoundCup")))
    milk = coffee_steam.local_value(pp, g, "SipMilk", pp.REAL, g.op(
        "FClamp", Value=g.item(g.get("CupMilk"), g.get("FoundCup")), Min=0, Max=was))
    left = g.op("Subtract_DoubleDouble", A=was, B=g.get("LastSipAmount"))
    new_fill = coffee_steam.local_value(pp, g, "SipLeft", pp.REAL, g.op(
        "SelectFloat", A=0.0, B=left, bPickA=g.op("LessEqual_DoubleDouble", A=left, B=0.01)))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupAmounts"), Index=g.get("FoundCup"), Item=new_fill,
          bSizeToFit=False)
    # #2913: Contents.sip drinks every part in proportion; only the coffee share counts as coffee (Cup.use, Kaffeturbo)
    whisky = coffee_steam.local_value(pp, g, "SipWhisky", pp.REAL, g.op(
        "FClamp", Value=g.item(g.get("CupWhisky"), g.get("FoundCup")), Min=0,
        Max=g.op("Subtract_DoubleDouble", A=was, B=milk)))
    black = coffee_steam.local_value(pp, g, "SipBlack", pp.REAL, g.op(
        "Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=was, B=milk), B=whisky))
    # main.js onSip: coffee with whisky in it counts as kaffekask (#169), else the biggest part
    kind = coffee_steam.local_value(pp, g, "SipKind", pp.STRING, g.op("SelectString", A="kask", B=g.op(
        "SelectString", A="coffee", B=g.op("SelectString", A="milk", B="whisky",
                                           bPickA=g.op("GreaterEqual_DoubleDouble", A=milk, B=whisky)),
        bPickA=g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=black, B=milk),
                    B=g.op("GreaterEqual_DoubleDouble", A=black, B=whisky))),
        bPickA=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=black, B=0.005),
                    B=g.op("Greater_DoubleDouble", A=whisky, B=0.005))))
    g.run(me + ":CountStat", Key=kind, Amount=1)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupWhisky"), Index=g.get("FoundCup"), Item=g.op(
        "Multiply_DoubleDouble", A=whisky, B=g.op("Divide_DoubleDouble", A=new_fill, B=g.op("FMax", A=was, B=0.001))),
        bSizeToFit=False)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupMilk"), Index=g.get("FoundCup"), Item=g.op(
        "Multiply_DoubleDouble", A=milk, B=g.op("Divide_DoubleDouble", A=new_fill, B=g.op("FMax", A=was, B=0.001))),
        bSizeToFit=False)
    g.run(me + ":SoilCup", Index=g.get("FoundCup"))
    cup_visual(g, g.get("FoundCup"), g.item(g.get("CupLiquids"), g.get("FoundCup")))
    g.set("NextSip", g.op("Add_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("SipSeconds")))
    g.set("CoffeeSips", g.op("Add_IntInt", A=g.get("CoffeeSips"), B=1))
    g = shared_mouth.send(g, "sip")  # #3224: src/cups.js sip: sfx.mouth('sip')
    coffee = g.op("Multiply_DoubleDouble", A=g.get("LastSipAmount"), B=g.op(
        "Divide_DoubleDouble", A=black, B=g.op("FMax", A=was, B=0.001)))
    g.set("CoffeeDrunkTotal", g.op("Add_DoubleDouble", A=g.get("CoffeeDrunkTotal"), B=coffee))
    g.run(me + ":SaveCoffee")
    g.ret(Used=True, Drunk=g.get("LastSipAmount"))


def cup_sip_spec():
    data = json.loads(TURBO_CONTRACT.read_text(encoding="utf-8"))
    return float(data["cup"]["sip"]), float(data["cup"]["sipCooldown"])


def build_blueprint(spec):
    assets, bp_lib = pp.ASSETS, pp.BP
    sip_amount, sip_seconds = cup_sip_spec()
    sources = (Path(__file__), Path(coffee_audio.__file__), Path(coffee_brew.__file__), Path(coffee_save.__file__),
               Path(coffee_steam.__file__), Path(coffee_milk.__file__), Path(coffee_share.__file__), Path(pp.__file__))
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)
    dimensions = [spec["jug"]["height"], spec["machine"]["tank"]["height"], sip_amount, sip_seconds, coffee_steam.spec(),
                  coffee_milk.spec()]
    signature = hashlib.sha256(code + json.dumps(dimensions).encode()).hexdigest()
    bp = assets.load_asset(PATH) if assets.does_asset_exist(PATH) else None
    if bp and assets.get_metadata_tag(bp, STAMP) == signature:
        return bp.generated_class()
    if bp and tracked_assets.keep_committed(PATH, assets.get_metadata_tag(bp, STAMP), signature, "coffee"):  # #3059
        return bp.generated_class()
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if bp_lib.find_graph(bp, name):
                bp_lib.remove_function_graph(bp, name)
        bp_lib.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    variables = {**VARIABLES, **AUDIO, **coffee_steam.variables(pp), **coffee_milk.variables(pp, u), **coffee_share.VARIABLES}
    for mesh in ("JugCoffeeMesh", "JugWaterMesh", "TankWaterMesh"):
        variables[mesh + "AtFull"] = pp.VEC
        for axis in "XYZ":
            variables[mesh + "Scale" + axis] = pp.REAL
    pp.variables(bp, variables)
    sound_functions(bp)
    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' life.bump (TickBrew counts `brews`)
    coffee_brew.build(bp)
    coffee_save.build(bp)
    cup_ring_function(bp)
    coffee_milk.build(bp, pp, u, lambda g, name, kind, source: coffee_steam.local_value(pp, g, name, kind, source),
                      pp.class_path(PATH))  # #2913 (before the cup functions, which call ShowCup)
    for name in (*variables, *coffee_brew.CONFIG, "JugCoffee"):  # (#2341: test_coffee_kask fills the jug as a shortcut)
        bp_lib.set_blueprint_variable_instance_editable(bp, name, True)
    find_fixtures(bp)
    update_visuals(bp, spec)
    refresh_moved(bp)
    restore_cup_visuals(bp)
    coffee_milk.build_into(bp, pp, u, lambda g, name, kind, source: coffee_steam.local_value(pp, g, name, kind, source),
                           pp.class_path(PATH))  # #2341 (after UpdateCoffee, which it calls)
    coffee_steam.build(bp, pp)  # #2875 (before use_coffee, which calls StartPuff)
    tap = u.load_class(None, DOOR)
    cup_dish_functions(bp)
    refill_broken(bp)  # #3240 (before use_coffee, which calls it)
    use_coffee(bp, tap)
    drink_held_coffee(bp)
    coffee_share.build_functions(bp, pp.class_path(PATH) + ":")  # #2775: the shared room's cups and jug

    me = pp.class_path(PATH)
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":FindFixtures")
    g.run(me + ":RestoreCoffee")
    g.run(me + ":UpdateCoffee")
    g.run(me + ":RestoreCupVisuals")
    tick = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    supply = powered(g)
    g.run(me + ":SoundBrew", Powered=supply)
    g.run(me + ":TickCoffeeEffects", Delta=pp.out(tick, "DeltaSeconds"))  # #2875: steam and the puff
    g.branch(g.get("Brewing"))
    g.run(me + ":TickBrew", Delta=pp.out(tick, "DeltaSeconds"), Powered=powered(g),
          JugAtHome=at_home(g, g.get("Jug"), g.get("JugHome")))
    g.run(me + ":UpdateCoffee")
    powered_tick = g.op("BooleanOR", A=supply, B=g.op("Not_PreBool", A=g.get("Brewing")))
    g.branch(powered_tick)
    g.run(me + ":CheckpointCoffee")
    pp.event(g, bp, "Add Event|Event EndPlay", "ReceiveEndPlay", 1000)
    g.run(me + ":SaveCoffee")
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    for name, value in {"SipAmount": sip_amount, "SipSeconds": sip_seconds, "NextSip": -1.0, "FoundCup": -1,
                        "PuffAge": -1.0}.items():
        defaults.set_editor_property(name, value)
    assets.set_metadata_tag(bp, STAMP, signature)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def build_level(cls, spec):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    zone = spec["zone"]
    source = f"/Game/Lunden/Generated/{zone}/Level_{zone}"
    # Save As cannot replace an existing world. Release the active world and
    # clear only our derived package, as the other generated levels do.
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
    kitchen = actors.spawn_actor_from_class(cls, u.Vector())
    kitchen.set_actor_label("L1007 coffee")
    kitchen.tags = [u.Name("lunden:coffee")]

    def root(name, row):
        anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*row["position"]))
        anchor.set_actor_label(name)
        if not anchor.root_component:
            raise RuntimeError("The coffee root needs a movable scene component: " + name)
        anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        for id_ in row["parts"]:
            attach(by_id[id_], anchor)
        return anchor

    def pick(label, tag, parent, row):
        box = row["pick"]
        return visibility_pick(actors, parent, label, tag, box["centre"],
                               [max(3.0, axis) for axis in box["halfCm"]])

    def tool(row):
        id_ = row["id"]
        actor = root(id_, row)
        return actor, pick(id_ + " grab", "carry:" + id_, actor, row)

    def component(actor, name, id_):
        visual = by_id[id_]
        attach(visual, actor)
        kitchen.set_editor_property(name, visual)
        return visual

    def volume(actor, name, id_):
        visual = component(actor, name, id_)
        where = visual.root_component.get_editor_property("relative_location")
        scale = visual.root_component.get_editor_property("relative_scale3d")
        kitchen.set_editor_property(name + "AtFull", where)
        for axis in "XYZ":
            kitchen.set_editor_property(name + "Scale" + axis, getattr(scale, axis.lower()))
        visual.set_actor_hidden_in_game(True)

    cabinet = spec["cabinet"]["door"]
    door = root("Coffee cupboard door", cabinet)
    box = pick("Coffee cupboard grip", "coffee:cabinet", door, cabinet)
    machine = spec["machine"]
    brewer = root("Coffee maker", machine)
    # Aim at the reservoir or filter body. A box around the whole brewer
    # would intercept the first-person ray to both the jug and the switch.
    centre, half = machine["pick"]["centre"], machine["pick"]["halfCm"]
    jug_pick = spec["jug"]["pick"]
    low = jug_pick["centre"][2] + jug_pick["halfCm"][2] + 1
    high = centre[2] + half[2]
    machine_box = visibility_pick(actors, brewer, "Coffee maker use", "coffee:maker",
                                  [*centre[:2], (low + high) / 2], [*half[:2], (high - low) / 2])
    switch = by_id[machine["switch"]["part"]]
    light = by_id[machine["switch"]["onPart"]]
    light.set_actor_hidden_in_game(True)
    switch_box = visibility_pick(actors, switch, "Coffee power switch", "coffee:switch",
                                 machine["switch"]["position"], (1, 2.5, 1.5))
    jar = spec["jar"]
    lid = root("Coffee jar lid", jar["lid"])
    jar_box = pick("Coffee jar use", "coffee:jar", root("Coffee jar", jar), jar)
    scoop, scoop_box = tool(spec["scoop"])
    jug, _ = tool(spec["jug"])
    volume(jug, "JugCoffeeMesh", spec["jug"]["coffee"])
    volume(jug, "JugWaterMesh", spec["jug"]["water"])
    volume(brewer, "TankWaterMesh", machine["tank"]["water"])
    for actor, prop, id_ in ((scoop, "ScoopGrounds", spec["scoop"]["grounds"]),
                             (brewer, "FilterGrounds", machine["filter"]["grounds"])):
        component(actor, prop, id_).set_actor_hidden_in_game(True)
    cup_boxes, cup_liquids, cup_homes, cup_steams, cup_discs = [], [], [], [], []
    cups, cup_ids = [], []
    waves = coffee_audio.build(PROJECT, float(spec["brewSeconds"]))
    steam_mesh, puff_mesh = coffee_steam.build_assets()  # #2875
    for row in spec["cups"]:
        cup, grab = tool(row)
        cup.tags = [u.Name(row["id"])]
        ring = by_id[row["ring"]]
        attach(ring, cup)
        ring.tags = [u.Name("dishRing:" + row["id"])]
        ring.root_component.set_visibility(False)
        cups.append(cup)
        cup_ids.append(row["id"])
        liquid = by_id[row["liquid"]]
        attach(liquid, cup)
        cup_discs.append(liquid.root_component.get_editor_property("relative_location"))  # #2913: the disc at fill 1
        # the steam rides with the cup from its base; the shader lifts it to the coffee's surface
        cup_steams.append(coffee_steam.place(actors, steam_mesh, row["id"] + " steam", coffee_steam.cup_base(row), cup, attach))
        liquid.set_actor_hidden_in_game(True)
        cup_boxes.append(grab)
        cup_liquids.append(liquid)
        cup_homes.append(u.Vector(*row["position"]))
    # the dust falls from 2 cm over the basket's rim: 4.5 cm over the full filter's grounds (Moccamaster.showLevels)
    grounds = kitchen.get_editor_property("FilterGrounds")
    puff = coffee_steam.place(actors, puff_mesh, "Coffee dust puff",
                              coffee_steam.top_of(grounds, coffee_steam.STEAM["basket"]), brewer, attach)

    sip_amount, sip_seconds = cup_sip_spec()
    for key, value in {
        "OriginalTag": u.Name(spec["original"]), "OriginalPartsTag": u.Name("parent:" + spec["original"]),
        "TapTag": u.Name("tap-use:" + spec["tap"]),
        "BrewSeconds": float(spec["brewSeconds"]), "MaxScoops": spec["maxScoops"],
        "PotSharePerCup": float(spec["potSharePerCup"]), "CabinetDoor": door, "CabinetBox": box,
        "DoorYaw": float(cabinet["openYaw"]), "MachineBox": machine_box, "SwitchBox": switch_box,
        "SwitchOff": switch, "SwitchOn": light, "JarBox": jar_box, "JarLid": lid,
        "Scoop": scoop, "ScoopBox": scoop_box, "Jug": jug, "ScoopHome": u.Vector(*spec["scoop"]["position"]),
        "JugHome": u.Vector(*spec["jug"]["position"]), "CupBoxes": cup_boxes, "CupLiquids": cup_liquids,
        "Cups": cups, "CupIds": cup_ids, "CupDesigns": [row["design"] for row in spec["cups"]],  # #2775 (cups.js design)
        "CupHomes": cup_homes, "CupAmounts": [0.0] * len(cup_boxes),
        "SipAmount": sip_amount, "SipSeconds": sip_seconds, "NextSip": -1.0, "FoundCup": -1,
        "MachineSpot": u.Vector(*machine["position"]),
        "CupSteams": cup_steams, "CupHeat": [0.0] * len(cup_steams), "CupWas": [0.0] * len(cup_steams),
        "CupSteamLevel": [0.0] * len(cup_steams), "CupLean": [u.Vector()] * len(cup_steams),
        "CupLast": [c.get_world_location() for c in cup_steams], "PuffMesh": puff, "PuffAge": -1.0, "Puffs": 0,
        "CupWhisky": [0.0] * len(cup_boxes),
        "CupMilk": [0.0] * len(cup_boxes), "CupMilkWas": [0.0] * len(cup_boxes), "CupLiquidAtFull": cup_discs,
        **coffee_milk.defaults(u, coffee_steam.spec()["steam"]["surfaceSpan"]),
        **{prop: waves[effect] for effect, prop in SOUNDS.items()},
    }.items():
        kitchen.set_editor_property(key, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    spec = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]["coffee"]
    cls = build_blueprint(spec)
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_coffee.umap"
    stamp = level.with_name("build-stamp.json")
    inputs = {
        "importFingerprint": imported["contentFingerprint"],
        "importGlb": imported["export"]["sha256"],
        "blueprint": pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP),
        "engine": u.SystemLibrary.get_engine_version(),
        "recipe": spec,
    }
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_COFFEE_BUILD_OK (unchanged)")
            return
    build_level(cls, spec)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_COFFEE_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
