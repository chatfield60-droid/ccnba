"""Validate model outputs and produce only public JSON files."""
import math
import sqlite3
import argparse,csv,json,os,sys,datetime,hashlib
from zoneinfo import ZoneInfo
from pathlib import Path
PUBLIC=['player','player_id','team','opponent','game','game_id','stat','line','line_type','pick','odds','book','model_mean','fair','p_display','ev','tier','reason','backup','direction','p_hit']
def rows(path):
    with open(path,newline='') as f:return list(csv.DictReader(f))
def numeric(x):
    try:return float(x)
    except:return None
def identifier(x):
    n=numeric(x)
    return int(n) if n is not None and n.is_integer() else None
def clean(row,fields):
    out={}
    for k in fields:
        if k in row and row[k] not in ('',None):out[k]=numeric(row[k]) if k in ('player_id','game_id','line','odds','model_mean','fair','p_display','ev','p_hit') else row[k]
    return out
def public_prediction(row):
    result = clean(row, PUBLIC)
    if row.get('stat') not in ('moneyline', 'spread', 'game_total', 'team_total') or not row.get('market_sides'):
        return result
    sides = {}
    allowed = ('HOME', 'AWAY') if row['stat'] in ('moneyline', 'spread') else ('OVER', 'UNDER')
    for side, quote in json.loads(row['market_sides']).items():
        if side not in allowed:
            continue
        values = {key: numeric(quote.get(key)) for key in ('odds', 'fair', 'p_display', 'ev')}
        if any(value is None or not math.isfinite(value) for value in values.values()):
            continue
        if values['ev'] < .15 and 0 < values['p_display'] < 1 and abs(values['odds']) >= 100:
            sides[side] = {**values, 'book': str(quote.get('book') or '')}
    if sides:
        result['market_sides'] = sides
    return result


def is_suggested_spread(row):
    odds = numeric(row.get("odds"))
    ev = numeric(row.get("ev"))
    return (row.get("stat") == "spread" and row.get("tier") == "suggested"
            and row.get("pick") in ("HOME", "AWAY") and not row.get("player_id")
            and odds is not None and math.isfinite(odds) and odds >= -250 and abs(odds) >= 100
            and ev is not None and 0 < ev < .15)


def open_pregame_games(game_db, date, now):
    with sqlite3.connect(game_db) as db:
        scheduled = db.execute(
            "SELECT game_id, datetime, postponed, status FROM games WHERE date=?", (date,)
        ).fetchall()
    open_games = set()
    for game_id, scheduled_at, postponed, status in scheduled:
        if not scheduled_at or postponed or str(status).lower().startswith("final"):
            continue
        try:
            tip = datetime.datetime.fromisoformat(scheduled_at.replace("Z", "+00:00"))
        except ValueError:
            continue
        if tip.tzinfo is not None and tip > now:
            open_games.add(game_id)
    return open_games


def preserve_pregame_rows(current, prior_path, game_ids, open_games):
    """Freeze published prices and projections at tipoff, including all player props."""
    previous = json.loads(prior_path.read_text()) if prior_path.exists() else []
    locked = game_ids - open_games
    return [row for row in previous if row["game_id"] in locked] + [
        row for row in current if row["game_id"] in open_games
    ]

