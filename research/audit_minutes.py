"""Chronological minutes diagnostic, no live credentials or forecast mutation."""
import os,sys,sqlite3,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'model'))
import numpy as np,pandas as pd
from bdlbox.minutes import build_frame,MinutesModel
path=os.environ.get('BDL_AUDIT_DB','../bdlbox_site/bdl_nba.sqlite')
db=sqlite3.connect('file:'+str(Path(path).resolve())+'?mode=ro',uri=True)
F=build_frame(pd.read_sql('select * from player_stats',db),pd.read_sql('select * from games',db),pd.read_sql('select * from starters',db))
d=F[(F.played==1)&F.m_l1.notna()].sort_values('date');cut=pd.Timestamp('2026-10-20');a=d[d.date<cut];b=d[d.date>=cut].copy();b[['starter','start_change']]=np.nan
baseline=MinutesModel();baseline._fit_core(a)
masked=a.copy();masked[['starter','start_change']]=np.nan
candidate=MinutesModel();candidate._fit_core(masked)
def metrics(m):
 mu,sd=m._raw(b);err=mu-b['min'].to_numpy();return dict(n=len(err),mae=float(np.abs(err).mean()),rmse=float(np.sqrt((err**2).mean())),bias=float(err.mean()))
print(json.dumps(dict(trainThrough=str(a.date.max()),validationFrom=str(b.date.min()),validationThrough=str(b.date.max()),trainingRows=len(a),morningBaseline=metrics(baseline),morningCandidate=metrics(candidate)),indent=2))
