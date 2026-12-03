import json,csv,math,collections
from pathlib import Path
import numpy as np
import argparse,hashlib
parser=argparse.ArgumentParser(description='Chronological NBA probability calibration audit; does not edit live weights.')
parser.add_argument('--forecasts',required=True,help='JSON exact-price matched forecasts from audit_expansion.py')
parser.add_argument('--results',required=True,help='Original graded results CSV')
parser.add_argument('--additional-slate',help='Optional later dated API model-slate JSON')
parser.add_argument('--out',required=True)
args=parser.parse_args()
rows=json.loads(Path(args.forecasts).read_text())
graded=list(csv.DictReader(open(args.results)))
key=lambda d,r:(d,r.get('player',''),r['stat'],float(r.get('line') or 0),r['pick'])
lookup={key(r['date'],r):r for r in graded}
# Recheck all old matches against supplied grades. Never infer a result from a different price.
matched={}
def add(d,p):
 r=lookup.get(key(d,p))
 if r and r['book']==p.get('book') and float(r['odds'])==p['odds']:
  matched[key(d,p)]=dict(p,date=d,result=r['result'],units=float(r['units']))
for p in rows:add(p['date'],p)
if args.additional_slate:
 slate=json.loads(Path(args.additional_slate).read_text())
 for p in slate['predictions']:add(slate['date'],p)
rows=[r for r in matched.values() if r.get('player_id') and r['result'] in ('win','loss') and 0<r.get('p_display',0)<1 and (r['pick'] in ('YES','NO') or float(r['line'])%1!=0)]
def arrays(xs):
 counts=collections.Counter((r['date'],r['game_id'],r['player_id'],r['stat']) for r in xs)
 p=np.array([r['p_display'] for r in xs]);o=np.array([r['odds'] for r in xs]);dec=1+np.where(o>0,o/100,100/np.maximum(1,abs(o)));ref=1/dec
 w=np.array([1/counts[(r['date'],r['game_id'],r['player_id'],r['stat'])] for r in xs]);y=np.array([r['result']=='win' for r in xs],dtype=float);return p,ref,w,y
logit=lambda p:np.log(np.clip(p,1e-6,1-1e-6)/(1-np.clip(p,1e-6,1-1e-6)))
def measure(xs,factor):
 if not xs:raise ValueError('Insufficient matched forecasts in a fit/validation cohort; no calibration decision can be made.')
 p,ref,w,y=arrays(xs);q=1/(1+np.exp(-(logit(ref)+factor*(logit(p)-logit(ref)))))
 return dict(n=len(xs),player_stat_games=round(w.sum()),logloss=float(np.average(-y*np.log(q)-(1-y)*np.log(1-q),weights=w)),brier=float(np.average((q-y)**2,weights=w)))
report={'method':{'fit':'2026-11-19 through 2026-11-25','validation':'2026-11-27 through 2026-12-02','validation_is_untouched':False,'quote_weighting':'Equal total weight per date/game/player/stat; quotes are correlated.','shrink_reference':'Offered-price break-even probability, NOT exact paired consensus no-vig replay.','promotion_gate':'At least 200 player/stat games in each window; later log loss improves by >0.001 and Brier by >0.0005.','optimism_removal':'Factor 1/1.22 is a proxy on paired markets, exact on sub-14% non-longshot milestone displays up to export rounding.','input_sha256':{str(p):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in [args.forecasts,args.results]+([args.additional_slate] if args.additional_slate else [])}}}
for cohort in ['all_quotes','positive_ev','milestones']:
 report[cohort]={}
 cohort_rows=[r for r in rows if (cohort!='positive_ev' or r['ev']>0) and (cohort!='milestones' or r['pick']=='YES' and r['odds']<400 and r['ev']<.14)]
 for scope in ['all','rebounds']:
  train=[r for r in cohort_rows if '2026-11-19'<=r['date']<='2026-11-25' and (scope=='all' or r['stat']==scope)]
  valid=[r for r in cohort_rows if '2026-11-27'<=r['date']<='2026-12-02' and (scope=='all' or r['stat']==scope)]
  grid={str(f):measure(train,f) for f in [0,.25,.5,.75,1/1.22,1]};chosen_key=min(grid,key=lambda f:grid[f]['logloss']);chosen=float(chosen_key)
  validation={str(f):measure(valid,f) for f in [0,chosen,1/1.22,1]}
  base,candidate=validation['1'],validation[str(chosen)]
  passes=candidate['player_stat_games']>=200 and grid[chosen_key]['player_stat_games']>=200 and candidate['logloss']<base['logloss']-.001 and candidate['brier']<base['brier']-.0005
  report[cohort][scope]={'training':grid,'chosen_factor':chosen,'validation':validation,'passes':passes}
suggested=[r for r in graded if r['tier']=='suggested' and r['result'] in ('win','loss')]
report['suggested_ev_bands']=[]
for lo,hi in [(.06,.08),(.08,.10),(.10,.12),(.12,.14),(.14,.15)]:
 group=[r for r in suggested if lo<=float(r['ev'])<hi]
 risk=sum(abs(float(r['odds']))/100 if float(r['odds'])<0 else 1 for r in group)
 profit=sum(float(r['units']) for r in group)
 expected=sum((abs(float(r['odds']))/100 if float(r['odds'])<0 else 1)*float(r['ev']) for r in group)
 report['suggested_ev_bands'].append({'band':[lo,hi],'n':len(group),'wins':sum(r['result']=='win' for r in group),'actual_profit':round(profit,3),'expected_profit':round(expected,3),'actual_roi':profit/risk if risk else None,'expected_roi':expected/risk if risk else None})
report['decision']='No change to live probabilities. A retrospective pass alone would still need prospective confirmation.'
Path(args.out).write_text(json.dumps(report,indent=2));print(json.dumps({k:{s:{'factor':v['chosen_factor'],'passes':v['passes']} for s,v in g.items()} for k,g in report.items() if k in ['all_quotes','positive_ev','milestones']},indent=2))
