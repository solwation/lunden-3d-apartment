"""#2341: the fish fingers in the shared room (main.js fishShare / shareFish, src/fishfingers.js), on BP_LundenOven.

The web makes fish fingers on demand out of the carton and shares each as `x<i>` (its index in the pack's pool): a player
who takes one out uses the first finger of his pool that is in the box and not out by somebody else's doing. Unreal has
one fish finger of its own (BP_LundenHob's Fish, counted out of the pack by FishTaken) and SLOTS view-only fingers:

- Our finger has no fixed room id. BPC_LundenSharedThings gives it the first `x<i>` the room has at home (or one the
  room still says is ours) when it leaves the pack (its `Pool` "x", Claim), and keeps it until somebody else takes it:
  then it is out of ours (ShareOther: back hidden, counted again below) and the room's finger is shown by that slot.
- Slot i (`kitchen-fish-finger-room-<i>`, no hand item) shows the room's `x<i>` of another player (ShareMirror): lying
  somewhere it lies there here with its bites and cooking, held or at home it is not seen. Out of the room's carton by
  somebody else (held or lying) it counts our pack down once (fishShare.out, `sharedOut`); back home not eaten (`used`)
  it counts it up again (fishShare.home). Lying, its grab box is on: E with an empty hand takes it over (TakeRoomFish,
  build_hand.py's TryUse; the web's take of any finger lying out): our one finger becomes it (its bites and cooking, at its
  place) unless ours is out already ("Lägg tillbaka fiskpinnen du har tagit först"), and BPC_LundenSharedThings gives ours
  the slot's id (FishTakeOver) before it tells the take; the pack's count stays, the room's finger was counted out already.
- What a lying finger carries: `{"b":<bites>,"c":<cooking in eighths of FISH.fry.seconds>}` (fishShare.save), none in
  the pack. Eaten, ours goes home `used` (ShareUsed: the room tells it as `x`: 1, fishShare.usedUp), so the others do
  not count it back into their carton.
"""
import unreal as u

import player_parts as pp
from build_coffee import visibility_pick
from build_pilot_doors import attach

SLOTS = 8  # the room's x0 … x7 are shown (THING_SYNC.max.x is 40; *guess*: a few players with a finger or two each)
OWN = "kitchen-fish-finger"  # export-hob.js FISH_ID, the hob's one finger
OVEN_PATH = "/Game/Lunden/Kitchen/BP_LundenOven"
POOL = "x"  # src/config.js THING_SYNC.max: `x` the fish fingers by their index in the carton's pool
ACTOR = pp.BP.get_object_reference_type(u.Actor)
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic)
Q = "%22"  # a quote as the launcher's bridge carries it (PresencePacket.EncodeName)
S = "KismetStringLibrary:"
OWN_FUNCTIONS = ("FishShareData", "FishShareLoad", "FishShareOther", "FishShareSpent", "FishRoomShape", "TakeRoomFish")
# what BPC_LundenSharedThings calls on the oven (the fries' through fryer_fries.SHARE_FUNCTIONS)
FUNCTIONS = (*OWN_FUNCTIONS, "ShareData", "ShareLoad", "ShareOther", "ShareSpent", "ShareUsed", "ShareMirror")


def room_ids():
    """{carry id: room id} of the view-only slots, in slot order."""
    return {f"{OWN}-room-{i}": f"{POOL}{i}" for i in range(SLOTS)}


def variables():
    return {"FishRoom": pp.array(ACTOR), "FishRoomParts": pp.array(ACTOR), "FishRoomMids": pp.array(MID),
            "FishRoomOut": pp.array(pp.BOOL), "FishEaten": pp.BOOL, "FishRoomSlot": pp.INT, "FishShareText": pp.STRING,
            # #2341: taking another player's finger over: the slots' grab boxes, what a lying one carries, the slot ours
            # takes the id of (-1 none; BPC_LundenSharedThings reads and clears it), how many were taken over
            "FishRoomBoxes": pp.array(ACTOR), "FishRoomData": pp.array(pp.STRING), "FishRoomLying": pp.array(pp.BOOL),
            "FishTakeOver": pp.INT, "FishTakenOver": pp.INT}


