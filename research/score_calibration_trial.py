"""Compare privately archived calibration trials after the games reach final status."""
import argparse
import csv
import io
import json
import math
from collections import defaultdict
from datetime import datetime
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



def evaluate_longshots(raw, boxes):
    return evaluate_longshot_rows(csv.DictReader(io.StringIO(raw)), boxes)


def evaluate_longshot_rows(rows, boxes):
    groups = defaultdict(list)
    for row in rows:
        if row["pick"] != "YES" or row["stat"] not in STATS or not row["odds"]:
            continue
        if not 400 <= float(row["odds"]) < 600:
            continue
        game_player = int(float(row["game_id"])), int(float(row["player_id"]))
        groups[game_player].append(row)
    losses = []
    wins, defeats, profit = 0, 0, 0.0
    for game_player, rows in groups.items():
        box = boxes.get(game_player)
        if box is None or float(box["min"] or 0) <= 0:
            continue
        scored = []
        for row in rows:
            columns = STATS[row["stat"]]
            if isinstance(columns, str):
                columns = (columns,)
            actual = sum(float(box[column] or 0) for column in columns)
            won = settle_player(actual, float(row["line"]), "YES") == "win"
            odds = float(row["odds"])
            probability = float(row["p_display"])
            likelihood = probability if won else 1 - probability
            scored.append((float(row["ev"]), odds, won, -math.log(max(likelihood, 1e-9))))
        losses.append(sum(item[3] for item in scored) / len(scored))
        eligible = [item for item in scored if .08 <= item[0] < .15]
        if eligible:
            _, odds, won, _ = max(eligible, key=lambda item: item[0])
            wins += int(won)
            defeats += int(not won)
            profit += odds / 100 if won else -1
    settled = wins + defeats
    return dict(player_games=len(losses), log_loss=sum(losses) / len(losses) if losses else None,
                selected_wins=wins, selected_losses=defeats, selected_units=profit,
                selected_roi=profit / settled if settled else None)



def evaluate_grab_go(baseline, trial, boxes):
    """Compare the same pregame quotes, one per affected player-game and stat."""
    def key(row):
        return tuple(row[k] for k in ("game_id", "player_id", "stat", "line", "pick", "odds", "book"))

    candidates = {key(r): r for r in trial
                  if r["stat"] in ("rebounds", "assists") and "Grab & Go:" in r["backup"]}
    selected = {}
    for row in baseline:
        key_row = key(row)
        if key_row in candidates:
            group = key_row[:3]
            if group not in selected or float(row["ev"]) > float(selected[group]["ev"]):
                selected[group] = row
    output = {}
    for (gid, pid, stat), row in selected.items():
        box = boxes.get((int(float(gid)), int(float(pid))))
        if box is None or not float(box["min"] or 0):
            continue
        actual = float(box[STATS[stat]] or 0)
        result = settle_player(actual, float(row["line"]), row["pick"])
        bucket = output.setdefault(stat, {"player_games": 0, "graded_quotes": 0,
                                           "baseline_mae": 0., "trial_mae": 0.,
                                           "baseline_brier": 0., "trial_brier": 0.})
        bucket["player_games"] += 1
        if result in ("win", "loss"):
            bucket["graded_quotes"] += 1
        for label, prediction in (("baseline", row), ("trial", candidates[key(row)])):
            bucket[f"{label}_mae"] += abs(float(prediction["model_mean"]) - actual)
            if result in ("win", "loss"):
                bucket[f"{label}_brier"] += (float(prediction["p_display"]) - (result == "win")) ** 2
    for bucket in output.values():
        for label in ("baseline", "trial"):
            bucket[f"{label}_mae"] /= bucket["player_games"]
            n = bucket["graded_quotes"]
            bucket[f"{label}_brier"] = bucket[f"{label}_brier"] / n if n else None
    return output

