"""#2965: a caught fish leaves Höje å and comes back later (src/riverfishsync.js `catch`, room cloudflare/riverfish.js), installed
into BP_LundenRiverFish by river_fish.py.

The launcher (unreal/Launcher/SharedRiverFish.cs) speaks the room's `rf` messages and writes one row of the Shared table,
  rfg + 18 x (seconds until the fish is back, 0 when it is in the river)
from the room's gone list (the web players' catches, and ours when the room believed them).

- StepGone (first thing in Advance, every frame): ReadGone (every 0.5 s) takes the row: a fish the room has gone is gone
  until then. CheckCaught: the rod's LandCatch (river_fishing_play.py) hides the mesh of the fish it landed; a fish whose mesh
  is hidden while it is not gone is our own catch: gone for RIVER_FISH.sync.respawn[0] s (the web's solo catch) and asked of the room as
  `shared rf c <Id>`. While gone the mesh is hidden and put far away (so no float finds it and nobody sees it); then it is back
  where the loop has it. TellNear (the first fish, every second): `shared rf 1|0`, the player within RIVER_FISH.sync.enter m
  of the nearest fish to join, beyond `leave` m to leave (the web measures from the river; the 18 fish line the river).
Deviation: the web's fish comes back as a new fish (its next life, another path); the baked loop has only the first lives, so
the same fish comes back.
"""

import unreal as u

import player_parts as pp

ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
RC = pp.class_path(ROOM)
S = "KismetStringLibrary:"
A = "KismetArrayLibrary:"
COUNT = 18  # RIVER_FISH.count (SharedRiverFish.Count)
RESPAWN_S = 300.0  # src/config.js RIVER_FISH.sync.respawn[0]: a solo catch is back after this
ENTER_CM, LEAVE_CM = 7000.0, 9000.0  # RIVER_FISH.sync.enter / leave (m)
READ_EVERY, TELL_EVERY = 0.5, 1.0
AWAY = (1.0e7, 1.0e7, -1.0e5)  # where a gone fish waits (cm): far from every float and every eye
TAG = "lunden:river-fish"  # every fish mesh, for the nearest one


def variables():
    room = pp.BP.get_object_reference_type(u.load_class(None, RC))
    return {"Id": pp.INT, "GoneUntil": pp.REAL, "Room": room, "GoneRow": pp.array(pp.STRING), "GoneReadAt": pp.REAL,
            "TellAt": pp.REAL, "Near": pp.BOOL, "NearCm": pp.REAL, "OwnCatches": pp.INT, "IsGone": pp.BOOL}


FUNCTIONS = ("FindRoom", "ReadGone", "CheckCaught", "TellNear", "StepGone")


def now(g):
    return g.pure("KismetSystemLibrary:GetGameTimeInSeconds")


def find_room(bp):
    g, _ = pp.function(bp, "FindRoom")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room"))))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.set("Room", pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=RC), ROOM))


def read_gone(bp, me):
    """ReadGone (every READ_EVERY s): the `rfg` row; this fish's seconds until it is back."""
    g, _ = pp.function(bp, "ReadGone")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("GoneReadAt")))
    g.set("GoneReadAt", g.op("Add_DoubleDouble", A=now(g), B=READ_EVERY))
    g.run(me + "FindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.branch(g.get("Joined", RC, g.get("Room")))
    packet = g.get("Previous", RC, g.get("Room"))
    at = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\nrfg\t", bUseCase=True, bSearchFromEnd=False, StartPosition=0)
    g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
    first = g.op("Add_IntInt", A=at, B=1)
    end = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\n", bUseCase=True, bSearchFromEnd=False, StartPosition=first)
    total = g.pure(S + "Len", S=packet)
    length = g.op("Subtract_IntInt", A=g.op("SelectInt", A=total, B=end, bPickA=g.op("Less_IntInt", A=end, B=0)), B=first)
    line = g.pure(S + "GetSubstring", SourceString=packet, StartIndex=first, Length=length)
    g.set("GoneRow", g.pure(S + "ParseIntoArray", SourceString=line, Delimiter="\t", CullEmptyStrings=False))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("GoneRow")), B=COUNT + 1))
    left = g.pure(S + "Conv_StringToDouble", InString=g.item(g.get("GoneRow"), g.op("Add_IntInt", A=g.get("Id"), B=1)))
    g.branch(g.op("Greater_DoubleDouble", A=left, B=0.0))
    left = g.pure(S + "Conv_StringToDouble", InString=g.item(g.get("GoneRow"), g.op("Add_IntInt", A=g.get("Id"), B=1)))
    g.set("GoneUntil", g.op("FMax", A=g.get("GoneUntil"), B=g.op("Add_DoubleDouble", A=now(g), B=left)))


