"""#2752: the L1007 curtains billow in the draught of an open window or balcony door (src/curtainwind.js, #2198).

The web patches each curtain's cloth material and one shared depth material with a vertex offset: the hem swings into
the room, the top stays on the rail and the folds ripple along the cloth; per frame only one strength uniform per
curtain and the shared clock change. Here (build_curtains.py calls `apply` after the panels exist):
- M_LundenCurtainWind is a copy of the curtain cloth's own master (the common translucent glTF master,
  M_LundenGltfSurfaceForward) with the same offset as World Position Offset (`HLSL`, transcribed from curtainWindOffset).
  Unreal draws a moving material's shadow from the same offset, so the shadow moves with the fabric without a draw.
- Every curtain key's imported instance gets a copy of the same name under Generated/Interaction/CurtainWind on that
  master (parameters and base property overrides kept); the curtain's panels (the imported rest panels and
  window_coverings' alternates) wear it, so the `gardin` choices (furniture_fabric_assets.curtain_variations, built
  later under the panel's material) and the curtain light's MIDs inherit the draught.
- The per-curtain values travel as custom primitive data on each panel (saved as its defaults): 0 the openness (0 closed … 1 open),
  1 the rail top and 2 the drop (cm), 3 the room direction along Unreal y (the web's uCtSpan.z). Swapping the cloth
  keeps them, and no instance or draw call is added.
- One BP_LundenCurtainDraught per curtain (tags lunden:curtain-draught and draught:<curtain id>) eases the openness towards
  1 while any feeding window sash or exterior door (`interact:<id>`, the web's windowsFor, exported to
  tools/unreal-engine/curtain-wind-params.json) is open, at the opening's own speed (the web's Openable t), and writes
  slot 0 when it changes. The site wind's power comes from MPC_LundenWeather WindX/Y in the material with the web's
  windPower curve, so strength = openness x (calm + (1 - calm) x power): a closed window is a still curtain.
The bounds of each panel are scaled so the swung hem is not culled (the offset reaches `reach()` cm into the room).
"""
import hashlib
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PARAMS_FILE = REPO / "tools/unreal-engine/curtain-wind-params.json"
FOLDER = "/Game/Lunden/Generated/Interaction/CurtainWind"
MASTER = FOLDER + "/M_LundenCurtainWind"
PATH = "/Game/Lunden/Generated/Interaction/BP_LundenCurtainDraught"
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
TAG = "lunden:curtain-draught"
STAMP = "Lunden.CurtainWind"
DESCRIPTION = "LundenCurtainWind"
SLOTS = {"Open": 0, "Rail": 1, "Drop": 2, "Room": 3}  # custom primitive data on the panels


def params():
    P = json.loads(PARAMS_FILE.read_text(encoding="utf-8"))
    if P.get("formatVersion") != 1 or P.get("kind") != "lunden-curtain-wind":
        raise RuntimeError(f"{PARAMS_FILE}: not a version 1 curtain-wind-params.json (run export-curtain-wind.mjs)")
    return P


def num(v):
    return f"{float(v):.6g}"


def hlsl(P):
    """World Position Offset in cm: src/curtainwind.js curtainWindOffset and curtainWindStrength, web x/z -> Unreal x/y."""
    C, W = P["wind"], P["power"]
    return f"""
// #2752 after src/curtainwind.js (#2198): the hem swings into the room in an open window's draught.
if (Open <= 0.005 || Drop <= 0.0) return float3(0.0, 0.0, 0.0);
float speed = length(Wind);
float p = speed > 0.0 ? saturate(pow(speed / {num(W['full'])}, {num(W['gamma'])})) : 0.0;
float range = {num(W['top'])} - {num(W['knee'])};
float power = p <= {num(W['knee'])} ? p : {num(W['knee'])} + range * (1.0 - exp(-(p - {num(W['knee'])}) / range)); // windPower
float strength = saturate(Open) * ({num(C['calm'])} + (1.0 - {num(C['calm'])}) * saturate(power)); // curtainWindStrength
float x = WP.x / 100.0;
float len = Drop / 100.0;
float h = saturate((Rail - WP.z) / Drop);
float w = pow(h, 1.5) * min(1.0, len / {num(C['fullDrop'])});
float t = Time;
float gust = 0.55 + 0.45 * sin(t * {num(C['gustFreq'])} + x * 0.35) * sin(t * {num(C['gustFreq'] * 0.57)} + 1.3);
float swell = 0.75 * gust + 0.25 * sin(t * {num(C['freq'])} + x * 0.9) - {num(C['suck'])};
float ripple = {num(C['ripple'])} * sin(t * {num(C['freq'] * 2.1)} + x * 5.0 + h * 2.2);
float a = strength * {num(C['amp'])} * w;
return float3(a * 0.25 * sin(t * {num(C['freq'] * 0.8)} + x * 0.6 + 1.7), Room * a * (swell + ripple), 0.0) * 100.0;
""".strip()


