"""#2913: milk from the carton in the hand into a coffee cup for BP_LundenCoffee (build_coffee.py), as on the web.

The web (read from its sources here, never typed in by hand where a number has a name):
  * src/cups.js `Cup.pourFrom`: a held drink that DRINKS.pour.cup lets in pours `pourAmount('cup', kind, fill)`, at most
    what is left in the milk carton (its ml / DRINKS.ml.cup); the carton loses what went in. Only into a cup that stands
    out (`pourable`: state 'placed'); a cup it cannot take more of says `blockedText` "Koppen är full".
  * src/drinks.js `pourAmount`: into an empty cup (fill < 0.01) DRINKS.pour.cup.milk.empty (a cup of milk), else a splash
    of `add` on top; never over full, nothing under 0.005.
  * src/drinks.js `Contents.color`: each part weighted by its amount x its `tint`, mixed in sRGB; with coffee in the cup
    milk takes its `withCoffee` colour (café au lait). The cup's coffee disc shows the mix (Cup.show).
  * src/cups.js `Cup.use`: a sip drinks every part in proportion; only its coffee share counts as coffee (Kaffeturbo).
  * src/cups.js `updateSteam`/`steamLevel`: milk in cools the coffee by CUP_STEAM.milk x its share; the steam is weaker by
    the coffee's share (coffee_steam.py builds that part from CupMilk).
In Unreal each cup keeps two numbers: CupAmounts (the fill, as before #2913) and CupMilk (the milk part of it); coffee is
the rest. The mix's linear colour comes from a table baked here with the web's own formula (MILK_STEPS steps of the milk's
share, interpolated), written to a dynamic instance of the coffee disc's own material (BaseColorFactor). The disc sits at
Cup.show's height for the fill. A pour lands at once (the web's pour runs over DRINKS.secs).

Plain `python3 coffee_milk.py` checks that the transcribed web bodies are unchanged (no editor needed).
"""
import hashlib
import json
from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[3]
FUNCTIONS = ("ShowCup", "PourMilk")
MILK_STEPS = 40  # entries of the colour table over the milk's share 0..1 (interpolated between them)
TRANSCRIBED = {
    "src/drinks.js pourAmount": "6e366d6a879541ee2c5cdc97268da828968217269f0f1b2b7746622d71aa8e4e",
    "src/drinks.js Contents.color": "bf332b6ca454216febe6de0e166d4421162272188e9b31c491f9267adf8eff92",
    "src/cups.js pourFrom": "195b3a63123933b802c5762ecb1a951f0e14efb8b505951ec26837c8b8f68478",
    "src/cups.js use": "7c9c36c8c8b468a79742abf4657267b637a14a5bccc420df7738dc1d1ee3cc6c",
    "src/cups.js blockedText": "286a1f8d2427c0eb702f2e63bf36855154fec2cac3b8e8c3f8a79b46c0f50677",
}


