"""Drive the printed L1007 cloth's imported emissive factor from its own room lamps and weather."""
import hashlib
import json
import sys
from pathlib import Path

PATH = "/Game/Lunden/Generated/Interaction/BP_LundenCurtainLight"
LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
TAG = "lunden:curtain-light"
APPLY = "UpdateCurtainLight"
VISIBILITY = "/Game/Lunden/Generated/Interaction/BFL_LundenCurtainLighting"


# Native emissive-unit profile guesses, not source RGB or a gamma correction.
# Initial update from the locked day/evening/upper #2322 batch at lighting2788460c,
# using the neutral curve's inverse to estimate channel response. The source print,
# sRGB flag and UVs stay intact. The shared conversion on four other fabrics is
# unmeasured; source-transcribed window irradiance on translucent cloth is absent.
# #2508: on Windows D3D12/SM6 the Linux gain (19.32, 17.41, 15.04) left the living-room print 0.85/0.84/0.79
# times the web (mean of three locked fruit-bowl crops); the gain is divided by that, still a guess.
# #3096: a quarter of that. The gain was set before the translucent master got the room's diffuse light (#2810), and the two
# together bleached the prints. Measured at 1, 0.5, 0.35, 0.25, 0.1 and 0 on 15 July 13:00 in the kitchen, the living room and
# bedroom 1 (docs/verification/3096/): a quarter gives the web's luminance and contrast within 3 and 8 of 255.
DAY_GAIN = (5.65, 5.2125, 4.75)
LAMP_GAIN = (13.37, 16.89, 24.68)
# Native upper-floor profile guess with the exported warm room light (#2384).
VIOLET_LAMP_GAIN = (80.0, 140.0, 220.0)


def native_colours(row):
    lamp_gain = VIOLET_LAMP_GAIN if row["id"] == "f-curtain-bedroom4" else LAMP_GAIN
    return ([v * gain for v, gain in zip(row["daylight"], DAY_GAIN)],
            [v * gain for v, gain in zip(row["lamp"], lamp_gain)])


def emission(g, day, dusk, supply, lit, daylight_colour, lamp_colour):
    # Native DuskLight = Daylight * (1 - 0.6 * overcast). The blind's daylight factor uses 0.5.
    sky = g.op("Add_DoubleDouble", A=day, B=g.op("Multiply_DoubleDouble", A="0.8333333333333333",
               B=g.op("Subtract_DoubleDouble", A=dusk, B=day)))
    sky = g.op("FClamp", Value=sky, Min="0", Max="1")
    powered = g.op("BooleanAND", A=lit, B=g.op("Greater_DoubleDouble", A=supply, B="0.5"))
    lamp = g.op("SelectVector", A=lamp_colour, B="0,0,0", bPickA=powered)
    return g.op("Add_VectorVector", A=g.op("Multiply_VectorFloat", A=daylight_colour, B=sky), B=lamp)


def lamp_visibility(signature):
    # UE's variable spawner uses the declaring class of bHidden. In an Actor graph that
    # getter always means self. A function library exposes the real target actor pin.
    import unreal as u
    import player_parts as pp
    path = VISIBILITY
    method = "IsLampVisible"
    assets = u.EditorAssetLibrary
    if assets.does_asset_exist(path):
        bp = assets.load_asset(path)
        if assets.get_metadata_tag(bp, "Lunden.SpecHash") == signature:
            return pp.class_path(path) + ":" + method
        if u.BlueprintEditorLibrary.find_graph(bp, method):
            u.BlueprintEditorLibrary.remove_function_graph(bp, method)
    else:
        folder, name = path.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, u.BlueprintFunctionLibraryFactory())
    actor = u.BlueprintEditorLibrary.get_object_reference_type(u.Actor.static_class())
    g, pins = pp.function(bp, method, [("Lamp", actor)], [("Visible", pp.BOOL)], pure=True)
    g.ret(Visible=g.op("Not_PreBool", A=g.get("bHidden", "/Script/Engine.Actor", pins["Lamp"])))
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", signature)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return pp.class_path(path) + ":" + method


