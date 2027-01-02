"""Build #3348's hug of Pingping (src/pingping.js #269, main.js pingping.onHug) for the Windows game.

    run-python.ps1 tools/unreal-engine/python/build_pingping.py [--check | --force]

Data: tools/unreal-engine/pingping-contract.json (pingping-contract.mjs, from src/config.js PINGPING and the lines of
src/pingping.js, src/main.js and src/audio.js the port follows). Pingping himself is the export's carry item
`furn_pingping` (export-home-things.js): the hand takes him from between the pillows, carries him, puts him down and
back like any carry item, and hand_motion.py puts both arms round him (hugGrips, mode 8).

BPC_LundenPingping (character row `Pingping` in player-extensions.json) watches the hand. Taking him and putting him
down give the soft plush sound (onTake / onPut). With him in the hand, not paused and no mouse cursor, the right mouse
button or the pad's LT hugs him (Holdable.use, useLabel 'Krama'; a new hug only after PINGPING.hugTime x 0.7 s): over
hugTime s he is pulled 10 cm in and 2 cm up and squashed (wider, lower, flatter front to back) by sin(pi t), he squeaks
(sfx.squeak) and PINGPING.hearts hearts rise from 0.75 of his height (BP_LundenPingpingHearts: the kiss's hearts at the
hug's scale 1). Each hug counts `pingpingHugs` (main.js), which the stats row "Kramar till Pingping" and the secret
medal Pingpings bästis read. The prompt "Högerklick: krama" (pad "LT: krama") shows while he is held
(WBP_LundenPingpingPrompt). #3383: every hug records 'hug' on his Djurbok card figure:pingping (discoverCreature: the
first one finds him; BPC_LundenBestiary.Record on the controller's book, so the versioned book never names this class).
#3097: a left click with nothing in focus hugs him too (the hand counts it, pingping_hand.py), and the arms follow him
through the squash (hand_motion.py HugGrip).
"""
import hashlib
import json
import math
import random
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import build_stats  # noqa: E402
import pad_input  # noqa: E402
import paddock_ponies  # noqa: E402
import kiss_effects  # noqa: E402
from build_network_peers import local_value  # noqa: E402
from drawing_panel import srgb_colour  # noqa: E402

ROOT = "/Game/Lunden/Pingping"
COMPONENT = ROOT + "/BPC_LundenPingping"
HEARTS = ROOT + "/BP_LundenPingpingHearts"
PROMPT = ROOT + "/WBP_LundenPingpingPrompt"
AUDIO = ROOT + "/Audio"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
BOOK = "/Game/Lunden/Bestiary/BPC_LundenBestiary"  # #3383: the Djurbok (build_bestiary.py, versioned)
TEXT_FONT = "/Game/Lunden/UI/Menu/F_LundenMenuRegular"
REPO = Path(__file__).resolve().parents[3]
PROJECT = REPO / "unreal/Lunden"
CONTRACT = REPO / "tools/unreal-engine/pingping-contract.json"
SPEC_TAG = "Lunden.PingpingSpec"
UMG = "/Script/UMG."
PC = "/Script/Engine.PlayerController"
K, A, S, M = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "KismetMathLibrary:"
C_FUNCTIONS = ("Holding", "Ensure", "Prompt", "Play", "Hug", "Discover", "Squash", "Step", "CountStat", pad_input.FUNCTION)
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())
SAMPLE_RATE = 48000


def read_spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def save(asset):
    if not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_name()}")


# --- sounds: sfx.squeak and sfx.plush, baked --------------------------------------------------------------------------

def bake(row, seed):
    """noise() through its filter with the web's envelope, plus the tones (triangle for the squeak's chirps), times out()'s
    gain. The web draws the squeak's pitch afresh each time; the bake takes the middle of its range."""
    import lift_audio
    span = max([row["noise"]["duration"]] + [t["at"] + t["duration"] for t in row["tones"]]) + 0.05
    m = lift_audio.Mix(span, seed)
    n = row["noise"]
    m.noise(0.0, n["duration"], n["type"], n["freq"], 1.0, n["gain"], n["attack"])
    pitch = sum(row.get("pitch", [1, 1])) / 2
    for t in row["tones"]:
        first, last = t["from"] * pitch, t["to"] * pitch
        offset, phase = round(t["at"] * SAMPLE_RATE), 0.0
        for i in range(min(round(t["duration"] * SAMPLE_RATE), len(m.out) - offset)):
            s = i / SAMPLE_RATE
            wave = math.sin(phase) if t.get("type") == "sine" else 2 / math.pi * math.asin(math.sin(phase))  # (triangle)
            m.out[offset + i] += wave * t["gain"] * (0.0001 / t["gain"]) ** (s / t["duration"])
            phase += math.tau * first * (last / first) ** (s / t["duration"]) / SAMPLE_RATE
    return [v * row["gain"] for v in m.out]


