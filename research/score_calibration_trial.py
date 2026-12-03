"""Compare privately archived calibration trials after the games reach final status."""
import argparse
import csv
import io
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
from grade import STATS, settle_player


def evaluate(raw, boxes):
    bands = {}
    for row in csv.DictReader(io.StringIO(raw)):
        if row['tier'] != 'suggested' or row['stat'] not in STATS:
            continue
        box = boxes.get((int(float(row['game_id'])), int(float(row['player_id']))))
        if box is None or float(box['min'] or 0) <= 0:
            continue
        columns = STATS[row['stat']]
        if isinstance(columns, str):
            columns = (columns,)
        actual = sum(float(box[column] or 0) for column in columns)
        result = settle_player(actual, float(row['line']), row['pick'])
        if result == 'push':
            continue
        odds, ev = float(row['odds']), float(row['ev'])
        stake = abs(odds) / 100 if odds < 0 else 1
        win = int(result == 'win')
        payout = 1 if odds < 0 else odds / 100
        profit = payout if win else -stake
        band = next((f'{lo}–<{hi}%' for lo, hi in
                     [(6, 8), (8, 10), (10, 12), (12, 14), (14, 15)]
                     if lo / 100 <= ev < hi / 100), 'other')
        for label in ('all', band):
            bucket = bands.setdefault(label, dict(settled=0, wins=0, risk=0, profit=0, expected=0))
            bucket['settled'] += 1
            bucket['wins'] += win
            bucket['risk'] += stake
            bucket['profit'] += profit
            bucket['expected'] += stake * ev
    return {
        label: {**bucket, 'roi': bucket['profit'] / bucket['risk'],
                'expected_roi': bucket['expected'] / bucket['risk']}
        for label, bucket in bands.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--db', type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.archive.read_text())
    if not data.get('calibration_trials'):
        parser.error('Archive has no calibration candidates')
    with sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        games = db.execute('SELECT game_id, status FROM games WHERE date=? AND postponed=0',
                           (data['date'],)).fetchall()
        if not games or any(not (game['status'] or '').lower().startswith('final') for game in games):
            parser.error('All non-postponed games must be final before scoring the trial')
        boxes = {(row['game_id'], row['player_id']): row for row in db.execute(
            'SELECT * FROM player_stats WHERE date=?', (data['date'],))}
    if any(not any(gid == game['game_id'] for gid, _ in boxes) for game in games):
        parser.error('Missing final box scores')
    cohorts = {'baseline': data['predictions_csv'], **data['calibration_trials']}
    print(json.dumps({'date': data['date'], 'snapshot_id': data['public_snapshot_id'],
                      'variants': {name: evaluate(raw, boxes) for name, raw in cohorts.items()}},
                     indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
