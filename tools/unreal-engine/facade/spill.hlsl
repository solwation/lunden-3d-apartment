// The ground follows the room level, even when the TV changes the colour in the glass.
float3 light = float3(ColourR,ColourG,ColourB) * falloff * k * night;
float alpha = Peak;
return float4(light*alpha,1);
