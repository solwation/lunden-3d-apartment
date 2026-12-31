"""#2644 (part of #2343): the player's own statistics and medal levels, as the web's src/stats.js and src/medals.js.

    run-python.ps1 tools/unreal-engine/python/build_stats.py [<measurements.json>] [--force | --check]

Builds under /Game/Lunden/Stats/:
  SG_LundenStats          SaveGame in the per-player slot LundenStats-<player id> (the web's lunden.stats, kept by
                          Återställ hemmet as RESET_KEEP keeps it): Counters (counter -> value), MedalLevels (medal id ->
                          level) and MedalDates (medal id -> the day its current level was reached, "6 dec. 2026").
  BPC_LundenStats         controller component (player-extensions.json row Stats). Bump(Key, Amount) raises a counter
                          in the active player's slot and records each medal level the new value reaches; Describe()
                          gives the menu's rows, medal lines and "N av 40 medaljer". At BeginPlay of the local
                          controller it spawns the listener.
                          #2876: every tick Track(Delta) counts the web's footsteps() (`steps`, `metres`), the flat's level
                          change (`stairs`) and the time in the flat (`seconds`) from the pawn's feet, and a rest that
                          begins (BPC_LundenRest.Spot) in `sat` or `lay`; Flush() writes the walked and timed counters every
                          FLUSH_SECONDS, as the web saves every 2 s. A long tick (a hitch) may move as far as the pawn's
                          own speed carries it in Delta (HITCH_SLACK) and still counts; a teleport does not.
                          count_function(bp) gives another feature's Blueprint CountStat(Key, Amount), its life.bump
                          (#2876: washed, dishwasher, rubbishOut, sandwiches, cucumberSlices, duckFeeds, squirrelFeeds; the hob's
                          `appliances`, the coffee maker's `brews`, the coffee turbo's `turbo`).
                          penalize_function(bp) gives it PenalizeScore(Key), main.js penalize (#3129).
  BP_LundenStatsListener  child of BP_LundenInteractionListener: on a real change to open (#2312's event) it bumps
                          the counter CounterOf[Id] maps the interactable to. A door state applied from the shared room
                          (BPC_LundenSharedRoom.ApplyingDoors) is someone else's use and is not counted, as the web's
                          door sync never calls useDoor.
  WBP_LundenStats         the menu's "Statistik" window (ui-extensions.json row Stats).
  ST_LundenStatsBoards    #2877: with the launcher's -LundenBoardsBridge=<dir>, SyncBoards (Tick) writes sync-<guid>.csv
                          every BOARDS_EVERY s (the first after BOARDS_FIRST): the player id, name, look code and the
                          board counters above zero (src/boards.js body()); the launcher posts them to /boards (or only
                          asks for the medals when there are none, src/boards.js restore()) and answers in
                          result-<guid>.csv with the Worker's medal levels, which TakeMedals merges (src/medals.js
                          mergeServer: a level only rises, the day comes with it).
The medals, their counters and level thresholds and the rows come from tools/unreal-engine/stats-contract.json
(src/medalcatalog.js, src/stats.js) with the movement rules (src/main.js footsteps, src/player.js level / aloft);
CounterOf, the flat's box and the swing seats come from measurements.json with the web's rules in counter_of().
"""
import hashlib
import json
from pathlib import Path
import sys
import types

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bestiary_store as store
import player_parts as pp
import medal_pop  # #2877: the spinning medal
import score_total  # #3252: the score total
import football_credits  # #2876: per-profile football goal credits from the shared room
import gym_pump  # #3011: the outdoor gym's arm pump
import place_visits  # #2876: the rooms and roofs visited
import account_sync  # #3483: the shared account
from build_drawings import ensure_asset, save

ROOT = "/Game/Lunden/Stats"
SAVE = ROOT + "/SG_LundenStats"
COMPONENT = ROOT + "/BPC_LundenStats"
LISTENER = ROOT + "/BP_LundenStatsListener"
WIDGET = ROOT + "/WBP_LundenStats"
INTERACTION = "/Game/Lunden/Interaction/BP_LundenInteractionListener"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
STEP = "/Game/Lunden/Player/BPC_LundenStepSurface"  # FeetLocation (player_parts.py, build_player.py)
REST = "/Game/Lunden/Player/BPC_LundenRest"  # Spot, SpotLie, SpotName (player_parts.py, build_player.py)
TABLE = ROOT + "/ST_LundenStatsBoards"  # #2877: the string table the /boards requests and answers pass through
BOARDS_FIRST = 2.0  # s after play starts: the first sync / restore (src/medals.js asks the Worker 1.5 s after start)
BOARDS_EVERY = 60.0  # s between syncs (src/boards.js: "at most once a minute")
BOARDS_WAIT = 8.0  # s to wait for the launcher's answer (as the boards panel, build_boards.py)
HITCH_SLACK = 1.5  # assumption: a long tick may move up to 1.5 x the pawn's end speed x Delta and still be walking
FLUSH_SECONDS = 2.0  # src/stats.js saves every 2 s; the walked metres and seconds are written in whole units then
ME = pp.class_path(COMPONENT) + ":"
WME = pp.class_path(WIDGET) + ":"
PREFIX = "LundenStats-"
SPEC_TAG = "Lunden.StatsSpec"
REPO = Path(__file__).resolve().parents[3]
PROJECT = REPO / "unreal/Lunden"
CONTRACT = REPO / "tools/unreal-engine/stats-contract.json"
SCORE_CONTRACT = REPO / "tools/unreal-engine/score-contract.json"  # #3252
S, A, MAP, GAME, SYS = ("KismetStringLibrary:", "KismetArrayLibrary:", "BlueprintMapLibrary:", "GameplayStatics:",
                        "KismetSystemLibrary:")
UMG = "/Script/UMG."
STRINGS = pp.array(pp.STRING)
COUNTS = pp.BP.get_map_type(pp.STRING, pp.INT)
WORDS = pp.BP.get_map_type(pp.STRING, pp.STRING)
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"  # #2876: Rain, Snow, Hail, Storm (build_lighting.py)
SHOWER_SPEED = 3000.0  # cm/s: a faster move in the weather is a teleport (*assumption*)
METHODS = ("PartsOf", "Shower", "Slot", "LoadStats", "Today", "LevelOf", "Bump", "BumpIf", "Grouped", "Clock", "MedalLine", "Describe", "Locate",
           "Home", "Walk", "Watch", "Track", "Flush", "ApplyBump", "RecordBest", "AddVacuumArea", "FlushVacuum", "AddCycleTravel", "FlushCycle",
           "AddSwimTravel", "FlushSwim", "AddDiveTime", "FlushDiveTime", "AddScooterTravel", "FlushScooter",
           "StartListener", "SyncBoards", "RequestSync", "PollSync", "TakeMedals", "CatFound", "SecretFound") + \
    medal_pop.METHODS + score_total.METHODS + football_credits.METHODS + gym_pump.METHODS + place_visits.METHODS + account_sync.METHODS
INK = u.LinearColor(.05, .09, .12, 1)
SEP = "  ·  "
MEDAL_POINTS = "medalPoints"  # #3160: src/stats.js counter of the medal bonus (SCORE.each.medalPoints)


def counter_of(m):
    """Export id -> the web counter its opening raises (src/main.js use / useDoor / visitUse)."""
    out = {}
    for d in m["doors"]:
        # useDoor counts a door that opens; a visited flat's doors go through visitUse (nothing counted) and the
        # garage door is opened by its buttons (the web's `garageDoor`, not a door use).
        if "visitFlatParts" in d["source"] or d["kind"] == "overhead":
            continue
        out[d["id"]] = "doors"
    for w in m["windows"]:
        for sash in w.get("sashes", []):
            out[sash["id"]] = "cabinets"  # world.js: a window is an Openable, kind 'cabinet'
    it = m["interaction"]
    for s in it["storage"]:
        # fridge.js kind 'fridge'; #2876: the oven's and the microwave's doors are ovens.js ApplianceDoors, kind 'appliance';
        # #3285: so are the secretary's flap and drawers (furniture.js secretary)
        out[s["id"]] = ("fridge" if s["name"] in ("kylskåpet", "frysen") else
                        "appliances" if s["name"] in ("ugnen", "mikron") or s["id"].startswith("furn_secretary_") else "cabinets")
    for s in it["switches"]:
        out[s["id"]] = "lights"
    for t in it["taps"]:
        out[t["id"]] = "taps"
    return out  # visits (L1004, L1201) stay out: visitUse counts nothing


def movement_of(m, contract):
    """The flat's box and the walking rules in cm (src/player.js inFootprint / aloft / level, src/main.js footsteps)."""
    plan, rules, player = m["plan"], contract["movement"], m["spawn"]["player"]
    floor0 = plan["levels"][0]["floor"]
    return {"HomeX": plan["size"]["x"] * 100, "HomeY": plan["size"]["z"] * 100,
            "HomeTop": (plan["unitTop"] - rules["aloftMargin"]) * 100, "UpperAbove": (floor0 + rules["levelSwitch"]) * 100,
            "Teleport": rules["teleport"] * 100, "StrideWalk": rules["strideWalk"] * 100, "StrideRun": rules["strideRun"] * 100,
            # player.sprinting: faster than halfway between walking and running (the Windows game has no sprint flag
            # on the controller; an assumption that holds for its walk 1.6 and run 3.2 / 4.8 m/s)
            "RunAbove": (player["walk"] + player["run"]) / 2 * 100}


def swings_of(m):
    """The rest spots' names that are playground swings (the web's target.swing counts no `sat`)."""
    spots = m["spawn"]["rest"]["spots"]
    swings = sorted({s["name"] for s in spots if (s.get("outdoor") or {}).get("type") == "swing"})
    clash = sorted({s["name"] for s in spots if s["name"] in swings and (s.get("outdoor") or {}).get("type") != "swing"})
    if clash:
        raise RuntimeError(f"Rest spots named like a swing but not one: {clash}")
    return swings


def new_blueprint(path, parent):
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    return ensure_asset(path, u.Blueprint, factory)


def local(g, name, kind, default=""):
    if not g.g.add_local_variable(name, kind, default):
        raise RuntimeError("Could not add the local " + name)


def lset(g, name, source):
    node = g.g.add_set_local_variable_node(name)
    g.step(node)
    pp.feed(node, name, source)


