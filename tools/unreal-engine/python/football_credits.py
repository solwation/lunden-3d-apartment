"""#2876: per-profile football goal credits on BPC_LundenStats (build_stats.py), porting src/footballcredit.js.

Reads the launcher's `football-credits\t<epoch>\t<self>[\t<scorer>\t<count>…]` row from BPC_LundenSharedRoom.Previous
(unreal/Launcher/SharedFootball.cs). Per profile, SG_LundenStats stores:
  FootballEpoch   the current match epoch (resets own IDs and counted goals when a new epoch arrives)
  FootballOwnIds  up to 32 own connection IDs seen in this epoch (retains former IDs across reconnects)
  FootballCounts  per own connection ID, the highest cumulative goal count already credited to `footballGoals`

Each positive delta raises `footballGoals` via ApplyBump/CreditDaily and persists the updated record to the profile's
LundenStats-<player id> slot. Other players' IDs, unchanged/lower counts, and repeated/reconnected rows never double-count.
"""
import unreal as u

import player_parts as pp

METHODS = ("CreditFootballRow", "SyncFootballCredits")
MAX_OWN = 32
MAX_GOALS = 1_000_000


def block(g, y):
    """A Sequence: `g` runs into the conditional branch; returns the graph that continues after it."""
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    return g.fork(pp.out(seq, "then_1"), y)


def variables(bp):
    pp.variables(bp, {"LastFootballCredits": pp.STRING})


