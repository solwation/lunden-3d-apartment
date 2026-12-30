float3 light = float3(ColourR,ColourG,ColourB) * falloff;
float alpha = Peak * WallLevel;
return float4(light*alpha,1);
