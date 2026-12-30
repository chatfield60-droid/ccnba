"""Compare privately archived pregame minutes and 3PA forecasts with boxes."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import sqlite3


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archives',required=True);ap.add_argument('--database',required=True)
    ap.add_argument('--out',required=True);args=ap.parse_args()
    with sqlite3.connect(f'file:{args.database}?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        games={r['game_id']:dict(r) for r in db.execute('select * from games')}
        boxes={(r['game_id'],r['player_id']):dict(r) for r in db.execute('select * from player_stats')}
    history=defaultdict(list)
    for box in boxes.values():
        if float(box['min'] or 0)>0:
            history[box['player_id']].append((box['date'],float(box['min'])))
    for v in history.values():v.sort()
    chosen={}
    for path in Path(args.archives).glob('*.json'):
        data=json.loads(path.read_text())
        if not data.get('threes_components_csv') or not data.get('public_snapshot_id'):continue
        try: stamp=datetime.fromisoformat((data.get('published_at_utc') or data['created_at_utc']).replace('Z','+00:00'))
        except (KeyError,ValueError,TypeError):continue
        for row in csv.DictReader(io.StringIO(data['threes_components_csv'])):
            try:
                gid,pid=int(float(row['game_id'])),int(float(row['player_id']))
                game=games[gid];box=boxes[(gid,pid)]
                tip=datetime.fromisoformat(game['datetime'].replace('Z','+00:00'))
                if stamp>=tip or not str(game['status']).lower().startswith('final') or float(box['min'] or 0)<=0:continue
                predicted_min=float(row['min']);predicted_attempts=float(row['fg3a'])
                actual_min=float(box['min']);actual_attempts=float(box['fg3a'] or 0)
                past=[m for d,m in history[pid] if d<game['date']][-10:]
                if len(past)<10:continue
                m10=sum(past)/10
                key=gid,pid
                record={'date':game['date'],'game_id':gid,'player_id':pid,
                        'role':'30+' if m10>=30 else '20-29' if m10>=20 else '<20',
                        'projected_minutes':predicted_min,'actual_minutes':actual_min,
                        'projected_attempts':predicted_attempts,'actual_attempts':actual_attempts}
                if key not in chosen or stamp<chosen[key][0]:chosen[key]=(stamp,record)
            except (ValueError,TypeError,KeyError,AttributeError):continue
    rows=[r for _,r in chosen.values()]
    def summarize(subset):
        out={'n':len(subset)}
        if not subset:return out
        for stat in ('minutes','attempts'):
            err=[r[f'projected_{stat}']-r[f'actual_{stat}'] for r in subset]
            out[stat]={'bias':round(sum(err)/len(err),3),'mae':round(sum(abs(e) for e in err)/len(err),3),
                       'rmse':round((sum(e*e for e in err)/len(err))**.5,3)}
        return out
    result={'method':'Earliest available archived pretip direct simulation component forecast per player-game; final boxes, players who played, at least ten strictly earlier appearances. Descriptive only, role based on prior 10 minutes; not an alternative-line backtest.',
            'dates':dict(sorted(Counter(r['date'] for r in rows).items())),
            'all':summarize(rows),'roles':{x:summarize([r for r in rows if r['role']==x]) for x in ('30+','20-29','<20')}}
    Path(args.out).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))


if __name__=='__main__':main()