def functions(bp, bs, save_class):
    sg = save_class.get_path_name()
    ref = pp.BP.get_object_reference_type(save_class)
    me, S, A, MAP, GAME, SYS = bs.ME, bs.S, bs.A, bs.MAP, bs.GAME, bs.SYS
    local, lset, lget, found = bs.local, bs.lset, bs.lget, bs.found
    rc = pp.class_path(bs.SHARED)

    # CreditFootballRow(Row) -> (Added, Handled): apply one `football-credits` row to the active profile's save slot.
    g, p = pp.function(bp, "CreditFootballRow", [("Row", pp.STRING)], [("Added", pp.INT), ("Handled", pp.BOOL)])
    fields = g.pure(S + "ParseIntoArray", SourceString=p["Row"], Delimiter="\t", CullEmptyStrings=False)
    n = g.pure(A + "Array_Length", TargetArray=fields)
    enough = g.op("GreaterEqual_IntInt", A=n, B=3)
    even = g.op("EqualEqual_IntInt", A=g.op("Percent_IntInt", A=g.op("Subtract_IntInt", A=n, B=3), B=2), B=0)
    tag_ok = g.pure(S + "EqualEqual_StrStr", A=g.item(fields, 0), B="football-credits")
    g.fork(g.branch(g.op("BooleanAND", A=tag_ok, B=g.op("BooleanAND", A=enough, B=even))), 500).ret(Added=0, Handled=False)

    local(g, "Epoch", pp.STRING, "")
    local(g, "SelfId", pp.STRING, "")
    lset(g, "Epoch", g.item(fields, 1))
    lset(g, "SelfId", g.item(fields, 2))
    ids_ok = g.op("BooleanAND",
                  A=g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=lget(g, "Epoch"))),
                  B=g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=lget(g, "SelfId"))))
    g.fork(g.branch(ids_ok), 650).ret(Added=0, Handled=False)

    slot = g.node_of(me + "Slot")
    g.fork(g.branch(pp.out(slot, "Valid")), 800).ret(Added=0, Handled=False)

    local(g, "Stats", ref)
    local(g, "TotalAdded", pp.INT, "0")
    local(g, "Dirty", pp.BOOL, "false")
    local(g, "OldId", pp.STRING, "")
    lset(g, "Stats", pp.out(g.node_of(me + "LoadStats"), "Stats"))

    # 1. New match epoch -> reset own IDs and per-connection counts (src/footballcredit.js).
    after_epoch = block(g, g.y + 350)
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("FootballEpoch", sg, lget(g, "Stats")), B=lget(g, "Epoch")))
    g.set("FootballEpoch", lget(g, "Epoch"), sg, lget(g, "Stats"))
    g.run(A + "Array_Clear", TargetArray=g.get("FootballOwnIds", sg, lget(g, "Stats")))
    g.run(MAP + "Map_Clear", TargetMap=g.get("FootballCounts", sg, lget(g, "Stats")))
    lset(g, "Dirty", True)
    g = after_epoch

    # 2. Remember this connection ID in the current epoch, keeping at most MAX_OWN (32) IDs.
    after_own = block(g, g.y + 400)
    own_ids = g.get("FootballOwnIds", sg, lget(g, "Stats"))
    g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=own_ids, ItemToFind=lget(g, "SelfId"))))
    g.run(A + "Array_Add", TargetArray=own_ids, NewItem=lget(g, "SelfId"))
    lset(g, "Dirty", True)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=own_ids), B=MAX_OWN))
    lset(g, "OldId", g.item(own_ids, 0))
    g.run(A + "Array_Remove", TargetArray=own_ids, IndexToRemove=0)
    g.run(MAP + "Map_Remove", TargetMap=g.get("FootballCounts", sg, lget(g, "Stats")), Key=lget(g, "OldId"))
    g = after_own

    # 3. Credit only positive deltas for own connection IDs in [0, MAX_GOALS].
    after_pairs = block(g, g.y + 450)
    pairs = g.op("Divide_IntInt", A=g.op("Subtract_IntInt", A=n, B=3), B=2)
    g.branch(g.op("Greater_IntInt", A=pairs, B=0))
    idx, _ = g.count(0, g.op("Subtract_IntInt", A=pairs, B=1))
    at = g.op("Add_IntInt", A=3, B=g.op("Multiply_IntInt", A=idx, B=2))
    scorer = g.item(fields, at)
    count_str = g.item(fields, g.op("Add_IntInt", A=at, B=1))
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("FootballOwnIds", sg, lget(g, "Stats")), ItemToFind=scorer))
    count = g.pure(S + "Conv_StringToInt", InString=count_str)
    valid_count = g.op("BooleanAND",
                       A=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=count, B=0),
                              B=g.op("LessEqual_IntInt", A=count, B=MAX_GOALS)),
                       B=g.pure(S + "EqualEqual_StrStr", A=g.pure(S + "Conv_IntToString", InInt=count), B=count_str))
    g.branch(valid_count)
    counts = g.get("FootballCounts", sg, lget(g, "Stats"))
    old = found(g, counts, scorer)
    g.branch(g.op("Greater_IntInt", A=count, B=old))
    delta = g.op("Subtract_IntInt", A=count, B=old)
    lset(g, "TotalAdded", g.op("Add_IntInt", A=lget(g, "TotalAdded"), B=delta))
    g.run(MAP + "Map_Add", TargetMap=counts, Key=scorer, Value=count)
    lset(g, "Dirty", True)
    g = after_pairs

    # 4. Bump footballGoals by the total delta, then persist whenever the record or counter changed.
    after_bump = block(g, g.y + 300)
    g.branch(g.op("Greater_IntInt", A=lget(g, "TotalAdded"), B=0))
    g.run(me + "ApplyBump", Key="footballGoals", Amount=lget(g, "TotalAdded"), Stats=lget(g, "Stats"))
    g.run(me + "CreditDaily", Key="footballGoals", Amount=lget(g, "TotalAdded"), Stats=lget(g, "Stats"))
    g = after_bump

    after_save = block(g, g.y + 250)
    g.branch(lget(g, "Dirty"))
    g.run(GAME + "SaveGameToSlot", SaveGameObject=lget(g, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)
    g = after_save
    g.ret(Added=lget(g, "TotalAdded"), Handled=True)

    # SyncFootballCredits(): every tick on the local controller, read `football-credits` from BPC_LundenSharedRoom.
    g, _ = pp.function(bp, "SyncFootballCredits")
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    g.branch(g.pure("Controller:IsLocalController", pc))
    # Never write the outgoing world's room state into the next player's slot during a profile switch (#2876).
    now = pp.out(g.node_of(bs.store.SAVE_LIBRARY + "GetPlayerId"), "PlayerId")
    g.branch(g.pure(S + "EqualEqual_StrStr", A=now, B=g.get("StartedAs")))
    pawn = g.pure("Controller:K2_GetPawn", pc)
    g.branch(g.pure(SYS + "IsValid", Object=pawn))
    room = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=rc)
    g.branch(g.pure(SYS + "IsValid", Object=room))
    shared = pp.cast_component(g, room, bs.SHARED)
    offline = g.fork(g.branch(g.get("Joined", rc, shared)), 500)
    offline.set("LastFootballCredits", "")
    rows = g.pure(S + "ParseIntoArray", SourceString=g.get("Previous", rc, shared), Delimiter="\n", CullEmptyStrings=True)
    line, _, _ = g.loop(rows)
    g.branch(g.pure(S + "StartsWith", SourceString=line, InPrefix="football-credits\t", SearchCase="CaseSensitive"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=line, B=g.get("LastFootballCredits")))
    res = g.node_of(me + "CreditFootballRow", Row=line)
    g.branch(pp.out(res, "Handled"))
    g.set("LastFootballCredits", line)
