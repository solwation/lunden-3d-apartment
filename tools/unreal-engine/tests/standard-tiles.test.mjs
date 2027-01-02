// #2442, #3096: the web's tile options (standard flats and L1007) match their native instances; no browser.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {FINISH, STANDARD, TILE_SURFACE} from '../../../src/config.js';
const table=JSON.parse(fs.readFileSync(new URL('../material-map.json',import.meta.url)));
const read=f=>fs.readFileSync(new URL('../../../src/'+f,import.meta.url),'utf8');
const sources={S:read('standardinterior.js'),T:read('interior.js')};
for(const [S,sourceName,native]of [['S','splash','StandardTileSplash'],['S','wet','StandardTileWetFloor'],['S','wetWall','StandardTileWall'],
 ['T','splash','TileSplash'],['T','wallTile','TileWall'],['T','hallTile','TileHallFloor'],['T','wetTile','TileWetFloor']]){
 const source=sources[S];
 const match=source.match(new RegExp(`${sourceName}: tileMaterial\\((\\{[^\\n]+\\}), ([\\w.]+)\\),`));assert.ok(match,sourceName);
 const web=code=>Function('S','T','return '+code)(STANDARD,FINISH), options=web(match[1]), params=table.materials['/Game/Lunden/Materials/MI_Lunden'+native].params;
 const hex=n=>'#'+n.toString(16).padStart(6,'0');
 assert.deepEqual(params.Size,[options.tw,options.th]);assert.equal(params.Bond,options.bond?.5:0);
 assert.equal(params.Color,hex(options.color));assert.equal(params.JointColor,hex(options.grout));
 const texel=1/(options.ppm??400), near=(a,b,d)=>assert.ok(Math.abs(a-b)<d,`${native}: ${a} is not ${b}`);
 near(params.Joint,Math.max(texel,options.joint??.003),1e-5);assert.equal(params.FilterJoint,1);near(params.TexelBlur,texel,1e-5); // the canvas's joint and texel
 near(params.Variation,1.1*options.vary,.004); // the canvas scales sRGB by 1 ± vary/2, the shader linear light: 2.2 times as much
 assert.equal(params.Roughness,web(match[2]));assert.equal(params.JointRoughness,TILE_SURFACE.groutRoughness);
}
const exporter=fs.readFileSync(new URL('../export-scene.js',import.meta.url),'utf8');
const start=exporter.indexOf('function materialInfo(m) {'),end=exporter.indexOf('\n}\n',start)+2;
const materialInfo=Function('THREE','r4','hex',exporter.slice(start,end)+';return materialInfo')({DoubleSide:2},x=>Math.round(x*1e4)/1e4,()=>null);
const material={isMeshStandardMaterial:true,map:{},roughness:1,userData:{},roughnessMap:{name:'paving-height-roughness'}};
assert.equal(materialInfo(material).key,'std_ffffff_r100_m0_tex');assert.equal(materialInfo(material).info.surface,'paving');
material.roughnessMap.name='tile-height-roughness';assert.equal(materialInfo(material).info.surface,null);
material.userData.wetGround='asphalt';assert.equal(materialInfo(material).info.surface,'asphalt');
console.log('STANDARD_TILES_OK source dimensions/colours/grout/roughness and sheltered paving classification');
