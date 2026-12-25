"""L1007 fries: one freezer bag and serving, with the basket and oven tray using their own heat."""
import unreal as u

import build_stats as stats  # noqa: E402  #2876: the local variable helpers
import player_parts as pp
from build_coffee import visibility_pick
from build_pilot_doors import attach

LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_oven"
ACTOR = pp.BP.get_object_reference_type(u.Actor)
COMPONENT = pp.BP.get_object_reference_type(u.StaticMeshComponent)
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic)
COLOR = pp.BP.get_struct_type(u.LinearColor.static_struct())
STATE = {"FriesPoursUsed": pp.INT, "FriesCount": pp.INT, "FriesCook": pp.REAL}
# #2341: servings taken out that lie out at once, each its own carry item (the web's pool of FriesBunch is unbounded;
# nine hold a full double load, 36 fries in fours). Saved per slot as KitchenValues l1007.airfryer.<key><slot>, slot 0
# without the number (the key of the earlier single serving). Array variable -> (saved key, kind).
SLOTS = 9
SERVINGS = {"FriesServings": ("FriesServed", pp.INT), "FriesServingCooks": ("FriesServedCook", pp.REAL)}
RETIRED = ("FriesServed", "FriesServedCook", "FriesBunch", "FriesBunchBox", "FriesBunchMid")
TRAY_STATE = {"TrayFriesCount": pp.INT, "TrayFriesCook": pp.REAL}
LOAD_FUNCTIONS = ("ShowFries", "PaintFries", "TickFries", "PourFries", "ServeFries")
# #2341: the bag ('g0') and the servings ('y<i>') in the shared room (BPC_LundenSharedThings; share() below; the oven's
# ShareData / ShareLoad / ShareOther / ShareSpent call these and the fish fingers' own, fish_share.py)
SHARE_FUNCTIONS = ("FriesShareData", "FriesShareLoad", "FriesShareOther", "FriesShareSpent")
FUNCTIONS = ("FindFriesBag", "FindTrayFries", "ShowFriesServing", "PaintFriesServing", "ShowFriesServings", "EatFries",
             *(vessel + name for vessel in ("", "Tray") for name in LOAD_FUNCTIONS), *SHARE_FUNCTIONS)
Q = "%22"  # a quote as the launcher's bridge carries it (PresencePacket.EncodeName)
TRAY_TEXTS = {key: "TrayFries" + key[0].upper() + key[1:]
              for key in ("full", "frozen", "onTray", "inFryer", "fish", "chicken", "busy")}
TEXTS = {"empty": "FriesEmpty", "fish": "FriesFish", "full": "FriesFull", "heated": "FriesHeated",
         "frozen": "FriesFrozen", "warming": "FriesWarming", "busy": "FriesBusy"}


def variables():
    return {
        **{v: ACTOR for v in ("FriesBag", "TrayFriesAnchor", "TrayFriesBox")},
        "FriesBunches": pp.array(ACTOR), "FriesBunchBoxes": pp.array(ACTOR),
        **{v: pp.array(kind) for v, (_, kind) in SERVINGS.items()},
        "FriesBagTag": pp.NAME, "FriesHeap": pp.array(COMPONENT), "FriesSticks": pp.array(COMPONENT),
        "TrayFriesHeap": pp.array(COMPONENT), "TrayFriesMid": MID, "TrayFriesOffset": pp.VEC, "TrayFriesRate": pp.REAL,
        "FriesHeapMid": MID, "FriesPalette": pp.array(COLOR),
        **{v: pp.INT for v in ("FriesPortions", "FriesPour", "FriesCapacity", "FriesServing")},
        **{v: pp.REAL for v in ("FriesRate", "FriesGolden", "FriesBurnAt", "FriesBurnt")},
        **{v: pp.STRING for v in (*TEXTS.values(), *TRAY_TEXTS.values())},
        "FriesShareSlot": pp.INT, "FriesShareText": pp.STRING, "FriesShareCount": pp.INT,  # #2341 (share)
    }


def carry_item(row, fallback_icon):
    held = row["held"]
    return {"id": row["id"], "name": "pommesen", "held": {k: held[k] for k in ("location", "axes")},
            "hand": held["hand"], "pocketable": True, "icon": fallback_icon, "grab": {"half": row["half"]},
            "rest": {"lift": 0.1, "axes": {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}}}