def lget(g, name):
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def cat(g, *parts):
    result = parts[0]
    for part in parts[1:]:
        result = g.pure(S + "Concat_StrStr", A=result, B=part)
    return result


def num(g, value):
    return g.pure(S + "Conv_IntToString", InInt=value)


def create_save():
    bp = new_blueprint(SAVE, u.SaveGame)
    pp.variables(bp, {"Counters": COUNTS, "MedalLevels": COUNTS, "MedalDates": WORDS, "VacuumRemainder": pp.REAL, "CycleRemainder": pp.REAL,
                      "SwimRemainder": pp.REAL, "DiveRemainder": pp.REAL, "ScooterRemainder": pp.REAL,
                      "FootballEpoch": pp.STRING, "FootballOwnIds": STRINGS, "FootballCounts": COUNTS,
                      **gym_pump.save_variables()})  # #3011: the web's stats.gymPump { value, at }
    pp.BP.set_blueprint_variable_instance_editable(bp, "GymPumpAt", True)  # (test_gym_pump moves the time back)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def found(g, map_pin, key):
    node = g.node_of(MAP + "Map_Find", TargetMap=map_pin, Key=key)
    return pp.out(node, "Value")


def fractional_counter(bp, sg, ref, counter, add, amount, flush, pending, remainder, max_amount=None, best=None):
    """Accumulate each tick in memory, then save whole units and the fractional remainder together."""
    inputs = [(amount, pp.REAL)]
    if best:
        best_counter, pending_best = best
        inputs.append(("TopKmh", pp.INT))
    g, p = pp.function(bp, add, inputs)
    if best:
        g.set(pending_best, g.op("Max", A=g.get(pending_best), B=p["TopKmh"]))
    if max_amount is not None:
        g.branch(g.op("InRange_FloatFloat", Value=p[amount], Min=0, Max=max_amount, InclusiveMin=False, InclusiveMax=True))
    g.set(pending, g.op("Add_DoubleDouble", A=g.get(pending), B=p[amount]))

    g, _ = pp.function(bp, flush)
    changed = g.op("Greater_DoubleDouble", A=g.get(pending), B=0)
    if best:
        changed = g.op("BooleanOR", A=changed, B=g.op("Greater_IntInt", A=g.get(pending_best), B=0))
    g.branch(changed)
    slot = g.node_of(ME + "Slot")
    g.branch(pp.out(slot, "Valid"))
    local(g, "Stats", ref)
    lset(g, "Stats", pp.out(g.node_of(ME + "LoadStats"), "Stats"))
    local(g, "Total", pp.REAL, "0")
    local(g, "WholeUnits", pp.INT, "0")
    lset(g, "Total", g.op("Add_DoubleDouble", A=g.get(pending), B=g.get(remainder, sg, lget(g, "Stats"))))
    lset(g, "WholeUnits", g.op("FFloor", A=lget(g, "Total")))
    g.set(remainder, g.op("Subtract_DoubleDouble", A=lget(g, "Total"),
                                  B=g.op("Conv_IntToDouble", InInt=lget(g, "WholeUnits"))), sg, lget(g, "Stats"))
    g.run(ME + "ApplyBump", Key=counter, Amount=lget(g, "WholeUnits"), Stats=lget(g, "Stats"))
    if best:
        counters = g.get("Counters", sg, lget(g, "Stats"))
        held_best = found(g, counters, best_counter)
        new_best = g.op("Max", A=held_best, B=g.get(pending_best))
        g.run(ME + "ApplyBump", Key=best_counter, Amount=g.op("Subtract_IntInt", A=new_best, B=held_best),
              Stats=lget(g, "Stats"))
    saved = g.run(GAME + "SaveGameToSlot", SaveGameObject=lget(g, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)
    g.branch(pp.out(saved, "ReturnValue"))
    g.set(pending, 0)
    if best:
        g.set(pending_best, 0)


def component_functions(bp, save_class, contract):
    sg = save_class.get_path_name()
    ref = pp.BP.get_object_reference_type(save_class)

    g, _ = pp.function(bp, "Slot", outputs=[("Slot", pp.STRING), ("Valid", pp.BOOL)])
    profile, valid = store.active_profile(g)
    g.ret(Slot=cat(g, PREFIX, profile), Valid=valid)

    # Always a save: the slot's when it exists, else a fresh one (written by the first Bump).
    g, _ = pp.function(bp, "LoadStats", outputs=[("Stats", ref)])
    slot = g.node_of(ME + "Slot")
    name = pp.out(slot, "Slot")
    fresh = g.fork(g.branch(g.op("BooleanAND", A=pp.out(slot, "Valid"),
                                 B=g.pure(GAME + "DoesSaveGameExist", SlotName=name, UserIndex=0))), 600)
    made = fresh.cast(fresh.pure(GAME + "CreateSaveGameObject", SaveGameClass=sg), ["CastToSaveGame"],
                      u.SaveGame.static_class(), save_class)
    fresh.ret(Stats=made)
    loaded = g.cast(g.pure(GAME + "LoadGameFromSlot", SlotName=name, UserIndex=0), ["CastToSaveGame"],
                    u.SaveGame.static_class(), save_class)
    g.ret(Stats=loaded)

    g, _ = pp.function(bp, "Today", outputs=[("Day", pp.STRING)])
    parts = g.node_of("KismetMathLibrary:BreakDateTime", InDateTime=g.pure("KismetMathLibrary:Now"))
    month = g.item(g.get("Months"), g.op("Subtract_IntInt", A=pp.out(parts, "Month"), B=1))
    g.ret(Day=cat(g, num(g, pp.out(parts, "Day")), " ", month, " ", num(g, pp.out(parts, "Year"))))

    # src/medalcatalog.js levelOf: the highest level whose threshold the value reaches (0 = none, at most maxLevel)
    g, p = pp.function(bp, "LevelOf", [("Index", pp.INT), ("Value", pp.INT)], [("Level", pp.INT)])
    local(g, "Reached", pp.INT, "0")
    level, done = g.count(0, g.op("Subtract_IntInt", A=g.get("MaxLevel"), B=1))
    g.fork(done, 500).ret(Level=lget(g, "Reached"))
    at = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["Index"], B=g.get("MaxLevel")), B=level)
    g.branch(g.op("GreaterEqual_IntInt", A=p["Value"], B=g.item(g.get("MedalThresholds"), at)))
    lset(g, "Reached", g.op("Add_IntInt", A=level, B=1))

    account_sync.values(bp, types.SimpleNamespace(**globals()), save_class)  # #3483

    g, p = pp.function(bp, "ApplyBump", [("Key", pp.STRING), ("Amount", pp.INT), ("Stats", ref)])
    g.branch(g.op("Greater_IntInt", A=p["Amount"], B=0))
    local(g, "Total", pp.INT, "0")
    counters = g.get("Counters", sg, p["Stats"])
    lset(g, "Total", g.op("Add_IntInt", A=found(g, counters, p["Key"]), B=p["Amount"]))
    g.run(MAP + "Map_Add", TargetMap=counters, Key=p["Key"], Value=lget(g, "Total"))
    counter, index, _ = g.loop(g.get("MedalCounters"))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=counter, B=p["Key"]))
    medal = g.item(g.get("MedalIds"), index)
    reached = g.pure(ME + "LevelOf", result="Level", Index=index,
                     Value=g.pure(ME + "AccountValue", result="Value", Key=p["Key"], Own=lget(g, "Total")))  # #3483: reached together
    have = found(g, g.get("MedalLevels", sg, p["Stats"]), medal)
    g.branch(g.op("Greater_IntInt", A=reached, B=have))
    # #3160: src/medals.js evaluate pays bonusFor(l) for every level from have + 1 to reached through stats.medalPoints
    # (SCORE.each), before the level is written, so each level pays once; a level from the server (TakeMedals) never pays.
    # MedalBonusSums holds MaxLevel + 1 running sums per medal (from 0).
    local(g, "Bonus", pp.INT, "0")
    row = g.op("Multiply_IntInt", A=index, B=g.op("Add_IntInt", A=g.get("MaxLevel"), B=1))
    paid = g.item(g.get("MedalBonusSums"), g.op("Add_IntInt", A=row, B=g.op("Min", A=have, B=g.get("MaxLevel"))))
    lset(g, "Bonus", g.op("Subtract_IntInt", A=g.item(g.get("MedalBonusSums"), g.op("Add_IntInt", A=row, B=reached)), B=paid))
    g.run(MAP + "Map_Add", TargetMap=g.get("MedalLevels", sg, p["Stats"]), Key=medal, Value=reached)
    day = g.pure(ME + "Today", result="Day")
    g.run(MAP + "Map_Add", TargetMap=g.get("MedalDates", sg, p["Stats"]), Key=medal, Value=day)
    g.run(MAP + "Map_Add", TargetMap=counters, Key=MEDAL_POINTS,
          Value=g.op("Add_IntInt", A=found(g, counters, MEDAL_POINTS), B=lget(g, "Bonus")))
    g.run(ME + "QueuePop", Name=g.item(g.get("MedalNames"), index), Level=reached, Bonus=lget(g, "Bonus"))  # #2877: reached live, it spins

    score_total.credit(bp, types.SimpleNamespace(**globals()), save_class)  # #3011: the daily ceilings, called by Bump

    # src/stats.js bump + src/medals.js evaluate: the counter first, then each medal level it reaches, with its day
    g, p = pp.function(bp, "Bump", [("Key", pp.STRING), ("Amount", pp.INT)])
    slot = g.node_of(ME + "Slot")
    g.branch(pp.out(slot, "Valid"))
    g.branch(g.op("Greater_IntInt", A=p["Amount"], B=0))
    local(g, "Stats", ref)
    lset(g, "Stats", pp.out(g.node_of(ME + "LoadStats"), "Stats"))
    g.run(ME + "ApplyBump", Key=p["Key"], Amount=p["Amount"], Stats=lget(g, "Stats"))
    g.run(ME + "CreditDaily", Key=p["Key"], Amount=p["Amount"], Stats=lget(g, "Stats"))  # #3011 (score_total.py)
    g.run(GAME + "SaveGameToSlot", SaveGameObject=lget(g, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)

    # #3040: RecordBest(Key, Value) -> New: src/stats.js recordBest: a counter that keeps the highest value
    g, p = pp.function(bp, "RecordBest", [("Key", pp.STRING), ("Value", pp.INT)], [("New", pp.BOOL)])
    slot = g.node_of(ME + "Slot")
    g.fork(g.branch(pp.out(slot, "Valid")), 500).ret(New=False)
    local(g, "Stats", ref)
    lset(g, "Stats", pp.out(g.node_of(ME + "LoadStats"), "Stats"))
    more = g.op("Subtract_IntInt", A=p["Value"], B=found(g, g.get("Counters", sg, lget(g, "Stats")), p["Key"]))
    g.fork(g.branch(g.op("Greater_IntInt", A=more, B=0)), 700).ret(New=False)
    g.run(ME + "ApplyBump", Key=p["Key"], Amount=more, Stats=lget(g, "Stats"))
    g.run(GAME + "SaveGameToSlot", SaveGameObject=lget(g, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)
    g.ret(New=True)

    fractional_counter(bp, sg, ref, "vacuumed", "AddVacuumArea", "Area", "FlushVacuum", "PendingVacuum", "VacuumRemainder")
    fractional_counter(bp, sg, ref, "cycleMetres", "AddCycleTravel", "Metres", "FlushCycle", "PendingCycle", "CycleRemainder")
    fractional_counter(bp, sg, ref, "swimMetres", "AddSwimTravel", "Metres", "FlushSwim", "PendingSwim", "SwimRemainder")
    fractional_counter(bp, sg, ref, "diveSeconds", "AddDiveTime", "Seconds", "FlushDiveTime", "PendingDive", "DiveRemainder",
                       max_amount=contract["movement"]["maxDt"])
    fractional_counter(bp, sg, ref, "scooterMetres", "AddScooterTravel", "Metres", "FlushScooter",
                       "PendingScooter", "ScooterRemainder", max_amount=5, best=("scooterTopKmh", "PendingScooterKmh"))

    # BumpIf(Key, Amount): Bump only for a positive amount (Bump would look the player's slot up first)
    g, p = pp.function(bp, "BumpIf", [("Key", pp.STRING), ("Amount", pp.INT)])
    g.branch(g.op("Greater_IntInt", A=p["Amount"], B=0))
    g.run(ME + "Bump", Key=p["Key"], Amount=p["Amount"])

    # src/stats.js fmtTime: "1 h 5 min", else "m:ss"
    g, p = pp.function(bp, "Clock", [("Seconds", pp.INT)], [("Text", pp.STRING)])
    minutes = g.op("Divide_IntInt", A=p["Seconds"], B=60)
    hours = g.op("Divide_IntInt", A=minutes, B=60)
    sec = g.op("Percent_IntInt", A=p["Seconds"], B=60)
    padded = g.op("SelectString", A=cat(g, "0", num(g, sec)), B=num(g, sec), bPickA=g.op("Less_IntInt", A=sec, B=10))
    long = cat(g, num(g, hours), " h ", num(g, g.op("Percent_IntInt", A=minutes, B=60)), " min")
    g.ret(Text=g.op("SelectString", A=long, B=cat(g, num(g, minutes), ":", padded), bPickA=g.op("Greater_IntInt", A=hours, B=0)))

    # sv-SE toLocaleString: groups of three digits with a space (the menu font has no glyph for the web's no-break space)
    g, p = pp.function(bp, "Grouped", [("Value", pp.INT)], [("Text", pp.STRING)])
    text = g.pure("KismetTextLibrary:Conv_TextToString", InText=g.pure(
        "KismetTextLibrary:Conv_IntToText", Value=p["Value"], bUseGrouping=True))
    for sep in (",", ".", " ", " "):
        text = g.pure(S + "Replace", SourceString=text, From=sep, To=" ", SearchCase="CaseSensitive")
    g.ret(Text=text)

    # src/medals.js medalView + render: "???" for a locked secret, the level and its day, or "Låst"; then have / next
    g, p = pp.function(bp, "MedalLine", [("Index", pp.INT), ("Stats", ref)], [("Line", pp.STRING), ("Level", pp.INT)])
    i = p["Index"]
    value = found(g, g.get("Counters", sg, p["Stats"]), g.item(g.get("MedalCounters"), i))
    medal = g.item(g.get("MedalIds"), i)
    local(g, "Shown", pp.INT, "0")
    lset(g, "Shown", g.op("Max", A=found(g, g.get("MedalLevels", sg, p["Stats"]), medal),
                          B=g.pure(ME + "LevelOf", result="Level", Index=i, Value=value)))
    locked = g.op("EqualEqual_IntInt", A=lget(g, "Shown"), B=0)
    shown = g.fork(g.branch(g.op("BooleanAND", A=g.item(g.get("MedalSecret"), i), B=locked)), 700)
    g.ret(Line=cat(g, "???", SEP, "Hemlig medalj"), Level=0)
    g = shown
    level = lget(g, "Shown")
    when = found(g, g.get("MedalDates", sg, p["Stats"]), medal)
    dated = g.op("SelectString", A=cat(g, SEP, when), B="", bPickA=g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=when)))
    state = g.op("SelectString", A="Låst", B=cat(g, "Nivå ", num(g, level), dated), bPickA=g.op("EqualEqual_IntInt", A=level, B=0))
    head = cat(g, g.item(g.get("MedalNames"), i), SEP, state)
    done = g.fork(g.branch(g.op("Less_IntInt", A=level, B=g.get("MaxLevel"))), 1000)
    done.ret(Line=head, Level=level)
    nxt = g.item(g.get("MedalThresholds"), g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=i, B=g.get("MaxLevel")), B=level))
    progress = cat(g, g.pure(ME + "Grouped", result="Text", Value=value), " / ",
                   g.pure(ME + "Grouped", result="Text", Value=nxt), " ", g.item(g.get("MedalUnits"), i))
    g.ret(Line=cat(g, head, "\n      ", progress), Level=level)

    # #2876: PartsOf(Row, Stats) -> Text, Sum: the row's "word N" parts above zero, joined with ", " (src/stats.js: the
    # weather walks, the caught species, the deductions), and their sum
    g, p = pp.function(bp, "PartsOf", [("Row", pp.INT), ("Stats", ref)], [("Text", pp.STRING), ("Sum", pp.INT), ("Kinds", pp.INT)])
    local(g, "Joined", pp.STRING, "")
    local(g, "Total", pp.INT, "0")
    local(g, "N", pp.INT, "0")
    # #2876: a row with a prefix lists the saved counters that start with it (src/stats.js byVariant / byBreed)
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("KindNames"))
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("KindCounts"))
    fixed = g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.item(g.get("RowKinds"), p["Row"]))))
    keys = g.node_of(MAP + "Map_Keys", TargetMap=g.get("Counters", sg, p["Stats"]))
    name, _, listed = g.loop(pp.out(keys, "Keys"))
    listing = g.fork(listed, 450)
    prefix = g.item(g.get("RowKinds"), p["Row"])
    g.branch(g.pure(S + "StartsWith", SourceString=name, InPrefix=prefix))
    g.branch(g.op("Greater_IntInt", A=found(g, g.get("Counters", sg, p["Stats"]), name), B=0))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("KindNames"),
          NewItem=g.pure(S + "RightChop", SourceString=name, Count=g.pure(S + "Len", S=g.item(g.get("RowKinds"), p["Row"]))))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("KindCounts"), NewItem=found(g, g.get("Counters", sg, p["Stats"]), name))

    def list_kind(chain, index):
        lead = chain.op("SelectString", A="", B=", ", bPickA=chain.pure(S + "IsEmpty", InString=lget(chain, "Joined")))
        lset(chain, "Joined", cat(chain, lget(chain, "Joined"), lead, chain.item(chain.get("KindNames"), index), " ",
                                  num(chain, chain.item(chain.get("KindCounts"), index))))

    def kinds_done(chain):
        chain.ret(Text=lget(chain, "Joined"), Sum=0,
                  Kinds=chain.pure(A + "Array_Length", TargetArray=chain.get("KindNames")))

    in_order = listing.branch(listing.item(listing.get("RowKindsSorted"), p["Row"]))
    _, _, sorted_done = listing.loop(listing.get("KindNames"))  # the largest first, ties as found (the web's stable sort)
    kinds_done(listing.fork(sorted_done, 700))
    listing.set("BestKind", -1)
    listing.set("BestCount", 0)
    count, at, chosen = listing.loop(listing.get("KindCounts"))
    pick = listing.fork(chosen, 800)
    listing.branch(listing.op("Greater_IntInt", A=count, B=listing.get("BestCount")))
    listing.set("BestCount", count)
    listing.set("BestKind", at)
    pick.branch(pick.op("GreaterEqual_IntInt", A=pick.get("BestKind"), B=0))
    list_kind(pick, pick.get("BestKind"))
    pick.run("KismetArrayLibrary:Array_Set", TargetArray=pick.get("KindCounts"), Index=pick.get("BestKind"), Item=0)
    found_order = listing.fork(in_order, 1000)
    _, at, ordered = found_order.loop(found_order.get("KindNames"))
    kinds_done(found_order.fork(ordered, 1150))
    list_kind(found_order, at)

    g = g.fork(fixed, 1400)
    row, i, done = g.loop(g.get("PartRows"))
    after = g.fork(done, 900)
    g.branch(g.op("EqualEqual_IntInt", A=row, B=p["Row"]))
    lset(g, "N", 0)
    keys = g.pure(S + "ParseIntoArray", SourceString=g.item(g.get("PartCounters"), i), Delimiter="|", CullEmptyStrings=True)
    counter, _, done = g.loop(keys)
    named = g.fork(done, 450)
    lset(g, "N", g.op("Add_IntInt", A=lget(g, "N"), B=found(g, g.get("Counters", sg, p["Stats"]), counter)))
    g = named
    g.branch(g.op("Greater_IntInt", A=lget(g, "N"), B=0))
    lset(g, "Total", g.op("Add_IntInt", A=lget(g, "Total"), B=lget(g, "N")))
    lead = g.op("SelectString", A="", B=", ", bPickA=g.pure(S + "IsEmpty", InString=lget(g, "Joined")))
    lset(g, "Joined", cat(g, lget(g, "Joined"), lead, g.item(g.get("PartWords"), i), " ", num(g, lget(g, "N"))))
    after.ret(Text=lget(after, "Joined"), Sum=lget(after, "Total"), Kinds=0)

    # The window: the rows; unlocked medals first, then locked, secrets last (src/medals.js render order)
    g, _ = pp.function(bp, "Describe", outputs=[("Rows", pp.STRING), ("Medals", pp.STRING), ("Count", pp.STRING)])
    local(g, "Stats", ref)
    lset(g, "Stats", pp.out(g.node_of(ME + "LoadStats"), "Stats"))
    g.run(ME + "WithAccount", Stats=lget(g, "Stats"))  # #3483: this copy is only read
    for key in ("RowText", "MedalText"):
        local(g, key, pp.STRING, "")
    local(g, "Got", pp.INT, "0")
    label, index, done = g.loop(g.get("RowLabels"))
    rows = g.fork(done, 500)
    parts = g.node_of(ME + "PartsOf", Row=index, Stats=lget(g, "Stats"))
    counters = g.get("Counters", sg, lget(g, "Stats"))
    key = g.item(g.get("RowCounters"), index)
    primary = found(g, counters, key)
    add_key = g.item(g.get("RowAddCounters"), index)
    added = g.op("SelectInt", A=0, B=found(g, counters, add_key), bPickA=g.pure(S + "IsEmpty", InString=add_key))
    value = g.op("SelectInt", A=pp.out(parts, "Sum"), B=g.op("Add_IntInt", A=primary, B=added), bPickA=g.item(g.get("RowSumParts"), index))
    value = g.op("SelectInt", A=pp.out(parts, "Kinds"), B=value, bPickA=g.item(g.get("RowKindsCount"), index))
    # A row the web shows only above zero (`...(stats.x ? [...] : [])`).
    fmt = g.item(g.get("RowFormats"), index)
    is_area = g.pure(S + "EqualEqual_StrStr", A=fmt, B="area")
    is_distance = g.pure(S + "EqualEqual_StrStr", A=fmt, B="distance")
    is_kilometres = g.pure(S + "EqualEqual_StrStr", A=fmt, B="kilometres")
    vacuum = g.op("Add_DoubleDouble", A=g.get("VacuumRemainder", sg, lget(g, "Stats")), B=g.get("PendingVacuum"))
    cycle = g.op("Add_DoubleDouble", A=g.get("CycleRemainder", sg, lget(g, "Stats")), B=g.get("PendingCycle"))
    swim = g.op("Add_DoubleDouble", A=g.get("SwimRemainder", sg, lget(g, "Stats")), B=g.get("PendingSwim"))
    dive = g.op("Add_DoubleDouble", A=g.get("DiveRemainder", sg, lget(g, "Stats")), B=g.get("PendingDive"))
    is_swim = g.pure(S + "EqualEqual_StrStr", A=key, B="swimMetres")
    is_dive = g.pure(S + "EqualEqual_StrStr", A=key, B="diveSeconds")
    with_dive = g.op("SelectFloat", A=dive, B=0.0, bPickA=is_dive)
    distance_fraction = g.op("SelectFloat", A=swim, B=cycle, bPickA=is_swim)
    with_distance = g.op("SelectFloat", A=distance_fraction, B=with_dive, bPickA=is_distance)
    scooter = g.op("Add_DoubleDouble", A=g.get("ScooterRemainder", sg, lget(g, "Stats")), B=g.get("PendingScooter"))
    with_scooter = g.op("SelectFloat", A=scooter, B=with_distance, bPickA=is_kilometres)
    fraction = g.op("SelectFloat", A=vacuum, B=with_scooter, bPickA=is_area)
    total = g.op("Add_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=value), B=fraction)
    # #3040: the scooter's row also shows with a tuning and no distance (src/stats.js `stats.scooterMetres || stats.scooterTunes`)
    tunes = found(g, counters, "scooterTunes")
    tuned = g.op("BooleanAND", A=is_kilometres, B=g.op("Greater_IntInt", A=tunes, B=0))
    g.branch(g.op("BooleanOR", A=g.op("BooleanOR", A=g.op("Not_PreBool", A=g.item(g.get("RowOptional"), index)),
                                      B=g.op("Greater_DoubleDouble", A=total, B=0)), B=tuned))
    # src/main.js posts scooter distance once at least one metre has accumulated.
    g.branch(g.op("BooleanOR", A=g.op("BooleanOR", A=g.op("Not_PreBool", A=is_kilometres),
                                      B=g.op("GreaterEqual_DoubleDouble", A=total, B=1)), B=tuned))
    # src/stats.js: vacuumed.toFixed(1), including its decimal point and unit
    tenths = g.op("Round", A=g.op("Multiply_DoubleDouble", A=total, B=10))
    area = cat(g, num(g, g.op("Divide_IntInt", A=tenths, B=10)), ".",
               num(g, g.op("Percent_IntInt", A=tenths, B=10)), " m²")
    time_or_count = g.op("SelectString", A=g.pure(ME + "Clock", result="Text", Seconds=g.op("FFloor", A=total)), B=num(g, value),
                         bPickA=g.pure(S + "EqualEqual_StrStr", A=fmt, B="time"))
    distance = cat(g, num(g, g.op("Round", A=total)), " m")
    distance_or_count = g.op("SelectString", A=distance, B=time_or_count, bPickA=is_distance)
    shown = g.op("SelectString", A=area, B=distance_or_count, bPickA=is_area)
    km_tenths = g.op("Round", A=g.op("Divide_DoubleDouble", A=total, B=100))
    kilometres = cat(g, num(g, g.op("Divide_IntInt", A=km_tenths, B=10)), ".",
                     num(g, g.op("Percent_IntInt", A=km_tenths, B=10)), " km")
    shown = g.op("SelectString", A=kilometres, B=shown, bPickA=is_kilometres)
    unit = g.item(g.get("RowUnits"), index)  # #2876: "12 höjdmeter"
    shown = g.op("SelectString", A=shown, B=cat(g, shown, " ", unit), bPickA=g.pure(S + "IsEmpty", InString=unit))
    # the sub counter after the value ("Steg   N  ·  M m"); an optional one only above zero, as the web's
    # `stats.dishwasher ? `${stats.dishwasher} omgångar i diskmaskinen` : ''` (#2876)
    sub_key = g.item(g.get("RowSubCounters"), index)
    sub_value = found(g, counters, sub_key)
    scooter_top = g.op("Max", A=sub_value, B=g.get("PendingScooterKmh"))
    sub_value = g.op("SelectInt", A=scooter_top, B=sub_value, bPickA=is_kilometres)
    prefix = g.op("SelectString", A="max ", B="", bPickA=is_kilometres)
    hidden = g.op("BooleanOR", A=g.pure(S + "IsEmpty", InString=sub_key),
                  B=g.op("BooleanAND", A=g.item(g.get("RowSubOptional"), index), B=g.op("LessEqual_IntInt", A=sub_value, B=0)))
    # #3040: the scooter's jumps and its highest before the top speed, joined with " · " (src/stats.js)
    best = found(g, counters, "scooterJumpCm")
    highest = g.op("SelectString", A=cat(g, " · högsta ", num(g, best), " cm"), B="", bPickA=g.op("Greater_IntInt", A=best, B=0))
    jumps = g.op("SelectString", A=cat(g, SEP, num(g, found(g, counters, "scooterJumps")), " hopp", highest), B="", bPickA=is_kilometres)
    before = g.op("SelectString", A=" · ", B=SEP, bPickA=is_kilometres)
    sub = g.op("SelectString", A="", B=cat(
        g, before, prefix, num(g, g.op("Multiply_IntInt", A=sub_value, B=g.item(g.get("RowSubFactors"), index))), " ",
        g.item(g.get("RowSubUnits"), index)), bPickA=hidden)
    # #3040: the tunings after the top speed ("N trimmade" above zero, src/stats.js)
    tuned_part = g.op("SelectString", A=cat(g, " · ", num(g, tunes), " trimmade"), B="", bPickA=tuned)
    # #3217: the points after the value (" (N p)" above zero) and the optional parts after it, each "N unit" above zero,
    # joined with " · " (src/stats.js's Korgar: free throws, two- and three-pointers)
    def part(keys, units):
        k = g.item(g.get(keys), index)
        v = found(g, counters, k)
        gone = g.op("BooleanOR", A=g.pure(S + "IsEmpty", InString=k), B=g.op("LessEqual_IntInt", A=v, B=0))
        return v, gone, g.item(g.get(units), index)
    pts, no_pts, pts_unit = part("RowPointsCounters", "RowPointsUnits")
    points = g.op("SelectString", A="", B=cat(g, " (", num(g, pts), " ", pts_unit, ")"), bPickA=no_pts)
    joined = ""
    for n in (1, 2, 3):
        v, gone, unit = part(f"RowMore{n}Counters", f"RowMore{n}Units")
        piece = g.op("SelectString", A="", B=cat(g, num(g, v), " ", unit), bPickA=gone)
        if joined == "":
            joined = piece
            continue
        lead = g.op("SelectString", A="", B=" · ", bPickA=g.pure(S + "IsEmpty", InString=joined))
        joined = g.op("SelectString", A=joined, B=cat(g, joined, lead, piece), bPickA=gone)
    more = g.op("SelectString", A="", B=cat(g, SEP, joined), bPickA=g.pure(S + "IsEmpty", InString=joined))
    kinds = g.op("SelectString", A="", B=cat(g, SEP, pp.out(parts, "Text")), bPickA=g.pure(S + "IsEmpty", InString=pp.out(parts, "Text")))
    lset(g, "RowText", cat(g, lget(g, "RowText"), label, "   ", g.item(g.get("RowPrefixes"), index), shown, points, jumps, sub, tuned_part, more, kinds, "\n"))
    g = rows
    for phase in range(3):
        _, index, done = g.loop(g.get("MedalIds"))
        nxt = g.fork(done, 900 + 400 * phase)
        line = g.node_of(ME + "MedalLine", Index=index, Stats=lget(g, "Stats"))
        got = g.op("Greater_IntInt", A=pp.out(line, "Level"), B=0)
        secret = g.item(g.get("MedalSecret"), index)
        want = (got, g.op("BooleanAND", A=g.op("Not_PreBool", A=got), B=g.op("Not_PreBool", A=secret)),
                g.op("BooleanAND", A=g.op("Not_PreBool", A=got), B=secret))[phase]
        g.branch(want)
        lset(g, "MedalText", cat(g, lget(g, "MedalText"), pp.out(line, "Line"), "\n"))
        if phase == 0:
            lset(g, "Got", g.op("Add_IntInt", A=lget(g, "Got"), B=1))
        g = nxt
    total = g.pure(A + "Array_Length", TargetArray=g.get("MedalIds"))
    g.ret(Rows=lget(g, "RowText"), Medals=lget(g, "MedalText"),
          Count=cat(g, num(g, lget(g, "Got")), " av ", num(g, total), " medaljer"))


    movement_functions(bp)
    boards_functions(bp, sg, ref)


def local_stats(g):
    pc = g.pure(GAME + "GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(SYS + "IsValid", Object=pc))
    component = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT))
    g.branch(g.pure(SYS + "IsValid", Object=component))
    return pp.cast_component(g, component, COMPONENT)