def place(actors, home, mesh_path):
    """The view-only slots in the oven's level: a TargetPoint root per slot (the room's pose of the web's FishFinger
    model), the hob's fish finger mesh on it (hidden; FishRoomShape gives it the hob's part's place on its root) and a
    grab box with the carry tag BPC_LundenSharedThings finds it by (never enabled: nobody takes it here)."""
    mesh = u.load_asset(mesh_path)
    if not mesh:
        raise RuntimeError("The hob's fish finger mesh is missing: " + mesh_path)
    roots, parts, boxes = [], [], []
    for i, item in enumerate(room_ids()):
        at = home + u.Vector(0, 3 * i, -30)  # (under the oven's floor, out of sight until the room shows one)
        root = actors.spawn_actor_from_class(u.TargetPoint, at)
        root.set_actor_label(f"Room fish finger {i}")
        root.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        part = actors.spawn_actor_from_class(u.StaticMeshActor, at)
        part.set_actor_label(f"Room fish finger {i} mesh")
        component = part.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(mesh)
        component.set_collision_profile_name("NoCollision")
        part.set_actor_enable_collision(False)
        part.set_actor_hidden_in_game(True)
        attach(part, root)
        box = visibility_pick(actors, root, f"Room fish finger {i} grab", "carry:" + item, (at.x, at.y, at.z), (2.0, 2.0, 2.0))
        box.set_actor_enable_collision(False)  # (ShareMirror turns it on while the room's finger lies here)
        boxes.append(box)
        roots.append(root)
        parts.append(part)
    return {"FishRoom": roots, "FishRoomParts": parts, "FishRoomOut": [False] * SLOTS, "FishRoomBoxes": boxes,
            "FishRoomData": [""] * SLOTS, "FishRoomLying": [False] * SLOTS, "FishTakeOver": -1}


def merge(g, *pins):
    """One exec line again from several (a Branch on true that every pin enters)."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def parse(g, data):
    """(bites, cook in eighths) of `{%22b%22:<b>,%22c%22:<c>}` (none or malformed: 0, 0; the web's order)."""
    bites = g.pure(S + "Conv_StringToInt", InString=g.pure(S + "RightChop", SourceString=data, Count=len(f"{{{Q}b{Q}:")))
    token = f"{Q}c{Q}:"
    at = g.pure(S + "FindSubstring", SearchIn=data, Substring=token, bUseCase=True, bSearchFromEnd=False, StartPosition=-1)
    c = g.pure(S + "Conv_StringToDouble", InString=g.pure(S + "RightChop", SourceString=data, Count=g.op("Add_IntInt", A=at, B=len(token))))
    return bites, g.op("SelectFloat", A=0.0, B=c, bPickA=g.op("Less_IntInt", A=at, B=0))


def crumbs(g, cook):
    """src/fishfingers.js paint as build_oven.paint: pale → golden over FISH.fry.seconds, golden → dark burnAt → burnt."""
    golden = g.op("LinearColorLerp", A=g.get("White"), B=g.get("Golden"),
                  Alpha=g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=cook, B=g.get("FishSeconds")), Min=0, Max=1))
    burnt = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=g.get("FishBurnAt")),
                                      B=g.op("Subtract_DoubleDouble", A=g.get("FishBurnt"), B=g.get("FishBurnAt"))), Min=0, Max=1)
    return g.op("LinearColorLerp", A=golden, B=g.get("Dark"), Alpha=burnt)


