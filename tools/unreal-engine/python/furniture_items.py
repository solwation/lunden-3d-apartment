"""#3409: the loose, ordinary items in main.js toggleFurniture.

Use the menu's existing local root list and let the normal hand save the active
profile. Unlike a local goHome, moving a shared world item would broadcast a
new pose for everyone. In a live room only put back *our own hand*, and keep
applying remote poses while hidden. A pocket selection still works (pickSlot).
Food, dirty cookware, catches and subsystem-owned resets have their own rules.
"""
import unreal as u
import player_parts as pp
from furniture_media import MEDIA
from furniture_interrupt import G, K, S, cast_actor, require, side, actor_job

A = "KismetArrayLibrary:Array_"
H = pp.class_path(pp.HAND)
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedThings"
R = pp.class_path(ROOM)
TOOLS = ("furn_rifle", "furn_saber", "furn_harpoon")
DRAWINGS = "/Game/Lunden/Drawings/BPC_LundenDrawings"
D = pp.class_path(DRAWINGS)
BALL = "/Game/Lunden/Basketball/BP_LundenBasketball"


def component(g, path, check=False):
    pawn = g.pure(G + "GetPlayerCharacter", PlayerIndex=0)
    if check:
        require(g, g.pure(K + "IsValid", Object=pawn))
    else:
        g.branch(g.pure(K + "IsValid", Object=pawn))
    raw = g.pure("Actor:GetComponentByClass", pawn, ComponentClass=pp.class_path(path))
    if check:
        require(g, g.pure(K + "IsValid", Object=raw))
    else:
        g.branch(g.pure(K + "IsValid", Object=raw))
    return pp.cast_component(g, raw, path)


def contains(g, array, item):
    return g.pure(A + "Contains", TargetArray=array, ItemToFind=item)


def drawings(g):
    pc = g.pure(G + "GetPlayerController", PlayerIndex=0)
    raw = g.pure("Actor:GetComponentByClass", pc, ComponentClass=D)
    return pp.cast_component(g, raw, DRAWINGS)


def prepare(bp):
    g, _ = pp.function(bp, "PrepareFurnitureItems", outputs=[("Allowed", pp.BOOL)])
    hand = component(g, pp.HAND, check=True)
    require(g, g.get("HomeReady", H, hand))
    # Never dismount or interrupt a job on a denied toggle. Re-enabling
    # furniture leaves the inventory alone, so it cannot take a reserved hand.
    g.fork(g.branch(g.op("Not_PreBool", A=g.get("FurnitureOff"))), 950).ret(Allowed=True)
    for path, method in (("/Game/Lunden/Network/Shared/BP_LundenSharedNuts", "IsSharedNutBusy"),
                         ("/Game/Lunden/Kitchen/BP_LundenWaste", "IsSharedWasteBusy")):
        if pp.ASSETS.does_asset_exist(path):
            require(g, g.op("Not_PreBool", A=g.pure(H + ":" + method, hand, result="Busy")))
    viewer = drawings(g)
    require(g, g.op("Not_PreBool", A=g.get("Drawing", D, viewer)))
    require(g, g.pure(S + "IsEmpty", InString=g.get("Viewing", D, viewer)))
    sheet = g.fork(g.branch(g.op("Not_PreBool", A=g.get("SheetHeld", H, hand))), 1100)
    require(sheet, sheet.op("Less_IntInt", A=sheet.get("Held", H, hand), B=0))
    require(sheet, sheet.op("Not_PreBool", A=sheet.get("CueHeld", H, hand)))
    require(sheet, sheet.get("Holding", D, viewer))
    sheet.ret(Allowed=sheet.pure(K + "IsValid", Object=sheet.get("HeldFigure", D, viewer)))
    # A held cue requires the generated receiver and its controller.
    # Reject a stale flag rather than releasing another item in its place.
    cue = g.fork(g.branch(g.op("Not_PreBool", A=g.get("CueHeld", H, hand))), 1400)
    require(cue, cue.op("Less_IntInt", A=cue.get("Held", H, hand), B=0))
    for tag in (MEDIA, "billiards:controller"):
        found = cue.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag)
        require(cue, cue.op("EqualEqual_IntInt", A=cue.pure(A + "Length", TargetArray=found), B=1))
    cue.ret(Allowed=True)
    g.ret(Allowed=True)


