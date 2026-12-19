"""#3194: cross-faded clips for an animal whose controller plays a baked day (the squirrels' pattern of #2954,
squirrel_motion.py, made reusable).

The figure no longer plays single-node clips. The controller keeps every clip's own time (ClipTimes, advanced by
ClipRates each tick; a clip that does not loop stops at its end) and says which clip shows (ShowClip). A small
AnimBlueprint per skeleton evaluates the clips at those times and cross-fades between them in `fade` s by a cascade of
Blend Poses by bool. An optional overlay clip (the mallards' sleep) is mixed on top by a weight the controller eases
(TwoWayBlend), as the web eases a pose weight. The AnimBlueprint reads its controller through the figure actor's
owner, which the controller sets at BeginPlay (`own`).

    VARS                      the controller's variables
    advance(g, count, dt, once)  each tick: every clip's time on by its rate (`once`: the int variable naming the clip
                              that stops at its end instead of looping)
    start(g, clip, rate, at)  a clip's rate and time (when it comes in)
    own(graph, figure_actor)  BeginPlay: the controller owns the figure's actor
    anim_blueprint(...)       the per-skeleton AnimBlueprint
"""

import unreal as u

import player_parts as pp

ASSETS = u.EditorAssetLibrary
A = "KismetArrayLibrary:"
K = "KismetSystemLibrary:"

VARS = {"ClipTimes": pp.array(pp.REAL), "ClipRates": pp.array(pp.REAL), "ShowClip": pp.INT, "OverlayWeight": pp.REAL}


def advance(g, count, dt, once=None):
    """Every clip's time on by dt x its rate: wrapped at its length, or held at the end for the clip `once` names."""
    for i in range(count):
        t = g.op("Add_DoubleDouble", A=g.item(g.get("ClipTimes"), i), B=g.op("Multiply_DoubleDouble", A=dt, B=g.item(g.get("ClipRates"), i)))
        length = g.op("FMax", A=g.item(g.get("Lengths"), i), B=0.001)
        whole = g.op("Multiply_DoubleDouble", A=length,
                     B=g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=t, B=length))))
        wrapped = g.op("Subtract_DoubleDouble", A=t, B=whole)
        if once is not None:
            held = g.op("FMin", A=t, B=g.op("Subtract_DoubleDouble", A=length, B=0.001))
            wrapped = g.op("SelectFloat", A=held, B=wrapped, bPickA=g.op("EqualEqual_IntInt", A=g.get(once), B=i))
        g.run(A + "Array_Set", TargetArray=g.get("ClipTimes"), Index=i, Item=wrapped)


def start(g, clip, rate, at):
    g.run(A + "Array_Set", TargetArray=g.get("ClipRates"), Index=clip, Item=rate)
    g.run(A + "Array_Set", TargetArray=g.get("ClipTimes"), Index=clip, Item=at)


def own(graph, figure_actor):
    """BeginPlay: the controller owns the actor of its figure, so the figure's AnimBlueprint finds it (GetOwner)."""
    me = graph.pure("ActorComponent:GetOwner", target=graph.pure("Actor:K2_GetRootComponent"))
    graph.run("Actor:SetOwner", figure_actor, NewOwner=me)


def anim_blueprint(path, rig, clips, control_path, fade, overlay=None):
    """The AnimBlueprint at `path` for `rig`'s skeleton: `clips` (in the controller's clip order) evaluated at the
    controller's ClipTimes, the ShowClip one faded in over `fade` s (a bool blend per clip, the first clip at the bottom);
    `overlay` (a clip index) is left out of the cascade and mixed over it by OverlayWeight."""
    folder, name = path.rsplit("/", 1)
    factory = u.AnimBlueprintFactory()
    factory.set_editor_property("target_skeleton", rig.get_editor_property("skeleton"))
    factory.set_editor_property("parent_class", u.AnimInstance)
    factory.set_editor_property("preview_skeletal_mesh", rig)
    abp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.AnimBlueprint, factory)
    if not abp:
        raise RuntimeError("Could not create " + path)
    shown = [i for i in range(len(clips)) if i != overlay]
    pp.variables(abp, {**{f"T{i}": pp.REAL for i in range(len(clips))}, **{f"Is{i}": pp.BOOL for i in shown},
                       "Overlay": pp.REAL})
    control = pp.class_path(control_path)
    ev = pp.events(abp)
    found = [str(n) for n in ev.g.list_available_nodes([]) if str(n).replace(" ", "").endswith("EventBlueprintUpdateAnimation")]
    if not found:
        raise RuntimeError("No Event Blueprint Update Animation action")
    pp.event(ev, abp, found[0], "BlueprintUpdateAnimation", 0)
    owner = ev.pure("Actor:GetOwner", target=ev.pure("AnimInstance:GetOwningActor"))
    ev.branch(ev.pure(K + "IsValid", Object=owner))
    me = ev.cast(owner, ("CastToActor",), u.Actor.static_class(), u.load_class(None, control))
    for i in range(len(clips)):
        ev.set(f"T{i}", ev.item(ev.get("ClipTimes", control, me), i))
    for i in shown:
        ev.set(f"Is{i}", ev.op("EqualEqual_IntInt", A=ev.get("ShowClip", control, me), B=i))
    ev.set("Overlay", ev.op("FClamp", Value=ev.get("OverlayWeight", control, me), Min=0.0, Max=1.0))
    ed = u.BlueprintGraphEditor.get_graph_editor_by_name(abp, "AnimGraph")
    for n in ed.list_all_nodes():
        if n.get_class().get_name() != "AnimGraphNode_Root":
            ed.remove_nodes([n])
    root = [n for n in ed.list_all_nodes() if n.get_class().get_name() == "AnimGraphNode_Root"][0]
    ag = pp.Graph(ed, None, abp)

    def evaluator(i):
        node = ag.named("Animation|Sequences|SequenceEvaluator")
        data = node.get_editor_property("node")
        data.set_editor_property("sequence", clips[i])
        node.set_editor_property("node", data)
        pp.link(ag.get(f"T{i}"), pp.inp(node, "ExplicitTime"))
        return node

    pose = evaluator(shown[0])
    for i in shown[1:]:
        blend = ag.named("Animation|Blends|BlendPosesbybool")
        pp.link(pp.out(evaluator(i), "Pose"), pp.inp(blend, "BlendPose_0"))  # (BlendPose_0: while bActiveValue is true)
        pp.link(pp.out(pose, "Pose"), pp.inp(blend, "BlendPose_1"))
        pp.link(ag.get(f"Is{i}"), pp.inp(blend, "bActiveValue"))
        pp.value(blend, "BlendTime_0", fade)
        pp.value(blend, "BlendTime_1", fade)
        pose = blend
    if overlay is not None:
        mix = ag.named("Animation|Blends|TwoWayBlend")
        pp.link(pp.out(pose, "Pose"), pp.inp(mix, "A"))
        pp.link(pp.out(evaluator(overlay), "Pose"), pp.inp(mix, "B"))
        pp.link(ag.get("Overlay"), pp.inp(mix, "Alpha"))
        pose = mix
    pp.link(pp.out(pose, "Pose"), pp.inp(root, "Result"))
    pp.compiled(abp)
    if not ASSETS.save_loaded_asset(abp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return abp.generated_class()