def _read(rel):
    return (REPO / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def _body(text, start, end, what):
    i = text.find(start)
    j = text.find(end, i + len(start)) if i >= 0 else -1
    if i < 0 or j < 0:
        raise RuntimeError(f"coffee_milk: {what} not found in the web source")
    return text[i:j + len(end)]


def bodies():
    cups, drinks = _read("src/cups.js"), _read("src/drinks.js")
    return {
        "src/drinks.js pourAmount": _body(drinks, "export function pourAmount(", "\n}\n", "pourAmount"),
        "src/drinks.js Contents.color": _body(drinks, "  color(out = new THREE.Color()) {", "\n  }\n", "Contents.color"),
        "src/cups.js pourFrom": _body(cups, "  pourFrom(src) {", "\n  }\n", "Cup.pourFrom"),
        "src/cups.js use": _body(cups, "  use() {", "\n  }\n", "Cup.use"),
        "src/cups.js blockedText": _body(cups, "    return this.pourable ? '", ";\n", "Cup.blockedText"),
    }


def digests():
    return {name: hashlib.sha256(text.encode()).hexdigest() for name, text in bodies().items()}


def stale():
    have = digests()
    return [name for name, want in TRANSCRIBED.items() if have[name] != want]


def _hex(text, pattern, what):
    found = re.search(pattern, text)
    if not found:
        raise RuntimeError("coffee_milk: " + what + " not found in src/config.js")
    return found.group(1)


def config():
    """DRINKS.milk / DRINKS.coffee / DRINKS.pour.cup.milk / DRINKS.ml.cup and COFFEE.color from src/config.js."""
    text = _read("src/config.js")
    drinks = _body(text, "export const DRINKS = {", "\n};\n", "DRINKS")
    milk = _hex(drinks, r"\n  milk: (\{[^}]*\})", "DRINKS.milk")
    coffee = _hex(drinks, r"\n  coffee: (\{[^}]*\})", "DRINKS.coffee")
    pour = _hex(drinks, r"cup: \{ milk: (\{[^}]*\})", "DRINKS.pour.cup.milk")
    ml = _hex(drinks, r"\bml: \{[^}]*?\bcup: ([\d.]+)", "DRINKS.ml.cup")
    coffee_colour = int(_hex(text, r"export const COFFEE = \{ color: 0x([0-9a-fA-F]{6})", "COFFEE.color"), 16)
    field = lambda row, name: _hex(row, r"\b" + name + r": (0x[0-9a-fA-F]{6}|[\d.]+)", name)  # noqa: E731
    pours = {k: float(v) for k, v in re.findall(r"(\w+): ([\d.]+)", pour)}
    if "COFFEE.color" not in coffee or set(pours) != {"empty", "add"}:
        raise RuntimeError("coffee_milk: DRINKS.coffee no longer takes COFFEE.color, or the cup's milk pour changed shape")
    blocked = bodies()["src/cups.js blockedText"]
    full = re.search(r"this\.pourable \? '([^']+)'", blocked)
    if not full:
        raise RuntimeError("coffee_milk: Cup.blockedText's full text not found")
    return {"milk": int(field(milk, "color"), 16), "withCoffee": int(field(milk, "withCoffee"), 16),
            "milkTint": float(field(milk, "tint")), "coffee": coffee_colour, "coffeeTint": float(field(coffee, "tint")),
            "empty": pours["empty"], "add": pours["add"], "cupMl": float(ml), "fullText": full.group(1)}


def srgb_to_linear(c):
    """three.js SRGBToLinear."""
    return c * 0.0773993808 if c < 0.04045 else (c * 0.9478672986 + 0.0521327014) ** 2.4


def _srgb(hex_):
    return [((hex_ >> s) & 255) / 255 for s in (16, 8, 0)]


def mix(coffee, milk, c=None, with_coffee=None):
    """Contents.color for `coffee` and `milk` (amounts): the linear RGB of the mix (None when empty). `with_coffee`: whether
    milk takes its café au lait colour (default: the web's `has('coffee')`, over 0.005)."""
    c = c or config()
    with_coffee = coffee > 0.005 if with_coffee is None else with_coffee
    parts = []
    if coffee > 0:
        parts.append((coffee * c["coffeeTint"], c["coffee"]))
    if milk > 0:
        parts.append((milk * c["milkTint"], c["withCoffee"] if with_coffee else c["milk"]))
    w = sum(p[0] for p in parts)
    if w <= 0:
        return None
    rgb = [sum(p[0] * _srgb(p[1])[k] for p in parts) / w for k in range(3)]
    return [srgb_to_linear(v) for v in rgb]


def table(c=None):
    """MILK_STEPS + 1 linear colours over the milk's share of the cup (0 = black coffee, 1 = all milk with coffee in)."""
    c = c or config()
    return [mix(1 - k / MILK_STEPS, k / MILK_STEPS, c, with_coffee=True) for k in range(MILK_STEPS + 1)]


def spec():
    """Everything the builder bakes in: part of BP_LundenCoffee's signature."""
    c = config()
    return {**c, "steps": MILK_STEPS, "table": [[round(v, 6) for v in rgb] for rgb in table(c)],
            "pure": [round(v, 6) for v in mix(0, 1, c)]}


# Unreal: Blueprint graphs ---------------------------------------------------------------------------------------------

def variables(pp, u):
    colour = pp.BP.get_struct_type(u.LinearColor.static_struct())
    return {"CupMilk": pp.array(pp.REAL), "CupLooks": pp.array(pp.BP.get_object_reference_type(u.MaterialInstanceDynamic)),
            "CupLiquidAtFull": pp.array(pp.VEC), "MilkColours": pp.array(colour), "PureMilk": colour,
            "MilkEmpty": pp.REAL, "MilkAdd": pp.REAL, "CupMl": pp.REAL, "MilkPours": pp.INT, "SurfaceSpan": pp.REAL}


def defaults(u, steam_span):
    """The values build_level gives the kitchen actor (per cup arrays are sized there)."""
    s = spec()
    lin = lambda rgb: u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0)  # noqa: E731
    return {"MilkColours": [lin(rgb) for rgb in s["table"]], "PureMilk": lin(s["pure"]), "MilkEmpty": s["empty"],
            "MilkAdd": s["add"], "CupMl": s["cupMl"], "SurfaceSpan": steam_span}


