// #1815: small local flock; pure state, terrain and food supplied by the caller.
import { DUCKS, DUCK_LIFE } from './config.js';
import { duckLureNear } from './ducklife.js';
export { DUCKS };
export class DuckBrain {
  constructor({ home, habitat, seed = 1 }) {
    Object.assign(this, { home, habitat, seed, x: home.x, z: home.z, yaw: 0, phase: 0, cooldown: 0, eating: 0, quack: DUCKS.quackFirst[0] + (seed*16807%2147483647)/2147483647 * DUCKS.quackFirst[1], mode: 'swim', goal: null });
    this.y = habitat.surface(this.x, this.z).y;
  }
  random() { this.seed = this.seed * 16807 % 2147483647; return this.seed / 2147483647; }
  feed() { if (this.cooldown > 0) return false; this.eating = DUCKS.eat; this.cooldown = DUCKS.cooldown; return true; }
  bankStep(dx, dz, step, stride) {
    // Limit 3D travel on the actual bank, including the final position after shrinking the step.
    for (let i = 0; i < 5; i++) {
      const y = this.habitat.surface(this.x + dx * step, this.z + dz * step).y;
      const travel = Math.hypot(step, y - this.y);
      if (travel <= stride + 1e-6) break;
      step *= stride / travel * .98;
    }
    const x = this.x + dx * step, z = this.z + dz * step;
    const y = this.habitat.surface(x, z).y;
    return Math.hypot(step, y - this.y) <= stride + 1e-6 && this.habitat.contains(x, z) ? step : 0;
  }
  update(dt, food = null, social = null) {
    dt = Math.min(Math.max(dt, 0), DUCKS.maxStep); this.cooldown = Math.max(0, this.cooldown - dt);
    this.eating = Math.max(0, this.eating - dt); this.quack -= dt * (social?.quiet ?? 1);
    const sound = this.quack <= 0;
    if (sound) this.quack = DUCKS.quackInterval[0] + this.random() * DUCKS.quackInterval[1];
    let goal = this.goal;
    // Only lure within the local river/shore reach, never up the valley wall.
    this.lured=false;
    if (food && (food.y === undefined || Math.abs(food.y-this.y)<DUCKS.maxFeedHeight) && this.habitat.contains(food.x, food.z) && Math.hypot(food.x-this.x, food.z-this.z) < DUCKS.lureReach) { goal = food; this.lured = true; }
    else if (social?.goal && this.habitat.contains(social.goal.x,social.goal.z)) goal = social.goal;
    else if (!goal || Math.hypot(goal.x-this.x, goal.z-this.z) < DUCKS.goalReach) {
      this.mode = this.mode === 'swim' ? 'walk' : 'swim';
      this.goal = goal = this.habitat.goal(this.mode, this.random(), this.random(), this.pair ?? 0);
    }
    const wandering = goal === this.goal && !this.lured && social?.goal == null;
    if (this.habitat.next) goal = this.habitat.next(this,goal);
    const dx=goal.x-this.x, dz=goal.z-this.z, d=Math.hypot(dx,dz), surface=this.habitat.surface(this.x,this.z);
    this.swimming=surface.water; this.sleeping=!!(social?.rest && !this.lured && !this.eating && !surface.water && d<=DUCK_LIFE.arrive);
    this.moving=!this.sleeping && d>DUCKS.stopReach && !this.eating && !(this.hold && !this.lured);
    // #2126: `hold` (set by duckmotion's resting behaviours) pauses wandering, never a food approach.
    if(this.moving){
      const stride = dt * (surface.water ? DUCKS.swimSpeed : DUCKS.speed) * (social?.speed ?? 1);
      const distance = Math.min(d, stride);
      let ux = dx / d, uz = dz / d;
      let step = stride > 0 ? this.bankStep(ux, uz, distance, stride) : 0;
      if (step === 0 && stride > 0) {
        const heading = Math.atan2(dx, dz);
        for (const turn of DUCKS.bankTurns) {
          ux = Math.sin(heading + turn);
          uz = Math.cos(heading + turn);
          step = this.bankStep(ux, uz, distance, stride);
          if (step > 0) break;
        }
        if (step === 0 && wandering) this.goal = null;
      }
      this.moving = step > 0;
      this.x += ux * step;
      this.z += uz * step;
      this.yaw = step > 0 ? Math.atan2(ux, uz) : Math.atan2(dx, dz);
      this.phase += step * (surface.water ? DUCKS.phaseSwim : DUCKS.phaseWalk);
    }
    this.y=this.habitat.surface(this.x,this.z).y;
    return sound && !this.sleeping;
  }
}

