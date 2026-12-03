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
 return{record:settled.filter(r=>r.result==='win').length+'-'+settled.filter(r=>r.result==='loss').length,units,roi:risk?units/risk*100:0};
}

export default async function Results({searchParams}:{searchParams:Promise<Record<string,string|string[]|undefined>>}){
 const rows=await history(),params=await searchParams;
 const suggested=rows.filter(r=>r.tier==='suggested'&&r.result!=='void');
 const leans=rows.filter(r=>r.tier==='lean'&&r.result!=='void');
 const a=metrics(suggested),b=metrics(leans);
 const groups=new Map<string,Graded[]>();
 for(const r of suggested){
  const band=r.ev<.08?'6 to 8%':r.ev<.10?'8 to 10%':r.ev<.12?'10 to 12%':r.ev<.14?'12 to 14%':'14 to 15%';
  for(const key of ['Stat: '+statLabel(r.stat),'Side: '+r.pick,'EV: '+band])groups.set(key,[...(groups.get(key)||[]),r]);
 }
 const running:{date:string;units:number}[]=[];let total=0;
 for(const r of [...suggested].sort((x,y)=>x.date.localeCompare(y.date))){total+=Number(r.units);running.push({date:r.date,units:total});}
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
  <section className="section"><h2>Suggested breakdown</h2>{groups.size?<div className="statgrid">{[...groups].map(([name,g])=>{const m=metrics(g);return <div className="statbox" key={name}><span className="eyebrow">{name}</span><b>{m.record}</b><small>{m.units.toFixed(2)}u · {m.roi.toFixed(1)}% ROI</small></div>;})}</div>:<div className="empty">No settled suggested plays.</div>}</section>
  <section className="section"><h2>Cumulative units</h2>{running.length?<div className="results-chart"><div className="chart-caption"><span>Suggested picks</span><strong className={total>=0?'positive':'negative'}>{total>=0?'+':''}{total.toFixed(2)}u</strong></div><svg viewBox="0 0 1000 180" preserveAspectRatio="none" role="img" aria-label={`Cumulative Suggested returns: ${total.toFixed(2)} units`}><line x1="10" x2="990" y1={chartY(0)} y2={chartY(0)} stroke="#cbd6e4" strokeDasharray="5 5"/><polyline points={chartPoints} fill="none" stroke={total>=0?'#197259':'#bd3838'} strokeWidth="2.5" vectorEffect="non-scaling-stroke"/></svg><div className="chart-dates"><span>{running[0].date}</span><span>{running.at(-1)?.date}</span></div></div>:<div className="empty">No settled picks yet.</div>}</section>
  <section className="section"><h2>Every graded pick</h2>{rows.length?<ResultsTable rows={filtered.slice((page-1)*100,page*100)} total={filtered.length} page={page} pages={pages} tier={tier} q={q}/>:<div className="empty">No graded picks yet.</div>}</section>
 </>;
}