def sway(C, t, strength, h, x, length):
    """curtainSway (metres, web axes): the Python mirror of `hlsl`, checked against the web in tests/curtain_wind_check.py."""
    if not strength > 0:
        return 0.0, 0.0
    gust = 0.55 + 0.45 * math.sin(t * C["gustFreq"] + x * 0.35) * math.sin(t * C["gustFreq"] * 0.57 + 1.3)
    w = max(0.0, min(1.0, h)) ** 1.5 * min(1.0, length / C["fullDrop"])
    swell = 0.75 * gust + 0.25 * math.sin(t * C["freq"] + x * 0.9) - C["suck"]
    ripple = C["ripple"] * math.sin(t * C["freq"] * 2.1 + x * 5 + h * 2.2)
    a = strength * C["amp"] * w
    return a * (swell + ripple), a * 0.25 * math.sin(t * C["freq"] * 0.8 + x * 0.6 + 1.7)


def strength(C, W, open_, speed):
    """curtainWindStrength(open, windPower(speed))."""
    o = max(0.0, min(1.0, open_))
    if o <= 0.005:
        return 0.0
    p = max(0.0, min(1.0, (speed / W["full"]) ** W["gamma"])) if speed > 0 else 0.0
    r = W["top"] - W["knee"]
    power = p if p <= W["knee"] else W["knee"] + r * (1 - math.exp(-(p - W["knee"]) / r))
    return o * (C["calm"] + (1 - C["calm"]) * max(0.0, min(1.0, power)))


def reach(P):
    """cm the offset can reach from the cloth (hem at full strength, swell and ripple at their peaks)."""
    C = P["wind"]
    return 100 * C["amp"] * (1 + C["ripple"]) * 1.05


def signature(P, base):
    import unreal as u
    import collection_ids
    return hashlib.sha256(json.dumps([hlsl(P), base.get_path_name(), u.EditorAssetLibrary.get_metadata_tag(base, "Lunden.SpecHash"),
                                      collection_ids.ids({WEATHER: ("WindX", "WindY")}), u.SystemLibrary.get_engine_version(),
                                      "v1"], sort_keys=True).encode()).hexdigest()