def saved_key(key, slot):
    return key + (str(slot) if slot else "")


def bunch_ids(row):
    return [row["id"]] + [f"{row['id']}-{n}" for n in range(2, SLOTS + 1)]


def carry_items(row, fallback_icon):
    return [{**carry_item(row, fallback_icon), "id": item} for item in bunch_ids(row)]


def build(bp, me, oven):
    g, _ = pp.function(bp, "FindFriesBag")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("FriesBag"))))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get("FriesBagTag"))
    box, _, _ = g.loop(boxes)
    g.set("FriesBag", g.pure("Actor:GetAttachParentActor", target=box))
    bag_shape(g)

    serving_views(bp, me)
    build_load(bp, me, oven, tray=False)
    build_load(bp, me, oven, tray=True)

    g, _ = pp.function(bp, "FindTrayFries")
    tray, anchor = g.get("Tray"), g.get("TrayFriesAnchor")
    g.branch(oven.both(g, *(g.pure("KismetSystemLibrary:IsValid", Object=a) for a in (tray, anchor))))
    g.run(me + ":Ride", Thing=anchor, Parent=tray, Location=g.get("TrayFriesOffset"),
          Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0))
    g.run(me + ":TrayShowFries")
    g.run(me + ":TrayPaintFries")

    g, p = pp.function(bp, "EatFries", [("Slot", pp.INT)], outputs=[("Gone", pp.BOOL)])
    left = g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.item(g.get("FriesServings"), p["Slot"]), B=1))
    array_set(g, "FriesServings", p["Slot"], left)
    g.run(me + ":CountStat", Key="fries", Amount=1)  # #2876: src/fries.js onEaten, once per fry
    g.run(me + ":ShowFriesServing", Slot=p["Slot"])
    g.run(me + ":SaveOven")
    g.ret(Gone=g.op("EqualEqual_IntInt", A=g.item(g.get("FriesServings"), p["Slot"]), B=0))
    share(bp, me)


