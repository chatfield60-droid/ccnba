"""Check the Grab & Go gates, descending tiers, and separate Interior adjustments."""
from bdlbox.grab_go import load_roles, matchup_boosts


class SeasonAverages:
    def paginate(self, path, params):
        assert params["season_type"] == "regular"
        player = {"id": 7, "position": "G-F"}
        if params["type"] == "transition":
            yield {"player": player, "stats": {"type_grouping": "Offensive", "gp": 20, "poss": 2.0}}
        else:
            yield {"player": player, "stats": {"oreb_pct": .03, "ast_pct": .10}}


role = load_roles(SeasonAverages(), 2026)[7]
assert role == ("GF", 2., 3., 10.)
assert matchup_boosts(role, 40, 6) == (1.12, 1.12, 1.10)
assert matchup_boosts(role, 39.1, 6) == (1.08, 1.08, 1.07)
assert matchup_boosts(role, 36, 6) == (1.05, 1.05, 1.04)
assert matchup_boosts(role, 34.66, 6) == (1., 1., 1.)
assert matchup_boosts(("C", 5., 10., 12.), 40, 10) == (1., 1., 1.)
assert matchup_boosts(("G", 5., 10., 12.), 40, 10) == (1., 1., 1.)
assert matchup_boosts(("SF", 1.99, 3., 10.), 40, 6) == (1., 1., 1.)
assert matchup_boosts(("SF", 2., 2.99, 10.), 40, 6) == (1., 1., 1.)
assert matchup_boosts(("SF", 2., 3., 9.99), 40, 6) == (1., 1., 1.)
assert matchup_boosts(("PF", 2., 3., 10.), 32., 5.) == (1 + .06 * 1.06, 1 + .1 * 1.06, 1.)
assert matchup_boosts(("PF", 2., 3., 10.), 34.5, 5.) == (1., 1., 1.)
print("Grab & Go source units, eligibility, tier order and Interior ranges passed.")
