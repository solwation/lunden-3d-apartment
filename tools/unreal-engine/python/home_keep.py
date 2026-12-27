"""#2840: L1007's doors, windows, cupboards, drawers, light switches and lamps as the player left them (src/keep.js `open`
and `lamps`).

BP_LundenHomeKeep stands once in Level_l1007_interaction. Its first step with the lighting level present restores the
active player's save, later steps compare every INTERVAL seconds and write what changed. The additive real map
KitchenValues holds, only for what has been changed (nothing saved = the start state):
  home.open.<id>         1 open / on, 0 shut / off (doors, sashes, storage, room switches)
  home.lamp.lamp:<id>    on + 2 x (Dusk + 1): the dusk state goes along, so a lamp put out by hand stays out until the next
                         dusk or dawn (keep.js `dark`)
A restore poses the thing at once and raises no event: no sound, nothing counted, nothing sent to the shared room. Online
the room's doors win over these when its welcome arrives (build_network_shared.py ApplyDoorState). Taps are not kept, as
on the web. Återställ hemmet clears KitchenValues (build_save.py RESET_KEEP does not list it).
"""
import unreal as u

import player_parts as pp
import shared_commands

PATH = "/Game/Lunden/Generated/Interaction/BP_LundenHomeKeep"
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
SAVE = "/Game/Lunden/Save/SG_LundenSave.SG_LundenSave_C"
SAVE_MAP = "KitchenValues"
MAP, KS, ARRAY = "BlueprintMapLibrary:", "KismetStringLibrary:", "KismetArrayLibrary:"
INTERVAL = 0.25  # s between two comparisons (*guess*: a quit right after a press may lose that press)
KIND_MOVE, KIND_SWITCH = 0, 1


def key(g, prefix, name):
    return g.pure(KS + "Concat_StrStr", A=prefix, B=name)


def find(g, row, name):
    return g.node_of(MAP + "Map_Find", TargetMap=row, Key=name)


def set_item(g, array, index, item):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=True)


def lamp_at(bp):
    """LampAt(Index, Tag): the home lamp of Lamps[Index], kept in LampActors once found (#3360). Each step compared every
    lamp, and each lamp was a GetAllActorsWithTag over the whole world: about 50 world scans every INTERVAL, 50-100 ms of
    one frame in four in PIE. A lamp that streams out (no longer valid) is looked up again."""
    # #3368: the method is called here, never kept in a module global: a module-level reference to a wrapped engine method
    # (OBJ = pp.BP.get_object_reference_type) made the editor crash in python311.dll when Python shut down at exit.
    actor = pp.BP.get_object_reference_type(u.Actor)
    g, p = pp.function(bp, "LampAt", [("Index", pp.INT), ("Tag", pp.NAME)], [("Lamp", actor)])
    g.run(ARRAY + "Array_Resize", TargetArray=g.get("LampActors"), Size=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Lamps")))
    kept = lambda h: h.item(h.get("LampActors"), p["Index"])  # noqa: E731
    look = g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=kept(g))), 500)
    g.ret(Lamp=kept(g))
    actors = look.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=p["Tag"])
    none = look.branch(look.op("Greater_IntInt", A=look.pure(ARRAY + "Array_Length", TargetArray=actors), B=0))
    set_item(look, "LampActors", p["Index"], look.item(actors, 0))
    look.ret(Lamp=look.item(actors, 0))
    look.fork(none, 900).ret()


def each_lamp(g, me, lamp_cls):
    """In the chain: every home lamp (one actor per tag). Returns (lamp pin, its save key, index, completed exec)."""
    tag, index, done = g.loop(g.get("Lamps"))
    found = pp.out(g.node_of(me + ":LampAt", Index=index, Tag=tag), "Lamp")
    lamp = g.cast(found, ["CastToActor"], u.Actor.static_class(), lamp_cls)
    g.branch(g.op("Not_PreBool", A=g.get("PatioDusk", pp.class_path(LAMP), lamp)))  # the patio's strings only follow the sky
    return lamp, key(g, "home.lamp.", g.pure(KS + "Conv_NameToString", InName=tag)), index, done