def lock_suggested(current, prior_path):
    """Keep the original daily Suggested card and its posted prices."""
    if not prior_path.exists():
        return current
    previous = json.loads(prior_path.read_text())
    original = [row for row in previous if row.get('tier') == 'suggested']
    def key(row):
        return (row.get('game_id'), row.get('player_id'), row.get('stat'),
                row.get('line'), row.get('pick'))
    locked = {key(row) for row in original}
    remaining = []
    for row in current:
        if key(row) in locked:
            continue
        if row.get('tier') == 'suggested':
            row = {**row, 'tier': 'lean'}
        remaining.append(row)
    return original + remaining


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--date',required=True);ap.add_argument('--out',default='out');ap.add_argument('--publish',default='publish');ap.add_argument('--game-db');a=ap.parse_args()
    src=Path(a.out);pred=rows(src/f'predictions_{a.date}.csv');box=rows(src/f'box_{a.date}.csv');games=rows(src/f'games_{a.date}.csv')
    projected={(identifier(r.get('game_id')),identifier(r.get('player_id'))) for r in box}
    game_ids={identifier(r.get('game_id')) for r in games}
    for r in pred:
        if identifier(r.get('game_id')) not in game_ids:raise ValueError(f"Prediction has no projected game: {r.get('game_id')}")
        if r.get('player_id') and (identifier(r.get('game_id')),identifier(r.get('player_id'))) not in projected:
            raise ValueError(f"Player prediction is assigned to the wrong game: {r.get('player_id')} / {r.get('game_id')}")
    for r in pred:
        if r.get('pick') in ('OVER','HOME','YES') and r.get('over_book'):r['book']=r['over_book']
        if r.get('pick') in ('UNDER','AWAY','NO') and r.get('under_book'):r['book']=r['under_book']
        ev=numeric(r.get('ev'));raw=numeric(r.get('ev_calibrated_raw'))
        if ev is None or ev>=.15 or raw is not None and raw>=.15:raise ValueError('A 15% EV row reached predictions')
        chance=numeric(r.get('p_display'))
        if r.get("tier") == "suggested":
            if r.get("stat") == "spread":
                if not is_suggested_spread(r) or ev < .03 or r.get("directional") != "True":
                    raise ValueError("Invalid Suggested spread")
            elif (r.get("stat") in ("game_total", "team_total", "moneyline")
                  or not (ev >= .08 or ev >= .06 and chance is not None and chance >= .65)):
                raise ValueError("Invalid Suggested player prop")
    from collections import Counter
    suggested=[r for r in pred if r.get('tier')=='suggested' and r.get('stat')!='spread']
    identities=[(r.get('game_id'),r.get('player_id') or r.get('player')) for r in suggested]
    selections=[identity+(r.get('stat'),) for identity,r in zip(identities,suggested)]
    if len(selections)!=len(set(selections)):raise ValueError('Multiple suggested lines for the same player/stat')
    if any(n>2 for n in Counter(identities).values()):raise ValueError('More than two suggestions for one player/game')
    teams={}
    for r in box:
        if r.get('team_id'):teams[r['team_id']]=teams.get(r['team_id'],0)+(numeric(r.get('min')) or 0)*(numeric(r.get('p_active')) or 0)
    if any(not 236<=v<=246 for v in teams.values()):raise ValueError(f'Expected minutes outside range: {teams}')
    dest=Path(a.publish)/'slates'/a.date;dest.mkdir(parents=True,exist_ok=True)
    public = [public_prediction(r) for r in pred]
    player_rows = [{k:(numeric(v) if numeric(v) is not None else v) for k,v in r.items() if v!=''} for r in box]
    game_rows = [{k:(numeric(v) if numeric(v) is not None else v) for k,v in r.items() if v!=''} for r in games]
    if a.game_db:
        now = datetime.datetime.now(datetime.timezone.utc)
        open_games = open_pregame_games(a.game_db, a.date, now) & game_ids
        public = preserve_pregame_rows(public, dest/'predictions.json', game_ids, open_games)
        public = lock_suggested(public, dest/'predictions.json')
        player_rows = preserve_pregame_rows(player_rows, dest/'players.json', game_ids, open_games)
        game_rows = preserve_pregame_rows(game_rows, dest/'games.json', game_ids, open_games)
    spreads = [(r["game_id"], r["line"]) for r in public if is_suggested_spread(r)]
    if len(spreads) != len(set(spreads)):
        raise ValueError("Duplicate Suggested spread on the same game and handicap")
    predictions_json=json.dumps(public,allow_nan=False)
    (dest/'predictions.json').write_text(predictions_json)
    snapshot_id=hashlib.sha256(predictions_json.encode()).hexdigest()
    (dest/'players.json').write_text(json.dumps(player_rows, allow_nan=False))
    (dest/'games.json').write_text(json.dumps(game_rows, allow_nan=False))
    (dest/'meta.json').write_text(json.dumps({'date':a.date,'run_time_et':datetime.datetime.now(ZoneInfo('America/New_York')).isoformat(),'model_version':'v2.2-rotation-v1','snapshot_id':snapshot_id,'odds_source':os.environ.get('NBA_ODDS_SOURCE','BALLDONTLIE'),'counts':{t:sum(r.get('tier')==t for r in public) for t in ('suggested','lean','pass')}}))
    print(dest)
if __name__=='__main__':main()