def build_sounds(c):
    import lift_audio
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio
    assets, tools = pp.ASSETS, u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(PROJECT)
    effects = assets.load_asset(EFFECTS_CLASS)
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = PROJECT / "Saved" / "LundenPingpingAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for i, key in enumerate(("squeak", "plush")):
        name = "SW_LundenPingping" + key.capitalize()
        wav = staging / (name + ".wav")
        lift_audio.write(wav, bake(c["sounds"][key], 3348 + i))
        task = u.AssetImportTask()
        for k, v in {"filename": str(wav), "destination_path": AUDIO, "destination_name": name, "automated": True,
                     "replace_existing": True}.items():
            task.set_editor_property(k, v)
        tools.import_asset_tasks([task])
        sound = assets.load_asset(AUDIO + "/" + name)
        if not isinstance(sound, u.SoundWave):
            raise RuntimeError(f"Could not import {wav}")
        sound.set_editor_property("looping", False)
        sound.set_editor_property("sound_class_object", effects)
        sound.set_editor_property("attenuation_settings", attenuation)
        save(sound)
        sounds[key] = sound
    return sounds


# --- BP_LundenPingpingHearts: the kiss's hearts (kiss_effects.py) with the hug's count and scale --------------------------

HEARTS_TAG = "Lunden.PingpingHeartsSpec"


def hearts_stamp(c):
    return hashlib.sha256(json.dumps(c["hearts"], sort_keys=True).encode() + Path(kiss_effects.__file__).read_bytes().replace(b"\r\n", b"\n")
                          + Path(paddock_ponies.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def build_hearts(c):
    h = c["hearts"]
    count = int(h["count"])
    material = pp.ASSETS.load_asset(kiss_effects.HEART)
    if not material:
        raise RuntimeError(f"Missing {kiss_effects.HEART} (build_network_shared.py)")
    stamp = hearts_stamp(c)
    if pp.ASSETS.does_asset_exist(HEARTS):
        # #3383: deleting the hearts while the loaded component still names their class crashes the editor (DEADCLASS):
        # keep them when their own inputs are unchanged (an untagged #3348 build is adopted), else drop the component first
        old = pp.ASSETS.load_asset(HEARTS)
        if pp.ASSETS.get_metadata_tag(old, HEARTS_TAG) in ("", stamp):
            pp.ASSETS.set_metadata_tag(old, HEARTS_TAG, stamp)
            pp.compiled(old)
            return old
        if pp.ASSETS.does_asset_exist(COMPONENT):
            pp.ASSETS.delete_asset(COMPONENT)
        pp.ASSETS.delete_asset(HEARTS)
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(HEARTS.rsplit("/", 1)[1], ROOT, u.Blueprint, factory)
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    root = sub.k2_gather_subobject_data_for_blueprint(bp)[0]
    plane = pp.ASSETS.load_asset(paddock_ponies.PLANE)
    for i in range(count):
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root, new_class=u.StaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text(f"Heart{i}")):
            raise RuntimeError(f"Could not add Heart{i}: {reason}")
        comp = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
        comp.set_editor_property("static_mesh", plane)
        comp.set_editor_property("override_materials", [material])
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property("cast_shadow", False)
        comp.set_editor_property("hidden_in_game", True)
        comp.set_editor_property("relative_scale3d", u.Vector(.001, .001, .001))
    V, R, B = pp.VEC, pp.REAL, pp.BOOL
    scene = pp.BP.get_object_reference_type(u.SceneComponent.static_class())
    pp.variables(bp, {"Hearts": pp.array(scene), "HeartDir": pp.array(V), "HeartFrom": pp.array(V), "HeartVel": pp.array(V),
                      "HeartStart": R, "HeartLife": R, "HeartStagger": R, "HeartCm": R, "HeartScale": R, "HeartsLive": B,
                      "HeartNow": R, "HeartDelay": pp.array(R), "HeartPhase": pp.array(R), "HeartFade": R, "HeartT": R,
                      "HeartWobble": R, "HeartOut": R, "HeartDrift": R})
    pp.BP.compile_blueprint(bp)
    paddock_ponies.burst(bp)
    kiss_effects.step_hearts(bp)
    me = pp.class_path(HEARTS) + ":"
    g, _ = pp.function(bp, "CollectHearts")
    found = g.pure("Actor:K2_GetComponentsByClass", ComponentClass="/Script/Engine.StaticMeshComponent")
    item, _, _ = g.loop(found)
    typed = g.cast(item, ["CastToSceneComponent"], u.SceneComponent.static_class())
    g.run(A + "Array_Add", TargetArray=g.get("Hearts"), NewItem=typed)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.run(me + "CollectHearts")
    pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 300)
    graph.run(me + "StepHearts")
    pp.compiled(bp)
    d = u.get_default_object(bp.generated_class())
    d.set_editor_property("HeartDir", [u.Vector(math.cos(i * kiss_effects.GOLDEN), math.sin(i * kiss_effects.GOLDEN), 0.0) for i in range(count)])
    d.set_editor_property("HeartFrom", [u.Vector() for _ in range(count)])
    d.set_editor_property("HeartVel", [u.Vector() for _ in range(count)])
    d.set_editor_property("HeartDelay", [i * float(h["stagger"]) for i in range(count)])
    d.set_editor_property("HeartPhase", [float(i) for i in range(count)])
    for name, value in (("HeartLife", float(h["life"])), ("HeartStagger", float(h["stagger"])), ("HeartCm", float(h["heartCm"])),
                        ("HeartScale", float(h["scale"])), ("HeartsLive", False)):
        d.set_editor_property(name, value)
    tick = d.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    d.set_editor_property("primary_actor_tick", tick)
    pp.ASSETS.set_metadata_tag(bp, HEARTS_TAG, stamp)
    save(bp)
    return bp