def count_function(bp, name="CountStat"):
    """#2876: Name(Key, Amount) in another feature's Blueprint (its src/*.js life.bump): BPC_LundenStats.Bump on the local
    player's controller. A function of its own, so the caller's chain goes on when there is no controller or component."""
    g, p = pp.function(bp, name, [("Key", pp.STRING), ("Amount", pp.INT)])
    g.run(ME + "Bump", local_stats(g), Key=p["Key"], Amount=p["Amount"])


def cat_found(bp):
    """#2876: CatFound(Breed, Label, Rare, Kitten) on BPC_LundenStats: src/stats.js catFound (cats, rare, byBreed,
    byVariant; `things.coats` for SCORE.first.coats) and main.js cat.onFound's `kittens`."""
    g, p = pp.function(bp, "CatFound", [("Breed", pp.STRING), ("Label", pp.STRING), ("Rare", pp.BOOL), ("Kitten", pp.BOOL)])
    g.run(ME + "Bump", Key="cats", Amount=1)
    g.run(ME + "Bump", Key=cat(g, "byBreed.", p["Breed"]), Amount=1)
    g.run(ME + "Bump", Key=cat(g, "byVariant.", p["Label"]), Amount=1)
    g.run(ME + "BumpThing", Key="coats", Id=p["Label"])
    g.run(ME + "BumpIf", Key="rare", Amount=g.op("SelectInt", A=1, B=0, bPickA=p["Rare"]))
    g.branch(p["Kitten"])
    g.run(ME + "BumpThing", Key="kittens", Id="kattunge")


