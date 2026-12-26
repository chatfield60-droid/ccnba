import type {LiveQuotes,Prediction} from './data';

const number=(v:unknown)=>v==null||v===''?'':Number.isFinite(Number(v))?String(Number(v)):'';
export function quoteKey(r:Prediction,side=r.pick){return [number(r.game_id),number(r.player_id),r.stat,number(r.line),side].join('|')}
export function usable(feed:LiveQuotes|null,date:string,snapshot:unknown,now=Date.now()){
 if(!feed||feed.date!==date||!snapshot||feed.snapshot_id!==snapshot)return false;
 const age=now-Date.parse(feed.checked_at);
 return Number.isFinite(age)&&age>=0&&age<=30*60*1000;
}
export function currentPrices(rows:Prediction[],feed:LiveQuotes|null,date:string,snapshot:unknown,now=Date.now()):Prediction[]{
 if(!usable(feed,date,snapshot,now))return rows;
 return rows.flatMap(row=>{
  const quote=feed!.quotes[quoteKey(row)];
  if(!quote||!Number.isFinite(quote.ev)||quote.ev>=.15)return [];
  const sides:Prediction['market_sides']={};
  for(const [side,old] of Object.entries(row.market_sides||{})){
   const next=feed!.quotes[quoteKey(row,side)];
   if(old&&next&&Number.isFinite(next.ev)&&next.ev<.15)sides[side]={...old,...next};
  }
  return [{...row,...quote,market_sides:row.market_sides?sides:undefined}];
 });
}
export function priceNotice(feed:LiveQuotes|null,date:string,snapshot:unknown){
 if(!usable(feed,date,snapshot))return 'Current odds are unavailable or stale. Prices shown are from the last posted model board; verify with the sportsbook.';
 const when=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',hour:'numeric',minute:'2-digit',timeZoneName:'short'}).format(new Date(feed!.checked_at));
 return `Odds last checked ${when}. EV uses the posted model probability. Suggested labels identify the original card; results use its original prices. Unavailable or over-limit quotes are hidden.`;
}
