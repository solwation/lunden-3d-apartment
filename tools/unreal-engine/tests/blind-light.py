"""#2751: the Unreal window pass from live covers equals the web's windowPass / WindowLight.update.

    python3 tools/unreal-engine/tests/blind-light.py <measurements.json>   (node and THREE_DIR=node_modules/three)

window_light.live_passes (the twin of the generated HLSL in M_LundenWindowDaylight) against src/windowlight.js
windowPass and the well rule, for the export pose and random covers of the exported L1007 blinds and curtains;
the room raster against the exported rooms of each covering.
"""
import json
import os
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/unreal-engine/python"))
import window_light  # noqa: E402

WEB = r"""
import { register } from 'node:module';
import { pathToFileURL } from 'node:url';
const root = pathToFileURL((process.env.THREE_DIR || 'node_modules/three') + '/').href;
register('data:text/javascript,' + encodeURIComponent(`
  const root = ${JSON.stringify(root)};
  export async function resolve(s,c,next) {
    if (s === 'three') return {url: root + 'build/three.module.js', shortCircuit: true};
    if (s.startsWith('three/addons/')) return {url: root + 'examples/jsm/' + s.slice(13), shortCircuit: true};
    return next(s,c);
  }`));
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.window ??= globalThis;
const { windowPass } = await import(pathToFileURL(process.argv[1] + '/src/windowlight.js').href);
const { WINDOW_LIGHT } = await import(pathToFileURL(process.argv[1] + '/src/config.js').href);
const fs = await import('node:fs');
const { data, cases } = JSON.parse(fs.readFileSync(0, 'utf8'));
const snap = data.snapshot;
const out = cases.map((covers) => {
  const blinds = snap.blinds.map((b, i) => ({ ...b, out: b.out ?? undefined, cover: covers[i] }));
  const curtains = snap.curtains.map((c, i) => ({ ...c, spec: { facade: c.facade, glass: c.glass }, cover: covers[snap.blinds.length + i] }));
  let below = 0, nb = 0;
  const pass = data.sources.map((s) => {
    if (s.kind === 'well') return null;
    const p = windowPass(s, blinds, curtains);
    if (s.level === 0) { below += p; nb++; }
    return p;
  });
  return pass.map((p) => p ?? WINDOW_LIGHT.well * (nb ? below / nb : 0));
});
console.log(JSON.stringify(out));
"""


def main(path):
    m = json.loads(Path(path).read_text(encoding="utf-8"))
    data, light = m["site"]["windowDaylight"], m["interaction"]["windowCoveringLight"]
    ids = window_light.covering_ids(data)
    assert ids == [b["id"] for b in light["blinds"]] + [c["id"] for c in light["curtains"]], "cover order differs"
    snap = [b["cover"] for b in data["snapshot"]["blinds"]] + [c["cover"] for c in data["snapshot"]["curtains"]]
    for got, s in zip(window_light.live_passes(data, snap), data["sources"]):
        assert abs(got - s["pass"]) < 1e-9, ("export pose", s["id"], got, s["pass"])
    rng = random.Random(2751)
    cases = [[0.0] * len(ids), [1.0] * len(ids), [0.5] * len(ids)] + [[rng.random() for _ in ids] for _ in range(40)]
    web = json.loads(subprocess.run(["node", "--input-type=module", "-e", WEB, str(ROOT)], input=json.dumps({"data": data, "cases": cases}),
                                    capture_output=True, text=True, check=True, env={**os.environ}).stdout)
    worst = max(abs(a - b) for covers, row in zip(cases, web) for a, b in zip(window_light.live_passes(data, covers), row))
    assert worst < 1e-9, worst
    # every covering's room holds raster cells on its level
    for n, room in enumerate(light["rooms"]):
        assert (n + 1) in light["raster"]["levels"][room["level"]], room
    print(f"BLIND_LIGHT_OK {len(ids)} coverings, {len(data['sources'])} home sources, {len(cases)} cover sets, worst {worst:.2e}")


if __name__ == "__main__":
    main(sys.argv[1])
