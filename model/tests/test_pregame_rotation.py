"""Regression checks for lineup replacement, pre-tip windows, and role changes."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from unittest.mock import Mock

import numpy as np
import pandas as pd

from bdlbox.extra import load, sync_projected
from bdlbox.rotation import ROLE_STATS, apply_replacements, learn_replacements
from bdlbox.store import Store

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline"))
from pregame_refresh import upcoming_windows


def lineup(team, players, status="expected", timestamp=None):
    return dict(game_id=1, team_id=team, status=status, updated_at=timestamp,
                lineup=[{"player": {"id": pid}} for pid in players])


store = Store(":memory:")
client = Mock()
client.paginate.return_value = [lineup(1, range(1, 6)), lineup(2, range(11, 16))]
assert sync_projected(client, store, [1]) == 10
client.paginate.return_value = [
    lineup(1, [1, 2, 3, 4, 6], "confirmed"),
    lineup(1, range(1, 6), timestamp="2026-12-13T18:00:00Z"),
    lineup(2, range(11, 15)),
]
assert sync_projected(client, store, [1]) == 5
assert set(load(store, "proj_starters").player_id) == {1, 2, 3, 4, 6}
client.paginate.side_effect = RuntimeError("Feed unavailable")
try:
    sync_projected(client, store, [1])
except RuntimeError:
    assert set(load(store, "proj_starters").player_id) == {1, 2, 3, 4, 6}
else:
    raise AssertionError("The upstream error should surface")

now = datetime(2026, 12, 13, 19, tzinfo=timezone.utc)
games = [dict(id=i, datetime=(now + timedelta(minutes=m)).isoformat())
         for i, m in enumerate([0, 15, 35, 60, 80])]
assert list(upcoming_windows(games, now)) == [1, 3]
games[1]["postponed"] = True
assert list(upcoming_windows(games, now)) == [3]

rows = []
for i in range(10):
    teammates = [(1, 30, 2), (2, 20, 3)] if i < 5 else [(2, 30, 8)]
    for pid, minutes, count in teammates:
        rows.append(dict(date=pd.Timestamp("2026-11-01") + timedelta(days=i), team_id=9,
                         game_id=i, player_id=pid, min=minutes, game_min=48, onfloor_poss=minutes * 2,
                         **{stat: count for stat in ROLE_STATS}))
roster = pd.DataFrame({"player_id": [1, 2, 3], "avail": [.5, 1., 1.]})
learned = learn_replacements(pd.DataFrame(rows), 9, roster)
assert learned[1][2][0] > 0 and learned[1][2][1]["ast"] > 0
available = np.array([[True, True, True], [False, True, True], [False, False, True]])
minutes = np.array([[30., 20, 50], [0, 25, 75], [0, 0, 100]])
adjusted, rates = apply_replacements(learned, [1, 2, 3], available, minutes, 100)
assert np.array_equal(adjusted[0], minutes[0])
assert adjusted[1, 1] > minutes[1, 1] and rates["ast"][1, 1] > 1
assert np.array_equal(adjusted[2], minutes[2]) and rates["ast"][2, 1] == 1
assert np.allclose(adjusted.sum(axis=1), minutes.sum(axis=1))
print("Lineup replacement, pregame windows, and conditional rotation adjustments passed")
