"""#3409: generated half of the menu's SetFurnitureMedia, placed with the New Year controller.

Build after the radio, Sonos, Nest, Lime, TV, suit, jetpack and balloon. Only this generated actor
references the generated classes. Regular door broadcasts must do nothing.
"""
import unreal as u
import player_parts as pp
from build_pilot_doors import blueprint
from furniture_interrupt import G, HOB, K, LISTENER, actor_job, cast_actor, side
from furniture_media import MEDIA

ROOT = "/Game/Lunden/Generated/"
PATH = ROOT + "NewYear/BP_LundenFurnitureMedia"
FISHING = pp.class_path(ROOT + "RiverFishing/BP_LundenRiverFishing")
OVEN = pp.class_path("/Game/Lunden/Kitchen/BP_LundenOven")
H = pp.class_path(pp.HAND)
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedThings"
R = pp.class_path(ROOM)
A = "KismetArrayLibrary:Array_"
JET = pp.class_path(ROOT + "Jetpack/BP_LundenJetpack")
SUIT = pp.class_path(ROOT + "SpiderSuit/BP_LundenSpiderSuit")
BALLOON = pp.class_path(ROOT + "Balloon/BP_LundenBalloon")
DRAWER = pp.class_path("/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor")
DRINKS = pp.class_path("/Game/Lunden/Kitchen/BP_LundenDrinks")
POOL = pp.class_path(ROOT + "Billiards/BP_LundenBilliards")
TV = pp.class_path(ROOT + "LoungeTV/BP_LundenLoungeTV")
PC = pp.class_path(ROOT + "ClubhouseBlocks/BP_LundenLime")
NEST = pp.class_path(ROOT + "Nest/BP_LundenNest")
SONOS = pp.class_path(ROOT + "Sonos/BP_LundenSonos")
CAR = pp.class_path(ROOT + "Car/Radio/BP_LundenCarRadio")
YEAR = pp.class_path(ROOT + "NewYear/BP_LundenNewYear")


def each(g, cls):
    body = side(g)
    actor, _, _ = body.loop(body.pure(G + "GetAllActorsOfClass", ActorClass=cls, result="OutActors"))
    return body, cast_actor(body, actor, cls)


def screens(g, hidden):
    # The next room revision may arrive while hidden. Suspend the local TV
    # readers, never broadcast a power change to the other players.
    t, tv = each(g, TV)
    t.run("Actor:SetActorTickEnabled", tv, bEnabled=t.op("Not_PreBool", A=hidden))
    t.branch(hidden)
    t.run(TV + ":KeepHome", tv)
    off = side(t)
    off.branch(off.get("Powered", TV, tv))
    off.run(TV + ":Toggle", tv)
    t.run(TV + ":KeepHome", tv)
    t.set("Pending", False, TV, tv)
    t.set("PendingChoice", "", TV, tv)
    t.run(TV + ":LetGo", tv)

    c, pc = each(g, PC)
    c.branch(c.pure("Actor:ActorHasTag", pc, Tag="home-computers:3024"))
    c.branch(hidden)
    c.set("WantControl", False, PC, pc)
    c.run(PC + ":EndSession", pc)
    feed = side(c)
    feed.branch(feed.get("FeedOn", PC, pc))
    feed.run(PC + ":FeedPower", pc)
    c.branch(c.get("Shared", PC, pc))
    c.branch(c.op("EqualEqual_IntInt", A=c.get("RoomOwner", PC, pc), B=1))
    c.branch(c.op("Not_PreBool", A=c.get("ReleaseSent", PC, pc)))
    c.set("ReleaseSent", True, PC, pc)
    c.run(PC + ":SendRoom", pc, Kind="release", Args="")


