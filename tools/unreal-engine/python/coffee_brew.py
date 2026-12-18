"""Build the coffee producer's Blueprint functions from the web's Moccamaster
and jug/cup rules. The level actor supplies the real tap, mains, hand and cups.
"""

import player_parts as pp


STATE = {
    "Water": pp.REAL,
    "BrewWater": pp.REAL,
    "Grounds": pp.INT,
    "Spent": pp.BOOL,
    "JugWater": pp.REAL,
    "JugCoffee": pp.REAL,
    "ScoopFull": pp.BOOL,
    "Brewing": pp.BOOL,
    "Elapsed": pp.REAL,
}
CONFIG = {"BrewSeconds": pp.REAL, "MaxScoops": pp.INT, "PotSharePerCup": pp.REAL}
FUNCTIONS = ("FillJug", "FillScoop", "PourWater", "AddGrounds", "ToggleBrew", "TickBrew", "FillFromBrew", "ServeCoffee")


def fill_jug(bp):
    g, inputs = pp.function(bp, "FillJug", [("TapRunning", pp.BOOL)], [("Changed", pp.BOOL)])
    stopped = g.branch(inputs["TapRunning"])
    g.fork(stopped, 450).ret(Changed=False)
    closed = g.branch(g.op("Less_DoubleDouble", A=g.get("JugWater"), B=0.98))
    g.fork(closed, 700).ret(Changed=False)
    g.set("JugCoffee", 0)
    g.set("JugWater", 1)
    g.ret(Changed=True)


def fill_scoop(bp):
    g, _ = pp.function(bp, "FillScoop", (), [("Changed", pp.BOOL)])
    already_full = g.branch(g.get("ScoopFull"))
    g.ret(Changed=False)
    fill = g.fork(already_full, 450)
    fill.set("ScoopFull", True)
    fill.ret(Changed=True)


def pour_water(bp):
    g, _ = pp.function(bp, "PourWater", (), [("Changed", pp.BOOL)])
    brewing = g.branch(g.get("Brewing"))
    g.ret(Changed=False)
    pour = g.fork(brewing, 450)
    space = pour.op("Subtract_DoubleDouble", A=1, B=pour.get("Water"))
    jug, tank = pour.get("JugWater"), pour.get("Water")
    available = pour.op("FMin", A=jug, B=space)
    enough_water = pour.op("Greater_DoubleDouble", A=jug, B=0.02)
    tank_open = pour.op("Less_DoubleDouble", A=tank, B=0.97)
    enough = pour.branch(pour.op("BooleanAND", A=enough_water, B=tank_open))
    pour.fork(enough, 850).ret(Changed=False)
    # Store the amount once before changing either vessel. Pure graph pins
    # otherwise re-evaluate against a partially changed transfer.
    pour.set("Amount", available)
    pour.set("Water", pour.op("Add_DoubleDouble", A=tank, B=pour.get("Amount")))
    pour.set("JugWater", pour.op("Subtract_DoubleDouble", A=jug, B=pour.get("Amount")))
    pour.ret(Changed=True)


def add_grounds(bp):
    g, _ = pp.function(bp, "AddGrounds", (), [("Changed", pp.BOOL)])
    allowed = g.op("BooleanAND", A=g.get("ScoopFull"), B=g.op("Not_PreBool", A=g.get("Brewing")))
    below_limit = g.op("Less_IntInt", A=g.get("Grounds"), B=g.get("MaxScoops"))
    allowed = g.op("BooleanAND", A=allowed, B=g.op("BooleanOR", A=g.get("Spent"), B=below_limit))
    blocked = g.branch(allowed)
    g.fork(blocked, 500).ret(Changed=False)
    more = g.op("Add_IntInt", A=g.get("Grounds"), B=1)
    g.set("Grounds", g.pure("KismetMathLibrary:SelectInt", A=1, B=more, bPickA=g.get("Spent")))
    g.set("Spent", False)
    g.set("ScoopFull", False)
    g.ret(Changed=True)


