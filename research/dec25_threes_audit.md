# NBA three-point forecast audit, December 25, 2026

The existing three-point simulator models attempts and then makes conditional on attempts. Paired-market pricing blends model and no-vig market probabilities on the log-odds scale with weight 0.414 on the model. This audit uses private archived forecasts and box scores, without changing the live model.

For each game the audit uses its earliest available pre-tip archive and selects one most-quoted half-point paired main line per player, breaking ties by the market probability nearest 50%. It excludes pushes, nonparticipants, unmatched box scores, unpaired or missing model probabilities, and post-tip archives. Selection is independent of outcomes. Archives and the player database are private and are not included here. The reproducible script is `research/audit_threes.py`.

## Chronological validation

The model weight was selected on the available December 3–15 data (279 player-games, all December 12–15) and tested on December 16–23 (799 player-games). Candidate weights were 0, 0.1, 0.2, 0.3, 0.414, 0.5, 0.75 and 1. The training optimum was 0.3. On the later data, weight 0.3 had log loss 0.66724 and Brier score 0.23759; the current 0.414 had 0.66737 and 0.23761. This improvement is tiny, and these games share teams, players and dates, so the 799 rows are not independent. Do not promote the change based on this result.

In the validation sample the mean projected makes were 1.729, the mean actual makes were 1.780, and the mean actual attempts were 4.830. These are descriptive across matched, priced players rather than a causal analysis of specific bets. The archive does not contain forecasted attempts, so this comparison cannot isolate attempt error from shooting percentage or minutes error.

## Recent attempt-rate proxy

To explore an attempt-volume adjustment, compute the prior five-game attempts per minute divided by the prior 20-game rate, with at least ten prior games and strictly earlier dates. Apply strengths 0, 0.25, 0.5 and 0.75 to a clipped ratio; approximate the resulting probability shift with a Poisson-tail correction to the archived raw probability and blend at weight 0.414. This is a proxy, not a replay of the simulator. Strength zero had the best training log loss (0.67662 versus 0.67710 at 0.25) and also beat 0.25 in validation (0.66737 versus 0.66779). Do not ship this attempt-rate adjustment.

The historical export through December 23 has 38 settled Suggested threes plays: 18–20, -5.65u, -11.4% ROI. Sixteen were overs or X+ milestones (5–11, -6.07u, -32.8% ROI); 22 were unders (13–9, +0.42u, +1.4% ROI). These are small, selected, correlated samples, and contain records graded under different historical snapshot rules. ROI is not evidence that suppressing overs will improve future performance.

Future private calibration archives also retain each player's projected minutes, three-point attempts and made threes. This enables direct attempt and playing-time error analysis once sufficient prospective outcomes accumulate. These components are not published in the public slate.

## CLV tracking

For player props, `pipeline/prop_close.py` compares the posted price with the last *available later pre-tip snapshot* for the same game, player, market, line, side and book. It records the timestamp and the difference in implied probabilities, `close_price_clv = implied(snapshot) - implied(posted)`, so positive values favor the posted price. These archives retain only the best book per side at each line, so missing values are not zero and coverage is selective. The snapshots may precede the true close by minutes or longer and are not labeled as official closing prices. Spread close tracking remains separate.

On the December 21–23 locked Suggested props, a retrospective dry run matched 58 of 75 settled picks to a later same-book, same-line pre-tip snapshot; only 3 of 5 settled threes picks matched. That limited, selected coverage cannot establish a threes CLV edge. Earlier dates often have no later snapshot because their records were historically graded using the last pre-tip selection. New tracking should be monitored for coverage and timing before drawing conclusions.
