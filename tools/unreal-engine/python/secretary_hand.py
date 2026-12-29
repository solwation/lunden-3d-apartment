"""#2837: the secretary's hidden little drawer in BPC_LundenHand (src/secret.js SecretDrawer, src/furniture.js secretary).

The export (export-secretary.js) gives the drawer a storage row and a store with one riding slot per possible find, every
find a carry thing at its home in that slot (`needsOpen`: taken only while the drawer is open), and the rules as
`interaction.secretary.drawer` (the finds' carry ids, keys, names, weights and rare flags, the first one shown, `keep`).
DrawerWatch() (a 0.1 s timer, *assumption*) adds SecretDrawer:
  - at home (in its own slot) only the current find shows; the others are hidden and their grab boxes take no trace. A
    find put back into its slot that is not the current one goes out of sight (SecretDrawer goHome);
  - each time the drawer opens (shut -> open), a new find is drawn by weight from those at home, never the current one
    (pick, reveal), and shown; src/stats.js secretFound counts it (BPC_LundenStats.SecretFound) and its badge line says
    what it was ("(ny!)" the first time); a rare one plings (sfx.pling(where, 1.3): the task's pling, 1.2, played 1.3/1.2
    higher);
  - the first find shown is SECRET.items' first (the web's star);
  - at most `keep` (SECRET.keep) finds lie elsewhere, put down outside their slots: one more sends the one left out longest
    back to its slot (BPC_LundenHand.SendHome), where it goes out of sight unless it is the current find (SecretDrawer
    leftOut, #3354). DrawerKeepOut keeps that order; a find taken back into the hand leaves it.
"""
import unreal as u

import player_parts as pp
import hand_inventory as inventory
import hand_stores
import say_hud  # noqa: F401  (Say(Text) is built by build_hand.py)

STATS = "/Game/Lunden/Stats/BPC_LundenStats"
PLING = "/Game/Lunden/Generated/Tasks/Audio/SW_LundenTaskPling"  # tasks_audio.py: sfx.pling at 1.2
PLING_PITCH = 1.3 / 1.2  # src/secret.js reveal: sfx.pling(next.where(), 1.3)
EVERY = 0.1  # s between looks (*assumption*)
ACTOR = inventory.ACTOR
VARIABLES = {"DrawerItems": pp.array(pp.INT), "DrawerKeys": pp.array(pp.STRING), "DrawerNames": pp.array(pp.STRING),
             "DrawerWeights": pp.array(pp.REAL), "DrawerRare": pp.array(pp.BOOL), "DrawerFirst": pp.INT, "DrawerSlot": pp.INT,
             "DrawerThings": pp.array(ACTOR), "DrawerBoxes": pp.array(ACTOR), "DrawerReady": pp.BOOL, "DrawerCurrent": pp.INT,
             "DrawerWasOpen": pp.BOOL, "DrawerTotal": pp.REAL, "DrawerRoll": pp.REAL, "DrawerPicked": pp.INT,
             "DrawerPling": pp.BP.get_object_reference_type(u.SoundBase.static_class()), "DrawerFinds": pp.INT,
             "DrawerPlings": pp.INT, "DrawerLastSaid": pp.STRING, "DrawerKeep": pp.INT, "DrawerOut": pp.array(pp.INT),
             "DrawerOldest": pp.INT}
FUNCTIONS = ("DrawerCache", "DrawerHome", "DrawerShow", "DrawerPick", "DrawerReveal", "DrawerKeepOut", "DrawerWatch")


def present(m):
    return bool(m["interaction"].get("secretary", {}).get("drawer"))


def defaults(d, carry, row):
    ids = [i["id"] for i in carry["items"]]
    finds = row["finds"]
    for name, v in {"DrawerItems": [ids.index(f["id"]) for f in finds], "DrawerKeys": [f["key"] for f in finds],
                    "DrawerNames": [f["name"] for f in finds], "DrawerWeights": [float(f["weight"]) for f in finds],
                    "DrawerRare": [bool(f.get("rare")) for f in finds], "DrawerFirst": int(row["first"]), "DrawerSlot": -1,
                    "DrawerKeep": int(row["keep"]), "DrawerOut": [], "DrawerOldest": -1,
                    "DrawerReady": False, "DrawerCurrent": -1, "DrawerWasOpen": False, "DrawerFinds": 0, "DrawerPlings": 0,
                    "DrawerPling": u.EditorAssetLibrary.load_asset(PLING)}.items():
        d.set_editor_property(name, v)


