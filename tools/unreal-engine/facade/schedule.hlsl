// src/windowschedule.js and src/surroundings.js buildWindowLights.
float3 shifted = Hour + float3(-24,0,24);
float3 evening = min(smoothstep(0,1,(shifted-OnHour)/$fade+.5),smoothstep(0,1,(OffHour-shifted)/$fade+.5));
float3 morning = min(smoothstep(0,1,(shifted-Wake)/$fade+.5),smoothstep(0,1,(Leave-shifted)/$fade+.5));
float3 active = Home ? max(evening,Morning ? morning : 0) : 0;
float level = max(active.x,max(active.y,active.z));
float night = saturate(Night);
float k = Hall ? .85*night : level*(.25+.75*night);
if ((LocalPower > .5 && PowerAvailable <= .5) || k <= 0) return 0;
