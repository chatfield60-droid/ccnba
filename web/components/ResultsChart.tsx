'use client';
import {useState} from 'react';
export type ResultDay={date:string;units:number;cumulative:number;cumulativeRoi:number|null;record:string;roi:number;picks:{id:string;player:string;selection:string;odds:string;actual:number|null;result:string;units:number}[]};
const signed=(n:number,suffix:string,digits=2)=>`${n>0?'+':''}${n.toFixed(digits)}${suffix}`;
export default function ResultsChart({days,initialDate}:{days:ResultDay[];initialDate?:string}){
 const [index,setIndex]=useState(()=>{const found=days.findIndex(d=>d.date===initialDate);return found>=0?found:days.length-1;});
 const current=days[Math.min(index,days.length-1)];
 if(!current)return <div className="empty">No settled picks yet.</div>;
 const low=Math.min(0,...days.map(d=>d.cumulative)),high=Math.max(1,...days.map(d=>d.cumulative));
 const y=(units:number)=>160-(units-low)/(high-low)*140;
 const x=(i:number)=>days.length===1?500:10+i/(days.length-1)*980;
 return <div className="results-chart"><div className="chart-caption"><span>Suggested · cumulative profit</span><strong className={days.at(-1)!.cumulative>=0?'positive':'negative'}>{signed(days.at(-1)!.cumulative,'u')}</strong></div><p className="chart-cumulative-roi">Cumulative ROI: <b className={(days.at(-1)!.cumulativeRoi??0)>=0?'positive':'negative'}>{days.at(-1)!.cumulativeRoi==null?'—':signed(days.at(-1)!.cumulativeRoi!,'%',1)}</b></p>
 <p className="chart-hint">Tap the graph to see a day’s results.</p>
 <svg className="interactive-results-chart" viewBox="0 0 1000 180" preserveAspectRatio="none" role="group" aria-label={`Daily cumulative profit chart. Selected ${current.date}. Use left and right arrow keys to change day.`} tabIndex={0}
 onClick={event=>{const rect=event.currentTarget.getBoundingClientRect();setIndex(Math.max(0,Math.min(days.length-1,Math.round(((event.clientX-rect.left)/rect.width*1000-10)/980*(days.length-1)))));}}
 onKeyDown={event=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(event.key)){event.preventDefault();setIndex(i=>event.key==='Home'?0:event.key==='End'?days.length-1:Math.max(0,Math.min(days.length-1,i+(event.key==='ArrowLeft'?-1:1))));}}}>
 <line x1="10" x2="990" y1={y(0)} y2={y(0)} stroke="#cbd6e4" strokeDasharray="5 5"/>
 <polyline points={days.map((d,i)=>`${x(i)},${y(d.cumulative)}`).join(' ')} fill="none" stroke={days.at(-1)!.cumulative>=0?'#197259':'#bd3838'} strokeWidth="2.5" vectorEffect="non-scaling-stroke"/>
 <line x1={x(index)} x2={x(index)} y1="10" y2="170" stroke="#3968d6" strokeDasharray="4 4"/>
 {days.map((d,i)=><circle key={d.date} cx={x(i)} cy={y(d.cumulative)} r={index===i?5:2.5} fill={index===i?'#3968d6':'#197259'} vectorEffect="non-scaling-stroke"/>)}
 </svg><div className="chart-dates"><span>{days[0].date}</span><span>{days.at(-1)!.date}</span></div>
 <div className="day-results"><label className="day-picker">Day<select aria-label="Choose results day" value={current.date} onChange={event=>setIndex(days.findIndex(d=>d.date===event.target.value))}>{days.map(d=><option key={d.date} value={d.date}>{d.date}</option>)}</select></label>
 <div className="day-summary" aria-live="polite"><span><small>Record</small><b>{current.record}</b></span><span><small>Day profit</small><b className={current.units>=0?'positive':'negative'}>{signed(current.units,'u')}</b></span><span><small>Day ROI</small><b className={current.roi>=0?'positive':'negative'}>{signed(current.roi,'%',1)}</b></span></div>
 <p className="day-cumulative">Cumulative through {current.date}: <b>{signed(current.cumulative,'u')}</b> · ROI <b>{current.cumulativeRoi==null?'—':signed(current.cumulativeRoi,'%',1)}</b></p>
 {!current.picks.length?<p className="muted small">No settled Suggested picks on this day.</p>:null}<ul className="day-picks">{current.picks.map(p=><li key={p.id}><div><strong>{p.player}</strong><span>{p.selection} · {p.odds}</span><small>Actual: {p.actual??'–'}</small></div><div className={p.units>=0?'positive':'negative'}><b>{p.result==='win'?'Win':'Loss'}</b><span>{signed(p.units,'u')}</span></div></li>)}</ul>
 <a className="quiet-link" href={`/results?date=${current.date}&tier=suggested#graded-picks`}>View this day in the results table</a>
 </div></div>;
}