def controller():
    import unreal as u
    import player_parts as pp
    assets, bp_lib = u.EditorAssetLibrary, u.BlueprintEditorLibrary
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    lamp = assets.load_asset(LAMP)
    weather = assets.load_asset(WEATHER)
    if not lamp or not weather:
        raise RuntimeError("Build the Lunden lighting assets before building the curtain controller")
    if assets.does_asset_exist(PATH):
        bp = assets.load_asset(PATH)
        visibility = assets.load_asset(VISIBILITY) if assets.does_asset_exist(VISIBILITY) else None
        if (assets.get_metadata_tag(bp, "Lunden.SpecHash") == signature and visibility
                and assets.get_metadata_tag(visibility, "Lunden.SpecHash") == signature):
            return bp.generated_class()
        # Remove event calls before deleting their implementation. The graph helper compiles
        # between those operations when rebuilding a warm checkout.
        events = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
        if APPLY in map(str, bp_lib.list_graph_names(bp)):
            bp_lib.remove_function_graph(bp, APPLY)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    # Removing a library function compiles its dependent Blueprints immediately.
    # Retire this caller first, or a warm rebuild logs a missing IsLampVisible
    # compiler error even though the final regenerated controller is valid.
    visible = lamp_visibility(signature)
    fields = {"LampTags": pp.array(pp.NAME), "Panels": pp.array(bp_lib.get_object_reference_type(u.StaticMeshActor.static_class())),
              "DaylightColour": pp.VEC, "LampColour": pp.VEC}
    pp.variables(bp, {**fields, "RoomLit": pp.BOOL, "AppliedColour": pp.VEC, "Applied": pp.BOOL,
                      "Shown": bp_lib.get_object_reference_type(u.MaterialInterface.static_class())})
    for name in fields:
        bp_lib.set_blueprint_variable_instance_editable(bp, name, True)
    g, _ = pp.function(bp, APPLY)
    g.set("RoomLit", False)
    # Using the lamp class index also finds a lighting sublevel that streamed in after this actor.
    lamp_class = lamp.generated_class().get_path_name()
    found = g.run("GameplayStatics:GetAllActorsOfClass", ActorClass=lamp_class)
    actor, _, complete = g.loop(pp.out(found, "OutActors"))
    typed = g.cast(actor, ["CastToActor", "Cast To Actor"], u.Actor.static_class(), lamp.generated_class())
    g.branch(g.get("IsOn", lamp_class, typed))
    g.branch(g.pure(visible, result="Visible", Lamp=typed))
    # Seasonal lamps and regular lamps carry the same stable lamp:<id> tag.
    id_tag, _, _ = g.loop(g.get("LampTags"))
    g.branch(g.pure("Actor:ActorHasTag", target=typed, Tag=id_tag))
    g.set("RoomLit", True)
    g = g.fork(complete, 750)

    def read(name):
        return g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=weather.get_path_name(), ParameterName=name)

    colour = emission(g, read("Daylight"), read("DuskLight"), read("PowerAvailable"),
                      g.get("RoomLit"), g.get("DaylightColour"), g.get("LampColour"))
    same = g.op("EqualExactly_VectorVector", A=colour, B=g.get("AppliedColour"))

    def shown():
        first = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", g.item(g.get("Panels"), 0))
        return g.pure("PrimitiveComponent:GetMaterial", target=first, ElementIndex=0)

    # #2860: a fabric choice (furniture_fabric_graph SetFabricOn) swaps the cloth's material; the new one gets the glow too
    kept = g.op("EqualEqual_ObjectObject", A=shown(), B=g.get("Shown"))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("BooleanAND", A=same, B=g.get("Applied")), B=kept)))
    g.set("AppliedColour", colour)
    g.set("Applied", True)
    panel, _, _ = g.loop(g.get("Panels"))
    mesh = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", panel)
    g.run("MeshComponent:SetVectorParameterValueOnMaterials", target=mesh, ParameterName="EmissiveFactor", ParameterValue=g.get("AppliedColour"))
    g.set("Shown", shown())
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetActorTickInterval", TickInterval=".2")
    g.run(pp.class_path(PATH) + ":" + APPLY)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 550)
    g.run(pp.class_path(PATH) + ":" + APPLY)
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", signature)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def main():
    import unreal as u
    import player_parts as pp
    import blind_light
    import curtain_wind
    import window_coverings
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
    rows = measurements.get("furnishing", {}).get("curtains")
    if rows is None:  # earlier exports and partial exports still build the original interaction level
        u.log("LUNDEN_CURTAINS: no exported cloth profiles")
        return
    levels = u.EditorLoadingAndSavingUtils
    cls = controller()  # finish compiling/saving before obtaining any instance references
    covering_rows = measurements.get("interaction", {}).get("windowCoverings", [])
    covering_listener = window_coverings.controller() if covering_rows else None
    blind_rows = measurements.get("interaction", {}).get("windowCoveringLight")
    # #2751: Blinds.update's room daylight and white-blind glow (built before any instance reference, as above)
    blind_cls = blind_light.controller(pp.class_path(VISIBILITY) + ":IsLampVisible", covering_listener) \
        if blind_rows and covering_listener else None
    alternates = window_coverings.alternate_meshes(covering_rows)
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level before its curtain controllers")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    all_actors = actors.get_all_level_actors()
    by_id = {str(a.tags[0]): a for a in all_actors if a.tags}
    existing = {str(a.tags[1]): a for a in all_actors if len(a.tags) == 2 and str(a.tags[0]) == TAG}
    panels_by_source, changed = window_coverings.build(covering_rows, actors, by_id, alternates, covering_listener)
    panels_by_row = {}
    for row in rows:
        panels = [by_id[node] for node in row["nodes"]]
        panels += [panels_by_source[node] for node in row["nodes"] if node in panels_by_source]
        panels_by_row[row["id"]] = panels
        sources = [by_id[node] for node in row["nodes"]] + [by_id[node] for node in row["nodes"] if node in panels_by_source]
        for panel, source in zip(panels, sources):
            changed = curtain_wind.renew(panel, source, row["key"]) or changed
        for panel in panels:
            materials = panel.static_mesh_component.get_materials()
            if len(materials) != 1 or not materials[0] or materials[0].get_name() != row["key"]:
                raise RuntimeError("Curtain print or material slots changed: " + row["id"])
        a = existing.pop(row["id"], None)
        if not a:
            a = actors.spawn_actor_from_class(cls, panels[0].get_actor_location())
            a.set_actor_label(row["id"] + " light")
            a.tags = [u.Name(TAG), u.Name(row["id"])]
            changed = True
        day, lamp = native_colours(row)
        for name, expected in {"LampTags": [u.Name("lamp:" + i) for i in row["lamps"]], "Panels": panels,
                               "DaylightColour": u.Vector(*day), "LampColour": u.Vector(*lamp)}.items():
            actual = a.get_editor_property(name)
            if (list(actual) if isinstance(expected, list) else actual) != expected:
                a.set_editor_property(name, expected)
                changed = True
    # #2752: the draught (src/curtainwind.js) before the gardin choices, which are built under the panels' material
    changed = curtain_wind.apply(rows, lambda row: panels_by_row[row["id"]], actors.get_all_level_actors(), actors) or changed
    if blind_cls:
        changed = blind_light.place(blind_rows, covering_rows, actors, blind_cls, measurements.get("lights", [])) or changed
    for old in existing.values():
        if not actors.destroy_actor(old):
            raise RuntimeError("Could not remove a retired curtain controller")
        changed = True
    if fabric := measurements.get("interaction", {}).get("furnitureMaterials", {}).get("curtains"):
        # #2860: the gardin choices go to the furniture receiver that build_interaction bound; only now do the
        # alternate panels and their pick boxes exist
        import furniture_fabric_assets as fabric_assets
        all_actors = actors.get_all_level_actors()
        hub, = [a for a in all_actors if a.get_class().get_name() == "BP_LundenFurnitureLayout_C" and a.get_editor_property("IsHub")]
        by_id = {str(a.tags[0]): a for a in all_actors if a.tags}
        picks = {}
        for a in all_actors:
            for tag in map(str, a.tags):
                if tag.startswith("window-covering-use:"):
                    picks.setdefault(tag.split(":", 1)[1], []).append(a)
        fabric_assets.bind_curtains(hub, fabric,
                                    lambda node: [by_id[node]] + ([panels_by_source[node]] if node in panels_by_source else []),
                                    lambda panel: picks.get(str(panel.tags[0]), []))
        changed = True
    if changed and not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save the generated curtain controllers in " + LEVEL)
    u.log(f"LUNDEN_CURTAINS_OK {len(rows)} controllers in {LEVEL}, changed={changed}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
