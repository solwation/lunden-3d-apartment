// #1844: contact on the one explicitly validated brick climb. The climbing model keeps its paws and its belly on the plane z = 0 of its own
// frame (#3552), so the cat only has to be moved until that plane lies on the brick.
import {OUTDOOR_CATS} from './config.js';
export function alignClimbContact(c){
 const s=c.at,C=OUTDOOR_CATS.exploration;if(c.st!=='route'||!s?.climbing||!Number.isFinite(s.wallZ)||s.contactBlend<=0)return;
 const offset=Math.max(-C.climbMaxOffset,Math.min(C.climbMaxOffset,s.wallZ-C.climbPawInset-c.group.position.z));
 c.group.position.z+=offset*s.contactBlend*(c.climbing??1);
}
