"""Cover Betstamp defensive markets and their settlement."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline"))
from fetch_betstamp_lines import normalize
from grade import settle

games = [dict(game_id=1, away="SAS", home="CLE")]
players = [dict(player_id=10, player="Test Player", team="CLE")]
fixtures = [dict(id="game", away_abbr="SA", home_abbr="CLE", date="2026-12-15T23:00:00Z")]
refs = [dict(id="player", team_abbr="CLE", full_name="Test Player")]
def quote(stat, side, number, odds):
    return dict(fixture_id="game", odd_provider_id=100, is_live=False, is_otb=False,
                i_hidden=False, period="FT", odds=odds, player_id="player",
                side_type=side, number=number, bet_type="Player Prop", prop_name=stat,
                updated_at="2026-12-15T12:00:00Z", is_alt=False)
markets = [
    quote("Steals", "Over", 1.5, 2.2), quote("Steals", "Under", 1.5, 1.7),
    quote("Blocks", "Over", .5, 2.1),
    quote("Steals+Blocks", "Over", 2.5, 2.3), quote("Steals+Blocks", "Under", 2.5, 1.6),
    quote("Double+Double", "Yes", 0, 3.0), quote("Triple+Double", "Yes", 0, 7.0),
]
rows = list(normalize("2026-12-15", games, players, fixtures, refs, markets, {"100": "FanDuel"}))
by_stat = {r["stat"]: r for r in rows}
assert set(by_stat) == {"steals", "blocks", "steals_blocks", "double_double", "triple_double"}
assert by_stat["steals"]["over_odds"] == 120
assert by_stat["blocks"]["line"] == 1 and by_stat["blocks"]["yes_odds"] == 110
assert by_stat["steals_blocks"]["under_odds"] == -167
assert by_stat["double_double"]["line"] == .5 and by_stat["double_double"]["yes_odds"] == 200
game = dict(postponed=0, status="Final", home_score=100, visitor_score=90)
box = dict(min=30, stl=2, blk=1, pts=12, reb=11, ast=4)
for stat, line, side, expected in [
    ("steals", 1.5, "OVER", (2., "win")),
    ("blocks", .5, "UNDER", (1., "loss")),
    ("steals_blocks", 2.5, "OVER", (3., "win")),
    ("double_double", .5, "YES", (1., "win")),
    ("triple_double", .5, "YES", (0., "loss")),
]:
    actual = settle(dict(player_id=10, stat=stat, line=line, pick=side), game, box, True)
    assert actual == expected, (stat, actual)
print("Betstamp defensive markets and grades passed")