def build(bp, pp, u, local, me):
    """ShowCup(Index): the cup's coffee disc (shown, its level, the mix's colour). PourMilk(Hit, MilkMl) -> Cup, Poured, Full:
    Cup.pourFrom for the milk carton (BP_LundenDrinks.UseDrinks deducts Poured ml and refuses)."""
    me += ":"
    g, p = pp.function(bp, "ShowCup", [("Index", pp.INT)])
    i = p["Index"]
    liquid = g.item(g.get("CupLiquids"), i)
    fill = local(g, "ShowFill", pp.REAL, g.item(g.get("CupAmounts"), i))
    milk = local(g, "ShowMilk", pp.REAL, g.op("FClamp", Value=g.item(g.get("CupMilk"), i), Min=0, Max=fill))
    g.run("Actor:SetActorHiddenInGame", target=liquid, bNewHidden=g.op("LessEqual_DoubleDouble", A=fill, B=0.01))
    g.run(me + "RefreshCupRing", Index=i, Fill=fill)
    # Cup.show: the disc at 0.006 + (CUPS.h - 0.02) x fill over the base; the export placed it at fill 1
    drop = g.op("Multiply_DoubleDouble", A=g.get("SurfaceSpan"), B=g.op("Subtract_DoubleDouble", A=1, B=g.op("FMin", A=1, B=fill)))
    g.run("Actor:K2_SetActorRelativeLocation", target=liquid, NewRelativeLocation=g.op(
        "Subtract_VectorVector", A=g.item(g.get("CupLiquidAtFull"), i), B=g.op("MakeVector", X=0, Y=0, Z=drop)),
        bSweep=False, bTeleport=True)
    g.branch(g.op("Less_IntInt", A=i, B=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("CupLooks"))))
    look = g.item(g.get("CupLooks"), i)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=look))
    # Contents.color: the milk's share into the table (coffee in the cup), or all milk (no coffee: its own colour)
    coffee = g.op("Subtract_DoubleDouble", A=fill, B=milk)
    share = g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble", A=milk, B=g.op("FMax", A=fill, B=0.001)),
                 B=float(MILK_STEPS))
    low = local(g, "ShowLow", pp.INT, g.op("Clamp", Value=g.op("FFloor", A=share), Min=0, Max=MILK_STEPS - 1))
    mixed = g.op("LinearColorLerp", A=g.item(g.get("MilkColours"), low),
                 B=g.item(g.get("MilkColours"), g.op("Add_IntInt", A=low, B=1)),
                 Alpha=g.op("FClamp", Value=g.op("Subtract_DoubleDouble", A=share, B=g.op("Conv_IntToDouble", InInt=low)),
                            Min=0, Max=1))
    colour = g.op("SelectColor", A=g.get("PureMilk"), B=mixed, bPickA=g.op(
        "BooleanAND", A=g.op("LessEqual_DoubleDouble", A=coffee, B=0.005), B=g.op("Greater_DoubleDouble", A=milk, B=0.005)))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=look, ParameterName="BaseColorFactor", Value=colour)

    g, p = pp.function(bp, "PourMilk", [("Hit", pp.BP.get_object_reference_type(u.Actor)), ("MilkMl", pp.REAL)],
                       [("Cup", pp.INT), ("Poured", pp.REAL), ("Full", pp.BOOL)])
    g.set("FoundCup", -1)
    box, index, done = g.loop(g.get("CupBoxes"))
    g.branch(g.op("EqualEqual_ObjectObject", A=p["Hit"], B=box))
    g.set("FoundCup", index)
    g = g.fork(done, 400)
    k = g.get("FoundCup")
    none = g.branch(g.op("GreaterEqual_IntInt", A=k, B=0))
    # Cup.pourable: only a cup that stands out (not in the cabinet, at its home)
    cup = g.pure("Actor:GetAttachParentActor", target=g.item(g.get("CupBoxes"), k))
    home = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=cup),
                                            V2=g.item(g.get("CupHomes"), k)), B=1)
    stored = g.branch(g.op("Not_PreBool", A=home))
    dry = g.branch(g.op("Greater_DoubleDouble", A=p["MilkMl"], B=0.5))  # Milk.drink: null once empty
    # pourAmount('cup', 'milk', fill): an empty cup gets `empty`, else a splash of `add`, never over full
    fill = local(g, "PourFill", pp.REAL, g.item(g.get("CupAmounts"), k))
    to = g.op("SelectFloat", A=g.get("MilkEmpty"), B=g.op("Add_DoubleDouble", A=fill, B=g.get("MilkAdd")),
              bPickA=g.op("Less_DoubleDouble", A=fill, B=0.01))
    room = local(g, "PourRoom", pp.REAL, g.op("Subtract_DoubleDouble", A=g.op("FMin", A=1, B=to), B=fill))
    full = g.branch(g.op("Greater_DoubleDouble", A=room, B=0.005))
    # (the carton: what is left in it, #382)
    got = local(g, "PourGot", pp.REAL, g.op("FMin", A=room, B=g.op("Divide_DoubleDouble", A=p["MilkMl"], B=g.get("CupMl"))))
    milk = local(g, "PourMilkWas", pp.REAL, g.item(g.get("CupMilk"), k))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupAmounts"), Index=k,
          Item=g.op("Add_DoubleDouble", A=fill, B=got), bSizeToFit=False)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupMilk"), Index=k,
          Item=g.op("Add_DoubleDouble", A=milk, B=got), bSizeToFit=False)
    g.set("MilkPours", g.op("Add_IntInt", A=g.get("MilkPours"), B=1))
    g.run(me + "Sound", Sound=g.get("PourSound"), Label="pour-milk", At=g.pure("Actor:K2_GetActorLocation", target=cup))
    g.run(me + "ShowCup", Index=k)
    g.run(me + "SaveCoffee")
    g.ret(Cup=k, Poured=g.op("Multiply_DoubleDouble", A=got, B=g.get("CupMl")), Full=False)
    g.fork(full, 900).ret(Cup=k, Poured=0.0, Full=True)
    g.fork(dry, 1050).ret(Cup=k, Poured=0.0, Full=False)
    g.fork(stored, 1200).ret(Cup=-1, Poured=0.0, Full=False)
    g.fork(none, 1350).ret(Cup=-1, Poured=0.0, Full=False)


if __name__ == "__main__":
    if "--print" in sys.argv:
        print(json.dumps(digests(), indent=1))
    bad = stale()
    if bad:
        print("LUNDEN_COFFEE_MILK_STALE " + ", ".join(bad))
        sys.exit(1)
    print("LUNDEN_COFFEE_MILK_OK " + json.dumps({k: v for k, v in spec().items() if k != "table"}, sort_keys=True))
