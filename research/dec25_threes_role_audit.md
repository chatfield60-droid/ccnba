# Three-point minutes and attempt-rate audit by role

This is a retrospective audit using earliest available pre-tip private price/forecast archives and final box scores. One paired, most-quoted half-point main three-point market was selected per player/game without using the outcome. Projected minutes were parsed from the original pregame explanation, rounded to 0.1 minutes. The archived attempt forecast was unavailable; the attempts figures below use a transparent proxy and are not a replay of the production attempt projection.

Role groups use mean actual minutes in the previous ten games in which a player played: 30 or more, 20 to under 30, or under 20. These groups describe historical playing time, not confirmed starters, positions or rotation labels. Players with fewer than ten prior appearances and DNPs on the target date are excluded. Only games strictly before the forecast date enter role and recent-rate inputs. Archived forecasts plus box scores were available for 279 observations across December 12–15 for training and 799 across 70 games December 16–23 for validation. Repeated players and teammates share information, so sample observations are not independent.

## Minutes

Positive bias means the projection was higher than actual. On validation, the unchanged model had:

| Prior-minute role | N | Bias, min | MAE, min | RMSE, min |
|---|---:|---:|---:|---:|
| 30+ | 348 | +0.608 | 4.237 | 5.849 |
| 20 to under 30 | 380 | -0.264 | 4.587 | 5.687 |
| Under 20 | 71 | -1.124 | 4.468 | 5.653 |

On the training period, shifting 25% of the way from the archived minute projection toward the prior-ten-game mean minimized RMSE among strengths 0, .25, .5, .75 and 1. The fixed candidate reduced validation RMSE from 5.755 to 5.712 minutes and MAE from 4.424 to 4.356. By role, validation RMSE changed 5.849 to 5.806 for 30+, 5.687 to 5.628 for 20–<30, and 5.653 to 5.696 for under 20. The latter group has only 71 observations.

A 1,000-sample game-level paired bootstrap of the validation RMSE improvement produced an approximate 95% interval of -0.007 to +0.091 minutes. It crosses zero and does not account for the same player appearing across games. The aggregate improvement is small and the lowest-minute group worsened. No live change is justified by this diagnostic alone, and it has not been replayed through the prop simulator or its betting gates.

## Three-point attempts

The baseline proxy multiplies the archived projected minutes by each player's prior-20-game 3PA per actual minute. Actual attempts are compared with this proxy, not a production attempt forecast. On validation its overall bias was -0.063 attempts, MAE 1.782 and RMSE 2.296. By prior-minute role, bias/RMSE were +0.013/2.479 (30+), -0.144/2.170 (20–<30), and -0.003/1.998 (under 20).

Candidate proxies blended prior-20-game 3PA per minute toward the prior-five-game rate by 0, .25, .5, .75 and 1. Training RMSE chose zero: 2.278 attempts, versus 2.295 for .25. The zero-strength proxy gave 2.296 validation RMSE. Although .25 scored 2.286 on validation, it was not selected on training, the difference is small, and the proxy is not the live simulation. Do not deploy an attempt-rate adjustment from this test.

Starting with the new private component archive, projected minutes, 3PA and makes are stored together for actual future forecasts. A direct chronological comparison can then measure production attempt error and simulate potential corrections rather than treating this proxy as the live model. Neither component forecast nor private archive is published to the public website.