def build(bp, me, names):
    hob_path = names.hob.get_path_name()

    def hob(g, name):
        return names.hob_get(g, name)

    def own(g, thing):
        return g.op("EqualEqual_ObjectObject", A=thing, B=hob(g, "Fish"))

    def cat(g, *parts):
        out = parts[0]
        for part in parts[1:]:
            out = g.pure(S + "Concat_StrStr", A=out, B=part)
        return out

    # FishShareData(Thing) -> Data: our finger out of its pack, its bites and cooking (fishShare.save); none in the pack
    g, p = pp.function(bp, "FishShareData", [("Thing", ACTOR)], [("Data", pp.STRING)])
    g.set("FishShareText", "")
    g.branch(g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")), B=own(g, p["Thing"])))
    g.branch(hob(g, "FishOut"))
    eighths = g.op("Round", A=g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble", A=g.get("FishCook"), B=g.get("FishSeconds")), B=8.0))
    cook = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Clamp", Value=eighths, Min=0, Max=32)), B=8.0)
    bites = g.op("Clamp", Value=g.get("FishBitten"), Min=0, Max=g.op("Subtract_IntInt", A=g.get("FishBites"), B=1))
    g.set("FishShareText", cat(g, f"\t{{{Q}b{Q}:", g.pure(S + "Conv_IntToString", InInt=bites), f",{Q}c{Q}:",
                               g.pure(S + "Conv_DoubleToString", InDouble=cook), "}"))
    g.ret(Data=g.get("FishShareText"))

    # FishShareLoad(Thing, Data): the room lays our finger somewhere with what it carries (fishShare.load); none: nothing
    # here (sent home, ShareSpent hides it)
    g, p = pp.function(bp, "FishShareLoad", [("Thing", ACTOR), ("Data", pp.STRING)])
    g.branch(g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")), B=own(g, p["Thing"])))
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["Data"], B=""))
    bites, cook = parse(g, p["Data"])
    g.set("FishBitten", g.op("Clamp", Value=bites, Min=0, Max=g.op("Subtract_IntInt", A=g.get("FishBites"), B=1)))
    g.set("FishCook", g.op("Multiply_DoubleDouble", A=g.op("FClamp", Value=cook, Min=0.0, Max=4.0), B=g.get("FishSeconds")))
    for flag in ("FishOnTray", "FishInPan", "FishInFryer"):
        g.set(flag, False)
    g.set("FishOut", True, hob_path, g.get("Hob"))

    # FishShareOther(Thing, Other): somebody else holds our finger: it is out of ours (fishShare.away; we had counted it
    # out of the pack already, and the room's slot counts it again: one back here)
    g, p = pp.function(bp, "FishShareOther", [("Thing", ACTOR), ("Other", pp.BOOL)])
    g.branch(p["Other"])
    g.branch(g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")), B=own(g, p["Thing"])))
    g.branch(hob(g, "FishOut"))
    g.set("FishOut", False, hob_path, g.get("Hob"))
    g.set("FishTaken", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=hob(g, "FishTaken"), B=1)), hob_path, g.get("Hob"))
    g.set("FishEaten", False)

    # FishShareSpent(Thing): the room has our finger at home (a welcome without it): back hidden (fishShare.goHome, hide)
    g, p = pp.function(bp, "FishShareSpent", [("Thing", ACTOR)])
    g.branch(g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")), B=own(g, p["Thing"])))
    g.set("FishOut", False, hob_path, g.get("Hob"))

    # the oven's answers to BPC_LundenSharedThings: the fish finger's and the fries' (fryer_fries.share)
    g, p = pp.function(bp, "ShareData", [("Thing", ACTOR)], [("Data", pp.STRING)])
    fish = g.pure(me + ":FishShareData", result="Data", Thing=p["Thing"])
    fries = g.pure(me + ":FriesShareData", result="Data", Thing=p["Thing"])
    g.ret(Data=g.pure(S + "Concat_StrStr", A=fish, B=fries))
    for name, extra in (("ShareLoad", ("Data", pp.STRING)), ("ShareOther", ("Other", pp.BOOL)), ("ShareSpent", None)):
        inputs = [("Thing", ACTOR)] + ([extra] if extra else [])
        g, p = pp.function(bp, name, inputs)
        args = {"Thing": p["Thing"], **({extra[0]: p[extra[0]]} if extra else {})}
        g.run(me + ":Fish" + name, **args)
        g.run(me + ":Fries" + name, **args)

    # ShareUsed(Thing) -> Used: sent home because it was eaten (ThingShare's `usedUp`): our finger after its last bite,
    # a serving of fries always (a bunch never goes back in the basket)
    g, p = pp.function(bp, "ShareUsed", [("Thing", ACTOR)], [("Used", pp.BOOL)])
    fish = g.op("BooleanAND", A=g.get("FishEaten"), B=g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")),
                                                             B=own(g, p["Thing"])))
    served = g.op("GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("FriesBunches"), ItemToFind=p["Thing"]), B=0)
    g.ret(Used=g.op("BooleanOR", A=fish, B=served))

    # FishRoomShape(): once the hob is there, each slot's mesh where the hob's part lies on its own root, with its own
    # material to paint
    g, _ = pp.function(bp, "FishRoomShape")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("FishRoomMids")), B=0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")))
    source = g.item(hob(g, "FishParts"), 0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=source))
    relative = g.pure("SceneComponent:GetRelativeTransform", target=g.pure("Actor:K2_GetRootComponent", target=source))
    part, _, _ = g.loop(g.get("FishRoomParts"))
    g.run("Actor:K2_SetActorRelativeTransform", target=part, NewRelativeTransform=relative, bSweep=False, bTeleport=True)
    mesh = g.cast(part, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    component = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", mesh)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FishRoomMids"),
          NewItem=g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0))

    # ShareMirror(Thing, Mode, Used, Data): the room's `x<i>` of another player in slot i (BPC_LundenSharedThings.Mirror,
    # which has put a lying one where the room says)
    g, p = pp.function(bp, "ShareMirror", [("Thing", ACTOR), ("Mode", pp.STRING), ("Used", pp.BOOL), ("Data", pp.STRING)])
    g.set("FishRoomSlot", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("FishRoom"), ItemToFind=p["Thing"]))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("FishRoomSlot"), B=0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")))
    g.run(me + ":FishRoomShape")
    slot = g.get("FishRoomSlot")
    home = g.pure(S + "EqualEqual_StrStr", A=p["Mode"], B="home")
    was = g.item(g.get("FishRoomOut"), slot)
    # out of the room's carton by somebody else: ours one less, once (out); back home not eaten: one more (home)
    out_now = g.op("BooleanAND", A=g.op("Not_PreBool", A=home), B=g.op("Not_PreBool", A=was))
    back = g.op("BooleanAND", A=home, B=g.op("BooleanAND", A=was, B=g.op("Not_PreBool", A=p["Used"])))
    delta = g.op("Subtract_IntInt", A=g.op("SelectInt", A=1, B=0, bPickA=out_now), B=g.op("SelectInt", A=1, B=0, bPickA=back))
    g.set("FishTaken", g.op("Clamp", Value=g.op("Add_IntInt", A=hob(g, "FishTaken"), B=delta), Min=0, Max=hob(g, "FishCount")),
          hob_path, g.get("Hob"))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FishRoomOut"), Index=slot, Item=g.op("Not_PreBool", A=home),
          bSizeToFit=True)
    lying = g.pure(S + "EqualEqual_StrStr", A=p["Mode"], B="world")
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("FishRoomParts"), slot), bNewHidden=g.op("Not_PreBool", A=lying))
    # (lying, it can be taken over with E: its grab box on, what it carries kept)
    g.run("Actor:SetActorEnableCollision", target=g.item(g.get("FishRoomBoxes"), slot), bNewActorEnableCollision=lying)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FishRoomLying"), Index=slot, Item=lying, bSizeToFit=True)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FishRoomData"), Index=slot, Item=p["Data"], bSizeToFit=True)
    seen = g.branch(lying)
    bites, cook = parse(g, p["Data"])
    bitten = g.op("Conv_IntToDouble", InInt=g.op("Clamp", Value=bites, Min=0, Max=g.op("Subtract_IntInt", A=g.get("FishBites"), B=1)))
    left = g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=bitten,
                                                     B=g.op("Add_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("FishBites")), B=0.5)))
    g.run("Actor:SetActorScale3D", target=p["Thing"], NewScale3D=g.op("MakeVector", X=left, Y=1, Z=1))
    seconds = g.op("Multiply_DoubleDouble", A=g.op("FClamp", Value=cook, Min=0.0, Max=4.0), B=g.get("FishSeconds"))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.item(g.get("FishRoomMids"), slot),
          ParameterName="BaseColorFactor", Value=crumbs(g, seconds))
    merge(g, g.exec, seen)
    g.run(pp.class_path("/Game/Lunden/Kitchen/BP_LundenHob") + ":SaveHob", target=g.get("Hob"))


