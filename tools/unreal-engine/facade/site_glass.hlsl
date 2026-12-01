// Port of the shared outdoor canvas from src/neighborglass.js.
// Cube direction: Three world Y is native Z, and PMREM flips the source canvas X.
struct OutdoorGlass {
    float3 decodeSRGB(float3 x) {
        return lerp(x / 12.92, pow((x + .055) / 1.055, 2.4), float3(x > .04045));
    }
    float3 sampleSky(float3 direction, float filterWidth) {
        const float3 sky = $sky;
        const float3 horizon = $horizon;
        const float3 ground = $ground;
        const float3 groundDark = $groundDark;
        const float3 silhouette = $silhouette;
        float3 d = float3(-direction.x, direction.z, direction.y);
        float3 a = abs(d);
        float2 uv;
        int face;
        if (a.x >= max(a.y,a.z)) {
            face = d.x >= 0 ? 0 : 1;
            uv = float2((d.x >= 0 ? -1 : 1) * d.z, -d.y) / a.x;
        } else if (a.y >= a.z) {
            face = d.y >= 0 ? 2 : 3;
            uv = float2(d.x, (d.y >= 0 ? 1 : -1) * d.z) / a.y;
        } else {
            face = d.z >= 0 ? 4 : 5;
            uv = float2((d.z >= 0 ? 1 : -1) * d.x, -d.y) / a.z;
        }
        uv = .5 * (uv + 1);
        float3 colour = lerp(sky,horizon,saturate(uv.y / .56));
        colour = lerp(colour,ground,saturate((uv.y - .56) / .04));
        colour = lerp(colour,groundDark,saturate((uv.y - .60) / .40));
        if (face != 2 && abs(uv.y - .53) < .08 + filterWidth) {
            int j = min(6, (int)floor(uv.x * 7));
            float height = .03 + (j*7+face*3)%5 * .014;
            float2 lower = float2(j / 7.0, .58 - height);
            float2 upper = float2(j / 7.0 + 1.0 / 9.0, .58);
            float2 edge = min(uv - lower, upper - uv);
            colour = lerp(colour,silhouette,smoothstep(-filterWidth,filterWidth,min(edge.x,edge.y)));
        }
        return decodeSRGB(colour);
    }
    float2 dfg(float nv, float roughness) {
        float4 r = roughness * float4(-1,-.0275,-.572,.022) + float4(1,.0425,1.04,-.04);
        float a004 = min(r.x*r.x, exp2(-9.28*nv)) * r.x + r.y;
        return float2(-1.04,1.04) * a004 + r.zw;
    }
};
OutdoorGlass sky;
float3 n = normalize(Normal);
float3 v = normalize(Eye);
float nv = saturate(dot(n,v));
float3 r = reflect(-v,n);
float roughness = max($roughness,.0525), coatRoughness = max($coatRoughness,.0525);
float3 radiance = sky.sampleSky(normalize(lerp(r,n,roughness*roughness)),.013);
float3 coat = sky.sampleSky(normalize(lerp(r,n,coatRoughness*coatRoughness)),.008);
// Low-frequency hemisphere response. The front-facing glass is normally vertical.
float3 irradiance = lerp(float3(.29,.375,.385), sky.sampleSky(n,.09), abs(n.z));
float3 f0 = lerp(.04, BaseColour.rgb, $metalness);
float2 fab = sky.dfg(nv,roughness);
float3 single = f0*fab.x + fab.y;
float missing = 1 - fab.x - fab.y;
float3 meanF = f0 + (1-f0)/21;
float3 multi = single*meanF*missing/(1-missing*meanF);
float3 scattering = single+multi;
float3 diffuse = BaseColour.rgb * (1-$metalness) * (1-max(scattering.r,max(scattering.g,scattering.b)));
float2 coatAB = sky.dfg(nv,coatRoughness);
float3 colour = (radiance*single + irradiance*(multi+diffuse)) * (.96*(1-pow(1-nv,5)))
                + coat*(.04*coatAB.x+coatAB.y);
return colour * lerp($day,$night,saturate(Night)) * $gain;
