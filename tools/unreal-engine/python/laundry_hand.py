"""Give the laundry (#2891, build_laundry.py) the normal hand input: E on a machine's panel, and a garment in the hand aimed at
a store slot (refusals and the fold at a wardrobe shelf), before the watering, the dishes, the stores and the put-down."""
import unreal as u

import hand_inventory as inventory
import hand_stores
import player_parts as pp

LAUNDRY = "/Game/Lunden/Laundry/BP_LundenLaundry"
FUNCTIONS = ("TidyGarment", "TidyLaundry")


def defaults(d, carry, laundry):
    items = {item["id"]: i for i, item in enumerate(carry["items"])}
    _, slots = hand_stores.slots_of(carry)
    closets = {store["id"]: store["slots"] for store in carry["stores"]}
    shelves = [slots[(closet, i)] for closet in laundry["wardrobes"] for i in range(len(closets[closet]))]
    d.set_editor_property("LaundryItems", [items[tag] for tag in laundry["garments"]])
    d.set_editor_property("LaundryShelves", shelves)


def build_cleanup(bp, me):
    pp.variables(bp, {"LaundryItems": pp.array(pp.INT), "LaundryShelves": pp.array(pp.INT)})
    g, p = pp.function(bp, "TidyGarment", [("Index", pp.INT)])
    item = p["Index"]
    shelves = g.get("LaundryShelves")
    on_shelf = g.pure("KismetArrayLibrary:Array_Contains", TargetArray=shelves, ItemToFind=g.item(g.get("ItemPlaces"), item))
    g.branch(g.op("Not_PreBool", A=on_shelf))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors",
                   Tag=inventory.item_tag(g, g.item(g.get("ItemTags"), item)))
    box, _, _ = g.loop(boxes)
    thing = g.pure("Actor:GetAttachParentActor", target=box)
    g.branch(hand_stores.valid(g, thing))
    slot, _, _ = g.loop(shelves)
    g.branch(g.pure(me + ":Fits", result="Ok", Index=item, Slot=slot))

    # A garment can start in a pocket, in the hand, or on another store slot.
    move = g.named("Utilities|FlowControl|Sequence")
    g.step(move, exec_out="then_1")
    pocket = g.fork(pp.out(move, "then_0"), g.y + 250)
    index = pocket.pure("KismetArrayLibrary:Array_Find", TargetArray=pocket.get("SlotItems"), ItemToFind=item)
    pocket.branch(pocket.op("GreaterEqual_IntInt", A=index, B=0))
    inventory.store(pocket, "SlotItems", index, -1)
    pocket.set("InventoryDirty", True)
    pocket.branch(pocket.op("EqualEqual_IntInt", A=pocket.get("Held"), B=item))
    pocket.set("Held", -1)

    pose = g.node_of(me + ":SlotPose", Slot=slot)
    g.run(me + ":Unsettle", Index=item)
    g.run("Actor:K2_DetachFromActor", target=thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=pp.out(pose, "Location"),
          NewRotation=pp.out(pose, "Rotation"), bSweep=False, bTeleport=True)
    # The laundry actor has already selected the folded mesh and hidden the body and dirt.
    g.run("Actor:SetActorHiddenInGame", target=thing, bNewHidden=False)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=True)
    g.run(me + ":Settle", Index=item, Thing=thing, Slot=slot)
    g.run(me + ":RememberSlot", Index=item, Slot=slot)
    g.ret()

    g, _ = pp.function(bp, "TidyLaundry")
    g.branch(hand_stores.both(g, g.get("HomeReady"), g.get("StoresReady")))
    item, _, _ = g.loop(g.get("LaundryItems"))
    g.run(me + ":TidyGarment", Index=item)


def present():
    return pp.ASSETS.does_asset_exist(LAUNDRY)


def use(h, me, acted):
    """BP_LundenLaundry.UseLaundry(Hit, Held, HasHeld, Slot): Slot is the free store slot the hand would put the held thing
    into (AimSlot, -1 with an empty hand or none)."""
    cls = u.load_class(None, pp.class_path(LAUNDRY))
    if not cls:
        raise RuntimeError("Build the laundry (build_laundry.py) before rebuilding the hand")
    path = pp.class_path(LAUNDRY)
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=path)
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), cls)
    h.set("AimedSlot", -1)
    empty = h.branch(h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0))
    h.node_of(me + ":AimSlot")
    joined = h.at(h.g.add_branch_node())
    pp.feed(joined, "Condition", True)
    pp.link(h.exec, pp.inp(joined, "execute"))
    pp.link(empty, pp.inp(joined, "execute"))
    h.exec = pp.out(joined, "then")
    uses = h.run(path + ":UseLaundry", target=typed, Hit=h.get("HitActor"), Held=h.get("HeldActor"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Slot=h.get("AimedSlot"))
    unused = h.branch(pp.out(uses, "Used"))
    acted(h)
    converge = h.named("Utilities|FlowControl|Sequence")
    h = h.fork(unused, h.y + 250)
    h.step(converge, exec_out="then_0")
    pp.link(missing, pp.inp(converge, "execute"))
    return h
