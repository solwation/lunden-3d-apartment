"""#3229: Olof at the wheel of our car (src/olof.js OlofDriver), from tools/unreal-engine/olof-drive.json and .glb (olof-drive.mjs
bakes the web's own driving pose). build_car.py calls assets() and place(); it is not run on its own.

  AS_LundenOlofDrive   the baked clip on the looks' skeleton (SK_LundenLook, the web rig): the hands round the wheel against
                       the steering angle, the same looking over the shoulder, and the wave; #3097: both sweeps on a 3 x 3 grid of the
                       body's lean and tilt
  ABP_LundenOlof       reads the clip at explicit times (the grid's four nearest poses Drive0 ... 3 and Shoulder0 ... 3, blended
                       by LeanK and RollK; WaveTime), blends them by ShoulderK and WaveK and turns the head by HeadRot on top
  BP_LundenOlof        dresses a BP_LundenAvatar (the players' figure) in his look (ApplyLook, then his own colours, which
                       the look code cannot carry), shows it while the car's `Olof` holds (from the call until the stall,
                       #663), and every frame turns the hands with the car's steering wheel and the head: over his shoulder
                       while it backs up, towards the visitor within `range` while parked, else a glance to the side now and then
                       E on him while he is parked and nobody sits in the car (OlofDriver.greet): one of our hellos on the
                       badge line, his wave, and after 0.6 s a dad joke in a bubble over the car for 5 s with his mouth moving;
                       the first greeting of each arrival counts `olof` (its points come from the score contract)
His body follows the car (#3097, olofdrive.js bodyMotion): forward when it brakes, back into the seat when it starts, to the
outside in a bend, from BP_LundenCar's Accel and Lateral (car.js driveFeel).
Elsewhere: his card in the bestiary (#3183) and his answer to a toast (#3238).
"""
import hashlib
import json
import textwrap
from pathlib import Path

import unreal as u

import asset_reuse  # #3161
import bestiary_greet  # #3183
import player_parts as pp
import river_fishing_input as inputs
import say_hud
import sign_font
from build_interaction import DOOR, KIND_BUTTON, interactable, visibility_pick
from build_stats import count_function

HERE = Path(__file__).resolve()
TOOL = HERE.parents[1]
FOLDER = "/Game/Lunden/Generated/Car/Olof"
CLIP, ABP, PATH = FOLDER + "/AS_LundenOlofDrive", FOLDER + "/ABP_LundenOlof", FOLDER + "/BP_LundenOlof"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
LOOK = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"
SKELETON = "/Game/Lunden/Avatar/Looks/SK_LundenLook"  # build_avatar_looks.py makes it (importing that module would build)
PAPER = FOLDER + "/M_LundenOlofBubble"
DOOR_CLASS = pp.class_path(DOOR)
BUBBLE_UP, BUBBLE_SIZE, BUBBLE_LINE, BUBBLE_CHARS = 65.0, 9.0, 11.5, 30  # cm over his head bone (clear of the roof), letters, line, characters a line (*guess*)
PASSENGER_DOOR = 1  # the car spec's doors: the front one on the passenger's side
STAMP = "Lunden.Olof"
ASSETS, BP, GRAPH = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.BlueprintGraphEditor
TOOLS, REG = u.AssetToolsHelpers.get_asset_tools(), u.AssetRegistryHelpers.get_asset_registry()
M, A = "KismetMathLibrary:", "KismetArrayLibrary:"
ME = PATH + ".BP_LundenOlof_C:"
PARKED = 2  # build_car.py's State
CORNERS = ((0, 0), (1, 0), (0, 1), (1, 1))  # #3097: which of the lean and the tilt each of the four blended poses has
ABP_VARS = {**{f"{n}{i}": pp.REAL for n in ("Drive", "Shoulder") for i in range(4)}, "LeanK": pp.REAL, "RollK": pp.REAL, "WaveTime": pp.REAL, "ShoulderK": pp.REAL, "WaveK": pp.REAL,
            "HeadRot": BP.get_struct_type(u.Rotator.static_struct())}


