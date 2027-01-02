# Unreal without the editor

How to change and test the Unreal version on a computer without the Unreal editor or engine, such as a cloud
session (user, 2026-12-31, #3467). The [rules](../../.orchestra/project.md#unreal-source-changes-without-the-editor)
say what may be pushed and who builds it. This guide holds the methods. Add to it when you find a better one.

## What can be changed as text

The committed `.uasset` and `.umap` files are output. Their sources are text:

| To change | Edit | Built by |
|---|---|---|
| Blueprint logic, widgets, input, levels | `tools/unreal-engine/python/build_<area>.py` and the modules it imports | that builder |
| Materials and shaders | the same builders, `material-map.json`, `*.hlsl`, HLSL strings in the Python files | `build_materials.py` or the area's builder |
| Light, sky, weather | `build_lighting.py`, `sky_clouds.py`, `window_light.py` and similar | `build_lighting.py` and others |
| Geometry, measurements, colours that the web owns | the web source, then the [export](unreal.md) | `import_world.py` |
| Project settings | `unreal/Lunden/Config/*.ini`, `Lunden.uproject` | nothing to build |
| Launcher | `unreal/Launcher/` (C#, .NET 10) | `dotnet build` |

A builder hashes its sources into a stamp, so the next `sync-import.ps1` on Windows rebuilds what changed by itself.
The [module map](unreal.md#module-and-file-map) says which file owns what. `grep` for the web function's name finds the
port, since the builders name the web code they transcribe.

## What can be checked without Unreal

Choose the checks the change can reasonably affect. The release runs everything.

| Check | Command | Shows | Does not show |
|---|---|---|---|
| Blueprint graph code | `python3 tools/unreal-engine/check-graphs.py [module:function]` | Python errors in a builder's graph code, undeclared members, doubled locals, wrong arguments to the Blueprint's own functions or calls before they are built, and in the full-screen widget views a panel used as a variable (#3496; furniture and its views by default) | pin names and types, wiring, engine functions |
| Builder scripts | `python3 tools/unreal-engine/check-without-editor.py` | syntax, engine names no earlier builder has used, changed HLSL that does not compile | pin names, wiring, the picture |
| Plain Python tests | `python3 tools/unreal-engine/tests/<name>_test.py` (or `.test.py`) | logic that runs without `unreal`, or with a stand-in module | the built asset |
| Blueprint logic | a test with `tools/unreal-engine/graph_sim.py`, such as [`ride_crash_test.py`](../../tools/unreal-engine/tests/ride_crash_test.py) | what a builder's functions do, step by step, beside the web's own functions | engine pin names and types, physics, the picture |
| Node tests | `node --test tools/unreal-engine/tests/<name>.test.mjs` | export, contracts, tables, stamps | the built asset |
| Contracts | `node tools/unreal-engine/check-contracts.mjs [name ...]` (half a minute for all) | that the port's numbers and transcribed code still follow the web | how they look |
| Launcher | `dotnet test unreal/Launcher.Tests/Lunden.Launcher.Tests.csproj` | launcher logic against the local worker | Windows windows, signing |
| Calculation | a small test such as [`wand_spark_test.py`](../../tools/unreal-engine/tests/wand_spark_test.py) | colour and brightness through the game's tonemapper | shadows, GI, reflections, anti-aliasing |
| The figure's material | `python3 tools/unreal-engine/tests/avatar_material_test.py` | `M_LundenLook`'s Custom nodes: every input linked and used, the code compiles (#3499; copy it for another material built in a function) | the picture |
| The cats' models | `node tools/unreal-engine/tests/cat-rig-web.cjs URL OUT [breed/coat[/kitten]…]` | the GLB as the export writes it, read back: bones, slots, every clip, a walk that loops, feet on the floor; a contact sheet per cat (#3552) | Unreal's import, the coat's material |
| A bicycle's moving parts | `python3 tools/unreal-engine/tests/bicycle_parts_test.py` | the cut into wheels, crank, pedals and steering against the web model's own labels, the pivots against the web's matrices, another player's hips and grips at three body sizes (#3526) | the built meshes, the look |
| Shader picture | `node tools/unreal-engine/shader-picture.mjs FILE out.png --shown` | a Custom node's HLSL drawn as it looks through the game's exposure and curve | lights, textures, TSR, bloom, code that calls Unreal's own functions |
| Shader on a floor | `node tools/unreal-engine/shader-floor.mjs INSTANCE out.png --web 'src/patio.js#pavingTexture'` | an `M_LundenTiled` instance beside the web's map through a player's eye, with the joints' darkness and the face tone against the web by distance | lights, TSR, snow, rain, leaves |
| TV programmes | `node tools/unreal-engine/tests/home_tv_picture.mjs out.png` | all seven programmes beside the web's, with a limit on the difference | the room's light from the TV |
| Web picture | a web capture from the same camera ([debug parameters](local-development.md)) | the target | Unreal's own result |

Notes:

- `graph_sim.py` (#3486) loads a builder module with stand-ins for `unreal` and `player_parts`, records the graphs it makes and
  runs them in Python with the Blueprint rules (pure nodes computed again at every use, `Sequence`, returns out of a loop). The test
  gives the engine's answers (traces, time, components). It stops at a variable that is not declared, an output read
  before its node has run and an unknown maths node. It fits a module that builds with `pp.function` and `g.op`/`g.run`/`g.set`;
  add a missing maths node to `OPS` or a missing `Graph` method when a test needs it.
- `fn_sim.py` (#3479) does the same for graphs made with the `Fn` class of `build_avatar_looks.py` (the figure code, the editor menu's choices),
  which talks to the graph editor itself: it stands in for nodes, pins and links, and runs the finished functions. It also fails on an exec output
  linked twice and an input with two sources. [`avatar_code_test.py`](../../tools/unreal-engine/tests/avatar_code_test.py) runs `ParseLook`, `EncodeLook`,
  `SetChoice` and the rest on the web's samples and on random menu edits (`node tools/unreal-engine/avatar-looks.mjs --cases N`).
- `shader-picture.mjs` needs `apt-get install -y glslang-tools spirv-cross` and Playwright. Give each input a value with `--set Name=1,2,3`,
  and use `--sheet Name=0,1,2` for one column per value. For a new material, compare with the web's own picture as
  `home_tv_picture.mjs` does; that found letters and bubbles that no calculation would have shown.
- A look code, table or packing shared with the web is checked by its generator against the web's own functions. Extend the
  generator's cases until the new branch is used (`avatar-looks.mjs` stops when no case packs the grey hair, #3469).
- A stale contract (#3498; also reported by the workflow *Unreal contracts* on the push that caused it) means the web code the port
  follows has changed. Look at the change, carry it over or note it in the group's issue, then run the named generator and commit
  the JSON. Hash only the function a port follows, not a whole shared file such as `src/player.js`, or every other change there fails the check.
- `check-without-editor.py` needs `glslangValidator` for the HLSL part: `apt-get install -y glslang-tools`. It guesses a
  Custom node's input types from the code; use `--type Name=float3` when it guesses wrong. With `--all`, some older nodes
  fail only because of those guesses. An "unproved engine name" is not an error. Look it up in Epic's Python API and
  mention it on the follow-up line. Node code that a function puts together is compiled when the function's name ends in
  `hlsl` and it takes no arguments; the count on the file's line says how many nodes were compiled.
- Two faults from sources written without the editor stopped the build in #3466, so look for them: a setter that the engine marks
  `BlueprintSetter` (`SpinBox` `delta`) has no Python method, only `set_editor_property`; and a Blueprint function must be built
  and compiled before another one calls it, which `avatar_code_test.py` does not see because it chooses its own order.
- Old pictures of a pruned verification folder are still in Git: `git show <commit>:docs/verification/<issue>/<file>`, with the
  commit from the issue's link. Measure them before a change. Check with `git log -S` whether a later commit already fixed the line.
- The launcher tests need `npm install --prefix . --no-save --no-package-lock --ignore-scripts three@0.170.0` first, as in
  `.github/workflows/launcher-tests.yml`, and find their fixtures by walking up from the build folder, so keep the
  output inside the checkout. Use a separate copy to keep the working checkout clean. In a cloud session the tests
  that start the local worker take several minutes and the other 64 about three seconds, so run only the affected classes with
  `--filter "FullyQualifiedName~<class>"`.
- `tests/sky-cloud-shaders.py` runs a web shader and its Unreal node on the same Vulkan device and compares the numbers.
  It needs `dxc` and `vkrunner`. It has not been tried in a cloud session. Software Vulkan (`mesa-vulkan-drivers`) may be enough.

## Calculating a colour or brightness

Many visual differences come from the order of operations, not from the model. The scene value passes the locked exposure
and then the web's own tonemapper, which Unreal copies:

1. An emissive value `E` shows as the web's `E × 2^EXPOSURE_BIAS` (`build_lighting.py`; `river_material.display_gain()` is
   the inverse).
2. `neutral_tonemap.py` holds the curve (`NEUTRAL_HLSL`), then the sRGB encoding.
3. Web materials with `toneMapped: false`, and additive ones, are added after that curve. Unreal adds them before it.

A picture that is much too dark with dull highlights is often just missing step 1: the TVs, the New Year screen and the
cinema were (#3014, #3049, #3005), and white shown as about 101 of 255 is the sign of it. Check with
[`screen_gain_test.py`](../../tools/unreal-engine/tests/screen_gain_test.py)'s formula, then look for `display_gain()` in the builder.

First reproduce the known wrong picture: if the calculation does not give the colour in the old Unreal capture, it is
missing something, and its answer for the new value is worth nothing. For the wand sparkles (#3247) it gave the old
pink, so the new values could be chosen from it. Test several backgrounds, light and dark. Lamps, shadows, bounced light and
Lumen cannot be calculated this way; use earlier measurements from the issue or leave the line for Windows.

## Handing over to Windows

Write the line in #3466 so that the next session needs no detective work: commit, builder, test, the view with its time of
day, the old value and the expected new one, and any unproved engine name.

## Improving the tools

Look for the next improvement in every session, with or without the editor. Wanted:

- **Pin check.** `graph_sim.py` already records and runs a builder's graph. Compare its node and pin names and types with a list that
  the editor writes out once per engine version. It would catch most errors that today need a Windows build.
- **Shader pictures.** Render a Custom node's HLSL to an image with software Vulkan or in Chromium, next to the web's.
- **Better type guesses** in `check-without-editor.py`, read from the builder's own input wiring.
- **Faster Windows rounds:** build only the builders on the #3466 lines, and take all their pictures in one editor start.

Not chosen: installing the Unreal editor on Linux in the cloud. Windows is the only Unreal target (#3420), and a cloud
session has no GPU, about 15 GB of memory and a new disk every time.
