"""#3409: the shared precondition for both directions of main.js toggleFurniture.

Use the actual ride and rest exit paths. Only once the player is free may we
cancel jobs. Keep completed work, dirty garments and unconsumed ingredients.
"""
import unreal as u
import player_parts as pp

G = "GameplayStatics:"
K = "KismetSystemLibrary:"
S = "KismetStringLibrary:"
LISTENER = pp.class_path("/Game/Lunden/Interaction/BP_LundenInteractionListener")
REST = "/Game/Lunden/Player/BPC_LundenRest"
HOB = pp.class_path("/Game/Lunden/Kitchen/BP_LundenHob")
DRINKS = pp.class_path("/Game/Lunden/Kitchen/BP_LundenDrinks")
LAUNDRY = pp.class_path("/Game/Lunden/Laundry/BP_LundenLaundry")
DISHWASHER = pp.class_path("/Game/Lunden/Dishwasher/BP_LundenDishwasher")


def side(g):
    """Run an optional branch to completion, then continue on the main chain."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)


def require(g, condition):
    g.fork(g.branch(condition), g.y + 300).ret(Allowed=False)


def cast_actor(g, actor, cls):
    return g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, cls))


def actor_job(g, cls):
    job = side(g)
    found = job.pure(G + "GetActorOfClass", ActorClass=cls)
    job.branch(job.pure(K + "IsValid", Object=found))
    return job, cast_actor(job, found, cls)


def dismount(g, movement):
    # #2704 RideState: only the ridden controller ticks. Also require MOVE_None
    # because a scooter can briefly tick while being tuned on foot (#3040).
    # Call the same listener as E, using the controller's own <kind>:<id>
    # tag. The generated classes must never become dependencies of the menu.
    for kind in ("bicycle:", "scooter:"):
        body = side(g)
        mode = body.get("MovementMode", "/Script/Engine.CharacterMovementComponent", movement)
        body.branch(body.op("EqualEqual_ByteByte", A=mode, B=0))
        owner = kind + "controller"
        actor, _, _ = body.loop(body.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=owner))
        body.branch(body.pure("Actor:IsActorTickEnabled", actor))
        listener = cast_actor(body, actor, LISTENER)
        tag, _, _ = body.loop(body.get("Tags", "/Script/Engine.Actor", actor))
        text = body.pure(S + "Conv_NameToString", InName=tag)
        body.branch(body.pure(S + "StartsWith", SourceString=text, InPrefix=kind))
        body.branch(body.pure(S + "NotEqual_StrStr", A=text, B=owner))
        body.run(LISTENER + ":OnInteractableChanged", listener,
                 Id=body.pure(S + "RightChop", SourceString=text, Count=len(kind)), IsOpen=False, Source=actor)


def interrupt_components(g, pawn):
    for path, end in ((pp.BED_CARE, None), ("/Game/Lunden/Dishes/BPC_LundenDishes", "Unscrub"),
                      ("/Game/Lunden/Watering/BPC_LundenWatering", "EndPour"),
                      ("/Game/Lunden/Football/BPC_LundenFootball", "StopSip")):
        job = side(g)
        cls = pp.class_path(path)
        found = job.pure("Actor:GetComponentByClass", pawn, ComponentClass=cls)
        job.branch(job.pure(K + "IsValid", Object=found))
        if end != "StopSip":
            job.branch(job.pure(K + "K2_IsTimerActive", Object=found, FunctionName="Finish"))
            job.run(K + "K2_ClearTimer", Object=found, FunctionName="Finish")
        if end:
            component = pp.cast_component(job, found, path)
            if end == "StopSip":
                job.branch(job.op("Greater_DoubleDouble", A=job.get("SipEnds", cls, component), B=0))
            job.run(cls + ":" + end, component)

    # #3029 TickPicnic only submits a bite to the room when BiteIndex >= 0.
    # This controller too is generated with the level, identified by its tag.
    job = side(g)
    actor, _, _ = job.loop(job.pure(G + "GetAllActorsWithTag", result="OutActors", Tag="picnic:controller"))
    job.run(K + "SetIntPropertyByName", Object=actor, PropertyName="BiteIndex", Value=-1)


def interrupt_kitchen(g):
    job, hob = actor_job(g, HOB)
    action = job.get("Action", HOB, hob)
    job.branch(job.op("Greater_IntInt", A=action, B=0))
    for code, field in ((1, "RawEgg"), (2, "Egg")):
        pose = side(job)
        pose.branch(pose.op("EqualEqual_IntInt", A=action, B=code))
        thing = pose.get(field, HOB, hob)
        pose.branch(pose.pure(K + "IsValid", Object=thing))
        pose.branch(pose.op("EqualEqual_ObjectObject", A=pose.pure("Actor:GetAttachParentActor", thing),
                            B=pose.pure(G + "GetPlayerCameraManager", PlayerIndex=0)))
        pose.run("Actor:K2_SetActorRelativeLocation", thing, NewRelativeLocation=pose.get("ActionBase", HOB, hob),
                 bSweep=False, bTeleport=True)
    job.set("Action", 0, HOB, hob)

    # TickFill and TickPour animate GlassMl before commit. Roll that preview
    # back as on loss of the held item, without touching the source volume.
    job, drinks = actor_job(g, DRINKS)
    for name in ("Fill", "Pour"):
        branch = side(job)
        index = branch.get(name + "Index", DRINKS, drinks)
        branch.branch(branch.op("GreaterEqual_IntInt", A=index, B=0))
        start = branch.get(name + "From", DRINKS, drinks)
        branch.run("KismetArrayLibrary:Array_Set", TargetArray=branch.get("GlassMl", DRINKS, drinks), Index=index,
                   Item=start, bSizeToFit=False)
        if name == "Fill":
            branch.run("KismetArrayLibrary:Array_Set", TargetArray=branch.get("GlassWater", DRINKS, drinks),
                       Index=index, Item=branch.op("Greater_DoubleDouble", A=start, B=0.5), bSizeToFit=False)
            branch.run(DRINKS + ":ShowKind", drinks, Index=index)
        else:
            branch.set("TiltUntil", 0.0, DRINKS, drinks)
        branch.run(DRINKS + ":StopVoice", drinks)
        branch.set(name + "Index", -1, DRINKS, drinks)

    job.branch(job.op("GreaterEqual_IntInt", A=job.get("SipIndex", DRINKS, drinks), B=0))
    job.set("SipIndex", -1, DRINKS, drinks)
    hand = job.get("Hand", DRINKS, drinks)
    job.branch(job.pure(K + "IsValid", Object=hand))
    held = job.get("Held", pp.class_path(pp.HAND), hand)
    job.branch(job.op("GreaterEqual_IntInt", A=held, B=0))
    glass = job.get("SipThing", DRINKS, drinks)
    job.branch(job.pure(K + "IsValid", Object=glass))
    job.branch(job.op("EqualEqual_ObjectObject", A=job.get("HeldActor", pp.class_path(pp.HAND), hand), B=glass))
    for field in ("Location", "Rotation"):
        base = job.item(job.get("Held" + field, pp.class_path(pp.HAND), hand), held)
        job.run("Actor:K2_SetActorRelative" + field, glass, bSweep=False, bTeleport=True, **{"NewRelative" + field: base})


def interrupt_machines(g):
    # Laundry.CleanUp also cleans every garment. Cancel only running and
    # paused programmes, retaining the clothes and the completed displays.
    job, laundry = actor_job(g, LAUNDRY)
    job.branch(job.get("Ready", LAUNDRY, laundry))
    _, m, _ = job.loop(job.get("MachineKeys", LAUNDRY, laundry))
    job.branch(job.pure(LAUNDRY + ":Busy", laundry, result="Yes", M=m))
    for field, value in (("Phase", 0), ("Ids", 0), ("Left", 0.0)):
        job.run("KismetArrayLibrary:Array_Set", TargetArray=job.get(field, LAUNDRY, laundry),
                Index=m, Item=value, bSizeToFit=False)
    job.run(LAUNDRY + ":Display", laundry, M=m)
    job.run(LAUNDRY + ":Commit", laundry)
    job, dishwasher = actor_job(g, DISHWASHER)
    job.run(DISHWASHER + ":CleanUp", dishwasher, Everything=False)


def build(bp):
    g, _ = pp.function(bp, "PrepareFurnitureOff", outputs=[("Allowed", pp.BOOL)])
    pawn = g.pure(G + "GetPlayerCharacter", PlayerIndex=0)
    require(g, g.pure(K + "IsValid", Object=pawn))
    movement = g.get("CharacterMovement", "/Script/Engine.Character", pawn)
    dismount(g, movement)
    # StandUp itself tests the exit. A blocked seat or unsuccessful dismount
    # keeps movement disabled. Check before changing any outstanding jobs.
    rest = g.pure("Actor:GetComponentByClass", pawn, ComponentClass=pp.class_path(REST))
    require(g, g.pure(K + "IsValid", Object=rest))
    typed = pp.cast_component(g, rest, REST)
    g.run(pp.class_path(REST) + ":StandUp", typed)
    require(g, g.op("Less_IntInt", A=g.get("Spot", pp.class_path(REST), typed), B=0))
    require(g, g.pure("Actor:GetActorEnableCollision", pawn))
    require(g, g.pure("NavMovementComponent:IsMovingOnGround", movement))
    interrupt_components(g, pawn)
    interrupt_kitchen(g)
    interrupt_machines(g)
    g.ret(Allowed=True)