# --- WBP_LundenPingpingPrompt ------------------------------------------------------------------------------------------

def build_prompt():
    from build_drawings import ensure_asset
    if pp.ASSETS.does_asset_exist(PROMPT):
        bp = pp.ASSETS.load_asset(PROMPT)
    else:
        bp = ensure_asset(PROMPT, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    util = u.EditorUtilityLibrary
    if not util.find_source_widget_by_name(bp, "Root"):
        util.add_source_widget(bp, u.CanvasPanel, "Root", "")
        box = util.add_source_widget(bp, u.InvalidationBox, "Prompt", "Root")  # (a variable: Show reaches its text through it)
        box.set_editor_property("can_cache", False)
        slot = box.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 1), maximum=u.Vector2D(.5, 1)))
        slot.set_alignment(u.Vector2D(.5, 1))
        slot.set_position(u.Vector2D(0, -100))  # above the inventory, as the binoculars' and the book's prompts
        slot.set_auto_size(True)
        block = util.add_source_widget(bp, u.TextBlock, "PromptText", "Prompt")
        info = u.SlateFontInfo()
        info.set_editor_property("font_object", pp.ASSETS.load_asset(TEXT_FONT))
        info.set_editor_property("typeface_font_name", "Default")
        info.set_editor_property("size", 15 * 0.75)
        block.set_editor_property("font", info)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
        block.set_editor_property("shadow_offset", u.Vector2D(0, 1))
        block.set_editor_property("shadow_color_and_opacity", u.LinearColor(0, 0, 0, 0.9))
        block.set_editor_property("justification", u.TextJustify.CENTER)
    if pp.BP.find_graph(bp, "Show"):
        pp.BP.remove_function_graph(bp, "Show")
    g, p = pp.function(bp, "Show", [("Words", pp.STRING)])
    text = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Prompt")), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", text, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Words"]))
    g.run(UMG + "Widget:SetVisibility", g.get("Prompt"), InVisibility="Collapsed")
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=p["Words"])))
    g.run(UMG + "Widget:SetVisibility", g.get("Prompt"), InVisibility="HitTestInvisible")
    pp.compiled(bp)
    save(bp)
    return bp


# --- BPC_LundenPingping ------------------------------------------------------------------------------------------------

def merge(g, *execs):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))
    return node


