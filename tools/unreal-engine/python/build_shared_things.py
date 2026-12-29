"""Build #2616's BPC_LundenSharedThings: the hand's loose things shared with the web's players (src/thingshare.js).

    run-python.ps1 tools/unreal-engine/python/build_shared_things.py [<measurements.json>] [--check | --force]

The room (cloudflare/things.js) decides who holds a thing and where it lies. The launcher passes its states to the
game as `th` rows of the Shared table (unreal/Launcher/SharedRoom.cs) and sends the game's `shared\\tth` commands. This
component follows ThingShare: before the room's welcome and offline the player's own save decides; after it, what the
hand does is told to the room (take / put / home) and what the room says somebody else did moves the real thing:
held by another player, it is hidden at home and cannot be taken; lying where somebody put it, it lies there here too.
#3007: the basketball in the air or rolling back is still its thrower's ('held', main.js's `mode` for 'o0'), so the room hears
one put where it comes to rest, not its flight; put somewhere by the room it stops there (the 'o0' `lie`): BP_LundenBasketball's
Airborne and Laid.
Contents (src/thingcontents.js, the `save` / `load` of main.js's register): a thing's own Blueprint answers ShareData(Thing)
('' for things not its own), ShareLoad(Thing, Data) and ShareOther(Thing, Other) (CONTENTS). What a lying thing carries is
told again when it changes (ThingShare.update compares `save` while it stands); #2341: the chicken ('i0') keeps contents at
home too (no `plainHome`), so a bird at home with parts gone is put there, and one sent home by the room is raw and whole
again (`load(item, null)` for a 'room' home, not the welcome's). The living room's glasses ('t<i>', BP_LundenDrinks) carry
their drink the same way (main.js glassShare, src/thingcontents.js drinkData); their bottles share only where they are.
The bag of fries ('g0') and its servings ('y<i>', BP_LundenOven, fryer_fries.share) carry the portions left and the fries
left with their cooking; a serving the room has at home is eaten (the web's `usedUp`), in the welcome too: ShareSpent (SPENT).
The fish fingers ('x<i>', fish_share.py): our one finger has no fixed id (its `Pool` "x"): Claim gives it the first the room
has at home (or still says is ours) when it leaves its pack, and it keeps it until somebody else takes it, when the room's
finger goes to the view-only slot of that id. Such a slot (no hand item) is a mirror: Mirror shows what the room says and
the oven's ShareMirror counts our pack. Taken over with E (the oven's TakeRoomFish), ours takes that slot's id in Report
(FishTakeOver) and tells the take. A thing eaten goes home `used` (`\tused`, the room's `x`: 1; ShareUsed, USED).
#2774: the fruit bowl's pieces ('q<i>', BP_LundenFruit) carry their bites, at home too (main.js fruitShare has no `plainHome`).
#2775: the coffee cups ('u<i>') and the jug ('j0', BP_LundenCoffee, coffee_share.py) carry their drink where they stand.
#2781: after a map restart (a player switch) the launcher is still in the room: in the welcome our own put-down and home
rows apply too, and what the room has as held by us but this hand does not carry is sent home (the room's leave).
Build after build_hand.py and build_network_shared.py, then register with build_player.py.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
from build_network import join  # noqa: E402
from build_network_peers import string_eq, split, local_value, S, A, STRINGS  # noqa: E402
from shared_thing_ids import thing_ids  # noqa: E402
import popcorn_hand  # noqa: E402  #2352
import fryer_fries  # noqa: E402  #2341: the servings' carry ids and ShareSpent
import fish_share  # noqa: E402  #2341: the fish fingers' pool and view-only slots
import saber_hand  # noqa: E402  #3343: the weapons whose carry rows come from their contracts (as build_hand.py adds them)
import harpoon_hand  # noqa: E402
import rifle_hand  # noqa: E402
import spray_hand  # noqa: E402
import shared_thing_ids  # noqa: E402

PATH = "/Game/Lunden/Network/Shared/BPC_LundenSharedThings"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
TAG = "Lunden.SharedThingsBuild"
BASKET = "/Game/Lunden/Basketball/BP_LundenBasketball"  # #3007 (build_basketball.py)
CHICKEN = "/Game/Lunden/Kitchen/BP_LundenChickenPieces"  # #2341 (build_chicken_pieces.py)
DRINKS = "/Game/Lunden/Kitchen/BP_LundenDrinks"  # #2341: the living room's glasses (build_drinks.py, drinks_share.py)
# the things with contents: (their Blueprint, home keeps no contents = main.js `plainHome`)
OVEN = "/Game/Lunden/Kitchen/BP_LundenOven"  # #2341: the bag of fries and its servings (build_oven.py, fryer_fries.py)
FRUIT = "/Game/Lunden/Generated/Fruit/BP_LundenFruit"  # #2774: the bowl's pieces carry their bites (build_fruit.py)
COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee"  # #2775: the cups and the jug (build_coffee.py, coffee_share.py)
CONTENTS = ((popcorn_hand.PATH, True), (CHICKEN, False), (DRINKS, False), (OVEN, False), (FRUIT, False), (COFFEE, True))
SPENT = (OVEN,)  # holders with ShareSpent(Thing): what they share is used up when the room has it at home (`usedUp`)
USED = (OVEN,)  # holders with ShareUsed(Thing) -> Used: we sent it home because we used it up (ThingShare's `usedUp`)
MIRROR = OVEN  # the holder of the view-only things: ShareMirror(Thing, Mode, Used, Data) (#2341, fish_share.py)
ME, HC, RC = pp.class_path(PATH) + ":", pp.class_path(HAND), pp.class_path(ROOM)
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
MOVED, TURNED, SENT = 0.5, 0.5, 32  # cm, degrees: a put-down thing that moved this much is told again; commands kept
FUNCTIONS = ("Resolve", "LocalMode", "Contents", "LoadContents", "OtherContents", "SpentContents", "Used", "Claim", "Mirror",
             "Send", "Report", "Place", "Evict", "Apply", "Begin", "Finish", "Step", "Offline", "Sync")


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def put(g, array, index, item, grow=False):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=grow)


def build(bp, hand_cls, room_cls):
    pp.variables(bp, {"WireIds": STRINGS, "ItemIds": pp.array(pp.NAME), "HandIndex": pp.array(pp.INT),
                      "Things": pp.array(ACTOR), "Boxes": pp.array(ACTOR), "SeenRev": pp.array(pp.INT),
                      "LastMode": STRINGS, "LastPlace": pp.array(pp.VEC), "LastTurn": pp.array(pp.ROT),
                      "Present": pp.array(pp.BOOL), "HeldByOther": pp.array(pp.BOOL), "RoomMode": STRINGS,
                      "RoomMine": pp.array(pp.BOOL), "Sent": STRINGS, "Ready": pp.BOOL, "Live": pp.BOOL,
                      "RoomSeen": pp.STRING, "Welcoming": pp.BOOL,
                      "LastData": STRINGS, "Packed": pp.STRING,  # #2341: the contents last told; Contents' result
                      "Pool": STRINGS,  # #2341: a thing whose room id is the first free of this group (our fish finger)
                      **{f"Holder{j}": ACTOR for j in range(len(CONTENTS))},  # the contents Blueprints in the level
                      "Hand": pp.BP.get_object_reference_type(hand_cls), "Room": pp.BP.get_object_reference_type(room_cls)})

    def hand(g):
        return g.get("Hand")

    def hget(g, name):
        return g.get(name, HC, hand(g))

    holders = [(pp.class_path(path), plain) for path, plain in CONTENTS if pp.ASSETS.does_asset_exist(path)]

    def each_holder(g, plain_too, body):
        """body(chain, class path, typed actor) for every contents Blueprint in the level (a missing one is skipped);
        `plain_too`: a bool pin, False leaves out those whose home keeps no contents."""
        for j, (cls, plain) in enumerate(holders):
            # (found once: GetActorOfClass walks every actor, and Report asks for every thing five times a second)
            unknown = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get(f"Holder{j}"))))
            g.set(f"Holder{j}", g.pure("GameplayStatics:GetActorOfClass", ActorClass=cls))
            node = g.at(g.g.add_branch_node())
            pp.feed(node, "Condition", True)
            pp.link(g.exec, pp.inp(node, "execute"))
            pp.link(unknown, pp.inp(node, "execute"))
            g.exec = pp.out(node, "then")
            found = g.get(f"Holder{j}")
            there = g.pure("KismetSystemLibrary:IsValid", Object=found)
            if plain:
                there = g.op("BooleanAND", A=there, B=plain_too)
            skip = g.branch(there)
            typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, cls))
            body(g, cls, typed)
            node = g.at(g.g.add_branch_node())
            pp.feed(node, "Condition", True)
            pp.link(g.exec, pp.inp(node, "execute"))
            pp.link(skip, pp.inp(node, "execute"))
            g.exec = pp.out(node, "then")

    # Contents(K, Home) -> Data: what thing K carries, `\t<data>` or '' (at home only what keeps contents there)
    g, p = pp.function(bp, "Contents", [("K", pp.INT), ("Home", pp.BOOL)], [("Data", pp.STRING)])
    g.set("Packed", "")
    thing_k = p["K"]
    each_holder(g, g.op("Not_PreBool", A=p["Home"]), lambda c, cls, typed: c.set("Packed", c.pure(
        S + "Concat_StrStr", A=c.get("Packed"), B=c.pure(cls + ":ShareData", target=typed, result="Data", Thing=c.item(c.get("Things"), thing_k)))))
    g.ret(Data=g.get("Packed"))

    # LoadContents(K, Data, Home): the room's contents of thing K ('' : none); at home only what keeps contents there
    g, p = pp.function(bp, "LoadContents", [("K", pp.INT), ("Data", pp.STRING), ("Home", pp.BOOL)])
    load_k, load_data = p["K"], p["Data"]
    each_holder(g, g.op("Not_PreBool", A=p["Home"]), lambda c, cls, typed: c.run(
        cls + ":ShareLoad", target=typed, Thing=c.item(c.get("Things"), load_k), Data=load_data))
    g.run(A + "Array_Set", TargetArray=g.get("LastData"), Index=load_k, bSizeToFit=False,
          Item=g.pure(ME + "Contents", result="Data", K=load_k, Home=p["Home"]))

    # OtherContents(K, Other): #2352 a tub another player holds is not the stack's to hand out; #2341 a bird is off our tray
    g, p = pp.function(bp, "OtherContents", [("K", pp.INT), ("Other", pp.BOOL)])
    other_k, other_flag = p["K"], p["Other"]
    each_holder(g, True, lambda c, cls, typed: c.run(
        cls + ":ShareOther", target=typed, Thing=c.item(c.get("Things"), other_k), Other=other_flag))

    def contents_other(g, k, other):
        g.run(ME + "OtherContents", K=k, Other=other)

    # SpentContents(K): #2341 thing K is at home in the room: a serving of fries there is eaten (ThingShare's goHome + usedUp)
    g, p = pp.function(bp, "SpentContents", [("K", pp.INT)])
    spent_k = p["K"]
    for path in SPENT:
        if not pp.ASSETS.does_asset_exist(path):
            continue
        cls = pp.class_path(path)
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=cls)
        skip = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, cls))
        g.run(cls + ":ShareSpent", target=typed, Thing=g.item(g.get("Things"), spent_k))
        node = g.at(g.g.add_branch_node())
        pp.feed(node, "Condition", True)
        pp.link(g.exec, pp.inp(node, "execute"))
        pp.link(skip, pp.inp(node, "execute"))
        g.exec = pp.out(node, "then")

    def holder(g, path):
        """(the typed actor of the holder Blueprint at `path`, the exec pin to rejoin when it is not in the level)."""
        cls = pp.class_path(path)
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=cls)
        skip = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
        return g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, cls)), skip

    def rejoin(g, *pins):
        node = g.at(g.g.add_branch_node())
        pp.feed(node, "Condition", True)
        for pin in (g.exec, *pins):
            pp.link(pin, pp.inp(node, "execute"))
        g.exec = pp.out(node, "then")

    # Used(K) -> Yes: #2341 thing K went home because we used it up (ThingShare.update: usedUp, the 'home' with `x`)
    g, p = pp.function(bp, "Used", [("K", pp.INT)], [("Yes", pp.BOOL)])
    used_k = p["K"]
    for path in USED:
        if not pp.ASSETS.does_asset_exist(path):
            continue
        typed, skip = holder(g, path)
        g.branch(g.pure(pp.class_path(path) + ":ShareUsed", target=typed, result="Used", Thing=g.item(g.get("Things"), used_k)))
        g.ret(Yes=True)
        g.exec = skip
    g.ret(Yes=False)

    # Claim(K): #2341 thing K of a pool (our fish finger) gets the first id of its group that the room says is ours
    # (we held it before a restart), else the first the room has at home (FishPack.press: a finger in the box that
    # nobody else has out); only the pool's view-only slots (no hand item) are its group
    g, p = pp.function(bp, "Claim", [("K", pp.INT)])
    claim_k = p["K"]
    prefix = g.item(g.get("Pool"), claim_k)

    def free(c, j, ours):
        mode = c.item(c.get("RoomMode"), j)
        room = both(c, string_eq(c, mode, "held"), c.item(c.get("RoomMine"), j)) if ours else string_eq(c, mode, "home")
        return both(c, c.op("Less_IntInt", A=c.item(c.get("HandIndex"), j), B=0),
                    c.pure(S + "StartsWith", SourceString=c.item(c.get("WireIds"), j), InPrefix=prefix), room)

    for ours in (True, False):
        _, j, done = g.loop(g.get("WireIds"))
        g.branch(free(g, j, ours))
        put(g, "WireIds", claim_k, g.item(g.get("WireIds"), j))
        put(g, "SeenRev", claim_k, g.item(g.get("SeenRev"), j))  # (the room's last row of that id is the slot's, already seen)
        g.ret()
        g.exec = done

    # Mirror(K, Fields): #2341 a view-only thing (no hand item: the room's fish finger of another player) as the room says:
    # lying where it is put, its holder (the oven, fish_share.ShareMirror) shows it and counts what it means for ours
    g, p = pp.function(bp, "Mirror", [("K", pp.INT), ("Fields", STRINGS)])
    f, mirror_k = p["Fields"], p["K"]
    g.branch(g.op("Not_PreBool", A=string_eq(g, g.item(f, 4), "1")))  # (ours: nothing to show)
    mirror_mode = local_value(g, "Mode", pp.STRING, g.item(f, 3))
    thing = g.item(g.get("Things"), mirror_k)
    count = g.pure(A + "Array_Length", TargetArray=f)
    last = g.op("Subtract_IntInt", A=count, B=1)
    standing = g.branch(string_eq(g, mirror_mode, "world"))
    num = [g.pure(S + "Conv_StringToDouble", InString=g.item(f, i)) for i in range(6, 12)]
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=g.op("MakeVector", X=num[0], Y=num[1], Z=num[2]),
          NewRotation=g.op("MakeRotator", Pitch=num[3], Yaw=num[4], Roll=num[5]), bSweep=False, bTeleport=True)
    rejoin(g, standing)
    if pp.ASSETS.does_asset_exist(MIRROR):
        typed, skip = holder(g, MIRROR)
        # (the indices kept inside the row: a home row has 6 fields, `used` the 7th; a lying one its contents 13th)
        used = both(g, string_eq(g, mirror_mode, "home"), g.op("GreaterEqual_IntInt", A=count, B=7),
                    string_eq(g, g.item(f, g.op("Min", A=6, B=last)), "used"))
        data = g.op("SelectString", A=g.item(f, g.op("Min", A=12, B=last)), B="",
                    bPickA=both(g, string_eq(g, mirror_mode, "world"), g.op("GreaterEqual_IntInt", A=count, B=13)))
        g.run(pp.class_path(MIRROR) + ":ShareMirror", target=typed, Thing=thing, Mode=mirror_mode, Used=used, Data=data)
        rejoin(g, skip)

    # Resolve(): the hand, the room and each shared thing's actors, once the hand has restored the save
    g, _ = pp.function(bp, "Resolve")
    g.branch(g.op("Not_PreBool", A=g.get("Ready")))
    owner = g.pure("ActorComponent:GetOwner")
    g.branch(g.op("EqualEqual_ObjectObject", A=owner, B=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)))
    g.set("Hand", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=HC), HAND))
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=owner, ComponentClass=RC), ROOM))
    g.branch(hget(g, "HomeReady"))
    item, k, done = g.loop(g.get("ItemIds"))
    put(g, "HandIndex", k, g.pure(A + "Array_Find", TargetArray=hget(g, "ItemTags"), ItemToFind=item))
    tag = g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="carry:", B=g.pure(S + "Conv_NameToString", InName=item)))
    boxes = local_value(g, "Found", pp.array(ACTOR), g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag))
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    box = g.item(boxes, 0)
    put(g, "Boxes", k, box, grow=True)
    put(g, "Things", k, g.pure("Actor:GetAttachParentActor", target=box), grow=True)
    g.fork(done, 700).set("Ready", True)

    # LocalMode(K) -> Mode: 'held' (in the hand or a place of the inventory), 'world' (put down off its home) or 'home'
    g, p = pp.function(bp, "LocalMode", [("K", pp.INT)], [("Mode", pp.STRING)])
    h = g.item(g.get("HandIndex"), p["K"])
    carried = g.op("BooleanOR", A=g.pure(A + "Array_Contains", TargetArray=hget(g, "SlotItems"), ItemToFind=h),
                   B=g.op("EqualEqual_IntInt", A=hget(g, "Held"), B=h))
    loose = g.branch(carried)
    g.ret(Mode="held")
    g = g.fork(loose, 500)
    # #3343: in its own store slot (hand_stores Settle) it is at home, wherever its front has taken it: the rifle rides
    # its drawer out and back (the web's rifle is in the drawer's group, `home` while it lies there)
    place = g.item(hget(g, "ItemPlaces"), h)
    elsewhere = g.branch(both(g, g.op("GreaterEqual_IntInt", A=place, B=0),
                              g.op("EqualEqual_IntInt", A=place, B=g.item(hget(g, "ItemHomeSlots"), h))))
    g.ret(Mode="home")
    g = g.fork(elsewhere, 600)
    thing = g.item(g.get("Things"), p["K"])
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
    if pp.ASSETS.does_asset_exist(BASKET):  # #3007: a ball in the air is still ours
        ball = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(BASKET))
        none = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=ball))
        typed = g.cast(ball, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(BASKET)))
        landed = g.branch(g.pure(pp.class_path(BASKET) + ":Airborne", target=typed, result="Busy", Thing=thing))
        g.ret(Mode="held")
        on = g.named("Utilities|FlowControl|Sequence")
        g.step(on, exec_out="then_0")
        pp.link(none, pp.inp(on, "execute"))
        pp.link(landed, pp.inp(on, "execute"))
    off = g.op("Greater_DoubleDouble", A=g.op("VSize", A=g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=thing),
                                                                  B=g.item(hget(g, "HomeLocation"), h))), B=MOVED)
    turned = g.op("Not_PreBool", A=g.op("EqualEqual_RotatorRotator", A=g.pure("Actor:K2_GetActorRotation", target=thing),
                                          B=g.item(hget(g, "HomeRotation"), h), ErrorTolerance=TURNED))
    moved = g.op("BooleanAND", A=g.item(hget(g, "HomeKnown"), h), B=g.op("BooleanOR", A=off, B=turned))
    g.ret(Mode=g.op("SelectString", A="world", B="home", bPickA=moved))
    g.fork(missing, 900).ret(Mode="home")

    # Send(Command): through the room's transport; kept in Sent for the test
    g, p = pp.function(bp, "Send", [("Command", pp.STRING)])
    g.run(RC + ":SendShared", g.get("Room"), Command=p["Command"])
    g.run(A + "Array_Add", TargetArray=g.get("Sent"), NewItem=p["Command"])
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Sent")), B=SENT))
    g.run(A + "Array_Remove", TargetArray=g.get("Sent"), IndexToRemove=0)

    # Report(K): what the hand did with thing K since the last look, told to the room (ThingShare.update)
    g, p = pp.function(bp, "Report", [("K", pp.INT)])
    k = p["K"]
    mode = local_value(g, "Now", pp.STRING, g.pure(ME + "LocalMode", result="Mode", K=k))
    thing = g.item(g.get("Things"), k)
    where = local_value(g, "Where", pp.VEC, g.pure("Actor:K2_GetActorLocation", target=thing))
    turn = local_value(g, "Turn", pp.ROT, g.pure("Actor:K2_GetActorRotation", target=thing))
    changed = g.pure(S + "NotEqual_StrStr", A=mode, B=g.item(g.get("LastMode"), k))
    shifted = g.op("BooleanOR", A=g.op("Greater_DoubleDouble", A=g.op("VSize", A=g.op("Subtract_VectorVector", A=where, B=g.item(g.get("LastPlace"), k))), B=MOVED),
                   B=g.op("Not_PreBool", A=g.op("EqualEqual_RotatorRotator", A=turn, B=g.item(g.get("LastTurn"), k), ErrorTolerance=TURNED)))
    held = string_eq(g, mode, "held")
    # (contents are compared only while it stands: held, they are the holder's)
    data = local_value(g, "Data", pp.STRING, g.op("SelectString", A="", B=g.pure(ME + "Contents", result="Data", K=k, Home=string_eq(g, mode, "home")),
                                                  bPickA=held))
    told = g.op("BooleanAND", A=g.op("Not_PreBool", A=held), B=g.pure(S + "NotEqual_StrStr", A=data, B=g.item(g.get("LastData"), k)))
    g.branch(g.op("BooleanOR", A=g.op("BooleanOR", A=changed, B=told), B=g.op("BooleanAND", A=string_eq(g, mode, "world"), B=shifted)))
    put(g, "LastData", k, data)
    put(g, "LastMode", k, mode)
    put(g, "LastPlace", k, where)
    put(g, "LastTurn", k, turn)
    # #2341: our pool thing taken over from another player's (E on their fish finger lying somewhere, the oven's
    # TakeRoomFish): it takes that finger's id now, whatever it had, and tells the take of it
    if pp.ASSETS.does_asset_exist(OVEN):
        typed, skip = holder(g, OVEN)
        slot = g.get("FishTakeOver", pp.class_path(OVEN), typed)
        mine = g.branch(both(g, g.pure(S + "NotEqual_StrStr", A=g.item(g.get("Pool"), k), B=""), g.op("GreaterEqual_IntInt", A=slot, B=0)))
        taken = local_value(g, "TakenId", pp.STRING, g.pure(S + "Concat_StrStr", A=g.item(g.get("Pool"), k),
                                                           B=g.pure(S + "Conv_IntToString", InInt=slot)))
        twin = local_value(g, "TakenTwin", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("WireIds"), ItemToFind=taken))
        put(g, "WireIds", k, taken)
        alone = g.branch(both(g, g.op("GreaterEqual_IntInt", A=twin, B=0), g.op("NotEqual_IntInt", A=twin, B=k)))
        put(g, "SeenRev", k, g.item(g.get("SeenRev"), twin))  # (the room's last row of that id is the slot's, already seen)
        rejoin(g, alone)
        put(g, "HeldByOther", k, False)
        g.set("FishTakeOver", -1, pp.class_path(OVEN), typed)
        rejoin(g, mine, skip)
    # #2341: a thing of a pool without its room id yet (our fish finger out of its pack) takes one now
    unclaimed = g.branch(both(g, g.pure(S + "NotEqual_StrStr", A=g.item(g.get("Pool"), k), B=""),
                              string_eq(g, g.item(g.get("WireIds"), k), "")))
    g.run(ME + "Claim", K=k)
    rejoin(g, unclaimed)
    used = local_value(g, "UsedUp", pp.BOOL, g.pure(ME + "Used", result="Yes", K=k))
    head = join(g, ["shared\tth\t", g.item(g.get("WireIds"), k), "\t"])
    # put down, or (#2341) at home with contents its home keeps
    stands = g.op("BooleanOR", A=string_eq(g, mode, "world"),
                  B=g.op("BooleanAND", A=string_eq(g, mode, "home"), B=g.pure(S + "NotEqual_StrStr", A=data, B="")))
    lying = g.branch(g.op("Not_PreBool", A=stands))
    home = g.op("SelectString", A="home\tused", B="home", bPickA=used)  # (#2341: eaten, ThingShare's usedUp)
    g.run(ME + "Send", Command=g.pure(S + "Concat_StrStr", A=head, B=g.op("SelectString", A="take", B=home, bPickA=string_eq(g, mode, "held"))))
    w = g.fork(lying, 700)
    loc = w.call("KismetMathLibrary:BreakVector")
    pp.feed(loc, "InVec", where)
    rot = w.call("KismetMathLibrary:BreakRotator")
    pp.feed(rot, "InRot", turn)
    numbers = [w.pure(S + "Conv_DoubleToString", InDouble=pp.out(n, f)) for n, f in
               ((loc, "X"), (loc, "Y"), (loc, "Z"), (rot, "Pitch"), (rot, "Yaw"), (rot, "Roll"))]
    command = local_value(w, "Put", pp.STRING, join(w, [w.pure(S + "Concat_StrStr", A=head, B="put"), *numbers], "\t"))
    w.run(ME + "Send", Command=w.pure(S + "Concat_StrStr", A=command, B=data))  # (#2352 a tub's bites, #2341 the chicken's state)

    # Place: move the real thing (its home is cached first) and show or hide it
    g, p = pp.function(bp, "Place", [("K", pp.INT), ("Location", pp.VEC), ("Rotation", pp.ROT),
                                     ("Hidden", pp.BOOL), ("Returned", pp.BOOL)])
    k = p["K"]
    thing, box = g.item(g.get("Things"), k), g.item(g.get("Boxes"), k)
    h = g.item(g.get("HandIndex"), k)
    g.run(HC + ":CacheHome", hand(g), Index=h, Thing=thing)
    # #3422: the secretary's drawer things have exclusive riding slots (export-secretary.js).
    # A world/held row takes one out, a home row puts it into the drawer where it now stands.
    slot = g.item(hget(g, "ItemHomeSlots"), h)
    ordinary = g.branch(both(g, g.item(hget(g, "ItemNeedsOpen"), h), g.op("GreaterEqual_IntInt", A=slot, B=0)))
    g.run(HC + ":Unsettle", hand(g), Index=h)
    g.run("Actor:K2_DetachFromActor", target=thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    outside = g.branch(p["Returned"])
    pose = g.node_of(HC + ":SlotPose", hand(g), Slot=slot)
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=pp.out(pose, "Location"),
          NewRotation=pp.out(pose, "Rotation"), bSweep=False, bTeleport=True)
    g.run(HC + ":Settle", hand(g), Index=h, Thing=thing, Slot=slot)
    world = g.fork(ordinary, 750)
    rejoin(world, outside)
    world.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=p["Location"], NewRotation=p["Rotation"], bSweep=False, bTeleport=True)
    rejoin(g, world.exec)
    g.run(HC + ":SetCarryHidden", hand(g), Thing=thing, GrabBox=box, Hidden=p["Hidden"])
    # #3409: SetCarryHidden also applies the local furniture setting.
    g.run("Actor:SetActorEnableCollision", target=box,
          bNewActorEnableCollision=g.op("Not_PreBool", A=g.get("bHidden", "/Script/Engine.Actor", thing)))
    if pp.ASSETS.does_asset_exist(BASKET):  # #3007: the basketball stops where the room puts it
        ball = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(BASKET))
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=ball))
        typed = g.cast(ball, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(BASKET)))
        g.run(pp.class_path(BASKET) + ":Laid", target=typed, Thing=thing)

    # Evict(K): out of our hand or inventory without putting it anywhere (ThingShare.release)
    g, p = pp.function(bp, "Evict", [("K", pp.INT)])
    k = p["K"]
    h = local_value(g, "Index", pp.INT, g.item(g.get("HandIndex"), k))
    g.run(HC + ":CacheHome", hand(g), Index=h, Thing=g.item(g.get("Things"), k))
    stowed = g.branch(g.op("EqualEqual_IntInt", A=hget(g, "Held"), B=h))
    g.run(HC + ":Release", hand(g), Location=g.item(hget(g, "HomeLocation"), h), Rotation=g.item(hget(g, "HomeRotation"), h), Returned=True)
    s = g.fork(stowed, 600)
    slot = local_value(s, "Slot", pp.INT, s.pure(A + "Array_Find", TargetArray=s.get("SlotItems", HC, s.get("Hand")), ItemToFind=h))
    s.branch(s.op("GreaterEqual_IntInt", A=slot, B=0))
    s.run(A + "Array_Set", TargetArray=s.get("SlotItems", HC, s.get("Hand")), Index=slot, Item=-1, bSizeToFit=False)
    s.set("InventoryDirty", True, HC, s.get("Hand"))
    s.run(HC + ":RememberHome", s.get("Hand"), Placed=False, Index=-1, Returned=False)

    # Apply(Fields): one `th id rev mode mine refused [x y z pitch yaw roll]` row (ThingShare.apply)
    g, p = pp.function(bp, "Apply", [("Fields", STRINGS)])
    f = p["Fields"]
    k = local_value(g, "K", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("WireIds"), ItemToFind=g.item(f, 1)))
    g.branch(g.op("GreaterEqual_IntInt", A=k, B=0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.item(g.get("Things"), k)))
    rev = g.pure(S + "Conv_StringToInt", InString=g.item(f, 2))
    g.branch(g.op("Greater_IntInt", A=rev, B=g.item(g.get("SeenRev"), k)))
    put(g, "SeenRev", k, rev)
    put(g, "Present", k, True)
    mode = local_value(g, "Mode", pp.STRING, g.item(f, 3))
    mine = local_value(g, "Mine", pp.BOOL, string_eq(g, g.item(f, 4), "1"))
    refused = local_value(g, "Refused", pp.BOOL, string_eq(g, g.item(f, 5), "1"))
    put(g, "RoomMode", k, mode)
    put(g, "RoomMine", k, mine)
    held = string_eq(g, mode, "held")
    put(g, "HeldByOther", k, g.op("BooleanAND", A=held, B=g.op("Not_PreBool", A=mine)))
    # #2341: a view-only thing (no hand item) only shows what the room says
    mirrored = g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("HandIndex"), k), B=0))
    g.fork(mirrored, 2400).run(ME + "Mirror", K=k, Fields=f)
    local = local_value(g, "Here", pp.STRING, g.pure(ME + "LocalMode", result="Mode", K=k))
    # (our own change, echoed; #2781: in a welcome our put-down and home rows are the room's word too, as ThingShare.apply
    # skips them only for 'room': after a map restart, e.g. a player switch, this map never made them)
    echo = both(g, mine, g.op("Not_PreBool", A=refused), g.op("BooleanOR", A=string_eq(g, mode, "held"), B=g.op("Not_PreBool", A=g.get("Welcoming"))))
    g.branch(g.op("Not_PreBool", A=echo))
    h = g.item(g.get("HandIndex"), k)
    home_at, home_turn = g.item(hget(g, "HomeLocation"), h), g.item(hget(g, "HomeRotation"), h)
    not_held = g.branch(held)
    # held by somebody else: gone here (hidden at its home, not takeable); we lose it if both took it at once
    g.branch(g.op("Not_PreBool", A=mine))
    g.run(ME + "Evict", K=k)
    g.run(ME + "Place", K=k, Location=home_at, Rotation=home_turn, Hidden=True, Returned=False)
    put(g, "LastMode", k, "home")
    contents_other(g, k, True)
    # #2341: our pool thing (fish finger) is theirs now: its id goes to the view-only slot of that id, which shows it
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(g.get("Pool"), k), B=""))
    put(g, "WireIds", k, "")
    put(g, "HeldByOther", k, False)
    put(g, "RoomMode", k, "home")
    twin = local_value(g, "Twin", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("WireIds"), ItemToFind=g.item(f, 1)))
    g.branch(g.op("GreaterEqual_IntInt", A=twin, B=0))
    put(g, "SeenRev", twin, rev)
    put(g, "Present", twin, True)
    put(g, "RoomMode", twin, mode)
    put(g, "RoomMine", twin, False)
    put(g, "HeldByOther", twin, True)
    g.run(ME + "Mirror", K=twin, Fields=f)
    g = g.fork(not_held, 900)
    contents_other(g, k, False)
    lying = g.branch(string_eq(g, mode, "world"))
    # lying where the room says (a refused re-put of a thing we see lying keeps what we see)
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=refused, B=string_eq(g, local, "world"))))
    g.run(ME + "Evict", K=k)
    num = [g.pure(S + "Conv_StringToDouble", InString=g.item(f, i)) for i in range(6, 12)]
    at = local_value(g, "At", pp.VEC, g.op("MakeVector", X=num[0], Y=num[1], Z=num[2]))
    turn = local_value(g, "Turned", pp.ROT, g.op("MakeRotator", Pitch=num[3], Yaw=num[4], Roll=num[5]))
    g.run(ME + "Place", K=k, Location=at, Rotation=turn, Hidden=False, Returned=False)
    put(g, "LastMode", k, "world")
    put(g, "LastPlace", k, at)
    put(g, "LastTurn", k, turn)
    g.run(HC + ":RememberHome", hand(g), Placed=True, Index=h, Thing=g.item(g.get("Things"), k), Returned=False)
    # the contents field (12: after roll), '' when the row has none (an empty tub, a raw whole bird)
    # SelectString evaluates both inputs. A world row can end at roll.
    count = g.pure(A + "Array_Length", TargetArray=f)
    last = g.op("Subtract_IntInt", A=count, B=1)
    data = g.op("SelectString", A=g.item(f, g.op("Min", A=12, B=last)), B="",
                bPickA=g.op("GreaterEqual_IntInt", A=count, B=13))
    g.run(ME + "LoadContents", K=k, Home=False, Data=data)
    # home: unless it is in our hand and our take is on its way
    g = g.fork(lying, 1500)
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=string_eq(g, local, "held"), B=g.op("Not_PreBool", A=refused))))
    g.run(ME + "Evict", K=k)
    g.run(ME + "Place", K=k, Location=home_at, Rotation=home_turn, Hidden=False, Returned=True)
    put(g, "LastMode", k, "home")
    g.run(HC + ":RememberHome", hand(g), Placed=True, Index=h, Thing=g.item(g.get("Things"), k), Returned=True)
    g.run(ME + "SpentContents", K=k)  # #2341: a serving of fries at home is eaten, after the welcome's 'home' too
    # #2341: sent home by the room, a thing whose home keeps contents is plain again (ThingShare.apply: load(item, null)
    # for 'room', not for the welcome's 'home')
    g.branch(g.op("Not_PreBool", A=g.get("Welcoming")))
    g.run(ME + "LoadContents", K=k, Home=True, Data="")

    # Begin(): a new welcome; Finish(): what has no row is at home, and what we carry in is ours (ThingShare.welcome)
    g, _ = pp.function(bp, "Begin")
    g.set("Welcoming", True)
    _, k, _ = g.loop(g.get("WireIds"))
    put(g, "SeenRev", k, 0)
    put(g, "Present", k, False)
    put(g, "HeldByOther", k, False)
    put(g, "RoomMode", k, "home")
    put(g, "RoomMine", k, False)

    g, _ = pp.function(bp, "Finish")
    _, k, done = g.loop(g.get("WireIds"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.item(g.get("Things"), k)))
    # #2341: our pool thing out of its pack (carried in, lying) takes its room id first, as a fish finger keeps its index
    pooled = g.branch(both(g, g.pure(S + "NotEqual_StrStr", A=g.item(g.get("Pool"), k), B=""),
                           string_eq(g, g.item(g.get("WireIds"), k), ""),
                           g.op("GreaterEqual_IntInt", A=g.item(g.get("HandIndex"), k), B=0)))
    packed = g.branch(g.pure(S + "NotEqual_StrStr", A=g.pure(ME + "LocalMode", result="Mode", K=k), B="home"))
    g.run(ME + "Claim", K=k)
    rejoin(g, pooled, packed)
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(g.get("WireIds"), k), B=""))
    present = g.branch(g.op("Not_PreBool", A=g.item(g.get("Present"), k)))
    g.run(ME + "Apply", Fields=split(g, join(g, ["th\t", g.item(g.get("WireIds"), k), "\t1\thome\t0\t0"]), "\t"))
    # #3091: the room has not told of this thing yet, so its first real row (the launcher's revisions start at 1) applies
    put(g, "SeenRev", k, 0)
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(present, pp.inp(after, "execute"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("HandIndex"), k), B=0))  # (#2341: a view-only thing is only the room's)
    mode = local_value(g, "Carried", pp.STRING, g.pure(ME + "LocalMode", result="Mode", K=k))
    # #2781: the room still has as ours in a hand what this hand does not carry (the map restarted, e.g. a player switch,
    # with the launcher still connected): home, as the room sends home what a leaving player held (cloudflare/things.js
    # leave) and as a reload's welcome then has it
    lost = both(g, string_eq(g, g.item(g.get("RoomMode"), k), "held"), g.item(g.get("RoomMine"), k),
                g.pure(S + "NotEqual_StrStr", A=mode, B="held"))
    kept = g.branch(g.op("Not_PreBool", A=lost))
    put(g, "LastMode", k, mode)
    put(g, "LastPlace", k, g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Things"), k)))
    put(g, "LastTurn", k, g.pure("Actor:K2_GetActorRotation", target=g.item(g.get("Things"), k)))
    # #2341: what it carries counts as unsaid, so a thing at home with contents (the chicken) is told after the welcome
    put(g, "LastData", k, "")
    ours = both(g, string_eq(g, g.item(g.get("RoomMode"), k), "held"), g.item(g.get("RoomMine"), k))
    g.branch(g.op("BooleanAND", A=string_eq(g, mode, "held"), B=g.op("Not_PreBool", A=ours)))
    g.run(ME + "Send", Command=join(g, ["shared\tth\t", g.item(g.get("WireIds"), k), "\ttake"]))
    h = g.fork(kept, 1050)
    rev = h.pure(S + "Conv_IntToString", InInt=h.op("Add_IntInt", A=h.item(h.get("SeenRev"), k), B=1))
    h.run(ME + "Apply", Fields=split(h, join(h, ["th\t", h.item(h.get("WireIds"), k), "\t", rev, "\thome\t0\t0"]), "\t"))
    h.run(ME + "Send", Command=join(h, ["shared\tth\t", h.item(h.get("WireIds"), k), "\thome"]))
    put(h, "LastData", k, "")
    end = g.fork(done, 1200)
    end.set("Welcoming", False)
    end.set("Live", True)

    # Step(Packet): the room's Shared rows, then our own changes
    g, p = pp.function(bp, "Step", [("Packet", pp.STRING)])
    rows = local_value(g, "Rows", STRINGS, split(g, p["Packet"], "\n"))
    row, _, done = g.loop(rows)
    fields = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    count = g.pure(A + "Array_Length", TargetArray=fields)
    first = g.item(fields, 0)
    welcome = g.branch(both(g, string_eq(g, first, "things"), g.op("EqualEqual_IntInt", A=count, B=2)))
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(fields, 1), B=g.get("RoomSeen")))
    g.set("RoomSeen", g.item(fields, 1))
    g.run(ME + "Begin")
    t = g.fork(welcome, 800)
    t.branch(both(t, string_eq(t, first, "th"), t.op("GreaterEqual_IntInt", A=count, B=6), t.get("Ready")))
    t.run(ME + "Apply", Fields=fields)
    g = g.fork(done, 1300)
    starting = g.branch(g.get("Welcoming"))
    g.run(ME + "Finish")
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(starting, pp.inp(after, "execute"))
    g.branch(g.get("Live"))
    _, k, _ = g.loop(g.get("WireIds"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("HandIndex"), k), B=0))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.item(g.get("Things"), k)))
    g.branch(g.op("Not_PreBool", A=g.item(g.get("HeldByOther"), k)))
    g.run(ME + "Report", K=k)

    # Offline(): the connection dropped; what somebody else held comes home, what we see stays (ThingLedger.reset)
    g, _ = pp.function(bp, "Offline")
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("RoomSeen"), B=""))
    g.set("RoomSeen", "")
    g.set("Live", False)
    _, k, _ = g.loop(g.get("WireIds"))
    g.branch(g.item(g.get("HeldByOther"), k))
    put(g, "HeldByOther", k, False)
    # #2341: the room's finger somebody else held is back in their carton (ThingLedger.reset: home, not used)
    handless = g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("HandIndex"), k), B=0))
    v = g.fork(handless, 700)
    put(v, "RoomMode", k, "home")
    v.run(ME + "Mirror", K=k, Fields=split(v, join(v, ["th\t", v.item(v.get("WireIds"), k), "\t0\thome\t0\t0"]), "\t"))
    h = g.item(g.get("HandIndex"), k)
    g.run(ME + "Place", K=k, Location=g.item(hget(g, "HomeLocation"), h), Rotation=g.item(hget(g, "HomeRotation"), h), Hidden=False, Returned=True)
    contents_other(g, k, False)

    # Sync(): 5 Hz, from the room component's last Shared snapshot
    g, _ = pp.function(bp, "Sync")
    g.run(ME + "Resolve")
    g.branch(g.get("Ready"))
    room = g.get("Room")
    offline = g.branch(g.get("Joined", RC, room))
    g.run(ME + "Step", Packet=g.get("Previous", RC, room))
    g.fork(offline, 600).run(ME + "Offline")

    ev = pp.events(bp)
    pp.event(ev, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    ev.run("KismetSystemLibrary:K2_SetTimer", FunctionName="Sync", Time=0.2, bLooping=True, bMaxOncePerFrame=True)
    pp.compiled(bp)


def defaults(bp, ids):
    d = u.get_default_object(bp.generated_class())
    n = len(ids)
    d.set_editor_property("Pool", [fish_share.POOL if item == fish_share.OWN else "" for item in ids])  # #2341
    for name, v in {"WireIds": list(ids.values()), "ItemIds": [u.Name(i) for i in ids], "HandIndex": [-1] * n,
                    "SeenRev": [0] * n, "LastMode": ["home"] * n, "LastPlace": [u.Vector()] * n, "LastTurn": [u.Rotator()] * n,
                    "Present": [False] * n, "HeldByOther": [False] * n, "RoomMode": ["home"] * n, "RoomMine": [False] * n,
                    "LastData": [""] * n}.items():
        d.set_editor_property(name, v)


def stale_export(m):
    """#2341: an export older than its things' sharing silently built this component without them (the popcorn tubs went
    missing from 4282ebcd2 on): refuse an export whose zones are there but whose sharing rows are not."""
    interaction = m["interaction"]
    missing = []
    if interaction.get("clubhouse") and not interaction.get("popcorn") and pp.ASSETS.does_asset_exist(popcorn_hand.PATH):
        missing.append("interaction.popcorn (#2352: the popcorn tubs m<i>)")
    drinks = interaction.get("drinks") or {}
    if any("thing" not in row for row in drinks.get("living", []) + drinks.get("bottles", [])):
        missing.append("interaction.drinks living/bottles `thing` (#2341: the glasses and bottles t<i>)")
    if missing:
        raise RuntimeError("measurements.json is older than its exporter, re-export (export-world.mjs) before building "
                           f"{PATH}: missing " + "; ".join(missing))


def main(argv):
    root = Path(__file__).resolve().parents[3]
    data = next((Path(a) for a in argv if not a.startswith("--")), root / "unreal/Lunden/Import/measurements.json")
    m = json.loads(data.read_text(encoding="utf-8"))
    stale_export(m)
    if popcorn_hand.present(m):  # #2352: the tubs are carry items only through build_hand.py (popcorn_hand.items)
        m["interaction"]["carry"]["items"] = m["interaction"]["carry"]["items"] + popcorn_hand.items(m)
    fries = m["interaction"].get("airFryer", {}).get("fries")
    if fries:  # #2341: the servings are carry items only through build_hand.py (fryer_fries.carry_items)
        m["interaction"]["carry"]["items"] = m["interaction"]["carry"]["items"] + fryer_fries.carry_items(fries["bunch"], None)
    coffee = m["interaction"].get("coffee")
    if coffee:  # #2775: the jug and the cups are carry items only through build_hand.py (the scoop is not shared)
        m["interaction"]["carry"]["items"] = m["interaction"]["carry"]["items"] + [{"id": t["id"]} for t in (coffee["jug"], *coffee["cups"])]
    for weapon in (saber_hand, harpoon_hand, rifle_hand, spray_hand):  # #3343: carry items only through build_hand.py
        if weapon.present():
            m["interaction"]["carry"]["items"] = m["interaction"]["carry"]["items"] + weapon.items()
    ids = thing_ids(m)
    if m["interaction"].get("hob", {}).get("fish"):  # #2341: our fish finger (a pool, no id until it is out), then the slots
        ids[fish_share.OWN] = ""
        ids.update(fish_share.room_ids())
    sources = (Path(__file__), Path(pp.__file__), Path(sys.modules["shared_thing_ids"].__file__), Path(popcorn_hand.__file__),
               Path(__file__).with_name("build_chicken_pieces.py"),  # (#2341: its ShareData / ShareLoad / ShareOther)
               Path(__file__).with_name("drinks_share.py"),  # (#2341: the glasses' ShareData / ShareLoad / ShareOther)
               Path(fryer_fries.__file__),  # (#2341: the fries' ShareData / ShareLoad / ShareOther / ShareSpent)
               Path(fish_share.__file__),  # (#2341: the fish fingers' ShareUsed / ShareMirror and ids)
               Path(__file__).with_name("build_fruit.py"),  # (#2774: the fruit's ShareData / ShareLoad / ShareOther)
               Path(__file__).with_name("coffee_share.py"),  # (#2775: the cups' and the jug's ShareData / ShareLoad / ShareOther)
               shared_thing_ids.CONTRACT)  # (#3343: the rifle's room id)
    spec = hashlib.sha256(b"".join(p.read_bytes() for p in sources).replace(b"\r\n", b"\n") + json.dumps(ids, sort_keys=True).encode()).hexdigest()
    assets = pp.ASSETS
    ready = assets.does_asset_exist(PATH) and assets.get_metadata_tag(assets.load_asset(PATH), TAG) == spec
    if "--check" in argv:
        if not ready:
            raise RuntimeError(f"{PATH} is not built from these inputs")
    elif ready and "--force" not in argv:
        u.log(f"LUNDEN_SHARED_THINGS {PATH}: unchanged, nothing saved")
    else:
        hand_cls, room_cls = u.load_class(None, HC), u.load_class(None, RC)
        if not hand_cls or not room_cls:
            raise RuntimeError("Build the hand (build_hand.py) and the shared room (build_network_shared.py) first")
        bp = pp.fresh_component(PATH, FUNCTIONS)
        build(bp, hand_cls, room_cls)
        defaults(bp, ids)
        assets.set_metadata_tag(bp, TAG, spec)
        if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + PATH)
    u.log(f"LUNDEN_SHARED_THINGS_OK things={len(ids)} " + " ".join(f"{k}={v}" for k, v in ids.items()))


if __name__ == "__main__":
    main(sys.argv[1:])
