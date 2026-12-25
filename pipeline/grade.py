"""Settle published pregame lines against final box scores."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

from pregame import pregame_predictions
from spread_close import attach_spread_closes
from prop_close import attach_prop_snapshot_clv

STATS = {
    "points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m",
    "steals": "stl", "blocks": "blk", "steals_blocks": ("stl", "blk"),
    "blocks_steals": ("stl", "blk"), "points_rebounds": ("pts", "reb"),
    "points_assists": ("pts", "ast"), "rebounds_assists": ("reb", "ast"),
    "points_rebounds_assists": ("pts", "reb", "ast"),
}


def settle_player(actual, line, side):
    if side == "YES":
        return "win" if actual >= line else "loss"
    if side == "NO":
        return "win" if actual < line else "loss"
    if actual == line:
        return "push"
    return "win" if (actual > line) == (side == "OVER") else "loss"


def settle(row, game, box, box_available):
    if game["postponed"]:
        return None, "void"
    if not (game["status"] or "").lower().startswith("final"):
        return None, "pending"
    stat, side, line = row["stat"], row["pick"], row.get("line") or 0
    if row.get("player_id") and stat in (*STATS, "double_double", "triple_double"):
        if not box_available:
            return None, "pending"
        if box is None or not float(box["min"] or 0):
            return None, "void"
        if stat in ("double_double", "triple_double"):
            categories = sum(float(box[column] or 0) >= 10 for column in ("pts", "reb", "ast", "stl", "blk"))
            actual = float(categories >= (2 if stat == "double_double" else 3))
        else:
            columns = STATS[stat]
            columns = (columns,) if isinstance(columns, str) else columns
            actual = sum(float(box[column] or 0) for column in columns)
        return actual, settle_player(actual, line, side)
    if game["home_score"] is None or game["visitor_score"] is None:
        return None, "pending"
    home, away = game["home_score"], game["visitor_score"]
    if stat == "game_total":
        return home + away, settle_player(home + away, line, side)
    if stat not in ("spread", "moneyline"):
        return None, "void"
    actual = home - away
    delta = actual + line if stat == "spread" else actual
    return actual, "push" if delta == 0 else "win" if (delta > 0) == (side == "HOME") else "loss"


def units_for(odds, result):
    if result == "win":
        return 1 if odds < 0 else odds / 100
    if result == "loss":
        return odds / 100 if odds < 0 else -1
    return 0


def identity(row):
    return (row.get("game_id"), row.get("player_id"), row["stat"], row.get("line"),
            row["pick"], row["odds"], row.get("snapshot_id"))


def missing_final_boxes(games, selected_games, available):
    ids = sorted(gid for gid in selected_games - available
                 if not games[gid]["postponed"]
                 and (games[gid]["status"] or "").lower().startswith("final"))
    if not ids:
        return {}
    from bdlbox.client import BDLClient
    from bdlbox.config import Settings
    from bdlbox.store import flatten_stat

    client = BDLClient(Settings())
    boxes = {}
    for offset in range(0, len(ids), 20):
        batch = set(ids[offset:offset + 20])
        for raw in client.paginate("/v1/stats", {"game_ids[]": sorted(batch)}):
            box = flatten_stat(raw)
            if box["game_id"] in batch:
                boxes[box["game_id"], box["player_id"]] = box
    print(f"Collected final player box scores for {len({gid for gid, _ in boxes})}/{len(ids)} missing games")
    return boxes


def grade_day(db, history, day, sync_missing_boxes=False):
    games = {r["game_id"]: r for r in db.execute("SELECT * FROM games WHERE date=?", (day,))}
    picks = pregame_predictions(day, games)
    if not picks:
        print(f"No verifiable pregame picks for {day}")
        return history
    boxes = {(r["game_id"], r["player_id"]): r for r in db.execute(
        "SELECT * FROM player_stats WHERE date=?", (day,)
    )}
    selected_games = {int(p["game_id"]) for p in picks}
    available = {gid for gid, _ in boxes}
    if sync_missing_boxes:
        boxes.update(missing_final_boxes(games, selected_games, available))
        available = {gid for gid, _ in boxes}
    previous = {identity(r): r for r in history if r["date"] == day and r.get("close_line") is not None}
    results = [r for r in history if r["date"] != day
               or (r.get("posted_at") and r.get("game_id") not in selected_games)]
    fresh, seen = [], set()
    for p in picks:
        key = (p["game_id"], p.get("player_id"), p["stat"], p.get("line"))
        if key in seen:
            continue
        seen.add(key)
        gid = p["game_id"]
        actual, result = settle(p, games[gid], boxes.get((gid, p.get("player_id"))), gid in available)
        row = {k: p.get(k) for k in (
            "player", "player_id", "game", "game_id", "stat", "line", "pick", "odds", "book", "ev", "tier",
            "snapshot_id", "posted_at",
        )}
        if identity(row) in previous:
            row.update({k: v for k, v in previous[identity(row)].items() if k.startswith("close_")})
        row.update(date=day, actual=actual, result=result, units=round(units_for(p["odds"], result), 3))
        fresh.append(row)

    for stat, rows in (
        ("Suggested", [r for r in fresh if r["tier"] == "suggested"]),
        ("Suggested spreads", [r for r in fresh if r["tier"] == "suggested" and r["stat"] == "spread"]),
        ("Suggested longshots", [r for r in fresh if r["tier"] == "suggested" and r["player_id"] and r["odds"] >= 400]),
        ("Leans", [r for r in fresh if r["tier"] == "lean"]),
    ):
        risk = sum(max(1, -r["odds"] / 100) for r in rows if r["result"] in ("win", "loss"))
        net = sum(r["units"] for r in rows)
        print(f"{day} {stat}: {dict(Counter(r['result'] for r in rows))}, net {net:+.2f}u, risk {risk:.2f}u")
    return results + fresh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True)
    parser.add_argument("--sync-missing-boxes", action="store_true")
    args = parser.parse_args()
    dest = Path("publish/results/history.json")
    history = json.loads(dest.read_text()) if dest.exists() else []
    with sqlite3.connect("bdl_nba.sqlite") as db:
        db.row_factory = sqlite3.Row
        history = grade_day(db, history, args.date, sync_missing_boxes=args.sync_missing_boxes)
        games = {r['game_id']: r for r in db.execute('SELECT * FROM games WHERE date=?', (args.date,))}
        attach_prop_snapshot_clv(history, args.date, games)
    attach_spread_closes(history, args.date)
    if history:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(history, allow_nan=False))


if __name__ == "__main__":
    main()