def share(bp, me):
    """#2341: the bag and the servings in the shared room, as main.js registers them: the bag 'g0' carries the portions
    left in it while it is not full (`{"l":<left>}`; none: a full bag), a serving 'y<i>' (a FriesBunch, its slot here)
    the fries left in it and how far they are cooked in eighths of FRIES.golden (`{"n":<n>,"c":<cook>}`; it never goes
    back in the basket, so at home it is eaten or cleared away: `usedUp`). BPC_LundenSharedThings calls these through
    the oven's ShareData / ShareLoad / ShareOther / ShareSpent (fish_share.py):
      ShareData(Thing) -> Data   `\\t{…}` with the quotes as %22, '' for a full bag, an empty serving or another thing.
      ShareLoad(Thing, Data)     the room's word: the bag with that many portions left ('' : full again, load(b, null));
                                 a serving with that many fries at that cooking ('' : none, gone).
      ShareOther(Thing, Other)   a serving another player holds is out of ours (it is in their hand only).
      ShareSpent(Thing)          a serving the room has at home is eaten (also in the welcome); the bag keeps its own."""
    s = "KismetStringLibrary:"

    def slot_of(g, thing):
        g.set("FriesShareSlot", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("FriesBunches"), ItemToFind=thing))
        return g.op("GreaterEqual_IntInt", A=g.get("FriesShareSlot"), B=0)

    def cat(g, *parts):
        out = parts[0]
        for part in parts[1:]:
            out = g.pure(s + "Concat_StrStr", A=out, B=part)
        return out

    g, p = pp.function(bp, "FriesShareData", [("Thing", ACTOR)], [("Data", pp.STRING)])
    g.set("FriesShareText", "")
    bunch = g.branch(g.op("EqualEqual_ObjectObject", A=p["Thing"], B=g.get("FriesBag")))
    left = g.op("Subtract_IntInt", A=g.get("FriesPortions"), B=g.get("FriesPoursUsed"))
    full = g.branch(g.op("Less_IntInt", A=left, B=g.get("FriesPortions")))
    g.set("FriesShareText", cat(g, f"\t{{{Q}l{Q}:", g.pure(s + "Conv_IntToString", InInt=g.op("Max", A=0, B=left)), "}"))
    g.ret(Data=g.get("FriesShareText"))
    g.fork(full, g.y + 250).ret(Data="")
    b = g.fork(bunch, g.y + 500)
    other = b.branch(slot_of(b, p["Thing"]))
    n = b.item(b.get("FriesServings"), b.get("FriesShareSlot"))
    empty = b.branch(b.op("Greater_IntInt", A=n, B=0))
    eighths = b.op("Round", A=b.op("Multiply_DoubleDouble", A=b.op("Divide_DoubleDouble", A=b.item(
        b.get("FriesServingCooks"), b.get("FriesShareSlot")), B=b.get("FriesGolden")), B=8.0))
    cook = b.op("Divide_DoubleDouble", A=b.op("Conv_IntToDouble", InInt=b.op("Clamp", Value=eighths, Min=0, Max=48)), B=8.0)
    b.set("FriesShareText", cat(b, f"\t{{{Q}n{Q}:", b.pure(s + "Conv_IntToString", InInt=n), f",{Q}c{Q}:",
                                b.pure(s + "Conv_DoubleToString", InDouble=cook), "}"))
    b.ret(Data=b.get("FriesShareText"))
    for pin, y in ((other, b.y + 250), (empty, b.y + 400)):
        b.fork(pin, y).ret(Data="")

    def serving(g, count, cook):
        """The serving in FriesShareSlot gets `count` fries at `cook` s (none: gone, its box off)."""
        g.set("FriesShareCount", g.op("Clamp", Value=count, Min=0, Max=g.get("FriesServing")))
        array_set(g, "FriesServings", g.get("FriesShareSlot"), g.get("FriesShareCount"))
        array_set(g, "FriesServingCooks", g.get("FriesShareSlot"), cook)
        g.run(me + ":ShowFriesServing", Slot=g.get("FriesShareSlot"))
        g.run(me + ":PaintFriesServing", Slot=g.get("FriesShareSlot"))
        g.run("Actor:SetActorEnableCollision", target=g.item(g.get("FriesBunchBoxes"), g.get("FriesShareSlot")),
              bNewActorEnableCollision=g.op("Greater_IntInt", A=g.get("FriesShareCount"), B=0))
        g.run(me + ":SaveOven")

    g, p = pp.function(bp, "FriesShareLoad", [("Thing", ACTOR), ("Data", pp.STRING)])
    data = p["Data"]
    g.branch(g.get("OvenLoaded"))
    none = g.pure(s + "EqualEqual_StrStr", A=data, B="")
    bunch = g.branch(g.op("EqualEqual_ObjectObject", A=p["Thing"], B=g.get("FriesBag")))
    # (after `{%22l%22:`; the number ends at `}`, where the conversion stops)
    told = g.pure(s + "Conv_StringToInt", InString=g.pure(s + "RightChop", SourceString=data, Count=len(f"{{{Q}l{Q}:")))
    left = g.op("SelectInt", A=g.get("FriesPortions"), B=g.op("Clamp", Value=told, Min=0, Max=g.get("FriesPortions")), bPickA=none)
    g.set("FriesPoursUsed", g.op("Subtract_IntInt", A=g.get("FriesPortions"), B=left))
    bag_shape(g)
    g.run(me + ":SaveOven")
    b = g.fork(bunch, g.y + 400)
    b.branch(slot_of(b, p["Thing"]))
    count = b.pure(s + "Conv_StringToInt", InString=b.pure(s + "RightChop", SourceString=data, Count=len(f"{{{Q}n{Q}:")))
    token = f"{Q}c{Q}:"
    at = b.pure(s + "FindSubstring", SearchIn=data, Substring=token, bUseCase=True, bSearchFromEnd=False, StartPosition=-1)
    c = b.pure(s + "Conv_StringToDouble", InString=b.pure(s + "RightChop", SourceString=data,
                                                           Count=b.op("Add_IntInt", A=at, B=len(token))))
    cook = b.op("Multiply_DoubleDouble", A=b.op("FClamp", Value=c, Min=0.0, Max=6.0), B=b.get("FriesGolden"))
    serving(b, b.op("SelectInt", A=0, B=count, bPickA=b.op("BooleanOR", A=none, B=b.op("Less_IntInt", A=at, B=0))),
            b.op("SelectFloat", A=0.0, B=cook, bPickA=none))

    g, p = pp.function(bp, "FriesShareOther", [("Thing", ACTOR), ("Other", pp.BOOL)])
    g.branch(p["Other"])
    g.branch(slot_of(g, p["Thing"]))
    serving(g, 0, 0.0)

    g, p = pp.function(bp, "FriesShareSpent", [("Thing", ACTOR)])
    g.branch(slot_of(g, p["Thing"]))
    serving(g, 0, 0.0)