def score_slate(paths, db_path, output):
    versions = [json.loads(path.read_text()) for path in paths]
    versions = [v for v in versions if "longshot_market_blend" in v.get("calibration_trials", {})]
    if not versions:
        return
    day = versions[0]["date"]
    if any(v["date"] != day for v in versions):
        raise ValueError("Forecasts must belong to the same slate date")
    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        games = db.execute(
            "SELECT game_id, status, datetime FROM games WHERE date=? AND postponed=0", (day,)
        ).fetchall()
        boxes = {(r["game_id"], r["player_id"]): r for r in db.execute(
            "SELECT * FROM player_stats WHERE date=?", (day,)
        )}
    if not games or any(not (g["status"] or "").lower().startswith("final") for g in games):
        print(f"Longshot trial waiting for final games on {day}")
        return

    by_game = {}
    for version in sorted(versions, key=lambda v: v["created_at_utc"]):
        published = datetime.fromisoformat(version["created_at_utc"].replace("Z", "+00:00"))
        baseline = list(csv.DictReader(io.StringIO(version["predictions_csv"])))
        candidate = list(csv.DictReader(io.StringIO(version["calibration_trials"]["longshot_market_blend"])))
        role_trial = list(csv.DictReader(io.StringIO(version["calibration_trials"].get("grab_go_roles", ""))))
        present = {int(float(row["game_id"])) for row in baseline}
        for game in games:
            gid = game["game_id"]
            if gid not in present or not game["datetime"]:
                continue
            tip = datetime.fromisoformat(game["datetime"].replace("Z", "+00:00"))
            if tip.tzinfo is not None and published < tip:
                by_game[gid] = version["public_snapshot_id"], {
                    "baseline": [r for r in baseline if int(float(r["game_id"])) == gid],
                    "grab_go_roles": [r for r in role_trial if int(float(r["game_id"])) == gid],
                    "longshot_market_blend": [r for r in candidate if int(float(r["game_id"])) == gid],
                }
    if set(by_game) - {gid for gid, _ in boxes}:
        print(f"Longshot trial waiting for complete box scores on {day}")
        return
    summary = {
        "date": day,
        "snapshot_ids_by_game": {gid: info[0] for gid, info in by_game.items()},
        "variants": {
            name: evaluate_longshot_rows(
                (r for _, variants in by_game.values() for r in variants[name]), boxes
            )
            for name in ("baseline", "longshot_market_blend")
        },
    }
    summary["grab_go_roles"] = evaluate_grab_go(
        (r for _, variants in by_game.values() for r in variants["baseline"]),
        (r for _, variants in by_game.values() for r in variants["grab_go_roles"]), boxes,
    )
    result = json.dumps(summary, indent=2, allow_nan=False)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(result)
    else:
        print(result)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, nargs="+")
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--output', type=Path, help='Score the latest eligible archive per game and save privately')
    args = parser.parse_args()
    if len(args.archive) > 1 or args.output:
        return score_slate(args.archive, args.db, args.output)
    data = json.loads(args.archive[0].read_text())
    if not data.get('calibration_trials'):
        parser.error('Archive has no calibration candidates')
    with sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        games = db.execute('SELECT game_id, status, datetime FROM games WHERE date=? AND postponed=0',
                           (data['date'],)).fetchall()
        if not games or any(not (game['status'] or '').lower().startswith('final') for game in games):
            parser.error('All non-postponed games must be final before scoring the trial')
        boxes = {(row['game_id'], row['player_id']): row for row in db.execute(
            'SELECT * FROM player_stats WHERE date=?', (data['date'],))}
    if any(not any(gid == game['game_id'] for gid, _ in boxes) for game in games):
        parser.error('Missing final box scores')
    created = datetime.fromisoformat(data["created_at_utc"].replace("Z", "+00:00"))
    pregame = set()
    for game in games:
        if game["datetime"]:
            tip = datetime.fromisoformat(game["datetime"].replace("Z", "+00:00"))
            if tip.tzinfo is not None and created < tip:
                pregame.add(game["game_id"])
    pregame_boxes = {key: box for key, box in boxes.items() if key[0] in pregame}
    cohorts = {'baseline': data['predictions_csv'], **data['calibration_trials']}
    print(json.dumps({'date': data['date'], 'snapshot_id': data['public_snapshot_id'],
                      'variants': {name: evaluate(raw, boxes) for name, raw in cohorts.items()},
                      'longshot_400_to_599': {name: evaluate_longshots(cohorts[name], pregame_boxes)
                                             for name in ('baseline', 'longshot_market_blend')
                                             if name in cohorts}},
                     indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