def return_hand(bp):
    g, _ = pp.function(bp, "ReturnFurnitureHand")
    hand = component(g, pp.HAND)
    sheet = side(g)
    sheet.branch(sheet.get("SheetHeld", H, hand))
    viewer = drawings(sheet)
    sheet.run(D + ":HidePreview", viewer)
    # PutBack deletes a previously taped drawing for the entire room when
    # the desk is empty. A local switch can only rehang it where it was.
    taped = sheet.branch(sheet.pure(S + "IsEmpty", InString=sheet.get("HeldImage", D, viewer)))
    sheet.run(D + ":PutBack", viewer)
    old = sheet.fork(taped, sheet.y + 300)
    old.run(D + ":Rehang", viewer)
    old.set("LastSnapshot", "", D, viewer)
    held = g.get("Held", H, hand)
    g.branch(g.op("GreaterEqual_IntInt", A=held, B=0))
    item = g.item(g.get("ItemTags", H, hand), held)
    gift = g.pure(S + "StartsWith", SourceString=g.pure(S + "Conv_NameToString", InName=item), InPrefix="santa-gift-")
    g.branch(g.op("BooleanOR", A=contains(g, g.get("FurnitureRoots"), item), B=gift))
    g.branch(g.op("NotEqual_NameName", A=item, B="furn_fridge_chicken"))  # kitchen controller
    release(g, hand, held, item)


def release(g, hand, held, item):
    """Put away a held item with normal storage rules. Ends both branches."""
    ordinary = g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("ItemHomeSlots", H, hand), held), B=0))
    # SendHome tests occupancy before it moves a stored thing. Leave an
    # occupied slot alone, as in shared_commands: set it at the player's feet.
    sent = g.run(H + ":SendHome", hand, Item=item)
    g.branch(g.op("Not_PreBool", A=pp.out(sent, "Sent")))
    pawn = g.pure(G + "GetPlayerCharacter", PlayerIndex=0)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", g.get("CapsuleComponent", "/Script/Engine.Character", pawn))
    feet = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", pawn),
                B=g.op("MakeVector", X=0., Y=0., Z=half))
    g.run(H + ":Release", hand, Location=feet, Rotation=g.pure("Actor:K2_GetActorRotation", pawn), Returned=False)
    h = g.fork(ordinary, 550)
    h.run(H + ":Release", hand, Location=h.item(h.get("HomeLocation", H, hand), held),
          Rotation=h.item(h.get("HomeRotation", H, hand), held), Returned=True)


