"""#2814: the kitchen's stores for BPC_LundenHand (src/stores.js, src/items.js freeSlot/check).

measurements.json interaction.carry.stores lists every slot of the pantry, the plates' and the glass cabinet, the utensil
drawer, the fridge, the freezer and their cold drawers: its pose at the exported front state, its size class, the one
type it takes and whether it rides with its front (a drawer, the fridge door's bins). A stored thing (carry item with a
`store`) can go into any free slot that fits it, in any store: E with the thing in the hand puts it into the free slot
nearest the view ray (AimSlot), the way the web's store box takes it while a life thing is held. A shut front is opened
instead and the thing stays in the hand, as on the web. A thing in a riding slot is attached to its front, so it moves
with the drawer or the door. The save keeps the slot's pose at the exported (level start) front state, so a thing put
into an opened drawer is back in the shut drawer after a restart.

#3285: a thing whose store row says `needsOpen` (the secretary's trinkets) is taken from its riding slot only while that
slot's front is open (ItemNeedsOpen, hand_inventory.py TryTake): the furniture has no collision for the view ray, so its
grab box in a shut drawer was in reach through the piece's top, where the web's ray meets the carcass.
"""
import unreal as u

import player_parts as pp
import hand_inventory as inventory

DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
STORE_RADIUS = 12.0  # cm round a slot beyond the held thing's grab radius: the web's store box takes the whole store (*guess*)
SETTLE = 1.0  # cm: a thing this close to a slot's level-start pose lies in that slot
FAR = 1.0e9
ACTOR = inventory.ACTOR
VARIABLES = {"StoreFronts": pp.array(pp.NAME), "StoreRides": pp.array(pp.BOOL), "StoreWorld": pp.array(pp.VEC),
             "StoreWorldRot": pp.array(pp.ROT), "StoreLocal": pp.array(pp.VEC), "StoreLocalRot": pp.array(pp.ROT),
             "StoreFrontActors": pp.array(ACTOR), "StoreSizes": pp.array(pp.INT), "StoreAccepts": pp.array(pp.NAME),
             "StoreOccupant": pp.array(pp.INT), "ItemSizes": pp.array(pp.INT), "ItemTypes": pp.array(pp.NAME),
             "ItemHomeSlots": pp.array(pp.INT), "ItemPlaces": pp.array(pp.INT), "ItemNeedsOpen": pp.array(pp.BOOL), "StoresReady": pp.BOOL,
             "AimedSlot": pp.INT, "AimedAcross": pp.REAL, "HitFront": ACTOR, "SlotSpot": pp.VEC, "SlotTurn": pp.ROT,
             "SlotAlong": pp.REAL, "SlotRel": pp.VEC, "SlotHome": pp.BOOL,
             "SendItem": pp.INT, "SendSlot": pp.INT, "SendThing": ACTOR, "SendBox": ACTOR}  # (the last four: SendHome, #3354)
FUNCTIONS = ("CacheStores", "FrontOpen", "SlotPose", "Fits", "AimSlot", "Settle", "Unsettle", "SettleAll", "RememberSlot",
             "PutInSlot", "SendHome")


def slots_of(carry):
    """[(store, slot)] in the flat order of the Store* arrays, and (store id, slot no) → flat index."""
    flat, index = [], {}
    for store in carry.get("stores", []):
        for k, slot in enumerate(store["slots"]):
            index[(store["id"], k)] = len(flat)
            flat.append((store, slot))
    return flat, index


