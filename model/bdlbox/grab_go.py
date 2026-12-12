"""Role-based Grab & Go and Interior modifiers for the parallel projection trial."""
from math import isfinite

GRAB_GO_POSITIONS = {"SF", "PF", "F", "GF", "FC"}
GRAB_GO_MIN_TRANS_FREQ = 2.0
GRAB_GO_TIERS = ((40, 1.12, 1.10), (38, 1.08, 1.07), (36, 1.05, 1.04))
INTERIOR_SCALE = {"C": 1.10, "PF": 1.06, "FC": 1.06, "F": 1.03}


def load_roles(client, season):
    options = {"season": season, "season_type": "regular"}
    transition = {}
    for row in client.paginate("/nba/v1/season_averages/playtype", {**options, "type": "transition"}):
        stats = row["stats"]
        if stats.get("type_grouping", "").lower() == "offensive" and stats.get("poss") is not None:
            transition[row["player"]["id"]] = float(stats["poss"])  # already per game
    roles = {}
    for row in client.paginate("/nba/v1/season_averages/general", {**options, "type": "advanced"}):
        player, stats = row["player"], row["stats"]
        if stats.get("oreb_pct") is None or stats.get("ast_pct") is None:
            continue
        position = (player.get("position") or "").strip().upper().replace("-", "").replace("/", "")
        roles[player["id"]] = (position, transition.get(player["id"], 0.0),
                               100 * float(stats["oreb_pct"]), 100 * float(stats["ast_pct"]))
    if not transition or not roles:
        raise ValueError("Missing BallDontLie transition or advanced season data")
    return roles


def matchup_boosts(role, opponent_3pa, rpg):
    """Return separate total-rebound, offensive-rebound and assist multipliers."""
    if role is None or not isfinite(opponent_3pa):
        return 1., 1., 1.
    position, trans_pg, oreb_pct, ast_pct = role
    grab_reb, grab_ast = 1., 1.
    if (position in GRAB_GO_POSITIONS and trans_pg >= GRAB_GO_MIN_TRANS_FREQ
            and oreb_pct >= 3. and ast_pct >= 10.):
        for minimum, reb, ast in GRAB_GO_TIERS:
            if opponent_3pa >= minimum:
                grab_reb, grab_ast = reb, ast
                break
    interior_reb, interior_oreb = 1., 1.
    if position in INTERIOR_SCALE and rpg >= 5. and opponent_3pa < 34.5:
        reb_bonus, oreb_bonus = (.10, .15) if opponent_3pa < 32. else (.06, .10)
        scale = INTERIOR_SCALE[position]
        interior_reb, interior_oreb = 1 + reb_bonus * scale, 1 + oreb_bonus * scale
    return max(interior_reb, grab_reb), interior_oreb if interior_reb > grab_reb else grab_reb, grab_ast