def secret_found(bp, save_class):
    """#2837: SecretFound(Key, Rare) -> New on BPC_LundenStats: src/stats.js secretFound: `secrets` (SCORE.each), the kind
    through BumpThing (`things.secretKinds`, SCORE.secrets.kinds once per kind) and a rare kind once more (`things.secretRare`,
    SCORE.secrets.rare); New: the kind was not seen before (the badge's "(ny!)")."""
    sg = save_class.get_path_name()
    g, p = pp.function(bp, "SecretFound", [("Key", pp.STRING), ("Rare", pp.BOOL)], [("New", pp.BOOL)])
    saved = pp.out(g.node_of(ME + "LoadStats"), "Stats")
    local(g, "Fresh", pp.BOOL, "false")
    lset(g, "Fresh", g.op("LessEqual_IntInt", A=found(g, g.get("Counters", sg, saved), cat(g, "seen.secretKinds.", p["Key"])), B=0))
    g.run(ME + "Bump", Key="secrets", Amount=1)
    g.run(ME + "BumpThing", Key="secretKinds", Id=p["Key"])
    plain = g.branch(p["Rare"])
    g.run(ME + "BumpThing", Key="secretRare", Id=p["Key"])
    g.ret(New=lget(g, "Fresh"))
    g.fork(plain, g.y + 300).ret(New=lget(g, "Fresh"))