def contract():
    data = json.loads((TOOL / "olof-drive.json").read_text(encoding="utf-8"))
    if hashlib.sha256((TOOL / "olof-drive.glb").read_bytes()).hexdigest() != data["glb"]:
        raise RuntimeError("olof-drive.glb is not olof-drive.json's: run node tools/unreal-engine/olof-drive.mjs")
    return data


def signature():
    stamp = hashlib.sha256()
    for file in (HERE, TOOL / "olof-drive.json", Path(bestiary_greet.__file__)):
        stamp.update(file.read_bytes().replace(b"\r\n", b"\n"))
    return stamp.hexdigest()


def linear(colour):
    """#rrggbb (sRGB) as linear RGB, as three.js's Color(hex)."""
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]


def anim_node(ed, name, x, y, **props):
    node = ed.create_node_from_name(name, u.Vector2D(x, y), [])
    if not node:
        raise RuntimeError("No anim node " + name)
    if props:
        data = node.get_editor_property("node")
        for key, value in props.items():
            data.set_editor_property(key, value)
        node.set_editor_property("node", data)
    return node


def import_clip(data):
    if ASSETS.does_asset_exist(CLIP):
        existing = ASSETS.load_asset(CLIP)
        if isinstance(existing, u.AnimSequence) and ASSETS.get_metadata_tag(existing, "Lunden.GlbHash") == data["glb"]:
            return existing
    incoming = FOLDER + "/_Import"
    if ASSETS.does_directory_exist(incoming):
        ASSETS.delete_directory(incoming)
    pipe = u.InterchangeGenericAssetsPipeline()
    pipe.get_editor_property("common_skeletal_meshes_and_animations_properties").set_editor_property("skeleton", ASSETS.load_asset(SKELETON))
    pipe.get_editor_property("mesh_pipeline").set_editor_property("create_physics_asset", False)
    pipe.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    stack = u.InterchangePipelineStackOverride()
    stack.add_pipeline(pipe)
    task = u.AssetImportTask()
    for key, value in {"filename": str(TOOL / "olof-drive.glb"), "destination_path": incoming, "automated": True, "save": False,
                       "replace_existing": True, "options": stack}.items():
        task.set_editor_property(key, value)
    TOOLS.import_asset_tasks([task])
    found = [a.get_asset() for a in REG.get_assets_by_path(incoming, recursive=True) if str(a.asset_class_path.asset_name) == "AnimSequence"]
    if len(found) != 1:
        raise RuntimeError(f"olof-drive.glb made {len(found)} clips")
    length = u.AnimationLibrary.get_sequence_length(found[0])
    if abs(length - data["clip"]["length"]) > 0.05 or found[0].get_editor_property("skeleton").get_path_name().split(".")[0] != SKELETON:
        raise RuntimeError(f"The clip must be {data['clip']['length']} s on {SKELETON}: {length}")
    if ASSETS.does_asset_exist(CLIP):
        ASSETS.delete_asset(CLIP)
    if not ASSETS.rename_asset(found[0].get_path_name().split(".")[0], CLIP):
        raise RuntimeError("Could not save " + CLIP)
    clip = ASSETS.load_asset(CLIP)
    ASSETS.set_metadata_tag(clip, "Lunden.GlbHash", data["glb"])
    if not ASSETS.save_loaded_asset(clip, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + CLIP)
    ASSETS.delete_directory(incoming)
    return clip


