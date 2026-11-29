// Match BatchLod: measure to the bound of each complete near pergola, then use complementary Bayer coverage.
float3 nearest = clamp(CameraWS, float3(MinX,MinY,MinZ), float3(MaxX,MaxY,MaxZ));
float fade = saturate((distance(CameraWS, nearest) - Start) / (End - Start));
uint2 pixel = uint2(ScreenPixel.xy) & 3;
const uint bayer[16] = {0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5};
float threshold = (bayer[pixel.y * 4 + pixel.x] + 0.5) / 16.0;
float keepPixel = (Far > 0.5 ? threshold < fade : threshold >= fade) ? 1 : 0;