def take_over(bp, me, names):
    """TakeRoomFish(Hit) -> Used, Grab: E with an empty hand on another player's finger lying somewhere (a slot's grab box):
    ours becomes it there (its bites and cooking), out of the pack without counting it again (the room's was counted out),
    the slot empty; Grab is our finger's box for the hand to take. Ours already out: refused, Used."""
    hob_path = names.hob.get_path_name()
    g, p = pp.function(bp, "TakeRoomFish", [("Hit", ACTOR)], [("Used", pp.BOOL), ("Grab", ACTOR)])
    g.set("FishRoomSlot", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("FishRoomBoxes"), ItemToFind=p["Hit"]))
    none = g.branch(g.op("GreaterEqual_IntInt", A=g.get("FishRoomSlot"), B=0))
    slot = g.get("FishRoomSlot")
    gone = g.branch(g.op("BooleanAND", A=g.item(g.get("FishRoomLying"), slot), B=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob"))))
    out = g.branch(g.op("Not_PreBool", A=names.hob_get(g, "FishOut")))
    bites, cook = parse(g, g.item(g.get("FishRoomData"), slot))
    g.set("FishBitten", g.op("Clamp", Value=bites, Min=0, Max=g.op("Subtract_IntInt", A=g.get("FishBites"), B=1)))
    g.set("FishCook", g.op("Multiply_DoubleDouble", A=g.op("FClamp", Value=cook, Min=0.0, Max=4.0), B=g.get("FishSeconds")))
    for flag in ("FishOnTray", "FishInPan", "FishInFryer", "FishEaten"):
        g.set(flag, False)
    g.set("FishOut", True, hob_path, g.get("Hob"))
    g.run("Actor:K2_SetActorLocationAndRotation", target=names.hob_get(g, "Fish"),
          NewLocation=g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("FishRoom"), slot)),
          NewRotation=g.pure("Actor:K2_GetActorRotation", target=g.item(g.get("FishRoom"), slot)), bSweep=False, bTeleport=True)
    for array, value in (("FishRoomOut", False), ("FishRoomLying", False)):
        g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(array), Index=slot, Item=value, bSizeToFit=True)
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("FishRoomParts"), slot), bNewHidden=True)
    g.run("Actor:SetActorEnableCollision", target=p["Hit"], bNewActorEnableCollision=False)
    g.set("FishTakeOver", slot)
    g.set("FishTakenOver", g.op("Add_IntInt", A=g.get("FishTakenOver"), B=1))
    g.run(pp.class_path("/Game/Lunden/Kitchen/BP_LundenHob") + ":SaveHob", target=g.get("Hob"))
    g.ret(Used=False, Grab=names.hob_get(g, "FishBox"))
    r = g.fork(out, 600)
    r.run(me + ":Refuse", Text="Lägg tillbaka fiskpinnen du har tagit först")  # (BP_LundenHob's own text for the pack)
    r.ret(Used=True)
    merge(g, none, gone)
    g.ret(Used=False)


def hand_use(h, oven_cls, acted):
    """Chain on `h` in BPC_LundenHand.TryUse (#2341): an empty hand at another player's fish finger lying somewhere takes it
    over (BP_LundenOven.TakeRoomFish): the hand then takes our finger's box; a refusal is the E's answer."""
    path = pp.class_path(OVEN_PATH)
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=path)
    missing = h.branch(h.op("BooleanAND", A=h.pure("KismetSystemLibrary:IsValid", Object=found),
                            B=h.op("Less_IntInt", A=h.get("Held"), B=0)))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), oven_cls)
    uses = h.run(path + ":TakeRoomFish", target=typed, Hit=h.get("HitActor"))
    unused = h.branch(pp.out(uses, "Used"))
    acted(h)
    h = h.fork(unused, h.y + 250)
    grab = pp.out(uses, "Grab")
    same = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=grab))
    h.set("HitActor", grab)  # (our finger, where theirs lay: the hand's own take follows)
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    for pin in (same, missing):
        pp.link(pin, pp.inp(onward, "execute"))
    return h