def placements(bp):
    g, _ = pp.function(bp, "ResetFurniturePlacement")
    hand = component(g, pp.HAND)
    room = component(g, ROOM)
    name, i, _ = g.loop(g.get("ItemTags", H, hand))
    g.branch(g.item(g.get("HomeKnown", H, hand), i))
    g.branch(contains(g, g.get("FurnitureRoots"), name))
    g.branch(g.op("Not_PreBool", A=contains(g, g.get("SlotItems", H, hand), i)))
    shared = g.op("BooleanAND", A=g.get("Live", R, room), B=contains(g, g.get("ItemIds", R, room), name))
    g.branch(g.op("Not_PreBool", A=shared))
    # The rifle has a single dedicated drawer slot. Follow the store's
    # current transform (including an open drawer) rather than the old pose.
    plain = g.branch(g.op("EqualEqual_NameName", A=name, B="furn_rifle"))
    g.run(H + ":SendHome", hand, Item=name)
    g = g.fork(plain, 600)
    # Do not detach something settled in a storage slot or reset meals.
    g.branch(g.op("Less_IntInt", A=g.item(g.get("ItemPlaces", H, hand), i), B=0))
    text = g.pure(S + "Conv_NameToString", InName=name)
    for prefix in ("furn_life_", "furn_fridge_", "santa-gift-"):
        g.branch(g.op("Not_PreBool", A=g.pure(S + "StartsWith", SourceString=text, InPrefix=prefix)))
    tag = g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="carry:", B=text))
    box, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
    thing = g.pure("Actor:GetAttachParentActor", box)
    g.branch(g.pure(K + "IsValid", Object=thing))
    location = g.item(g.get("HomeLocation", H, hand), i)
    rotation = g.item(g.get("HomeRotation", H, hand), i)
    same = g.op("BooleanAND",
                A=g.op("EqualEqual_VectorVector", A=g.pure("Actor:K2_GetActorLocation", thing), B=location, ErrorTolerance=.01),
                B=g.op("EqualEqual_RotatorRotator", A=g.pure("Actor:K2_GetActorRotation", thing), B=rotation, ErrorTolerance=.01))
    g.branch(g.op("Not_PreBool", A=same))
    g.run("Actor:K2_SetActorLocationAndRotation", thing, NewLocation=location, NewRotation=rotation, bSweep=False, bTeleport=True)
    g.run(H + ":RememberHome", hand, Placed=True, Index=i, Thing=thing, Returned=True)
    if pp.ASSETS.does_asset_exist(BALL):
        cls = pp.class_path(BALL)
        ball = g.pure(G + "GetActorOfClass", ActorClass=cls)
        g.branch(g.pure(K + "IsValid", Object=ball))
        g.run(cls + ":Laid", cast_actor(g, ball, cls), Thing=thing)


def fruit(bp):
    """fruit.js reset: restore eaten/bitten pieces without a new count.
    The room dispatcher already resolves the generated fruit controller.
    Live room contents and pocket ownership take precedence over F.
    """
    g, p = pp.function(bp, "ResetFurnitureFruit", [("Hidden", pp.BOOL)])
    hand = component(g, pp.HAND)
    room = component(g, ROOM)
    g.run(R + ":Resolve", room)
    g.branch(g.get("Ready", R, room))
    item, k, _ = g.loop(g.get("ItemIds", R, room))
    g.branch(g.pure(S + "StartsWith", SourceString=g.pure(S + "Conv_NameToString", InName=item), InPrefix="furn_fruit_"))
    thing = g.item(g.get("Things", R, room), k)
    box = g.item(g.get("Boxes", R, room), k)
    g.branch(g.pure(K + "IsValid", Object=thing))
    g.branch(g.pure(K + "IsValid", Object=box))
    replay = g.branch(p["Hidden"])
    g.branch(g.op("Not_PreBool", A=g.get("Live", R, room)))
    i = g.item(g.get("HandIndex", R, room), k)
    g.branch(g.op("Not_PreBool", A=contains(g, g.get("SlotItems", H, hand), i)))
    data = g.pure(R + ":Contents", room, result="Data", K=k, Home=True)
    g.branch(g.pure(S + "NotEqual_StrStr", A=data, B=""))
    g.run(R + ":LoadContents", room, K=k, Data="", Home=True)
    g.run(H + ":SetCarryHidden", hand, Thing=thing, GrabBox=box, Hidden=False)
    g.run("Actor:SetActorEnableCollision", box, bNewActorEnableCollision=True)
    # A room row can also change the last bite. Reapply the owner's
    # keepHidden immediately after restoration instead of waiting for KeepGone.
    r = g.fork(replay, 750)
    data = r.pure(R + ":Contents", room, result="Data", K=k, Home=True)
    r.branch(r.pure(S + "Contains", SearchIn=data, Substring="%22e%22:1", bUseCase=True, bSearchFromEnd=False))
    r.run(H + ":SetCarryHidden", hand, Thing=thing, GrabBox=box, Hidden=True)
    for actor in (thing, box):
        r.run("Actor:SetActorEnableCollision", actor, bNewActorEnableCollision=False)


