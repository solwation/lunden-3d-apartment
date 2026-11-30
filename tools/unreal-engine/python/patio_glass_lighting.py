"""Source daylight for outdoor views through L1007's patio glazing."""

import math


WEATHER_PARAMETERS = ('Daylight', 'Overcast', 'Flash', 'SunDir', 'MoonDir', 'MoonPh')


def _number(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Invalid source patio-glass lighting coefficient')
    return f'{value:.14g}' if value % 1 else f'{value:.1f}'


def _rgb(values):
    r, g, b = map(_number, values)
    return f'float3({r}, {g}, {b})'


def code(site, painted_night, painted_intensity=1):
    """Use the exported linear source endpoints and the active weather collection.

    Daylight comes from the same function as the web. Its outdoor branch has
    neither the indoor window exposure boost nor the garage's light cut.
    """
    ambient = site['sourceAmbient']
    source_colours = ambient['colors']
    sky = site['sky']['light']
    direct_colours = site['windowDaylight']['runtimeColors']
    if ambient['version'] != 1 or ambient['space'] != 'linear-srgb' or direct_colours['space'] != 'linear-srgb':
        raise ValueError('Unsupported source patio-glass lighting contract')
    if not 0 <= painted_night <= 1 or ambient['hemiDirection'] != [0, 1, 0]:
        raise ValueError('Unsupported outdoor painted-environment contract')

    def mixed(name):
        low, high = (_number(ambient[key][name]) for key in ('overcast', 'clear'))
        return f'lerp({low}, {high}, clearSky)'

    return f"""
float dayShare = saturate(Daylight);
float overcast = saturate(Overcast);
float clearSky = dayShare * (1.0 - overcast);
float flashLight = {_number(ambient['flashLight'])} * Flash;
float nightAmbient = {_number(ambient['nightAmbient'])};
float ambientIntensity = ({mixed('ambient')} * dayShare + 0.5 * nightAmbient)
                         * (1.0 - 0.25 * overcast) + 0.4 * flashLight;
float hemiIntensity = ({mixed('hemi')} * dayShare + nightAmbient)
                      * (1.0 - 0.3 * overcast) + flashLight;
float3 skyDiffuse = lerp({_rgb(source_colours['skyNight'])}, {_rgb(source_colours['skyDay'])}, dayShare);
float3 hemiGround = {_rgb(source_colours['ground'])};
float3 ambientLight = {_rgb(source_colours['ambient'])} * ambientIntensity
                      + lerp(hemiGround, skyDiffuse, 0.5 * n.y + 0.5) * hemiIntensity;
float3 indirect = Base * ambientLight / 3.14159265359;
float3 fillDir = {_rgb(ambient['fillDirection'])};
float3 fill = {_rgb(source_colours['fill'])} * ({mixed('fill')} * dayShare);
float3 sunDir = normalize(SunDir.xzy);
float3 moonDir = normalize(MoonDir.xzy);
bool useMoon = sunDir.y < -0.02;
float3 planetaryDir = useMoon ? moonDir : sunDir;
float3 sunColour = lerp({_rgb(direct_colours['sunLow'])}, {_rgb(direct_colours['sunHigh'])},
                        smoothstep(0.05, 0.4, sunDir.y));
float intensity = lerp({_number(sky['sunOvercast'])}, {_number(sky['sunClear'])}, clearSky)
                  * smoothstep(-0.02, 0.12, sunDir.y);
if (useMoon)
{{
    sunColour = {_rgb(direct_colours['moon'])};
    intensity = {_number(sky['moonlight'])} * ({_number(sky['moonFloor'])}
                + (1.0 - {_number(sky['moonFloor'])}) * pow(saturate(MoonPh.b), {_number(sky['moonExp'])}))
                * smoothstep(0.0, 0.2, moonDir.y);
}}
sunColour *= intensity * (1.0 - {_number(sky['sunCut'])} * overcast);
float3 direct = source.directLight(n, view, fillDir, fill, Base, roughness)
                + source.directLight(n, view, planetaryDir, sunColour, Base, roughness);
float environmentIntensity = {_number(painted_intensity)} * lerp({_number(painted_night)}, 1.0, dayShare);
float3 painted = environmentIntensity * (radiance * singleScatter
    + irradiance * (multiScatter + Base * (1.0 - singleScatter - multiScatter)));
float sourceExposure = lerp({_number(sky['exposureOvercast'])}, {_number(sky['exposureClear'])}, clearSky);
SourceDisplay display;
float3 glass = display.encode((painted + indirect + direct) * sourceExposure);
"""