def build_component(c, sounds, hearts_bp, prompt_bp):
    hearts_cls, prompt_cls = hearts_bp.generated_class(), prompt_bp.generated_class()
    hpath, wpath = hearts_cls.get_path_name(), prompt_cls.get_path_name()
    bp = pp.fresh_component(COMPONENT, C_FUNCTIONS)
    R = pp.REAL
    pp.variables(bp, {"PingTag": pp.NAME, "HeldBefore": pp.BOOL, "Actor": ACTOR, "BaseLocation": pp.VEC, "BaseScale": pp.VEC,
                      "HugT": R, "LastHug": R, "Hugs": pp.INT, "Plushes": pp.INT, "Squeaks": pp.INT, "Ready": pp.BOOL,
                      "Shown": pp.STRING, "PromptWords": pp.STRING, "PadPromptWords": pp.STRING, "HugKey": pp.STRING, "SeenClicks": pp.INT, "Clicked": pp.BOOL,
                      "HugTime": R, "Cooldown": R, "PullCm": R, "LiftCm": R, "SquashBy": R, "Across": R, "Up": R, "Depth": R,
                      "HeartUpCm": R, "SqueakSound": SOUND, "PlushSound": SOUND, "CardId": pp.STRING, "CardAction": pp.STRING,
                      "Hearts": pp.BP.get_object_reference_type(hearts_cls), "Prompter": pp.BP.get_object_reference_type(prompt_cls)})
    for name in ("Hugs", "Plushes", "Squeaks", "Ready", "HugT", "Shown", "Hearts", "Actor"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(COMPONENT) + ":"
    hand = pp.class_path(HAND)
    build_stats.count_function(bp)
    pad_input.add_pad_active(bp)

    def controller(g):
        pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        g.branch(g.pure(K + "IsValid", Object=pc))
        return pc

    # Holding() -> Held, Thing, Location: Pingping is the hand's held carry item (his actor and the hand's held location)
    g, _ = pp.function(bp, "Holding", [], [("Held", pp.BOOL), ("Thing", ACTOR), ("Location", pp.VEC), ("Clicks", pp.INT)])
    found = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=hand)
    none = g.branch(g.pure(K + "IsValid", Object=found))
    typed = pp.cast_component(g, found, HAND)
    index = local_value(g, "Index", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("ItemTags", hand, typed), ItemToFind=g.get("PingTag")))
    held = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=index, B=0), B=g.op("EqualEqual_IntInt", A=g.get("Held", hand, typed), B=index))
    g.ret(Held=held, Thing=g.get("HeldActor", hand, typed), Clicks=g.get("IdleClicks", hand, typed),
          Location=g.item(g.get("HeldLocation", hand, typed), g.op("Max", A=index, B=0)))
    g.fork(none, 300).ret(Held=False)

    # Ensure(): the prompt widget, made once and kept in the view
    g, _ = pp.function(bp, "Ensure")
    pc = controller(g)
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Prompter"))))
    made = g.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", wpath)
    pp.feed(made, "OwningPlayer", pc)
    g.step(made)
    g.set("Prompter", pp.out(made, "ReturnValue"))
    g.branch(g.pure(K + "IsValid", Object=g.get("Prompter")))
    g.run(UMG + "UserWidget:AddToViewport", g.get("Prompter"), ZOrder=-5)
    g.run(wpath + ":Show", g.get("Prompter"), Words="")
    g.set("Shown", "")

    # Prompt(Words): only when it changes
    g, p = pp.function(bp, "Prompt", [("Words", pp.STRING)])
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["Words"], B=g.get("Shown")))
    g.run(me + "Ensure")
    g.branch(g.pure(K + "IsValid", Object=g.get("Prompter")))
    g.run(wpath + ":Show", g.get("Prompter"), Words=p["Words"])
    g.set("Shown", p["Words"])

    # Play(Sound): at the eyes (he is in the arms), 2D
    g, p = pp.function(bp, "Play", [("Sound", SOUND)])
    g.run("GameplayStatics:PlaySound2D", Sound=p["Sound"])

    # Discover(): #3383 discoverCreature('figure:pingping', 'hug') on the local player's book (the controller's component)
    g, _ = pp.function(bp, "Discover")
    book = pp.class_path(BOOK)
    found = g.pure("Actor:GetComponentByClass", target=controller(g), ComponentClass=book)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.run(book + ":Record", target=pp.cast_component(g, found, BOOK), Id=g.get("CardId"), Action=g.get("CardAction"), Times=1)

    # Hug(): Pingping.onUse: the squash starts, the squeak, the hearts from 0.75 of his height, bump('pingpingHugs')
    g, _ = pp.function(bp, "Hug")
    g.set("HugT", 0.0)
    g.set("LastHug", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("Hugs", g.op("Add_IntInt", A=g.get("Hugs"), B=1))
    g.set("Squeaks", g.op("Add_IntInt", A=g.get("Squeaks"), B=1))
    g.run(me + "Play", Sound=g.get("SqueakSound"))
    g.run(me + "Discover")  # (discoverCreature before onHug, as Pingping.onUse)
    g.run(me + "CountStat", Key=g.get("HugKey"), Amount=1)
    g.branch(g.pure(K + "IsValid", Object=g.get("Actor")))
    have = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Hearts"))))
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    node = g.named(action)
    pp.feed(node, "Class", hpath)
    pp.feed(node, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(node, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(node)
    g.set("Hearts", pp.out(node, "ReturnValue"))
    merge(g, have)
    g.branch(g.pure(K + "IsValid", Object=g.get("Hearts")))
    at = g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=g.get("Actor")),
              B=g.op("MakeVector", X=0.0, Y=0.0, Z=g.get("HeartUpCm")))
    g.run(hpath + ":Burst", g.get("Hearts"), At=at)

    # Squash(K): Pingping.tick: his place in the view pulled in and up by k, his scale (across, depth, up) squashed
    g, p = pp.function(bp, "Squash", [("K", R)])
    g.branch(g.pure(K + "IsValid", Object=g.get("Actor")))
    k = p["K"]
    offset = g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=g.get("PullCm")), B=-1.0),
                  Y=0.0, Z=g.op("Multiply_DoubleDouble", A=k, B=g.get("LiftCm")))
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Actor"), NewRelativeLocation=g.op("Add_VectorVector", A=g.get("BaseLocation"), B=offset),
          bSweep=False, bTeleport=True)
    ks = g.op("Multiply_DoubleDouble", A=k, B=g.get("SquashBy"))

    def factor(name, sign):
        return g.op("Add_DoubleDouble", A=1.0, B=g.op("Multiply_DoubleDouble", A=ks, B=g.op("Multiply_DoubleDouble", A=g.get(name), B=sign)))
    sx, sy, sz = (pp.out(g.node_of(M + "BreakVector", InVec=g.get("BaseScale")), n) for n in "XYZ")
    # (the node's own frame is the web model's with y and z swapped: X across, Y front to back, Z up)
    scale = g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=sx, B=factor("Across", 1.0)),
                 Y=g.op("Multiply_DoubleDouble", A=sy, B=factor("Depth", -1.0)), Z=g.op("Multiply_DoubleDouble", A=sz, B=factor("Up", -1.0)))
    g.run("Actor:SetActorScale3D", target=g.get("Actor"), NewScale3D=scale)

    # Step(Delta): every tick
    g, p = pp.function(bp, "Step", [("Delta", R)])
    g.set("Ready", True)
    node = g.node_of(me + "Holding")
    held = local_value(g, "HeldNow", pp.BOOL, pp.out(node, "Held"))
    thing = local_value(g, "Thing", ACTOR, pp.out(node, "Thing"))
    where = local_value(g, "Where", pp.VEC, pp.out(node, "Location"))
    clicks = local_value(g, "Clicks", pp.INT, pp.out(node, "Clicks"))
    g.set("Clicked", g.op("NotEqual_IntInt", A=clicks, B=g.get("SeenClicks")))  # #3097: a click with nothing in focus
    g.set("SeenClicks", clicks)
    pc = controller(g)
    # taken: onTake's plush; his place and scale in the hand
    took = g.branch(g.op("BooleanAND", A=held, B=g.op("Not_PreBool", A=g.get("HeldBefore"))))
    g.set("Actor", thing)
    g.set("BaseLocation", where)
    g.set("BaseScale", g.pure("Actor:GetActorScale3D", target=thing))
    g.set("HugT", 1.0)
    g.set("Plushes", g.op("Add_IntInt", A=g.get("Plushes"), B=1))
    g.run(me + "Play", Sound=g.get("PlushSound"))
    merge(g, took)
    # put down: onPut: his own scale back, the plush
    put = g.branch(g.op("BooleanAND", A=g.op("Not_PreBool", A=held), B=g.get("HeldBefore")))
    g.set("Plushes", g.op("Add_IntInt", A=g.get("Plushes"), B=1))
    g.run(me + "Play", Sound=g.get("PlushSound"))
    g.set("HugT", 1.0)
    ok = g.branch(g.pure(K + "IsValid", Object=g.get("Actor")))
    g.run("Actor:SetActorScale3D", target=g.get("Actor"), NewScale3D=g.get("BaseScale"))
    merge(g, put, ok)
    g.set("HeldBefore", held)
    free = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                B=g.op("Not_PreBool", A=g.get("bShowMouseCursor", PC, pc)))
    words = pad_input.words(g, me, g.get("PromptWords"), g.get("PadPromptWords"))
    g.run(me + "Prompt", Words=g.op("SelectString", A=words, B="", bPickA=g.op("BooleanAND", A=held, B=free)))
    g.branch(held)
    # the squash while a hug runs (hugT over hugTime s, k = sin(pi hugT))
    still = g.branch(g.op("Less_DoubleDouble", A=g.get("HugT"), B=1.0))
    g.set("HugT", g.op("FMin", A=1.0, B=g.op("Add_DoubleDouble", A=g.get("HugT"),
                                             B=g.op("Divide_DoubleDouble", A=p["Delta"], B=g.op("FMax", A=g.get("HugTime"), B=0.01)))))
    g.run(me + "Squash", K=g.op("Sin", A=g.op("MultiplyByPi", Value=g.get("HugT"))))
    merge(g, still)
    # the right mouse button / LT hugs (Holdable.use, after its cooldown)
    g.branch(free)
    g.branch(g.op("BooleanOR", A=g.get("Clicked"), B=pad_input.key(g, pc, "RightMouseButton")))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("LastHug")),
                  B=g.get("Cooldown")))
    g.run(me + "Hug")

    ev = pp.events(bp)
    tick = pp.event(ev, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    ev.run(me + "Step", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    d = u.get_default_object(bp.generated_class())
    hug = c["hug"]
    for name, value in {"PingTag": u.Name(c["id"]), "HugT": 1.0, "LastHug": -100.0, "HugTime": float(hug["time"]),
                        "Cooldown": float(hug["cooldown"]), "PullCm": 100 * float(hug["pull"]), "LiftCm": 100 * float(hug["lift"]),
                        "SquashBy": float(hug["squash"]), "Across": float(hug["across"]), "Up": float(hug["up"]), "Depth": float(hug["depth"]),
                        "HeartUpCm": 100 * float(c["hearts"]["at"]) * float(c["height"]),
                        "CardId": c["card"]["id"], "CardAction": c["card"]["action"],
                        "PromptWords": c["texts"]["prompt"], "PadPromptWords": c["texts"]["padPrompt"], "HugKey": c["stats"]["hugs"],
                        "SqueakSound": sounds["squeak"], "PlushSound": sounds["plush"]}.items():
        d.set_editor_property(name, value)
    return bp


def check_export(c):
    m = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    if not any(i["id"] == c["id"] for i in m["interaction"]["carry"]["items"]):
        raise RuntimeError(f"The export has no carry item {c['id']}: export Pingping first (export-home-things.js)")


def build(c):
    for path in (pp.class_path(HAND), pp.class_path("/Game/Lunden/Stats/BPC_LundenStats"), pp.class_path(BOOK)):
        if not u.load_class(None, path):
            raise RuntimeError(f"Build {path} first (build_hand.py, build_stats.py, build_bestiary.py)")
    for path in (ROOT, AUDIO):
        if not pp.ASSETS.does_directory_exist(path):
            pp.ASSETS.make_directory(path)
    sounds = build_sounds(c)
    hearts = build_hearts(c)
    prompt = build_prompt()
    comp = build_component(c, sounds, hearts, prompt)
    save(comp)
    return [*sounds.values(), hearts, prompt, comp]


def main(argv):
    c = read_spec()
    check_export(c)
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(c, sort_keys=True).encode()).hexdigest()
    have = [pp.ASSETS.load_asset(p) if pp.ASSETS.does_asset_exist(p) else None for p in (COMPONENT, HEARTS, PROMPT)]
    if all(have) and all(pp.ASSETS.get_metadata_tag(a, SPEC_TAG) == stamp for a in have) and "--force" not in argv:
        for a in have:
            pp.compiled(a)
    elif "--check" in argv:
        raise RuntimeError("Rebuild Pingping's hug from the current contract (build_pingping.py)")
    else:
        for a in build(c):
            pp.ASSETS.set_metadata_tag(a, SPEC_TAG, stamp)
            save(a)
    u.log(f"LUNDEN_PINGPING_OK id={c['id']} hug={c['hug']['time']} hearts={c['hearts']['count']} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