def anim_blueprint(clip):
    existing = ASSETS.load_asset(ABP) if ASSETS.does_asset_exist(ABP) else None
    if existing is not None and isinstance(existing, u.AnimBlueprint):
        # #3161: keep the existing AnimBlueprint in place so BP_LundenOlof's reference stays intact
        abp = existing
        ed = GRAPH.get_graph_editor_by_name(abp, "AnimGraph")
        ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() != "AnimGraphNode_Root"])
        events = GRAPH.get_graph_editor_by_name(abp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
        BP.compile_blueprint(abp)
    else:
        if existing is not None and not ASSETS.delete_asset(ABP):
            raise RuntimeError("Could not replace " + ABP)
        factory = u.AnimBlueprintFactory()
        factory.set_editor_property("target_skeleton", ASSETS.load_asset(SKELETON))
        factory.set_editor_property("parent_class", u.AnimInstance)
        folder, name = ABP.rsplit("/", 1)
        abp = TOOLS.create_asset(name, folder, u.AnimBlueprint, factory)
    pp.variables(abp, ABP_VARS)
    BP.compile_blueprint(abp)
    ed = GRAPH.get_graph_editor_by_name(abp, "AnimGraph")
    root, = [n for n in ed.list_all_nodes() if n.get_class().get_name() == "AnimGraphNode_Root"]
    node, link, out, inp = anim_node, pp.link, pp.out, pp.inp

    def var(name):
        return out(ed.add_get_member_variable_node(name, ""), name)

    def at(name, y):
        n = node(ed, "Animation|Sequences|SequenceEvaluator", -1600, y, sequence=clip)
        link(var(name), inp(n, "ExplicitTime"))
        return n

    def mix(a, b, alpha, x, y=0):
        n = node(ed, "Animation|Blends|TwoWayBlend", x, y)
        link(out(a, "Pose"), inp(n, "A"))
        link(out(b, "Pose"), inp(n, "B"))
        link(var(alpha), inp(n, "Alpha"))
        return n

    def leaning(name, y):  # #3097: the grid's four nearest poses, by the lean and then the tilt
        pairs = [mix(at(f"{name}{i}", y + 200 * i), at(f"{name}{i + 1}", y + 200 * i + 200), "LeanK", -1300, y + 200 * i) for i in (0, 2)]
        return mix(*pairs, "RollK", -1100, y)
    pose = mix(mix(leaning("Drive", 0), leaning("Shoulder", 900), "ShoulderK", -900), at("WaveTime", 1800), "WaveK", -750)
    to_cs = ed.create_node_from_name("Animation|ConvertSpaces|LocalToComponent", u.Vector2D(-600, 0), [])
    link(out(pose, "Pose"), inp(to_cs, "LocalPose"))
    ref = u.BoneReference()
    ref.set_editor_property("bone_name", "head")
    head = node(ed, "Animation|SkeletalControls|Transform(Modify)Bone", -300, 0, bone_to_modify=ref,
                rotation_mode=u.BoneModificationMode.BMM_ADDITIVE, rotation_space=u.BoneControlSpace.BCS_BONE_SPACE,
                translation_mode=u.BoneModificationMode.BMM_IGNORE, scale_mode=u.BoneModificationMode.BMM_IGNORE)
    link(out(to_cs, "ComponentPose"), inp(head, "ComponentPose"))
    link(var("HeadRot"), inp(head, "Rotation"))
    to_ls = ed.create_node_from_name("Animation|ConvertSpaces|ComponentToLocal", u.Vector2D(0, 0), [])
    link(out(head, "Pose"), inp(to_ls, "ComponentPose"))
    link(out(to_ls, "Pose"), inp(root, "Result"))
    BP.compile_blueprint(abp)
    broken = [n.get_name() for n in ed.list_nodes_with_errors()]
    if broken or not ASSETS.save_loaded_asset(abp, only_if_is_dirty=False):
        raise RuntimeError("ABP_LundenOlof failed: " + str(broken))
    return abp.generated_class()


def dress(bp, data):
    """Dress(): his look on the avatar, the driving clip instead of the players' motion, his own colours."""
    g, _ = pp.function(bp, "Dress")
    g.branch(inputs.valid(g, g.get("Avatar")))
    look = g.get("Look", AVATAR, g.get("Avatar"))
    g.branch(inputs.valid(g, look))
    sky = g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    bare = g.branch(inputs.valid(g, sky))
    month = g.get("Month", SKY, g.cast(sky, ["CastToActor"], u.Actor.static_class(), u.load_class(None, SKY)))
    first, last = data["look"]["summer"]
    g.set("Summer", g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=month, B=first), B=g.op("LessEqual_IntInt", A=month, B=last)))
    g = join(g, bare)
    look = g.get("Look", AVATAR, g.get("Avatar"))
    g.branch(pp.out(g.run(LOOK + ":ApplyLook", target=look, Code=g.op("SelectString", A=data["look"]["summerCode"], B=data["look"]["code"],
                                                                     bPickA=g.get("Summer"))), "Applied"))
    figure = g.get("Figure", LOOK, look)
    g.run("SkeletalMeshComponent:SetAnimInstanceClass", target=figure, NewClass=ABP + ".ABP_LundenOlof_C")
    for name, colour in data["look"]["colours"].items():
        c = linear(colour)
        g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("Mat", LOOK, look), ParameterName=name,
              Value=f"(R={c[0]:.6f},G={c[1]:.6f},B={c[2]:.6f},A=1.0)")
    g.set("Figure", figure)
    g.set("Dressed", True)


