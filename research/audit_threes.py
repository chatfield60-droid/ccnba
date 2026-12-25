"""Chronological, one main paired threes line per player/game audit.

Consumes private archived pregame model forecasts and an authorized box-score DB.
Outputs aggregate metrics only; archives and database should remain private.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime
import glob
import io
import json
import math
from pathlib import Path
import sqlite3


def prob(value):
    try:
        n = float(value)
        return n if 0 < n < 1 else None
    except (TypeError, ValueError):
        return None


def logit(p):
    p = min(.999999, max(.000001, p))
    return math.log(p / (1 - p))


def blend(model, market, weight):
    return 1 / (1 + math.exp(-(logit(market) + weight * (logit(model) - logit(market)))))


def score(rows, weight):
    if not rows:
        return None
    ps = [blend(r['model'], r['market'], weight) for r in rows]
    return {'n': len(rows), 'log_loss': round(sum(-(r['hit']*math.log(p)+(1-r['hit'])*math.log(1-p)) for r,p in zip(rows,ps))/len(rows), 5),
            'brier': round(sum((p-r['hit'])**2 for r,p in zip(rows,ps))/len(rows), 5),
            'actual_over': round(sum(r['hit'] for r in rows)/len(rows), 4),
            'mean_probability': round(sum(ps)/len(ps), 4)}


def poisson_over(mean, line):
    term = math.exp(-mean)
    cumulative = term
    for i in range(1, math.floor(line) + 1):
        term *= mean / i
        cumulative += term
    return min(.999999, max(.000001, 1-cumulative))


def attempt_adjust(row, strength):
    """Proxy only: adjust model odds by a Poisson mean change, not a simulation replay."""
    if strength == 0:
        return row['model']
    factor = min(1.2, max(.8, row['attempt_ratio'] ** strength))
    old = poisson_over(max(.01,row['mean']), row['line'])
    new = poisson_over(max(.01,row['mean'] * factor), row['line'])
    odds = logit(row['model']) + logit(new) - logit(old)
    return 1/(1+math.exp(-max(-20,min(20,odds))))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--archives', required=True); ap.add_argument('--db', required=True); ap.add_argument('--out', required=True); args = ap.parse_args()
    db = sqlite3.connect(args.db); db.row_factory = sqlite3.Row
    games = {r['game_id']: r for r in db.execute('SELECT * FROM games')}
    boxes = {(r['game_id'], r['player_id']): r for r in db.execute("SELECT * FROM player_stats WHERE date >= '2026-12-03'")}
    candidates = []
    for path in glob.glob(str(Path(args.archives) / '2026-12-*.json')):
        data = json.loads(Path(path).read_text()); stamp = data.get('published_at_utc')
        if not stamp or not data.get('predictions_csv'): continue
        try: when = datetime.fromisoformat(stamp.replace('Z','+00:00'))
        except ValueError: continue
        if not when.tzinfo: continue
        for row in csv.DictReader(io.StringIO(data['predictions_csv'])):
            if row.get('stat') != 'threes' or row.get('line_type') != 'most_quoted': continue
            try:
                gid, pid, line = int(float(row['game_id'])), int(float(row['player_id'])), float(row['line'])
                game, box = games[gid], boxes[(gid,pid)]
                tip = datetime.fromisoformat(game['datetime'].replace('Z','+00:00'))
                model, market = prob(row.get('p_model_nv')), prob(row.get('mkt_nv'))
                over_odds, under_odds = float(row['over_odds']), float(row['under_odds'])
                actual = float(box['fg3m']); minutes = float(box['min'] or 0)
                attempts = float(box['fg3a'] or 0); mean = float(row['model_mean'])
                quotes = float(row.get('quote_count') or 0)
            except (KeyError, ValueError, TypeError, AttributeError): continue
            if not tip.tzinfo or when >= tip or game['date'] != data.get('date') or not str(game['status'] or '').lower().startswith('final') or minutes <= 0 or line % 1 != .5 or model is None or market is None or not math.isfinite(over_odds) or not math.isfinite(under_odds) or abs(over_odds) < 100 or abs(under_odds) < 100: continue
            candidates.append(dict(date=game['date'],gid=gid,pid=pid,line=line,model=model,market=market,mean=mean,actual=actual,attempts=attempts,minutes=minutes,hit=int(actual>line),stamp=when,quotes=quotes))
    # Select earliest published snapshot per game, then one most-liquid market
    # closest to 50% per player. No result is used to select a line.
    first = {}
    for row in candidates:
        first[row['gid']] = min(row['stamp'], first.get(row['gid'],row['stamp']))
    selected = {}
    for row in candidates:
        if row['stamp'] != first[row['gid']]: continue
        key = (row['gid'], row['pid'])
        rank = (-row['quotes'], abs(row['market']-.5), row['line'])
        if key not in selected or rank < selected[key][0]: selected[key] = (rank,row)
    rows = [v[1] for v in selected.values()]
    history = {}
    for b in db.execute("SELECT player_id,date,min,fg3a FROM player_stats WHERE date < '2026-12-24' ORDER BY date"):
        try:
            minutes = float(b['min'] or 0); attempts = float(b['fg3a'] or 0)
            if minutes > 0: history.setdefault(b['player_id'],[]).append((b['date'],minutes,attempts))
        except (ValueError, TypeError): pass
    for row in rows:
        past = [b for b in history.get(row['pid'],[]) if b[0] < row['date']][-20:]
        if len(past) < 10: continue
        recent = past[-5:]
        base_rate = sum(b[2] for b in past)/sum(b[1] for b in past)
        if base_rate > 0:
            row['attempt_ratio'] = (sum(b[2] for b in recent)/sum(b[1] for b in recent))/base_rate
    train = [x for x in rows if x['date'] <= '2026-12-15']; valid = [x for x in rows if x['date'] >= '2026-12-16']
    weights = (0,.1,.2,.3,.414,.5,.75,1)
    training = {str(w):score(train,w) for w in weights}; chosen = min(weights,key=lambda w:training[str(w)]['log_loss']) if train else None
    def summary(x):
        n=len(x)
        return {'observations':n,'dates':dict(sorted(Counter(r['date'] for r in x).items())),
                'mean_projection':round(sum(r['mean'] for r in x)/n,3) if n else None,
                'mean_actual_makes':round(sum(r['actual'] for r in x)/n,3) if n else None,
                'mean_actual_attempts':round(sum(r['attempts'] for r in x)/n,3) if n else None,
                'mean_actual_minutes':round(sum(r['minutes'] for r in x)/n,3) if n else None}
    report={'method':'Earliest pre-tip archive per game; one most-quoted paired half-point main line per player/game; weight selected on Dec 3–15 and tested on Dec 16–23. Results include only available final box scores. No model refit or attempt projection replay.',
            'train':summary(train),'validation':summary(valid),'training_grid':training,'chosen_weight':chosen,
            'validation_grid':{str(w):score(valid,w) for w in weights}}
    def proxy_score(xs, strength):
        adjusted = [{**r,'model':attempt_adjust(r,strength)} for r in xs]
        return score(adjusted,.414)
    pt = [r for r in train if 'attempt_ratio' in r]; pv = [r for r in valid if 'attempt_ratio' in r]
    strengths = (0,.25,.5,.75)
    grid = {str(k):proxy_score(pt,k) for k in strengths}
    best = min(strengths,key=lambda k:grid[str(k)]['log_loss']) if pt else None
    report['recent_attempt_proxy']={'method':'Prior five versus prior 20 games attempts per minute, with at least ten prior games; only games strictly before target date. Approximate raw probability shift uses a Poisson tail and is not a rerun of the simulator. No true forecasted attempts were archived.',
                                    'train_grid':grid,'chosen_strength':best,
                                    'validation_grid':{str(k):proxy_score(pv,k) for k in strengths}}
    Path(args.out).write_text(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))

if __name__ == '__main__': main()
