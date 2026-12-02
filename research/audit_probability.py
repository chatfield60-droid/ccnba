import json,math,collections
from pathlib import Path
rows=json.loads(Path('research/matched_forecasts.json').read_text())
# Whole-number OVER/UNDER prices have pushes, whose probability is not in the public export.
rows=[r for r in rows if r.get('player_id') and r['result'] in ('win','loss') and 0<r.get('p_display',0)<1 and (r['pick'] in ('YES','NO') or float(r['line'])%1!=0)]
def logit(p):return math.log(p/(1-p))
def prob(r,slope,intercept):return 1/(1+math.exp(-(slope*logit(r['p_display'])+(1 if r['pick'] in ('OVER','YES') else -1)*intercept)))
def metric(xs,slope=1,intercept=0):
 counts=collections.Counter((r['date'],r['game_id'],r['player_id'],r['stat']) for r in xs);loss=brier=weight=0
 for r in xs:
  w=1/counts[(r['date'],r['game_id'],r['player_id'],r['stat'])];p=prob(r,slope,intercept);y=r['result']=='win'
  loss+=w*(-math.log(p) if y else -math.log(1-p));brier+=w*(p-y)**2;weight+=w
 return dict(playerGames=len(counts),logLoss=loss/weight,brier=brier/weight)
out={}
for stat in ['rebounds','assists','points','threes','rebounds_assists']:
 train=[r for r in rows if r['stat']==stat and '2026-11-19'<=r['date']<='2026-11-25'];valid=[r for r in rows if r['stat']==stat and '2026-11-27'<=r['date']<='2026-12-01']
 candidates=[(metric(train,s,b)['logLoss'],s,b) for s in [.85,1,1.15] for b in [-.15,0,.15]]
 _,s,b=min(candidates);base=metric(valid);candidate=metric(valid,s,b)
 out[stat]=dict(slope=s,intercept=b,training=metric(train),validationBaseline=base,validationCandidate=candidate,passes=candidate['logLoss']<base['logLoss']-.001 and candidate['brier']<base['brier']-.0005)
Path('research/probability_audit.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
