"""#2899: the hall's jacket and shoes (src/hallcare.js HallCare) in BPC_LundenHand.

The two things are ordinary stored carry items (export-stored-life.js exportHallCare): their home slots are the hall floor
(`hallFloorjacket`, `hallFloorshoes`) and the hat shelf's hook, the hall wardrobe's rod and the shoe rack are stores that
take one type each, so E puts them away through hand_stores.py (AimSlot, PutInSlot) and the profile's save keeps where they
are. HallWatch() (a 0.2 s timer, *assumption*) adds the rest of HallCare:
  - armed: the things lie in the hall only once the task tidyHall is known (BPC_LundenTasks.IsShown, read again when its
    Revision changes; the web's `tasksShown` restock), else they are hidden and their grab boxes take no trace;
  - the jacket hangs upright in a hook slot and lies flat elsewhere (src/hallmodels.js show: the body's flat rotation and
    lift as exported, removed while hung);
  - a thing newly in a tidy slot (HALL_CARE.tidy) while the task is known completes tidyHall.<its type> (the web's
    `hallTidied`); the first pass after a start only records where the things are;
  - both put away tells BPC_LundenTasks.SetHallTidy, which keeps the task out of a later day's selection
    (TasksManager.available).
"""
import unreal as u

import player_parts as pp
import hand_inventory as inventory
import hand_stores

TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks"
TASK = "tidyHall"
EVERY = 0.2  # s between looks (*assumption*, as BPC_LundenTasks.Watch)
ACTOR = inventory.ACTOR
TRANSFORM = pp.BP.get_struct_type(u.Transform.static_struct())
VARIABLES = {"HallItems": pp.array(pp.INT), "HallJacket": pp.INT, "HallTidySlots": pp.array(pp.INT),
             "HallHangSlots": pp.array(pp.INT), "HallSeen": pp.array(pp.INT), "HallThings": pp.array(ACTOR),
             "HallBoxes": pp.array(ACTOR), "HallBodyTag": pp.NAME, "HallBody": ACTOR, "HallBodyRel": TRANSFORM,
             "HallReady": pp.BOOL, "HallRev": pp.INT, "HallArmed": pp.BOOL, "HallShown": pp.INT, "HallHung": pp.BOOL,
             "HallTidy": pp.INT, "HallPrimed": pp.BOOL, "HallCount": pp.INT, "HallHangNow": pp.BOOL}
FUNCTIONS = ("HallCache", "HallWatch", "CleanUp")


def present(m):
    return bool(m["interaction"].get("hallCare"))


def defaults(d, carry, row):
    _, index = hand_stores.slots_of(carry)
    ids = [i["id"] for i in carry["items"]]
    items = [ids.index(row["jacket"]), ids.index(row["shoes"])]
    tidy = [index[(store, 0)] for store in row["tidy"]]
    for name, v in {"HallItems": items, "HallJacket": items[0], "HallTidySlots": tidy,
                    "HallHangSlots": [index[(store, 0)] for store in row["hang"]], "HallSeen": [-1] * len(tidy),
                    "HallBodyTag": u.Name(row["body"]), "HallReady": False, "HallRev": -1, "HallArmed": False,
                    "HallShown": -1, "HallHung": False, "HallTidy": -1, "HallPrimed": False}.items():
        d.set_editor_property(name, v)


def both(g, a, b):
    return g.op("BooleanAND", A=a, B=b)


