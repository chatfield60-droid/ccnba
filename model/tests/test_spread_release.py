"""Exercise spread recommendations, pregame quote preservation, and closing grades."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline"))
from publish import preserve_pregame_spreads
from spread_close import attach_spread_closes
from bdlbox.config import ModelConfig
from bdlbox.markets import _classify


cfg = ModelConfig()
base = dict(mkt="spread", ev=.032, ev_calibrated_raw=.032, odds=-110,
            directional=True, p_model_nv=.48, mkt_nv=.49, p_display=.49, pick="AWAY")
assert _classify(dict(base), "test", [], [], cfg)["tier"] == "suggested"
assert _classify(dict(base, ev=.005), "test", [], [], cfg)["tier"] == "pass"
assert _classify(dict(base), "test", [], ["Game check"], cfg)["tier"] == "pass"
assert _classify(dict(base, odds=-260), "test", [], [], cfg)["tier"] == "pass"
assert _classify(dict(base, ev_calibrated_raw=.15), "test", [], [], cfg)["tier"] == "over_cap"
assert _classify(dict(base, mkt="moneyline"), "test", [], [], cfg)["tier"] == "lean"

day = "2026-12-10"
spread = dict(date=day, game_id=1, game="NYK @ CHA", stat="spread",
              tier="suggested", pick="AWAY", line=3.5, odds=105, ev=.015)
with tempfile.TemporaryDirectory() as temp:
    db_path = Path(temp) / "nba.sqlite"
    old_path = Path(temp) / "predictions.json"
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE TABLE games (game_id INTEGER, date TEXT, datetime TEXT, postponed INTEGER)")
        db.executemany("INSERT INTO games VALUES (?, ?, ?, ?)", [
            (1, day, "2000-01-01T00:00:00Z", 0),
            (2, day, "2099-01-01T00:00:00Z", 0),
        ])
    old_path.write_text(json.dumps([spread]))
    offers = [dict(spread, odds=-108), dict(spread, line=2.5), dict(spread, game_id=2)]
    published = preserve_pregame_spreads(offers, old_path, db_path, day, {1, 2})
    assert [(r["game_id"], r["line"], r["odds"], r["tier"]) for r in published] == [
        (1, 3.5, 105, "suggested"), (1, 2.5, 105, "pass"), (2, 3.5, 105, "suggested"),
    ]

history = [dict(spread, actual=-9, result="win")]
with patch("spread_close.completed_events", return_value={("NYK @ CHA", -9): "espn-game"}):
    with patch("spread_close.closing_quotes", return_value={"AWAY": (-4.5, -112)}):
        attach_spread_closes(history, day)
assert history[0]["close_points"] == 1
assert history[0]["close_odds"] == -112
print("Spread selection, quote preservation and closing comparisons passed")
