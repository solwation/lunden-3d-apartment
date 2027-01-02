// #3397. The atlas contains local contrast only. The palette and effects come
// from the same look and live uniforms as the existing neck and body.
import * as T from 'three';
import { AVATAR, AVATAR_FACE, AVATAR_SKIN, AVATAR_SURFACE, ageAt, avatarBuildStep, faceOf } from './config.js';
import { modelURL } from './modelurl.js';
import { lowMemory } from './lowmemory.js';
import { skinVarColor, skinVarDecl } from './avatarskinvar.js';
import { ageColor, ageRoughness } from './avatarage.js';
import { avatarSculptGLSL } from './avatarsculpt.js';
import { avatarSkinGLSL } from './avatarskin.js';
import { makeupDecl, blushGLSL } from './avatarmakeup.js';
import { toneDecl, toneRoughness } from './avatartone.js';
import { beardFDecl, stubbleGLSL } from './avatarbeard.js';
import { SELF_VDECL, SELF_VCODE, SELF_FDECL, selfLightsChunk } from './avatarselfshadow.js';
import { wetVertex, wetColor, wetRoughness, WET_DECL } from './avatarweather.js';
import { LAMP_FDECL, lampGlsl } from './avatarlight.js';

let atlas;
export function loadSkin() {
  const name = lowMemory ? '../textures/avatar-skin-phone.webp' : '../textures/avatar-skin-desktop.webp';
  return atlas ??= new T.TextureLoader().loadAsync(modelURL(name,import.meta.url).href)
    .catch(error=>{ atlas=undefined; throw error; });
}

// Use only persisted shape steps, never pigmentation, client-local names or
// accessories. Mirror asymmetry and vary contrast even in older age groups.
export function skinDetail(look) {
  const row = Number(look.gender ?? look.figure)===1 ? 0 : 4;
  const seed = ['eyeShape','headWidth','headLength','noseSize','noseWidth','ears','jaw']
    .reduce((n,k)=>n*3+(look[k] ?? 4),avatarBuildStep(look)+faceOf(look)*11);
  const age = ageAt(look);
  const tile = row + (age>=8 ? 3 : age>=5 ? 2 : ((seed ^ (seed>>2)) & 1));
  return {tile, flip:(seed>>1)&1, strength:.85+.30*(seed%11)/10};
}

const head = new T.Vector3(), part = {head:1,eye:3,nose:4,ear:5,cowlHide:11,finger:100};
const region = {hair:3,lips:6,beard:8,brow:9};
const pores = avatarSkinGLSL({head,hand:head,part});
const age = avatarSculptGLSL({head,part});
const [lo,hi,strength] = AVATAR_SKIN.under;
const finish = AVATAR_SURFACE.finish;

export function lightShader(shader) {
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>','#include <common>\n'+SELF_VDECL)
    .replace('#include <project_vertex>','#include <project_vertex>\n'+SELF_VCODE);
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>',`#include <common>
      ${SELF_FDECL}
      ${LAMP_FDECL}
      uniform float uLight;`)
    .replace('#include <lights_fragment_begin>',selfLightsChunk())
    .replace('#include <opaque_fragment>',`outgoingLight *= uLight;
      ${lampGlsl()}
      #include <opaque_fragment>`);
}

export function headMaterial(avatar,texture,eyes=false) {
  const {tile,flip,strength:detailStrength} = skinDetail(avatar.look);
  const m = new T.MeshStandardMaterial({vertexColors:true,roughness:eyes ? .34 : finish.skin});
  m.customProgramCacheKey = ()=>eyes ? 'portrait-eye-3397' : 'portrait-skin-3397';
  m.onBeforeCompile = shader=>{
    Object.assign(shader.uniforms,avatar.material.userData.u);
    lightShader(shader);
    if (eyes) return;
    shader.uniforms.uDetail = {value:texture};
    shader.uniforms.uTile = {value:new T.Vector4(tile%4,1-Math.floor(tile/4),flip,detailStrength)};
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>',`#include <common>
        attribute vec4 complexion;
        varying vec4 vComplexion;
        varying vec3 vSuitAt;
        varying float vWetUp;`)
      .replace('#include <begin_vertex>',`#include <begin_vertex>
        ${wetVertex()}
        vSuitAt = position + vec3(0.,${AVATAR_FACE.eye.at[1]},0.);
        vComplexion = complexion;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>',`#include <common>
        varying vec4 vComplexion;
        varying vec3 vSuitAt;
        uniform sampler2D uDetail;
        uniform vec4 uTile;
        uniform float uSuit;
        const float vSuitRole = 2.;
        const vec2 vFly = vec2(0.);
        const float beardCov = 0., browCov = 1.;
        ${WET_DECL}
        ${pores.decl}
        ${toneDecl()}
        ${skinVarDecl()}
        ${makeupDecl()}
        ${beardFDecl()}
        ${age.decl}`)
      .replace('#include <color_fragment>',`#include <color_fragment>
        float vBare = step(-.5,vComplexion.z); // (0 on hairs and teeth: region 4 leaves their colour alone, Foundry has greyed the hairs)
        vec2 vSurface = vec2(vBare < .5 ? 4. : (vComplexion.z > .38 ? 6. : 0.), 1.);
        vec2 uvFace = vComplexion.xy;
        uvFace.x = mix(uvFace.x,1.-uvFace.x,uTile.z);
        float contrast = texture2D(uDetail,(uTile.xy+uvFace)/vec2(4.,2.)).r-128./255.;
        if(vBare > .5) {
          vec3 q = vSuitAt;
          // Fade the photo detail out in the neck and behind the ears. Suppress
          // source folds where the age slider already draws a line.
          float folds = min(1.,abs(scAge(vec2(abs(q.x),q.y),clamp(uExpr.x,0.,1.)))*1800.);
          diffuseColor.rgb *= 1.+contrast*1.95*uTile.w*vComplexion.w*(1.-folds);
          float under = ${strength}*(1.-smoothstep(${lo},${hi},q.y));
          diffuseColor.rgb *= mix(vec3(1.),vec3(${AVATAR_SKIN.underTint.join(',')}),under);
          vec2 cheek = (vec2(abs(q.x),q.y)-vec2(.047,.068))/.028;
          diffuseColor.rgb *= mix(vec3(1.),uSkBlush,.72*exp(-dot(cheek,cheek))*smoothstep(.025,.065,q.z));
          ${blushGLSL()}
        }
        ${pores.color}
        ${skinVarColor({head,part,lips:region.lips})}
        ${ageColor({head,part,region})}
        ${stubbleGLSL(head)}
        float wetSnow = 0.;
        ${wetColor(-.55)}`)
      .replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>
        roughnessFactor = mix(roughnessFactor,${finish.lips},max(0.,vComplexion.z));
        ${toneRoughness()}
        ${ageRoughness()}
        ${wetRoughness()}`)
      .replace('#include <normal_fragment_maps>','#include <normal_fragment_maps>\n'+pores.normal)
      .replace('#include <lights_fragment_end>','#include <lights_fragment_end>\n'+pores.light)
      .replace('#include <opaque_fragment>',`float edge = pow(1.-clamp(abs(dot(normalize(normal),normalize(vViewPosition))),0.,1.),${AVATAR.rimPower.toFixed(2)});
        outgoingLight *= mix(vec3(1.),uSkRim.rgb,vBare*edge*uSkRim.a);
        #include <opaque_fragment>`);
  };
  return m;
}
