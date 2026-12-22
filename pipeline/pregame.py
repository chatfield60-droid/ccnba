"""Recover the first published pregame forecast for each fixture."""
from collections import defaultdict
import csv
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path

from publish import clean, PUBLIC


def pregame_predictions(day, games):
    snapshots = []
    for path in Path("out/calibration").glob(f"{day}_*.json"):
        data = json.loads(path.read_text())
        if data.get("date") != day or not data.get("public_snapshot_id"):
            continue
        stamp = data.get("published_at_utc") or data["created_at_utc"]
        if "public_predictions" in data:
            rows = data["public_predictions"]
        else:
            rows = []
            for row in csv.DictReader(io.StringIO(data["predictions_csv"])):
                book_field = "under_book" if row["pick"] in ("UNDER", "AWAY", "NO") else "over_book"
                row["book"] = row.get(book_field) or row.get("book")
                rows.append(clean(row, PUBLIC))
        snapshots.append((stamp, data["public_snapshot_id"], rows))

    slate = Path("publish/slates") / day
    meta, predictions = slate / "meta.json", slate / "predictions.json"
    if meta.exists() and predictions.exists():
        source = json.loads(meta.read_text())
        raw = predictions.read_text()
        if source.get("date") == day and hashlib.sha256(raw.encode()).hexdigest() == source.get("snapshot_id"):
            snapshots.append((source["run_time_et"], source["snapshot_id"], json.loads(raw)))

    tips = {gid: datetime.fromisoformat(game["datetime"].replace("Z", "+00:00"))
            for gid, game in games.items() if game["datetime"]}
    selected = {}
    for stamp, snapshot_id, rows in sorted(snapshots, key=lambda s: datetime.fromisoformat(s[0].replace("Z", "+00:00"))):
        recorded_at = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        by_game = defaultdict(list)
        for row in rows:
            gid = row.get("game_id")
            tip = tips.get(gid)
            if tip is not None and tip.tzinfo is not None and recorded_at < tip:
                by_game[gid].append(dict(row, snapshot_id=snapshot_id, posted_at=recorded_at.isoformat()))
        for gid, game_rows in by_game.items():
            selected.setdefault(gid, game_rows)
    if tips:
        print(f"Pregame coverage {day}: {len(selected)}/{len(tips)} games")
    return [row for rows in selected.values() for row in rows]