def thing_function(bp, name="CountThing"):
    """#2876: Name(Key, Id) in another feature's Blueprint: main.js bump(key, 1, id), BumpThing on the local player."""
    g, p = pp.function(bp, name, [("Key", pp.STRING), ("Id", pp.STRING)])
    g.run(ME + "BumpThing", local_stats(g), Key=p["Key"], Id=p["Id"])


def cat_found_function(bp, name="CountCat"):
    """#2876: Name(Breed, Label, Rare, Kitten) in a cat's Blueprint: CatFound on the local player's component."""
    g, p = pp.function(bp, name, [("Breed", pp.STRING), ("Label", pp.STRING), ("Rare", pp.BOOL), ("Kitten", pp.BOOL)])
    g.run(ME + "CatFound", local_stats(g), Breed=p["Breed"], Label=p["Label"], Rare=p["Rare"], Kitten=p["Kitten"])


def penalize_function(bp, name="PenalizeScore"):
    """#3129: Name(Key) in another feature's Blueprint (main.js penalize(key[, sub]), the id as `key` or `key:sub`):
    BPC_LundenStats.Penalize on the local player's controller, the deduction off the score total (score_total.py)."""
    g, p = pp.function(bp, name, [("Key", pp.STRING)])
    g.run(ME + "Penalize", local_stats(g), Key=p["Key"])


def movement_functions(bp):
    """#2876: the web's footsteps(), stairs, time at home and sitting or lying, counted from the local pawn."""
    pawn_of = lambda g: g.pure("Controller:K2_GetPawn", g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"],
                                                               u.PlayerController.static_class()))

    # Locate() -> Valid: Feet (the pawn's BPC_LundenStepSurface.FeetLocation), Moved (m flat since the last frame, 999
    # after none) and LastFeet
    g, _ = pp.function(bp, "Locate", outputs=[("Valid", pp.BOOL)])
    pawn = pawn_of(g)
    lost = g.fork(g.branch(g.pure(SYS + "IsValid", Object=pawn)), 500)
    lost.set("HadFeet", False)
    lost.ret(Valid=False)
    step = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(STEP)), STEP)
    g.set("Feet", pp.out(g.node_of(pp.class_path(STEP) + ":FeetLocation", step), "Location"))
    flat = g.op("Divide_DoubleDouble", A=g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=g.get("Feet"), B=g.get("LastFeet"))), B=100)
    g.set("Moved", g.op("SelectFloat", A=flat, B=999.0, bPickA=g.get("HadFeet")))
    g.set("LastFeet", g.get("Feet"))
    g.set("HadFeet", True)
    g.ret(Valid=True)

    # Home(Delta): src/main.js lvl (player.level in the flat's footprint and not aloft, else -1): a change between two of
    # the flat's levels is a stair trip; `seconds` grow while in the flat (the menu pauses the game, as active() stops it)
    g, p = pp.function(bp, "Home", [("Delta", pp.REAL)])
    split = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("Feet"))
    x, y, z = (pp.out(split, k) for k in "XYZ")
    inside = g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=x, B=0), B=g.op("Less_DoubleDouble", A=x, B=g.get("HomeX"))),
                  B=g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=y, B=0), B=g.op("Less_DoubleDouble", A=y, B=g.get("HomeY"))))
    home = g.op("BooleanAND", A=inside, B=g.op("LessEqual_DoubleDouble", A=z, B=g.get("HomeTop")))
    upper = g.op("SelectInt", A=1, B=0, bPickA=g.op("Greater_DoubleDouble", A=z, B=g.get("UpperAbove")))
    g.set("Level", g.op("SelectInt", A=upper, B=-1, bPickA=home))
    g.set("PendingSeconds", g.op("Add_DoubleDouble", A=g.get("PendingSeconds"),
                                 B=g.op("SelectFloat", A=p["Delta"], B=0.0, bPickA=g.op("GreaterEqual_IntInt", A=g.get("Level"), B=0))))
    trip = g.op("BooleanAND", A=g.op("NotEqual_IntInt", A=g.get("Level"), B=g.get("LastLevel")),
                B=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Level"), B=0),
                       B=g.op("GreaterEqual_IntInt", A=g.get("LastLevel"), B=0)))
    g.run(ME + "BumpIf", Key="stairs", Amount=g.op("SelectInt", A=1, B=0, bPickA=trip))
    g.set("LastLevel", g.get("Level"))

    # Walk(Delta): footsteps(): on the ground and no jump, the metres grow and every stride is a step. The web drops a
    # frame's move over `teleport` (0.5 m) as a jump; its frame is at most 0.05 s (main.js `Math.min(raw, 0.05)`), so
    # walking never comes near it there. Unreal moves the pawn through a whole long tick (a PIE or loading hitch), so a
    # tick may also move as far as the pawn's own speed carries it in Delta (HitchSlack for the speed change within it):
    # a hitch while walking still counts, a teleport (no speed of its own) still does not (#2876's flaky metres).
    g, p = pp.function(bp, "Walk", [("Delta", pp.REAL)])
    who = g.cast(pawn_of(g), ["CastToCharacter"], u.Character.static_class())
    movement = g.get("CharacterMovement", "/Script/Engine.Character", target=who)
    grounded = g.pure("NavMovementComponent:IsMovingOnGround", target=movement)
    speed = g.op("VSizeXY", A=g.get("Velocity", "/Script/Engine.MovementComponent", movement))  # (the movement's own)
    limit = g.op("FMax", A=g.get("Teleport"), B=g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=speed, B=p["Delta"]),
                                                                             B=g.get("HitchSlack")))
    g.branch(g.op("BooleanAND", A=grounded, B=g.op("LessEqual_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("Moved"), B=100),
                                                                                B=limit)))
    g.set("PendingMetres", g.op("Add_DoubleDouble", A=g.get("PendingMetres"), B=g.get("Moved")))
    g.set("Stride", g.op("Add_DoubleDouble", A=g.get("Stride"), B=g.op("Multiply_DoubleDouble", A=g.get("Moved"), B=100)))
    running = g.op("Greater_DoubleDouble", A=g.op("VSizeXY", A=g.pure("Actor:GetVelocity", target=who)), B=g.get("RunAbove"))
    stepped = g.op("GreaterEqual_DoubleDouble", A=g.get("Stride"),
                   B=g.op("SelectFloat", A=g.get("StrideRun"), B=g.get("StrideWalk"), bPickA=running))
    g.set("Stepped", stepped)  # stored: Stride changes below
    g.set("PendingSteps", g.op("Add_IntInt", A=g.get("PendingSteps"), B=g.op("SelectInt", A=1, B=0, bPickA=g.get("Stepped"))))
    g.set("Stride", g.op("SelectFloat", A=0.0, B=g.get("Stride"), bPickA=g.get("Stepped")))

    # Watch(): a rest that begins (BPC_LundenRest.Spot turns to a spot) counts `lay` on a lie spot, else `sat`; a
    # playground swing counts nothing (src/main.js sitOrLie)
    g, _ = pp.function(bp, "Watch")
    rest = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn_of(g), ComponentClass=pp.class_path(REST)), REST)
    rc = pp.class_path(REST)
    spot = g.get("Spot", rc, rest)
    at = g.op("Max", A=spot, B=0)
    names = g.get("SpotName", rc, rest)
    valid = g.op("Less_IntInt", A=at, B=g.pure(A + "Array_Length", TargetArray=names))
    g.branch(valid)
    swing = g.pure(A + "Array_Contains", TargetArray=g.get("SwingSeats"), ItemToFind=g.item(names, at))
    begun = g.op("BooleanAND", A=g.op("NotEqual_IntInt", A=spot, B=g.get("LastSpot")), B=g.op("GreaterEqual_IntInt", A=spot, B=0))
    key = g.op("SelectString", A="lay", B="sat", bPickA=g.item(g.get("SpotLie", rc, rest), at))
    g.run(ME + "BumpIf", Key=key, Amount=g.op("SelectInt", A=1, B=0, bPickA=g.op("BooleanAND", A=begun, B=g.op("Not_PreBool", A=swing))))
    g.set("LastSpot", g.get("Spot", rc, rest))

    # #2876: Shower(Delta): src/weather.js "out in it": 20 m on foot (or any way) outdoors while it falls count once per
    # shower, as the kind it is then. The web's shower has an id from its forecast; here it lasts until the sky is dry.
    g, p = pp.function(bp, "Shower", [("Delta", pp.REAL)])
    sky = g.get("Sky")
    missing = g.fork(g.branch(g.pure(SYS + "IsValid", Object=sky)), 500)
    actor = pp.out(missing.node_of(GAME + "GetActorOfClass", ActorClass=SKY), "ReturnValue")
    missing.set("Sky", missing.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, SKY)))
    falls = g.op("FMax", A=g.get("Rain", SKY, sky), B=g.get("Snow", SKY, sky))
    dry = g.fork(g.branch(g.op("Greater_DoubleDouble", A=falls, B=0.0)), 800)
    dry.set("ShowerMetres", 0.0)
    dry.set("ShowerDone", False)
    still = g.op("LessEqual_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("Moved"), B=100),
                 B=g.op("FMax", A=g.get("Teleport"), B=g.op("Multiply_DoubleDouble", A=p["Delta"], B=SHOWER_SPEED)))
    g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("ShowerDone")), B=still),
                  B=g.op("Greater_DoubleDouble", A=falls, B=g.get("ShowerMin"))))
    step = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn_of(g), ComponentClass=pp.class_path(STEP)), STEP)
    g.branch(pp.out(g.node_of(pp.class_path(STEP) + ":StepInfo", step, Location=g.get("Feet")), "Outdoor"))
    g.set("ShowerMetres", g.op("Add_DoubleDouble", A=g.get("ShowerMetres"), B=g.get("Moved")))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("ShowerMetres"), B=g.get("ShowerNeed")))
    g.set("ShowerDone", True)
    snowing = g.op("Greater_DoubleDouble", A=g.get("Snow", SKY, sky), B=g.get("Rain", SKY, sky))
    kind = g.op("SelectString", A="walkSnow", B="walkRain", bPickA=snowing)
    kind = g.op("SelectString", A="walkHail", B=kind, bPickA=g.get("Hail", SKY, sky))
    g.run(ME + "Bump", Key=g.op("SelectString", A="walkStorm", B=kind, bPickA=g.get("Storm", SKY, sky)), Amount=1)

    # Track(Delta): every tick of the local controller
    g, p = pp.function(bp, "Track", [("Delta", pp.REAL)])
    g.branch(g.pure("Controller:IsLocalController", g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"],
                                                           u.PlayerController.static_class())))
    g.branch(pp.out(g.node_of(ME + "Locate"), "Valid"))
    g.run(ME + "Home", Delta=p["Delta"])
    g.run(ME + "Walk", Delta=p["Delta"])
    g.run(ME + "Watch")
    g.run(ME + "Shower", Delta=p["Delta"])

    # Flush(): the pending steps, and the whole metres and seconds (the fractions wait), into the slot
    g, _ = pp.function(bp, "Flush")
    g.run(ME + "BumpIf", Key="steps", Amount=g.get("PendingSteps"))
    g.set("PendingSteps", 0)
    g.run(ME + "FlushVacuum")
    g.run(ME + "FlushCycle")
    g.run(ME + "FlushSwim")
    g.run(ME + "FlushDiveTime")
    g.run(ME + "FlushScooter")
    for key, var in (("metres", "PendingMetres"), ("seconds", "PendingSeconds")):
        g.set("Whole", g.op("FFloor", A=g.get(var)))
        g.run(ME + "BumpIf", Key=key, Amount=g.get("Whole"))
        g.set(var, g.op("Subtract_DoubleDouble", A=g.get(var), B=g.op("Conv_IntToDouble", InInt=g.get("Whole"))))