def show(bp, oven, name, meshes, count, material):
    g, _ = pp.function(bp, name)
    need_mid = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get(material))))
    g.set(material, g.pure("PrimitiveComponent:CreateDynamicMaterialInstance",
                           target=g.item(g.get(meshes), 0), ElementIndex=0))
    oven.join(g, g.exec, need_mid)
    part, i, _ = g.loop(g.get(meshes))
    g.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=0, Material=g.get(material))
    # Keep the visibility per component when the hand shows the whole serving after a pocket swap.
    g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=g.op("Less_IntInt", A=i, B=g.get(count)),
          bPropagateToChildren=False)


def paint(bp, name, heat, material):
    g, _ = pp.function(bp, name)
    colour = heat_colour(g, g.get(heat))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get(material)))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get(material), ParameterName="BaseColorFactor", Value=colour)


def array_set(g, name, index, value):
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(name), Index=index, Item=value, bSizeToFit=True)


def stick_of(g, slot, j):
    return g.item(g.get("FriesSticks"), g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=slot, B=g.get("FriesServing")), B=j))


def heat_colour(g, cook):
    tan = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=cook, B=g.get("FriesGolden")), Min=0, Max=1)
    dark = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=g.get("FriesBurnAt")),
                                    B=g.op("Subtract_DoubleDouble", A=g.get("FriesBurnt"), B=g.get("FriesBurnAt"))), Min=0, Max=1)
    palette = g.get("FriesPalette")
    golden = g.op("LinearColorLerp", A=g.item(palette, 0), B=g.item(palette, 1), Alpha=tan)
    return g.op("LinearColorLerp", A=golden, B=g.item(palette, 2), Alpha=dark)


def serving_views(bp, me):
    """ShowFriesServing / PaintFriesServing(Slot): that bunch's sticks and their shade; ShowFriesServings(): all of them."""
    g, p = pp.function(bp, "ShowFriesServing", [("Slot", pp.INT)])
    j, _ = g.count(0, g.op("Subtract_IntInt", A=g.get("FriesServing"), B=1))
    # Keep the visibility per component when the hand shows the whole serving after a pocket swap.
    g.run("SceneComponent:SetVisibility", target=stick_of(g, p["Slot"], j),
          bNewVisibility=g.op("Less_IntInt", A=j, B=g.item(g.get("FriesServings"), p["Slot"])), bPropagateToChildren=False)

    g, p = pp.function(bp, "PaintFriesServing", [("Slot", pp.INT)])
    j, _ = g.count(0, g.op("Subtract_IntInt", A=g.get("FriesServing"), B=1))
    mid = g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=stick_of(g, p["Slot"], j), ElementIndex=0)
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=pp.out(mid, "ReturnValue"),
          ParameterName="BaseColorFactor", Value=heat_colour(g, g.item(g.get("FriesServingCooks"), p["Slot"])))

    g, _ = pp.function(bp, "ShowFriesServings")
    slot, _ = g.count(0, SLOTS - 1)
    g.run(me + ":ShowFriesServing", Slot=slot)
    g.run(me + ":PaintFriesServing", Slot=slot)