def graphs(bp, me, lamp_cls):
    D, L = pp.class_path(DOOR), pp.class_path(LAMP)

    g, p = pp.function(bp, "PutLamp", [("Tag", pp.NAME), ("On", pp.BOOL)])
    actor, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=p["Tag"]))
    lamp = g.cast(actor, ["CastToActor"], u.Actor.static_class(), lamp_cls)
    off = g.branch(p["On"])
    g.run(L + ":TurnOn", target=lamp)
    g.fork(off, 450).run(L + ":TurnOff", target=lamp)

    # RestoreThing(Index, Open): BP_LundenSwingDoor.Apply's end pose, without its events, sound and motion
    g, p = pp.function(bp, "RestoreThing", [("Index", pp.INT), ("Open", pp.BOOL)])
    thing = g.item(g.get("Things"), p["Index"])
    g.branch(g.op("NotEqual_BoolBool", A=p["Open"], B=g.get("TargetOpen", D, thing)))
    g.set("TargetOpen", p["Open"], D, thing)
    g.set("Wanted", p["Open"], D, thing)
    switch = g.branch(g.op("EqualEqual_IntInt", A=g.get("Kind", D, thing), B=KIND_MOVE))
    pick = lambda kind, a, b: g.op(kind, A=g.get(a, D, thing), B=g.get(b, D, thing), bPickA=p["Open"])
    g.run("SceneComponent:K2_SetRelativeLocationAndRotation", target=g.pure("Actor:K2_GetRootComponent", target=thing),
          NewLocation=pick("SelectVector", "OpenLocation", "ClosedLocation"),
          NewRotation=pick("SelectRotator", "OpenRotation", "ClosedRotation"), bSweep=False, bTeleport=True)
    s = g.fork(switch, 700)
    tag, _, done = s.loop(s.get("LampTags", D, thing))
    s.run(me + ":PutLamp", Tag=tag, On=p["Open"])
    r = s.fork(done, 1100)
    rocker = r.get("SwitchRocker", D, thing)
    r.branch(r.pure("KismetSystemLibrary:IsValid", Object=rocker))
    r.run("Actor:K2_SetActorRotation", target=rocker, bTeleportPhysics=True,
          NewRotation=r.op("SelectRotator", A=r.get("RockerOn", D, thing), B=r.get("RockerOff", D, thing), bPickA=p["Open"]))

    g, _ = pp.function(bp, "RestoreHome")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    g.set("HomeLoaded", True)
    row = g.get(SAVE_MAP, SAVE, saved)
    thing, index, done = g.loop(g.get("Things"))
    hit = find(g, row, key(g, "home.open.", g.get("Id", D, thing)))
    g.branch(pp.out(hit, "ReturnValue"))
    g.run(me + ":RestoreThing", Index=index, Open=g.op("Greater_DoubleDouble", A=pp.out(hit, "Value"), B=0.5))
    g = g.fork(done, 700)
    lamp, name, _, done = each_lamp(g, me, lamp_cls)
    hit = find(g, row, name)
    g.branch(pp.out(hit, "ReturnValue"))
    code = g.op("Round", A=pp.out(hit, "Value"))
    g.set("Code", code)
    off = g.branch(g.op("EqualEqual_IntInt", A=g.op("Percent_IntInt", A=g.get("Code"), B=2), B=1))
    g.run(L + ":TurnOn", target=lamp)
    dusk = lambda h: h.op("Subtract_DoubleDouble", A=h.op("Conv_IntToDouble", InInt=h.op("Divide_IntInt", A=h.get("Code"), B=2)), B=1.0)
    g.set("Dusk", dusk(g), L, lamp)
    f = g.fork(off, 1300)
    f.run(L + ":TurnOff", target=lamp)
    f.set("Dusk", dusk(f), L, lamp)
    g = g.fork(done, 1700)
    # the fuse box's dial can be used while its cabinet stands open (power_control.py use_event)
    none = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Cabinet")))
    g.run("Actor:SetActorEnableCollision", target=g.get("CabinetPick"), bNewActorEnableCollision=g.get("TargetOpen", D, g.get("Cabinet")))
    g.run(me + ":Compare", Write=False)
    g.fork(none, 2100).run(me + ":Compare", Write=False)

    # CheckpointHome: each tick
    g, _ = pp.function(bp, "CheckpointHome")
    waiting = g.branch(g.get("HomeLoaded"))
    g.run(me + ":Compare", Write=True)
    w = g.fork(waiting, 500)
    there = w.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=w.item(w.get("Lamps"), 0))
    w.branch(w.op("Greater_IntInt", A=w.pure(ARRAY + "Array_Length", TargetArray=there), B=0))
    w.run(me + ":RestoreHome")