def both(g, a, b):
    return g.op("BooleanAND", A=a, B=b)


def step(chain):
    seq = chain.named("Utilities|FlowControl|Sequence")
    chain.step(seq, exec_out="then_1")
    return chain.fork(pp.out(seq, "then_0"), chain.y + 400)


def build(bp, me):
    pp.variables(bp, VARIABLES)
    sc = pp.class_path(STATS)

    # DrawerCache(): the finds' things and grab boxes (the carry tag's box, its parent the thing), the drawer's slot
    g, _ = pp.function(bp, "DrawerCache")
    item, _, done = g.loop(g.get("DrawerItems"))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors",
                   Tag=inventory.item_tag(g, g.item(g.get("ItemTags"), item)))
    box = g.item(boxes, 0)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("DrawerBoxes"), NewItem=box)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("DrawerThings"), NewItem=g.pure("Actor:GetAttachParentActor", target=box))
    g = g.fork(done, 400)
    g.set("DrawerSlot", g.item(g.get("ItemHomeSlots"), g.item(g.get("DrawerItems"), 0)))
    g.set("DrawerCurrent", g.get("DrawerFirst"))
    g.set("DrawerWasOpen", g.pure(me + ":FrontOpen", result="Open", Slot=g.get("DrawerSlot")))
    g.set("DrawerReady", True)

    # DrawerHome(Find) -> Home: the find lies in its own slot (not in the hand, not in a pocket, not put down elsewhere)
    g, p = pp.function(bp, "DrawerHome", [("Find", pp.INT)], [("Home", pp.BOOL)], pure=True)
    item = g.item(g.get("DrawerItems"), p["Find"])
    g.ret(Home=both(g, both(g, g.op("EqualEqual_IntInt", A=g.item(g.get("ItemPlaces"), item), B=g.item(g.get("ItemHomeSlots"), item)),
                            g.op("NotEqual_IntInt", A=item, B=g.get("Held"))),
                    g.op("Not_PreBool", A=g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("SlotItems"), ItemToFind=item))))

    # DrawerShow(): at home only the current find shows (SecretDrawer.show / goHome)
    g, _ = pp.function(bp, "DrawerShow")
    thing, j, _ = g.loop(g.get("DrawerThings"))
    g.branch(g.pure(me + ":DrawerHome", result="Home", Find=j))
    box = g.item(g.get("DrawerBoxes"), j)
    g.run(me + ":SetCarryHidden", Thing=thing, GrabBox=box,
          Hidden=g.op("NotEqual_IntInt", A=j, B=g.get("DrawerCurrent")))
    # #3409: the watch repeats while the drawer is masked. Match the
    # effective visibility from SetCarryHidden, including the menu setting.
    g.run("Actor:SetActorEnableCollision", target=box,
          bNewActorEnableCollision=g.op("Not_PreBool", A=g.get("bHidden", "/Script/Engine.Actor", thing)))

    # DrawerPick() -> Find: a weighted draw among the finds at home, never the current one (SecretDrawer.pick)
    g, _ = pp.function(bp, "DrawerPick", [], [("Find", pp.INT)])
    g.set("DrawerTotal", 0.0)
    g.set("DrawerPicked", -1)

    def candidate(c, j):
        return both(c, c.op("NotEqual_IntInt", A=j, B=c.get("DrawerCurrent")), c.pure(me + ":DrawerHome", result="Home", Find=j))

    weight, j, summed = g.loop(g.get("DrawerWeights"))
    g.branch(candidate(g, j))
    g.set("DrawerTotal", g.op("Add_DoubleDouble", A=g.get("DrawerTotal"), B=weight))
    g = g.fork(summed, g.y + 300)
    g.set("DrawerRoll", g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"), B=g.get("DrawerTotal")))
    weight, j, drawn = g.loop(g.get("DrawerWeights"))
    g.branch(both(g, candidate(g, j), g.op("Less_IntInt", A=g.get("DrawerPicked"), B=0)))
    g.set("DrawerRoll", g.op("Subtract_DoubleDouble", A=g.get("DrawerRoll"), B=weight))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("DrawerRoll"), B=0.0))
    g.set("DrawerPicked", j)
    g.fork(drawn, g.y + 300).ret(Find=g.get("DrawerPicked"))

    # DrawerReveal(): the drawer was just opened: a new find, counted (secretFound), its badge line, a rare one's pling
    g, _ = pp.function(bp, "DrawerReveal")
    picked = g.pure(me + ":DrawerPick", result="Find")
    g.set("DrawerPicked", picked)
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("DrawerPicked"), B=0))
    g.set("DrawerCurrent", g.get("DrawerPicked"))
    g.run(me + ":DrawerShow")
    g.set("DrawerFinds", g.op("Add_IntInt", A=g.get("DrawerFinds"), B=1))
    k = g.get("DrawerCurrent")
    rare = g.item(g.get("DrawerRare"), k)
    name = g.item(g.get("DrawerNames"), k)
    p = step(g)
    p.branch(rare)
    p.run("GameplayStatics:PlaySoundAtLocation", Sound=p.get("DrawerPling"), PitchMultiplier=PLING_PITCH,
          Location=p.pure("Actor:K2_GetActorLocation", target=p.item(p.get("DrawerThings"), k)))
    p.set("DrawerPlings", p.op("Add_IntInt", A=p.get("DrawerPlings"), B=1))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=sc)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    stats = pp.cast_component(g, found, STATS)
    new = g.pure(sc + ":SecretFound", target=stats, result="New", Key=g.item(g.get("DrawerKeys"), k), Rare=rare)
    g.set("DrawerLastSaid", g.pure("KismetStringLibrary:Concat_StrStr",
                                   A=g.pure("KismetStringLibrary:Concat_StrStr",
                                            A=g.op("SelectString", A="✨ Hemlighet: ", B="🤫 Hemlighet: ", bPickA=rare), B=name),
                                   B=g.op("SelectString", A=" (ny!)", B="", bPickA=new)))
    g.run(me + ":Say", Text=g.get("DrawerLastSaid"))

    # DrawerKeepOut(): the finds lying elsewhere (not in their slot, the hand or the inventory) in the order they were left
    # there; beyond DrawerKeep the oldest goes back to its slot (SecretDrawer.leftOut: goHome)
    g, _ = pp.function(bp, "DrawerKeepOut")
    item, j, listed = g.loop(g.get("DrawerItems"))
    out = both(g, both(g, g.op("Not_PreBool", A=g.pure(me + ":DrawerHome", result="Home", Find=j)),
                       g.op("NotEqual_IntInt", A=item, B=g.get("Held"))),
               g.op("Not_PreBool", A=g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("SlotItems"), ItemToFind=item)))
    known = g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("DrawerOut"), ItemToFind=j)
    now_out = g.branch(out)
    g.branch(g.op("Not_PreBool", A=known))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("DrawerOut"), NewItem=j)
    back = g.fork(now_out, g.y + 300)
    back.branch(known)
    back.run("KismetArrayLibrary:Array_RemoveItem", TargetArray=back.get("DrawerOut"), Item=j)
    g = g.fork(listed, g.y + 600)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("DrawerOut")), B=g.get("DrawerKeep")))
    g.set("DrawerOldest", g.item(g.get("DrawerOut"), 0))
    g.run("KismetArrayLibrary:Array_Remove", TargetArray=g.get("DrawerOut"), IndexToRemove=0)
    g.run(me + ":SendHome", Item=g.item(g.get("ItemTags"), g.item(g.get("DrawerItems"), g.get("DrawerOldest"))))

    # DrawerWatch(): once the hand's homes and stores are ready: the finds at home, and a new find on each opening
    g, _ = pp.function(bp, "DrawerWatch")
    g.branch(both(g, g.get("HomeReady"), g.get("StoresReady")))
    cache = g.branch(g.get("DrawerReady"))
    c = g.fork(cache, 300)
    c.run(me + ":DrawerCache")
    c.run(me + ":DrawerShow")
    is_open = g.pure(me + ":FrontOpen", result="Open", Slot=g.get("DrawerSlot"))
    o = step(g)
    o.branch(both(o, is_open, o.op("Not_PreBool", A=o.get("DrawerWasOpen"))))
    o.run(me + ":DrawerReveal")
    g.set("DrawerWasOpen", g.pure(me + ":FrontOpen", result="Open", Slot=g.get("DrawerSlot")))
    g.run(me + ":DrawerKeepOut")  # #3354
    g.run(me + ":DrawerShow")


def begin(ev):
    """In BeginPlay: the watch's timer."""
    ev.run("KismetSystemLibrary:K2_SetTimer", FunctionName="DrawerWatch", Time=EVERY, bLooping=True)
