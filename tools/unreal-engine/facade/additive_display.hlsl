// The web adds the sRGB-encoded, toneMapped:false light over the opaque surface.
// AdditiveBlending multiplies by opacity after the transfer to sRGB.
// This material contributes linear HDR before the common tonemapper.
// Reconstruct the HDR delta that produces the same display-space addition.
if (alpha <= 0 || !any(light > 0)) return 0;
FacadeDisplay display;
float3 exposed = max(OpaqueScene, 0) * max(Exposure, 0.0001);
float3 targetDisplay = min(display.encode(display.tone(exposed)) + display.encode(light) * alpha, .998);
float3 target = lerp(targetDisplay / 12.92, pow((targetDisplay + .055) / 1.055, 2.4), float3(targetDisplay > .04045));
float peak = max(target.r, max(target.g, target.b));
if (peak >= .76) {
    float oldPeak = .24 * .24 / max(1 - peak, .001) - .24 + .76;
    float desaturation = 1 - rcp(.15 * (oldPeak - peak) + 1);
    target = (target - peak * desaturation) * (oldPeak / (peak * (1 - desaturation)));
}
float low = max(0, min(target.r, min(target.g, target.b)));
float offset = low < .04 ? sqrt(low / 6.25) - low : .04;
return float4(max(0,(target + offset - exposed) / max(Exposure, .0001)),1);
