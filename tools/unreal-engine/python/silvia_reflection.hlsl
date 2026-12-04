// Source material base/metalness/roughness come from the Silvia outer GLB primitive.
// SourceEnvironment.sampleCube is shared with the existing painted-room atlas.
float3 n = normalize(NormalWorld.xzy);
float3 v = normalize(CameraWorld.xzy);
float nv = saturate(dot(n, v));
SourceEnvironment source;
// Match Three's derivative-based filtering without modifying the mesh's roughness pin.
float3 dn = max(abs(ddx(ViewNormal)), abs(ddy(ViewNormal)));
float rough = min(max(Roughness, .0525) + max(dn.x, max(dn.y, dn.z)), 1.0);
float3 reflected = normalize(lerp(reflect(-v, n), n, rough * rough));
float mip = rough >= .8 ? lerp(-2., -1., (1. - rough) / .2) :
            rough >= .4 ? lerp(-1., 2., (.8 - rough) / .4) :
            rough >= .305 ? lerp(2., 3., (.4 - rough) / .095) :
            rough >= .21 ? lerp(3., 4., (.305 - rough) / .095) :
            -2.0 * log2(1.16 * rough);
mip = clamp(mip, -2.0, 6.0);
int lower = (int)floor(mip);
float3 radiance = lerp(source.sampleCube(Atlas, AtlasSampler, reflected, lower),
                       source.sampleCube(Atlas, AtlasSampler, reflected, min(lower + 1, 6)), frac(mip));
float3 irradiance = source.sampleCube(Atlas, AtlasSampler, n, -2);
float4 r = rough * float4(-1., -.0275, -.572, .022) + float4(1., .0425, 1.04, -.04);
float a = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
float2 fab = float2(-1.04, 1.04) * a + r.zw;
float3 f0 = lerp(float3(.04,.04,.04), Base.rgb, Metal);
float3 single = f0 * fab.x + fab.y;
float missing = 1.0 - (fab.x + fab.y);
float3 average = f0 + (1.0 - f0) / 21.0;
float3 multi = single * average * missing / (1.0 - missing * average);
float3 scatter = single + multi;
float diffuseWeight = (1.0 - Metal) * (1.0 - max(scatter.r, max(scatter.g,scatter.b)));
float sourceIntensity = .1 + .8 * saturate(DuskLight) + .45 * (LampOn > .5 && PowerAvailable > .5);
// This local radiance correction accounts for the two renderers' different light on the shade.
// The two endpoints are deliberately conservative against matched day/evening measurements.
float rendererCorrection = lerp(1.25, 1.80, saturate(DuskLight));
return Existing + (DisplayGain * rendererCorrection * sourceIntensity)
    * (radiance * single + irradiance * (multi + Base.rgb * diffuseWeight));