def keep_still(button):
    """A KIND_BUTTON's press still runs the doors' move to its open or shut place: both are where it sits on its parent
    (call it once attached). Left at zero, the first press takes the button and its E box away."""
    root = button.root_component
    at, turn = root.get_editor_property("relative_location"), root.get_editor_property("relative_rotation")
    for name, value in (("OpenLocation", at), ("ClosedLocation", at), ("OpenRotation", turn), ("ClosedRotation", turn)):
        button.set_editor_property(name, value)


def wrapped(line):
    return "<br>".join(textwrap.wrap(line, BUBBLE_CHARS))


def show_bubble(g, shown):
    g.run("Actor:SetActorHiddenInGame", target=g.get("Bubble"), bNewHidden=not shown)
    g.run("SceneComponent:SetHiddenInGame", target=g.get("Words"), NewHidden=not shown, bPropagateToChildren=False)


def greet(bp, data, car_class):
    """Greet(): OlofDriver.greet with main.js's hello and its count (once per arrival, claimScore)."""
    R = data["greeting"]
    g, _ = pp.function(bp, "Greet")
    g.set("Joking", True)
    g.set("Told", False)
    g.set("T", 0.0)
    g.set("Greets", g.op("Add_IntInt", A=g.get("Greets"), B=1))
    g.run(ME + "BookGreet")  # #3183: src/olof.js discoverCreature
    g.set("Hello", g.item(g.get("Hellos"), g.op("RandomIntegerInRange", Min=0, Max=len(R["hello"]) - 1)))
    g.run(ME + "Say", Text=g.get("Hello"))
    g.branch(g.op("Not_PreBool", A=g.get("Scored")))
    g.set("Scored", True)
    g.run(ME + "CountStat", Key="olof", Amount=1)

    # Greeting(DeltaSeconds): E on him, the joke's course, the bubble, and when he can be greeted
    g, p = pp.function(bp, "Greeting", [("DeltaSeconds", pp.REAL)])
    dt = p["DeltaSeconds"]
    g.set("T", g.op("Add_DoubleDouble", A=g.get("T"), B=dt))
    g.set("Wave", g.op("SelectFloat", A=g.op("FMin", A=1.0, B=g.op("Divide_DoubleDouble", A=g.get("T"), B=R["waveSeconds"])),
                       B=g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("Wave"), B=g.op("Divide_DoubleDouble", A=dt, B=R["waveSeconds"]))),
                       bPickA=g.get("Joking")))
    k = g.get("Wave")  # (olof.js ease: smoothstep)
    g.set("WaveK", g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=k),
                        B=g.op("Subtract_DoubleDouble", A=3.0, B=g.op("Multiply_DoubleDouble", A=2.0, B=k))))
    due = g.branch(g.op("BooleanAND", A=g.op("BooleanAND", A=g.get("Joking"), B=g.op("Not_PreBool", A=g.get("Told"))),
                        B=g.op("Greater_DoubleDouble", A=g.get("T"), B=R["jokeAt"])))
    g.set("Told", True)
    g.set("Joke", g.op("RandomIntegerInRange", Min=0, Max=len(R["jokes"]) - 1))
    g.run("TextRenderComponent:K2_SetText", target=g.get("Words"), Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=g.item(g.get("Jokes"), g.get("Joke"))))
    show_bubble(g, True)
    g.run(LOOK + ":SetTalking", target=g.get("Look", AVATAR, g.get("Avatar")), Active=True, Text=g.item(g.get("Jokes"), g.get("Joke")))
    g = join(g, due)
    over = g.branch(g.op("BooleanAND", A=g.get("Joking"), B=g.op("GreaterEqual_DoubleDouble", A=g.get("T"), B=R["jokeAt"] + R["jokeSeconds"])))
    g.set("Joking", False)
    g.set("T", 0.0)
    show_bubble(g, False)
    g = join(g, over)
    # the bubble over his head, turned to the visitor
    head = g.pure("SceneComponent:GetSocketLocation", target=g.get("Figure"), InSocketName="head")
    at = g.op("Add_VectorVector", A=head, B="0,0,%.1f" % BUBBLE_UP)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    yaw = g.pure(M + "BreakRotator", InRot=g.op("FindLookAtRotation", Start=at, Target=eye), result="Yaw")
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Bubble"), NewLocation=at, NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw),
          bSweep=False, bTeleport=True)
    # greetable: at the wheel, parked, nobody of ours in the car. Not through the open passenger door: the seat is in front
    # of him there and is what the web's ray meets, but a button here wins over a seat whatever is nearer
    car = g.get("Car")
    local = g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=car), Location=eye)
    side = g.pure(M + "BreakVector", InVec=local, result="Y")
    at_seat = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=side, B=0.0),
                   B=g.op("Greater_DoubleDouble", A=g.item(g.get("DoorTarget", car_class, car), PASSENGER_DOOR), B=0.5))
    g.set("Greetable", g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("Not_PreBool", A=g.op("BooleanOR", A=g.get("Joking"), B=at_seat)),
                                                   B=g.op("Not_PreBool", A=g.get("Aboard", car_class, car))),
                            B=g.op("EqualEqual_IntInt", A=g.get("State", car_class, car), B=PARKED)))
    g.run("Actor:SetActorEnableCollision", target=g.get("Pick"), bNewActorEnableCollision=g.get("Greetable"))
    g.branch(g.op("NotEqual_IntInt", A=g.get("ChangeCount", DOOR_CLASS, g.get("Button")), B=g.get("Seen")))
    g.set("Seen", g.get("ChangeCount", DOOR_CLASS, g.get("Button")))
    g.branch(g.get("Greetable"))
    g.run(ME + "Greet")


