# Double-double longshot audit, December 30, 2026

## Scope

`audit_double_double.py` takes private archived pregame forecasts and an
authorized box-score database. For each game it uses the first archived
pre-tip forecast, then the highest archived YES price of +400 or longer for
each player-game, without using the outcome. It settles against points,
rebounds, assists, steals and blocks. Players who did not play, missing boxes,
incomplete box categories, and players without ten strictly earlier played
games are excluded. The prior-history feature uses at most 20 earlier games.
Role means the prior-ten-game average minutes: 30+, 20–29, and under 20; it
is not a verified position or starter designation.

The forecast export omits rows whose raw calibrated EV was at least 15%; the
base loader also excludes zero-probability rows. Thus this is a selected
population, and the best observed archived price is not necessarily the best
price that was actually available. Archived prices do not prove accepted
wagers. Forecasts are historical and dates were inspected in earlier work;
this is retrospective, not a fresh prospective test. No upper odds cap was
introduced.

Initial fits use December 3–8: 159 player-games across 20 games, only 16 of
them in the +400 to +599 band. Fixed candidates are evaluated on December
10–28: 1,114 player-games across 139 games. December 29 had no final graded
rows in the database available for this analysis. The sample contains both
BDL and Betstamp eras; outcomes share teams, games and players.

## Probability comparisons

The pooled and odds-band offsets are regularized logit-intercept fits on the
initial period. The offered-price alternative uses a fixed half-weight blend
against the offered one-sided break-even probability and a training-fitted
intercept; the offered probability includes vig and is not a no-vig market
consensus. The prior-history candidate shrinks the player's earlier
double-double frequency toward the current forecast; training chose zero
weight from 0, .25, .5 and 1, so it equals baseline in validation.

| Forecast | All +400 and longer log loss | All +400 and longer Brier | +400 to +599 log loss | +400 to +599 Brier |
| --- | ---: | ---: | ---: | ---: |
| Existing | 0.176401 | 0.045051 | 0.472384 | 0.147243 |
| Pooled offset | 0.176944 | 0.045090 | 0.470101 | 0.146744 |
| Odds-band offsets | 0.176921 | 0.045107 | 0.470581 | 0.146983 |
| Offered-price half blend | 0.178237 | 0.045191 | 0.469598 | 0.146551 |

The +400 to +599 subset contains 124 validation player-games across 91 games.
Its average baseline probability was 15.23% versus 17.74% observed. The
half-blend's validation log-loss improvement over baseline was 0.002786;
the game-cluster bootstrap interval was approximately -0.005685 to +0.011764.
It includes no improvement, does not address repeated players across games,
and was inspected after the earlier audit identified this band. None of these
candidates is sufficiently validated for a live probability change.

Among the 56 successful YES double-doubles in the full validation sample,
40 were points plus rebounds and 16 were points plus assists. This describes
realized category pairs, not a separate forecast of their joint probabilities.
The production simulator already simulates joint player stats using shared
minutes, role and game effects.

## Hypothetical bets and CLV

For a fixed research counterfactual only, remove the existing 50% direction
gate while retaining game and other recorded hard blockers, then take an
archived quote if candidate EV is at least 8% and below 15%. Other Suggested
checks were not reconstructed. This is neither a published record nor a live
recommendation.

| Variant | Hypothetical record | Net units | ROI |
| --- | ---: | ---: | ---: |
| Existing | 0–1 | -1.00u | -100.0% |
| Pooled offset | 6–19 | +13.83u | +55.3% |
| Odds-band offsets | 9–41 | +3.15u | +6.3% |
| Offered-price half blend | 0–5 | -5.00u | -100.0% |

The pooled result includes 5–9 for +17.08u among 14 +400 to +599 bets, and
1–10 for -3.25u at +600 and longer. These samples are extremely small,
selection is affected by the missing over-cap rows, and prices are not
guaranteed executable. The pooled candidate worsened aggregate log loss and
Brier score, so the retrospective return does not justify promoting it.

For the pooled candidate, an exact join on date, snapshot, game, player, stat,
line, side, price and book matched 16 of 25 hypothetical picks to public
results. Four had a later same-book, same-line pre-tip snapshot; their mean
price CLV was +1.235 percentage points of implied probability. Four selectively
matched prices are inadequate to establish CLV. These are last-observed
snapshots, not necessarily official closing prices.

## Betstamp snapshot

At about 6:28 a.m. ET December 30, the configured Betstamp endpoint matched six
fixtures and returned 346 active full-game double-double YES book/side offers.
Of those, 50 were +400 to +599, 104 were +600 to +1499, and 81 were +1500 or
longer; offers from different books can refer to the same player. The existing
normalizer yielded 73 matched player lines, of which 10, 15 and 32 respectively
were in those three price bands. The sample is a time-specific snapshot, not a
claim about every sportsbook or endpoint. The no-side was not present in this
snapshot, so these YES prices cannot provide a two-sided no-vig consensus.
`diagnose_betstamp_doubles.py` and its manual GitHub workflow reproduce the
aggregate check without printing credentials.

Tests cover pregame history isolation, outcome-independent price selection and
the feed diagnostic. Keep current probabilities, the 15% exclusion and the
absence of an upper odds cap. Continue collecting matched pregame, later
same-book quotes and final boxes to validate the +400 to +599 result later.
