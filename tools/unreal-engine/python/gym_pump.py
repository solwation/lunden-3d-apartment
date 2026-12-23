"""#3011: the outdoor gym's arm pump (src/gympump.js, GYM_PUMP in src/config.js) on BPC_LundenStats (build_stats.py).

The web keeps `stats.gymPump = { value, at }` in the player's statistics (src/stats.js growGymPump, called by main.js
`outdoorGym.onRep`). Unreal keeps it in the same per-player save, SG_LundenStats: GymPump (0 … 1) and GymPumpAt (UTC).

  PumpOf(Stats) -> Value    pumpAt: the stored value less the hours since GymPumpAt / decayHours, never below 0; a time
                            in the future grants nothing.
  GrowGymPump(Reps)         creditPump: min(1, PumpOf + Reps / repsToFull) from now, saved; the next GymPumpNow reads it.
  GymPumpNow() -> Value     pumpSampler + pumpWire: the active slot's pump in hundredths, read at most every sampleMs
                            (and again when the clock goes back), as the web samples four times a minute.
BP_LundenMirror (build_avatar_looks.py) gives GymPumpNow to the player's own figures, whose upper arms swell with it.
"""
import re
from pathlib import Path

import unreal as u

import player_parts as pp

REPO = Path(__file__).resolve().parents[3]
DATETIME = pp.BP.get_struct_type(u.DateTime.static_struct())
METHODS = ("PumpOf", "GrowGymPump", "GymPumpNow")
M, GAME = "KismetMathLibrary:", "GameplayStatics:"


def constants():
    """GYM_PUMP from src/config.js: repsToFull, decayHours, circumference, sampleMs."""
    text = (REPO / "src/config.js").read_text(encoding="utf-8")
    found = re.search(r"export const GYM_PUMP = \{([^}]*)\}", text)
    if not found:
        raise RuntimeError("src/config.js has no GYM_PUMP")
    values = {k.strip(): float(v) for k, v in (part.split(":") for part in found.group(1).split(","))}
    if set(values) != {"repsToFull", "decayHours", "circumference", "sampleMs"}:
        raise RuntimeError(f"Unexpected GYM_PUMP {values}")
    return values


def save_variables():
    return {"GymPump": pp.REAL, "GymPumpAt": DATETIME}


def variables(bp):
    pp.variables(bp, {"PumpSample": pp.REAL, "PumpNext": pp.REAL})
    pp.BP.set_blueprint_variable_instance_editable(bp, "PumpNext", True)  # (test_gym_pump resamples at once)


def defaults(default):
    default.set_editor_property("PumpNext", -1.0)


def functions(bp, bs, save_class):
    """After component_functions (Slot, LoadStats). `bs` is build_stats."""
    c = constants()
    sg = save_class.get_path_name()
    ref = pp.BP.get_object_reference_type(save_class)
    me = bs.ME

    # PumpOf(Stats) -> Value: src/gympump.js pumpAt
    g, p = pp.function(bp, "PumpOf", [("Stats", ref)], [("Value", pp.REAL)])
    hours = g.op("GetTotalHours", A=g.op("Subtract_DateTimeDateTime", A=g.op("UtcNow"), B=g.get("GymPumpAt", sg, p["Stats"])))
    kept = g.op("FMin", A=1.0, B=g.get("GymPump", sg, p["Stats"]))
    decayed = g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=kept, B=g.op("Divide_DoubleDouble", A=hours, B=c["decayHours"])))
    g.ret(Value=g.op("SelectFloat", A=0.0, B=decayed, bPickA=g.op("Less_DoubleDouble", A=hours, B=0.0)))

    # GrowGymPump(Reps): src/gympump.js creditPump (src/stats.js growGymPump)
    g, p = pp.function(bp, "GrowGymPump", [("Reps", pp.INT)])
    slot = g.node_of(me + "Slot")
    g.branch(pp.out(slot, "Valid"))
    g.branch(g.op("Greater_IntInt", A=p["Reps"], B=0))
    bs.local(g, "Stats", ref)
    bs.lset(g, "Stats", pp.out(g.node_of(me + "LoadStats"), "Stats"))
    before = g.pure(me + "PumpOf", result="Value", Stats=bs.lget(g, "Stats"))
    gain = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=p["Reps"]), B=c["repsToFull"])
    g.set("GymPump", g.op("FMin", A=1.0, B=g.op("Add_DoubleDouble", A=before, B=gain)), sg, bs.lget(g, "Stats"))
    g.set("GymPumpAt", g.op("UtcNow"), sg, bs.lget(g, "Stats"))
    g.set("PumpNext", -1.0)
    g.run(GAME + "SaveGameToSlot", SaveGameObject=bs.lget(g, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)

    # GymPumpNow() -> Value: src/gympump.js pumpSampler and pumpWire
    every = c["sampleMs"] / 1000.0
    g, _ = pp.function(bp, "GymPumpNow", outputs=[("Value", pp.REAL)])
    bs.local(g, "Now", pp.REAL, "0")
    bs.lset(g, "Now", g.pure(GAME + "GetRealTimeSeconds"))
    due = g.op("BooleanOR", A=g.op("GreaterEqual_DoubleDouble", A=bs.lget(g, "Now"), B=g.get("PumpNext")),
               B=g.op("Less_DoubleDouble", A=bs.lget(g, "Now"), B=g.op("Subtract_DoubleDouble", A=g.get("PumpNext"), B=every)))
    g.fork(g.branch(due), 500).ret(Value=g.get("PumpSample"))
    g.set("PumpNext", g.op("Add_DoubleDouble", A=bs.lget(g, "Now"), B=every))
    slot = g.node_of(me + "Slot")
    absent = g.fork(g.branch(g.op("BooleanAND", A=pp.out(slot, "Valid"),
                                  B=g.pure(GAME + "DoesSaveGameExist", SlotName=pp.out(slot, "Slot"), UserIndex=0))), 900)
    absent.set("PumpSample", 0.0)
    absent.ret(Value=0.0)
    value = g.pure(me + "PumpOf", result="Value", Stats=pp.out(g.node_of(me + "LoadStats"), "Stats"))
    clamped = g.op("FClamp", Value=value, Min=0.0, Max=1.0)
    g.set("PumpSample", g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=g.op("Multiply_DoubleDouble", A=clamped, B=100.0))), B=100.0))
    g.ret(Value=g.get("PumpSample"))
