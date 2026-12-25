"""#2348: the phone in another player's hand while they type in the chat or are away (src/avatartype.js, src/avatarphone.js).

tools/unreal-engine/avatar-phone.mjs writes avatar-phone.json and the two GLBs (Saved/avatar-phone, not committed). Here
they become Network/Held/SM_LundenPhoneBody and SM_LundenPhoneScreen (its chat and keyboard drawn by the material, as the
web's shader) and BP_LundenPeer gets:

  * PhoneStep(), every tick after HeldStep: asks the figure's BPC_LundenLook for the pose (PhoneOn) while the player
    types ("ty" row) or is away and nothing else owns the body; the look eases PhoneW in and out and lifts the right hand
    (avatar_social.py StepCarryPhone, which also holds it back during a wave, hug, sip or dance). From the web's
    AVATAR_SMARTPHONE.show on, the phone lies in the right hand with a small rect light out of its screen (*guess*: the
    web fakes the glow in the figure's shader only; a real light is Unreal's way, "Web as source").

The mirror and the first-person body hold no phone, as on the web (src/ghosts.js showSelf never sets `typing`).
"""

import hashlib
import json
from pathlib import Path

import unreal as u

import tracked_assets
import player_parts as pp
import peer_held
import peer_ride

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
GLB_DIR = PROJECT / "Saved/avatar-phone"
DATA = Path(__file__).resolve().parents[1] / "avatar-phone.json"
FOLDER = peer_held.FOLDER
BODY = FOLDER + "/SM_LundenPhoneBody"
SCREEN = FOLDER + "/SM_LundenPhoneScreen"
MATERIAL = FOLDER + "/M_LundenPhoneScreen"
FUNCTIONS = ("PhoneStep",)
VARIABLES = {"Typing": pp.BOOL}
# *guess*, tuned in PIE: the screen's light, candelas in the scene's own scale (a physical phone's 6 cd washed out the
# whole chest in daylight)
LIGHT_CD = 0.08
M = "KismetMathLibrary:"


def spec():
    return json.loads(DATA.read_text(encoding="utf-8"))


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + DATA.read_bytes().replace(b"\r\n", b"\n")


def _screen_code():
    s, f = spec()["screen"], spec()["flicker"]
    v3 = lambda a: "float3(%s)" % ", ".join("%.4f" % x for x in a)  # noqa: E731
    return f"""// src/avatarphone.js phoneLightGLSL: a chat scrolling up over a keyboard whose keys light now and then
float2 s = UV; float t = fmod(T, 600.0);
float3 c = lerp({v3(s['bg'])}, {v3(s['bgTop'])}, 0.5 + 0.5 * s.y);
float k = -1.0 + 2.0 * {s['kbd']:.4f};
if (s.y > k + 0.04) {{
    float y = (s.y - k) * {s['rows'] / 2:.4f} - t * {s['scroll']:.4f}, r = floor(y), fr = y - r;
    float h = frac(sin(r * 12.9898) * 43758.5453), mine = step(0.5, frac(h * 7.31));
    float len = 0.3 + 0.55 * h, x = lerp(s.x, -s.x, mine);
    float b = step(0.18, fr) * step(fr, 0.82) * step(-0.9, x) * step(x, -0.9 + len);
    c = lerp(c, lerp({v3(s['theirs'])}, {v3(s['mine'])}, mine), b);
    c = lerp(c, {v3(s['bg'])} * 0.6, step(0.9, s.y));
}} else if (s.y < k) {{
    float2 g = float2((s.x + 1.0) * {s['keys'][0] / 2:.4f}, (s.y + 1.0) / (k + 1.0) * {s['keys'][1]:.4f});
    float2 i = floor(g), d = g - i;
    float key = step(0.1, d.x) * step(d.x, 0.9) * step(0.14, d.y) * step(d.y, 0.86);
    float beat = floor(t * 6.0);
    float px = floor(frac(sin(beat * 78.233) * 43758.5453) * {s['keys'][0]:.1f}), py = floor(frac(sin(beat * 39.425) * 24634.6345) * {s['keys'][1]:.1f});
    float pressed = step(abs(i.x - px), 0.5) * step(abs(i.y - py), 0.5);
    c = lerp(c * 0.7, lerp({v3(s['key'])}, {v3(s['press'])}, pressed), key);
}}
float a = sin(t * {f['hz']:.4f} * 6.2831853 + 1.7 * sin(t * 0.37)), b2 = sin(t * 2.3 + 0.5);
float flicker = 1.0 - {f['depth']:.4f} * saturate(0.5 + 0.35 * a + 0.15 * b2);
return c * {s['gain']:.4f} * flicker;"""


