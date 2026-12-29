// Check actual artifacts rather than assuming a scheduled workflow published them.
import {appendFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';

const aliases={NY:'NYK',NO:'NOP',GS:'GSW',SA:'SAS',UTAH:'UTA',WSH:'WAS'};
const code=x=>aliases[x]||x;
const key=r=>[String(r.game_id),r.player||'',r.stat,String(Number(r.line)),r.pick,String(Number(r.odds))].join('|');
export function assess({today,yesterday,todayEvents,yesterdayEvents,boardGames,boardMeta,previousPicks,summary}){
 const reasons=[];
 const relevant=events=>events.filter(e=>!['STATUS_POSTPONED','STATUS_CANCELED','STATUS_CANCELLED'].includes(e.status));
 const expected=relevant(todayEvents);
 const actual=new Set((boardGames||[]).map(g=>`${code(g.away)}@${code(g.home)}`));
 if(expected.length&&(!boardMeta?.snapshot_id||expected.some(g=>!actual.has(`${code(g.away)}@${code(g.home)}`))))reasons.push(`Today ${today}: missing slate or matchup projections`);
 const yesterdayGames=relevant(yesterdayEvents);
 const finalGames=yesterdayGames.filter(e=>e.completed);
 if(finalGames.length){
  if(!previousPicks)reasons.push(`Yesterday ${yesterday}: published card is missing`);
  else if(previousPicks.length){
   if(summary?.date!==yesterday)reasons.push(`Yesterday ${yesterday}: results not published`);
   else {
    const posted=previousPicks.filter(r=>r.tier==='suggested');
    const graded=new Set((summary.picks||[]).map(key));
    if(posted.some(p=>!graded.has(key(p))))reasons.push(`Yesterday ${yesterday}: original Suggested results incomplete`);
    if(yesterdayGames.every(e=>e.completed)&&((summary.suggested?.pending||0)+(summary.leans?.pending||0)>0))reasons.push(`Yesterday ${yesterday}: completed games still have pending grades`);
   }
  }
 }
 return {ready:reasons.length===0,reasons,todayGames:expected.length,yesterdayGames:yesterdayGames.length};
}

function dates(now){
 const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',hourCycle:'h23'}).formatToParts(now);
 const get=k=>parts.find(x=>x.type===k)?.value;
 const today=`${get('year')}-${get('month')}-${get('day')}`;
 const yesterday=new Date(Date.parse(`${today}T00:00:00Z`)-86400000).toISOString().slice(0,10);
 return {today,yesterday,hour:Number(get('hour'))};
}

async function events(day){
 const response=await fetch(`https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=${day.replaceAll('-','')}`,{signal:AbortSignal.timeout(20000)});
 if(!response.ok)throw new Error(`Schedule service returned ${response.status} for ${day}`);
 const body=await response.json();if(!Array.isArray(body.events))throw new Error(`Schedule response missing events for ${day}`);
 return body.events.map(e=>{
  const c=e.competitions?.[0], teams=c?.competitors||[], status=c?.status?.type;
  const home=teams.find(t=>t.homeAway==='home')?.team?.abbreviation,away=teams.find(t=>t.homeAway==='away')?.team?.abbreviation;
  if(!home||!away||!status?.name)throw new Error(`Incomplete schedule event ${e.id}`);
  return {home,away,status:status.name,completed:!!status.completed};
 });
}

async function main(){
 const {get}=await import('@vercel/blob');const token=process.env.BLOB_READ_WRITE_TOKEN;
 if(!token)throw new Error('BLOB_READ_WRITE_TOKEN is required');
 const {today,yesterday,hour}=dates(new Date());
 // Avoid starting an early, potentially incomplete card before the morning window.
 if(process.env.MORNING_GUARD_FORCE!=='true'&&(hour<7||hour>=11)){
  console.log(`Outside the 7–11 a.m. Eastern recovery window for ${today}`);
  if(process.env.GITHUB_OUTPUT)await appendFile(process.env.GITHUB_OUTPUT,'needs_run=false\n');return;
 }
 async function blob(path){
  const item=await get(path,{access:'public',token,useCache:false});
  if(!item||item.statusCode===404)return null;
  if(item.statusCode!==200)throw new Error(`Unable to read ${path}: ${item.statusCode}`);
  return await new Response(item.stream).json();
 }
 const [todayEvents,yesterdayEvents,boardGames,boardMeta,previousPicks,summary]=await Promise.all([
  events(today),events(yesterday),blob(`slates/${today}/games.json`),blob(`slates/${today}/meta.json`),
  blob(`slates/${yesterday}/predictions.json`),blob('results/latest-summary.json')
 ]);
 const result=assess({today,yesterday,todayEvents,yesterdayEvents,boardGames,boardMeta,previousPicks,summary});
 console.log(JSON.stringify(result));
 if(process.env.GITHUB_OUTPUT)await appendFile(process.env.GITHUB_OUTPUT,`needs_run=${!result.ready}\n`);
 if(process.argv.includes('--verify')&&!result.ready)throw new Error(`Morning artifacts still incomplete: ${result.reasons.join('; ')}`);
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)main().catch(e=>{console.error(e.message);process.exitCode=1});
