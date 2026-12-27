import {history} from '../../lib/data';
import ResultsTable from '../../components/ResultsTable';
import ResultsChart from '../../components/ResultsChart';
import type {ResultDay} from '../../components/ResultsChart';
import {statLabel,selectionLabel,resultSide,spreadLabel} from '../../lib/labels';
import type {Graded} from '../../lib/data';

export const dynamic='force-dynamic';
const param=(v:string|string[]|undefined)=>Array.isArray(v)?v[0]||'':v||'';
const rank=(tier:string)=>tier==='suggested'?0:tier==='lean'?1:tier==='pass'?2:3;
function metrics(a:Graded[]){
 const settled=a.filter(r=>r.result==='win'||r.result==='loss');
 const units=settled.reduce((n,r)=>n+Number(r.units),0);
 const risk=settled.reduce((n,r)=>n+(r.odds<0?Math.abs(r.odds)/100:1),0);
 const wins=settled.filter(r=>r.result==='win').length,losses=settled.length-wins;
 return{record:`${wins}W · ${losses}L`,count:settled.length,units,risk,roi:risk?units/risk*100:0};
}

export default async function Results({searchParams}:{searchParams:Promise<Record<string,string|string[]|undefined>>}){
 const rows=await history(),params=await searchParams;
 const suggested=rows.filter(r=>r.tier==='suggested'&&r.result!=='void');
 const leans=rows.filter(r=>r.tier==='lean'&&r.result!=='void');
 const a=metrics(suggested),b=metrics(leans);
 const settled=suggested.filter(r=>r.result==='win'||r.result==='loss');
 const spreadCloses=suggested.filter(r=>r.stat==='spread'&&r.close_points!=null);
 const better=spreadCloses.filter(r=>r.close_points!>0).length;
 const worse=spreadCloses.filter(r=>r.close_points!<0).length;
 const same=spreadCloses.filter(r=>r.close_points===0);
 const priceBetter=same.filter(r=>r.close_odds!=null&&r.odds>r.close_odds).length;
 const spreadMean=spreadCloses.length?spreadCloses.reduce((sum,r)=>sum+r.close_points!,0)/spreadCloses.length:0;
 const propEligible=suggested.filter(r=>r.player&&r.date>='2026-12-25'&&['win','loss','push'].includes(r.result));
 const propObserved=propEligible.filter(r=>r.close_snapshot_at&&typeof r.close_price_clv==='number'&&Number.isFinite(r.close_price_clv));
 const propBetter=propObserved.filter(r=>r.close_price_clv!>0).length,propWorse=propObserved.filter(r=>r.close_price_clv!<0).length;
 const propSame=propObserved.length-propBetter-propWorse;
 const propNear=propObserved.filter(r=>r.close_minutes_before_tip!=null&&r.close_minutes_before_tip<=30);
 const propMean=propObserved.length?propObserved.reduce((sum,r)=>sum+r.close_price_clv!,0)/propObserved.length*100:null;
 const bands=[{label:'Below 6%',low:-Infinity,high:.06},{label:'6% to <8%',low:.06,high:.08},{label:'8% to <10%',low:.08,high:.10},{label:'10% to <12%',low:.10,high:.12},{label:'12% to <14%',low:.12,high:.14},{label:'14% to <15%',low:.14,high:.15},{label:'15% or higher',low:.15,high:Infinity}];
 const categories=[
  {title:'By EV at posting',description:'The model’s expected return when each pick was posted. Range endpoints do not overlap.',groups:bands.map(b=>({label:b.label,rows:settled.filter(r=>r.ev>=b.low&&r.ev<b.high)})).filter(g=>g.rows.length)},
  {title:'By stat type',description:'How Suggested plays performed in each market.',groups:[...new Set(settled.map(r=>r.stat))].sort().map(stat=>({label:statLabel(stat),rows:settled.filter(r=>r.stat===stat)}))},
  {title:'By bet side',description:'Over includes X+ milestone bets; Under includes below-milestone bets.',groups:[...new Set(settled.map(r=>resultSide(r.pick)))].sort().map(side=>({label:side,rows:settled.filter(r=>resultSide(r.pick)===side)}))}
 ];
 const dates=settled.map(r=>r.date).sort();
 const byDate=new Map<string,Graded[]>();
 for(const r of settled)byDate.set(r.date,[...(byDate.get(r.date)||[]),r]);
 let cumulative=0,cumulativeRisk=0;
 const calendar:string[]=[];
 if(dates.length){for(let day=new Date(`${dates[0]}T00:00:00Z`);day.toISOString().slice(0,10)<=dates.at(-1)!;day.setUTCDate(day.getUTCDate()+1))calendar.push(day.toISOString().slice(0,10));}
 const days:ResultDay[]=calendar.map(date=>{
  const picks=byDate.get(date)||[];
  const m=metrics(picks);cumulative+=m.units;cumulativeRisk+=m.risk;
  return{date,units:m.units,cumulative,cumulativeRoi:cumulativeRisk?cumulative/cumulativeRisk*100:null,record:m.record,roi:m.roi,picks:picks.map((r,i)=>({id:`${r.game_id}-${r.player}-${r.stat}-${r.line}-${r.pick}-${i}`,player:r.player||r.game||'Game',selection:r.stat==='spread'?spreadLabel(r.pick,r.line,r.game):selectionLabel(r.pick,r.line,r.stat),odds:`${r.odds>0?'+':''}${r.odds}`,actual:r.actual,result:r.result,units:Number(r.units)}))};
 });
 const requestedDate=param(params.date),date=/^\d{4}-\d{2}-\d{2}$/.test(requestedDate)?requestedDate:'';
 const tier=['suggested','lean','pass'].includes(param(params.tier))?param(params.tier):'';
 const q=param(params.q).trim().slice(0,100),needle=q.toLowerCase();
 const filtered=rows.filter(r=>(!date||r.date===date)&&(!tier||r.tier===tier)&&(!needle||(String(r.player||'')+' '+String(r.game||'')+' '+r.stat+' '+statLabel(r.stat)).toLowerCase().includes(needle)));
 filtered.sort((x,y)=>y.date.localeCompare(x.date)||rank(x.tier)-rank(y.tier)||y.ev-x.ev);
 const pages=Math.max(1,Math.ceil(filtered.length/100));
 const requested=Number(param(params.page)),page=Number.isInteger(requested)?Math.min(Math.max(requested,1),pages):1;
 return <>
  <section className="hero"><div className="eyebrow">Full history</div><h1>Results</h1><div className="summary"><span>Suggested: {a.record} · {a.units.toFixed(2)}u · {a.roi.toFixed(1)}% ROI</span><span>Leans: {b.record} · {b.units.toFixed(2)}u · {b.roi.toFixed(1)}% ROI</span><a href="/results.csv">Download CSV</a></div></section>
  <section className="section results-breakdown"><h2>Suggested performance</h2><p className="breakdown-intro">{settled.length} settled picks{dates.length?` · ${dates[0]} to ${dates.at(-1)}`:''}</p><details className="results-notes"><summary>How to read these results</summary><p>Records show wins and losses. Pushes, voids, and pending picks are excluded. Profit is net units won or lost; ROI is profit divided by units risked. EV is the model estimate at posting. Over includes X+ milestone bets (20+ wins at 20); exact thresholds remain on each pick. Each pick appears once in each section; do not add sections together.</p></details>
  {settled.length?categories.map(category=><section className="breakdown-category" key={category.title}><h3>{category.title}</h3><table className="performance-table"><caption className="sr-only">{category.description}</caption><thead><tr><th scope="col">{category.title==='By EV at posting'?'EV range':category.title==='By stat type'?'Stat':'Side'}</th><th scope="col">Record</th><th scope="col">Profit</th><th scope="col">ROI</th></tr></thead><tbody>{category.groups.map(group=>{const m=metrics(group.rows);return <tr key={group.label}><th scope="row">{group.label}</th><td><strong>{m.record}</strong><small>{m.count} picks</small></td><td className={m.units>=0?'positive':'negative'} title={`${m.risk.toFixed(2)}u risked`}>{m.units>0?'+':''}{m.units.toFixed(2)}u</td><td className={m.roi>=0?'positive':'negative'}>{m.roi>0?'+':''}{m.roi.toFixed(1)}%</td></tr>})}</tbody></table></section>):<div className="empty">No settled Suggested plays.</div>}</section>

  <section className="section"><h2>Suggested spreads vs DraftKings close</h2>{spreadCloses.length?<p>{spreadCloses.length} matched · {better} better line · {same.length} same line ({priceBetter} better price) · {worse} worse line · {spreadMean>0?'+':''}{spreadMean.toFixed(2)} pts on average</p>:<p className="muted">Closing prices appear after games are final and a DraftKings close is available.</p>}</section>
  <section className="section"><h2>Suggested props vs pre-tip price</h2><p className="muted small">Same player, market, line, side and sportsbook. The last captured quote before tip may not be the book’s official close. Movement compares vig-included implied probabilities; positive favors our posted price. Coverage starts December 25; 30-minute capture begins December 26. Unavailable matches are excluded, not counted as zero.</p>{propObserved.length?<><p>{propObserved.length} of {propEligible.length} eligible picks matched · {propNear.length} within 30 minutes of tip</p><p>{propBetter} better · {propSame} same · {propWorse} worse · {propMean!>0?'+':''}{propMean!.toFixed(2)} percentage points average</p></>:<p className="muted">No comparable pre-tip prop prices have been graded yet.</p>}</section>
  <section className="section"><h2>Cumulative units</h2><ResultsChart key={date} days={days} initialDate={date}/></section>
  <section className="section" id="graded-picks"><h2>Every graded pick</h2>{rows.length?<ResultsTable rows={filtered.slice((page-1)*100,page*100)} total={filtered.length} page={page} pages={pages} tier={tier} q={q} date={date}/>:<div className="empty">No graded picks yet.</div>}</section>
 </>;
}
