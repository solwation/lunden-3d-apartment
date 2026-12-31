"""#3232: the other players' jetpacks (src/ghosts.js setJetpack / soundTick, src/ghostprops.js ghostJetpack, src/main.js
`jp`) on BP_LundenJetpack, built by build_jetpack.py:

- SendState(): our own `jp` in BPC_LundenNetwork.JetCode (0 off, 1 worn, 2 while the flames show, k > 0.3 outdoors): the
  frame's seventeenth row (build_network.py), which the launcher sends the room;
- DrawPeers(Delta): the launcher's `jp` rows reach BPC_LundenNetworkPeers.Packs (player id -> 1 / 2). The level holds SLOTS
  hidden packs with their flames; each wearer's is attached to its figure's `torso` bone where the web puts it (0.8 of the
  size, turned about, 10 cm up and 9 cm behind the hips' joint), the flames shown while it thrusts, without a flicker as
  on the web's ghosts. The bones of the look are unrotated (component X = the web's x, Y its z, Z its y);
- the roar of the SOUNDS.jetNearest nearest thrusting ones within SOUNDS.range.jet: a burst every SOUNDS.jetEvery s with the
  web's squared fade (audio.js playAt 'jet'), spatialised at the pack."""
import re

import unreal as u

import build_network as net
import player_parts as pp
import river_fishing_input as inputs
from ride_crash import AVATAR, LOOK, MIRROR
from build_network_peers import local_value
from build_stats import lget, local, lset

PEERS = pp.class_path(net.PEERS)
NET = pp.class_path(net.COMPONENT)
MAP, A, K = "BlueprintMapLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:"
SLOTS = 8  # packs drawn at once (*guess*: more wearers than this in one room are not expected)
OWN = SLOTS  # #3475: the pack after the others' is on our own figure while the flight is seen from behind
FUNCTIONS = ("SendState", "DrawPeers", "NearerJets", "WearSelf")
ATTENUATION = "/Game/Lunden/Generated/Jetpack/Audio/ATT_LundenPeerJet"
SCENE = pp.BP.get_object_reference_type(u.SceneComponent.static_class())
ACTORS = pp.array(pp.BP.get_object_reference_type(u.Actor.static_class()))
VARIABLES = {"PeerPacks": ACTORS, "PeerFlames": ACTORS, "PeerOn": pp.array(SCENE), "PeerDist": pp.array(pp.REAL),
             "PeerJetT": pp.array(pp.REAL), "PeerShown": pp.INT, "PeerBursts": pp.INT, "PeerGain": pp.REAL,
             "PeerJetAttenuation": pp.BP.get_object_reference_type(u.SoundAttenuation), "LastJp": pp.INT, "SelfSeen": pp.BOOL}


def web_values(repo):
    """The numbers from the web's files; a changed line stops the build."""
    ghost = (repo / "src/ghostprops.js").read_text(encoding="utf-8")
    m = re.search(r"m\.rotation\.y = Math\.PI; m\.scale\.setScalar\(([\d.]+)\); m\.position\.set\(0, ([\d.]+), -([\d.]+)\);", ghost)
    config = (repo / "src/config.js").read_text(encoding="utf-8")
    s = re.search(r"range: \{ bell: \d+, step: \d+, jet: (\d+) \}.*?jetNearest: (\d+), jetEvery: ([\d.]+).*?gain: \{[^}]*jet: ([\d.]+) \}", config, re.S)
    main = (repo / "src/main.js").read_text(encoding="utf-8")
    if not m or not s or "jp: jetpack.worn ? (jetpack.k > 0.3 && player.outdoors ? 2 : 1) : 0" not in main:
        raise RuntimeError("the web's ghost jetpack changed: update jetpack_peers.py")
    scale, up, back = (float(v) for v in m.groups())
    return {"scale": scale, "at": (0.0, -back * 100, up * 100), "range": float(s[1]) * 100, "nearest": int(s[2]), "every": float(s[3]), "gain": float(s[4])}


def attenuation():
    """Panned towards the pack; the fade is DrawPeers' own (the web's squared one)."""
    assets = u.EditorAssetLibrary
    att = assets.load_asset(ATTENUATION) if assets.does_asset_exist(ATTENUATION) else None
    if not att:
        folder, name = ATTENUATION.rsplit("/", 1)
        att = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.SoundAttenuation, u.SoundAttenuationFactory())
    settings = att.get_editor_property("attenuation")
    settings.set_editor_property("attenuate", False)
    settings.set_editor_property("spatialize", True)
    att.set_editor_property("attenuation", settings)
    if not assets.save_loaded_asset(att, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + ATTENUATION)
    return att


def _put(g, name, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(name), Index=index, Item=item, bSizeToFit=False)


def _side(g, y):
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out=None)
    g.exec = pp.out(seq, "then_1")
    return g.fork(pp.out(seq, "then_0"), g.y + y)


