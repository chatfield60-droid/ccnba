"""Publish the latest results recap for the dashboard."""
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import json


def summarize(picks):
    counts = Counter(pick["result"] for pick in picks)
    settled = [pick for pick in picks if pick["result"] in ("win", "loss")]
    risk = sum(max(1, -pick["odds"] / 100) for pick in settled)
    units = sum(pick["units"] for pick in settled)
    return {
        "wins": counts["win"], "losses": counts["loss"], "pushes": counts["push"],
        "voids": counts["void"], "pending": counts["pending"],
        "units": round(units, 2), "roi": round(100 * units / risk, 2) if risk else None,
    }


def write_summary(history_path):
    history = json.loads(history_path.read_text())
    date = max((row["date"] for row in history if row["result"] in ("win", "loss", "push", "void")),
               default=None)
    year = datetime.now(ZoneInfo("America/New_York")).year
    suggested, leans = [], []
    ytd = {"suggested": [], "lean": []}
    for row in history:
        if row["date"].startswith(f"{year}-") and row["tier"] in ytd:
            ytd[row["tier"]].append(row)
        if row["date"] != date:
            continue
        if row["tier"] == "suggested":
            suggested.append(row)
        elif row["tier"] == "lean":
            leans.append(row)
    fields = ("player", "game", "game_id", "stat", "line", "pick", "odds", "actual", "result")
    summary = {
        "date": date, "suggested": summarize(suggested), "leans": summarize(leans),
        "yearToDate": {"year": year, "suggested": summarize(ytd["suggested"]), "leans": summarize(ytd["lean"])},
        "picks": [{key: row.get(key) for key in fields} for row in suggested],
    }
    dest = history_path.with_name("latest-summary.json")
    dest.write_text(json.dumps(summary, allow_nan=False))
    return dest
