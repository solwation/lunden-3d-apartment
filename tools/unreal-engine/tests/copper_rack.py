"""#3096 opt-in checks for the matched July poses from copper-rack-web.cjs."""
import unreal as u


def glass(game, one):
    # #3438 glass is the first child of each bottle. No label, cap, foil or background.
    colours = ('101a11', '0d140d', '111c12', '121d12', '0f1910', '0e150e', '101a11', '121e13')
    for index, rgb in enumerate(colours, 18):
        kind = 'champagne' if index in (19, 23) else 'wine'
        tag = f'furn_living_{kind}_{index}__1'
        mesh = one(game, tag).get_component_by_class(u.StaticMeshComponent)
        yield kind, tag, rgb, mesh


def bottle_materials(game, one, corrected):
    parts = 0
    for kind, tag, rgb, mesh in glass(game, one):
        material = mesh.get_material(0)
        if corrected:
            import rack_glass
            # A warm sync can retain the old interaction map even after a new GLB
            # import. Check all six parts from #3438 in the running game.
            for index in range(1, 7):
                part = tag[:-1] + str(index)
                if one(game, part) is None:
                    raise RuntimeError(f"Missing or duplicate bottle part {part}")
                parts += 1
            tint = u.MaterialEditingLibrary.get_material_instance_vector_parameter_value(material, 'BaseColorFactor')
            if '/RackGlass/' not in material.get_path_name() or abs(tint.a - rack_glass.OPACITY[kind]) > .0001:
                raise RuntimeError(f'{tag}: wrong glass override {material} {tint}')
        base = material.get_base_material().get_name()
        key = material.get_name()
        u.log(f'LUNDEN_BOTTLE {tag} {key} {base} {material.get_blend_mode()}')
        if key != f'std_{rgb}_r8_m12_a90' or base != 'M_LundenGltfSurfaceForward' or material.get_blend_mode() != u.BlendMode.BLEND_TRANSLUCENT:
            raise RuntimeError(f'{tag}: unexpected glass instance {key} / {base}')
    if corrected:
        u.log(f'LUNDEN_BOTTLE_PARTS {parts}')


def switch(game, one, lit):
    # The kitchen pendant and ceiling pool belong to the same web room switch.
    for name in ('room_kok-matplats_l0_x350_z141', 'room_kok-matplats_l0_x392_z287'):
        one(game, 'lamp:' + name).call_method('TurnOn' if lit else 'TurnOff')


def reflections(game, one, lit):
    for tag, expected in [('reflection:kitchen-copper', lit), ('reflection:silvia', False)]:
        actor = one(game, tag)
        shade = one(game, str(actor.get_editor_property('ShadeTag')))
        mid = shade.get_component_by_class(u.StaticMeshComponent).get_material(0)
        if mid != actor.get_editor_property('CopperMID') or not isinstance(mid, u.MaterialInstanceDynamic):
            raise RuntimeError('Missing live reflection on ' + tag)
        value = mid.get_scalar_parameter_value('SilviaRoomOn')
        u.log(f'LUNDEN_REFLECTION {tag} switched={value}')
        if value != float(expected):
            raise RuntimeError(f'{tag}: expected switch {expected}, got {value}')


def originals(game, one, target):
    # Optional reference frames last in this PIE session only. The mesh slots keep
    # their original glTF materials beneath both the room MID and the rack overrides.
    if target == 'rack':
        for _, _, _, mesh in glass(game, one):
            mesh.set_material(0, mesh.static_mesh.get_material(0))
    elif target == 'lamp':
        controller = one(game, 'reflection:kitchen-copper')
        shade = one(game, str(controller.get_editor_property('ShadeTag')))
        mesh = shade.get_component_by_class(u.StaticMeshComponent)
        mesh.set_material(0, mesh.static_mesh.get_material(0))
    else:
        raise ValueError(f'Unexpected surface {target}')
