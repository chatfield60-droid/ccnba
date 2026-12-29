"""Replay archived longshot quotes against final boxes, without future information.

Archives and the database stay private. Select the earliest archived pre-tip
forecast for each game, then evaluate a fixed counterfactual: ignoring only the
50% directional gate. This is a quote study, not an official picks replay.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import io
import json
import math
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'pipeline'), str(ROOT / 'model')]
from grade import STATS, settle, units_for
from bdlbox.longshots import adjust_probability, fit_offsets


def parse_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def load_rows(archives, database):
    with sqlite3.connect(f'file:{database}?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        games = {r['game_id']: dict(r) for r in db.execute('select * from games')}
        boxes = {(r['game_id'], r['player_id']): dict(r) for r in db.execute('select * from player_stats')}
    box_games = {gid for gid, _ in boxes}
    versions = defaultdict(list)
    for path in Path(archives).glob('*.json'):
        data = json.loads(path.read_text())
        when = parse_time(data['created_at_utc'])
        for row in csv.DictReader(io.StringIO(data['predictions_csv'])):
            if not row.get('player_id') or not row.get('game_id') or not row.get('odds'):
                continue
            gid = int(float(row['game_id']))
            game = games.get(gid)
            if not game or not game['datetime'] or not game['status'].lower().startswith('final'):
                continue
            if when >= parse_time(game['datetime']):
                continue
            versions[data['date'], gid].append((when, data.get('public_snapshot_id'), row))
    rows, coverage = [], Counter()
    for (day, gid), group in versions.items():
        first = min(when for when, _, _ in group)
        for when, snapshot, row in group:
            if when != first:
                continue
            try:
                price = float(row['odds'])
                if price < 400 or not row.get('p_display') or not row.get('ev_calibrated_raw'):
                    continue
                stat, side = row['stat'], row['pick']
                if stat not in (*STATS, 'double_double', 'triple_double'):
                    continue
                pid = int(float(row['player_id']))
                box = boxes.get((gid, pid))
                available = gid in box_games
                _, result = settle({'player_id': pid, 'stat': stat, 'pick': side,
                                    'line': float(row['line'])}, games[gid], box, available)
                if result not in ('win', 'loss'):
                    coverage[result] += 1
                    continue
                # Recover the unclipped calibrated probability; displayed EV is
                # compressed above the display knee. Over-cap rows are absent.
                p = (1 + float(row['ev_calibrated_raw'])) / (1 + price / 100)
                if not 0 < p < 1:
                    coverage['invalid_probability'] += 1
                    continue
                rows.append(dict(row, date=day, player_id=pid, game_id=gid,
                                 odds=price, result=result, p_display=p,
                                 snapshot_id=snapshot, units=units_for(price, result)))
            except (ValueError, KeyError, TypeError):
                coverage['invalid_row'] += 1
    return rows, coverage, len(versions)


def describe(rows):
    counts = Counter(r['result'] for r in rows)
    profit = sum(r['units'] for r in rows)
    return dict(n=len(rows), wins=counts['win'], losses=counts['loss'],
                units=round(profit, 2), roi=round(profit / len(rows), 4) if rows else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archives', required=True)
    parser.add_argument('--database', required=True)
    parser.add_argument('--test-start', default='2026-12-20')
    parser.add_argument('--selection-json', help='Write research selections locally for exact-match CLV audit')
    args = parser.parse_args()
    rows, coverage, games = load_rows(args.archives, args.database)
    by_player = defaultdict(list)
    for r in rows:
        if 400 <= r['odds'] < 600:
            by_player[r['date'], r['game_id'], r['player_id']].append(r)
    decisions = {'direction_only_all': [], 'direction_only_8_15': [],
                 'stat_offsets_8_15': [], 'live': []}
    metric = {name: {'loss': 0., 'brier': 0., 'games': 0} for name in ('baseline', 'stat_offsets')}
    bystat = defaultdict(list)
    offsets_by_day = {}
    for (day, gid, pid), quotes in sorted(by_player.items()):
        if day < args.test_start:
            continue
        if day not in offsets_by_day:
            prior = [r for r in rows if r['date'] < day and 400 <= r['odds'] < 600]
            offsets_by_day[day] = fit_offsets(prior) if prior else {'all': 0.}
        offsets = offsets_by_day[day]
        for label in metric:
            errors, briers = [], []
            for r in quotes:
                p = r['p_display']
                if label == 'stat_offsets':
                    p = adjust_probability(p, offsets.get(r['stat'], offsets['all']))
                y = int(r['result'] == 'win')
                errors.append(-math.log(max(p if y else 1-p, 1e-12)))
                briers.append((p-y)**2)
            metric[label]['loss'] += sum(errors)/len(errors)
            metric[label]['brier'] += sum(briers)/len(briers)
            metric[label]['games'] += 1
        for label in decisions:
            eligible = []
            for r in quotes:
                ev = float(r['ev_calibrated_raw'])
                reason = r.get('reason', '')
                direction_only = (r['tier'] == 'pass' and reason.startswith('value is on ')
                                  and all(s in ('no edge after calibration',) for s in reason.split('; ')[1:]))
                if label == 'live':
                    ok = r['tier'] in ('lean', 'suggested') and ev > 0
                elif label == 'stat_offsets_8_15':
                    p = adjust_probability(r['p_display'], offsets.get(r['stat'], offsets['all']))
                    ev = p * (1 + r['odds'] / 100) - 1
                    ok = direction_only and .08 <= ev < .15
                else:
                    ok = direction_only and (ev > 0 if label.endswith('all') else .08 <= ev < .15)
                if ok:
                    eligible.append((ev, r))
            if eligible:
                _, chosen = max(eligible, key=lambda pair: pair[0])
                decisions[label].append(chosen)
                if label == 'direction_only_8_15':
                    bystat[chosen['stat']].append(chosen)
    for value in metric.values():
        n=value.pop('games')
        value.update(player_games=n, log_loss=value.pop('loss')/n if n else None,
                     brier=value.pop('brier')/n if n else None)
    train = [r for r in rows if r['date'] < args.test_start and 400 <= r['odds'] < 600]
    test = [r for r in rows if r['date'] >= args.test_start and 400 <= r['odds'] < 600]
    stat_groups = defaultdict(list)
    for r in rows:
        if r['date'] < args.test_start:
            continue
        band = '400-599' if r['odds'] < 600 else '600+'
        stat_groups[r['stat'], band, r['date'], r['game_id'], r['player_id']].append(r)
    stat_values = defaultdict(list)
    for (stat, band, _, _, _), quotes in stat_groups.items():
        stat_values[stat, band].append((sum(r['p_display'] for r in quotes)/len(quotes),
                                        sum(r['result']=='win' for r in quotes)/len(quotes)))
    stat_calibration = {f'{stat} {band}': dict(player_games=len(values),
        predicted=sum(p for p, _ in values)/len(values), observed=sum(y for _, y in values)/len(values))
        for (stat, band), values in sorted(stat_values.items())}
    if args.selection_json:
        Path(args.selection_json).write_text(json.dumps(decisions))
    print(json.dumps(dict(dates=sorted({r['date'] for r in rows}), pretip_games=games,
        coverage=coverage, train_quotes=len(train), test_quotes=len(test),
        test_player_games=len(by_player.keys() & {k for k in by_player if k[0]>=args.test_start}),
        all_longshot_prices=len(rows), reasons=Counter(r['reason'] for r in test).most_common(8),
        price_bands=Counter('400-599' if r['odds']<600 else '600+' for r in rows),
        metrics=metric, stat_calibration=stat_calibration,
        counterfactual={k:describe(v) for k,v in decisions.items()},
        counterfactual_by_stat={k:describe(v) for k,v in bystat.items()}),indent=2))


if __name__ == '__main__':
    main()