def tools(bp):
    """Run each held item's usual onPut before capturing hidden meshes.
    Reset local dropped magazines as rifle.js does. The rifle's drawer
    normally sets its pick collision every tick, even when hidden.
    """
    g, p = pp.function(bp, "ResetFurnitureTools", [("Hidden", pp.BOOL)])
    room = component(g, ROOM)
    for name in ("Saber", "Harpoon", "Spray", "Rifle"):
        path = "/Game/Lunden/" + name + "/BP_Lunden" + name
        if not pp.ASSETS.does_asset_exist(path):
            continue
        cls = pp.class_path(path)
        h, actor = actor_job(g, cls)
        restore = h.branch(p["Hidden"])
        off = side(h)
        if name == "Spray":
            off.branch(off.op("GreaterEqual_IntInt", A=off.get("HeldCan", cls, actor), B=0))
        else:
            off.branch(off.get("Held", cls, actor))
        off.run(cls + ":PutOff", actor)
        if name in ("Harpoon", "Spray"):
            # Re-evaluate the lid after goHome, even when it did not move.
            for c in (h, h.fork(restore, h.y + 800)):
                c.branch(c.op("Not_PreBool", A=c.get("Live", R, room)))
                c.set("Shown", c.op("Not_PreBool", A=c.get("Shown", cls, actor)), cls, actor)
                c.run(cls + ":Idle", actor)
        if name != "Rifle":
            continue
        for key, value in (("Ammo", h.get("MagSize", cls, actor)), ("Firing", False), ("Reload", -1.),
                           ("ReloadIn", 0.), ("FlashT", 0.), ("KickFresh", False), ("MagHidden", False), ("MagOffset", 0.)):
            h.set(key, value, cls, actor)
        h.run(cls + ":Pose", actor)
        drop, i, done = h.loop(h.get("Drops", cls, actor))
        h.run(A + "Set", TargetArray=h.get("DropLive", cls, actor), Index=i, Item=False, bSizeToFit=False)
        h.run("Actor:SetActorHiddenInGame", drop, bNewHidden=True)
        end = h.fork(done, h.y + 600)
        end.branch(end.op("EqualEqual_ObjectObject", A=end.pure("Actor:GetAttachParentActor", end.get("Gun", cls, actor)),
                          B=end.get("Drawer", cls, actor)))
        end.branch(end.pure("Actor:IsActorTickEnabled", actor))
        tags = end.get("Tags", "/Script/Engine.Actor", actor)
        end.run(A + "AddUnique", TargetArray=tags, NewItem="lunden:drawer-paused")
        end.run("Actor:SetActorTickEnabled", actor, bEnabled=False)
        r = h.fork(restore, h.y + 1000)
        r.branch(r.pure("Actor:ActorHasTag", actor, Tag="lunden:drawer-paused"))
        r.run(A + "RemoveItem", TargetArray=tags, Item="lunden:drawer-paused")
        r.run("Actor:SetActorTickEnabled", actor, bEnabled=True)
        r.branch(r.op("Not_PreBool", A=r.get("Live", R, room)))
        r.run(cls + ":Idle", actor)