def defaults(d, carry, rotator):
    flat, index = slots_of(carry)
    items = carry["items"]

    def kept(i, key, other):
        return i["store"][key] if i.get("store") and key in i["store"] else other
    # #2341: the living room's glasses (no store of their own, home in BESTÅ) go upside down into the dishwasher's upper
    # rack as the web's parkCup: type "crystal", any size; Fits lets it into a riding glass slot (the rack's)
    def crystal(i):
        return i["id"].startswith("furn_living_glass_")
    homes = [index.get((i["store"]["id"], i["store"]["slot"]), -1) if i.get("store") and "slot" in i["store"] else -1 for i in items]
    for i, home in zip(items, homes):
        if i.get("store") and "slot" in i["store"] and home < 0:
            raise RuntimeError(f"{i['id']}: its home slot is not among interaction.carry.stores")
    worlds = [u.Vector(*slot["location"]["unreal"]) for _, slot in flat]
    turns = [rotator(slot["axes"]) for _, slot in flat]
    for name, v in {
            "StoreFronts": [u.Name("interact:" + store["front"]) for store, _ in flat], "StoreRides": [slot["rides"] for _, slot in flat],
            "StoreWorld": worlds, "StoreWorldRot": turns, "StoreLocal": worlds, "StoreLocalRot": turns,
            "StoreSizes": [int(slot["size"]) for _, slot in flat], "StoreAccepts": [u.Name(slot.get("accepts") or "None") for _, slot in flat],
            "StoreOccupant": [-1] * len(flat), "ItemSizes": [0 if crystal(i) else int(kept(i, "size", -1)) for i in items],
            "ItemTypes": [u.Name("crystal" if crystal(i) else kept(i, "type", "") or "None") for i in items], "ItemHomeSlots": homes,
            "ItemPlaces": [-1] * len(items), "ItemNeedsOpen": [bool(i.get("store", {}).get("needsOpen")) for i in items],
            "StoresReady": False}.items():
        d.set_editor_property(name, v)


def put(g, array, index, source):
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(array), Index=index, Item=source, bSizeToFit=False)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def valid(g, thing):
    return g.pure("KismetSystemLibrary:IsValid", Object=thing)


