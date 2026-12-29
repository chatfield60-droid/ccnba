import FixturePicker from "../components/FixturePicker";
import MatchupBanner from '../components/MatchupBanner';
import {latestResults,safe,scoreFeed,slate} from '../lib/data';
import {chosenFixture,easternDate,fixtureList,gameMarkets,number,oddsOpen,pct,price,teamName,tip} from '../lib/matchup';
import {nearSuggestionFloor,openSuggestedProps} from '../lib/picks';
import {selectionLabel,spreadLabel} from '../lib/labels';
import {currentPrices,priceNotice} from '../lib/live-prices';
import type {Prediction,ResultsTotals} from '../lib/data';

export const revalidate=30;
const param=(v:string|string[]|undefined)=>Array.isArray(v)?v[0]:v;
function marketName(r:Pick<Prediction,'pick'|'stat'|'line'|'team'>, home:string, away:string){
 const isHome=r.pick==='HOME';
 const team=teamName(isHome?home:away);
 if(r.stat==='moneyline')return `${team} moneyline`;
 if(r.stat==='spread'){
  const margin=Number(r.line)*(isHome?1:-1);
  return `${team} ${margin>0?'+':''}${margin||0} spread`;
 }
 const side=r.pick==='OVER'?'Over':'Under';
 return r.stat==='game_total'?`${side} ${r.line} game total`:`${r.team?teamName(r.team)+' ':''}${side} ${r.line} team total`;
}

function comparisonRows(markets:Prediction[]){
 return ['moneyline','spread','game_total','team_total'].flatMap(stat=>{
  const ranked=markets.filter(r=>r.stat===stat).sort((a,b)=>Number(b.tier==='suggested')-Number(a.tier==='suggested')||b.ev-a.ev);
  const selected=ranked.slice(0,Math.max(stat==='moneyline'?1:2,ranked.filter(r=>r.tier==='suggested').length));
  return selected.flatMap(row=>{
   const sides=['moneyline','spread'].includes(stat)?['AWAY','HOME']:['OVER','UNDER'];
   return sides.map(pick=>{
    const modelProbability=row.p_hit==null||!row.direction?undefined:row.direction===pick?row.p_hit:1-row.p_hit;
    const quote=row.market_sides?.[pick];
    if(quote)return {...row,...quote,pick,modelProbability,tier:row.pick===pick?row.tier:'pass'};
    if(row.pick===pick)return {...row,modelProbability};
    return {...row,pick,modelProbability,tier:'pass',odds:undefined,fair:undefined,p_display:undefined,ev:undefined,book:undefined};
   });
  });
 });
}

const signed=(value:number)=>`${value>0?'+':''}${value.toFixed(2)}`;

function RecapTotals({title,totals}:{title:string;totals:ResultsTotals}){
 const {wins,losses,pushes,voids,pending,units,roi}=totals;
 return <div className="recap-group">
  <h3>{title}</h3>
  <dl className="day-summary">
   <div><dt>Record</dt><dd>{wins}–{losses}{pushes?`–${pushes}`:''}</dd></div>
   <div><dt>Net units</dt><dd className={units>0?'positive':units<0?'negative':undefined}>{signed(units)}u</dd></div>
   <div><dt>ROI</dt><dd className={roi&&roi>0?'positive':roi&&roi<0?'negative':undefined}>{roi==null?'—':`${signed(roi)}%`}</dd></div>
  </dl>
  {voids||pending?<p className="muted small">{[voids?`${voids} void${voids===1?'':'s'}`:'',pending?`${pending} pending`:''].filter(Boolean).join(' · ')}</p>:null}
 </div>;
}