def boards_functions(bp, sg, ref):
    """#2877: the counters to /boards and the Worker's medal levels back, over the launcher's boards bridge
    (unreal/Launcher/BoardsBridge.cs). Without the bridge (offline, tests without it) nothing happens."""
    from build_network import empty, join, replace
    from build_network_peers import local_value, split, string_eq
    tables = "KismetStringTableLibrary:"

    def clean(g, text):  # the packet's own separators and the CSV string's quotes and escapes never come from a name
        return replace(g, text, [("\\", ""), ('"', ""), ("\t", " "), ("\n", " "), ("\r", " "), (";", " "), ("=", " ")])

    # src/medals.js mergeServer: "ok\t<medal>:<level>:<day>;…"; a known medal's level only rises, with the server's day
    g, p = pp.function(bp, "TakeMedals", [("Packet", pp.STRING)], [("Added", pp.INT)])
    local(g, "Raised", pp.INT, "0")
    local(g, "Stats", ref)
    parts = split(g, p["Packet"], "\t")
    ok = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=parts), B=2),
              B=string_eq(g, g.item(parts, 0), "ok"))
    g.fork(g.branch(ok), 500).ret(Added=0)
    slot = g.node_of(ME + "Slot")
    g.fork(g.branch(pp.out(slot, "Valid")), 600).ret(Added=0)
    lset(g, "Stats", pp.out(g.node_of(ME + "LoadStats"), "Stats"))
    entry, _, done = g.loop(split(g, g.item(parts, 1), ";"))
    after = g.fork(done, 900)
    f = split(g, entry, ":")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=3))
    medal = g.item(f, 0)
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("MedalIds"), ItemToFind=medal))
    level = g.op("Min", A=g.pure(S + "Conv_StringToInt", InString=g.item(f, 1)), B=g.get("MaxLevel"))
    have = found(g, g.get("MedalLevels", sg, lget(g, "Stats")), medal)
    g.branch(g.op("Greater_IntInt", A=level, B=have))
    g.run(MAP + "Map_Add", TargetMap=g.get("MedalLevels", sg, lget(g, "Stats")), Key=medal, Value=level)
    g.run(MAP + "Map_Add", TargetMap=g.get("MedalDates", sg, lget(g, "Stats")), Key=medal, Value=g.item(f, 2))
    lset(g, "Raised", g.op("Add_IntInt", A=lget(g, "Raised"), B=1))
    g = after
    g.fork(g.branch(g.op("Greater_IntInt", A=lget(g, "Raised"), B=0)), 500).ret(Added=0)
    g.run(GAME + "SaveGameToSlot", SaveGameObject=lget(g, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)
    g.ret(Added=lget(g, "Raised"))

    # src/boards.js body(): { id, name, c: boardCounters(stats), avatar }; the launcher makes the JSON
    g, _ = pp.function(bp, "RequestSync")
    parsed = g.node_of(SYS + "ParseParamValue", InString=g.pure(SYS + "GetCommandLine"), InParam="-LundenBoardsBridge=")
    g.branch(pp.out(parsed, "ReturnValue"))
    profile, valid = store.active_profile(g)
    g.branch(valid)
    local(g, "Stats", ref)
    lset(g, "Stats", pp.out(g.node_of(ME + "LoadStats"), "Stats"))
    local(g, "Counts", pp.STRING, "")
    key, _, done = g.loop(g.get("BoardCounters"))
    after = g.fork(done, 700)
    value = found(g, g.get("Counters", sg, lget(g, "Stats")), key)
    g.branch(g.op("Greater_IntInt", A=value, B=0))
    lset(g, "Counts", cat(g, lget(g, "Counts"), key, "=", num(g, value), ";"))
    g = after
    name = clean(g, pp.out(g.node_of(store.SAVE_LIBRARY + "GetPlayerName"), "PlayerName"))
    look = clean(g, pp.out(g.node_of(store.SAVE_LIBRARY + "GetLookCode"), "LookCode"))
    tab = "\\t"  # the string table's escape for a tab: the CSV below is read with ImportTableFromCSVString
    packet = join(g, ["sync", profile, name, look, lget(g, "Counts")], tab)
    path = replace(g, pp.out(parsed, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    ident = g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid"))
    local(g, "Ident", pp.STRING, "")
    lset(g, "Ident", ident)
    table = g.get("BoardsTable")
    csv = cat(g, 'Key,SourceString\n"Packet","', packet, '"\n')
    g.branch(g.pure(tables + "ImportTableFromCSVString", TableId=table, CSVString=csv))
    g.branch(g.pure(tables + "ExportTableToCSVFile", TableId=table, Filename=join(g, [path, "/sync-", lget(g, "Ident"), ".csv"])))
    g.set("BoardsPending", join(g, [path, "/result-", lget(g, "Ident"), ".csv"]))
    g.set("BoardsPoll", 0)
    g.set("BoardsDeadline", g.op("Add_DoubleDouble", A=g.pure(GAME + "GetRealTimeSeconds"), B=BOARDS_WAIT))

    g, _ = pp.function(bp, "PollSync")
    g.branch(g.op("Not_PreBool", A=empty(g, g.get("BoardsPending"))))
    now = g.pure(GAME + "GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("BoardsPoll")))
    g.set("BoardsPoll", g.op("Add_DoubleDouble", A=now, B=.15))
    waiting = g.fork(g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("BoardsPending"))), 500)
    waiting.branch(waiting.op("GreaterEqual_DoubleDouble", A=now, B=waiting.get("BoardsDeadline")))
    waiting.set("BoardsPending", "")  # no answer: the next sync tries again
    answer = local_value(g, "Answer", pp.STRING, g.get("BoardsPending"))
    g.set("BoardsPending", "")
    table = g.get("BoardsTable")
    g.branch(g.pure(tables + "ImportTableFromCSVFile", TableId=table, Filename=answer))
    g.run(ME + "TakeMedals", Packet=g.pure(tables + "GetTableEntrySourceString", TableId=table, Key="Packet"))

    g, _ = pp.function(bp, "SyncBoards")
    g.branch(empty(g, g.get("BoardsPending")))
    now = g.pure(GAME + "GetRealTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("BoardsNext")))
    g.set("BoardsNext", g.op("Add_DoubleDouble", A=now, B=BOARDS_EVERY))
    g.run(ME + "RequestSync")


def component_lifecycle(bp):
    """After the listener exists: the local controller spawns it at BeginPlay and removes it at EndPlay."""
    g, _ = pp.function(bp, "StartListener")
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    g.branch(g.pure("Controller:IsLocalController", pc))
    g.branch(g.op("Not_PreBool", A=g.pure(SYS + "IsValid", Object=g.get("Listener"))))
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(action)
    pp.feed(spawn, "Class", pp.class_path(LISTENER))
    pp.feed(spawn, "Owner", pc)
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    g.set("Listener", pp.out(spawn, "ReturnValue"))

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(ME + "StartListener")
    g.set("StartedAs", pp.out(g.node_of(store.SAVE_LIBRARY + "GetPlayerId"), "PlayerId"))  # #2877 (EndPlay)
    g.run(ME + "StartAccount")  # #3483
    g.run(SYS + "K2_SetTimer", FunctionName="Flush", Time=FLUSH_SECONDS, bLooping=True)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 800)
    g.run(ME + "Track", Delta=pp.out(tick, "DeltaSeconds"))
    g.run(ME + "Visit")  # #2876 (place_visits.py: after Track's Feet and Level)
    g.run(ME + "TickPop", Delta=pp.out(tick, "DeltaSeconds"))  # #2877
    g.run(ME + "TickScore", Delta=pp.out(tick, "DeltaSeconds"))  # #3252
    g.run(ME + "SyncFootballCredits")  # #2876
    g.run(ME + "SyncBoards")
    g.run(ME + "PollSync")
    g.run(ME + "TickAccount")  # #3483
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 400)
    # #2877: as the game quits, the last counters into the slot and a last sync (src/boards.js sends them with sendBeacon
    # on pagehide; the launcher posts it after the game exits). Only while the player who started is still the active
    # one: a player switch has already made the next player active (and its end reason is no different), whose slot
    # this is not; its last seconds are lost there, as before.
    now = pp.out(g.node_of(store.SAVE_LIBRARY + "GetPlayerId"), "PlayerId")
    quitting = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=now, B=g.get("StartedAs"))
    later = g.fork(g.branch(quitting), 300)
    g.run(ME + "Flush")
    g.run(ME + "RequestSync")
    g.run(ME + "TellAccount")  # #3483
    for path in (g, later):
        actor = path.get("Listener")
        path.branch(path.pure(SYS + "IsValid", Object=actor))
        path.run("Actor:K2_DestroyActor", actor)