def build_core(bp, me):
    """The slot functions; before Take (Unsettle) and the inventory's RestoreHome (CacheStores, SettleAll)."""
    door = u.load_class(None, pp.class_path(DOOR))
    if not door:
        raise RuntimeError("Build BP_LundenSwingDoor (build_interaction.py) before the hand")

    # CacheStores(): each slot's front actor and the slot's pose in that front's frame, while every front still stands
    # at its level-start (exported) state
    g, _ = pp.function(bp, "CacheStores")
    g.run("KismetArrayLibrary:Array_Resize", TargetArray=g.get("StoreFrontActors"),
          Size=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("StoreFronts")))
    tag, k, done = g.loop(g.get("StoreFronts"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    front = g.item(found, 0)
    put(g, "StoreFrontActors", k, front)
    frame = g.pure("Actor:GetTransform", target=g.item(g.get("StoreFrontActors"), k))
    put(g, "StoreLocal", k, g.op("InverseTransformLocation", T=frame, Location=g.item(g.get("StoreWorld"), k)))
    put(g, "StoreLocalRot", k, g.op("InverseTransformRotation", T=frame, Rotation=g.item(g.get("StoreWorldRot"), k)))
    g.fork(done, 700).set("StoresReady", True)

    # FrontOpen(Slot): the slot's front is open (a missing front never shuts a slot)
    g, p = pp.function(bp, "FrontOpen", [("Slot", pp.INT)], [("Open", pp.BOOL)])
    front = g.item(g.get("StoreFrontActors"), p["Slot"])
    missing = g.branch(valid(g, front))
    typed = g.cast(front, ["CastToActor"], u.Actor.static_class(), door)
    g.ret(Open=g.get("TargetOpen", pp.class_path(DOOR), typed))
    g.fork(missing, 500).ret(Open=True)

    # SlotPose(Slot): where the slot is now (a riding slot follows its front)
    g, p = pp.function(bp, "SlotPose", [("Slot", pp.INT)], [("Location", pp.VEC), ("Rotation", pp.ROT)])
    k = p["Slot"]
    front = g.item(g.get("StoreFrontActors"), k)
    fixed = g.branch(both(g, g.item(g.get("StoreRides"), k), valid(g, front)))
    frame = g.pure("Actor:GetTransform", target=front)
    g.ret(Location=g.op("TransformLocation", T=frame, Location=g.item(g.get("StoreLocal"), k)),
          Rotation=g.op("TransformRotation", T=frame, Rotation=g.item(g.get("StoreLocalRot"), k)))
    f = g.fork(fixed, 500)
    f.ret(Location=f.item(f.get("StoreWorld"), k), Rotation=f.item(f.get("StoreWorldRot"), k))

    # Fits(Index, Slot): the slot is free, big enough and takes the thing's type (items.js check 'slot')
    g, p = pp.function(bp, "Fits", [("Index", pp.INT), ("Slot", pp.INT)], [("Ok", pp.BOOL)], pure=True)
    size = g.item(g.get("ItemSizes"), p["Index"])
    accepts = g.item(g.get("StoreAccepts"), p["Slot"])
    g.ret(Ok=both(g, g.op("Less_IntInt", A=g.item(g.get("StoreOccupant"), p["Slot"]), B=0),
                    g.op("GreaterEqual_IntInt", A=size, B=0),
                    g.op("LessEqual_IntInt", A=size, B=g.item(g.get("StoreSizes"), p["Slot"])),
                    g.op("BooleanOR", A=g.op("BooleanOR", A=g.op("EqualEqual_NameName", A=accepts, B="None"),
                         B=g.op("EqualEqual_NameName", A=accepts, B=g.item(g.get("ItemTypes"), p["Index"]))),
                         B=both(g, g.op("EqualEqual_NameName", A=g.item(g.get("ItemTypes"), p["Index"]), B="crystal"),
                                g.op("EqualEqual_NameName", A=accepts, B="glass"), g.item(g.get("StoreRides"), p["Slot"])))))

    # AimSlot(): after Look, with a stored thing in the hand: the free slot that fits it nearest the view ray, within its
    # grab radius + STORE_RADIUS and in reach. An open front's slot must not lie behind the first hit by more than that
    # radius; a shut front's counts only while the view is on that front (E then opens it). -1: none.
    g, _ = pp.function(bp, "AimSlot", [], [("Slot", pp.INT)])
    g.set("AimedSlot", -1)
    g.set("AimedAcross", FAR)
    nothing = g.branch(valid(g, g.get("HitActor")))
    g.set("HitFront", g.pure("Actor:GetAttachParentActor", target=g.get("HitActor")))
    joined = g.at(g.g.add_branch_node())
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    none = g.fork(nothing, 400)
    none.set("HitFront", none.get("HitActor"))
    pp.link(none.exec, pp.inp(joined, "execute"))
    h = g.fork(pp.out(joined, "then"), 0)
    _, k, done = h.loop(h.get("StoreSizes"))
    h.branch(h.pure(me + ":Fits", result="Ok", Index=h.get("Held"), Slot=k))
    pose = h.node_of(me + ":SlotPose", Slot=k)
    h.set("SlotRel", h.op("Subtract_VectorVector", A=pp.out(pose, "Location"), B=h.get("Eye")))
    h.set("SlotAlong", h.op("Dot_VectorVector", A=h.get("SlotRel"), B=h.get("Ahead")))
    is_open = h.pure(me + ":FrontOpen", result="Open", Slot=k)
    along = h.get("SlotAlong")
    across = h.op("VSize", A=h.op("Subtract_VectorVector", A=h.get("SlotRel"), B=h.op("Multiply_VectorFloat", A=h.get("Ahead"), B=along)))
    radius = h.op("Add_DoubleDouble", A=h.item(h.get("GrabRadius"), h.get("Held")), B=STORE_RADIUS)
    in_view = h.op("LessEqual_DoubleDouble", A=along, B=h.op("Add_DoubleDouble", A=h.get("HitDistance"), B=radius))
    on_front = both(h, valid(h, h.get("HitFront")),
                    h.op("EqualEqual_ObjectObject", A=h.get("HitFront"), B=h.item(h.get("StoreFrontActors"), k)))
    seen = h.op("BooleanOR", A=h.op("BooleanAND", A=is_open, B=in_view),
                B=h.op("BooleanAND", A=h.op("Not_PreBool", A=is_open), B=on_front))
    h.branch(both(h, h.op("InRange_FloatFloat", Value=along, Min=0, Max=h.get("Reach"), InclusiveMin=True, InclusiveMax=True),
                  h.op("Less_DoubleDouble", A=across, B=radius), h.op("Less_DoubleDouble", A=across, B=h.get("AimedAcross")), seen))
    h.set("AimedSlot", k)
    h.set("AimedAcross", across)
    h.fork(done, 900).ret(Slot=h.get("AimedSlot"))

    # Settle(Index, Thing, Slot): the thing lies in the slot; a riding slot carries it with its front
    g, p = pp.function(bp, "Settle", [("Index", pp.INT), ("Thing", ACTOR), ("Slot", pp.INT)])
    k = p["Slot"]
    g.branch(g.op("GreaterEqual_IntInt", A=k, B=0))
    put(g, "StoreOccupant", k, p["Index"])
    put(g, "ItemPlaces", p["Index"], k)
    front = g.item(g.get("StoreFrontActors"), k)
    g.branch(both(g, g.item(g.get("StoreRides"), k), valid(g, front)))
    g.run("Actor:K2_AttachToActor", target=p["Thing"], ParentActor=front, LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)

    # Unsettle(Index): the thing leaves its slot (taken into the hand)
    g, p = pp.function(bp, "Unsettle", [("Index", pp.INT)])
    place = g.item(g.get("ItemPlaces"), p["Index"])
    g.branch(g.op("GreaterEqual_IntInt", A=place, B=0))
    put(g, "StoreOccupant", place, -1)
    put(g, "ItemPlaces", p["Index"], -1)

    # SettleAll(): after the saved poses are restored, every stored thing outside the inventory that lies on a slot's
    # level-start pose takes that slot (and rides with its front)
    g, _ = pp.function(bp, "SettleAll")
    tag, i, _ = g.loop(g.get("ItemTags"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("ItemSizes"), i), B=0))
    g.branch(g.op("Not_PreBool", A=g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("SlotItems"), ItemToFind=i)))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=inventory.item_tag(g, tag))
    box, _, _ = g.loop(boxes)
    thing = g.pure("Actor:GetAttachParentActor", target=box)
    g.branch(valid(g, thing))
    spot, k, _ = g.loop(g.get("StoreWorld"))
    # (#2837: only a slot that takes it, so things kept in one place, each in a slot of its own, find their own)
    g.branch(both(g, g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=thing), V2=spot), B=SETTLE),
                  g.pure(me + ":Fits", result="Ok", Index=i, Slot=k)))
    g.run(me + ":Settle", Index=i, Thing=thing, Slot=k)



