"""Append yesterday's settled player props to public result history."""
import argparse,csv,json,sqlite3,subprocess,hashlib
from pathlib import Path
from spread_close import attach_spread_closes
STATS={'points':'pts','rebounds':'reb','assists':'ast','threes':'fg3m','steals':'stl','blocks':'blk','points_rebounds':('pts','reb'),'points_assists':('pts','ast'),'rebounds_assists':('reb','ast'),'points_rebounds_assists':('pts','reb','ast')}
def settle_player(actual,line,side):
 if side=='YES':return 'win' if actual>=line else 'loss'
 if side=='NO':return 'win' if actual<line else 'loss'
 return 'push' if actual==line else 'win' if (actual>line)==(side=='OVER') else 'loss'

def refresh_pending_spreads(history, db):
 for row in history:
  if row['stat'] != 'spread' or row['result'] != 'pending':
   continue
  game = db.execute('SELECT status, postponed, home_score, visitor_score FROM games WHERE game_id=?',
                    (row['game_id'],)).fetchone()
  if game is None:
   continue
  if game['postponed']:
   row.update(result='void', units=0)
  elif ((game['status'] or '').lower().startswith('final')
        and game['home_score'] is not None and game['visitor_score'] is not None):
   margin = game['home_score'] - game['visitor_score']
   delta = margin + row['line']
   won = (delta > 0) == (row['pick'] == 'HOME')
   odds = row['odds']
   if not delta:
    row.update(actual=margin, result='push', units=0)
   elif won:
    row.update(actual=margin, result='win', units=1 if odds < 0 else odds / 100)
   else:
    row.update(actual=margin, result='loss', units=odds / 100 if odds < 0 else -1)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--date',required=True);a=ap.parse_args();path=Path('publish/slates')/a.date/'predictions.json'
 dest=Path('publish/results/history.json');dest.parent.mkdir(parents=True,exist_ok=True)
 history=json.loads(dest.read_text()) if dest.exists() else []
 if not path.exists():
  if dest.exists():
   with sqlite3.connect('bdl_nba.sqlite') as db:
    db.row_factory=sqlite3.Row
    refresh_pending_spreads(history, db)
   attach_spread_closes(history, a.date)
   dest.write_text(json.dumps(history))
  return
 predictions_json=path.read_text();picks=json.loads(predictions_json);snapshot_id=hashlib.sha256(predictions_json.encode()).hexdigest()
 db=sqlite3.connect('bdl_nba.sqlite');db.row_factory=sqlite3.Row
 previous_closes = {
  (r['game_id'], r['line'], r['pick'], r['odds']): {
   k: r[k] for k in ('close_book', 'close_line', 'close_odds', 'close_points')
  }
  for r in history if r.get('snapshot_id') == snapshot_id and r.get('close_line') is not None
 }
 history=[x for x in history if str(x.get('date'))!=a.date]
 seen=set()
 for p in picks:
  key=(a.date,str(p.get('player_id') or p.get('game_id')),str(p.get('stat')),str(p.get('line')))
  if key in seen:continue
  stat=STATS.get(p.get('stat'));actual=None;result='void';units=0.0
  if stat and p.get('player_id'):
   box=db.execute('select * from player_stats where date=? and player_id=?',(a.date,int(p['player_id']))).fetchone()
   if box and float(box['min'] or 0)>0:
    actual=sum(float(box[k] or 0) for k in (stat if isinstance(stat,tuple) else (stat,)))
    side=p.get('pick');line=float(p.get('line') or 0);result=settle_player(actual,line,side)
    price=float(p.get('odds') or 0);risk=abs(price)/100 if price<0 else 1
    units=(1 if price<0 else price/100) if result=='win' else -risk if result=='loss' else 0
  if not stat and p.get('game_id'):
   g=db.execute('select * from games where game_id=?',(int(p['game_id']),)).fetchone()
   if g and p['stat']=='spread' and p['tier']=='suggested' and not (g['status'] or '').lower().startswith('final'):
    result='void' if g['postponed'] else 'pending'
   elif g and g['home_score'] is not None and g['visitor_score'] is not None:
    home=float(g['home_score']);away=float(g['visitor_score']);market=p.get('stat');line=float(p.get('line') or 0);side=p.get('pick')
    if market=='game_total':actual=home+away;delta=actual-line;win=(delta>0)==(side=='OVER')
    elif market=='spread':actual=home-away;delta=actual+line;win=(delta>0)==(side=='HOME')
    elif market=='moneyline':actual=home-away;delta=actual;win=(delta>0)==(side=='HOME')
    else:delta=None
    if delta is not None:
     result='push' if delta==0 else 'win' if win else 'loss'
     price=float(p.get('odds') or 0);risk=abs(price)/100 if price<0 else 1
     units=(1 if price<0 else price/100) if result=='win' else -risk if result=='loss' else 0
  history.append({**{k:p.get(k) for k in ('player','player_id','game','game_id','stat','line','pick','odds','book','ev','tier')},'date':a.date,'snapshot_id':snapshot_id,'actual':actual,'result':result,'units':round(units,3)})
  if p['stat'] == 'spread':
   history[-1].update(previous_closes.get((p['game_id'], p['line'], p['pick'], p['odds']), {}))
  seen.add(key)
 refresh_pending_spreads(history, db)
 attach_spread_closes(history, a.date)
 dest.write_text(json.dumps(history))
if __name__=='__main__':main()