export default async function Matchups({searchParams}:{searchParams:Promise<Record<string,string|string[]|undefined>>}){
 const [params,board,feed,recap]=await Promise.all([searchParams,slate(),scoreFeed(),latestResults()]);
 const recapDate=recap?.date?new Date(`${recap.date}T00:00:00Z`):null;
 const recapDay=recapDate?new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',timeZone:'UTC'}).format(recapDate):'';
 const rows=safe(currentPrices(board.predictions,board.liveQuotes,board.date,board.meta.snapshot_id)),fixtures=fixtureList(board.games,feed);
 const selected=chosenFixture(fixtures,param(params.fixture),new Set(rows.map(r=>Number(r.game_id))));
 const current=board.date===easternDate(),statusById=new Map(feed.games.map(g=>[Number(g.game_id),g]));
 const props=current?rows.filter(r=>r.player_id&&oddsOpen(statusById.get(Number(r.game_id)))&&r.stat!=='game_total'&&r.stat!=='team_total'&&r.stat!=='spread'&&r.stat!=='moneyline'):[];
 const near=nearSuggestionFloor(props);
 const suggestedProps=current?openSuggestedProps(rows,statusById):[];
 const spreads=current?rows.filter(r=>r.stat==='spread'&&r.tier==='suggested'&&oddsOpen(statusById.get(Number(r.game_id)))):[];
 const game=selected?.game,score=selected?.score,markets=game&&current&&oddsOpen(score)?gameMarkets(rows,game.game_id):[];
 const table=comparisonRows(markets);
 const players=board.players.filter(p=>Number(p.game_id)===Number(game?.game_id)&&Number(p.min)>0).sort((a,b)=>Number(b.pts)-Number(a.pts)).slice(0,6);
 const home=String(game?.home||score?.home||'Home'),away=String(game?.away||score?.away||'Away');
 return <>
  <section className="page-heading"><div><span className="eyebrow">NBA / {easternDate()}</span><h1>Matchups</h1><p>Projected scores and prices for every matchup.</p><p>{current?priceNotice(board.liveQuotes,board.date,board.meta.snapshot_id):'Today’s schedule is available. Model projections and prices are awaiting publication.'}</p></div><a className="primary-link" href="/props">Explore player props</a></section>
  <section className="site-panel edge-panel" aria-labelledby="dashboard-suggested-heading">
   <div className="panel-heading"><h2 id="dashboard-suggested-heading">Today's Suggested picks</h2><a className="quiet-link" href="/props">Player props</a></div>
   {suggestedProps.length+spreads.length>0?<div className="watchlist">
    {[...suggestedProps,...spreads].sort((a,b)=>b.ev-a.ev).map(r=>{
     const spread=r.stat==='spread';
     const playerHref=`/props?fixture=${r.game_id}&view=board&player=${r.player_id}#player-${r.player_id}`;
     return <a className="watch-row" href={spread?`/?fixture=${r.game_id}`:playerHref}
      key={`${r.game_id}-${r.player_id}-${r.stat}-${r.line}-${r.pick}`}>
      <span><strong>{spread?spreadLabel(r.pick,Number(r.line),r.game):r.player}</strong>
       <small>{spread?'Spread':selectionLabel(r.pick,r.line,r.stat)} · {r.game}</small></span>
      <span><strong>{price(r.odds)}</strong><small>{r.book} · {pct(r.ev)} EV</small></span>
     </a>;
    })}
   </div>:<p className="market-note">{current?'No open Suggested picks.':'Today’s slate is awaiting publication.'}</p>}
  </section>
  {recap?.date?<section className="site-panel dashboard-recap" aria-labelledby="dashboard-recap-heading">
   <div className="panel-heading"><div><h2 id="dashboard-recap-heading">Latest NBA results</h2><time className="muted small" dateTime={recap.date}>{new Intl.DateTimeFormat('en-US',{dateStyle:'long',timeZone:'UTC'}).format(new Date(`${recap.date}T00:00:00Z`))}</time></div><a className="quiet-link" href={`/results?date=${recap.date}&tier=suggested#graded-picks`}>Full results</a></div>
   <div className="recap-totals"><RecapTotals title="Suggested" totals={recap.suggested}/><RecapTotals title="Leans" totals={recap.leans}/></div>
   {recap.yearToDate?<section aria-labelledby="dashboard-ytd-heading">
    <div className="panel-heading"><h3 id="dashboard-ytd-heading">{recap.yearToDate.year} year-to-date results</h3><a className="quiet-link" href="/results">Results history</a></div>
    <div className="recap-totals"><RecapTotals title="Suggested" totals={recap.yearToDate.suggested}/><RecapTotals title="Leans" totals={recap.yearToDate.leans}/></div>
   </section>:null}
   {recap.picks.length?<details className="recap-picks"><summary>Suggested pick results for {recapDay} ({recap.picks.length})</summary><ul className="day-picks">{recap.picks.map(r=><li key={`${r.game_id}-${r.player}-${r.stat}-${r.line}-${r.pick}`}>
    <div>{r.player?<strong>{r.player}</strong>:null}<span>{r.stat==='spread'?spreadLabel(r.pick,r.line,r.game):selectionLabel(r.pick,r.line,r.stat)} · {price(r.odds)}</span></div>
    <div><strong className={r.result==='win'?'positive':r.result==='loss'?'negative':undefined}>{r.result.charAt(0).toUpperCase()+r.result.slice(1)}</strong>{r.actual!=null&&r.stat!=='spread'?<small>Actual {r.actual}</small>:null}</div>
   </li>)}</ul></details>:null}
  </section>:null}
  <section className="matchup-browser"><div className="sectionhead"><h2>Choose a matchup</h2><span className="muted small">{fixtures.length} games</span></div><FixturePicker fixtures={fixtures} selected={String(game?.game_id||'')}/></section>
  {game?<>
   <MatchupBanner game={game} score={score}/>
   <div className="matchup-columns"><section className="site-panel market-panel"><div className="panel-heading"><div><span className="eyebrow">FAIR PRICES</span><h2>Model vs market</h2></div><a className="quiet-link" href={`/props?fixture=${game.game_id}`}>Player props</a></div>{table.length?<div className="market-table-wrap"><table className="market-table"><thead><tr><th>Outcome</th><th>Simulated chance</th><th>Market-based chance</th><th>Best market</th><th>Decision / EV</th></tr></thead><tbody>{table.map((r,i)=><tr key={`${r.stat}-${r.line}-${r.pick}-${i}`} className={(r.ev??0)>0?'market-positive':''}><td data-label="Outcome"><strong>{marketName(r,home,away)}</strong></td><td data-label="Simulated chance">{pct(r.modelProbability)}</td><td data-label="Market-based chance" className="fair-cell"><strong>{pct(r.p_display)}</strong><small>{price(r.fair)} fair</small></td><td data-label="Best market"><strong>{price(r.odds)}</strong><small>{r.book||(r.odds==null?'Quote unavailable':'No book listed')}</small></td><td data-label="Decision / EV"><strong>{pct(r.ev)}</strong><small>{r.tier==='suggested'?'SUGGESTED':(r.ev??0)>0?'PRICE EDGE':r.ev==null?'UNAVAILABLE':'NO EDGE'}</small></td></tr>)}</tbody></table></div>:<div className="empty">{current?'No open game prices are available for this fixture.':'This archived slate has no open prices.'}</div>}<p className="market-note">Team-market EV uses the no-vig market probability. Simulated chance comes from the score model and excludes pushes. Suggested spreads require at least 3% EV.</p></section>
   <aside className="site-panel outlook-panel"><div className="panel-heading"><div><span className="eyebrow">GAME OUTLOOK</span><h2>At a glance</h2></div></div><dl className="outlook-list"><div><dt>{teamName(home)} win chance</dt><dd>{pct(game.home_win_prob)}</dd></div><div><dt>Projected home margin</dt><dd>{number(game.home_margin)}</dd></div><div><dt>Projected pace</dt><dd>{number(Number(game.proj_pace))}</dd></div><div><dt>Simulated total standard deviation</dt><dd>{game.total_sd==null?"–":`${number(Number(game.total_sd))} pts`}</dd></div></dl>{game.total_sd!=null?<p className="market-note">This measures how widely combined scores vary across simulations. It describes game-to-game scoring variation around the projected total.</p>:null}{score?.status==='final'?<div className="final-callout">Final score: {teamName(away)} {score.away_score}, {teamName(home)} {score.home_score}</div>:null}</aside></div>
   <section className="site-panel leaders-panel"><div className="panel-heading"><div><span className="eyebrow">PROJECTED BOX SCORE</span><h2>Player outlook</h2></div><a className="quiet-link" href={`/props?fixture=${game.game_id}&view=board`}>Full player board</a></div>{players.length?<div className="leader-grid">{players.map(p=><a href={`/player/${p.player_id}`} className="leader" key={p.player_id}><strong>{String(p.name||p.player||'Player')}</strong><span>{number(Number(p.pts))} PTS · {number(Number(p.reb))} REB · {number(Number(p.ast))} AST</span></a>)}</div>:<div className="empty">Player projections are not available for this fixture.</div>}</section>
  </>:<div className="empty">No matchup projection has been published for this slate.</div>}
  {current&&near.length?<section className="site-panel edge-panel"><div className="panel-heading"><div><span className="eyebrow">NEAR THE FLOOR</span><h2>Watchlist</h2><p>These lines passed the other suggestion checks but sit at 7–8% calibrated EV, just below the 8% floor. They remain leans.</p></div><a className="quiet-link" href="/props?view=edges">Full player board</a></div><div className="watchlist">{near.map(r=><a className="watch-row" href={`/props?fixture=${r.game_id}&view=board`} key={`${r.player_id}-${r.stat}-${r.line}`}><span><strong>{r.player}</strong><small>{r.game} · {selectionLabel(r.pick,r.line,r.stat)} {r.line_type==='alternate'?'· ALT':''}</small></span><span><strong>{pct(r.ev)} EV</strong><small>{pct(r.p_display)} chance · {price(r.odds)} {r.book||''}</small></span></a>)}</div></section>:null}
  <div className="under-nav"><a href="/games">Schedule and final scores</a><a href="/results">Graded results</a></div>
 </>;
}