def build_put(bp, me):
    # RememberSlot(Index, Slot): the save keeps the slot's level-start pose (a drawer is shut again after a restart)
    g, p = pp.function(bp, "RememberSlot", [("Index", pp.INT), ("Slot", pp.INT)])
    profile = g.get("HomeProfile")
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=profile, B=""))
    saved = g.pure(inventory.LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerId", inventory.SAVE, saved), B=profile))
    pose = g.op("MakeTransform", Location=g.item(g.get("StoreWorld"), p["Slot"]), Rotation=g.item(g.get("StoreWorldRot"), p["Slot"]))
    g.run(inventory.MAP + "Map_Add", TargetMap=g.get("HomeTransforms", inventory.SAVE, saved),
          Key=inventory.placement_key(g, g.item(g.get("ItemTags"), p["Index"])), Value=pose)
    g.run(me + ":WriteInventory", Save=saved)
    g.run(inventory.LIBRARY + ":WriteSave", Save=saved)

    # PutInSlot(Slot) -> Used: False at a shut front (E goes on to open it and the thing stays held).
    g, p = pp.function(bp, "PutInSlot", [("Slot", pp.INT)], [("Used", pp.BOOL)])
    k = p["Slot"]
    shut = g.branch(g.pure(me + ":FrontOpen", result="Open", Slot=k))
    pose = g.node_of(me + ":SlotPose", Slot=k)
    g.set("SlotSpot", pp.out(pose, "Location"))
    g.set("SlotTurn", pp.out(pose, "Rotation"))
    g.set("SlotHome", g.op("EqualEqual_IntInt", A=k, B=g.item(g.get("ItemHomeSlots"), g.get("Held"))))
    g.run(me + ":Release", Location=g.get("SlotSpot"), Rotation=g.get("SlotTurn"), Returned=g.get("SlotHome"))
    g.run(me + ":Settle", Index=g.get("ReleaseItem"), Thing=g.get("HeldActor"), Slot=k)
    home = g.branch(g.op("Not_PreBool", A=g.get("SlotHome")))
    g.run(me + ":RememberSlot", Index=g.get("ReleaseItem"), Slot=k)
    g.ret(Used=True)
    g.fork(home, 500).ret(Used=True)
    g.fork(shut, 800).ret(Used=False)

    # SendHome(Item) -> Sent (#3354): the stored thing to its own slot from wherever it is: the hand, the inventory or where
    # it was put down, behind a shut front too (the web's putBack / goHome, items.js move with ignoreShut). False: no
    # home slot, the slot is taken (also by the thing itself) or the thing is not in the level.
    g, p = pp.function(bp, "SendHome", [("Item", pp.NAME)], [("Sent", pp.BOOL)])
    g.set("SendItem", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("ItemTags"), ItemToFind=p["Item"]))
    unknown = g.branch(g.op("GreaterEqual_IntInt", A=g.get("SendItem"), B=0))
    g.set("SendSlot", g.item(g.get("ItemHomeSlots"), g.get("SendItem")))
    homeless = g.branch(g.op("GreaterEqual_IntInt", A=g.get("SendSlot"), B=0))
    taken = g.branch(g.pure(me + ":Fits", result="Ok", Index=g.get("SendItem"), Slot=g.get("SendSlot")))
    pose = g.node_of(me + ":SlotPose", Slot=g.get("SendSlot"))
    g.set("SlotSpot", pp.out(pose, "Location"))
    g.set("SlotTurn", pp.out(pose, "Rotation"))
    elsewhere = g.branch(g.op("EqualEqual_IntInt", A=g.get("SendItem"), B=g.get("Held")))
    g.run(me + ":Release", Location=g.get("SlotSpot"), Rotation=g.get("SlotTurn"), Returned=True)
    g.run(me + ":Settle", Index=g.get("ReleaseItem"), Thing=g.get("HeldActor"), Slot=g.get("SendSlot"))
    g.ret(Sent=True)
    h = g.fork(elsewhere, 900)
    boxes = h.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=inventory.item_tag(h, p["Item"]))
    none = h.branch(h.op("Greater_IntInt", A=h.pure("KismetArrayLibrary:Array_Length", TargetArray=boxes), B=0))
    h.set("SendBox", h.item(boxes, 0))
    h.set("SendThing", h.pure("Actor:GetAttachParentActor", target=h.get("SendBox")))
    missing = h.branch(valid(h, h.get("SendThing")))
    move = h.named("Utilities|FlowControl|Sequence")
    h.step(move, exec_out="then_1")
    pocket = h.fork(pp.out(move, "then_0"), h.y + 300)  # out of the inventory first (as the pan's own way home, build_hob.py)
    at = pocket.pure("KismetArrayLibrary:Array_Find", TargetArray=pocket.get("SlotItems"), ItemToFind=pocket.get("SendItem"))
    pocket.branch(pocket.op("GreaterEqual_IntInt", A=at, B=0))
    put(pocket, "SlotItems", at, -1)
    pocket.set("InventoryDirty", True)
    h.run(me + ":Unsettle", Index=h.get("SendItem"))
    h.run("Actor:K2_DetachFromActor", target=h.get("SendThing"), LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld")
    h.run("Actor:K2_SetActorLocationAndRotation", target=h.get("SendThing"), NewLocation=h.get("SlotSpot"),
          NewRotation=h.get("SlotTurn"), bSweep=False, bTeleport=True)
    h.run(me + ":SetCarryHidden", Thing=h.get("SendThing"), GrabBox=h.get("SendBox"), Hidden=False)
    h.run("Actor:SetActorEnableCollision", target=h.get("SendBox"), bNewActorEnableCollision=True)
    h.run(me + ":Settle", Index=h.get("SendItem"), Thing=h.get("SendThing"), Slot=h.get("SendSlot"))
    h.run(me + ":RememberHome", Placed=True, Index=h.get("SendItem"), Thing=h.get("SendThing"), Returned=True)
    h.ret(Sent=True)
    for n, pin in enumerate((unknown, homeless, taken, none, missing)):
        g.fork(pin, 1500 + 200 * n).ret(Sent=False)