def build(bp, me):
    pp.variables(bp, VARIABLES)
    tc = pp.class_path(TASKS)

    # HallCache(): the two things and their grab boxes (the carry tag's box, its parent the thing), the jacket's body and its
    # exported (flat) pose relative to the jacket
    g, _ = pp.function(bp, "HallCache")
    item, _, done = g.loop(g.get("HallItems"))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors",
                   Tag=inventory.item_tag(g, g.item(g.get("ItemTags"), item)))
    box = g.item(boxes, 0)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("HallBoxes"), NewItem=box)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("HallThings"), NewItem=g.pure("Actor:GetAttachParentActor", target=box))
    g = g.fork(done, 400)
    body = g.item(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get("HallBodyTag")), 0)
    g.set("HallBody", body)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("HallBody")))
    g.set("HallBodyRel", g.pure("SceneComponent:GetRelativeTransform", target=g.pure("Actor:K2_GetRootComponent", target=g.get("HallBody"))))
    g.set("HallReady", True)

    # Tidy only things still on their floor slots. Inventory items and already hung things stay where they are.
    g, args = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(both(g, args["Everything"], both(g, g.get("HallReady"), g.get("HallArmed"))))
    item, i, _ = g.loop(g.get("HallItems"))
    slot, j, _ = g.loop(g.get("HallTidySlots"))
    g.branch(g.op("EqualEqual_IntInt", A=g.item(g.get("ItemPlaces"), item), B=g.item(g.get("ItemHomeSlots"), item)))
    g.branch(g.pure(me + ":Fits", result="Ok", Index=item, Slot=slot))
    thing = g.item(g.get("HallThings"), i)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
    pose = g.node_of(me + ":SlotPose", Slot=slot)
    g.run(me + ":Unsettle", Index=item)
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=pp.out(pose, "Location"),
          NewRotation=pp.out(pose, "Rotation"), bSweep=False, bTeleport=True)
    g.run(me + ":Settle", Index=item, Thing=thing, Slot=slot)
    g.run(me + ":RememberSlot", Index=item, Slot=slot)
    # HallCare.tidyAll is quiet: HallWatch refreshes the pose and availability without awarding the task.
    hand_stores.put(g, "HallSeen", j, item)

    g, _ = pp.function(bp, "HallWatch")
    g.branch(both(g, g.get("HomeReady"), g.get("StoresReady")))
    cache = g.branch(g.get("HallReady"))
    g.fork(cache, 300).run(me + ":HallCache")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=tc)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    tasks = pp.cast_component(g, found, TASKS)

    def step(chain):
        seq = chain.named("Utilities|FlowControl|Sequence")
        chain.step(seq, exec_out="then_1")
        return chain.fork(pp.out(seq, "then_0"), chain.y + 400)

    # armed: tidyHall known (read again only when the record changed)
    a = step(g)
    a.branch(a.op("NotEqual_IntInt", A=a.get("Revision", tc, tasks), B=a.get("HallRev")))
    a.set("HallRev", a.get("Revision", tc, tasks))
    a.set("HallArmed", a.pure(tc + ":IsShown", target=tasks, result="Shown", Id=TASK))

    # shown or hidden, on a change (a thing in the inventory is the inventory's)
    v = step(g)
    armed = v.op("SelectInt", A=1, B=0, bPickA=v.get("HallArmed"))
    v.branch(v.op("NotEqual_IntInt", A=armed, B=v.get("HallShown")))
    v.set("HallShown", v.op("SelectInt", A=1, B=0, bPickA=v.get("HallArmed")))
    thing, j, _ = v.loop(v.get("HallThings"))
    item = v.item(v.get("HallItems"), j)
    v.branch(v.op("Not_PreBool", A=v.pure("KismetArrayLibrary:Array_Contains", TargetArray=v.get("SlotItems"), ItemToFind=item)))
    v.branch(v.op("NotEqual_IntInt", A=item, B=v.get("Held")))
    box = v.item(v.get("HallBoxes"), j)
    v.run(me + ":SetCarryHidden", Thing=thing, GrabBox=box, Hidden=v.op("Not_PreBool", A=v.get("HallArmed")))
    v.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=v.get("HallArmed"))

    # the jacket's pose: upright in a hook slot, else flat as exported
    p = step(g)
    p.branch(p.pure("KismetSystemLibrary:IsValid", Object=p.get("HallBody")))
    p.set("HallHangNow", False)
    k, _, hung = p.loop(p.get("HallHangSlots"))
    p.branch(p.op("EqualEqual_IntInt", A=p.item(p.get("StoreOccupant"), k), B=p.get("HallJacket")))
    p.set("HallHangNow", True)
    p = p.fork(hung, p.y + 200)
    p.branch(p.op("NotEqual_BoolBool", A=p.get("HallHangNow"), B=p.get("HallHung")))
    p.set("HallHung", p.get("HallHangNow"))
    rel = p.get("HallBodyRel")
    upright = p.op("MakeTransform", Scale=pp.out(p.node_of("KismetMathLibrary:BreakTransform", InTransform=rel), "Scale"))
    pose = p.op("SelectTransform", A=upright, B=p.get("HallBodyRel"), bPickA=p.get("HallHung"))
    p.run("SceneComponent:K2_SetRelativeTransform", target=p.pure("Actor:K2_GetRootComponent", target=p.get("HallBody")),
          NewTransform=pose, bSweep=False, bTeleport=True)

    # the goals: a thing newly in a tidy slot (hallTidied); then whether both are away (the next day's selection)
    g.set("HallCount", 0)
    k, j, done = g.loop(g.get("HallTidySlots"))
    occupant = g.item(g.get("StoreOccupant"), k)
    c = step(g)
    c.branch(both(c, both(c, c.get("HallPrimed"), c.get("HallArmed")),
                  both(c, c.op("GreaterEqual_IntInt", A=c.item(c.get("StoreOccupant"), k), B=0),
                       c.op("NotEqual_IntInt", A=c.item(c.get("StoreOccupant"), k), B=c.item(c.get("HallSeen"), j)))))
    c.run(tc + ":CompleteGoal", target=tasks, Task=TASK,
          Goal=c.pure("KismetStringLibrary:Conv_NameToString",
                      InName=c.item(c.get("ItemTypes"), c.item(c.get("StoreOccupant"), k))))
    g.set("HallCount", g.op("Add_IntInt", A=g.get("HallCount"),
                            B=g.op("SelectInt", A=1, B=0, bPickA=g.op("GreaterEqual_IntInt", A=occupant, B=0))))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("HallSeen"), Index=j, Item=g.item(g.get("StoreOccupant"), k), bSizeToFit=False)
    g = g.fork(done, g.y + 600)
    g.set("HallPrimed", True)
    tidy = g.op("GreaterEqual_IntInt", A=g.get("HallCount"), B=2)
    g.branch(g.op("NotEqual_IntInt", A=g.op("SelectInt", A=1, B=0, bPickA=tidy), B=g.get("HallTidy")))
    g.set("HallTidy", g.op("SelectInt", A=1, B=0, bPickA=g.op("GreaterEqual_IntInt", A=g.get("HallCount"), B=2)))
    g.run(tc + ":SetHallTidy", target=tasks, Tidy=g.op("GreaterEqual_IntInt", A=g.get("HallCount"), B=2))


def begin(ev):
    """In BeginPlay: the watch's timer."""
    ev.run("KismetSystemLibrary:K2_SetTimer", FunctionName="HallWatch", Time=EVERY, bLooping=True)
