"""Replay exact archived NBA picks and compare spread leans with DraftKings closes.

Pass the public results CSV and a directory of YYYY-MM-DD.json model slates,
espn-YYYY-MM-DD.json scoreboards, and espn-close-EVENT_ID.json odds responses.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import json
import math
from pathlib import Path
from statistics import mean

from bdlbox.longshots import adjust_probability, fit_offsets, fit_market_blend, market_blend


TEAM_ALIASES = {"NY": "NYK", "NO": "NOP", "GS": "GSW", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}


def quote_key(date, row):
    return (date, row.get("player", ""), row["stat"], float(row["line"]),
            row["pick"], row["book"], float(row["odds"]))


def event_key(event):
    competitors = event["competitions"][0]["competitors"]
    names = {t["homeAway"]: t["team"]["abbreviation"] for t in competitors}
    return " @ ".join(TEAM_ALIASES.get(names[side], names[side]) for side in ("away", "home"))


def settled(rows):
    return [row for row in rows if row["result"] in ("win", "loss")]


def performance(rows):
    counts = Counter(r["result"] for r in rows)
    graded = settled(rows)
    risk = sum(-r["odds"] / 100 if r["odds"] < 0 else 1 for r in graded)
    profit = sum(float(r["units"]) for r in graded)
    return dict(counts=counts, units=round(profit, 2), risk=round(risk, 2),
                roi=round(100 * profit / risk, 2) if risk else None)


def longshot_test(rows, first_test_date):
    validation = [r for r in rows if r["date"] >= first_test_date]
    by_day = {}
    for day in sorted({r["date"] for r in validation}):
        prior = settled([r for r in rows if r["date"] < day])
        by_day[day] = fit_offsets(prior), fit_market_blend(prior)
    selected = {"baseline": [], "stat_offsets": [], "market_blend": []}
    losses = {label: [] for label in selected}
    weights = Counter((r["date"], r["player_id"]) for r in settled(validation))
    groups = defaultdict(list)
    for r in validation:
        groups[r["date"], r["player_id"]].append(r)
    for (day, player), quotes in groups.items():
        for label in selected:
            eligible = []
            for r in quotes:
                p = r["p_display"]
                if label == "stat_offsets":
                    offsets = by_day[day][0]
                    p = adjust_probability(p, offsets.get(r["stat"], offsets["all"]))
                elif label == "market_blend":
                    p = market_blend(p, r["odds"], *by_day[day][1])
                ev = p * (1 + r["odds"] / 100) - 1
                if r["result"] in ("win", "loss"):
                    likelihood = p if r["result"] == "win" else 1 - p
                    losses[label].append(-math.log(max(likelihood, 1e-9)) / weights[day, player])
                if .08 <= ev < .15:
                    eligible.append((ev, r))
            if eligible:
                selected[label].append(max(eligible, key=lambda pair: pair[0])[1])
    return {
        "validation_days": list(by_day),
        "train_quotes": sum(r["date"] < first_test_date for r in rows),
        "validation_quotes": len(validation), "validation_dates": len(by_day),
        "validation_player_games": len(weights),
        "metrics": {label: {**performance(picks),
                            "log_loss": round(sum(losses[label]) / len(weights), 5) if weights else None}
                    for label, picks in selected.items()},
        "next_offsets": fit_offsets(settled(rows)),
        "next_market_blend": fit_market_blend(settled(rows)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grades", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--train-start", default="2026-11-21")
    parser.add_argument("--test-start", default="2026-12-01")
    parser.add_argument("--spread-events", action="store_true")
    args = parser.parse_args()
    with args.grades.open() as source:
        grades = list(csv.DictReader(source))
    lookup = defaultdict(list)
    for r in grades:
        if r["stat"] == "spread" and r["tier"] == "lean" or r["pick"] == "YES" and 400 <= float(r["odds"]) < 600:
            lookup[quote_key(r["date"], r)].append(r)
    longshots, spreads = [], []
    coverage = Counter()
    for date in sorted({r["date"] for r in grades}):
        archive = args.archive / f"{date}.json"
        scoreboard = args.archive / f"espn-{date}.json"
        if not archive.exists() or not scoreboard.exists():
            continue
        slate = json.loads(archive.read_text())
        if not slate.get("run_time_et"):
            continue
        published = datetime.fromisoformat(slate["run_time_et"])
        events = {event_key(e): e for e in json.loads(scoreboard.read_text())["events"]}
        for p in slate["predictions"]:
            is_longshot = p.get("player_id") and p["pick"] == "YES" and 400 <= p["odds"] < 600
            is_spread = p["stat"] == "spread" and p["tier"] == "lean"
            if not (is_spread or is_longshot and date >= args.train_start):
                continue
            event = events.get(p.get("game"))
            matches = [r for r in lookup.get(quote_key(date, p), [])
                       if not r["snapshot_id"] or r["snapshot_id"] == slate["snapshot_id"]]
            if is_spread and event:
                scores = {t["homeAway"]: int(t["score"]) for t in event["competitions"][0]["competitors"]}
                matches = [r for r in matches if r["actual"] and float(r["actual"]) == scores["home"] - scores["away"]]
            if len(matches) != 1 or not event:
                coverage["unmatched_spread" if is_spread else "unmatched_longshot"] += 1
                continue
            if published >= datetime.fromisoformat(event["date"].replace("Z", "+00:00")):
                coverage["posttip_spread" if is_spread else "posttip_longshot"] += 1
                continue
            r = dict(p, date=date, **{k: matches[0][k] for k in ("result", "units")})
            if is_longshot:
                longshots.append(r)
            else:
                spreads.append(dict(r, event_id=event["id"]))
    if args.spread_events:
        print("\n".join(sorted({r["event_id"] for r in spreads})))
        return
    comparisons = []
    for r in spreads:
        path = args.archive / f'espn-close-{r["event_id"]}.json'
        if not path.exists():
            continue
        books = json.loads(path.read_text()).get("items", [])
        dk = next((book for book in books if book["provider"]["id"] == "100"), {})
        side = r["pick"].lower()
        close = dk.get(f"{side}TeamOdds", {}).get("close", {})
        try:
            close_line = float(close["pointSpread"]["american"])
            close_price = float(close["spread"]["american"])
        except (KeyError, ValueError, TypeError):
            continue
        # The archive stores both selections using the signed home handicap.
        offered = r["line"] if side == "home" else -r["line"]
        comparisons.append(dict(r, offered=offered, close=close_line, close_odds=close_price,
                                movement=offered - close_line))
    clv = Counter("better" if r["movement"] > 0 else "worse" if r["movement"] < 0 else "same"
                  for r in comparisons)
    equal = [r for r in comparisons if not r["movement"]]
    price_clv = Counter("better" if r["odds"] > r["close_odds"] else
                        "worse" if r["odds"] < r["close_odds"] else "same" for r in equal)
    print(json.dumps(dict(coverage=coverage, longshots=longshot_test(longshots, args.test_start),
                          matched_pregame_spreads=len(spreads), spread_clv=clv,
                          average_points=mean(r["movement"] for r in comparisons) if comparisons else None,
                          same_line_price_clv=price_clv, spread_detail=comparisons), indent=2))


if __name__ == "__main__":
    main()