def bathroom(bp, me):
    """ToiletPaper.reset and HandWash.reset, including the kitchen towel.
    Do not use Finish (would award stats) or Restore (would change the roll).
    """
    g, p = pp.function(bp, "SetFurnitureBathroom", [("Hidden", pp.BOOL)])
    toilet = "/Game/Lunden/Toilet/BPC_LundenToilet"
    if pp.ASSETS.does_asset_exist(toilet):
        cls = pp.class_path(toilet)
        t = side(g)
        t.branch(p["Hidden"])
        holder = component(t, toilet)
        spare = side(t)
        spare.branch(spare.op("GreaterEqual_IntInt", A=spare.get("SpareHeld", cls, holder), B=0))
        rolls = spare.get("Spares", cls, holder)
        spare.branch(spare.pure(K + "IsValid", Object=rolls))
        spare.set("SpareHeld", -1, cls, holder)
        spare.run(pp.class_path("/Game/Lunden/Toilet/BP_LundenToiletSpares") + ":Show", rolls,
                  ForGone=spare.get("SpareGone", cls, holder), Held=-1)
        bowl, _, _ = t.loop(t.get("Toilets", cls, holder))
        t.branch(t.pure(K + "IsValid", Object=bowl))
        t.run(pp.class_path("/Game/Lunden/Toilet/BP_LundenToilet") + ":DropWad", bowl)

    path = "/Game/Lunden/HandWash/BPC_LundenHandWash"
    if not pp.ASSETS.does_asset_exist(path):
        return
    cls = pp.class_path(path)
    wash = component(g, path)
    restore = g.branch(p["Hidden"])
    g.set("Job", 0, cls, wash)
    for field in ("JobLeft", "Wet"):
        g.set(field, 0., cls, wash)
    g.run(cls + ":ApplyWet", wash, K=0.)
    sound = side(g)
    voice = sound.get("Voice", cls, wash)
    sound.branch(sound.pure(K + "IsValid", Object=voice))
    sound.run("AudioComponent:Stop", voice)
    # AimTowel uses cached world boxes even for invisible meshes. All of
    # TowelTags are loose (the towelhooks and the cloth on the oven handle).
    # Invalidate the cache so the next aim uses the door's current position.
    g.set("FurnitureTowels", g.get("TowelTags", cls, wash))
    for field in ("TowelTags", "TowelCentres", "TowelExtents", "TowelActors"):
        g.run(A + "Clear", TargetArray=g.get(field, cls, wash))
    tag, _, _ = g.loop(g.get("FurnitureTowels"))
    mesh, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
    g.run(me + "DisableFurnitureActor", Thing=mesh)
    h = g.fork(restore, g.y + 400)
    h.set("TowelTags", h.get("FurnitureTowels"), cls, wash)
    h.run(A + "Clear", TargetArray=h.get("FurnitureTowels"))


def mend(g, cls, actor):
    """Breaker.reset: retire the shard pools and finish pending local repairs
    before visibility is captured. Coffee's RefillBroken belongs to the kitchen.
    """
    g.run(cls + ":ShardStep", actor, Dt=60.)
    for kind in ("Glass", "Thing"):
        h = side(g)
        times = h.get(kind + "BackAt", cls, actor)
        when, i, _ = h.loop(times)
        h.branch(h.op("Greater_DoubleDouble", A=when, B=0.))
        h.run(A + "Set", TargetArray=times, Index=i, Item=.0001, bSizeToFit=False)
        g.run(cls + ":" + kind + "Step", actor)