def _wear(g, actors, figure, W):
    """The pack and its flames on the figure's back, where the web's ghostJetpack has them."""
    for actor in actors:
        g.run("Actor:K2_AttachToComponent", actor, Parent=figure, SocketName="torso", LocationRule="SnapToTarget",
              RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
        g.run("Actor:K2_SetActorRelativeLocation", actor, NewRelativeLocation=g.op("MakeVector", X=W["at"][0], Y=W["at"][1], Z=W["at"][2]),
              bSweep=False, bTeleport=True)
        g.run("Actor:K2_SetActorRelativeRotation", actor, NewRelativeRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=180), bSweep=False, bTeleport=True)
        g.run("Actor:SetActorRelativeScale3D", actor, NewRelativeScale=g.op("MakeVector", X=W["scale"], Y=W["scale"], Z=W["scale"]))


def build(bp, me, repo, worn):
    W = web_values(repo)

    # SendState(): main.js `jp`
    g, _ = pp.function(bp, "SendState")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    wire = net.component(g, who, net.COMPONENT)
    g.branch(inputs.valid(g, wire))
    thrust = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.get("K"), B=.3), B=g.get("Outdoor"))
    jp = g.op("SelectInt", A=g.op("SelectInt", A=2, B=1, bPickA=thrust), B=0, bPickA=g.op("EqualEqual_IntInt", A=g.get("State"), B=worn))
    g.branch(g.op("NotEqual_IntInt", A=jp, B=g.get("LastJp")))
    g.set("LastJp", jp)
    g.set("JetCode", g.get("LastJp"), NET, wire)

    # NearerJets(Dist) -> Count: how many thrusting packs are nearer (soundTick)
    g, p = pp.function(bp, "NearerJets", [("Dist", pp.REAL)], [("Count", pp.INT)])
    local(g, "N", pp.INT, "0")
    d, _, done = g.loop(g.get("PeerDist"))
    g.branch(g.op("Less_DoubleDouble", A=d, B=p["Dist"]))
    lset(g, "N", g.op("Add_IntInt", A=lget(g, "N"), B=1))
    end = g.fork(done, g.y + 400)
    end.ret(Count=lget(end, "N"))

    # WearSelf(): #3475 the flight seen from behind (flight_view.py FlightShown): the pack on our own figure, as DrawPeers
    # does the others'; the flames and the glow of the first-person view go meanwhile (SelfSeen)
    mirror_class = u.load_class(None, pp.class_path(MIRROR))
    if not mirror_class:
        raise RuntimeError("Build BP_LundenMirror (build_avatar_looks.py) before the jetpack")
    g, _ = pp.function(bp, "WearSelf")
    pack, flame = g.item(g.get("PeerPacks"), OWN), g.item(g.get("PeerFlames"), OWN)
    was = g.get("SelfSeen")
    g.branch(g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=g.get("State"), B=worn), B=was))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(MIRROR))
    g.branch(inputs.valid(g, found))
    mirror = g.cast(found, ["CastToActor"], u.Actor.static_class(), mirror_class)
    g.set("SelfSeen", g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("State"), B=worn), B=g.get("FlightShown", pp.class_path(MIRROR), mirror)))
    thrusting = g.op("Greater_DoubleDouble", A=g.get("K"), B=.03)
    seen = lambda: g.get("SelfSeen")  # noqa: E731
    g.run("Actor:SetActorHiddenInGame", pack, bNewHidden=g.op("Not_PreBool", A=seen()))
    g.run("Actor:SetActorHiddenInGame", flame, bNewHidden=g.op("Not_PreBool", A=g.op("BooleanAND", A=seen(), B=thrusting)))
    g.branch(seen())
    g.run("Actor:SetActorHiddenInGame", g.get("Flames"), bNewHidden=True)
    body = g.get("FirstPersonRest", pp.class_path(MIRROR), mirror)
    g.branch(inputs.valid(g, body))
    look = g.get("Look", pp.class_path(AVATAR), body)
    g.branch(inputs.valid(g, look))
    figure = g.get("Figure", pp.class_path(LOOK), look)
    g.branch(g.op("BooleanAND", A=inputs.valid(g, figure), B=g.op("NotEqual_ObjectObject", A=figure, B=g.item(g.get("PeerOn"), OWN))))
    _put(g, "PeerOn", OWN, figure)
    _wear(g, (pack, flame), figure, W)

    # DrawPeers(Delta)
    g, p = pp.function(bp, "DrawPeers", [("Delta", pp.REAL)])
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    receiver = net.component(g, who, net.PEERS)
    g.branch(inputs.valid(g, receiver))
    keys = g.node_of(MAP + "Map_Keys", TargetMap=g.get("Packs", PEERS, receiver))
    ids = local_value(g, "Ids", pp.array(pp.STRING), pp.out(keys, "Keys"))
    count = local_value(g, "Count", pp.INT, g.op("Min", A=g.pure(A + "Array_Length", TargetArray=ids), B=SLOTS))
    # (nobody wears one, as nearly always: nothing to draw or hide)
    g.branch(g.op("BooleanOR", A=g.op("Greater_IntInt", A=count, B=0), B=g.op("Greater_IntInt", A=g.get("PeerShown"), B=0)))
    sound = _side(g, 2600)
    g.set("PeerShown", count)
    i, _ = g.count(0, SLOTS - 1)
    pack, flame = g.item(g.get("PeerPacks"), i), g.item(g.get("PeerFlames"), i)
    g.branch(inputs.valid(g, pack))
    unused = g.branch(g.op("Less_IntInt", A=i, B=count))
    ident = local_value(g, "Ident", pp.STRING, g.item(ids, i))
    mode = g.node_of(MAP + "Map_Find", TargetMap=g.get("Packs", PEERS, receiver), Key=ident)
    kind = local_value(g, "Kind", pp.INT, pp.out(mode, "Value"))
    figure = local_value(g, "Body", SCENE, g.pure(PEERS + ":PeerFigure", receiver, result="Mesh", Id=ident))
    lost = g.branch(inputs.valid(g, figure))
    moved = _side(g, 500)
    moved.branch(moved.op("NotEqual_ObjectObject", A=figure, B=moved.item(moved.get("PeerOn"), i)))
    _put(moved, "PeerOn", i, figure)
    _wear(moved, (pack, flame), figure, W)
    thrusting = g.op("EqualEqual_IntInt", A=kind, B=2)
    g.run("Actor:SetActorHiddenInGame", pack, bNewHidden=False)
    g.run("Actor:SetActorHiddenInGame", flame, bNewHidden=g.op("Not_PreBool", A=thrusting))
    eye = inputs.eye(g)
    away = g.op("VSize", A=g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", pack), B=eye))
    _put(g, "PeerDist", i, g.op("SelectFloat", A=away, B=1e9, bPickA=thrusting))
    for pin, y in ((unused, 1500), (lost, 2000)):
        h = g.fork(pin, y)
        for actor in (pack, flame):
            h.run("Actor:SetActorHiddenInGame", actor, bNewHidden=True)
        _put(h, "PeerDist", i, 1e9)
    # the bursts (soundTick; the distances of the frame before)
    s = sound
    j, _ = s.count(0, SLOTS - 1)
    near = s.item(s.get("PeerDist"), j)
    s.branch(s.op("Less_DoubleDouble", A=near, B=W["range"]))
    _put(s, "PeerJetT", j, s.op("Subtract_DoubleDouble", A=s.item(s.get("PeerJetT"), j), B=p["Delta"]))
    s.branch(s.op("LessEqual_DoubleDouble", A=s.item(s.get("PeerJetT"), j), B=0.0))
    s.branch(s.op("Less_IntInt", A=s.pure(me + "NearerJets", result="Count", Dist=near), B=W["nearest"]))
    _put(s, "PeerJetT", j, W["every"])
    fade = s.op("Subtract_DoubleDouble", A=1.0, B=s.op("Divide_DoubleDouble", A=near, B=W["range"]))
    s.set("PeerGain", s.op("Multiply_DoubleDouble", A=s.op("Multiply_DoubleDouble", A=fade, B=fade), B=W["gain"]))
    s.branch(s.op("GreaterEqual_DoubleDouble", A=s.get("PeerGain"), B=.01))
    s.set("PeerBursts", s.op("Add_IntInt", A=s.get("PeerBursts"), B=1))
    s.run("GameplayStatics:PlaySoundAtLocation", Sound=s.get("PeerJetSound"), Location=s.pure("Actor:K2_GetActorLocation", s.item(s.get("PeerPacks"), j)),
          Rotation=s.op("MakeRotator", Roll=0, Pitch=0, Yaw=0), VolumeMultiplier=s.get("PeerGain"), AttenuationSettings=s.get("PeerJetAttenuation"))


def place(mesh_actor, pack_mesh, flame_mesh, far, opacity):
    """The hidden packs and flames; returns the controller's values. (The flames' material takes its opacity from the
    primitive data that UpdateFlames sets on our own: ghostJetpack's is constant.)"""
    packs, flames = [], []
    for i in range(SLOTS + 1):
        for mesh, label, role, into in ((pack_mesh, "Jetpack på en annan spelare", "jetpack:peer", packs),
                                        (flame_mesh, "Jetpacklågor på en annan spelare", "jetpack:peer-flames", flames)):
            a = mesh_actor(mesh, (far.x, far.y, far.z), u.Rotator(0, 0, 0), f"{label} {i + 1}", role)
            a.static_mesh_component.set_cast_shadow(False)
            a.set_actor_hidden_in_game(True)
            if into is flames:
                a.static_mesh_component.set_default_custom_primitive_data_float(0, opacity)
            into.append(a)
    return {"PeerPacks": packs, "PeerFlames": flames, "PeerOn": [None] * (SLOTS + 1), "PeerDist": [1e9] * SLOTS, "PeerJetT": [0.0] * SLOTS,
            "PeerJetAttenuation": attenuation()}