def compare(bp, me, lamp_cls):
    """Compare(Write): notes each state; with Write what changed goes to the save, in one write."""
    D, L = pp.class_path(DOOR), pp.class_path(LAMP)
    g, p = pp.function(bp, "Compare", [("Write", pp.BOOL)])
    g.set("Dirty", False)
    thing, index, done = g.loop(g.get("Things"))
    g.set("Now", g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("TargetOpen", D, thing)))
    was = g.item(g.get("ThingWas"), index)
    g.branch(g.op("NotEqual_DoubleDouble", A=g.get("Now"), B=was))
    set_item(g, "ThingWas", index, g.get("Now"))
    g.run(me + ":Note", Key=key(g, "home.open.", g.get("Id", D, thing)), Write=p["Write"])
    g = g.fork(done, 700)
    lamp, name, index, done = each_lamp(g, me, lamp_cls)
    dusk = g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=g.get("Dusk", L, lamp), B=1.0), B=2.0)
    g.set("Now", g.op("Add_DoubleDouble", A=dusk, B=g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("IsOn", L, lamp))))
    g.set("Before", g.item(g.get("LampWas"), index))
    g.branch(g.op("NotEqual_DoubleDouble", A=g.get("Now"), B=g.get("Before")))
    set_item(g, "LampWas", index, g.get("Now"))
    # the sky's first reading of a session is the start state, not a change (Dusk was -1)
    g.run(me + ":Note", Key=name, Write=g.op("BooleanAND", A=p["Write"], B=g.op("GreaterEqual_DoubleDouble", A=g.get("Before"), B=1.5)))
    g = g.fork(done, 1400)
    g.branch(g.get("Dirty"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")  # (a new object from the disk each time)
    g.branch(g.pure(KS + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))  # (another player's save)
    keys = g.node_of(MAP + "Map_Keys", TargetMap=g.get("Changed"))
    name, _, done = g.loop(pp.out(keys, "Keys"))
    g.run(MAP + "Map_Add", TargetMap=g.get(SAVE_MAP, SAVE, saved), Key=name, Value=pp.out(find(g, g.get("Changed"), name), "Value"))
    g = g.fork(done, 1900)
    g.run(LIBRARY + ":WriteSave", Save=saved)
    g.run(MAP + "Map_Clear", TargetMap=g.get("Changed"))
    g.set("Saves", g.op("Add_IntInt", A=g.get("Saves"), B=1))


def note(bp):
    g, p = pp.function(bp, "Note", [("Key", pp.STRING), ("Write", pp.BOOL)])
    g.branch(p["Write"])
    g.run(MAP + "Map_Add", TargetMap=g.get("Changed"), Key=p["Key"], Value=g.get("Now"))
    g.set("Dirty", True)


def build(actors, m, cabinet=None, cabinet_pick=None):
    """The class (always new: build_interaction.py deletes the old one first) and its actor in the open level."""
    door, lamp = u.load_class(None, pp.class_path(DOOR)), u.load_class(None, pp.class_path(LAMP))
    bp = pp.BP.create_blueprint_asset_with_parent(PATH, u.Actor)
    obj = pp.BP.get_object_reference_type
    config = {"Things": pp.array(obj(door)), "Lamps": pp.array(pp.NAME), "Cabinet": obj(door), "CabinetPick": obj(u.Actor),
              "ThingWas": pp.array(pp.REAL), "LampWas": pp.array(pp.REAL)}
    pp.variables(bp, {**config, "HomeLoaded": pp.BOOL, "Dirty": pp.BOOL, "Profile": pp.STRING, "Now": pp.REAL,
                      "Before": pp.REAL, "LampActors": pp.array(obj(u.Actor)),
                      "Changed": pp.BP.get_map_type(pp.STRING, pp.REAL), "Code": pp.INT, "Saves": pp.INT})
    for name in config:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = bp.generated_class().get_path_name()
    note(bp)
    lamp_at(bp)
    compare(bp, me, lamp)
    graphs(bp, me, lamp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetActorTickInterval", TickInterval=INTERVAL)
    g.run(me + ":CheckpointHome")
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    g.run(me + ":CheckpointHome")
    pp.compiled(bp)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    things = [a for a in actors.get_all_level_actors() if a.get_class() == door
              and a.get_editor_property("Kind") in (KIND_MOVE, KIND_SWITCH)]
    lamps = shared_commands.defaults(m)["HomeLamps"]
    keep = actors.spawn_actor_from_class(bp.generated_class(), u.Vector())
    keep.set_actor_label("Hemmets sparade läge")
    keep.tags = [u.Name("home-keep")]
    for name, value in {"Things": things, "Lamps": lamps, "Cabinet": cabinet, "CabinetPick": cabinet_pick,
                        "ThingWas": [0.0] * len(things), "LampWas": [0.0] * len(lamps)}.items():
        if value is not None:
            keep.set_editor_property(name, value)
    ids = [t.get_editor_property("Id") for t in things]
    if len(set(ids)) != len(ids):
        raise RuntimeError("Two kept things share an id")
    u.log(f"LUNDEN_HOME_KEEP {len(things)} things, {len(lamps)} lamps")