def game_targets(bp):
    """main.js removes just the two E targets. Keep the hoop and board, pawn
    collision, score and other players' target updates. Clear spent darts too.
    """
    g, p = pp.function(bp, "SetFurnitureTargets", [("Hidden", pp.BOOL)])
    if pp.ASSETS.does_asset_exist("/Game/Lunden/Nerf/BP_LundenNerf"):
        cls = pp.class_path("/Game/Lunden/Nerf/BP_LundenNerf")
        darts, actor = actor_job(g, cls)
        darts.branch(p["Hidden"])
        mend(darts, cls, actor)
        _, i, _ = darts.loop(darts.get("DFlying", cls, actor))
        darts.run(A + "Set", TargetArray=darts.get("DFlying", cls, actor), Index=i, Item=False, bSizeToFit=False)
        darts.run(cls + ":Show", actor, Index=i, Visible=False)

    marker = "lunden:furniture-target"
    for tag in ("nerf:target", "basket:freethrow"):
        h = side(g)
        part, _, _ = h.loop(h.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
        raw = h.pure("Actor:GetComponentByClass", part, ComponentClass="/Script/Engine.StaticMeshComponent")
        h.branch(h.pure(K + "IsValid", Object=raw))
        mesh = h.cast(raw, ["CastToStaticMeshComponent"], u.StaticMeshComponent.static_class())
        tags = h.get("Tags", "/Script/Engine.Actor", part)
        show = h.branch(p["Hidden"])
        response = h.pure("PrimitiveComponent:GetCollisionResponseToChannel", mesh, Channel="ECC_Visibility")
        h.branch(h.op("EqualEqual_ByteByte", A=response, B=2))  # ECR_Block
        h.run(A + "AddUnique", TargetArray=tags, NewItem=marker)
        h.run("PrimitiveComponent:SetCollisionResponseToChannel", mesh, Channel="ECC_Visibility", NewResponse="ECR_Ignore")
        r = h.fork(show, h.y + 500)
        r.branch(r.pure("Actor:ActorHasTag", part, Tag=marker))
        r.run(A + "RemoveItem", TargetArray=tags, Item=marker)
        r.run("PrimitiveComponent:SetCollisionResponseToChannel", mesh, Channel="ECC_Visibility", NewResponse="ECR_Block")


def posters(bp):
    # posters.groups contains taped player drawings, including those on
    # moving doors. TickBridge may replace or delete them while hidden.
    # Record only our own changes on the live actors. Never keep a stale
    # reference or grow the generic visibility snapshot on repeated checks.
    marker = "lunden:poster-masked"
    for hidden, name in ((True, "HideFurniturePosters"), (False, "ShowFurniturePosters")):
        g, _ = pp.function(bp, name)
        viewer = drawings(g)
        images = g.get("Drawings", D, viewer)
        keys = pp.out(g.node_of("BlueprintMapLibrary:Map_Keys", TargetMap=images), "Keys")
        key, _, _ = g.loop(keys)
        figure = pp.out(g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=images, Key=key), "Value")
        g.branch(g.pure(K + "IsValid", Object=figure))
        tags = g.get("Tags", "/Script/Engine.Actor", figure)
        if hidden:
            g.branch(g.op("Not_PreBool", A=g.get("bHidden", "/Script/Engine.Actor", figure)))
            g.run(A + "AddUnique", TargetArray=tags, NewItem=marker)
        else:
            g.branch(contains(g, tags, marker))
            g.run(A + "RemoveItem", TargetArray=tags, Item=marker)
        g.run("Actor:SetActorHiddenInGame", figure, bNewHidden=hidden)


def drawing_input(g, me, hidden):
    # AimedDesk and AimedDrawing are geometric checks on E/pad X. Pause
    # their input tick while keeping the independent TickBridge room timer.
    d = side(g)
    viewer = drawings(d)
    tags = d.get("ComponentTags", "/Script/Engine.ActorComponent", viewer)
    marker = "lunden:drawing-input-paused"
    show = d.branch(hidden)
    paper = side(d)
    sheet = paper.get("DeskSheet", D, viewer)
    paper.branch(paper.pure(K + "IsValid", Object=sheet))
    paper.run(me + "HideFurnitureTree", Root=sheet)
    d.branch(d.pure("ActorComponent:IsComponentTickEnabled", viewer))
    d.run(A + "AddUnique", TargetArray=tags, NewItem=marker)
    d.run("ActorComponent:SetComponentTickEnabled", viewer, bEnabled=False)
    r = d.fork(show, d.y + 600)
    r.branch(contains(r, tags, marker))
    r.run(A + "RemoveItem", TargetArray=tags, Item=marker)
    r.run("ActorComponent:SetComponentTickEnabled", viewer, bEnabled=True)