def build_component(save_class, contract, ids, moves, swings, score, score_widget, visits):
    bp = pp.fresh_component(COMPONENT, METHODS)
    pp.variables(bp, {"MedalIds": STRINGS, "MedalNames": STRINGS, "MedalUnits": STRINGS, "MedalCounters": STRINGS,
                      "MedalSecret": pp.array(pp.BOOL), "MedalThresholds": pp.array(pp.INT), "MaxLevel": pp.INT,
                      "MedalBonusSums": pp.array(pp.INT),  # #3160
                      "RowLabels": STRINGS, "RowCounters": STRINGS, "Months": STRINGS, "CounterOf": WORDS,
                      "Listener": pp.BP.get_object_reference_type(u.Actor.static_class()),
                      # #2876: the prefix before a row's value, its parts (PartRows: the row each belongs to) and the shower
                      "RowPrefixes": STRINGS, "RowKinds": STRINGS, "RowKindsSorted": pp.array(pp.BOOL), "RowKindsCount": pp.array(pp.BOOL),
                      "KindNames": STRINGS, "KindCounts": pp.array(pp.INT), "BestKind": pp.INT, "BestCount": pp.INT,
                      "RowSumParts": pp.array(pp.BOOL), "PartRows": pp.array(pp.INT), "PartWords": STRINGS,
                      "PartCounters": STRINGS, "Sky": pp.BP.get_object_reference_type(u.load_class(None, SKY)),
                      **{k: pp.REAL for k in ("ShowerMetres", "ShowerMin", "ShowerNeed")}, "ShowerDone": pp.BOOL,
                      "RowFormats": STRINGS, "RowOptional": pp.array(pp.BOOL), "RowAddCounters": STRINGS, "RowSubCounters": STRINGS, "RowSubUnits": STRINGS,
                      "RowSubOptional": pp.array(pp.BOOL), "RowSubFactors": pp.array(pp.INT), "RowUnits": STRINGS, "HitchSlack": pp.REAL,
                      **{k: STRINGS for k in ("RowPointsCounters", "RowPointsUnits", "RowMore1Counters", "RowMore1Units",
                                              "RowMore2Counters", "RowMore2Units", "RowMore3Counters", "RowMore3Units")},
                      **{k: pp.REAL for k in moves}, "SwingSeats": STRINGS,
                      "Feet": pp.VEC, "LastFeet": pp.VEC, "HadFeet": pp.BOOL, "Moved": pp.REAL, "Stride": pp.REAL,
                      "Stepped": pp.BOOL, "PendingSteps": pp.INT, "PendingMetres": pp.REAL, "PendingSeconds": pp.REAL, "PendingVacuum": pp.REAL,
                      "PendingCycle": pp.REAL, "PendingSwim": pp.REAL, "PendingDive": pp.REAL,
                      "PendingScooter": pp.REAL, "PendingScooterKmh": pp.INT,
                      "Whole": pp.INT, "Level": pp.INT, "LastLevel": pp.INT, "LastSpot": pp.INT,
                      "BoardCounters": STRINGS, "BoardsTableAsset": pp.BP.get_object_reference_type(u.Object.static_class()),
                      "BoardsTable": pp.NAME, "BoardsPending": pp.STRING, "BoardsNext": pp.REAL, "BoardsPoll": pp.REAL,
                      "BoardsDeadline": pp.REAL, "StartedAs": pp.STRING})
    pp.BP.set_blueprint_variable_instance_editable(bp, "Moved", True)  # (test_stats sets a hitch's move)
    medal_pop.variables(bp)  # #2877
    medal_pop.queue_function(bp)  # (ApplyBump calls QueuePop)
    score_total.variables(bp, score_widget.generated_class())  # #3252
    football_credits.variables(bp)  # #2876
    gym_pump.variables(bp)  # #3011
    place_visits.variables(bp)  # #2876
    account_sync.variables(bp)  # #3483
    component_functions(bp, save_class, contract)
    score_total.functions(bp, types.SimpleNamespace(**globals()), save_class)
    medal_pop.tick_function(bp)  # (after Grouped, for its "+n poäng")
    cat_found(bp)
    secret_found(bp, save_class)  # #2837
    football_credits.functions(bp, types.SimpleNamespace(**globals()), save_class)
    gym_pump.functions(bp, types.SimpleNamespace(**globals()), save_class)
    place_visits.functions(bp, types.SimpleNamespace(**globals()), save_class)
    account_sync.functions(bp, types.SimpleNamespace(**globals()))  # #3483
    if pp.ASSETS.does_asset_exist(LISTENER):
        component_lifecycle(bp)
    pp.compiled(bp)
    medals = contract["medals"]
    parts = [(n, part) for n, r in enumerate(contract["rows"]) for part in r.get("parts", [])]
    defaults = u.get_default_object(bp.generated_class())
    for key, value in (("MedalIds", [m["id"] for m in medals]), ("MedalNames", [m["name"] for m in medals]),
                       ("MedalUnits", [m["unit"] for m in medals]), ("MedalCounters", [m["counter"] for m in medals]),
                       ("MedalSecret", [m["secret"] for m in medals]),
                       ("MedalThresholds", [t for m in medals for t in m["thresholds"]]), ("MaxLevel", contract["maxLevel"]),
                       ("MedalBonusSums", [sum(m["bonuses"][:n]) for m in medals for n in range(contract["maxLevel"] + 1)]),  # #3160
                       ("RowLabels", [r["label"] for r in contract["rows"]]), ("RowCounters", [r["counter"] for r in contract["rows"]]),
                       ("RowFormats", [r["format"] for r in contract["rows"]]),
                       ("RowOptional", [r["optional"] for r in contract["rows"]]),
                       ("RowAddCounters", [r.get("addCounter", "") for r in contract["rows"]]),
                       ("RowSubCounters", [r.get("sub", {}).get("counter", "") for r in contract["rows"]]),
                       ("RowSubUnits", [r.get("sub", {}).get("unit", "") for r in contract["rows"]]),
                       ("RowSubOptional", [r.get("sub", {}).get("optional", False) for r in contract["rows"]]),
                       ("RowSubFactors", [r.get("sub", {}).get("factor", 1) for r in contract["rows"]]),
                       ("RowUnits", [r.get("unit", "") for r in contract["rows"]]),
                       ("RowPrefixes", [r.get("prefix", "") for r in contract["rows"]]),
                       ("RowSumParts", [r.get("sumParts", False) for r in contract["rows"]]),
                       ("RowKinds", [r.get("kinds", {}).get("prefix", "") for r in contract["rows"]]),
                       ("RowKindsSorted", [r.get("kinds", {}).get("sorted", False) for r in contract["rows"]]),
                       ("RowKindsCount", [r.get("kinds", {}).get("count", False) for r in contract["rows"]]),
                       ("PartRows", [n for n, _ in parts]), ("PartWords", [part["word"] for _, part in parts]),
                       ("PartCounters", ["|".join(part["counters"]) for _, part in parts]),
                       ("ShowerMin", float(contract["shower"]["min"])), ("ShowerNeed", float(contract["shower"]["metres"])),
                       ("RowPointsCounters", [r.get("points", {}).get("counter", "") for r in contract["rows"]]),
                       ("RowPointsUnits", [r.get("points", {}).get("unit", "") for r in contract["rows"]]),
                       *((f"RowMore{n}{field.title()}s", [(r.get("more", []) + [{}] * 3)[n - 1].get(field, "") for r in contract["rows"]])
                         for n in (1, 2, 3) for field in ("counter", "unit")),
                       ("HitchSlack", HITCH_SLACK),
                       *moves.items(), ("SwingSeats", swings), ("LastLevel", -1), ("LastSpot", -1),
                       ("Months", contract["months"]), ("CounterOf", ids),
                       ("BoardCounters", contract["boardCounters"]), ("AccountBest", contract["boardBest"]), ("BoardsNext", BOARDS_FIRST)):
        defaults.set_editor_property(key, value)
    table = ensure_asset(TABLE, u.StringTable, u.StringTableFactory())
    save(table)
    defaults.set_editor_property("BoardsTableAsset", table)
    defaults.set_editor_property("MedalSound", medal_pop.build_sound(PROJECT))  # #2877
    score_total.defaults(defaults, score)  # #3252
    gym_pump.defaults(defaults)  # #3011
    place_visits.defaults(defaults, visits)  # #2876
    defaults.set_editor_property("BoardsTable", u.StringTableLibrary.get_table_id(table))
    return bp


