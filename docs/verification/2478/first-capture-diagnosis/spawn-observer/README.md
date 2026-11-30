# Private spawn-return observation preparation

No native execution is authorized by this preparation. This is diagnostic instrumentation, not a performance fix or complete #2478 acceptance.

The existing read diagnosis is preserved unchanged in the parent directory. Its broader staged proposal is now narrowed to **only outer render_view and spawn return boundaries**, as approved by Root. No finish_loading/capture_scene/export instrumentation is implemented.

## Exact integration contract

After fresh UI/water receipts, PIE termination and the separately planned Pilot-only check, use only the separately owned rendered SourceSnapshot module:

- module: `/home/devcontainers/.local/state/lunden-codex-20261130/2544/rendered-preparation/capture-source/tools/unreal-engine/python/screenshot_level.py`
- SHA-256: `c6bff945132b71cdc85031ffe7f5efc8ab7afe538ed700a6109735ed5fda5631`
- exact ordered names: `patio-winter`, `patio-summer`, `patio-winter-return`

linux_release explicitly imports this module from its pinned source before PilotHelper. Conflicting cached modules cause refusal, not general cache clearing. The observer begins only after Pilot returns. It must surround the fresh runpy execution of the pinned capture_lighting entrypoint; that file's `from screenshot_level import render_view, spawn` must happen **inside** the context. No previously imported capture_lighting alias may bypass it.

```python
with observe_render_spawn(
    screenshot_level, SNAPSHOT / 'tools/unreal-engine/python/screenshot_level.py',
    'c6bff945132b71cdc85031ffe7f5efc8ab7afe538ed700a6109735ed5fda5631',
    NEW_OUTPUT / 'spawn-boundaries-2478.jsonl',
    ('patio-winter', 'patio-summer', 'patio-winter-return'),
):
    runpy.run_path(str(SNAPSHOT / 'tools/unreal-engine/tests/capture_lighting.py'), run_name='__main__')
```

The caller still supplies the previously reviewed scene/output/--exposure=game argv and package, PC, display, owner, total-budget and native-result guards. This observer never sets argv, imports Unreal, starts a process, changes a world, saves a package, adds a capture or calls a native API directly. It delegates each accepted render once to the original callable with identical args/kwargs. That original function dynamically resolves only the temporary spawn wrapper; its body, captured scene and original 24 Lumen capture calls remain unchanged. The native spawn is called exactly once with the same argument objects. The wrappers validate the three names/order and one spawn per render.

The private module's original __file__/SHA is checked before installation. Its function globals must be the same module dictionary with the original spawn. The first JSONL row binds that source path/SHA, the observer's own path/SHA and names. Both original Python callables are restored by identity in finally on success or error, including logging/installation errors. No Unreal native API is monkeypatched. `capture_lighting` is an owned runpy namespace; no surviving consumer alias may later be used after restoration.

## Meaningful CPU checks

`test_observe_spawn.py` has exactly two focused checks:

1. Three allowed normal renders return the same objects, forward argument objects/kwargs and call each spawn once, produce ordered boundaries, and restore both exact callables.
2. A native-spawn sentinel exception retains its identity and both original callables are restored even when writing its diagnostic error event is deliberately made to fail. Partial rows remain; error logging must never replace the original exception.

The preserved raw result is `cpu-contracts.log`: 2/2 pass, 0.003 s. These CPU stand-ins do not claim a native spawn returned or any image passed. No passed product/image suite was repeated.

## Interpretation and limits

- render-begin + spawn-before, without spawn-after: no observed return from the native placement call before cancellation/failure. This narrows the stage but does not identify an internal stack or cause.
- spawn-after, without render-end: placement returned; setup, finish-loading, capture submissions, target readback and PNG remain one unresolved interval.
- render-end: the unchanged helper returned; PNG integrity, source poses, native Automation, cleanup and whole-image review remain separate acceptance gates.
- Missing rows can also reflect a log-write failure or abrupt termination. Original exceptions take priority over diagnostic I/O errors; require the full raw JSONL plus actual raw logs/statuses. Final observer-restored is a positive cleanup marker, never inferred if absent.

The observer writes and flushes small JSONL records; this I/O may affect timing and must be disclosed. It does not introspect native argument objects or call actor getters. It only observes the existing three #2543 images within the later already necessary #2544 invocation: no new image/editor, retry or time extension. Root must review the final combined manifest/import/finally lifecycle before any render-go. The #2478 same-state Nanite comparison and optimization remain unverified. No public-app port or app release applies to this private original-only Unreal harness work.
