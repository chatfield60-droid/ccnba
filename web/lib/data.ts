import {get} from '@vercel/blob';
type MarketQuote={odds:number;fair:number;p_display:number;ev:number;book?:string};
export type Prediction={player?:string;player_id?:number;team?:string;opponent?:string;game?:string;stat:string;line?:number;pick:string;odds:number;book?:string;model_mean?:number;fair?:number;p_display?:number;ev:number;tier:string;reason?:string;backup?:string;direction?:string;p_hit?:number;game_id?:number;line_type?:string;market_sides?:Partial<Record<string,MarketQuote>>};
export type LiveQuotes={date:string;snapshot_id:string;checked_at:string;quotes:Record<string,{odds:number;book:string;ev:number}>};
export type Player=Record<string,unknown>&{player_id:number;player?:string;team?:string;min?:number;p_active?:number};
export type Game=Record<string,unknown>&{game_id?:number;game?:string;home_team?:string;away_team?:string;home?:string;away?:string;home_pts?:number;away_pts?:number;total?:number;home_margin?:number;home_win_prob?:number};
export type ScoreGame={game_id:number;date:string;starts_at?:string;status:'scheduled'|'live'|'final'|'postponed';status_text?:string;home:string;away:string;home_score:number|null;away_score:number|null};
export type ScoreFeed={updated_at:string;games:ScoreGame[]};
export type Graded={date:string;snapshot_id?:string;player?:string;game?:string;game_id?:number;stat:string;line:number;pick:string;odds:number;book?:string;ev:number;tier:string;actual:number|null;result:string;units:number;close_book?:string;close_line?:number;close_odds?:number;close_points?:number;close_snapshot_at?:string;close_minutes_before_tip?:number;close_price_clv?:number;close_source?:string;close_book_updated_at?:string};
export type ResultsTotals={wins:number;losses:number;pushes:number;voids:number;pending:number;units:number;roi:number|null};
export type ResultsRecap={date:string|null;suggested:ResultsTotals;leans:ResultsTotals;yearToDate?:{year:number;suggested:ResultsTotals;leans:ResultsTotals};picks:Pick<Graded,'player'|'game'|'game_id'|'stat'|'line'|'pick'|'odds'|'actual'|'result'>[]};
async function read<T>(path:string,fallback:T):Promise<T>{
 if(process.env.NODE_ENV==='development'&&process.env.NBA_UI_FIXTURES_DIR){
  try{const {readFile}=await import('node:fs/promises');const {join}=await import('node:path');return JSON.parse(await readFile(join(process.env.NBA_UI_FIXTURES_DIR,path),'utf8')) as T}catch{return fallback}
 }
 try{const token=process.env.BLOB_READ_WRITE_TOKEN;if(!token)return fallback;const blob=await get(path,{access:'public',token,useCache:false});if(!blob)return fallback;return await new Response(blob.stream).json() as T}catch{return fallback}}
export async function slateByDate(requestedDate?:string){
 const latest=requestedDate?null:await read<{date:string}>('slates/latest.json',{date:''});
 const d=requestedDate??latest?.date??'';
 if(!d)return{date:d,predictions:[] as Prediction[],players:[] as Player[],games:[] as Game[],meta:{},liveQuotes:null as LiveQuotes|null};
 const [predictions,players,games,meta,liveQuotes]=await Promise.all([
  read<Prediction[]>(`slates/${d}/predictions.json`,[]),
  read<Player[]>(`slates/${d}/players.json`,[]),
  read<Game[]>(`slates/${d}/games.json`,[]),
  read<Record<string,unknown>>(`slates/${d}/meta.json`,{}),
  read<LiveQuotes|null>(`slates/${d}/live-quotes.json`,null),
 ]);
 const gameIds=new Set(games.map(g=>String(g.game_id)));
 const playerGames=new Set(players.map(p=>`${p.game_id}|${p.player_id}`));
 return{date:d,predictions:predictions.filter(p=>gameIds.has(String(p.game_id))&&(!p.player_id||playerGames.has(`${p.game_id}|${p.player_id}`))),players,games,meta,liveQuotes};
}
export async function slate(){return slateByDate()}
export async function latestResults(){return read<ResultsRecap|null>('results/latest-summary.json',null)}
export async function history(){return read<Graded[]>('results/history.json',[])}
export async function scoreFeed(){return read<ScoreFeed>('games/live.json',{updated_at:'',games:[]})}
export async function gameProjections(date:string){return read<Game[]>(`slates/${date}/games.json`,[])}
export const safe=(rows:Prediction[])=>rows.filter(r=>Number.isFinite(Number(r.ev))&&Number(r.ev)<.15&&r.tier!=='over_cap');
export const pct=(x?:number)=>Number.isFinite(Number(x))?`${(Number(x)*100).toFixed(1)}%`:'-';
export const odds=(x?:number)=>Number.isFinite(Number(x))?`${Number(x)>0?'+':''}${x}`:'-';
