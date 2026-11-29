// Courtyard bands and bulbs (src/courtyard.js): lit strictly above the dusk threshold with power.
return float4(Night > On && PowerAvailable > .5 ? float3(LitR,LitG,LitB) : float3(OffR,OffG,OffB),$switchOpacity);