/** Stable seeded mixed pairs; female leads, male follows. Groups are temporary, never a new habitat. */
export class DuckFlock {
  constructor(habitat, seed = DUCKS.social.seed) {
    this.habitat=habitat; this.time=0; this.grouping=false;
    const pairs=Math.round(DUCKS.count*DUCKS.social.femaleFraction);
    if(pairs*2!==DUCKS.count)throw new Error('Duck pairs require equal sexes');
    const maleIds=Array.from({length:pairs},(_,i)=>i*2+1);let choice=seed;
    for(let i=maleIds.length-1;i>0;i--){choice=choice*16807%2147483647;const j=Math.floor(choice/2147483647*(i+1));[maleIds[i],maleIds[j]]=[maleIds[j],maleIds[i]];}
    const homes=Array.from({length:pairs},(_,i)=>habitat.home(i));
    this.brains=Array.from({length:DUCKS.count},(_,i)=>{
      const pair=Math.floor(i/2), female=i%2===0, home={...homes[pair]};
      if(!female){home.z-=DUCKS.social.follow;if(!habitat.contains(home.x,home.z))Object.assign(home,homes[pair]);}
      const b=new DuckBrain({home,habitat,seed:seed+(female?pair*2:maleIds[pair])*97});b.id=female?pair*2:maleIds[pair];b.mate=female?maleIds[pair]:pair*2;b.female=female;b.pair=pair;return b;
    });
  }
  behind(b, lag, side=0) {
    const p={x:b.x-Math.sin(b.yaw)*lag+Math.cos(b.yaw)*side,z:b.z-Math.cos(b.yaw)*lag-Math.sin(b.yaw)*side};
    return this.habitat.contains(p.x,p.z)?p:{x:b.x,z:b.z};
  }
  update(dt,food=null,active=()=>true,night=0) {
    const C=DUCKS.social, sounds=[],near=active;
    // Freeze both partners at the distance boundary, never run a far bird's AI to catch up.
    active=b=>near(b)&&near(this.brains[b.pair*2+(b.female?1:0)]);
    if(!this.brains.some(active))return sounds;
    this.time+=Math.min(Math.max(dt,0),DUCKS.maxStep);
    this.grouping=night<DUCK_LIFE.settle && this.time%C.groupPeriod<C.groupSeconds && this.brains.filter(b=>b.female).every(active);
    const lead=this.brains[0];
    for(let i=0;i<this.brains.length;i+=2){
      const female=this.brains[i],male=this.brains[i+1];
      if(!active(female))continue;
      // Both partners keep their original ids and territory; no nocturnal grouping or teleporting to shore.
      const rest=night>=DUCK_LIFE.settle && !duckLureNear(female,food,this.habitat) && !duckLureNear(male,food,this.habitat) && !female.eating && !male.eating && !female.restAlert && !male.restAlert;
      const quiet=1-night*(1-DUCK_LIFE.quiet);
      female.roosting=male.roosting=rest;
      // Terrain is fixed: find the dry resting places once, rather than rescan the bank each frame.
      if(rest&&!this.sleepGoals)this.sleepGoals=this.brains.map(b=>this.habitat.sleep?.(b.pair,b.female)??b.home);
      const resting=b=>({goal:this.sleepGoals[b.pair*2+(b.female?0:1)],rest:true,quiet});
      if(active(female)){
        const regroup=this.grouping&&i>0;
        const goal=regroup?this.behind(lead,C.follow,C.groupSide):null;
        const wait=active(male)&&Math.hypot(female.x-male.x,female.z-male.z)>C.pairWait;
        const social=rest?resting(female):goal?{goal,speed:wait?0:C.catchup,quiet}:wait?{goal:female,speed:0,quiet}:{quiet};
        if(female.update(dt,food,social))sounds.push(female);
      }
      if(active(male)&&male.update(dt,food,rest?resting(male):{goal:this.behind(female,C.follow),speed:C.catchup,quiet}))sounds.push(male);
    }
    return sounds;
  }
  get grouped(){return this.grouping&&this.brains.every(b=>Math.hypot(b.x-this.brains[0].x,b.z-this.brains[0].z)<DUCKS.social.groupReach);}
}

/** Consume one real held portion through Items, retaining normal view/save/remove notifications. */
export function heldBread(life, held) {
  const it=held?.item;
  return held?.life===life && held.held && it?.type==='breadSlice' && it.place.at==='hand' && life.items.get(it.id)===it && it.amount>0 && !it.parts.length && !life.runner.job ? it : null;
}
/** #3575: the bread bag to feed from when no slice is held: the one in the hand, else one in the inventory. */
export function bagWithBread(life, held) {
  if(life.runner.job)return null;
  const own=held?.life===life&&held.held&&held.item?.type==='breadBag'&&held.item.place.at==='hand'?[held.item]:[];
  return [...own,...(life.carried?.('breadBag')??[])].find(it=>life.items.get(it.id)===it&&!it.lock&&it.amount>=1-1e-6)??null;
}
/** A held slice gives a bite; a bag gives a whole slice, which the duck eats at once. */
export function feedBread(life, held) {
  const it=heldBread(life,held);
  if(!it){
    const bag=bagWithBread(life,held); if(!bag)return false;
    life.items.consume(bag,1);
    life.items.set(bag,{pkg:life.items.isEmpty(bag)?'empty':'open'});
    return true;
  }
  const d=life.items.def(it), got=life.items.consume(it,d.amount/d.bites);
  if(life.items.isEmpty(it))life.items.remove(it);
  return got>0;
}
