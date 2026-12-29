import {openSuggestedProps} from '../../lib/picks';
import type {Metadata} from 'next';
import MatchupBanner from '../../components/MatchupBanner';
import FixturePicker from '../../components/FixturePicker';
import PlayerGroups from '../../components/PlayerGroups';
import LadderGroups from '../../components/LadderGroups';
import {safe,slate,scoreFeed} from '../../lib/data';
import type {Prediction} from '../../lib/data';
import {chosenFixture,easternDate,fixtureList,oddsOpen,pct,price} from '../../lib/matchup';
import {selectionLabel} from '../../lib/labels';
import {findPositiveEvLadders} from '../../lib/ladders';
import {currentPrices,priceNotice} from '../../lib/live-prices';
export const revalidate=30;
export const metadata:Metadata={title:'Player props | CC Analytics NBA'};
const param=(v:string|string[]|undefined)=>Array.isArray(v)?v[0]||'':v||'';
const VIEWS=[['board','Players'],['edges','Best edges'],['ladders','Ladders']];
function PickCard({row:r}:{row:Prediction}){return <article className="edge-card"><div className="edge-meta"><span className={`pill ${r.tier}`}>{r.tier==='suggested'?'Suggested':'Lean'}</span>{r.line_type==='alternate'?<span className="altbadge">ALT</span>:null}</div><h3>{r.player}</h3><p className="pick-matchup">{r.game}</p><strong className="pick-selection">{selectionLabel(r.pick,r.line,r.stat)}</strong><div className="edge-numbers"><span><small>Book odds</small><strong>{price(r.odds)}</strong></span><span><small>Chance</small><strong>{pct(r.p_display)}</strong></span><span><small>Edge / EV</small><strong>{pct(r.ev)}</strong></span></div><div className="edge-footer"><span>{r.book||'Book unavailable'}</span><a href={`/props?fixture=${r.game_id}&view=board&player=${r.player_id}#player-${r.player_id}`}>All player lines</a></div>{r.backup?<details><summary>Why this play?</summary><p>{r.backup}</p></details>:null}</article>}
export default async function Props({searchParams}:{searchParams:Promise<Record<string,string|string[]|undefined>>}){
 const [params,board,feed]=await Promise.all([searchParams,slate(),scoreFeed()]);
 const predictions=safe(currentPrices(board.predictions,board.liveQuotes,board.date,board.meta.snapshot_id)),fixtures=fixtureList(board.games,feed);
 const selected=chosenFixture(fixtures,param(params.fixture),new Set(predictions.filter(r=>r.player_id).map(r=>Number(r.game_id))));
 const game=selected?.game,score=selected?.score,fixture=String(game?.game_id||'');
 const view=VIEWS.some(x=>x[0]===param(params.view))?param(params.view):'board';
 const current=board.date===easternDate(),open=current&&oddsOpen(score);
 const rows=open?predictions.filter(r=>r.player_id&&Number(r.game_id)===Number(game?.game_id)):[];
 const statusById=new Map(feed.games.map(g=>[Number(g.game_id),g]));
 const suggested=current?openSuggestedProps(predictions,statusById):[];
 const edges=rows.filter(r=>['suggested','lean'].includes(r.tier)&&r.ev>0).sort((a,b)=>(a.tier==='suggested'?0:1)-(b.tier==='suggested'?0:1)||b.ev-a.ev).slice(0,24);
 const longOdds=suggested.filter(r=>r.odds>=100).sort((a,b)=>b.odds-a.odds).slice(0,6);
 const seen=new Set<string>();
 const longshots=(current?predictions:[]).filter(r=>r.player_id&&r.odds>=400&&oddsOpen(statusById.get(Number(r.game_id)))).sort((a,b)=>b.odds-a.odds).filter(r=>{const key=`${r.game_id}-${r.player_id}`;if(seen.has(key))return false;seen.add(key);return true}).slice(0,8);
 const ladders=findPositiveEvLadders(rows);
 return <>
 <section className="page-heading"><div><span className="eyebrow">NBA / {easternDate()}</span><h1>Player props</h1><p>Available prices, fair odds, and model edges.</p><p>{current?priceNotice(board.liveQuotes,board.date,board.meta.snapshot_id):'Today’s schedule is available. Model projections and prices are awaiting publication.'}</p></div><div className="page-stats"><span><b>{suggested.length}</b> Suggested</span><span><b>{fixtures.length}</b> Matchups</span></div></section>
 <section className="suggested-section" aria-labelledby="suggested-heading"><div className="sectionhead"><h2 id="suggested-heading">Suggested plays <span className="count-badge">{suggested.length}</span></h2></div>{suggested.length?<div className="edge-list mobile-carousel">{suggested.map((r,i)=><PickCard key={`${r.game_id}-${r.player_id}-${r.stat}-${r.line}-${i}`} row={r}/>)}</div>:<div className="empty">No open Suggested player props.</div>}</section>
 <section className="matchup-browser"><div className="sectionhead"><h2>Choose a matchup</h2><span className="muted small">{fixtures.length} games</span></div><FixturePicker fixtures={fixtures} selected={fixture} base="/props" view={view}/></section>
 {game?<MatchupBanner game={game} score={score}/>:null}
 {!open?<p className="closed-prices">This matchup’s prices are closed. Choose an upcoming game for available props.</p>:null}
 <nav className="tool-tabs" aria-label="Player pricing tools">{VIEWS.map(([id,label])=><a key={id} className={view===id?'active':''} aria-current={view===id?'page':undefined} href={`/props?fixture=${fixture}&view=${id}`}>{label}</a>)}</nav>
 <section className="site-panel tool-content"><div className="panel-heading"><div><span className="eyebrow">{view==='board'?'PLAYER BOARD':view==='ladders'?'AVAILABLE LADDERS':'MODEL EDGES'}</span><h2>{view==='board'?'Every player. Best play first.':view==='ladders'?'Three positive EV rungs':'Best matchup edges'}</h2></div></div>
 {view==='board'?<PlayerGroups rows={rows} params={params} fixture={fixture}/>:view==='ladders'?<LadderGroups ladders={ladders} fixture={fixture} selected={param(params.player)}/>:edges.length?<div className="edge-list props-edges">{edges.map((r,i)=><PickCard key={`${r.player_id}-${r.stat}-${r.line}-${i}`} row={r}/>)}</div>:<div className="empty">No positive EV player lines for this matchup.</div>}
 </section>
 <details className="market-drawer"><summary><span><strong>Plus-money Suggested plays</strong><small>Qualifying picks at +100 or longer</small></span><b>{longOdds.length}</b></summary>{longOdds.length?<div className="edge-list props-edges">{longOdds.map((r,i)=><PickCard key={`${r.player_id}-${r.stat}-${i}`} row={r}/>)}</div>:<div className="empty">No open plus-money Suggested plays.</div>}</details>
 <details className="market-drawer"><summary><span><strong>Longshot markets</strong><small>Available prices at +400 or longer. Unranked.</small></span><b>{longshots.length}</b></summary>{longshots.length?<div className="edge-list props-edges">{longshots.map((r,i)=><article className="edge-card" key={`${r.player_id}-${i}`}><span className="eyebrow">Available market</span><h3>{r.player}</h3><p>{r.game}</p><strong className="pick-selection">{selectionLabel(r.pick,r.line,r.stat)}</strong><div className="edge-footer"><b>{price(r.odds)}</b><span>{r.book}</span><a href={`/props?fixture=${r.game_id}`}>Open matchup</a></div></article>)}</div>:<div className="empty">No open +400 or longer markets.</div>}</details>
 </>;
}
