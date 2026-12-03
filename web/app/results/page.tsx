import {history} from '../../lib/data';
import ResultsTable from '../../components/ResultsTable';
import {statLabel} from '../../lib/labels';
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
 const bands=[{label:'Below 6%',low:-Infinity,high:.06},{label:'6% to <8%',low:.06,high:.08},{label:'8% to <10%',low:.08,high:.10},{label:'10% to <12%',low:.10,high:.12},{label:'12% to <14%',low:.12,high:.14},{label:'14% to <15%',low:.14,high:.15},{label:'15% or higher',low:.15,high:Infinity}];
 const categories=[
  {title:'By EV at posting',description:'The model’s expected return when each pick was posted. Range endpoints do not overlap.',groups:bands.map(b=>({label:b.label,rows:settled.filter(r=>r.ev>=b.low&&r.ev<b.high)})).filter(g=>g.rows.length)},
  {title:'By stat type',description:'How Suggested plays performed in each player stat market.',groups:[...new Set(settled.map(r=>r.stat))].sort().map(stat=>({label:statLabel(stat),rows:settled.filter(r=>r.stat===stat)}))},
  {title:'By bet side',description:'Over and under results, with other selection types listed separately.',groups:[...new Set(settled.map(r=>r.pick))].sort().map(pick=>({label:pick==='OVER'?'Over':pick==='UNDER'?'Under':pick,rows:settled.filter(r=>r.pick===pick)}))}
 ];
 const dates=settled.map(r=>r.date).sort();
 const running:{date:string;units:number}[]=[];let total=0;
 for(const r of [...settled].sort((x,y)=>x.date.localeCompare(y.date))){total+=Number(r.units);running.push({date:r.date,units:total});}
 const low=Math.min(0,...running.map(x=>x.units)),high=Math.max(1,...running.map(x=>x.units));
 const chartY=(units:number)=>160-(units-low)/(high-low)*140;
 const chartPoints=running.map((x,i)=>`${10+i/Math.max(1,running.length-1)*980},${chartY(x.units)}`).join(' ');
 const tier=['suggested','lean','pass'].includes(param(params.tier))?param(params.tier):'';
 const q=param(params.q).trim().slice(0,100),needle=q.toLowerCase();
 const filtered=rows.filter(r=>(!tier||r.tier===tier)&&(!needle||(String(r.player||'')+' '+String(r.game||'')+' '+r.stat+' '+statLabel(r.stat)).toLowerCase().includes(needle)));
 filtered.sort((x,y)=>y.date.localeCompare(x.date)||rank(x.tier)-rank(y.tier)||y.ev-x.ev);
 const pages=Math.max(1,Math.ceil(filtered.length/100));
 const requested=Number(param(params.page)),page=Number.isInteger(requested)?Math.min(Math.max(requested,1),pages):1;
 return <>
  <section className="hero"><div className="eyebrow">Full history</div><h1>Results</h1><div className="summary"><span>Suggested: {a.record} · {a.units.toFixed(2)}u · {a.roi.toFixed(1)}% ROI</span><span>Leans: {b.record} · {b.units.toFixed(2)}u · {b.roi.toFixed(1)}% ROI</span><a href="/results.csv">Download CSV</a></div></section>
  <section className="section results-breakdown"><h2>Suggested performance</h2><p className="breakdown-intro">{settled.length} settled picks{dates.length?` · ${dates[0]} to ${dates.at(-1)}`:''}</p><details className="results-notes"><summary>How to read these results</summary><p>Records show wins and losses. Pushes, voids, and pending picks are excluded. Profit is net units won or lost; ROI is profit divided by units risked. EV is the model estimate at posting. Each pick appears once in each section; do not add sections together.</p></details>
  {settled.length?categories.map(category=><section className="breakdown-category" key={category.title}><h3>{category.title}</h3><table className="performance-table"><caption className="sr-only">{category.description}</caption><thead><tr><th scope="col">{category.title==='By EV at posting'?'EV range':category.title==='By stat type'?'Stat':'Side'}</th><th scope="col">Record</th><th scope="col">Profit</th><th scope="col">ROI</th></tr></thead><tbody>{category.groups.map(group=>{const m=metrics(group.rows);return <tr key={group.label}><th scope="row">{group.label}</th><td><strong>{m.record}</strong><small>{m.count} picks</small></td><td className={m.units>=0?'positive':'negative'} title={`${m.risk.toFixed(2)}u risked`}>{m.units>0?'+':''}{m.units.toFixed(2)}u</td><td className={m.roi>=0?'positive':'negative'}>{m.roi>0?'+':''}{m.roi.toFixed(1)}%</td></tr>})}</tbody></table></section>):<div className="empty">No settled Suggested plays.</div>}</section>

  <section className="section"><h2>Cumulative units</h2>{running.length?<div className="results-chart"><div className="chart-caption"><span>Suggested picks</span><strong className={total>=0?'positive':'negative'}>{total>=0?'+':''}{total.toFixed(2)}u</strong></div><svg viewBox="0 0 1000 180" preserveAspectRatio="none" role="img" aria-label={`Cumulative Suggested returns: ${total.toFixed(2)} units`}><line x1="10" x2="990" y1={chartY(0)} y2={chartY(0)} stroke="#cbd6e4" strokeDasharray="5 5"/><polyline points={chartPoints} fill="none" stroke={total>=0?'#197259':'#bd3838'} strokeWidth="2.5" vectorEffect="non-scaling-stroke"/></svg><div className="chart-dates"><span>{running[0].date}</span><span>{running.at(-1)?.date}</span></div></div>:<div className="empty">No settled picks yet.</div>}</section>
  <section className="section"><h2>Every graded pick</h2>{rows.length?<ResultsTable rows={filtered.slice((page-1)*100,page*100)} total={filtered.length} page={page} pages={pages} tier={tier} q={q}/>:<div className="empty">No graded picks yet.</div>}</section>
 </>;
}