def build_load(bp, me, oven, tray):
    prefix = "Tray" if tray else ""
    count, heat, rate = (prefix + "Fries" + key for key in ("Count", "Cook", "Rate"))
    other_count = "FriesCount" if tray else "TrayFriesCount"
    show_name, paint_name, tick_name, pour_name, serve_name = (prefix + name for name in LOAD_FUNCTIONS)
    material = "TrayFriesMid" if tray else "FriesHeapMid"
    show(bp, oven, show_name, prefix + "FriesHeap", count, material)
    paint(bp, paint_name, heat, material)

    g, p = pp.function(bp, tick_name, [("Elapsed", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.get(count), B=0))
    stats.local(g, "WasBurnt", pp.BOOL)
    stats.lset(g, "WasBurnt", g.op("GreaterEqual_DoubleDouble", A=g.get(heat), B=g.get("FriesBurnAt")))
    g.set(heat, g.op("FMin", A=g.get("FriesBurnt"), B=g.op("Add_DoubleDouble", A=g.get(heat),
                        B=g.op("Multiply_DoubleDouble", A=p["Elapsed"], B=g.get(rate)))))
    g.run(me + ":" + paint_name)
    if tray:
        g.run(me + ":CheckpointOven")
    # #2876: src/fries.js onBurnt: main.js bump('friesBurnt') and penalize('burnt'), once per load
    g.branch(oven.both(g, g.op("GreaterEqual_DoubleDouble", A=g.get(heat), B=g.get("FriesBurnAt")),
                       g.op("Not_PreBool", A=stats.lget(g, "WasBurnt"))))
    g.run(me + ":CountStat", Key="friesBurnt", Amount=1)
    g.run(me + ":PenalizeScore", Key="burnt")

    g, _ = pp.function(bp, pour_name)
    after = g.op("Add_IntInt", A=g.get(count), B=g.get("FriesPour"))
    checks = [(g.op("Less_IntInt", A=g.get("FriesPoursUsed"), B=g.get("FriesPortions")), "FriesEmpty")]
    if tray:
        checks.extend((
            (g.pure(me + ":TrayOpen", result="Yes"), "TextOpen"),
            (g.op("Not_PreBool", A=g.get("FishOnTray")), "TrayFriesFish"),
            (g.op("Not_PreBool", A=g.get("ChickenOnTray")), "TrayFriesChicken"),
        ))
    else:
        checks.append((g.op("Not_PreBool", A=g.get("FishInFryer")), "FriesFish"))
    checks.extend((
        (g.op("EqualEqual_IntInt", A=g.get(other_count), B=0), "TrayFriesInFryer" if tray else "TrayFriesOnTray"),
        (g.op("LessEqual_IntInt", A=after, B=g.get("FriesCapacity")), "TrayFriesFull" if tray else "FriesFull"),
        (g.op("LessEqual_DoubleDouble", A=g.get(heat), B=0), "FriesHeated"),
    ))
    for i, (condition, message) in enumerate(checks):
        refusal = g.fork(g.branch(condition), 350 + i * 230)
        refusal.run(me + ":Refuse", Text=refusal.get(message))
        refusal.ret()
    g.set(count, after)
    g.set("FriesPoursUsed", g.op("Add_IntInt", A=g.get("FriesPoursUsed"), B=1))
    bag_shape(g)
    g.run(me + ":" + show_name)
    g.run(me + ":" + paint_name)
    g.run(me + ":SaveOven")

    g, _ = pp.function(bp, serve_name, outputs=[("Grab", ACTOR)])
    ready = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get(heat), B=g.get("FriesGolden")))
    h = g.fork(ready, 450)
    h.run(me + ":Refuse", Text=h.op("SelectString", A=h.get("FriesWarming"), B=h.get("TrayFriesFrozen" if tray else "FriesFrozen"),
                                   bPickA=h.op("Greater_DoubleDouble", A=h.get(heat), B=0)))
    h.ret(Grab=None)
    # The first slot with nothing lying out; kept in a local, since taking it changes what the search would find.
    stats.local(g, "Slot", pp.INT)
    stats.lset(g, "Slot", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("FriesServings"), ItemToFind=0))
    free = g.branch(g.op("GreaterEqual_IntInt", A=stats.lget(g, "Slot"), B=0))
    h = g.fork(free, 700)
    h.run(me + ":Refuse", Text="Ät upp pommesen du tagit först")
    h.ret(Grab=None)
    array_set(g, "FriesServings", stats.lget(g, "Slot"), g.op("Min", A=g.get("FriesServing"), B=g.get(count)))
    array_set(g, "FriesServingCooks", stats.lget(g, "Slot"), g.get(heat))
    g.set(count, g.op("Subtract_IntInt", A=g.get(count), B=g.item(g.get("FriesServings"), stats.lget(g, "Slot"))))
    g.set(heat, g.op("SelectFloat", A=0, B=g.get(heat), bPickA=g.op("EqualEqual_IntInt", A=g.get(count), B=0)))
    g.run(me + ":" + show_name)
    g.run(me + ":ShowFriesServing", Slot=stats.lget(g, "Slot"))
    g.run(me + ":PaintFriesServing", Slot=stats.lget(g, "Slot"))
    g.run(me + ":SaveOven")
    box = g.item(g.get("FriesBunchBoxes"), stats.lget(g, "Slot"))
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=True)
    g.ret(Grab=box)