def drive(bp, data, car_class):
    """Drive(DeltaSeconds): OlofDriver.update / pose. Angles in degrees, + to his right (the web's + is to his left)."""
    D, C, deg = data["drive"], data["clip"], 57.29577951308232
    g, p = pp.function(bp, "Drive", [("DeltaSeconds", pp.REAL)])
    dt = g.op("FMin", A=p["DeltaSeconds"], B=0.1)
    car = g.get("Car")

    def fixed(*terms):  # (an operator node types its pins from its links, so two plain numbers cannot feed one: the upright pose's cell)
        return all(isinstance(term, (int, float)) for term in terms)

    def mul(a, b):
        return a * b if fixed(a, b) else g.op("Multiply_DoubleDouble", A=a, B=b)

    def add(a, b):
        return a + b if fixed(a, b) else g.op("Add_DoubleDouble", A=a, B=b)

    def ease(name, want, rate):
        g.set(name, add(g.get(name), mul(g.op("Subtract_DoubleDouble", A=want, B=g.get(name)), g.op("FMin", A=mul(dt, rate), B=1.0))))
    parked = g.op("EqualEqual_IntInt", A=g.get("State", car_class, car), B=PARKED)
    rev = g.get("Reversing", car_class, car)
    # a glance to the side now and then (towards the house while parked)
    g.set("LookT", g.op("Subtract_DoubleDouble", A=g.get("LookT"), B=dt))
    later = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("LookT"), B=0))
    g.set("LookT", g.op("RandomFloatInRange", Min=3.0, Max=8.0))
    glance = g.op("SelectFloat", A=-D["glance"][0] * deg, B=-D["glance"][1] * deg, bPickA=parked)
    g.set("LookTo", g.op("SelectFloat", A=glance, B=0.0, bPickA=g.op("EqualEqual_DoubleDouble", A=g.get("LookTo"), B=0)))
    g = join(g, later)
    car = g.get("Car")
    # over his shoulder while backing up, held with a short look back to the road (olofdrive.js shoulderWeight)
    g.set("RevT", g.op("SelectFloat", A=add(g.get("RevT"), dt), B=0.0, bPickA=rev))
    m, start = g.op("Percent_FloatFloat", A=g.get("RevT"), B=D["forwardEvery"]), D["forwardEvery"] - D["forwardFor"]
    back = g.op("Subtract_DoubleDouble", A=1.0, B=mul(0.9, g.op("Sin", A=mul(g.op("Subtract_DoubleDouble", A=m, B=start), 3.141592653589793 / D["forwardFor"]))))
    weight = g.op("SelectFloat", A=1.0, B=back, bPickA=g.op("Less_DoubleDouble", A=m, B=start))
    ease("ShoulderK", g.op("SelectFloat", A=weight, B=0.0, bPickA=rev), D["shoulderEase"])
    # the visitor's eye from his head, in the car's frame (headToward)
    head = data["poses"]["straight"]["head"]
    camera = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    here = g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=car), Location=camera)
    away = g.node_of(M + "BreakVector", InVec=g.op("Subtract_VectorVector", A=here, B="%.3f,%.3f,%.3f" % tuple(head)))
    x, y, z = (pp.out(away, axis) for axis in "XYZ")
    flat = g.op("VSizeXY", A=here)
    near = g.op("BooleanAND", A=g.op("BooleanAND", A=parked, B=g.op("Not_PreBool", A=rev)), B=g.op("LessEqual_DoubleDouble", A=flat, B=float(D["range"])))
    turn = g.op("FClamp", Value=mul(g.op("DegAtan2", Y=y, X=x), D["headShare"]), Min=-D["maxTurn"] * deg, Max=D["maxTurn"] * deg)
    level = g.op("Sqrt", A=add(mul(x, x), mul(y, y)))
    pitch = g.op("FClamp", Value=mul(g.op("DegAtan2", Y=z, X=level), D["headShare"]), Min=-D["maxPitch"] * deg, Max=D["maxPitch"] * deg)
    g.set("SeesVisitor", g.op("BooleanOR", A=near, B=g.get("Joking")))  # (driverFocus)
    ease("Look", g.op("SelectFloat", A=turn, B=g.op("SelectFloat", A=0.0, B=g.get("LookTo"), bPickA=rev), bPickA=g.get("SeesVisitor")), D["turnEase"])
    ease("Pitch", g.op("SelectFloat", A=pitch, B=0.0, bPickA=g.get("SeesVisitor")), D["turnEase"])
    # the clip's times and the head on the animation
    sweep = g.op("FClamp", Value=mul(add(g.op("Divide_DoubleDouble", A=g.get("SteerAngle", car_class, car), B=D["maxWheel"] * deg), 1.0), C["sweep"] / 2),
                 Min=0.0, Max=float(C["sweep"]))
    g.set("DriveTime", sweep)
    # #3097 bodyMotion: shares of its caps, + back into the seat (starting) and + to his right (a left bend)
    for name, feel, gain, cap in (("Lean", "Accel", D["accel"], D["maxLean"]), ("Roll", "Lateral", D["roll"], D["maxRoll"])):
        g.set(name, g.op("FClamp", Value=mul(g.get(feel, car_class, car), gain / cap), Min=-1.0, Max=1.0))

    def side(name):  # the grid's step from upright: -1, 0 or 1
        return g.op("SelectFloat", A=1.0, B=g.op("SelectFloat", A=-1.0, B=0.0, bPickA=g.op("Less_DoubleDouble", A=g.get(name), B=0.0)),
                    bPickA=g.op("Greater_DoubleDouble", A=g.get(name), B=0.0))

    def grid(over, lean, roll):  # the clip time of a pose on the grid: rows by the tilt, upright (4) in the middle, then the shoulder's nine
        cell = 4.0 + 9 * over
        cell = add(cell, side("Lean")) if lean else cell
        cell = add(cell, mul(side("Roll"), 3.0)) if roll else cell
        return add(g.get("DriveTime"), add(float(C["leanAt"]), mul(cell, float(C["leanStep"]))))
    anim = g.pure("SkeletalMeshComponent:GetAnimInstance", target=g.get("Figure"))
    g.branch(inputs.valid(g, anim))
    typed = g.cast(anim, ["CastToActor"], u.Actor.static_class(), u.load_class(None, ABP + ".ABP_LundenOlof_C"))
    abp = ABP + ".ABP_LundenOlof_C"
    for name, value in {**{f"{n}{i}": grid(over, *c) for over, n in enumerate(("Drive", "Shoulder")) for i, c in enumerate(CORNERS)},
                        "LeanK": g.op("Abs", A=g.get("Lean")), "RollK": g.op("Abs", A=g.get("Roll")), "ShoulderK": g.get("ShoulderK"), "WaveK": g.get("WaveK"), "WaveTime": add(float(C["waveAt"]), g.op("Fraction", A=g.op("Divide_DoubleDouble", A=g.get("T"), B=C["waveSeconds"]))),
                        "HeadRot": g.op("MakeRotator", Roll=mul(g.get("Pitch"), -1.0), Pitch=0.0, Yaw=g.get("Look"))}.items():
        g.set(name, value, abp, typed)


