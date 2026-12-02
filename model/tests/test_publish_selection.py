import csv,json,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temp:
 p=Path(temp);date='2026-12-02'
 def write(name,rows):
  with (p/f'{name}_{date}.csv').open('w') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 write('box',[dict(game_id=1,player_id=2,team_id=1,min=240,p_active=1)])
 write('games',[dict(game_id=1)])
 base=dict(game_id=1,player_id=2,player='Example',pick='OVER',line=5.5,odds=-110,ev=.10,ev_calibrated_raw=.10,p_display=.58,tier='suggested')
 def run():return subprocess.run([sys.executable,str(root/'pipeline/publish.py'),'--date',date,'--out',str(p),'--publish',str(p/'public')],capture_output=True,text=True)
 write('predictions',[dict(base,stat='rebounds'),dict(base,stat='assists')]);result=run();assert result.returncode==0,result.stderr
 rows=json.loads((p/'public/slates'/date/'predictions.json').read_text());assert len(rows)==2
 write('predictions',[dict(base,stat='rebounds'),dict(base,stat='rebounds')]);assert run().returncode!=0
 write('predictions',[dict(base,stat=s) for s in ['rebounds','assists','points']]);assert run().returncode!=0
 write('predictions',[dict(base,stat='rebounds',ev=.15)]);assert run().returncode!=0
print('Publication accepts two distinct stats and rejects duplicate or over-cap suggestions')
