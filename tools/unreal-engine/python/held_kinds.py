"""#2348: the web's held category (src/heldcategory.js `hi`) of every thing BPC_LundenHand can hold, by its carry id.

The web decides by the held object's class or its item type's tags; Unreal's hand knows only the id (ItemTags), so this
table says the same per id family. build_network.py writes it into BPC_LundenNetwork.HeldKinds (HeldState). Weapons and
the ball travel as `h` and have no category; the flashlight is read from the hand itself (lit or not). Fruit goes by the
web's name in the export's carry items. An id no rule knows is the web's fallback, 'box'.
#2355: a caught fish (river_fishing_kept_<n>) is 'fish' and a shark fin (river_fishing_fin_<n>, river_fishing_fin.py) is
'sharkfin' (src/heldcategory.js isCaughtFish / isSharkFin), so other players see them in the hand.
#3383: Pingping (furn_pingping, handPose 'hug') is 'plush': other players see a soft toy in both arms.
"""

# (prefix, category); the first match wins. '' = nothing on `hi`.
RULES = (
    ("furn_basketball_", ""), ("furn_nerf_blaster_", ""), ("furn_wand_", ""), ("furn_saber", ""), ("furn_bow", ""),
    ("furn_rifle", ""), ("furn_flashlight", ""),
    ("furn_remote_", "remote"), ("furn_book_", "book"), ("furn_watering_can", "tool"), ("furn_vacuum_", "tool"),
    ("furn_dishcloth", "tool"), ("furn_screwdriver_", "tool"), ("furn_binoculars", "binoculars"), ("furn_freezer_fries", "fries"),
    ("furn_fridge_chicken", "chicken"), ("furn_chickenpiece_", "drumstick"), ("furn_popcorn_", "popcorn"), ("furn_fridge_beer_", "bottle"), ("furn_harpoon", "harpoon"),
    ("furn_spray_", "spray"), ("furn_pingping", "plush"),  # #3383: src/heldcategory.js handPose 'hug' -> 'plush'
    ("furn_life_plates_", "plate"), ("furn_life_glasses_", "cup"), ("furn_life_utensils_", "tool"),
    ("furn_life_fridge_0", "food"), ("furn_life_fridge_1", "food"), ("furn_life_laundryBasket_", "bag"),
    ("furn_life_", "box"),  # (packages, the cutting board, jacket and shoes: no category of their own on the web)
    ("coffee-jug", "bottle"), ("coffee-scoop", "tool"), ("coffee-cup-", "cup"), ("kitchen-pan", "pan"),
    ("kitchen-fish-finger", "fishfinger"), ("kitchen-milk", "bottle"), ("kitchen-fries", "fries"),
    ("kitchen-raw-egg", "food"), ("kitchen-egg", "food"), ("kitchen-sausage-", "food"), ("kitchen-bun-", "food"),
    ("kitchen-billys-", "food"), ("kitchen-pirog-", "food"), ("river_fishing_kept_", "fish"),
    ("river_fishing_fin_", "sharkfin"), ("waste-bag-", "bag"),
)
FRUIT = {"äpplet": "food", "apelsinen": "orange", "clementinen": "orange", "päronet": "pear", "bananen": "banana"}


def kind(ident, name=None):
    if ident.startswith("furn_fruit_"):
        return FRUIT.get(name, "food")
    return next((category for prefix, category in RULES if ident.startswith(prefix)), "box")


def rules(measurements):
    """The (prefix, category) chain for build_network.py's graph, first match wins: the export's fruit by name, then RULES."""
    fruit = [(i["id"], kind(i["id"], i["name"])) for i in measurements["interaction"]["carry"]["items"]
             if i["id"].startswith("furn_fruit_")]
    return tuple(fruit) + RULES
