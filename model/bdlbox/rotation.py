"""Estimate teammate role changes with same-team games played before the slate."""
import numpy as np

ROLE_STATS = ("fg2a", "fg3a", "fta", "oreb", "dreb", "ast")


def learn_replacements(history, team_id, roster):
    team = history[history.team_id == team_id].sort_values("date")
    games = team.game_id.drop_duplicates().tail(45)
    team = team[team.game_id.isin(games)]
    effects = {}
    eligible = set(roster.player_id)
    for absent in roster.loc[roster.avail < 1, "player_id"]:
        regular = team[(team.player_id == absent) & (team["min"] >= 10)]
        if len(regular) < 4 or regular["min"].median() < 20:
            continue
        # Compare rotation games during the player's stint, excluding partial appearances.
        samples = team[team.date >= regular.date.min()]
        samples = samples[~samples.game_id.isin(team.loc[
            (team.player_id == absent) & (team["min"] < 10), "game_id"])]
        played = samples.game_id.isin(regular.game_id)
        recipients = {}
        for player, rows in samples.assign(teammate_played=played).groupby("player_id"):
            if player == absent or player not in eligible:
                continue
            with_player = rows[rows.teammate_played]
            without_player = rows[~rows.teammate_played]
            n = min(len(with_player), len(without_player))
            if n < 4:
                continue
            shrink = n / (n + 10)
            minutes = (without_player["min"] / without_player.game_min).mean() - (
                with_player["min"] / with_player.game_min).mean()
            multipliers = {}
            for stat in ROLE_STATS:
                baseline = rows[stat].sum() / rows.onfloor_poss.sum()
                if baseline > 0:
                    changed = without_player[stat].sum() / without_player.onfloor_poss.sum()
                    # Shrink noisy on/off splits toward the established role.
                    multipliers[stat] = float(np.clip(shrink * (changed / baseline - 1), -.15, .15))
            recipients[player] = (float(np.clip(24 * minutes * shrink, 0, 5)), multipliers)
        if recipients:
            effects[absent] = recipients
    return effects


def apply_replacements(effects, players, available, minutes, total):
    """Direct vacated minutes and change rates only in draws where the teammate sits."""
    if not effects:
        return minutes, {}
    index = {pid: i for i, pid in enumerate(players)}
    preferred = np.zeros_like(minutes)
    rate_changes = {stat: np.zeros_like(minutes) for stat in ROLE_STATS}
    for absent, recipients in effects.items():
        sits = ~available[:, index[absent]]
        for pid in index.keys() & recipients.keys():
            j = index[pid]
            active = sits & (minutes[:, j] > 0)
            bump, rates = recipients[pid]
            preferred[active, j] += bump
            for stat, change in rates.items():
                rate_changes[stat][active, j] += change
    # Fill unused minutes first, then transfer from teammates without a learned
    # increase. Limit transfers because the minutes model already uses known outs.
    slack = np.maximum(0, total - minutes.sum(axis=1, keepdims=True))
    donor_minutes = np.where(preferred == 0, minutes, 0)
    donor_budget = donor_minutes.sum(axis=1, keepdims=True)
    preferred = np.minimum(preferred, 6)
    demand = preferred.sum(axis=1, keepdims=True)
    transfer = np.minimum(np.maximum(0, demand - slack), .08 * donor_budget)
    scale = np.minimum(1, (slack + transfer) / np.maximum(demand, 1e-9))
    redistributed = minutes + preferred * scale - donor_minutes * (
        transfer / np.maximum(donor_budget, 1e-9)
    )
    return redistributed, {
        stat: 1 + np.clip(changes, -.20, .20) for stat, changes in rate_changes.items()
    }