def empty_pan(g):
    # Only called from the generated media listener. The menu must build
    # even before BP_LundenRiverFishing exists.
    # A catch stays where it lies. It has a separate owner from sausages
    # (PanBusy) and eggs. A fish finger is discarded, so it needn't block.
    h, hob = actor_job(g, HOB)
    h.branch(h.op("Not_PreBool", A=h.get("Dirty", HOB, hob)))
    h.branch(h.op("NotEqual_IntInt", A=h.get("EggState", HOB, hob), B=1))
    oven = h.pure(G + "GetActorOfClass", ActorClass=OVEN)
    h.branch(h.pure(K + "IsValid", Object=oven))
    cooker = cast_actor(h, oven, OVEN)
    h.branch(h.op("Not_PreBool", A=h.get("SausageInPan", OVEN, cooker)))
    fish = h.pure(G + "GetActorOfClass", ActorClass=FISHING)
    h.branch(h.pure(K + "IsValid", Object=fish))
    occupied = h.pure(A + "Contains", TargetArray=h.get("KeptPan", FISHING, cast_actor(h, fish, FISHING)), ItemToFind=True)
    h.branch(h.op("Not_PreBool", A=occupied))
    pawn = h.pure(G + "GetPlayerCharacter", PlayerIndex=0)
    h.branch(h.pure(K + "IsValid", Object=pawn))
    room = pp.cast_component(h, h.pure("Actor:GetComponentByClass", pawn, ComponentClass=R), ROOM)
    shared = h.op("BooleanAND", A=h.get("Live", R, room), B=h.get("FishInPan", OVEN, cooker))
    h.branch(h.op("Not_PreBool", A=shared))
    hand = pp.cast_component(h, h.pure("Actor:GetComponentByClass", pawn, ComponentClass=H), pp.HAND)
    index = h.pure(A + "Find", TargetArray=h.get("ItemTags", H, hand), ItemToFind="kitchen-pan")
    h.branch(h.op("GreaterEqual_IntInt", A=index, B=0))
    h.branch(h.op("Not_PreBool", A=h.pure(A + "Contains", TargetArray=h.get("SlotItems", H, hand), ItemToFind=index)))
    h.run(H + ":SendHome", hand, Item="kitchen-pan")


def cues(g):
    # Return only this hand through the normal owner. ToggleCue issues the
    # room's home request for precisely the held cue and never for a peer.
    b, table = each(g, POOL)
    held = side(b)
    held.branch(held.get("HasCue", POOL, table))
    held.run(POOL + ":CancelCharge", table)
    held.run(POOL + ":ToggleCue", table)
    held.run(POOL + ":HudHand", table)
    held.run(POOL + ":HudPrompt", table)
    # Locally the cues laid on the floor go back too. Never discard an
    # authoritative d<i> revision, even outside a shared pool game.
    b.branch(b.op("Not_PreBool", A=b.get("Shared", POOL, table)))
    b.branch(b.pure("KismetStringLibrary:IsEmpty", InString=b.get("CueWelcome", POOL, table)))
    b.branch(b.pure("KismetArrayLibrary:Array_Contains", TargetArray=b.get("CueLying", POOL, table), ItemToFind=True))
    b.run(POOL + ":ResetCues", table)