def wired(m, P):
    import unreal as u
    node = u.MaterialEditingLibrary.get_material_property_input_node(m, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    return (isinstance(node, u.MaterialExpressionCustom) and node.get_editor_property("description") == DESCRIPTION
            and node.get_editor_property("code") == hlsl(P))


def master(P, base):
    """M_LundenCurtainWind: a copy of `base` (the curtain instances' master) with the draught as World Position Offset."""
    import unreal as u
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    sig = signature(P, base)
    if eal.does_asset_exist(MASTER):
        m = eal.load_asset(MASTER)
        if isinstance(m, u.Material) and eal.get_metadata_tag(m, STAMP) == sig and wired(m, P):
            return m, False
        if not eal.delete_asset(MASTER):
            raise RuntimeError("Could not delete " + MASTER + " to rebuild it")
    folder, name = MASTER.rsplit("/", 1)
    m = u.AssetToolsHelpers.get_asset_tools().duplicate_asset(name, folder, base)
    if not isinstance(m, u.Material):
        raise RuntimeError(f"Could not copy {base.get_path_name()} to {MASTER}")
    if mel.get_material_property_input_node(m, u.MaterialProperty.MP_WORLD_POSITION_OFFSET) is not None:
        raise RuntimeError(f"{base.get_path_name()} already has a World Position Offset")
    weather = eal.load_asset(WEATHER)
    if weather is None:
        raise RuntimeError(WEATHER + " is missing: build the lighting first")
    custom = mel.create_material_expression(m, u.MaterialExpressionCustom, -700, 1400)
    names = ["WP", "Time", "Wind", "Open", "Rail", "Drop", "Room"]
    pins = []
    for n in names:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", n)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", DESCRIPTION)
    custom.set_editor_property("code", hlsl(P))
    wind = mel.create_material_expression(m, u.MaterialExpressionAppendVector, -1000, 1500)
    for n, pin, y in (("WindX", "A", 1480), ("WindY", "B", 1560)):
        e = mel.create_material_expression(m, u.MaterialExpressionCollectionParameter, -1300, y)
        e.set_editor_property("collection", weather)
        e.set_editor_property("parameter_name", n)
        if not mel.connect_material_expressions(e, "", wind, pin):
            raise RuntimeError("Could not connect " + n + " to the curtain draught")
    sources = {"WP": mel.create_material_expression(m, u.MaterialExpressionWorldPosition, -1000, 1300),
               "Time": mel.create_material_expression(m, u.MaterialExpressionTime, -1000, 1400), "Wind": wind}
    for n, index in SLOTS.items():
        e = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -1000, 1650 + 70 * index)
        e.set_editor_property("parameter_name", "CurtainWind" + n)
        e.set_editor_property("use_custom_primitive_data", True)
        e.set_editor_property("primitive_data_index", index)
        e.set_editor_property("default_value", 0.0)
        sources[n] = e
    for n in names:
        if not mel.connect_material_expressions(sources[n], "", custom, n):
            raise RuntimeError("Could not connect " + n + " to the curtain draught")
    if not mel.connect_material_property(custom, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("Could not connect the curtain draught to World Position Offset")
    mel.recompile_material(m)
    eal.set_metadata_tag(m, STAMP, sig)
    eal.set_metadata_tag(m, "Lunden.Source", "src/curtainwind.js curtainWindOffset, curtainWindStrength; " + base.get_path_name())
    eal.set_metadata_tag(m, "Lunden.Assumption", "CURTAIN_WIND amp is the web's *guess*; the clock is game time, not siteWind.time")
    if not eal.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MASTER)
    return m, True


PARAMETER_ARRAYS = ("scalar_parameter_values", "vector_parameter_values", "texture_parameter_values")


