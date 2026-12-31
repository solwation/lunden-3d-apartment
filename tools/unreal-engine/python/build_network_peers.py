"""Build #2292's remote figures and snapshot receiver. Run before build_network.py.
run-python.ps1 tools/unreal-engine/python/build_network_peers.py [--check | --force]
Writes BP_LundenPeer, BPC_LundenNetworkPeers and M_LundenPeerBadge in /Game/Lunden/Network.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import peer_swim  # #2707
import peer_held  # #2348
import peer_phone  # #2348
import peer_air
import peer_badge
import life_font  # #3081
import peer_reach  # #2348
import peer_ride  # #2704
import peer_bell  # #3045
import peer_fishing  # #2698
import peer_torch  # #2713
import peer_suit  # #3233
import peer_gym  # #3011
import peer_knock  # #2348
import peer_shot_hit  # #2348
import ride_crash

ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
ROOT = "/Game/Lunden/Network"
PEER = ROOT + "/BP_LundenPeer"
RECEIVER = ROOT + "/BPC_LundenNetworkPeers"
RIG = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar"
LOOK = "/Game/Lunden/Avatar/Looks/BPC_LundenLook"
CAT = "/Game/Lunden/Cats/BP_LundenIndoorCat"  # #2656: the indoor cat's models (build_indoor_cats.py LookOf)
# #2656: src/config.js GHOST_CAT: the carried cat sits on the forearms gripY 1.02 m up and gripZ 0.38 m in front of the
# figure, turned to look back at its carrier (yaw +90: the figure's heading is its yaw + 90, see build_indoor_cats.py)
HELD_CAT_CM = (38.0, 0.0, 102.0)
HELD_CAT_YAW = 90.0
S, A, MAP = "KismetStringLibrary:", "KismetArrayLibrary:", "BlueprintMapLibrary:"
INTERVAL = 0.2  # the web publishes five positions per second
TAG_Z_CM = 198.0  # src/config.js GHOST.tagY (metres)
# #2720: the web badge's score line under the name and its life row above (src/ghostbadge.js: 18 px score and
# name text 22 px, lines 25 px apart on a 64 px badge; colours #ffd76a and #ffb6be). Scaled to the 16 cm name.
BADGE_SIZE_CM = 13.0
SCORE_BELOW_CM = 3.0  # the score's top just under the name's baseline
LIFE_ABOVE_CM = 18.0  # the life row's baseline just over the name
SCORE_COLOUR = (255, 215, 106)
LIFE_COLOUR = (255, 182, 190)
# #2672: the web's invisible pick box round a ghost (src/ghosts.js pick): torso and head, so E aimed at another player
# greets them. It starts 50 cm up: the figures' foot IK traces (Visibility) start at most maxRise 45 cm over the feet.
PICK_EXTENT_CM = (25.0, 25.0, 72.0)  # *guess*: a body's width and depth, from the hips to the top of the head
PICK_CENTRE_Z_CM = 122.0
PLAIN_LOOK = "012340100"  # #2291's plain look when a player sends no appearance
STRINGS = pp.array(pp.STRING)
TAG = "Lunden.NetworkPeerBuild"


def ref(path):
    return u.load_class(None, pp.class_path(path))


def string_eq(g, left, right):
    return g.pure(S + "EqualEqual_StrStr", A=left, B=right)


def split(g, text, delimiter):
    return g.pure(S + "ParseIntoArray", SourceString=text, Delimiter=delimiter, CullEmptyStrings=False)


def local_value(g, name, kind, source):
    if not g.g.add_local_variable(name, kind, ""):
        raise RuntimeError("Could not add local " + name)
    setter = g.at(g.g.add_set_local_variable_node(name))
    g.step(setter)
    pp.feed(setter, name, source)
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def new_figure():
    if ASSETS.does_asset_exist(PEER):
        return pp.fresh_component(PEER, ("ApplyState", "MoveTo", "Advance", *peer_air.FUNCTIONS, "ShowName", "ShowBadge", "FitBadge", "CradleCat", "HoldArms", "ShowHeldCat", "Dress", "Motion", "StartTalking", "StartWave", "StartHug", "StartKiss", "StartReact", "StartMouth", "StartDance", "FigureMesh", "StopEmbrace",
                                         *peer_swim.FUNCTIONS, *peer_ride.FUNCTIONS, *peer_fishing.FUNCTIONS, *peer_torch.FUNCTIONS, *peer_gym.FUNCTIONS, *peer_suit.FUNCTIONS,
                                         *peer_held.FUNCTIONS, *peer_phone.FUNCTIONS,
                                         *peer_reach.FUNCTIONS, *peer_knock.FUNCTIONS, *peer_shot_hit.FUNCTIONS, *ride_crash.PEER_FUNCTIONS))
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset("BP_LundenPeer", ROOT, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create " + PEER)
    return bp


def visual_components(bp, rig):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    existing = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    root = existing.get("DefaultSceneRoot", handles[0])

    def component(name, cls, parent=root):
        handle = existing.get(name)
        if handle is None:
            handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls, blueprint_context=bp))
            if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text(name)):
                raise RuntimeError(f"Could not add {name} to {PEER}: {reason}")
            existing[name] = handle
        return lib.get_object(sub.k2_find_subobject_data_from_handle(handle))

    child = component("Figure", u.ChildActorComponent)
    child.set_editor_property("child_actor_class", rig)
    proxy = component("FallbackFigure", u.StaticMeshComponent)
    proxy.set_editor_property("static_mesh", None if rig else ASSETS.load_asset("/Engine/BasicShapes/Cylinder"))
    proxy.set_editor_property("relative_scale3d", u.Vector(.4, .4, 1.75))
    proxy.set_editor_property("relative_location", u.Vector(0, 0, 87.5))
    proxy.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    cat = component("HeldCat", u.SkeletalMeshComponent)
    cat.set_editor_property("relative_location", u.Vector(*HELD_CAT_CM))
    cat.set_editor_property("relative_rotation", u.Rotator(roll=0.0, pitch=0.0, yaw=HELD_CAT_YAW))
    cat.set_editor_property("visible", False)
    cat.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    cat.set_editor_property("animation_mode", u.AnimationMode.ANIMATION_SINGLE_NODE)
    peer_ride.components(component, lambda name: existing[name])  # #2704: the vehicle under a rider; #3045: its turning parts
    peer_fishing.components(component)  # #2698: rod, float and line
    peer_torch.components(component, lambda name: existing[name])  # #2713: the flashlight in the hand
    peer_swim.components(component)  # #3036: the diving mask
    peer_held.components(component)  # #2348: what they hold
    peer_phone.components(component, peer_phone.import_meshes())  # #2348: typing or away
    pick = component("Pick", u.BoxComponent)  # #2672: query only, blocks only the hand's view ray (Visibility)
    pick.set_editor_property("box_extent", u.Vector(*PICK_EXTENT_CM))
    pick.set_editor_property("relative_location", u.Vector(0, 0, PICK_CENTRE_Z_CM))
    pick.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    pick.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    pick.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
    pick.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)
    pick.set_editor_property("hidden_in_game", True)
    tag = component("NameTag", u.TextRenderComponent)
    tag.set_editor_property("relative_location", u.Vector(0, 0, TAG_Z_CM))
    tag.set_editor_property("horizontal_alignment", u.HorizTextAligment.EHTA_CENTER)
    tag.set_editor_property("world_size", 16.0)
    tag.set_editor_property("text", u.Text(""))
    peer_badge.background(component("BadgeBacking", u.StaticMeshComponent, existing["NameTag"]))
    # Children of the name, so they follow its avatar height and its turn towards the camera.
    for name, z, align, colour in (("ScoreTag", -SCORE_BELOW_CM, u.VerticalTextAligment.EVRTA_TEXT_TOP, SCORE_COLOUR),
                                   ("LifeTag", LIFE_ABOVE_CM, u.VerticalTextAligment.EVRTA_TEXT_BOTTOM, LIFE_COLOUR)):
        line = component(name, u.TextRenderComponent, existing["NameTag"])
        line.set_editor_property("relative_location", u.Vector(0, 0, z))
        line.set_editor_property("horizontal_alignment", u.HorizTextAligment.EHTA_CENTER)
        line.set_editor_property("vertical_alignment", align)
        line.set_editor_property("world_size", BADGE_SIZE_CM)
        line.set_editor_property("text_render_color", u.Color(r=colour[0], g=colour[1], b=colour[2], a=255))
        line.set_editor_property("text", u.Text(""))
        if name == "LifeTag" and life_font.font():  # #3081: the engine font has no heart
            line.set_editor_property("font", life_font.font())


def child_actor(g, rig):
    actor = g.get("ChildActor", "/Script/Engine.ChildActorComponent", g.get("Figure"))
    return g.cast(actor, ["CastToActor", "Cast To Actor"], u.Actor.static_class(), rig)


def figure_graphs(bp, rig, look):
    pp.variables(bp, {
        "PeerId": pp.STRING, "DisplayName": pp.STRING, "ShownLabel": pp.STRING, "Appearance": pp.STRING, "Away": pp.BOOL,
        "ShownScore": pp.STRING, "ShownLife": pp.STRING,
        "Crouch": pp.BOOL, "Pose": pp.INT, "ViewPitch": pp.REAL, "HeadYaw": pp.REAL,
        "HasTarget": pp.BOOL, "StartFeet": pp.VEC, "TargetFeet": pp.VEC, "StartTurn": pp.ROT,
        "TargetTurn": pp.ROT, "Progress": pp.REAL, "SpeedCm": pp.REAL, "CatBreed": pp.INT, "CatCoat": pp.INT,
    })
    pp.variables(bp, peer_swim.VARIABLES)  # #2707 (Dress sets TagZ)
    pp.variables(bp, peer_ride.VARIABLES)  # #2704 (Motion reads RideKind)
    pp.variables(bp, peer_knock.VARIABLES)  # #2348 (Motion reads KnockOn, KnockSink)
    pp.variables(bp, ride_crash.PEER_VARIABLES)  # #3486 (Motion reads CrashOn, CrashSink)
    own = pp.class_path(PEER) + ":"
    peer_badge.layout(bp, local_value, string_eq)
    g, p = pp.function(bp, "ShowName", [("Encoded", pp.STRING)])
    text = p["Encoded"]
    for key, char in (("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")):
        text = g.pure(S + "Replace", SourceString=text, From=key, To=char, SearchCase="CaseSensitive")
    g.set("DisplayName", g.op("SelectString", A="Anonym", B=text, bPickA=string_eq(g,text,"")))
    name = g.get("DisplayName")
    away_name = g.pure(S + "Concat_StrStr", A=name, B=" (borta)")
    label = g.op("SelectString", A=away_name, B=name, bPickA=g.get("Away"))
    g.branch(g.op("Not_PreBool", A=string_eq(g, label, g.get("ShownLabel"))))
    g.set("ShownLabel", label)
    g.run("TextRenderComponent:K2_SetText", g.get("NameTag"), Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=label))
    g.run(own + "FitBadge")

    # #2720: the launcher formats both lines (unreal/Launcher/PlayerRoom.cs PeerBadge); empty hides a line.
    g, p = pp.function(bp, "ShowBadge", [("Life", pp.STRING), ("Score", pp.STRING)])
    same = g.op("BooleanAND", A=string_eq(g, p["Life"], g.get("ShownLife")), B=string_eq(g, p["Score"], g.get("ShownScore")))
    g.branch(g.op("Not_PreBool", A=same))
    g.set("ShownLife", p["Life"])
    g.set("ShownScore", p["Score"])
    # #3081: the life row's font draws its heart on ¤ (life_font.py)
    life = g.pure(S + "Replace", SourceString=p["Life"], From=life_font.HEART, To=life_font.STAND_IN, SearchCase="CaseSensitive")
    for line, value in (("ScoreTag", p["Score"]), ("LifeTag", life)):
        g.run("TextRenderComponent:K2_SetText", g.get(line), Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=value))
    g.run(own + "FitBadge")

    # #2957: the avatar's arms round a carried cat (src/ghostcat.js GhostCat.hands): BPC_LundenLook's CarryCat and the cat's
    # size for the cradle's width (avatar_social.py StepCarryCat)
    g, p = pp.function(bp, "CradleCat", [("On", pp.BOOL), ("Scale", pp.REAL)])
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.set("CarryCatScale", p["Scale"], pp.class_path(LOOK), clothing)
        g.set("CarryCat", g.op("SelectFloat", A=1.0, B=0.0, bPickA=p["On"]), pp.class_path(LOOK), clothing)

    # #2348: a held thing or weapon (ShowHeld) keeps the figure's living rest from crossing its arms (src/avatar.js: only
    # free hands, avatar_idle.py IdleArmsBusy)
    g, p = pp.function(bp, "HoldArms", [("On", pp.BOOL)])
    if rig and look:
        avatar = child_actor(g, rig)
        g.set("IdleArmsBusy", p["On"], pp.class_path(LOOK), g.get("Look", pp.class_path(RIG), avatar))

    # #2656: the carried cat's look (src/ghostcat.js GhostCat.set): the web's breed and coat indices, -1 for none. A kitten
    # shows the grown cat of its breed and coat; a look without an Unreal model (Miele) shows none. #2957: its Held clip
    # (src/cat.js createHeldCatVisual's held pose), held in the figure's arms (CradleCat).
    g, p = pp.function(bp, "ShowHeldCat", [("Breed", pp.INT), ("Coat", pp.INT), ("Kitten", pp.BOOL)])
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=p["Breed"], B=g.get("CatBreed")),
                                         B=g.op("EqualEqual_IntInt", A=p["Coat"], B=g.get("CatCoat")))))
    g.set("CatBreed", p["Breed"])
    g.set("CatCoat", p["Coat"])
    g.run("SceneComponent:SetVisibility", g.get("HeldCat"), bNewVisibility=False, bPropagateToChildren=False)
    g.run(pp.class_path(PEER) + ":CradleCat", On=False, Scale=1.0)
    cat = ref(CAT)
    if cat:
        g.branch(g.op("GreaterEqual_IntInt", A=p["Breed"], B=0))
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=cat.get_path_name())
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), cat)
        look_of = g.node_of(pp.class_path(CAT) + ":LookOf", typed, Breed=p["Breed"], Coat=p["Coat"])
        g.branch(pp.out(look_of, "Found"))
        g.run("SkeletalMeshComponent:SetSkeletalMeshAsset", g.get("HeldCat"), NewMesh=pp.out(look_of, "Mesh"))
        g.run("SkeletalMeshComponent:PlayAnimation", g.get("HeldCat"), NewAnimToPlay=pp.out(look_of, "Clip"), bLooping=True)
        g.run("SceneComponent:SetVisibility", g.get("HeldCat"), bNewVisibility=True, bPropagateToChildren=False)
        g.run(pp.class_path(PEER) + ":CradleCat", On=True, Scale=pp.out(look_of, "Size"))

    g, p = pp.function(bp, "Dress", [("Code", pp.STRING)])
    code = g.op("SelectString", A=PLAIN_LOOK, B=p["Code"], bPickA=string_eq(g,p["Code"],""))
    g.branch(g.op("Not_PreBool", A=string_eq(g, g.get("Appearance"), code)))
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        dressed = g.run(pp.class_path(LOOK) + ":ApplyLook", clothing, Code=code)
        g.branch(pp.out(dressed, "Applied"))
        # src/ghosts.js positions the tag 1.8 m higher per unit of additional height scale.
        height = g.get("HeightScale", pp.class_path(RIG), avatar)
        extra = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=height, B=1), B=180)
        position = g.op("MakeVector", Z=g.op("Add_DoubleDouble", A=extra, B=TAG_Z_CM))
        g.run("SceneComponent:K2_SetRelativeLocation", g.get("NameTag"), NewLocation=position, bSweep=False, bTeleport=True)
        g.set("TagZ", g.op("Add_DoubleDouble", A=extra, B=TAG_Z_CM))  # #2707: SwimStep lowers the tag with a swimmer
    g.set("Appearance", code)

    peer_swim.install(bp, rig, RIG, child_actor)  # #2707: SwimStep (Wet is read by Motion)
    g, _ = pp.function(bp, "Motion")
    if rig:
        avatar = child_actor(g, rig)
        g.run("Actor:SetActorEnableCollision", avatar, bNewActorEnableCollision=False)
        # #2707: a swimming figure's legs neither walk nor crouch (the web passes crouch 0 to a swimmer; the clips swim)
        # #2704: a rider's legs do not walk either, and a cyclist sits on the saddle (peer_ride.py)
        still = g.op("BooleanOR", A=g.get("Wet"), B=peer_ride.riding(g))
        crouched = g.op("SelectFloat", A=1, B=0, bPickA=g.op("BooleanAND", A=g.get("Crouch"), B=g.op("Not_PreBool", A=still)))
        crouched = g.op("FMax", A=crouched, B=g.get("KnockSink"))  # #2348: a knocked-out figure sinks (peer_knock.py)
        crouched = g.op("FMax", A=crouched, B=g.get("CrashSink"))  # #3486: thrown off a bicycle (ride_crash.py)
        if look:  # #2348: the squat of a reach for a low thing (src/avatarreach.js crouch)
            dressed_look = g.get("Look", pp.class_path(RIG), avatar)
            crouched = g.op("FMax", A=crouched, B=g.get("ReachCrouch", pp.class_path(LOOK), dressed_look))
        # (#2348: a knocked-out figure lies where it fell while its network place moves on)
        g.run(pp.class_path(RIG) + ":SetMotion", avatar, InSpeed=g.op("SelectFloat", A=0, B=g.get("SpeedCm"),
                                                                      bPickA=g.op("BooleanOR", A=still, B=g.op("BooleanOR", A=g.get("KnockOn"), B=g.get("CrashOn")))),
              InCrouch=crouched,
              InAirborne=False, InPose=peer_ride.motion_pose(g))
        if look:
            clothing = g.get("Look", pp.class_path(RIG), avatar)
            g.run(pp.class_path(LOOK) + ":SetLookAngles", clothing, InYaw=g.get("HeadYaw"), InPitch=g.get("ViewPitch"))

    peer_ride.install(bp, rig, RIG, child_actor)  # #2704: ShowRide, RideStep (after Motion, which ShowRide calls)
    peer_fishing.install(bp)  # #2698: ShowFishing, FishingStep (after LoadRideMesh)
    peer_held.install(bp, rig, RIG, LOOK if look else None, child_actor)  # #2348: PickHeld, HeldStep
    peer_torch.install(bp)  # #2713: ShowHeld, TorchStep
    peer_suit.install(bp, PEER, rig, RIG, LOOK, child_actor)  # #3233: ShowSuit, SuitStep
    peer_phone.install(bp, rig, RIG, LOOK if look else None, child_actor)  # #2348: PhoneStep (after ShowHeld, ShowSuit)
    peer_reach.install(bp, rig, RIG, LOOK if look else None, child_actor)  # #2348: StartReach, ReachStep
    peer_air.install(bp, rig, RIG, child_actor)  # #2348: ShowJetpack, TakeOffStep
    peer_knock.install(bp, rig, RIG, LOOK if look else None, child_actor)  # #2348: ShowLives, KnockStep
    peer_shot_hit.install(bp, rig, RIG, LOOK if look else None, child_actor)  # #2348: ShowShotHit (our hit, BP_LundenNerf.OnHit)
    ride_crash.peer(bp, rig, RIG, LOOK if look else None, child_actor)  # #3486: ShowCrash, CrashStep

    # #2671: animate the remote avatar's mouth and head nod while speaking/chatting
    g, p = pp.function(bp, "StartTalking", [("Text", pp.STRING)])
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.run(pp.class_path(LOOK) + ":SetTalking", clothing, Active=True, Text=p["Text"])

    # #2672: a greeting from this player (the room's { t: 'g' }): its figure waves (src/ghosts.js Ghost.wave)
    g, _ = pp.function(bp, "StartWave")
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.run(pp.class_path(LOOK) + ":StartWave", clothing)

    # #2672: the room's accepted hug (src/ghosts.js startHug / poseHug): the figure turns to the partner's feet and steps in
    g, p = pp.function(bp, "StartHug", [("Toward", pp.VEC)])
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.run(pp.class_path(LOOK) + ":StartHug", clothing, Toward=p["Toward"], Moves=True)

    # #2995: the room's accepted kiss (src/ghosts.js startKiss): the figure turns to the partner and leans in; StopEmbrace
    # lets go early (updateHugs / updateKisses: the partner walked off, left or drew a weapon)
    g, p = pp.function(bp, "StartKiss", [("Toward", pp.VEC), ("Reach", pp.REAL)])
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.run(pp.class_path(LOOK) + ":StartKiss", clothing, Toward=p["Toward"], Moves=True, Reach=p["Reach"])
    # #2996: a BIO reaction from the room (src/ghosts.js startReact): kind Kind of REACT.kinds on the figure
    g, p = pp.function(bp, "StartReact", [("Kind", pp.INT)])
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.run(pp.class_path(LOOK) + ":StartReact", clothing, Kind=p["Kind"])
    # #3224: a sip / bite from the room (src/ghosts.js 'snd': startMouth): the arm to the mouth (0 sip, 1 bite)
    g, p = pp.function(bp, "StartMouth", [("Kind", pp.INT)])
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.run(pp.class_path(LOOK) + ":StartMouth", clothing, Kind=p["Kind"])
    # #3026: the dance of the room's `dn` (src/ghosts.js this.dance): 0 none, 1 floss, 2 Gangnam Style
    g, p = pp.function(bp, "StartDance", [("Kind", pp.INT)])
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.run(pp.class_path(LOOK) + ":StartDance", clothing, Kind=p["Kind"])
    peer_gym.build(bp, rig, look, child_actor, RIG, LOOK)  # #3011: SetGym, the gym pose's hands
    # #3232: the drawn body's skeletal mesh, for what is worn on it
    g, _ = pp.function(bp, "FigureMesh", outputs=[("Mesh", BP.get_object_reference_type(u.SceneComponent.static_class()))])
    if rig and look:
        avatar = child_actor(g, rig)
        g.ret(Mesh=g.get("Figure", pp.class_path(LOOK), g.get("Look", pp.class_path(RIG), avatar)))
    g, _ = pp.function(bp, "StopEmbrace")
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(RIG), avatar)
        g.run(pp.class_path(LOOK) + ":StopEmbrace", clothing)

    g, p = pp.function(bp, "MoveTo", [("Feet", pp.VEC), ("Turn", pp.ROT)])
    # Same position on heartbeat/name/away updates must not restart an in-flight interpolation.
    same = g.op("BooleanAND", A=g.op("EqualEqual_VectorVector", A=g.get("TargetFeet"), B=p["Feet"], ErrorTolerance=.001),
                B=g.op("EqualEqual_RotatorRotator", A=g.get("TargetTurn"), B=p["Turn"], ErrorTolerance=.001))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.get("HasTarget"), B=same)))
    peer_air.take_off(g, p["Feet"], INTERVAL)  # #2348 (before the targets change)
    g.set("StartFeet", g.pure("Actor:K2_GetActorLocation"))
    g.set("StartTurn", g.pure("Actor:K2_GetActorRotation"))
    g.set("TargetFeet", p["Feet"])
    g.set("TargetTurn", p["Turn"])
    new = g.branch(g.get("HasTarget"))
    distance = g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=p["Feet"], B=g.get("StartFeet")))
    g.set("SpeedCm", g.op("Divide_DoubleDouble", A=distance, B=INTERVAL))
    g.set("Progress", g.op("SelectFloat", A=-peer_air.HOLD, B=0.0, bPickA=g.get("TakeHeld")))
    peer_knock.note_move(g)  # #2348: a teleport, for the knockout
    first = g.fork(new, 500)
    first.set("HasTarget", True)
    first.set("Progress", 1)
    first.run("Actor:K2_SetActorLocationAndRotation", NewLocation=p["Feet"], NewRotation=p["Turn"], bSweep=False, bTeleport=True)

    g, p = pp.function(bp, "Advance", [("Seconds", pp.REAL)])
    g.branch(g.op("BooleanAND", A=g.get("HasTarget"), B=g.op("Less_DoubleDouble", A=g.get("Progress"), B=1)))
    elapsed = g.op("Add_DoubleDouble", A=g.get("Progress"), B=g.op("Divide_DoubleDouble", A=p["Seconds"], B=INTERVAL))
    g.set("Progress", g.op("FClamp", Value=elapsed, Min=-peer_air.HOLD, Max=1))
    g.run(own + "TakeOffStep")
    alpha = lambda: g.op("FClamp", Value=g.get("Progress"), Min=0, Max=1)  # #2348: below 0 the take-off waits
    feet = g.op("VLerp", A=g.get("StartFeet"), B=g.get("TargetFeet"), Alpha=alpha())
    turn = g.op("RLerp", A=g.get("StartTurn"), B=g.get("TargetTurn"), Alpha=alpha(), bShortestPath=True)
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=feet, NewRotation=turn, bSweep=False, bTeleport=True)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=alpha(), B=1))
    g.set("SpeedCm", 0)
    g.run(own + "Motion")

    g, p = pp.function(bp, "ApplyState", [("Fields", STRINGS)])
    fields = p["Fields"]
    field = lambda i: g.item(fields, i)
    number = lambda i: g.pure(S + "Conv_StringToDouble", InString=field(i))
    g.set("PeerId", field(0))
    g.set("Away", string_eq(g, field(9), "1"))
    g.set("Crouch", string_eq(g, field(8), "1"))
    g.set("Pose", g.pure(S + "Conv_StringToInt", InString=field(10)))
    g.set("ViewPitch", number(7))
    g.set("HeadYaw", number(11))
    g.run(own + "ShowName", Encoded=field(1))
    feet = g.op("MakeVector", X=number(3), Y=number(4), Z=number(5))
    g.run(own + "MoveTo", Feet=feet, Turn=g.op("MakeRotator", Yaw=number(6)))
    g.run(own + "ShowJetpack", Mode=0)  # #2348 (after MoveTo, which reads the last one; ReadJetpack sets a wearer's)
    g.run(own + "Dress", Code=field(2))
    g.run(own + "Motion")

    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.run(own + "Advance", Seconds=pp.out(tick, "DeltaSeconds"))
    g.run(own + "SwimStep", Seconds=pp.out(tick, "DeltaSeconds"))  # #2707
    g.run(own + "RideStep", Seconds=pp.out(tick, "DeltaSeconds"))  # #2704 (after SwimStep: a rider's height wins)
    g.run(own + "KnockStep", Seconds=pp.out(tick, "DeltaSeconds"))  # #2348 (after RideStep: where it fell, toppled)
    g.run(own + "CrashStep", Seconds=pp.out(tick, "DeltaSeconds"))  # #3486 (after KnockStep: where it was thrown)
    g.run(own + "FishingStep", Seconds=pp.out(tick, "DeltaSeconds"))  # #2698 (after RideStep: the hand where the body is)
    g.run(own + "TorchStep")  # #2713 (the same hand)
    g.run(own + "HeldStep")  # #2348 (after TorchStep: the lamp follows the wrist)
    g.run(own + "WeaponStep")  # #2348: the weapon's prop in that hand
    g.run(own + "PhoneStep")  # #2348
    g.run(own + "ReachStep")  # #2348
    g.run(own + "SuitStep")  # #3233
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera))
    label = g.get("NameTag")
    facing = g.op("FindLookAtRotation", Start=g.pure("SceneComponent:K2_GetComponentLocation",label),
                  Target=g.pure("PlayerCameraManager:GetCameraLocation",camera))
    g.run("SceneComponent:K2_SetWorldRotation", label, NewRotation=facing, bSweep=False, bTeleport=True)
    # #3445: only this local camera loses the overlapping visual. Keep ticking the peer and
    # its child, and leave the Visibility query box, pose and all room state intact.
    if rig and look:
        mesh = g.pure(own + "FigureMesh", result="Mesh")
        g.branch(g.pure("KismetSystemLibrary:IsValid", Object=mesh))
        eye = g.pure("PlayerCameraManager:GetCameraLocation", camera)
        hips = g.pure("SceneComponent:GetSocketLocation", mesh, InSocketName="hips")
        neck = g.pure("SceneComponent:GetSocketLocation", mesh, InSocketName="head")
        # Same head centre and player radius as src/ghosts.js cameraInside (metres to cm).
        head = g.op("Add_VectorVector", A=neck, B=g.op("MakeVector", Z=10.0))
        closest = g.op("FindClosestPointOnSegment", Point=eye, SegmentStart=hips, SegmentEnd=head)
        inside = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=eye, V2=closest), B=22.0)
        g.run("Actor:SetActorHiddenInGame", bNewHidden=inside)
        g.run("Actor:SetActorHiddenInGame", child_actor(g, rig), bNewHidden=inside)
    pp.compiled(bp)


def receiver_graphs(bp):
    peer_type = BP.get_object_reference_type(ref(PEER))
    pp.variables(bp, {"Peers": BP.get_map_type(pp.STRING, peer_type), "Seen": STRINGS, "SelfId": pp.STRING,
                      # #3002: the players aiming a billiard cue: id -> (dx, dz, w), the web's `cq` (BP_LundenBilliards draws them)
                      "Cues": BP.get_map_type(pp.STRING, pp.VEC), "Dancers": pp.INT,
                      # #3232: the shown players with a jetpack, 1 worn / 2 thrusting (BP_LundenJetpack draws them: jetpack_peers.py)
                      "Packs": BP.get_map_type(pp.STRING, pp.INT)})
    own = pp.class_path(RECEIVER) + ":"
    g, p = pp.function(bp, "FindOrSpawnPeer", [("Id", pp.STRING)], [("Figure", peer_type)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    actor = pp.out(found, "Value")
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=actor))
    g.ret(Figure=actor)
    new = g.fork(absent, 450)
    action = next((str(n) for n in new.g.list_available_nodes([])
                   if str(n).replace(" ", "").lower().endswith("spawnactorfromclass")), None)
    if not action:
        raise RuntimeError("Missing Spawn Actor from Class in the receiver graph")
    spawn = new.named(action)
    pp.feed(spawn, "Class", pp.class_path(PEER))
    pp.feed(spawn, "SpawnTransform", new.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    new.step(spawn)
    made = pp.out(spawn, "ReturnValue")
    new.branch(new.pure("KismetSystemLibrary:IsValid", Object=made))
    new.run(MAP + "Map_Add", TargetMap=new.get("Peers"), Key=p["Id"], Value=made)
    new.ret(Figure=made)

    g, p = pp.function(bp, "ReadPeer", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=12))
    key = g.item(fields, 0)
    g.branch(g.op("Not_PreBool", A=g.op("BooleanOR", A=string_eq(g,key,""), B=string_eq(g,key,g.get("SelfId")))))
    fig = pp.out(g.run(own + "FindOrSpawnPeer", Id=key), "Figure")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=fig))
    g.run(pp.class_path(PEER) + ":ApplyState", fig, Fields=fields)
    g.run(A + "Array_AddUnique", TargetArray=g.get("Seen"), NewItem=key)

    # #2720: "b", id, life line, score line. A figure without a position has no actor and so no tag.
    g, p = pp.function(bp, "ReadBadge", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=4),
                  B=string_eq(g, g.item(fields, 0), "b")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":ShowBadge", figure, Life=g.item(fields, 2), Score=g.item(fields, 3))

    # #2656: "k", id, breed, coat, kitten (0/1): the carried cat's look, -1 for none (unreal/Launcher/PlayerRoom.cs)
    g, p = pp.function(bp, "ReadHeldCat", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=5),
                  B=string_eq(g, g.item(fields, 0), "k")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":ShowHeldCat", figure, Breed=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2)),
          Coat=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 3)), Kitten=string_eq(g, g.item(fields, 4), "1"))

    # #2704: "v", id, kind (0 none, 1 bicycle, 2 e-scooter, #3486 3 on the ground), Unreal yaw: the vehicle under the figure (PlayerRoom.cs PeerRide)
    g, p = pp.function(bp, "ReadRide", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=4),
                  B=string_eq(g, g.item(fields, 0), "v")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    # #3486: kind 3: thrown off by a wall, the yaw the way the body lies (ride_crash.py); no vehicle under it
    down = g.op("EqualEqual_IntInt", A=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2)), B=3)
    g.run(pp.class_path(PEER) + ":ShowCrash", figure, Down=down, Lie=g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 3)))
    g.run(pp.class_path(PEER) + ":ShowRide", figure,
          Kind=g.op("SelectInt", A=0, B=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2)), bPickA=down),
          Yaw=g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 3)))

    # #2698: "fl", id, float 0 / 1, x, y, z (Unreal cm), bite 0 / 1, rod 0 / 1: their rod, float and line (PlayerRoom.cs PeerFloat)
    g, p = pp.function(bp, "ReadFloat", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=8),
                  B=string_eq(g, g.item(fields, 0), "fl")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    axis = lambda n: g.pure(S + "Conv_StringToDouble", InString=g.item(fields, n))  # noqa: E731
    g.run(pp.class_path(PEER) + ":ShowFishing", figure, Shown=string_eq(g, g.item(fields, 2), "1"),
          At=g.op("MakeVector", X=axis(3), Y=axis(4), Z=axis(5)), Bite=string_eq(g, g.item(fields, 6), "1"),
          Rod=string_eq(g, g.item(fields, 7), "1"))

    # #2713: "i", id, the web's `hi` key or empty: what the figure holds (PlayerRoom.cs PeerHeld); the flashlight is shown
    g, p = pp.function(bp, "ReadHeld", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=3),
                  B=string_eq(g, g.item(fields, 0), "i")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":ShowHeld", figure, Key=g.item(fields, 2))

    # #3002: "cq", id, shown 0 / 1, dx, dz, w: their billiard cue while aiming (PlayerRoom.cs PeerCue), kept in Cues
    g, p = pp.function(bp, "ReadCue", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=6),
                  B=string_eq(g, g.item(fields, 0), "cq")))
    stopped = g.branch(g.op("BooleanAND", A=string_eq(g, g.item(fields, 2), "1"),
                            B=g.op("Not_PreBool", A=string_eq(g, g.item(fields, 1), g.get("SelfId")))))
    number = lambda n: g.pure(S + "Conv_StringToDouble", InString=g.item(fields, n))  # noqa: E731
    g.run(MAP + "Map_Add", TargetMap=g.get("Cues"), Key=g.item(fields, 1), Value=g.op("MakeVector", X=number(3), Y=number(4), Z=number(5)))
    for chain, aiming in ((g, True), (g.fork(stopped, 600), False)):  # #2348: peer_held.py hides their held cue
        found = chain.node_of(MAP + "Map_Find", TargetMap=chain.get("Peers"), Key=chain.item(fields, 1))
        figure = pp.out(found, "Value")
        chain.branch(chain.pure("KismetSystemLibrary:IsValid", Object=figure))
        chain.set("CueAiming", aiming, pp.class_path(PEER), figure)

    # #3026: "dn", id, dance (0 none, 1 floss, 2 Gangnam Style): the figure dances; Dancers counts them (the booth's lamp)
    g, p = pp.function(bp, "ReadDance", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=3),
                  B=string_eq(g, g.item(fields, 0), "dn")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":StartDance", figure, Kind=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2)))
    g.branch(g.op("Greater_IntInt", A=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2)), B=0))
    g.set("Dancers", g.op("Add_IntInt", A=g.get("Dancers"), B=1))

    # #2348: "ty", id, 1 / 0: that player types in the chat (PlayerRoom.cs, src/chat.js "skriver…"): peer_phone.py
    g, p = pp.function(bp, "ReadTyping", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=3),
                  B=string_eq(g, g.item(fields, 0), "ty")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.set("Typing", string_eq(g, g.item(fields, 2), "1"), pp.class_path(PEER), figure)

    peer_reach.receiver_graph(bp, PEER)  # #2348: "rc" rows
    peer_knock.receiver_graph(bp, PEER)  # #2348: "lv" rows

    # #3011: "gx", id, kind, phase (0 0 when not training): the figure's hands on the apparatus (peer_gym.py)
    g, p = pp.function(bp, "ReadGym", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=4),
                  B=string_eq(g, g.item(fields, 0), "gx")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":SetGym", figure, Kind=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2)),
          Phase=g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 3)))

    # #3011: "bp", id, pump (0 … 1, 0 when absent): the figure's upper arms swell with the arm pump (peer_gym.py SetPump)
    g, p = pp.function(bp, "ReadPump", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=3),
                  B=string_eq(g, g.item(fields, 0), "bp")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":SetPump", figure, Value=g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 2)))

    # #3232: "jp", id, jetpack (0 none, 1 worn, 2 thrusting): the wearers, listed again by every packet
    g, p = pp.function(bp, "ReadJetpack", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=3),
                  B=string_eq(g, g.item(fields, 0), "jp")))
    mode = g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2))
    g.branch(g.op("Greater_IntInt", A=mode, B=0))
    g.run(MAP + "Map_Add", TargetMap=g.get("Packs"), Key=g.item(fields, 1), Value=mode)
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":ShowJetpack", figure, Mode=mode)  # #2348: the figure's own pose

    # #3233: "sp", id, 1 / 0: the Spider-Man suit on that player (src/ghosts.js setSuit)
    g, p = pp.function(bp, "ReadSuit", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=3),
                  B=string_eq(g, g.item(fields, 0), "sp")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":ShowSuit", figure, On=string_eq(g, g.item(fields, 2), "1"))

    # #3233: "am", id, mode (0 on the ground, 1 flying, 2 swinging, 3 climbing): the figure's air pose (peer_air.py ShowAir)
    g, p = pp.function(bp, "ReadAir", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=3),
                  B=string_eq(g, g.item(fields, 0), "am")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    mode = g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2))
    g.run(pp.class_path(PEER) + ":ShowAir", figure, Mode=g.op("SelectInt", A=mode, B=0, bPickA=g.op("BooleanAND",
          A=g.op("GreaterEqual_IntInt", A=mode, B=0), B=g.op("LessEqual_IntInt", A=mode, B=3))))

    g, p = pp.function(bp, "PeerFigure", [("Id", pp.STRING)], [("Mesh", BP.get_object_reference_type(u.SceneComponent.static_class()))])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.ret(Mesh=g.pure(pp.class_path(PEER) + ":FigureMesh", figure, result="Mesh"))

    # #2671: a chat line from a peer opens and moves its mouth (src/ghosts.js talk -> avatar.talk), keyed by its id
    g, p = pp.function(bp, "TalkPeer", [("Id", pp.STRING), ("Text", pp.STRING)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":StartTalking", figure, Text=p["Text"])

    # #2672: a greeting from a peer (BPC_LundenSharedRoom row g): its figure waves; the name says who greeted whom
    g, p = pp.function(bp, "WavePeer", [("Id", pp.STRING)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":StartWave", figure)

    # #2996: another player's BIO reaction (cloudflare/players.js { t: 'rx', i, k })
    g, p = pp.function(bp, "ReactPeer", [("Id", pp.STRING), ("Kind", pp.INT)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":StartReact", figure, Kind=p["Kind"])

    # #3224: another player's sip / bite (MouthPeer: 0 sip, 1 bite)
    peer_bell.receiver_variables(bp)  # #3045: another player's bicycle bell
    peer_bell.receiver_graph(bp, PEER)
    g, p = pp.function(bp, "MouthPeer", [("Id", pp.STRING), ("Kind", pp.INT)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":StartMouth", figure, Kind=p["Kind"])

    # #2672: a hug from the room: the figure of player Id embraces towards Toward (the partner's feet)
    g, p = pp.function(bp, "HugPeer", [("Id", pp.STRING), ("Toward", pp.VEC)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":StartHug", figure, Toward=p["Toward"])

    # #2995: a kiss from the room (KissPeer), letting go early (StopPeerEmbrace), and whether player Id holds a weapon
    # (`h`, a weapon: the "i" row's Holding, src/ghosts.js g.h)
    g, p = pp.function(bp, "KissPeer", [("Id", pp.STRING), ("Toward", pp.VEC), ("Reach", pp.REAL)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":StartKiss", figure, Toward=p["Toward"], Reach=p["Reach"])
    g, p = pp.function(bp, "StopPeerEmbrace", [("Id", pp.STRING)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run(pp.class_path(PEER) + ":StopEmbrace", figure)
    g, p = pp.function(bp, "PeerArmed", [("Id", pp.STRING)], [("Armed", pp.BOOL)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    known = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    holding = g.get("Holding", pp.class_path(PEER), figure)
    armed = string_eq(g, holding, peer_torch.FIGHTS[0])
    for key in peer_torch.FIGHTS[1:]:  # #3233: and the suit's web; #3079: any weapon the launcher passes (unreal/Launcher/PlayerRoom.cs PeerHeld.Weapons)
        armed = g.op("BooleanOR", A=armed, B=string_eq(g, holding, key))
    g.ret(Armed=armed)
    g.fork(known, 400).ret(Armed=False)

    # #2672: where player Id stands (the figure's feet), for the hug's and the conversation's distance rules
    g, p = pp.function(bp, "PeerFeet", [("Id", pp.STRING)], [("Feet", pp.VEC), ("Found", pp.BOOL)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    known = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.ret(Feet=g.pure("Actor:K2_GetActorLocation", figure), Found=True)
    g.fork(known, 400).ret(Feet="0,0,0", Found=False)

    g, p = pp.function(bp, "PeerName", [("Id", pp.STRING)], [("Name", pp.STRING), ("Found", pp.BOOL)])
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=p["Id"])
    figure = pp.out(found, "Value")
    known = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.ret(Name=g.get("DisplayName", pp.class_path(PEER), figure), Found=True)
    g.fork(known, 400).ret(Name="", Found=False)

    g, _ = pp.function(bp, "RemoveMissing")
    keys = g.node_of(MAP + "Map_Keys", TargetMap=g.get("Peers"))
    # Map_Keys is pure. Copy the keys before mutating the map during iteration.
    old_ids = local_value(g, "OldIds", STRINGS, pp.out(keys, "Keys"))
    key, _, _ = g.loop(old_ids)
    g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=g.get("Seen"), ItemToFind=key)))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=key)
    figure = pp.out(found,"Value")
    invalid = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    g.run("Actor:K2_DestroyActor", figure)
    g.run(MAP + "Map_Remove", TargetMap=g.get("Peers"), Key=key)
    missing = g.fork(invalid, 520)
    missing.run(MAP + "Map_Remove", TargetMap=missing.get("Peers"), Key=key)

    g, p = pp.function(bp, "ApplyPeers", [("Packet", pp.STRING)])
    lines = local_value(g, "Lines", STRINGS, split(g, p["Packet"], "\n"))
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=lines), B=0))
    header = local_value(g, "Header", STRINGS, split(g, g.item(lines, 0), "\t"))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=header), B=2))
    g.branch(string_eq(g, g.item(header,0), "1"))
    g.set("SelfId", g.item(header,1))
    g.run(A + "Array_Clear", TargetArray=g.get("Seen"))
    g.run(MAP + "Map_Clear", TargetMap=g.get("Cues"))  # #3002: every packet lists every aiming player again
    g.run(MAP + "Map_Clear", TargetMap=g.get("Packs"))  # #3232
    g.set("Dancers", 0)  # #3026: likewise every dancing one
    row, index, done = g.loop(lines)
    g.branch(g.op("Greater_IntInt", A=index, B=0))
    g.run(own + "ReadPeer", Fields=split(g,row,"\t"))
    g.run(own + "ReadBadge", Fields=split(g,row,"\t"))
    g.run(own + "ReadHeldCat", Fields=split(g,row,"\t"))
    g.run(own + "ReadRide", Fields=split(g,row,"\t"))
    g.run(own + "ReadFloat", Fields=split(g,row,"\t"))
    g.run(own + "ReadHeld", Fields=split(g,row,"\t"))
    g.run(own + "ReadCue", Fields=split(g,row,"\t"))
    g.run(own + "ReadDance", Fields=split(g,row,"\t"))
    g.run(own + "ReadJetpack", Fields=split(g,row,"\t"))
    g.run(own + "ReadSuit", Fields=split(g,row,"\t"))  # #3233
    g.run(own + "ReadAir", Fields=split(g,row,"\t"))  # #3233
    g.run(own + "ReadTyping", Fields=split(g,row,"\t"))  # #2348
    g.run(own + "ReadReach", Fields=split(g,row,"\t"))  # #2348
    g.run(own + "ReadGym", Fields=split(g,row,"\t"))  # #3011
    g.run(own + "ReadPump", Fields=split(g,row,"\t"))  # #3011
    g.run(own + "ReadLives", Fields=split(g,row,"\t"))  # #2348
    g.fork(done,600).run(own + "RemoveMissing")

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 0)
    g.run(A + "Array_Clear", TargetArray=g.get("Seen"))
    g.run(own + "RemoveMissing")
    pp.compiled(bp)


def digest(rig, look, cat):
    """The stamp (TAG) of both Blueprints: these sources, the export's parts they read and which avatar/cat classes exist.
    tools/unreal-engine/check-peers.py computes it offline for CI (#3361); keep it free of loaded-asset state."""
    # A pre-#2290 checkout can still show named figures. Refresh that proxy once the avatar becomes available.
    return hashlib.sha256(Path(__file__).read_bytes() + Path(pp.__file__).read_bytes() + Path(peer_swim.__file__).read_bytes() + Path(peer_swim.river_frame.__file__).read_bytes() + Path(peer_ride.__file__).read_bytes() + peer_ride.CONTRACT.read_bytes() + Path(peer_bell.__file__).read_bytes() + Path(peer_fishing.__file__).read_bytes() + str(peer_fishing.spec()).encode() +
                            Path(peer_torch.__file__).read_bytes() + str(peer_torch.spec()).encode() +
                            str(peer_ride.spec()).encode() +
                            peer_suit.stamp_bytes() +  # #3233
                            peer_held.stamp_bytes() +  # #2348
                            peer_phone.stamp_bytes() +  # #2348
                            peer_reach.stamp_bytes() +  # #2348
                            peer_knock.stamp_bytes() +  # #2348
                            peer_shot_hit.stamp_bytes() +  # #2348
                            ride_crash.stamp_bytes() +  # #3486
                            Path(peer_badge.__file__).read_bytes() + Path(peer_air.__file__).read_bytes() +  # #2348
                            Path(life_font.__file__).read_bytes() +  # #3081
                            Path(peer_gym.__file__).read_bytes() + json.dumps(peer_gym.spec(), sort_keys=True).encode() +
                            peer_swim.POSE_FILE.read_bytes() + str(peer_swim.reach()).encode() +
                            bytes((bool(rig), bool(look), bool(cat)))).hexdigest()


def main(argv):
    rig, look = ref(RIG), ref(LOOK)
    stamp = digest(rig, look, ref(CAT))
    paths = (PEER, RECEIVER)
    plate_stamp = peer_badge.stamp()
    plate_current = (ASSETS.does_asset_exist(peer_badge.MATERIAL)
                     and ASSETS.get_metadata_tag(ASSETS.load_asset(peer_badge.MATERIAL), TAG) == plate_stamp)
    current = all(ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), TAG) == stamp
                  for path in paths) and plate_current
    if "--check" in argv:
        if not current:
            raise RuntimeError("Remote player assets missing or stale. Run build_network_peers.py.")
    elif "--force" in argv or not current:
        if not plate_current:
            mat = peer_badge.material()
            ASSETS.set_metadata_tag(mat, TAG, plate_stamp)
            if not ASSETS.save_loaded_asset(mat, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + peer_badge.MATERIAL)
        meshes = peer_held.import_meshes()  # #2348
        figure = new_figure()
        visual_components(figure, rig)
        figure_graphs(figure, rig, look)
        defaults = u.get_default_object(figure.generated_class())
        actor_tick = defaults.get_editor_property("primary_actor_tick")
        actor_tick.set_editor_property("start_with_tick_enabled", True)
        defaults.set_editor_property("primary_actor_tick", actor_tick)
        defaults.set_editor_property("CatBreed", -1)  # #2656: no carried cat shown yet
        defaults.set_editor_property("CatCoat", -1)
        defaults.set_editor_property("TagZ", TAG_Z_CM)  # #2707
        peer_ride.defaults(defaults)  # #2704
        peer_swim.defaults(defaults)  # #3335: the river's swim chain
        peer_fishing.defaults(defaults)  # #2698
        peer_gym.defaults(defaults)  # #3011
        peer_suit.defaults(defaults)  # #3233
        peer_held.defaults(defaults, meshes)  # #2348
        peer_knock.defaults(defaults)  # #2348
        peer_shot_hit.defaults(defaults)  # #2348
        ride_crash.peer_defaults(defaults)  # #3486
        receiver = pp.fresh_component(RECEIVER, ("ApplyPeers", "ReadReach", "ReadPeer", "ReadBadge", "ReadHeldCat", "ReadRide", "ReadFloat", "ReadHeld", "ReadCue", "ReadDance", "ReadJetpack", "ReadSuit", "ReadAir", "ReadTyping", "ReadGym", "ReadPump", *peer_knock.RECEIVER_FUNCTIONS, "PeerFigure", "RemoveMissing", "FindOrSpawnPeer",
                                                       "TalkPeer", "WavePeer", "HugPeer", "KissPeer", "ReactPeer", "MouthPeer", *peer_bell.FUNCTIONS, "StopPeerEmbrace", "PeerArmed", "PeerFeet", "PeerName"))
        receiver_graphs(receiver)
        peer_reach.defaults(u.get_default_object(receiver.generated_class()))  # #2348
        peer_bell.receiver_defaults(u.get_default_object(receiver.generated_class()), u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))  # #3045
        for asset in (figure, receiver):
            ASSETS.set_metadata_tag(asset, TAG, stamp)
            if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + asset.get_path_name())
    u.log("LUNDEN_NETWORK_PEERS_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
