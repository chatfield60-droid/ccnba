"""Isolate rebound-rate signal using observed exposure, not a live betting backtest."""
import os,sys,sqlite3,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'model'))
import pandas as pd,numpy as np
from bdlbox.features import prepare,build_state
from bdlbox.config import ModelConfig
con=sqlite3.connect('file:'+str(Path(os.environ.get('BDL_AUDIT_DB','../bdlbox_site/bdl_nba.sqlite')).resolve())+'?mode=ro',uri=True)
stats=pd.read_sql('select * from player_stats',con);adv=pd.read_sql('select * from adv',con)
prep=prepare(stats);joined=prep.players.merge(adv[['game_id','player_id','reb_ch']],on=['game_id','player_id'],validate='one_to_one')
joined=joined[joined.reb_ch.notna() & (joined.reb_ch>=joined.reb)&(joined.reb_ch>0)]
rows=[];cfg=ModelConfig()
dates=list(pd.date_range('2026-02-01','2026-04-01',freq='7D'))+list(pd.date_range('2026-10-20','2026-11-12',freq='2D'))
for date in dates:
 day=prep.players[prep.players.date==date];season=2026 if date.month>=10 else 2025
 if day.empty:continue
 state=build_state(prep,date,season,cfg);past=joined[joined.date<date].sort_values('date',ascending=False).copy()
 past['rank']=past.groupby('player_id').cumcount();past['short']=.5**(past['rank']/10);past['long']=.5**(past['rank']/40)
 g=past.groupby('player_id');n=g.size()
 # Long-run conversion shrinkage is shared with a league prior, opportunity frequency is faster moving.
 prior=past.reb.sum()/past.reb_ch.sum()
 chance=(past.reb_ch*past.short).groupby(past.player_id).sum()/(past.onfloor_poss*past.short).groupby(past.player_id).sum()
 conversion=((past.reb*past.long).groupby(past.player_id).sum()+50*prior)/((past.reb_ch*past.long).groupby(past.player_id).sum()+50)
 for r in day.itertuples():
  if r.player_id not in state.players.index or n.get(r.player_id,0)<10:continue
  player=state.players.loc[r.player_id];base=player.r_oreb+player.r_dreb;opportunity=chance[r.player_id]*conversion[r.player_id]
  rows.append(dict(date=str(date.date()),player_id=int(r.player_id),game_id=int(r.game_id),base=float(base*r.onfloor_poss),chance=float(opportunity*r.onfloor_poss),actual=int(r.reb)))
def metrics(xs,weight):
 e=np.array([(r['base']*(1-weight)+r['chance']*weight)-r['actual'] for r in xs]);return dict(n=len(e),mae=float(np.abs(e).mean()),rmse=float(np.sqrt(np.mean(e**2))),bias=float(e.mean()))
train=[r for r in rows if r['date']<'2026-10-20'];valid=[r for r in rows if r['date']>='2026-10-20']
best=min([0,.25,.5,1],key=lambda w:metrics(train,w)['mae'])
out=dict(scope='Rate diagnostic conditioned on observed on-floor possessions; excludes minutes, team reconciliation and price effects. Not a full-model release test.',train=metrics(train,0),chosenWeight=best,validationBaseline=metrics(valid,0),validationCandidate=metrics(valid,best))
Path('/tmp/nba-rebound-chances-audit.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
