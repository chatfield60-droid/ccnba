"""Read-only chronological audit of published NBA forecasts and exact graded prices."""
import csv,json,urllib.request,concurrent.futures,collections,math
from pathlib import Path
cache=Path('/tmp/ccnba-audit-slates');cache.mkdir(exist_ok=True)
source=Path('/tmp/ccnba-recent-results.csv')
if not source.exists():
 with urllib.request.urlopen('https://ccanalytics-nba.vercel.app/results.csv',timeout=90) as r:source.write_bytes(r.read())
results=list(csv.DictReader(source.open()))
dates=sorted({r['date'] for r in results})
def load(d):
 p=cache/(d+'.json')
 if not p.exists():
  with urllib.request.urlopen('https://ccanalytics-nba.vercel.app/api/model-slate?date='+d,timeout=90) as r:p.write_bytes(r.read())
 return json.loads(p.read_text())
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:slates=list(pool.map(load,dates))
key=lambda d,r:(d,r.get('player',''),r['stat'],str(float(r.get('line') or 0)),r['pick'])
lookup={key(r['date'],r):r for r in results}
matched=[];coverage=collections.Counter()
for s in slates:
 for p in s.get('predictions',[]):
  r=lookup.get(key(s['date'],p))
  exact=bool(r and r['book']==p.get('book') and abs(float(r['odds'])-p['odds'])<.001)
  matched.append(dict(p,date=s['date'],actual=float(r['actual']) if exact and r['actual'] else None,result=r['result'] if exact else 'unmatched',units=float(r['units']) if exact else 0,snapshot_id=s.get('snapshot_id')))
  if exact:coverage[s['date']]+=1
Path('research/matched_forecasts.json').write_text(json.dumps(matched))
def metrics(xs):
 total=len(xs);xs=[x for x in xs if x['result'] in ('win','loss')]
 risk=sum(abs(x['odds'])/100 if x['odds']<0 else 1 for x in xs)
 return dict(selected=total,ungraded=total-len(xs),n=len(xs),wins=sum(x['result']=='win' for x in xs),losses=sum(x['result']=='loss' for x in xs),units=round(sum(x['units'] for x in xs),3),roi=round(100*sum(x['units'] for x in xs)/risk,3) if risk else None,dates=len({x['date'] for x in xs}))
def select(xs,per_player=1,floor=.08):
 out=[];counts=collections.Counter();seen=set()
 for p in sorted(xs,key=lambda r:(r['date'],-r['ev'])):
  reason=p.get('reason','');eligible=p['tier']=='suggested' or reason.startswith('eligible, outside')
  if not eligible:continue
  if not(p['ev']>=floor or p['ev']>=.06 and p.get('p_display',0)>=.65):continue
  k=(p['date'],p['player_id']);stat=k+(p['stat'],)
  if counts[k]>=per_player or stat in seen:continue
  counts[k]+=1;seen.add(stat);out.append(p)
 return out
report={'matched':len(matched),'coverage':coverage,'periods':{}}
for period,l,h in [('train','2026-11-19','2026-11-25'),('validation','2026-11-27','2026-12-01')]:
 # Select before filtering outcomes: no substitution for void or unmatched selections.
 xs=[x for x in matched if l<=x['date']<=h]
 base=select(xs);expanded=select(xs,2);basekeys={key(x['date'],x) for x in base};added=[x for x in expanded if key(x['date'],x) not in basekeys]
 report['periods'][period]={'baseline':metrics(base),'expanded':metrics(expanded),'added':metrics(added),'addedRows':[{k:p[k] for k in ('date','player','stat','ev','odds','result','units')} for p in added]}
report['rebounds']={}
for period,l,h in [('train','2026-11-19','2026-11-25'),('validation','2026-11-27','2026-12-01')]:
 xs=[x for x in matched if l<=x['date']<=h and x['stat']=='rebounds' and x['result'] in ('win','loss')];unique={}
 for x in xs:unique.setdefault((x['date'],x['player_id'],x['game_id']),x)
 vals=list(unique.values());report['rebounds'][period]={'playerGames':len(vals),'bias':sum(x['model_mean']-x['actual'] for x in vals)/len(vals),'mae':sum(abs(x['model_mean']-x['actual']) for x in vals)/len(vals)}
print(json.dumps(report,indent=2));Path('research/expansion_audit.json').write_text(json.dumps(report,indent=2))