def extras(bp, me):
    # These are generated by the interaction builders after the zone
    # export. Their first tags identify the subsystem, not the item.
    g, p = pp.function(bp, "HideFurnitureExtras", [("Register", pp.BOOL)])
    hand = component(g, pp.HAND)
    item, _, _ = g.loop(g.get("ItemTags", H, hand))
    name = g.pure(S + "Conv_NameToString", InName=item)
    extra = g.pure(S + "StartsWith", SourceString=name, InPrefix="furn_spray_")
    extra = g.op("BooleanOR", A=extra, B=g.pure(S + "StartsWith", SourceString=name, InPrefix="santa-gift-"))
    for tag in TOOLS:
        extra = g.op("BooleanOR", A=extra, B=g.op("EqualEqual_NameName", A=item, B=tag))
    g.branch(extra)
    hide = g.branch(p["Register"])
    g.run(A + "AddUnique", TargetArray=g.get("FurnitureRoots"), NewItem=item)
    g = g.fork(hide, 500)
    tag = g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="carry:", B=name))
    box, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
    thing = g.pure("Actor:GetAttachParentActor", box)
    g.branch(g.pure(K + "IsValid", Object=thing))
    g.run(A + "AddUnique", TargetArray=g.get("FurnitureExtras", H, hand), NewItem=thing)
    g.run(me + "HideFurnitureTree", Root=thing)


def build(bp):
    prepare(bp)
    return_hand(bp)
    placements(bp)
    me = bp.generated_class().get_path_name() + ":"
    fruit(bp)
    tools(bp)
    extras(bp, me)
    game_targets(bp)
    bathroom(bp, me)
    posters(bp)
    g, p = pp.function(bp, "SetFurnitureItems", [("Hidden", pp.BOOL)])
    hand = component(g, pp.HAND)
    drawing_input(g, me, p["Hidden"])
    g.run(me + "SetFurnitureTargets", Hidden=p["Hidden"])
    g.run(me + "SetFurnitureBathroom", Hidden=p["Hidden"])
    restore = g.branch(p["Hidden"])
    g.run(me + "HideFurnitureExtras", Register=True)
    g.run(H + ":ReturnRiverItems", hand)
    g.run(me + "ResetFurniturePlacement")
    g.run(me + "ReturnFurnitureHand")
    g.run(me + "HideFurniturePosters")
    g.run(me + "ResetFurnitureFruit", Hidden=True)
    g.run(me + "ResetFurnitureTools", Hidden=True)
    g.run(me + "HideFurnitureExtras", Register=False)
    g.set("FurnitureMask", g.get("FurnitureRoots"), H, hand)

    # After generic restoration replay only visibility changes, never poses.
    h = g.fork(restore, 750)
    h.run(me + "ShowFurniturePosters")
    h.run(A + "Clear", TargetArray=h.get("FurnitureMask", H, hand))
    h.run(A + "Clear", TargetArray=h.get("FurnitureExtras", H, hand))
    box, _, done = h.loop(h.get("FurnitureUpdates", H, hand))
    h.branch(h.pure(K + "IsValid", Object=box))
    thing = h.pure("Actor:GetAttachParentActor", box)
    h.branch(h.pure(K + "IsValid", Object=thing))
    hidden = contains(h, h.get("FurnitureInvisible", H, hand), box)
    h.run(H + ":SetCarryHidden", hand, Thing=thing, GrabBox=box, Hidden=hidden)
    equipped = h.op("BooleanAND", A=h.op("GreaterEqual_IntInt", A=h.get("Held", H, hand), B=0),
                    B=h.op("EqualEqual_ObjectObject", A=thing, B=h.get("HeldActor", H, hand)))
    h.run("Actor:SetActorEnableCollision", box, bNewActorEnableCollision=h.op("Not_PreBool", A=h.op("BooleanOR", A=hidden, B=equipped)))
    finish = h.fork(done, 1400)
    for field in ("FurnitureUpdates", "FurnitureInvisible"):
        finish.run(A + "Clear", TargetArray=finish.get(field, H, hand))
    finish.run(me + "ResetFurnitureFruit", Hidden=False)
    finish.run(me + "ResetFurnitureTools", Hidden=False)