def toggle(bp):
    g, inputs = pp.function(bp, "ToggleBrew", [("Powered", pp.BOOL), ("JugAtHome", pp.BOOL)],
                            [("Changed", pp.BOOL)])
    stopped = g.branch(g.get("Brewing"))
    wet = g.op("Greater_DoubleDouble", A=g.get("Elapsed"), B=2.5)
    g.set("Spent", g.op("BooleanOR", A=g.get("Spent"), B=wet))
    g.set("Brewing", False)
    g.set("BrewWater", 0)
    g.ret(Changed=True)

    start = g.fork(stopped, 650)
    water = start.op("Greater_DoubleDouble", A=start.get("Water"), B=0.05)
    grounds = start.op("Greater_IntInt", A=start.get("Grounds"), B=0)
    prepare = start.op("BooleanAND", A=water, B=grounds)
    allowed = start.op("BooleanAND", A=inputs["Powered"], B=start.op("Not_PreBool", A=start.get("Spent")))
    blocked = start.branch(start.op("BooleanAND", A=allowed, B=prepare))
    start.fork(blocked, 1050).ret(Changed=False)
    start.set("Elapsed", 0)
    start.set("BrewWater", start.get("Water"))
    start.set("Brewing", True)
    away = start.branch(inputs["JugAtHome"])
    start.fork(away, 1450).ret(Changed=True)
    start.set("JugWater", 0)
    start.ret(Changed=True)


def tick(bp, path):
    g, inputs = pp.function(bp, "TickBrew", [("Delta", pp.REAL), ("Powered", pp.BOOL), ("JugAtHome", pp.BOOL)])
    g.branch(g.op("BooleanAND", A=g.get("Brewing"), B=inputs["Powered"]))
    g.set("Elapsed", g.op("Add_DoubleDouble", A=g.get("Elapsed"), B=inputs["Delta"]))
    full = g.get("BrewSeconds")
    drain = g.op("Subtract_DoubleDouble", A=full, B=1)
    fraction = g.op("Divide_DoubleDouble", A=g.get("Elapsed"), B=drain)
    left = g.op("Subtract_DoubleDouble", A=1, B=g.op("FClamp", Value=fraction, Min=0, Max=1))
    g.set("Water", g.op("Multiply_DoubleDouble", A=g.get("BrewWater"), B=left))
    g.run(path + ":FillFromBrew", AtHome=inputs["JugAtHome"])
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("Elapsed"), B=full))
    g.set("Brewing", False)
    g.set("Water", 0)
    g.set("Spent", True)
    g.set("BrewWater", 0)
    # done: it clicks off (#2643; Sound and the brew's voice come from build_coffee.py, built before these functions).
    # As the web's update() drops this.sound without stop(), the voice plays its own fall to the end: let go, no fade.
    g.run(path + ":Sound", Sound=g.get("ClickSound"), Label="click-done", At=g.get("MachineSpot"))
    g.set("BrewOn", False)
    g.step(g.g.add_set_member_variable_node("BrewVoice"))
    g.run(path + ":CountStat", Key="brews", Amount=1)  # coffee.js done: this.onBrewed() -> main.js bump('brews') (#2876)


def fill_from_brew(bp):
    g, inputs = pp.function(bp, "FillFromBrew", [("AtHome", pp.BOOL)])
    g.branch(inputs["AtHome"])
    produced = g.op("Subtract_DoubleDouble", A=g.get("Elapsed"), B=2.5)
    duration = g.op("Subtract_DoubleDouble", A=g.get("BrewSeconds"), B=3)
    fill = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=produced, B=duration), Min=0, Max=1)
    g.set("JugCoffee", g.op("FMax", A=g.get("JugCoffee"), B=fill))


def serve(bp):
    g, inputs = pp.function(bp, "ServeCoffee", [("CupFill", pp.REAL)], [("Fill", pp.REAL), ("Changed", pp.BOOL)])
    cup_fill = inputs["CupFill"]
    share = g.get("PotSharePerCup")
    want = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=1, B=cup_fill), B=share)
    amount = g.op("FMin", A=want, B=g.get("JugCoffee"))
    too_little = g.branch(g.op("GreaterEqual_DoubleDouble", A=amount, B=0.01))
    g.fork(too_little, 450).ret(Fill=cup_fill, Changed=False)
    g.set("Amount", amount)
    g.set("JugCoffee", g.op("Subtract_DoubleDouble", A=g.get("JugCoffee"), B=g.get("Amount")))
    poured = g.op("Divide_DoubleDouble", A=g.get("Amount"), B=share)
    g.ret(Fill=g.op("Add_DoubleDouble", A=cup_fill, B=poured), Changed=True)


def build(bp):
    pp.variables(bp, {**STATE, **CONFIG, "Amount": pp.REAL})
    pp.BP.compile_blueprint(bp)
    for build_function in (fill_jug, fill_scoop, pour_water, add_grounds, toggle, fill_from_brew, serve):
        build_function(bp)
    tick(bp, bp.generated_class().get_path_name())