def equipment(g, hidden):
    # Jetpack.goHome: the outdoor hook remains available, independently of F.
    j, pack = each(g, JET)
    j.branch(hidden)
    j.run(JET + ":LoadJetpack", pack)
    j.run(JET + ":GoHome", pack)
    j.run(JET + ":SaveJetpack", pack)

    # SpiderSuit.goHome. LayDown detached the root; rebuild the placement
    # from build_spider_suit.place in drawer space so even a rearranged
    # chest and a moving drawer take the model and its E target along.
    s, suit = each(g, SUIT)
    root = s.get("FoldRoot", SUIT, suit)
    pick = s.get("Pick", SUIT, suit)
    s.branch(s.pure(K + "IsValid", Object=root))
    s.branch(s.pure(K + "IsValid", Object=pick))
    show = s.branch(hidden)
    s.run(SUIT + ":LoadSuit", suit)
    s.run(SUIT + ":Unwear", suit)
    s.set("Down", False, SUIT, suit)
    s.set("Pending", -1., SUIT, suit)
    s.run(SUIT + ":KeepSuit", suit)
    s.run(SUIT + ":FeedHand", suit)
    s.run(SUIT + ":SendSuit", suit)
    # SuitFrame normally enables Pick every frame when the drawer opens.
    s.run("Actor:SetActorTickEnabled", suit, bEnabled=False)
    s.run("Actor:SetActorEnableCollision", pick, bNewActorEnableCollision=False)
    drawer = cast_actor(s, s.get("Drawer", SUIT, suit), DRAWER)
    closed = s.op("MakeTransform", Location=s.get("ClosedLocation", DRAWER, drawer),
                  Rotation=s.get("ClosedRotation", DRAWER, drawer), Scale="1,1,1")
    opened = s.op("InverseTransformLocation", T=closed, Location=s.get("OpenLocation", DRAWER, drawer))
    literal = lambda value: s.pure(K + "MakeLiteralDouble", Value=value)  # (#3208: a bare number on B is dropped)
    inward = s.op("Normal", A=s.op("Multiply_VectorFloat", A=opened, B=literal(-1.0)), Tolerance=1e-8)
    offset = s.op("Add_VectorVector", A=s.op("Multiply_VectorFloat", A=inward, B=literal(22.8)), B="0,0,3")
    turn = s.op("ComposeRotators", A=s.op("MakeRotator", Roll=0, Pitch=0, Yaw=90), B=s.op("MakeRotFromX", X=inward))
    s.run("Actor:K2_AttachToActor", root, ParentActor=drawer, SocketName="None", LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    s.run("Actor:K2_SetActorRelativeLocation", root, NewRelativeLocation=offset, bSweep=False, bTeleport=True)
    s.run("Actor:K2_SetActorRelativeRotation", root, NewRelativeRotation=turn, bSweep=False, bTeleport=True)
    r = s.fork(show, s.y + 600)
    r.run("Actor:SetActorTickEnabled", suit, bEnabled=True)
    r.run(SUIT + ":SuitFrame", suit, Delta=0.)
    for h, off in ((s, True), (r, False)):
        part, _, _ = h.loop(h.get("Model", SUIT, suit))
        h.run("Actor:SetActorHiddenInGame", part, bNewHidden=off)


def balloon_beers(g):
    # The basket moves. Keep both quantity and Toasted, never call Restock.
    b, balloon = each(g, BALLOON)
    b.run(BALLOON + ":FindDrinks", balloon)
    hand = b.get("Hand", BALLOON, balloon)
    drinks = b.get("Drinks", BALLOON, balloon)
    for obj in (hand, drinks):
        b.branch(b.pure(K + "IsValid", Object=obj))
    beer, i, _ = b.loop(b.get("Beers", BALLOON, balloon))
    b.branch(b.pure(K + "IsValid", Object=beer))
    beer_id = b.item(b.get("BeerIds", BALLOON, balloon), i)
    slot = b.pure(A + "Find", TargetArray=b.get("ItemTags", H, hand), ItemToFind=beer_id)
    b.branch(b.op("GreaterEqual_IntInt", A=slot, B=0))
    index = b.pure(A + "Find", TargetArray=b.get("Beers", DRINKS, drinks), ItemToFind=beer)
    b.branch(b.op("GreaterEqual_IntInt", A=index, B=0))
    b.branch(b.op("Not_PreBool", A=b.item(b.get("BeerAway", DRINKS, drinks), index)))
    held = side(b)
    held.branch(held.op("EqualEqual_IntInt", A=slot, B=held.get("Held", H, hand)))
    held.run(H + ":Release", hand, Location=held.item(held.get("HomeLocation", H, hand), slot),
             Rotation=held.item(held.get("HomeRotation", H, hand), slot), Returned=True)
    b.branch(b.op("Not_PreBool", A=b.pure(A + "Contains", TargetArray=b.get("SlotItems", H, hand), ItemToFind=slot)))
    b.branch(b.op("NotEqual_ObjectObject", A=b.pure("Actor:GetAttachParentActor", beer), B=b.get("Body", BALLOON, balloon)))
    b.run(BALLOON + ":BeerHome", balloon, I=i)
    b.run(H + ":RememberHome", hand, Placed=True, Index=slot, Thing=beer, Returned=True)


def sound(g):
    n, nest = each(g, NEST)
    n.run(NEST + ":Hush", nest)
    n.branch(n.get("IsHub", NEST, nest))
    n.run(NEST + ":ReleaseMode", nest)
    n.set("MusicAsk", 0, NEST, nest)
    n.set("MusicOurs", False, NEST, nest)

    s, sonos = each(g, SONOS)
    # A saved off preference can run before the first speaker tick.
    restore = side(s)
    restore.branch(restore.op("Not_PreBool", A=restore.get("Restored", SONOS, sonos)))
    restore.run(SONOS + ":RestoreSonos", sonos)
    s.run(SONOS + ":ClosePanel", sonos)
    s.run(SONOS + ":GuardRest", sonos, Quiet=False)
    s.run(SONOS + ":Refresh", sonos, Aimed=-1)
    s.branch(s.get("Playing", SONOS, sonos))
    s.run(SONOS + ":Pause", sonos)
    s.run(SONOS + ":SetLed", sonos)

    r, radio = each(g, CAR)
    # A saved furniture preference can also run before radio Tick. Read
    # the station now so Recall cannot start music on the following tick.
    recall = side(r)
    recall.branch(recall.op("Not_PreBool", A=recall.get("Recalled", CAR, radio)))
    recall.run(CAR + ":Recall", radio)
    r.run(CAR + ":Stop", radio)


def build():
    bp, fresh = blueprint(PATH, u.load_class(None, LISTENER))
    event = "OnInteractableChanged"
    if not fresh and event in {str(n) for n in pp.BP.list_graph_names(bp)}:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, event)
        graph.remove_nodes([n for n in graph.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
    else:
        graph = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, event))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=pp.out(entry, "Id"), B=MEDIA))
    hidden = pp.out(entry, "IsOpen")
    equipment(g, hidden)
    screens(g, hidden)
    y, year = each(g, YEAR)
    y.set("FurnitureOff", hidden, YEAR, year)
    y.branch(hidden)
    y.run(YEAR + ":ClearFurniture", year)
    g.branch(hidden)
    balloon_beers(g)
    empty_pan(g)
    cues(g)
    sound(g)
    pp.compiled(bp)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()
