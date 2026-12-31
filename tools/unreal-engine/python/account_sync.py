"""#3483: the shared account (src/account.js, #3477) on BPC_LundenStats (build_stats.py), over the launcher's
-LundenAccountBridge=<dir> (unreal/Launcher/AccountBridge.cs, which asks the server and decides what is new). Without the
bridge nothing happens.

  StartAccount()             BeginPlay: a new visit (AccountVisit) and its first state, so the answer is there when the start
                             menu closes. The launcher knows a map that starts again for the same player from a new visit.
  TellAccount()              state-<guid>.csv: visit, player id, name, the saved look (not the session's portrait) and
                             whether its face was chosen, the look shown, the own score and the last place on the ground.
  HearAccount()              account-<visit>.csv: what the account's other browsers and games add up to goes into AccountScore
                             and AccountCounters, which are never saved or sent. The look and the place are taken once, in
                             the visit's first ACCOUNT_WAIT s of play, while the player has not moved or changed the look.
  KeepAccountPlace()         the feet and the view while on the ground, once BPC_LundenSave has put the player in place.
  TickAccount()              the three above, a state every ACCOUNT_TICK s.
  AccountValue(Key, Own)     src/medalcatalog.js accountValue: own + others, or the higher of a best value (AccountBest).
  WithAccount(Stats)         src/stats.js accountStats: adds the others' counters to a loaded save, for reading only.
"""
import unreal as u

import bestiary_store as store
import player_parts as pp

METHODS = ("AccountValue", "WithAccount", "KeepAccountPlace", "TellAccount", "HearAccount", "TickAccount", "StartAccount")
SAVER = "/Game/Lunden/Save/BPC_LundenSave"  # Restored, TakePlace (build_save.py)
ACCOUNT_TICK = 5.0  # s: src/config.js ACCOUNT.tick
ACCOUNT_WAIT = 4.0  # s of play: src/config.js ACCOUNT.timeout
ACCOUNT_POLL = .25  # s between looks for the answer while waiting for it; ACCOUNT_TICK afterwards
STILL = 50.0  # cm: farther from where the visit began, the player has started playing (*guess*)
A, S, M, SYS = "KismetArrayLibrary:", "KismetStringLibrary:", "KismetMathLibrary:", "KismetSystemLibrary:"


def variables(bp):
    COUNTS = pp.BP.get_map_type(pp.STRING, pp.INT)
    pp.variables(bp, {"AccountDir": pp.STRING, "AccountVisit": pp.STRING, "AccountText": pp.STRING, "AccountLook": pp.STRING,
                      "AccountScore": pp.INT, "AccountCounters": COUNTS, "AccountBest": pp.array(pp.STRING),
                      "AccountNext": pp.REAL, "AccountPoll": pp.REAL, "AccountUntil": pp.REAL, "AccountTaken": pp.BOOL,
                      "AccountNamed": pp.BOOL, "AccountHasPlace": pp.BOOL, "AccountFrom": pp.VEC, "AccountFeet": pp.VEC,
                      "AccountView": pp.BP.get_struct_type(u.Rotator.static_struct())})


def values(bp, bs, save_class):
    """Before component_functions' ApplyBump and Describe, which call these."""
    sg, me = save_class.get_path_name(), bs.ME
    g, p = pp.function(bp, "AccountValue", [("Key", pp.STRING), ("Own", pp.INT)], [("Value", pp.INT)], pure=True)
    others = bs.found(g, g.get("AccountCounters"), p["Key"])
    best = g.pure(A + "Array_Contains", TargetArray=g.get("AccountBest"), ItemToFind=p["Key"])
    g.ret(Value=g.op("SelectInt", A=g.op("Max", A=p["Own"], B=others), B=g.op("Add_IntInt", A=p["Own"], B=others), bPickA=best))

    g, p = pp.function(bp, "WithAccount", [("Stats", pp.BP.get_object_reference_type(save_class))])
    bs.local(g, "Value", pp.INT, "0")
    keys = g.node_of(bs.MAP + "Map_Keys", TargetMap=g.get("AccountCounters"))
    key, _, _ = g.loop(pp.out(keys, "Keys"))
    counters = g.get("Counters", sg, p["Stats"])
    bs.lset(g, "Value", g.pure(me + "AccountValue", result="Value", Key=key, Own=bs.found(g, counters, key)))
    g.run(bs.MAP + "Map_Add", TargetMap=counters, Key=key, Value=bs.lget(g, "Value"))


