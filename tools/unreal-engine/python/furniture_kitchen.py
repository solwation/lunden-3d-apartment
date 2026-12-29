"""#3409: kitchen part of main.js toggleFurniture, on the local menu.

The fixed kitchen remains usable. Stop appliances through their own displays
and audio, save the new state, and hide only the loose parts. A menu restore
must not refill a second time or wake an appliance.
"""
import player_parts as pp
from build_pilot_doors import DOOR
from furniture_interrupt import G, HOB, K, S, actor_job, cast_actor, side
from furniture_items import A, H, R, ROOM, component, contains, release

OVEN = pp.class_path("/Game/Lunden/Kitchen/BP_LundenOven")
COFFEE = pp.class_path("/Game/Lunden/Kitchen/BP_LundenCoffee")
TOASTER = pp.class_path("/Game/Lunden/Kitchen/BP_LundenToaster")
MICRO = pp.class_path("/Game/Lunden/Kitchen/BP_LundenMicrowave")


def matches(g, name, *prefixes):
    text = g.pure(S + "Conv_NameToString", InName=name)
    tests = [g.pure(S + "StartsWith", SourceString=text, InPrefix=p) for p in prefixes]
    result = tests.pop()
    for test in tests:
        result = g.op("BooleanOR", A=result, B=test)
    return result


def held_item(g):
    h = side(g)
    hand = component(h, pp.HAND)
    index = h.get("Held", H, hand)
    h.branch(h.op("GreaterEqual_IntInt", A=index, B=0))
    h.branch(h.item(h.get("HomeKnown", H, hand), index))
    name = h.item(h.get("ItemTags", H, hand), index)
    h.branch(matches(h, name, "kitchen-", "coffee-", "furn_freezer_", "furn_fridge_", "furn_oven_tray",
                     "furn_chickenpiece_", "furn_balloon_beer_", "furn_lounge_beer"))  # (#3413: the lounge sofa's)
    release(h, hand, index, name)


