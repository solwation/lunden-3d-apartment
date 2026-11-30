// Three.js r170 source-probe lighting and display-space alpha. Fixed daytime diagnostic.
struct SourceDisplay
{
    float3 encode(float3 color)
    {
        float low = min(color.r, min(color.g, color.b));
        color -= low < 0.08 ? low - 6.25 * low * low : 0.04;
        float peak = max(color.r, max(color.g, color.b));
        if (peak >= 0.76)
        {
            float compressed = 1.0 - 0.0576 / (peak + 0.24 - 0.76);
            float gray = 1.0 - 1.0 / (0.15 * (peak - compressed) + 1.0);
            color = lerp(color * compressed / peak, compressed.xxx, gray);
        }
        color = max(color, 0.0);
        return lerp(pow(color, 1.0 / 2.4) * 1.055 - 0.055, color * 12.92,
                    float3(color <= 0.0031308));
    }

};
struct SourceEnvironment
{
    float3 sampleCube(Texture2D Tex, SamplerState Sampler, float3 direction, int mip)
    {
        float3 a = abs(direction);
        int face;
        float2 signedUV;
        if (a.x > a.z && a.x > a.y)
        {
            face = direction.x > 0 ? 0 : 3;
            signedUV = float2(face == 0 ? direction.z : -direction.z, direction.y) / a.x;
        }
        else if (a.z >= a.x && a.z > a.y)
        {
            face = direction.z > 0 ? 2 : 5;
            signedUV = float2(face == 2 ? -direction.x : direction.x, direction.y) / a.z;
        }
        else
        {
            face = direction.y > 0 ? 1 : 4;
            signedUV = float2(-direction.x, face == 1 ? -direction.z : direction.z) / a.y;
        }
        float size = exp2(max(4, mip));
        float2 uv = (0.5 * (signedUV + 1.0)) * (size - 2.0) + 1.0;
        uv.x += (face % 3) * size + max(4 - mip, 0) * 48.0;
        uv.y += (face > 2 ? size : 0.0) + 4.0 * (64.0 - size);
        return Tex.SampleLevel(Sampler, uv / float2(336.0, 256.0), 0).rgb;
    }

    float3 directLight(float3 n, float3 view, float3 direction, float3 light, float3 color, float roughness)
    {
        float nl = saturate(dot(n, direction));
        float nv = saturate(dot(n, view));
        float3 halfway = normalize(direction + view);
        float nh = saturate(dot(n, halfway));
        float vh = saturate(dot(view, halfway));
        float alpha2 = roughness * roughness * roughness * roughness;
        float fresnel = 0.04 + 0.96 * exp2((-5.55473 * vh - 6.98316) * vh);
        float denominator = nh * nh * (alpha2 - 1.0) + 1.0;
        float distribution = alpha2 / max(denominator * denominator, 1.0e-6);
        float gv = nl * sqrt(alpha2 + (1.0 - alpha2) * nv * nv);
        float gl = nv * sqrt(alpha2 + (1.0 - alpha2) * nl * nl);
        float visibility = 0.5 / max(gv + gl, 1.0e-6);
        return nl * light * (color + fresnel * distribution * visibility) / 3.14159265359;
    }
};

