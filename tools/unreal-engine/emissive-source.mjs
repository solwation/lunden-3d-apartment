// #2460: glTF may split radiance between emissiveFactor and KHR_materials_emissive_strength.
// Check their product against the source, before any native exposure conversion.
export function emissiveProblems(glb, materials) {
  const problems = [];
  for (const material of glb.materials ?? []) {
    const source = materials[material.name];
    if (!source?.emissive || source.unlit) continue;
    const intensity = source.emissiveIntensity;
    if (!/^#[0-9a-f]{6}$/i.test(source.emissive) || !Number.isFinite(intensity) || intensity < 0) {
      problems.push(`${material.name}: invalid source emissive colour/intensity`);
      continue;
    }
    const factor = material.emissiveFactor ?? [0, 0, 0];
    const strength = material.extensions?.KHR_materials_emissive_strength?.emissiveStrength ?? 1;
    const linear = (hex) => {
      const c = parseInt(hex, 16) / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    };
    const wanted = [1, 3, 5].map(i => linear(source.emissive.slice(i, i + 2)) * intensity);
    if (!Array.isArray(factor) || factor.length !== 3 || !Number.isFinite(strength) || strength < 0
        || factor.some((v, i) => !Number.isFinite(v) || v < 0 || Math.abs(v * strength - wanted[i]) > 1e-5 * Math.max(1, wanted[i]))) {
      problems.push(`${material.name}: GLB emissive radiance differs from source emissiveIntensity ${intensity}`);
    }
  }
  return problems;
}
