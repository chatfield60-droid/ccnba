import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,pandas as pd
from bdlbox.minutes import MinutesModel,build_frame
# Mixed confirmed/morning batches preserve row order and choose the trained feature mode.
m=MinutesModel();m._raw=lambda F:(np.full(len(F),10.),np.full(len(F),2.));m.sd_scale=1
class Morning:
 def predict(self,F):return np.full(len(F),20.),np.full(len(F),3.)
m.morning=Morning()
mu,sd=m.predict(pd.DataFrame({'starter':[1,np.nan,0,np.nan]},index=[8,2,5,1]))
assert list(mu)==[10,20,10,20] and list(sd)==[2,3,2,3]
del m.morning
assert list(m.predict(pd.DataFrame({'starter':[np.nan]}))[0])==[10.]
# A new team's first game cannot inherit another team's rating from later games.
games=pd.DataFrame([
 dict(game_id=1,date='2026-10-20',season=2026,status='Final',postseason=0,postponed=0,home_team_id=1,visitor_team_id=2,home_score=100,visitor_score=90),
 dict(game_id=2,date='2026-10-21',season=2026,status='Final',postseason=0,postponed=0,home_team_id=1,visitor_team_id=2,home_score=110,visitor_score=90),
 dict(game_id=3,date='2026-11-01',season=2026,status='Final',postseason=0,postponed=0,home_team_id=3,visitor_team_id=1,home_score=90,visitor_score=100),
 dict(game_id=5,date='2026-11-05',season=2026,status='Final',postseason=0,postponed=0,home_team_id=1,visitor_team_id=2,home_score=110,visitor_score=90),
 dict(game_id=4,date='2026-11-10',season=2026,status='Final',postseason=0,postponed=0,home_team_id=1,visitor_team_id=2,home_score=120,visitor_score=90),
])
stats=pd.DataFrame([dict(game_id=g.game_id,date=g.date,season=g.season,postseason=0,player_id=t,team_id=t,position='G',min=30.,pf=2) for g in games.itertuples() for t in [g.home_team_id,g.visitor_team_id]])
a=build_frame(stats,games)
future=games.copy();future.loc[future.date>='2026-11-01','home_score']+=200
b=build_frame(stats,future)
cols=['game_id','player_id','exp_margin_abs']
pd.testing.assert_frame_equal(a[a.date<=pd.Timestamp('2026-11-01')][cols].reset_index(drop=True),b[b.date<=pd.Timestamp('2026-11-01')][cols].reset_index(drop=True))
assert np.isfinite(a.exp_margin_abs).all()
print('Minutes missing-lineup routing, legacy fallback and cross-team leakage tests passed')

from bdlbox.minutes import FEATS
training=pd.DataFrame({name:np.full(300,np.nan) for name in FEATS})
training['m_l1']=np.linspace(5,35,300);training['min']=training.m_l1+1
training['starter']=0
trained=MinutesModel();trained._fit_core(training)
assert trained.feature_names==['m_l1']
assert np.isfinite(trained._raw(training)[0]).all()
print('All-missing and constant training columns are excluded consistently')