if (CompositionAlpha <= 0.0) return Background;
float3 camera = Cam.xzy * 0.01;
float3 world = WPos.xzy * 0.01;
float3 ray = world - camera;
if (camera.z <= 12.70461 || ray.z >= -0.00001) return Background;
float nearest = 2.0;
{ float t = (12.606600000380 - camera.z) / ray.z;
  float2 p = camera.xy + ray.xy * t;
  if (t > 0.0 && t <= 1.0 && p.x >= 2.7914999498 && p.x <= 4.9013000502 && p.y >= 2.1500000060 && p.y <= 2.5999999940) nearest = min(nearest, t);
}
{ float t = (12.606600000380 - camera.z) / ray.z;
  float2 p = camera.xy + ray.xy * t;
  if (t > 0.0 && t <= 1.0 && p.x >= 3.5599299781 && p.x <= 4.8413000219 && p.y >= 0.6599999809 && p.y <= 2.1200000191) nearest = min(nearest, t);
}
{ float t = (12.634600000052 - camera.z) / ray.z;
  float2 p = camera.xy + ray.xy * t;
  if (t > 0.0 && t <= 1.0 && p.x >= 2.8964999920 && p.x <= 3.4549300080 && p.y >= 0.7049999976 && p.y <= 2.0750000024) nearest = min(nearest, t);
}
{ float t = (12.704600000052 - camera.z) / ray.z;
  float2 p = camera.xy + ray.xy * t;
  if (t > 0.0 && t <= 1.0 && p.x >= 1.0246999971 && p.x <= 1.8886000029 && p.y >= 0.0999999771 && p.y <= 2.0270000229) nearest = min(nearest, t);
}
{ float t = (12.676600000380 - camera.z) / ray.z;
  float2 p = camera.xy + ray.xy * t;
  if (t > 0.0 && t <= 1.0 && p.x >= 0.9517000131 && p.x <= 1.9615999869 && p.y >= 2.1000000000 && p.y <= 2.6000000000) nearest = min(nearest, t);
}
{ float t = (12.606600000380 - camera.z) / ray.z;
  float2 p = camera.xy + ray.xy * t;
  if (t > 0.0 && t <= 1.0 && p.x >= 0.6519000094 && p.x <= 2.2616999906 && p.y >= 5.2499999970 && p.y <= 5.6500000030) nearest = min(nearest, t);
}
{ float t = (12.634600000052 - camera.z) / ray.z;
  float2 p = camera.xy + ray.xy * t;
  if (t > 0.0 && t <= 1.0 && p.x >= 0.7569000285 && p.x <= 2.1566999715 && p.y >= 4.0549999976 && p.y <= 5.1750000024) nearest = min(nearest, t);
}
{ float t = (12.634600000052 - camera.z) / ray.z;
  float2 p = camera.xy + ray.xy * t;
  if (t > 0.0 && t <= 1.0 && p.x >= 3.2466999928 && p.x <= 4.4465000072 && p.y >= 4.0549999833 && p.y <= 5.3950000167) nearest = min(nearest, t);
}
if (nearest > 1.0) return Background;
SourceEnvironment source;
float3 view = -normalize(ray);
float3 n = float3(0.0, 0.0, 1.0);
float nv = saturate(dot(n, view));
float roughness = 0.0525; // Three minimum over the source material's 0.02
float3 reflected = normalize(lerp(reflect(-view, n), n, roughness * roughness));
float3 radiance = source.sampleCube(Atlas, AtlasSampler, reflected, 6);
float3 irradiance = source.sampleCube(Atlas, AtlasSampler, n, -2);
float4 r = roughness * float4(-1.0, -0.0275, -0.572, 0.022) + float4(1.0, 0.0425, 1.04, -0.04);
float a = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
float2 fab = float2(-1.04, 1.04) * a + r.zw;
float singleScatter = 0.04 * fab.x + fab.y;
float missing = 1.0 - (fab.x + fab.y);
float average = 0.04 + 0.96 / 21.0;
float multiScatter = singleScatter * average / (1.0 - missing * average) * missing;
float3 painted = 1.000000000000 * (radiance * singleScatter +
    irradiance * (multiScatter + float3(0.396755230715,0.603827338848,0.768151147243) * (1.0 - singleScatter - multiScatter)));
float3 indirect = float3(0.396755230715,0.603827338848,0.768151147243) * (float3(0.275000000000,0.275000000000,0.275000000000) + lerp(float3(1.042286893274,0.998943507043,0.915459203413), float3(1.275317919308,1.389217497727,1.550000000000), 0.5 * n.y + 0.5)) / 3.14159265359;
float3 direct = source.directLight(n, view, normalize(float3(8.000000000000,6.000000000000,-5.000000000000)), float3(0.316631411036,0.322553649696,0.350000000000), float3(0.396755230715,0.603827338848,0.768151147243), roughness) +
                source.directLight(n, view, normalize(float3(0.329024906915,0.832794289175,0.445192410703)), float3(3.000000000000,2.638867190655,2.147080501502), float3(0.396755230715,0.603827338848,0.768151147243), roughness);
SourceDisplay display;
float3 glass = display.encode((painted + indirect + direct) * 1.500000000000);
return lerp(Background, glass, CompositionAlpha);