def check_caught(bp, me):
    """CheckCaught: the rod hid this fish's mesh (LandCatch) while it was in the river: our catch."""
    g, _ = pp.function(bp, "CheckCaught")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("GoneUntil")))
    g.branch(g.op("Not_PreBool", A=g.get("IsGone")))  # (last frame's: a fish just back is still hidden until StepGone shows it)
    g.branch(g.op("Not_PreBool", A=g.pure("SceneComponent:IsVisible", target=g.get("Body"))))
    g.run("SceneComponent:SetVisibility", g.get("Body"), bNewVisibility=True, bPropagateToChildren=False)  # (StepGone hides the actor)
    g.set("GoneUntil", g.op("Add_DoubleDouble", A=now(g), B=RESPAWN_S))
    g.set("OwnCatches", g.op("Add_IntInt", A=g.get("OwnCatches"), B=1))
    g.run(me + "FindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.run(RC + ":SendShared", g.get("Room"),
          Command=g.pure(S + "Concat_StrStr", A="shared\trf\tc\t", B=g.pure(S + "Conv_IntToString", InInt=g.get("Id"))))


def tell_near(bp, me):
    """TellNear (the first fish, every TELL_EVERY s): whether the player is near the river's fish."""
    g, _ = pp.function(bp, "TellNear")
    g.branch(g.op("EqualEqual_IntInt", A=g.get("Id"), B=0))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("TellAt")))
    g.set("TellAt", g.op("Add_DoubleDouble", A=now(g), B=TELL_EVERY))
    g.run(me + "FindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.branch(g.get("Joined", RC, g.get("Room")))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    g.set("NearCm", 1e12)
    actors = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=TAG)
    fish, _, done = g.loop(actors)
    d = g.op("Vector_Distance2D", V1=g.pure("Actor:K2_GetActorLocation", target=fish),
             V2=g.pure("Actor:K2_GetActorLocation", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)))
    g.set("NearCm", g.op("FMin", A=g.get("NearCm"), B=d))
    t = g.fork(done, g.y + 500)
    reach = t.op("SelectFloat", A=LEAVE_CM, B=ENTER_CM, bPickA=t.get("Near"))
    t.set("Near", t.op("Less_DoubleDouble", A=t.get("NearCm"), B=reach))
    t.run(RC + ":SendShared", t.get("Room"), Command=t.op("SelectString", A="shared\trf\t1", B="shared\trf\t0", bPickA=t.get("Near")))


def step_gone(bp, me):
    """StepGone -> Gone: the row, our own catch, the hint to the launcher; a gone fish hidden and far away."""
    g, _ = pp.function(bp, "StepGone", outputs=[("Gone", pp.BOOL)])
    g.run(me + "ReadGone")
    g.run(me + "CheckCaught")
    g.run(me + "TellNear")
    g.set("IsGone", g.op("Less_DoubleDouble", A=now(g), B=g.get("GoneUntil")))
    g.run("Actor:SetActorHiddenInGame", g.get("Fish"), bNewHidden=g.get("IsGone"))
    here = g.branch(g.get("IsGone"))
    g.run("Actor:K2_SetActorLocation", g.get("Fish"), NewLocation=g.op("MakeVector", X=AWAY[0], Y=AWAY[1], Z=AWAY[2]),
          bSweep=False, bTeleport=True)
    g.ret(Gone=True)
    g.fork(here, 600).ret(Gone=False)


def install(bp, me):
    find_room(bp)
    read_gone(bp, me)
    check_caught(bp, me)
    tell_near(bp, me)
    step_gone(bp, me)