def join(g, other):
    """The chain and the exec pin `other` go on together."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in (g.exec, other):
        pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")
    return g


def events(bp, car_class):
    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.branch(inputs.valid(g, g.get("Car")))
    g.branch(inputs.valid(g, g.get("Avatar")))
    dressed = g.branch(g.op("Not_PreBool", A=g.get("Dressed")))
    g.run(ME + "Dress")
    g = join(g, dressed)
    g.branch(g.get("Dressed"))
    there = g.get("Olof", car_class, g.get("Car"))
    same = g.branch(g.op("NotEqual_BoolBool", A=there, B=g.get("Shown")))
    g.set("Shown", g.get("Olof", car_class, g.get("Car")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Avatar"), bNewHidden=g.op("Not_PreBool", A=g.get("Shown")))
    g.set("Dressed", False)  # (each arrival dresses him for the month, OlofDriver.show)
    for name in ("Scored", "Joking", "Greetable"):  # (OlofDriver.show / hide)
        g.set(name, False)
    g.set("Wave", 0.0)
    show_bubble(g, False)
    g.run("Actor:SetActorEnableCollision", target=g.get("Pick"), bNewActorEnableCollision=False)
    g = join(g, same)
    g.branch(g.get("Shown"))
    g.run(ME + "Greeting", DeltaSeconds=pp.out(tick, "DeltaSeconds"))
    g.run(ME + "Drive", DeltaSeconds=pp.out(tick, "DeltaSeconds"))


def paper():
    """The bubble's white, unlit (the page's bubble is white at any hour)."""
    m = asset_reuse.fresh_material(PAPER)  # #3161: emptied in place, not deleted (Level_kvarteret_interaction uses it)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    lib = u.MaterialEditingLibrary
    white = lib.create_material_expression(m, u.MaterialExpressionConstant3Vector, -300, 0)
    white.set_editor_property("constant", u.LinearColor(.85, .85, .85, 1))
    steady = lib.create_material_expression(m, u.MaterialExpressionMultiply, -100, 0)  # (the same white at any exposure)
    lib.connect_material_expressions(white, "", steady, "A")
    lib.connect_material_expressions(lib.create_material_expression(m, u.MaterialExpressionEyeAdaptationInverse, -300, 200), "", steady, "B")
    lib.connect_material_property(steady, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PAPER)


def assets(car_bp_class):
    """Build what changed; returns BP_LundenOlof's class."""
    data, sign = contract(), signature()
    if all(ASSETS.does_asset_exist(a) for a in (CLIP, ABP, PATH)) and ASSETS.get_metadata_tag(ASSETS.load_asset(PATH), STAMP) == sign:
        return ASSETS.load_asset(PATH).generated_class()
    anim_blueprint(import_clip(data))
    paper()
    if ASSETS.does_asset_exist(PATH):
        bp = ASSETS.load_asset(PATH)
        editor = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in ("Greeting", "Greet", "BookGreet", "Dress", "Drive", "Say", "CountStat"):
            if BP.find_graph(bp, name):
                BP.remove_function_graph(bp, name)
        BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = TOOLS.create_asset(name, folder, u.Blueprint, factory)
    wanted = {"Car": BP.get_object_reference_type(car_bp_class), "Avatar": BP.get_object_reference_type(u.load_class(None, AVATAR)),
              "Figure": BP.get_object_reference_type(u.SkeletalMeshComponent.static_class()), "Dressed": pp.BOOL, "Shown": pp.BOOL,
              "SeesVisitor": pp.BOOL, **{n: pp.REAL for n in ("LookT", "LookTo", "Look", "Pitch", "RevT", "ShoulderK", "WaveK", "DriveTime", "Wave", "T", "Lean", "Roll")},
              **{n: pp.BOOL for n in ("Joking", "Told", "Scored", "Greetable", "Summer")}, **{n: pp.INT for n in ("Seen", "Greets", "Joke")},
              "Hello": pp.STRING, "Hellos": pp.array(pp.STRING), "Jokes": pp.array(pp.STRING), "Button": BP.get_object_reference_type(u.load_class(None, DOOR_CLASS)),
              "Pick": BP.get_object_reference_type(u.Actor.static_class()), "Bubble": BP.get_object_reference_type(u.Actor.static_class()),
              "Words": BP.get_object_reference_type(u.TextRenderComponent.static_class())}
    pp.variables(bp, wanted)
    for name in wanted:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    car_class = car_bp_class.get_path_name()
    say_hud.build(bp)
    count_function(bp)
    dress(bp, data)
    bestiary_greet.function(bp, "figure:olof")  # #3183
    greet(bp, data, car_class)
    drive(bp, data, car_class)
    events(bp, car_class)
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, STAMP, sign)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def place(actors, cls, car, marked, attach):
    """His figure in the driving seat and its controller, both on the car (which stands at the origin, facing +X)."""
    data, still = contract(), u.Rotator(0, 0, 0)
    avatar = marked(actors.spawn_actor_from_class(u.load_class(None, AVATAR), u.Vector(*data["at"]), still), "Olof", "car:olof")
    avatar.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    avatar.set_actor_enable_collision(False)
    avatar.set_actor_hidden_in_game(True)
    attach(avatar, car)
    driver = marked(actors.spawn_actor_from_class(cls, u.Vector(0, 0, 0), still), "Olof vid ratten", "car:olof-driver")
    driver.set_editor_property("Car", car)
    driver.set_editor_property("Avatar", avatar)
    # E on him (his upper body and out through the driver's window), shut until he can be greeted
    R = data["greeting"]
    button = interactable(actors, u.load_class(None, DOOR_CLASS), "car-olof", KIND_BUTTON, R["pick"]["centre"], still, TargetOpen=False, Seconds=.1)
    marked(button, "Hälsa på Olof", "car:olof-use")
    pick = marked(visibility_pick(actors, button, R["label"], "car:olof-pick", R["pick"]["centre"], R["pick"]["half"], still), R["label"], "car:olof-pick")
    pick.set_actor_enable_collision(False)
    attach(button, car)
    keep_still(button)
    # the bubble: a white card with dark words in front of it, facing +X
    card = marked(actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 200), still), "Olofs pratbubbla", "car:olof-bubble")
    comp = card.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(ASSETS.load_asset("/Engine/BasicShapes/Cube"))
    lines = max(len(textwrap.wrap(j, BUBBLE_CHARS)) for j in R["jokes"])
    card.set_actor_scale3d(u.Vector(.01, BUBBLE_CHARS * BUBBLE_SIZE * .56 / 100, (lines * BUBBLE_LINE + 6) / 100))
    comp.set_material(0, ASSETS.load_asset(PAPER))
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", False)
    words = marked(actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(1.2, 0, 200), still), "Olofs skämt", "car:olof-words")
    text = words.text_render
    text.set_editor_properties({"horizontal_alignment": u.HorizTextAligment.EHTA_CENTER, "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER,
                                "world_size": BUBBLE_SIZE, "text_render_color": u.Color(r=24, g=32, b=38, a=255), "cast_shadow": False})
    sign_font.use(text)
    text.set_mobility(u.ComponentMobility.MOVABLE)
    text.set_hidden_in_game(True)
    attach(words, card)
    card.set_actor_hidden_in_game(True)
    for name, value in {"Button": button, "Pick": pick, "Bubble": card, "Words": text, "Hellos": R["hello"], "Jokes": [wrapped(j) for j in R["jokes"]]}.items():
        driver.set_editor_property(name, value)
    return driver
