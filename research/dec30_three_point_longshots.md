# Three-point longshot audit, December 30, 2026

## Candidate probabilities

`audit_threes_longshots.py` uses private archives and final boxes. For each
player-game it selects the earliest available pre-tip forecast and the
highest-EV +400 to +599 YES three-pointer line, without using outcomes. DNPs,
missing boxes and players with fewer than ten prior appearances are excluded.
The archive omits raw EV at or above 15%, so the sample is conditional on that
publication rule. Quotes are archived prices, not proof of accepted bets.

Fit December 3–8 (116 player-games) and evaluate the frozen candidates on
December 10–15 (190 player-games across 40 NBA games). The main replay is
entirely from historical BDL odds; no comparable YES observations were
available after December 15, so it does not validate the current Betstamp feed.
The historical dates and possible adjustments are already known, and these
are retrospective findings, not an untouched prospective test. Games share
players and teams; the sample is not 190 independent observations.

| Probability method | Validation log loss | Brier | Mean modeled | Observed |
| --- | ---: | ---: | ---: | ---: |
| Existing | 0.483015 | 0.151645 | 14.80% | 18.42% |
| Earlier-date pooled logit offset | 0.486531 | 0.152476 | 13.76% | 18.42% |
| Earlier-date role offsets | 0.491702 | 0.153685 | 13.41% | 18.42% |
| Recent-attempt proxy, strength selected on training | 0.490448 | 0.153397 | 14.56% | 18.42% |

Role uses mean actual minutes in the ten preceding played games: 30+, 20–29,
and under 20 minutes. The attempt proxy compares prior-five and prior-20-game
3PA per minute, applies a clipped change to a Poisson tail, then approximates
the existing market blend and longshot adjustment. It is not a replay of the
production simulator, and game outcomes enter neither role nor proxy inputs.
The training grid chose strength 0.75 from 0, .25, .5 and .75. A 1,000-replicate
game-cluster bootstrap of baseline minus proxy log loss gave -0.015515 to
-0.000340; it does not account for the same player appearing in multiple games
and should not be interpreted as definitive evidence across future slates.

The 190 archived offers, regardless of eligibility, would have gone 35–155,
+12.20u at the listed prices, with an average individual break-even rate of
17.38%. This is a descriptive, retrospectively selected population, not a
published picks record, and is too small and correlated to establish an edge.
The current 8% to under 15% EV criterion plus the remaining game checks yielded
no baseline hypothetical selections if the directional check alone is removed;
the attempt proxy yielded one hypothetical loss. Other Suggested checks were
not reconstructed, so neither constitutes a Suggested strategy backtest.
An exact match to the public results on snapshot, date, game, player, stat,
line, side, price and book found 42 of the 190; none had a later same-book,
same-line pre-tip quote. No three-point longshot CLV conclusion can be drawn.

All candidate adjustments worsened both validation metrics. Leave production
probabilities and directional checks unchanged pending stronger evidence.
The 15% rule and the absence of an upper odds cap remain unchanged.

## Production attempt and minutes forecasts

`audit_recent_threes_components.py` evaluates directly archived model
components, not the prior-rate proxy. It takes the earliest pre-tip forecast
per player-game and compares against actual minutes and 3PA for players who
played and have ten prior appearances. December 25–28 contains 623 observations.
Overall projected minus actual bias was -0.78 minutes and -0.063 attempts,
with RMSE 5.97 minutes and 2.01 attempts. By previous-ten-game minutes role,
minutes bias was -0.33 (30+, n=159), -0.29 (20–29, n=193) and -1.39
(under 20, n=271). This is descriptive, conditioned on playing, and does not
isolate injuries, overtime or a validated role intervention. It is not a
three-point longshot replay or a basis for a production minutes adjustment.

## Live Betstamp coverage snapshot

At approximately 6:10 a.m. ET December 30, a read-only query of the configured
Betstamp markets endpoint and books matched six fixtures. It returned 727
active full-game individual `3 Point FG` book/side quotes, including one
individual over at +400 or longer. Our normalizer produced 88 distinct
three-point lines, including that one longshot over. The additional 34 +400+
`Most Three Pointers` YES offers are a different market and must not be
treated as individual alternate thresholds. The endpoint reported no
`is_alt` three-point quotes in this snapshot. Availability changes during the
day, and this query does not prove the books or other Betstamp endpoints do
not offer alternate lines. The normalized counts depend on our game/player
matching and only the configured books. `diagnose_betstamp_threes.py` and the
manual GitHub workflow reproduce this aggregate check without printing keys.
