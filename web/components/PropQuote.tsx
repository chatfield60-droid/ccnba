import type {Prediction} from '../lib/data';
import {selectionLabel} from '../lib/labels';
import {pct,price} from '../lib/matchup';
export default function PropQuote({row:r}:{row:Prediction}){return <article className="prop-quote">
 <div className="quote-title"><strong>{selectionLabel(r.pick,r.line,r.stat)}</strong><span className={`pill ${r.tier}`}>{r.tier}</span></div>
 <div className="quote-values"><div><small>Book odds</small><b>{price(r.odds)}</b><span>{r.book||'Not listed'}</span></div><div><small>Chance</small><b>{pct(r.p_display)}</b></div><div className={r.ev>0?'positive':'negative'}><small>Edge / EV</small><b>{pct(r.ev)}</b></div></div>
 <div className="quote-foot"><span>Projection <b>{r.model_mean??'–'}</b></span><span>Fair <b>{price(r.fair)}</b></span>{r.line_type==='alternate'?<span className="altbadge">ALT</span>:null}</div>
 {r.reason&&r.tier==='pass'?<p className="quote-reason">{r.reason}</p>:null}
 </article>}