def overrides_digest(mi):
    """A stable digest of an instance's own parameter values and base property overrides (struct text, no addresses)."""
    parts = [mi.get_editor_property("parent").get_path_name() if mi.get_editor_property("parent") else ""]
    for prop in PARAMETER_ARRAYS:
        parts += [x.export_text() for x in mi.get_editor_property(prop)]
    parts.append(mi.get_editor_property("base_property_overrides").export_text())
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def windy_copy(original, m):
    """Generated/Interaction/CurtainWind/<key>: `original` (an imported curtain instance) on the draught master. An
    existing copy is updated in place, so the panels that wear it keep it."""
    import unreal as u
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    path = FOLDER + "/" + original.get_name()
    sig = hashlib.sha256(json.dumps([original.get_path_name(), overrides_digest(original),
                                     eal.get_metadata_tag(m, STAMP)]).encode()).hexdigest()
    copy = eal.load_asset(path) if eal.does_asset_exist(path) else None
    if copy is not None and not isinstance(copy, u.MaterialInstanceConstant):
        raise RuntimeError(path + " is not a material instance")
    if copy is not None and eal.get_metadata_tag(copy, STAMP) == sig and copy.get_editor_property("parent") == m:
        return copy, False
    if copy is None:  # a duplicate keeps everything of the original, static switches included
        copy = u.AssetToolsHelpers.get_asset_tools().duplicate_asset(original.get_name(), FOLDER, original)
        if not isinstance(copy, u.MaterialInstanceConstant):
            raise RuntimeError(f"Could not copy {original.get_path_name()} to {path}")
    mel.set_material_instance_parent(copy, m)
    for prop in PARAMETER_ARRAYS:
        copy.set_editor_property(prop, original.get_editor_property(prop))
    for name in mel.get_static_switch_parameter_names(original):
        mel.set_material_instance_static_switch_parameter_value(
            copy, name, mel.get_material_instance_static_switch_parameter_value(original, name))
    copy.set_editor_property("base_property_overrides", original.get_editor_property("base_property_overrides"))
    mel.update_material_instance(copy)
    if copy.get_blend_mode() != original.get_blend_mode():
        raise RuntimeError(f"{path}: blend mode changed on the draught master")
    for name in mel.get_texture_parameter_names(original):
        if mel.get_material_instance_texture_parameter_value(copy, name) != mel.get_material_instance_texture_parameter_value(original, name):
            raise RuntimeError(f"{path}: texture {name} differs from {original.get_path_name()}")
    eal.set_metadata_tag(copy, STAMP, sig)
    eal.set_metadata_tag(copy, "Lunden.Source", original.get_path_name())
    if not eal.save_loaded_asset(copy, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return copy, True


def imported(material):
    """The imported instance behind a panel's material (itself, or the source of an earlier draught copy)."""
    import unreal as u
    if material.get_path_name().startswith(FOLDER + "/"):
        source = u.EditorAssetLibrary.get_metadata_tag(material, "Lunden.Source")
        found = u.EditorAssetLibrary.load_asset(source) if source else None
        if not isinstance(found, u.MaterialInstanceConstant):
            raise RuntimeError(f"{material.get_path_name()}: its imported curtain instance {source!r} is missing")
        return found
    if not isinstance(material, u.MaterialInstanceConstant):
        raise RuntimeError(f"{material.get_path_name()} is not an imported curtain instance")
    return material


def renew(panel, source, key):
    """#3431: a new export may rename a print (its key holds a hash of the browser's PNG bytes) while the level's panel still
    wears the draught copy of the old one. Give the panel the imported instance of `source` (the panel itself, or the one an
    alternate gardin replaces) when that is the exported `key`; anything else is left for the caller to refuse."""
    comp = panel.static_mesh_component
    worn = comp.get_material(0)
    if worn is None or worn.get_name() == key or not worn.get_path_name().startswith(FOLDER + "/"):
        return False
    slots = source.static_mesh_component.static_mesh.static_materials
    fresh = slots[0].material_interface if len(slots) == 1 else None
    if fresh is None or fresh.get_name() != key:
        return False
    comp.set_material(0, fresh)
    return True


def controller():
    """BP_LundenCurtainDraught: Update(Delta) eases Open towards 1 while an opening is open and writes slot 0 on change."""
    import unreal as u
    import player_parts as pp
    assets, bp_lib = u.EditorAssetLibrary, u.BlueprintEditorLibrary
    sig = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    door = assets.load_asset(DOOR)
    if not door:
        raise RuntimeError(DOOR + " is missing: build the interaction first")
    if assets.does_asset_exist(PATH):
        bp = assets.load_asset(PATH)
        if assets.get_metadata_tag(bp, "Lunden.SpecHash") == sig:
            return bp.generated_class()
        events = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
        if "Update" in map(str, bp_lib.list_graph_names(bp)):
            bp_lib.remove_function_graph(bp, "Update")
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    fields = {"Panels": pp.array(bp_lib.get_object_reference_type(u.StaticMeshActor.static_class())),
              "Openings": pp.array(bp_lib.get_object_reference_type(u.Actor.static_class())), "Rate": pp.REAL}
    pp.variables(bp, {**fields, "Open": pp.REAL, "Target": pp.REAL, "Applied": pp.REAL})
    for name in fields:
        bp_lib.set_blueprint_variable_instance_editable(bp, name, True)
    for name in ("Open", "Applied"):  # tests read them
        bp_lib.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    door_class = door.generated_class().get_path_name()
    g, p = pp.function(bp, "Update", [("Delta", pp.REAL)])
    g.set("Target", 0.0)
    opening, _, complete = g.loop(g.get("Openings"))
    typed = g.cast(opening, ["CastToActor", "Cast To Actor"], u.Actor.static_class(), door.generated_class())
    g.branch(g.get("TargetOpen", door_class, typed))
    g.set("Target", 1.0)
    g = g.fork(complete, 600)
    g.set("Open", g.op("FInterpTo_Constant", Current=g.get("Open"), Target=g.get("Target"), DeltaTime=p["Delta"],
                       InterpSpeed=g.get("Rate")))
    g.branch(g.op("NotEqual_DoubleDouble", A=g.get("Open"), B=g.get("Applied")))
    g.set("Applied", g.get("Open"))
    panel, _, _ = g.loop(g.get("Panels"))
    mesh = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", panel)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=mesh, DataIndex=SLOTS["Open"], Value=g.get("Applied"))
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.set("Applied", -1.0)
    g.run(me + ":Update", Delta="1000")  # (the state the level starts in, at once)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    g.run(me + ":Update", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", sig)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def bounds_scale(comp, cm):
    """A bounds scale that keeps `cm` of offset off the panel's thinnest side inside its bounds."""
    box = comp.get_editor_property("static_mesh").get_bounding_box()
    scale = comp.get_world_scale()
    extent = [abs(b - a) * 0.5 * abs(k) for a, b, k in ((box.min.x, box.max.x, scale.x), (box.min.y, box.max.y, scale.y),
                                                         (box.min.z, box.max.z, scale.z))]
    thin = max(0.5, min(extent))
    return round(min(40.0, max(1.0, (thin + cm) / thin)), 2)


def apply(rows, panels_of, all_actors, edits):
    """Give every curtain's panels the draught (material copy, primitive data, bounds) and one controller each.
    `rows` = measurements.json furnishing.curtains, `panels_of(row)` its panel actors. Returns whether the level changed."""
    import unreal as u
    P = params()
    by_curtain = {c["id"]: c for c in P["curtains"]}
    interact = {}
    for a in all_actors:
        for tag in map(str, a.tags):
            if tag.startswith("interact:"):
                interact[tag.split(":", 1)[1]] = a
    cls = controller()
    # (the second tag is draught:<id>, not the bare id the curtain light controller carries: tests map tags to actors)
    existing = {str(a.tags[1]): a for a in all_actors if len(a.tags) == 2 and str(a.tags[0]) == TAG}
    changed = False
    m = base = None
    copies = {}
    originals = {}  # every panel's imported instance, read before any copy is touched
    for row in rows:
        for panel in panels_of(row):
            originals[panel.get_path_name()] = imported(panel.static_mesh_component.get_material(0))
    for row in rows:
        spec = by_curtain.get(row["id"])
        if spec is None:
            raise RuntimeError(f"curtain-wind-params.json has no curtain {row['id']}: run export-curtain-wind.mjs")
        panels = panels_of(row)
        for panel in panels:
            comp = panel.static_mesh_component
            original = originals[panel.get_path_name()]
            if m is None:
                base = original.get_base_material()
                m, made = master(P, base)
                changed = changed or made
            elif original.get_base_material() != base:
                raise RuntimeError(f"{original.get_path_name()}: another master than the other curtains ({base.get_path_name()})")
            key = original.get_path_name()
            if key not in copies:
                copies[key], made = windy_copy(original, m)
                changed = changed or made
            if comp.get_material(0) != copies[key]:
                comp.set_material(0, copies[key])
                changed = True
            for name, value in (("Rail", spec["railY"] * 100), ("Drop", spec["drop"] * 100), ("Room", float(spec["room"])),
                                ("Open", 0.0)):
                data = list(comp.get_editor_property("custom_primitive_data").get_editor_property("data"))
                index = SLOTS[name]
                if len(data) <= index or abs(data[index] - value) > 1e-4:
                    comp.set_default_custom_primitive_data_float(index, value)  # (saved; the runtime data starts from it)
                    changed = True
            want = bounds_scale(comp, reach(P))
            if abs(comp.get_editor_property("bounds_scale") - want) > 1e-3:
                comp.set_editor_property("bounds_scale", want)
                changed = True
        openings = []
        for ident in spec["openings"]:
            if ident not in interact:
                raise RuntimeError(f"{row['id']}: no interactable interact:{ident} for its draught")
            openings.append(interact[ident])
        seconds = min([o.get_editor_property("Seconds") for o in openings] or [1.0]) or 1.0
        a = existing.pop("draught:" + row["id"], None)
        if not a:
            a = edits.spawn_actor_from_class(cls, panels[0].get_actor_location())
            a.set_actor_label(row["id"] + " draught")
            a.tags = [u.Name(TAG), u.Name("draught:" + row["id"])]
            changed = True
        for name, value in (("Panels", panels), ("Openings", openings), ("Rate", 1.0 / seconds)):
            have = a.get_editor_property(name)
            if (list(have) != value) if isinstance(value, list) else abs(have - value) > 1e-6:
                a.set_editor_property(name, value)
                changed = True
    for old in existing.values():
        if not edits.destroy_actor(old):
            raise RuntimeError("Could not remove a retired curtain draught")
        changed = True
    u.log(f"LUNDEN_CURTAIN_WIND {len(rows)} curtains, {len(copies)} cloth copies on {MASTER}, changed={changed}")
    return changed
