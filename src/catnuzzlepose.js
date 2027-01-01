import * as THREE from 'three';
// Where the nose of the standing cat is in its group (m), measured on the model when it has just been made (#3552).
export function catNoseShape(p,model){
 const {joints,nose,root}=model,pose=p.figure.pose;model.setPose({});root.position.set(0,0,0);root.updateMatrixWorld(true);
 const v=p.object.worldToLocal(nose(new THREE.Vector3()));if(pose&&joints)p.figure.apply(model);
 return {y:v.y,z:v.z,radius:.006};
}
/** Keep both real noses together during a small head rub: the head turns, then the whole cat shifts by the millimetres that are left. */
export function poseCatNuzzle(c,pair,config){
 const p=c.puppet,m=p.figure.current;p.wantStand=1;if(!m||pair.contact<config.settle)return;
 const i=pair.cats.indexOf(c),side=i?1:-1,shape=c.nuzzleShape,t=pair.contact-config.settle;
 p.head.rotation.set(0,side*config.rub*Math.sin(t*config.rubHz[0]),side*config.rub*Math.sin(t*config.rubHz[1]));
 const k=Math.min(1,t/.3),target=new THREE.Vector3(pair.point.x+side*pair.unit.x*shape.radius,pair.point.y,pair.point.z+side*pair.unit.z*shape.radius);
 m.root.updateWorldMatrix(true,true);
 m.root.position.addScaledVector(p.object.worldToLocal(target).sub(p.object.worldToLocal(m.nose(new THREE.Vector3()))),k);m.root.updateMatrixWorld(true);
}