def screen_material():
    """Glossy near-black glass whose emission is the chat, kept at the same brightness on screen by day and night."""
    assets, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = assets.load_asset(MATERIAL) if assets.does_asset_exist(MATERIAL) else None
    if mat is not None and tracked_assets.locked_out(MATERIAL):
        return mat
    if mat is None:
        folder, name = MATERIAL.rsplit("/", 1)
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        mel.delete_all_material_expressions(mat)

    def node(cls, x, y, **values):
        expr = mel.create_material_expression(mat, cls, x, y)
        for key, value in values.items():
            expr.set_editor_property(key, value)
        return expr

    uv = node(u.MaterialExpressionTextureCoordinate, -900, 0)
    time = node(u.MaterialExpressionTime, -900, 150)
    custom = node(u.MaterialExpressionCustom, -600, 0, code=_screen_code(), description="LundenPhoneScreen",
                  output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for name in ("UV", "T"):
        entry = u.CustomInput()
        entry.set_editor_property("input_name", name)
        inputs.append(entry)
    custom.set_editor_property("inputs", inputs)
    mel.connect_material_expressions(uv, "", custom, "UV")
    mel.connect_material_expressions(time, "", custom, "T")
    exposed = node(u.MaterialExpressionEyeAdaptationInverse, -300, 0)
    mel.connect_material_expressions(custom, "", exposed, "")
    mel.connect_material_property(exposed, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    glass = node(u.MaterialExpressionConstant3Vector, -300, 200, constant=u.LinearColor(0.0012, 0.0015, 0.002, 1.0))
    mel.connect_material_property(glass, "", u.MaterialProperty.MP_BASE_COLOR)
    rough = node(u.MaterialExpressionConstant, -300, 300, r=0.1)
    mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)
    return mat


def import_meshes():
    data = spec()["meshes"]
    meshes = {}
    for path, mat in ((BODY, peer_held.material()), (SCREEN, screen_material())):
        name = path.rsplit("/", 1)[1]
        meshes[name] = peer_held.import_mesh(path, GLB_DIR / (name + ".glb"), data[name], mat,
                                             f"node tools/unreal-engine/avatar-phone.mjs --out {GLB_DIR}")
    return meshes


def components(component, meshes):
    for name, path in (("PhoneBody", "SM_LundenPhoneBody"), ("PhoneScreen", "SM_LundenPhoneScreen")):
        part = component(name, u.StaticMeshComponent)
        part.set_editor_property("static_mesh", meshes[path])
        part.set_editor_property("visible", False)
        part.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        part.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    data = spec()
    light = component("PhoneLight", u.RectLightComponent)
    colour = [int(round(255 * (c ** (1 / 2.2)))) for c in data["light"]["rgb"]]
    light.set_editor_properties({"mobility": u.ComponentMobility.MOVABLE, "intensity_units": u.LightUnits.CANDELAS,
                                 "intensity": LIGHT_CD, "attenuation_radius": float(data["light"]["rangeCm"]),
                                 "source_width": data["sizeCm"][0], "source_height": data["sizeCm"][1],
                                 "cast_shadows": False,
                                 "light_color": u.Color(r=colour[0], g=colour[1], b=colour[2], a=255)})
    light.set_visibility(False)


def install(bp, rig, rig_path, look_path, child_actor):
    """PhoneStep, after HeldStep: the look poses, this shows and places the phone in the hand."""
    pp.variables(bp, VARIABLES)
    g, _ = pp.function(bp, "PhoneStep")
    if not (rig and look_path):
        return
    data = spec()
    avatar = child_actor(g, rig)
    look = g.get("Look", pp.class_path(rig_path), avatar)
    figure = g.get("Figure", pp.class_path(look_path), look)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    no = lambda pin: g.op("Not_PreBool", A=pin)  # noqa: E731
    both = lambda a, b: g.op("BooleanAND", A=a, B=b)  # noqa: E731
    either = g.op("BooleanOR", A=g.get("Typing"), B=g.get("Away"))
    # src/avatartype.js typeAllowed, what the peer itself knows (the look knows its gestures)
    free = both(g.pure("KismetStringLibrary:IsEmpty", InString=g.get("Holding")), no(peer_ride.riding(g)))
    free = both(free, both(no(g.get("Wet")), g.op("NotEqual_IntInt", A=g.get("Pose"), B=2)))
    free = both(free, both(g.op("LessEqual_IntInt", A=g.get("GymKind"), B=0), no(g.get("CueAiming"))))
    free = both(free, no(g.pure("SceneComponent:IsVisible", g.get("HeldCat"))))
    g.set("PhoneOn", both(either, free), pp.class_path(look_path), look)
    weight = lambda: g.get("PhoneW", pp.class_path(look_path), look)  # noqa: E731
    shown = lambda: g.op("GreaterEqual_DoubleDouble", A=weight(), B=float(data["typing"]["show"]))  # noqa: E731
    for name in ("PhoneBody", "PhoneScreen", "PhoneLight"):
        g.run("SceneComponent:SetVisibility", g.get(name), bNewVisibility=shown(), bPropagateToChildren=False)
    g.branch(shown())
    turn = lambda: g.pure("SceneComponent:K2_GetComponentRotation", g.get("Figure"))  # noqa: E731
    yaw = lambda: pp.out(g.node_of(M + "BreakRotator", InRot=turn()), "Yaw")  # noqa: E731
    turned = lambda value: g.op("GreaterGreater_VectorRotator", A="%f,%f,%f" % tuple(value),  # noqa: E731
                                B=g.op("MakeRotator", Yaw=yaw()))
    wrist = lambda: g.pure("SceneComponent:GetSocketLocation", figure, InSocketName="handR")  # noqa: E731
    phone = data["phone"]
    at = lambda: g.op("Add_VectorVector", A=wrist(), B=turned(phone["offsetCm"]))  # noqa: E731
    rotation = lambda: g.op("MakeRotFromXZ", X=turned(phone["front"]), Z=turned(phone["top"]))  # noqa: E731
    for name in ("PhoneBody", "PhoneScreen"):
        g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get(name), NewLocation=at(), NewRotation=rotation(),
              bSweep=False, bTeleport=True)
    ahead = g.op("Add_VectorVector", A=at(), B=g.op("Multiply_VectorFloat", A=turned(phone["front"]),
                                                B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=1.0)))  # #3311 (#3208)
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("PhoneLight"), NewLocation=ahead,
          NewRotation=rotation(), bSweep=False, bTeleport=True)
