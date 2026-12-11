"""Calibrate one-sided milestones with a regularized probability offset."""
from collections import Counter, defaultdict
import math


def adjust_probability(probability, offset):
    multiplier = math.exp(offset)
    return probability * multiplier / (1 + probability * (multiplier - 1))


def _fit_offset(observations, prior=0.0, strength=10.0):
    low, high = -3.0, 3.0
    for _ in range(32):
        offset = (low + high) / 2
        gradient = sum(
            weight * (adjust_probability(probability, offset) - outcome)
            for probability, outcome, weight in observations
        ) + strength * (offset - prior)
        if gradient > 0:
            high = offset
        else:
            low = offset
    return (low + high) / 2


def fit_offsets(rows):
    """Fit from settled, pregame rows with one unit of weight per player-game."""
    player_games = Counter((r["date"], r["player_id"]) for r in rows)
    by_stat = defaultdict(list)
    observations = []
    for r in rows:
        weight = 1 / player_games[r["date"], r["player_id"]]
        row = r["p_display"], r["result"] == "win", weight
        observations.append(row)
        by_stat[r["stat"]].append(row)
    pooled = _fit_offset(observations)
    return {"all": pooled, **{
        stat: _fit_offset(quotes, prior=pooled) for stat, quotes in by_stat.items()
    }}


def _logit(probability):
    probability = min(max(probability, 1e-9), 1 - 1e-9)
    return math.log(probability / (1 - probability))


def market_blend(probability, odds, offset, weight):
    """Use offered break-even probability as a reference for a one-sided quote."""
    reference = _logit(100 / (100 + odds))
    log_odds = reference + offset + weight * (_logit(probability) - reference)
    return 1 / (1 + math.exp(-log_odds))


def fit_market_blend(rows):
    player_games = Counter((r["date"], r["player_id"]) for r in rows)
    half_blended = [
        (market_blend(r["p_display"], r["odds"], 0, .5), r["result"] == "win",
         1 / player_games[r["date"], r["player_id"]])
        for r in rows
    ]
    return _fit_offset(half_blended), .5
