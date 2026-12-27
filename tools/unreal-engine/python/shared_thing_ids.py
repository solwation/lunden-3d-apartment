"""#2616: the room ids (src/thingsync.js THING_SYNC groups) of the loose things the Windows hand can carry.

The ids follow src/main.js's thingShare.register calls, while the hand knows each thing by the exporter's node id
(measurements.json interaction.carry.items). Things the web shares another way stay local: the watering can is a
life item (src/lifeshare.js). #2775: the coffee cups and the jug are main.js's `u<i>` (cups.cups: the first CUPS.n are the
cabinet's, coffee-cup-1 ... -N) and `j0`; the scoop is not shared on the web either.
#2341: some life items (src/items.js instances shared by src/lifeshare.js `li` batches, not thingShare) are carry items too,
named by their stock place (`furn_life_<store>_<slot>`). The launcher shows the room's instance whose home is that place as
the thing `z<i>` (unreal/Launcher/SharedLife.cs Items, the same table) and turns the hand's take / put / home into `li`
records, so the game shares them as any other thing. Their contents (slices left, what lies on the board) stay local.
"""
import json
from pathlib import Path
import re

CONTRACT = Path(__file__).resolve().parents[1] / "shared-things-contract.json"  # #3343 (shared-things-contract.mjs)

RULES = (
    (r"furn_remote_.*", lambda m: "e0"),            # main.js thingShare.register('e0', remote)
    (r"furn_basketball_.*", lambda m: "o0"),        # thingShare.register('o0', ball)
    (r"furn_flashlight_l1007", lambda m: "f0"),     # ['f', [toys.flashlight]]
    (r"furn_fruit_(\d+)", lambda m: f"q{m[1]}"),    # fruit.fruit.forEach((f, i) => register(`q${i}`)); slot = index
    (r"furn_popcorn_(\d+)", lambda m: f"m{m[1]}"),  # #2352: popcornTubs.forEach((t, i) => register(`m${i}`))
    (r"coffee-cup-(\d+)", lambda m: f"u{int(m[1]) - 1}"),  # #2775: cups.cups.forEach((c, i) => register(`u${i}`, c, cupShare))
    (r"coffee-jug", lambda m: "j0"),                     # #2775: thingShare.register('j0', cups.jug, …)
    (r"furn_fridge_chicken", lambda m: "i0"),       # #2341: if (chicken) thingShare.register('i0', chicken, …)
    (r"furn_freezer_fries", lambda m: "g0"),        # #2341: thingShare.register('g0', fries.bag, …)
    # #2341: register(`y${fries.bunches.indexOf(b)}`): a FriesBunch by its index in the pool; Unreal's servings by slot
    # (fryer_fries.bunch_ids: kitchen-fries-bunch, kitchen-fries-bunch-2 … -9)
    (r"kitchen-fries-bunch(?:-(\d+))?", lambda m: f"y{int(m[1] or 1) - 1}"),
    # #3343: the weapons and tools (main.js #1975: for (const [g, list] of [['s', [saber]], ['b', toys.blasters], ['w', toys.wands],
    # …, ['a', [bow]], ['h', [harpoon]], ['k', [binoculars]], ['c', elCabinet.cans]]) list.forEach((it, i) => register(`${g}${i}`)))
    (r"furn_saber", lambda m: "s0"),                    # saber-contract.json (saber_hand.items)
    (r"furn_nerf_blaster_(\d+)", lambda m: f"b{m[1]}"),  # export-nerf.js NERF_IDS: toys.js blasters [0, 1, 2]
    (r"furn_wand_(\d+)", lambda m: f"w{m[1]}"),         # export-home-things.js: new Wand(…, i) for i of [0, 1, 2]
    (r"furn_bow", lambda m: "a0"),
    (r"furn_harpoon", lambda m: "h0"),                  # harpoon-contract.json (harpoon_hand.items)
    (r"furn_binoculars", lambda m: "k0"),
    (r"furn_spray_(\d+)", lambda m: f"c{m[1]}"),        # spray-contract.mjs: SPRAY.cans order = elCabinet.cans (spray_hand.items)
    # the rifle is one of world.things (#1976 register(`t${i}`)): shared-things-contract.json `rifle` (thing_ids), and so are
    # the secretary's trinkets (#3352: `secretary`, export id -> t<index>)
)
LIFE = {  # #2341: export id -> the launcher's wire id (SharedLife.Items, in this order)
    "furn_life_boardRack_0": "z0",  # the cutting board (LIFE_TOOLS.stock ['board', 'boardRack', 0])
    "furn_life_pantry_0": "z1",  # the bread bag (LIFE_FOOD.stock ['breadBag', 'pantry', 0])
    "furn_life_pantry_1": "z2",  # the hot-dog buns (['bunBag', 'pantry', 1])
    "furn_life_fridge_11": "z3",  # the sausage pack (['sausagePack', 'fridge', 11])
}
MAX = {"s": 4, "b": 8, "w": 8, "a": 1, "h": 1, "k": 2, "c": 12, "e": 2, "o": 2, "f": 4, "q": 16, "m": 16, "u": 24, "j": 1, "i": 1, "t": 160, "g": 1, "y": 24, "z": len(LIFE)}  # src/config.js THING_SYNC.max for these groups


def living_ids(measurements):
    """#2341: {export id: 't<i>'} for the living room's glasses and bottles: main.js things.forEach((it, i) =>
    thingShare.register(`t${i}`, …)) by their index in world.things, which export-drinks.js writes as `thing`."""
    drinks = measurements.get("interaction", {}).get("drinks") or {}
    return {row["id"]: f"t{row['thing']}" for row in drinks.get("living", []) + drinks.get("bottles", [])
            if isinstance(row.get("thing"), int) and row["thing"] >= 0}


def thing_ids(measurements):
    """{export id: room id} for every carry item that the web shares as a thing."""
    found = {}
    living = living_ids(measurements)
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    rifle = contract["rifle"]  # #3343: the rifle is t<its index in world.things>
    living[rifle["id"]] = f"t{rifle['thing']}"
    living.update(contract.get("secretary", {}))  # #3352: the secretary's trinkets and the owl and cactus on its top, t<index>
    for item in measurements["interaction"]["carry"]["items"]:
        for pattern, wire in RULES + ((r".*", lambda m: LIFE.get(m[0]) or living.get(m[0])),):
            m = re.fullmatch(pattern, item["id"])
            if m and wire(m):
                room = wire(m)
                if int(room[1:]) >= MAX[room[0]] or room in found.values():
                    raise ValueError(f"Invalid or duplicate room thing {room!r} for {item['id']!r}")
                found[item["id"]] = room
                break
    return found
