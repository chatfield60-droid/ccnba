import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from bdlbox.config import ModelConfig
from bdlbox.markets import select_suggested
cfg=ModelConfig()
rows=pd.DataFrame([
 dict(game_id=1,player_id=10,stat='rebounds',line=5.5,ev=.14),
 dict(game_id=1,player_id=10,stat='rebounds',line=6.5,ev=.13),
 dict(game_id=1,player_id=10,stat='assists',line=3.5,ev=.12),
 dict(game_id=1,player_id=10,stat='points',line=15.5,ev=.11),
 dict(game_id=1,player_id=11,stat='points',line=15.5,ev=.10),
 dict(game_id=2,player_id=10,stat='points',line=15.5,ev=.09),
])
selected=select_suggested(rows,cfg)
assert list(selected.index)==[0,2,4,5]
assert len(selected.drop_duplicates(['game_id','player_id','stat']))==len(selected)
cfg.suggested_max_per_player=1
assert list(select_suggested(rows,cfg).index)==[0,4,5]
assert rows.loc[1,'ev']==.13
print('Suggested distinct-stat selection tests passed')
