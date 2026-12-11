"""Settle published pregame lines against final box scores."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

from pregame import pregame_predictions
from spread_close import attach_spread_closes

STATS = {
    "points": "pts", "rebounds": "reb", "assists": "ast", "threes": "fg3m",
    "steals": "stl", "blocks": "blk", "points_rebounds": ("pts", "reb"),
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
    if row.get("player_id") and stat in STATS:
        if not box_available:
            return None, "pending"
        if box is None or not float(box["min"] or 0):
            return None, "void"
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


def grade_day(db, history, day):
    games = {r["game_id"]: r for r in db.execute("SELECT * FROM games WHERE date=?", (day,))}
    picks = pregame_predictions(day, games)
    if not picks:
        print(f"No verifiable pregame picks for {day}")
        return history
    boxes = {(r["game_id"], r["player_id"]): r for r in db.execute(
        "SELECT * FROM player_stats WHERE date=?", (day,)
    )}
    available = {gid for gid, _ in boxes}
    previous = {identity(r): r for r in history if r["date"] == day and r.get("close_line") is not None}
    selected_games = {p["game_id"] for p in picks}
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
    args = parser.parse_args()
    dest = Path("publish/results/history.json")
    history = json.loads(dest.read_text()) if dest.exists() else []
    with sqlite3.connect("bdl_nba.sqlite") as db:
        db.row_factory = sqlite3.Row
        history = grade_day(db, history, args.date)
    attach_spread_closes(history, args.date)
    if history:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(history, allow_nan=False))


if __name__ == "__main__":
    main()
