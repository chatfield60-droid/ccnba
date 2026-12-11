"""Attach the explicit DraftKings closing spread and price to graded picks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from math import isfinite
import sys
from urllib.request import urlopen


SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
ODDS = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events"
ALIASES = {"NY": "NYK", "NO": "NOP", "GS": "GSW", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}


def fetch(url):
    with urlopen(url, timeout=8) as response:
        return json.load(response)


def completed_events(day):
    events = {}
    for event in fetch(f"{SCOREBOARD}?dates={day.replace('-', '')}")["events"]:
        competition = event["competitions"][0]
        if not competition["status"]["type"]["completed"]:
            continue
        teams = {team["homeAway"]: team for team in competition["competitors"]}
        names = [teams[side]["team"]["abbreviation"] for side in ("away", "home")]
        matchup = " @ ".join(ALIASES.get(name, name) for name in names)
        margin = int(teams["home"]["score"]) - int(teams["away"]["score"])
        events[matchup, margin] = event["id"]
    return events


def closing_quotes(event_id):
    data = fetch(f"{ODDS}/{event_id}/competitions/{event_id}/odds?lang=en&region=us")
    draftkings = next((book for book in data.get("items", []) if book["provider"]["id"] == "100"), {})
    result = {}
    for side in ("home", "away"):
        close = draftkings.get(f"{side}TeamOdds", {}).get("close", {})
        try:
            line = float(close["pointSpread"]["american"])
            odds = float(close["spread"]["american"])
        except (KeyError, TypeError, ValueError):
            continue
        if isfinite(line) and isfinite(odds) and abs(odds) >= 100:
            result[side.upper()] = line, odds
    return result


def attach_spread_closes(history, through):
    """Retry recent picks with missing closing quotes on subsequent grading runs."""
    first = (date.fromisoformat(through) - timedelta(days=7)).isoformat()
    pending = [r for r in history if first <= r["date"] <= through
               and r["stat"] == "spread" and r["tier"] == "suggested"
               and r["result"] in ("win", "loss", "push") and r.get("close_line") is None]
    matches = {}
    for day in sorted({r["date"] for r in pending}):
        try:
            matches[day] = completed_events(day)
        except (OSError, KeyError, IndexError, ValueError) as error:
            print(f"Spread close scoreboard unavailable for {day}: {error}", file=sys.stderr)

    def match(row):
        return matches.get(row["date"], {}).get((row.get("game"), row.get("actual")))

    def safe_close(event_id):
        try:
            return event_id, closing_quotes(event_id)
        except (OSError, KeyError, ValueError) as error:
            print(f"Spread close unavailable for ESPN event {event_id}: {error}", file=sys.stderr)
            return event_id, {}

    ids = sorted({event_id for row in pending if (event_id := match(row))})
    with ThreadPoolExecutor(max_workers=6) as pool:
        closes = dict(pool.map(safe_close, ids))
    matched = 0
    for row in pending:
        quote = closes.get(match(row), {}).get(row["pick"])
        if quote is None:
            continue
        line, odds = quote
        picked_line = row["line"] if row["pick"] == "HOME" else -row["line"]
        row.update(close_book="DraftKings", close_line=line, close_odds=odds,
                   close_points=round(picked_line - line, 3))
        matched += 1
    if pending:
        print(f"DraftKings spread closes: matched {matched}/{len(pending)} pending picks")
'''PY'''.replace("'''PY'''","PY")