def placements(g):
    # Life food stays put. Never teleport a roommate's things. The servings
    # that F clears must also leave any inactive inventory slot.
    h = side(g)
    hand = component(h, pp.HAND)
    room = component(h, ROOM)
    name, i, _ = h.loop(h.get("ItemTags", H, hand))
    h.branch(h.item(h.get("HomeKnown", H, hand), i))
    h.branch(matches(h, name, "coffee-", "kitchen-milk", "furn_fridge_beer_", "furn_freezer_fries",
                     "kitchen-toaster", "furn_oven_tray", "furn_fridge_chicken", "kitchen-fish-finger", "kitchen-fries-bunch"))
    shared = h.op("BooleanAND", A=h.get("Live", R, room), B=contains(h, h.get("ItemIds", R, room), name))
    h.branch(h.op("Not_PreBool", A=shared))
    disposable = matches(h, name, "kitchen-fish-finger", "kitchen-fries-bunch")
    slots = h.get("SlotItems", H, hand)
    h.branch(h.op("BooleanOR", A=disposable, B=h.op("Not_PreBool", A=contains(h, slots, i))))
    stored = side(h)
    stored.branch(contains(stored, slots, i))
    stored.run(A + "Set", TargetArray=slots, Index=stored.pure(A + "Find", TargetArray=slots, ItemToFind=i),
               Item=-1, bSizeToFit=False)
    stored.set("InventoryDirty", True, H, hand)
    loose = h.branch(h.op("GreaterEqual_IntInt", A=h.item(h.get("ItemHomeSlots", H, hand), i), B=0))
    h.run(H + ":SendHome", hand, Item=name)
    h = h.fork(loose, 1250)
    text = h.pure(S + "Conv_NameToString", InName=name)
    tag = h.pure(S + "Conv_StringToName", InString=h.pure(S + "Concat_StrStr", A="carry:", B=text))
    box, _, _ = h.loop(h.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
    thing = h.pure("Actor:GetAttachParentActor", box)
    h.branch(h.pure(K + "IsValid", Object=thing))
    location = h.item(h.get("HomeLocation", H, hand), i)
    rotation = h.item(h.get("HomeRotation", H, hand), i)
    same = h.op("BooleanAND",
                A=h.op("EqualEqual_VectorVector", A=h.pure("Actor:K2_GetActorLocation", thing), B=location, ErrorTolerance=.01),
                B=h.op("EqualEqual_RotatorRotator", A=h.pure("Actor:K2_GetActorRotation", thing), B=rotation, ErrorTolerance=.01))
    h.branch(h.op("BooleanOR", A=disposable, B=h.op("Not_PreBool", A=same)))
    h.run("Actor:K2_DetachFromActor", thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    h.run("Actor:K2_SetActorLocationAndRotation", thing, NewLocation=location, NewRotation=rotation, bSweep=False, bTeleport=True)
    h.run(H + ":RememberHome", hand, Placed=True, Index=i, Thing=thing, Returned=True)


def hob_reset(g):
    h, hob = actor_job(g, HOB)
    h.branch(h.get("HobLoaded", HOB, hob))
    # #2849: CloseDoor refuses while a cold drawer is still open.
    for drawers in (True, False):
        d = side(h)
        actor, _, _ = d.loop(d.get("FridgeDoors", HOB, hob))
        door = cast_actor(d, actor, DOOR)
        if drawers:
            drawer, _, _ = d.loop(d.get("Blockers", DOOR, door))
            door = cast_actor(d, drawer, DOOR)
        d.branch(d.get("TargetOpen", DOOR, door))
        d.run(DOOR + ":CloseDoor", door)
    h.run(HOB + ":TickFridges", hob, Delta=0.)
    # FishTaken includes other players' x slots (fish_share.ShareMirror).
    local = side(h)
    room = component(local, ROOM)
    local.branch(local.op("Not_PreBool", A=local.get("Live", R, room)))
    local.set("FishTaken", 0, HOB, hob)
    local.set("FishOut", False, HOB, hob)
    for field, value in (("HobOn", False), ("GlowK", 0.)):
        h.set(field, value, HOB, hob)
    h.run(HOB + ":TickSound", hob, Delta=0.)
    h.run(HOB + ":UpdateHob", hob)
    h.run(HOB + ":SaveHob", hob)


def oven_reset(g, me):
    h, oven = actor_job(g, OVEN)
    h.branch(h.get("OvenLoaded", OVEN, oven))
    # Always quiet the appliances locally. Shared food and servings keep the
    # room's quantities and positions until the owner changes them.
    local = side(h)
    room = component(local, ROOM)
    local.branch(local.op("Not_PreBool", A=local.get("Live", R, room)))
    for field in ("FishOnTray", "FishInPan", "FishInFryer"):
        local.set(field, False, OVEN, oven)
    local.set("FishCook", 0., OVEN, oven)
    local.set("FishBitten", 0, OVEN, oven)
    for field in ("ChickenOnTray", "ChickenGrillPlaced", "Grilling"):
        local.set(field, False, OVEN, oven)
    local.set("ChickenGrill", 0, OVEN, oven)
    local.set("FriesPoursUsed", 0, OVEN, oven)
    boxes = side(local)
    box, _, _ = boxes.loop(boxes.get("FriesBunchBoxes", OVEN, oven))
    boxes.branch(boxes.pure(K + "IsValid", Object=box))
    boxes.run("Actor:SetActorEnableCollision", box, bNewActorEnableCollision=False)
    for field, value in (("FriesServings", 0), ("FriesServingCooks", 0.)):
        b = side(local)
        values = b.get(field, OVEN, oven)
        _, i, _ = b.loop(values)
        b.run(A + "Set", TargetArray=values, Index=i, Item=value, bSizeToFit=False)
    # ChickenCook, missing pieces, rewards and the rest of the meals survive.
    for field in ("HoodOn", "HoodDrawn", "FryerOpen", "FryerRunning", "FryerDone", "FryerSmoky"):
        h.set(field, False, OVEN, oven)
    for field in ("FriesCount", "TrayFriesCount"):
        h.set(field, 0, OVEN, oven)
    for field in ("SmokeT", "FryerTravel", "FryerLeft", "FryerGlowLevel", "FriesCook", "TrayFriesCook", "SmokyFor"):
        h.set(field, 0., OVEN, oven)
    for field, method, args in (
            ("HoodVoice", "AudioComponent:Stop", {}),
            ("HoodLed", "Actor:SetActorHiddenInGame", {"bNewHidden": True}),
            ("ChickenSmoke", "SceneComponent:SetVisibility", {"bNewVisibility": False, "bPropagateToChildren": False})):
        b = side(h)
        part = b.get(field, OVEN, oven)
        b.branch(b.pure(K + "IsValid", Object=part))
        b.run(method, part, **args)
    h.run(OVEN + ":TickFryer", oven, Delta=0.)
    h.run(OVEN + ":TickAlarm", oven, Delta=0.)
    for method in ("FryerDisplay", "ShowFries", "TrayShowFries", "ShowFriesServings", "SaveOven"):
        h.run(OVEN + ":" + method, oven)
    # The picks and TextRender display belong to the controller level,
    # separate from the imported basket and housing.
    for field in ("FryerHandle", "FryerPanel", "FryerDigits"):
        b = side(h)
        part = b.get(field, OVEN, oven)
        b.branch(b.pure(K + "IsValid", Object=part))
        if field == "FryerDigits":
            part = b.pure("ActorComponent:GetOwner", part)
        b.run(me + ":HideFurnitureTree", Root=part)


def coffee_reset(g, me):
    h, maker = actor_job(g, COFFEE)
    h.branch(h.get("CoffeeLoaded", COFFEE, maker))
    # src/coffee.js reset clears water and grounds but not brewed coffee.
    for field, value in (("Brewing", False), ("Water", 0.), ("Grounds", 0), ("Spent", False),
                         ("JugWater", 0.), ("BrewWater", 0.), ("Elapsed", 0.), ("ScoopFull", False)):
        h.set(field, value, COFFEE, maker)
    h.run(COFFEE + ":SoundBrew", maker, Powered=False)
    h.run(COFFEE + ":UpdateCoffee", maker)
    hand = component(h, pp.HAND)
    room = component(h, ROOM)
    local = side(h)
    local.branch(local.op("Not_PreBool", A=local.get("Live", R, room)))
    local.run(COFFEE + ":RefillBroken", maker)
    cups = side(h)
    cup, i, _ = cups.loop(cups.get("Cups", COFFEE, maker))
    cups.branch(cups.pure(K + "IsValid", Object=cup))
    cups.run(A + "AddUnique", TargetArray=cups.get("FurnitureExtras", H, hand), NewItem=cup)
    visible = cups
    cups = side(visible)
    cups.branch(cups.op("Not_PreBool", A=cups.get("Live", R, room)))
    name = cups.pure(S + "Conv_StringToName", InString=cups.item(cups.get("CupIds", COFFEE, maker), i))
    idx = cups.pure(A + "Find", TargetArray=cups.get("ItemTags", H, hand), ItemToFind=name)
    cups.branch(cups.op("Not_PreBool", A=contains(cups, cups.get("SlotItems", H, hand), idx)))
    for field in ("CupAmounts", "CupMilk", "CupWhisky", "CupHeat"):
        cups.run(A + "Set", TargetArray=cups.get(field, COFFEE, maker), Index=i, Item=0., bSizeToFit=False)
    cups.run(COFFEE + ":ShowCup", maker, Index=i)
    visible.run(me + ":HideFurnitureTree", Root=cup)
    h.run(COFFEE + ":SaveCoffee", maker)
    for field in ("Jug", "Scoop", "JarLid", "JarBox", "MachineBox", "SwitchBox"):
        b = side(h)
        part = b.get(field, COFFEE, maker)
        b.branch(b.pure(K + "IsValid", Object=part))
        if field in ("Jug", "Scoop"):
            b.run(A + "AddUnique", TargetArray=b.get("FurnitureExtras", H, hand), NewItem=part)
        if field in ("JarBox", "MachineBox"):
            part = b.pure("Actor:GetAttachParentActor", part)
            b.branch(b.pure(K + "IsValid", Object=part))
        b.run(me + ":HideFurnitureTree", Root=part)


def kitchen_parts(g, hidden):
    # The hob and oven keep updating actor visibility every frame. Mask the
    # mesh components once, leaving the actor state to those controllers.
    def mask(b, actor, value):
        b.branch(b.pure(K + "IsValid", Object=actor))
        b.run("SceneComponent:SetHiddenInGame", b.pure("Actor:K2_GetRootComponent", actor),
              NewHidden=value, bPropagateToChildren=False)

    h, hob = actor_job(g, HOB)
    mask(side(h), h.get("Smear", HOB, hob), hidden)
    for field in ("EggRaw", "EggHalf", "EggCooked", "EggBurnt"):
        b = side(h)
        actor, _, _ = b.loop(b.get(field, HOB, hob))
        in_pan = b.op("EqualEqual_IntInt", A=b.get("EggState", HOB, hob), B=1)
        mask(b, actor, b.op("BooleanAND", A=hidden, B=in_pan))
    egg, _, _ = h.loop(h.get("CartonEggParts", HOB, hob))
    mask(h, egg, hidden)
    o, oven = actor_job(g, OVEN)
    plate, _, _ = o.loop(o.get("Plates", OVEN, oven))
    mask(o, plate, hidden)
    # The brewer's red switch is an independent exported part. UpdateCoffee
    # also controls the jug contents even when the jug itself is hidden.
    c, maker = actor_job(g, COFFEE)
    for field in ("SwitchOff", "SwitchOn", "JugCoffeeMesh"):
        mask(side(c), c.get(field, COFFEE, maker), hidden)


def build(bp):
    g, p = pp.function(bp, "SetFurnitureKitchen", [("Hidden", pp.BOOL)])
    me = bp.generated_class().get_path_name()
    kitchen_parts(g, p["Hidden"])
    g.branch(p["Hidden"])
    # The task card, its use target and its pick box ride on the fixed
    # cupboard door. Leave the door and its own grip usable (#3415).
    notes = side(g)
    piece, _, _ = notes.loop(notes.pure(G + "GetAllActorsWithTag", result="OutActors", Tag="task-note"))
    notes.run(me + ":DisableFurnitureActor", Thing=piece)
    held_item(g)
    placements(g)
    hob_reset(g)
    oven_reset(g, me)
    m, microwave = actor_job(g, MICRO)
    m.run(MICRO + ":Stop", microwave)
    m.set("Done", False, MICRO, microwave)
    m.set("Left", 0., MICRO, microwave)
    # Stop alone leaves Live and its hum on until the first unpaused frame.
    m.run(MICRO + ":TickMicrowave", microwave, Delta=0.)
    coffee_reset(g, me)
    for cls, field in ((HOB, "Pan"), (OVEN, "Tray"), (TOASTER, "Anchor")):
        b, control = actor_job(g, cls)
        part = b.get(field, cls, control)
        b.branch(b.pure(K + "IsValid", Object=part))
        if cls == TOASTER:
            b.set("WantPlug", False, TOASTER, control)
            b.run(TOASTER + ":TickToaster", control, Delta=0.)
        b.run(me + ":HideFurnitureTree", Root=part)