def bag_shape(g):
    used = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("FriesPoursUsed")),
                B=g.op("Conv_IntToDouble", InInt=g.get("FriesPortions")))
    thickness = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Multiply_DoubleDouble", A=0.55, B=used))
    g.run("Actor:SetActorScale3D", target=g.get("FriesBag"), NewScale3D=g.op("MakeVector", X=1, Y=thickness, Z=1))


def place(actors, anchor, row, linear, rotator):
    world = anchor.get_actor_transform()
    b = row["bunch"]
    bunches, boxes, fries = [], [], []
    for slot, item in enumerate(bunch_ids(b)):
        # While a serving is empty, its normal carry box is disabled. Put its home just to the side
        # of the appliance, so a saved serving without a more recent hand/surface pose still has a home.
        home = u.MathLibrary.transform_location(world, u.Vector(-20, (slot - SLOTS // 2) * 4 if slot else 0, 2))
        bunch = actors.spawn_actor_from_class(u.TargetPoint, home)
        bunch.set_actor_label("Air fryer fries serving" + (f" {slot + 1}" if slot else ""))
        bunch.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        box = visibility_pick(actors, bunch, bunch.get_actor_label() + " grab", "carry:" + item,
                              (home.x + b["half"][0], home.y, home.z), b["half"])
        box.set_actor_enable_collision(False)
        bunches.append(bunch)
        boxes.append(box)
        fries.extend(sticks(actors, bunch, b["sticks"], rotator))

    if len(b["sticks"]) != row["serving"]:
        raise RuntimeError("A serving's sticks must match its size")
    return {
        "FriesBagTag": u.Name("carry:" + row["bag"]), "FriesBunches": bunches, "FriesBunchBoxes": boxes,
        "FriesServings": [0] * SLOTS, "FriesServingCooks": [0.0] * SLOTS,
        "FriesHeap": sticks(actors, anchor, row["heap"], rotator), "FriesSticks": fries,
        "FriesPortions": row["portions"], "FriesPour": row["pour"], "FriesCapacity": row["capacity"],
        "FriesServing": row["serving"], "FriesRate": row["rate"], "FriesGolden": float(row["golden"]),
        "FriesBurnAt": float(row["burnAt"]), "FriesBurnt": float(row["burnt"]),
        "FriesPalette": [linear(f"{colour:06x}") for colour in row["colours"]],
        **{prop: row["texts"][key] for key, prop in TEXTS.items()},
    }



def place_tray(actors, home, row, heap, rotator):
    anchor = actors.spawn_actor_from_class(u.TargetPoint, home + u.Vector(*row["offset"]))
    anchor.set_actor_label("Oven tray fries")
    anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    centre = home + u.Vector(*row["centre"])
    box = visibility_pick(actors, anchor, "Oven tray fries pick", "oven:fries", (centre.x, centre.y, centre.z), (10, 8, 2))
    box.set_actor_enable_collision(False)
    return {
        "TrayFriesAnchor": anchor, "TrayFriesBox": box, "TrayFriesOffset": u.Vector(*row["offset"]),
        "TrayFriesRate": float(row["rate"]), "TrayFriesHeap": sticks(actors, anchor, heap, rotator),
        **{prop: row["texts"][key] for key, prop in TRAY_TEXTS.items()},
    }


def sticks(actors, parent, rows, rotator):
    mesh = u.load_asset("/Engine/BasicShapes/Cube")
    material = u.load_asset("/InterchangeAssets/gltf/M_Default")
    if material is None:
        raise RuntimeError("The Interchange glTF surface material is required for the fries")

    transform = parent.get_actor_transform()
    components = []
    for i, stick in enumerate(rows, 1):
        at = u.MathLibrary.transform_location(transform, u.Vector(*stick["centre"]))
        angle = u.MathLibrary.compose_rotators(rotator(stick["axes"]), parent.get_actor_rotation())
        actor = actors.spawn_actor_from_class(u.StaticMeshActor, at, angle)
        actor.set_actor_label(f"{parent.get_actor_label()} fry {i}")
        component = actor.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(mesh)
        component.set_material(0, material)
        component.set_visibility(False)
        actor.set_actor_scale3d(u.Vector(*(v / 100 for v in stick["size"])))
        attach(actor, parent)
        # The vessel and serving pick boxes own the E trace, including where hidden sticks lie.
        component.set_collision_profile_name("NoCollision")
        actor.set_actor_enable_collision(False)
        components.append(component)
    return components