def functions(bp, bs):
    """After score_total.functions (OwnScore)."""
    from build_network import empty, join, replace
    from build_network_peers import split, string_eq
    me, GAME, lib = bs.ME, bs.GAME, store.SAVE_LIBRARY
    saver = pp.class_path(SAVER)
    tables = "KismetStringTableLibrary:"

    def controller(g):
        return g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())

    def saved(g, pc):
        return pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=saver), SAVER)

    def number(g, text):
        return g.pure(S + "Conv_StringToDouble", InString=text)

    def later(g, seconds, clock="GetRealTimeSeconds"):
        return g.op("Add_DoubleDouble", A=g.pure(GAME + clock), B=seconds)

    g, _ = pp.function(bp, "KeepAccountPlace")
    pc = controller(g)
    g.branch(g.get("Restored", saver, saved(g, pc)))
    who = g.cast(g.pure("Controller:K2_GetPawn", pc), ["CastToCharacter"], u.Character.static_class())
    movement = g.get("CharacterMovement", "/Script/Engine.Character", target=who)
    g.branch(g.op("BooleanAND", A=g.get("HadFeet"), B=g.pure("NavMovementComponent:IsMovingOnGround", target=movement)))
    g.set("AccountFeet", g.get("Feet"))
    g.set("AccountView", g.pure("Controller:GetControlRotation", pc))
    g.branch(g.op("Not_PreBool", A=g.get("AccountHasPlace")))
    g.set("AccountFrom", g.get("Feet"))
    g.set("AccountHasPlace", True)

    # The launcher checks every field again; a tab, a line break or a quote never comes from the name.
    g, _ = pp.function(bp, "TellAccount")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("AccountDir"))))
    profile, valid = store.active_profile(g)
    g.branch(valid)
    for key in ("Name", "PlaceText"):  # (a local named Place gets no set node here)
        bs.local(g, key, pp.STRING, "")
    look = g.node_of(lib + "AccountLook")
    shown = pp.out(g.node_of(lib + "GetLookCode"), "LookCode")
    bs.lset(g, "Name", replace(g, pp.out(g.node_of(lib + "GetPlayerName"), "PlayerName"),
                               [('"', ""), ("\t", " "), ("\n", " "), ("\r", " ")]))
    score = bs.num(g, g.pure(me + "OwnScore", result="Score"))
    feet = g.node_of(M + "BreakVector", InVec=g.get("AccountFeet"))
    view = g.node_of(M + "BreakRotator", InRot=g.get("AccountView"))
    place = join(g, [g.pure(S + "Conv_DoubleToString", InDouble=v) for v in
                     (pp.out(feet, "X"), pp.out(feet, "Y"), pp.out(feet, "Z"), pp.out(view, "Yaw"), pp.out(view, "Pitch"))], ";")
    bs.lset(g, "PlaceText", g.op("SelectString", A=place, B="", bPickA=g.get("AccountHasPlace")))
    chosen = g.op("SelectString", A="1", B="0", bPickA=pp.out(look, "Chosen"))
    packet = join(g, ["account", g.get("AccountVisit"), profile, bs.lget(g, "Name"), pp.out(look, "Code"), chosen, shown, score,
                      bs.lget(g, "PlaceText")], "\t")
    packet = replace(g, packet, [("\\", "\\\\"), ("\t", "\\t"), ("'", "\\'")])  # as build_network.py WritePacket
    table = g.get("BoardsTable")
    g.branch(g.pure(tables + "ImportTableFromCSVString", TableId=table, CSVString=join(g, ['Key,SourceString\n"Packet","', packet, '"\n'])))
    ident = g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid"))
    g.run(tables + "ExportTableToCSVFile", TableId=table, Filename=join(g, [g.get("AccountDir"), "/state-", ident, ".csv"]))
    # src/account.js login: the first name typed may also bring a look and a place
    g.branch(g.op("BooleanAND", A=g.op("Not_PreBool", A=empty(g, bs.lget(g, "Name"))), B=g.op("Not_PreBool", A=g.get("AccountNamed"))))
    g.set("AccountNamed", True)
    g.set("AccountLook", pp.out(look, "Code"))
    g.set("AccountUntil", later(g, ACCOUNT_WAIT, "GetTimeSeconds"))  # play time: the start menu pauses it

    g, _ = pp.function(bp, "HearAccount")
    waiting = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("AccountTaken")),
                   B=g.op("LessEqual_DoubleDouble", A=g.pure(GAME + "GetTimeSeconds"), B=g.get("AccountUntil")))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.pure(GAME + "GetRealTimeSeconds"), B=g.get("AccountPoll")))
    g.set("AccountPoll", later(g, g.op("SelectFloat", A=ACCOUNT_POLL, B=ACCOUNT_TICK, bPickA=waiting)))
    bs.local(g, "Answer", pp.STRING, "")
    bs.lset(g, "Answer", join(g, [g.get("AccountDir"), "/account-", g.get("AccountVisit"), ".csv"]))
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=bs.lget(g, "Answer")))
    table = g.get("BoardsTable")
    g.branch(g.pure(tables + "ImportTableFromCSVFile", TableId=table, Filename=bs.lget(g, "Answer")))
    bs.lset(g, "Answer", g.pure(tables + "GetTableEntrySourceString", TableId=table, Key="Packet"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=bs.lget(g, "Answer"), B=g.get("AccountText")))
    f = split(g, bs.lget(g, "Answer"), "\t")
    profile, valid = store.active_profile(g)
    whole = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=7), B=string_eq(g, g.item(f, 0), "account"))
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=valid, B=whole), B=string_eq(g, g.item(f, 1), profile)))
    g.set("AccountText", bs.lget(g, "Answer"))
    # src/stats.js setAccountBase: the others' points are not a "+n" of ours
    g.set("AccountScore", g.pure(S + "Conv_StringToInt", InString=g.item(f, 2)))
    g.set("ShownScore", -1)
    g.run(bs.MAP + "Map_Clear", TargetMap=g.get("AccountCounters"))
    entry, _, done = g.loop(split(g, g.item(f, 3), ";"))
    rest = g.fork(done, 700)
    pair = split(g, entry, "=")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=pair), B=2))
    g.run(bs.MAP + "Map_Add", TargetMap=g.get("AccountCounters"), Key=g.item(pair, 0), Value=g.pure(S + "Conv_StringToInt", InString=g.item(pair, 1)))
    g = rest
    f = split(g, g.get("AccountText"), "\t")
    offered = g.op("Not_PreBool", A=g.op("BooleanAND", A=empty(g, g.item(f, 4)), B=empty(g, g.item(f, 6))))
    still = g.op("LessEqual_DoubleDouble", A=g.op("VSize", A=g.op("Subtract_VectorVector", A=g.get("AccountFeet"), B=g.get("AccountFrom"))), B=STILL)
    waiting = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("AccountTaken")),
                   B=g.op("LessEqual_DoubleDouble", A=g.pure(GAME + "GetTimeSeconds"), B=g.get("AccountUntil")))
    g.branch(g.op("BooleanAND", A=offered, B=g.op("BooleanAND", A=still, B=waiting)))
    g.set("AccountTaken", True)
    look = g.node_of(lib + "AccountLook")  # changed in the start menu's mirror: the player's own choice stays
    same = string_eq(g, pp.out(look, "Code"), g.get("AccountLook"))
    own = g.branch(g.op("BooleanAND", A=same, B=g.op("Not_PreBool", A=empty(g, g.item(f, 4)))))
    g.run(lib + "TakeAccountLook", Code=g.item(f, 4), Chosen=string_eq(g, g.item(f, 5), "1"))
    for chain in (g, g.fork(own, 1200)):
        xyz = split(chain, chain.item(split(chain, chain.get("AccountText"), "\t"), 6), ";")
        chain.branch(chain.op("EqualEqual_IntInt", A=chain.pure(A + "Array_Length", TargetArray=xyz), B=5))
        at = chain.op("MakeVector", X=number(chain, chain.item(xyz, 0)), Y=number(chain, chain.item(xyz, 1)), Z=number(chain, chain.item(xyz, 2)))
        facing = chain.op("MakeRotator", Yaw=number(chain, chain.item(xyz, 3)), Pitch=number(chain, chain.item(xyz, 4)), Roll=0.0)
        chain.run(saver + ":TakePlace", saved(chain, controller(chain)), Feet=at, View=facing)
        chain.set("HadFeet", False)  # a move of its own, not a walk (Locate)

    g, _ = pp.function(bp, "TickAccount")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("AccountDir"))))
    g.run(me + "KeepAccountPlace")
    g.branch(g.get("AccountHasPlace"))
    g.run(me + "HearAccount")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.pure(GAME + "GetRealTimeSeconds"), B=g.get("AccountNext")))
    g.set("AccountNext", later(g, ACCOUNT_TICK))
    g.run(me + "TellAccount")

    g, _ = pp.function(bp, "StartAccount")
    g.branch(g.pure("Controller:IsLocalController", controller(g)))
    parsed = g.node_of(SYS + "ParseParamValue", InString=g.pure(SYS + "GetCommandLine"), InParam="-LundenAccountBridge=")
    g.branch(pp.out(parsed, "ReturnValue"))
    g.set("AccountDir", replace(g, pp.out(parsed, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")]))
    g.set("AccountVisit", g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid")))
    g.set("AccountNext", later(g, ACCOUNT_TICK))
    g.run(me + "TellAccount")
