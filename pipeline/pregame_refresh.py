"""Only start the heavier slate job when a game is approaching tipoff."""
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from bdlbox.client import BDLClient
from bdlbox.config import Settings


def upcoming_windows(games, now):
    for game in games:
        raw_tip = game.get("datetime")
        if not raw_tip or game.get("postponed") or game.get("postseason"):
            continue
        tip = datetime.fromisoformat(raw_tip.replace("Z", "+00:00"))
        if tip.tzinfo is None:
            continue
        remaining = (tip - now).total_seconds() / 60
        if 45 < remaining <= 65 or 5 < remaining <= 25:
            yield game["id"]


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    day = now.astimezone(ZoneInfo("America/New_York")).date()
    games = BDLClient(Settings()).games(dates=[day.isoformat()])
    due = list(upcoming_windows(games, now))
    print(f"Pregame refresh window for {day} Eastern: {due}", flush=True)
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"due={str(bool(due)).lower()}", file=output)