def build_listener():
    parent = u.load_object(None, INTERACTION)
    bp = pp.ASSETS.load_asset(LISTENER) if pp.ASSETS.does_asset_exist(LISTENER) else \
        pp.BP.create_blueprint_asset_with_parent(LISTENER, parent.generated_class())
    graph = pp.BP.find_graph(bp, "OnInteractableChanged") or pp.BP.add_function_override(bp, "OnInteractableChanged")
    if not graph:
        raise RuntimeError("Could not override OnInteractableChanged")
    editor = pp.GRAPH.get_graph_editor(graph)
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    g.branch(pp.out(entry, "IsOpen"))
    pc = g.cast(g.pure("Actor:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    stats = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)
    look = g.node_of(MAP + "Map_Find", TargetMap=g.get("CounterOf", pp.class_path(COMPONENT), stats), Key=pp.out(entry, "Id"))
    g.branch(pp.out(look, "ReturnValue"))

    def bump(chain):  # #3252: with the interactable as the thing (src/stats.js bump(key, 1, id), seen[key][id])
        chain.run(ME + "BumpThing", stats, Key=pp.out(look, "Value"), Id=pp.out(entry, "Id"))

    pawn = g.pure("Controller:K2_GetPawn", pc)
    bump(g.fork(g.branch(g.pure(SYS + "IsValid", Object=pawn)), 500))
    room = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(SHARED))
    bump(g.fork(g.branch(g.pure(SYS + "IsValid", Object=room)), 800))
    shared = pp.cast_component(g, room, SHARED)
    g.branch(g.op("Not_PreBool", A=g.get("ApplyingDoors", pp.class_path(SHARED), shared)))
    bump(g)
    pp.compiled(bp)
    return bp


def build_widget():
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())

    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def pad(widget, left, top, right, bottom):
        widget.get_editor_property("slot").set_padding(u.Margin(left, top, right, bottom))

    def text(key, parent, words, size, bold=False, live=False):
        if live:
            holder = add(u.InvalidationBox, key, parent)
            holder.set_editor_property("can_cache", False)
            parent, key = key, key + "Text"
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=INK))
        return holder if live else block

    if u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root") and \
            not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "RowScroll"):
        # (a widget tree cannot be cleared from Python: an older window is deleted first, then this builds it anew)
        raise RuntimeError("WBP_LundenStats predates the scrolling rows (#2876): delete Content/Lunden/Stats/WBP_LundenStats.uasset "
                           "and run build_stats.py again")
    if not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root"):
        add(u.CanvasPanel, "Root")
        dim = add(u.Image, "Dim", "Root")
        slot = dim.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
        slot.set_offsets(u.Margin(0, 0, 0, 0))
        dim.set_color_and_opacity(u.LinearColor(.015, .027, .04, .72))
        frame = add(u.Border, "Card", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
        slot.set_alignment(u.Vector2D(.5, .5))
        slot.set_position(u.Vector2D(0, 0))
        slot.set_auto_size(True)
        frame.set_brush_color(u.LinearColor(.96, .975, .983, 1))
        frame.set_padding(u.Margin(26, 22, 26, 22))
        add(u.VerticalBox, "Body", "Card")
        pad(text("Title", "Body", "Statistik", 27, bold=True), 0, 0, 0, 12)
        add(u.HorizontalBox, "Columns", "Body")
        # #2876: the rows scroll like the medals (the web's rows outgrow the card) and wrap a long row in a wider column
        for key, title, width in (("Rows", "Din statistik", 370), ("Medals", "Medaljer", 400)):
            size = add(u.SizeBox, key + "Size", "Columns")
            size.set_width_override(width)
            size.set_height_override(430)
            if key == "Rows":
                pad(size, 0, 0, 24, 0)
            column = key + "Column"
            add(u.VerticalBox, column, key + "Size")
            pad(text(key + "Title", column, title, 18, bold=True), 0, 0, 0, 4)
            if key == "Medals":
                pad(text("Count", column, "", 15, live=True), 0, 0, 0, 6)
                scroll = add(u.ScrollBox, "MedalScroll", column)
                scroll.get_editor_property("slot").set_size(u.SlateChildSize(1, u.SlateSizeRule.FILL))
                text("Medals", "MedalScroll", "", 14, live=True)
            else:
                scroll = add(u.ScrollBox, "RowScroll", column)
                scroll.get_editor_property("slot").set_size(u.SlateChildSize(1, u.SlateSizeRule.FILL))
                text("Rows", "RowScroll", "", 16, live=True)
                u.EditorUtilityLibrary.find_source_widget_by_name(bp, "RowsText").set_editor_property("auto_wrap_text", True)
        add(u.HorizontalBox, "Actions", "Body")
        button = add(u.Button, "CloseButton", "Actions")
        pad(button, 0, 12, 0, 0)
        text("CloseText", "CloseButton", "Stäng", 16, bold=True)

    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    for method in ("OnPreviewKeyDown", "ShowStats"):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    g, _ = pp.function(bp, "ShowStats")
    pc = g.pure(UMG + "Widget:GetOwningPlayer")
    stats = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)
    view = g.node_of(ME + "Describe", stats)
    for key in ("Rows", "Medals", "Count"):
        block = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=pp.out(view, key)))

    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventConstruct", "Construct", 0)
    button = events.get("CloseButton")
    action = next(str(c) for c in events.g.list_available_nodes([button]) if str(c).endswith("|AssignOnClicked"))
    before = {n.get_name() for n in events.g.list_all_nodes()}
    node = events.g.create_node_from_name(action, u.Vector2D(events.x, 0), [button])
    events.step(node)
    pp.link(button, pp.inp(node, "self"))
    handler, = [n for n in events.g.list_all_nodes()
                if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
    events.fork(pp.out(handler, "then"), 400).run(UMG + "Widget:RemoveFromParent")
    events.run(UMG + "Widget:SetKeyboardFocus", button)
    events.run(WME + "ShowStats")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 450)
    g.run(UMG + "Widget:RemoveFromParent")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))
    pp.compiled(bp)
    return bp


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    ids = counter_of(m)
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if contract["formatVersion"] != 2 or "boardBest" not in contract or any(len(m["thresholds"]) != contract["maxLevel"] or len(m.get("bonuses", [])) != contract["maxLevel"] for m in contract["medals"]):
        raise RuntimeError("Invalid stats contract")
    moves, swings = movement_of(m, contract), swings_of(m)
    visits = place_visits.data(m, contract)  # #2876
    score = json.loads(SCORE_CONTRACT.read_text(encoding="utf-8"))
    if score.get("formatVersion") != 1 or score.get("kind") != "lunden-score-contract":
        raise RuntimeError("Invalid score contract (run score-contract.mjs)")
    digest = hashlib.sha256(json.dumps({"ids": ids, "contract": contract, "moves": moves, "swings": swings, "score": score, "visits": visits}, sort_keys=True).encode())
    digest.update(json.dumps(gym_pump.constants(), sort_keys=True).encode())  # #3011: src/config.js GYM_PUMP
    for name in ("build_stats.py", "bestiary_store.py", "medal_pop.py", "score_total.py", "football_credits.py", "gym_pump.py", "place_visits.py", "account_sync.py"):
        digest.update(Path(__file__).with_name(name).read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    stamp = digest.hexdigest()
    paths = (SAVE, COMPONENT, LISTENER, WIDGET, medal_pop.POP, score_total.WIDGET)
    present = all(pp.ASSETS.does_asset_exist(p) for p in paths)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(COMPONENT), SPEC_TAG) if present else ""
    if stored == stamp and "--force" not in argv:
        for p in paths:
            pp.compiled(pp.ASSETS.load_asset(p))
    elif "--check" in argv:
        raise RuntimeError(f"Rebuild the statistics (stored {stored[:16]}, want {stamp[:16]})")
    else:
        for p in (INTERACTION, SHARED, STEP, REST, account_sync.SAVER):
            if not pp.ASSETS.does_asset_exist(p):
                raise RuntimeError("Missing statistics dependency " + p)
        save_class = create_save()
        pop = medal_pop.build_widget(ensure_asset)  # #2877: before the component, which holds a typed reference to it
        save(pop)
        score_widget = score_total.build_widget(ensure_asset)  # #3252: before the component, as the pop
        save(score_widget)
        bp = build_component(save_class, contract, ids, moves, swings, score, score_widget, visits)
        save(bp)
        listener = build_listener()
        widget = build_widget()
        bp = pp.ASSETS.load_asset(COMPONENT)
        if not pp.BP.find_graph(bp, "StartListener"):  # the first build: the listener did not exist yet
            component_lifecycle(bp)
        pp.compiled(bp)
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, stamp)
        for asset in (bp, listener, widget):
            save(asset)
    counts = {}
    for counter in ids.values():
        counts[counter] = counts.get(counter, 0) + 1
    u.log(f"LUNDEN_STATS_OK {len(contract['medals'])} medals {json.dumps(counts, sort_keys=True)} {stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
