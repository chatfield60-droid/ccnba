import type {Prediction} from './data';

// Use the same eligibility labels as the board, then rank by the EV at the
// displayed price. Long odds alone do not indicate an edge.
export function longshotEdges(rows:Prediction[], isOpen:(row:Prediction)=>boolean){
 const seen=new Set<string>();
 return rows.filter(r=>r.player_id && Number.isFinite(r.odds) && r.odds>=400 &&
  Number.isFinite(r.ev) && r.ev>0 && r.ev<0.15 &&
  (r.tier==='suggested'||r.tier==='lean') && isOpen(r))
  .sort((a,b)=>b.ev-a.ev)
  .filter(r=>{
   const key=`${r.game_id}-${r.player_id}`;
   if(seen.has(key))return false;
   seen.add(key);
   return true;
  });
}
