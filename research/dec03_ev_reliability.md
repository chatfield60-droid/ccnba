# NBA EV reliability review, December 3, 2026

Higher expected value should predict higher long-run return per unit risked. Higher EV need not mean a higher hit rate: offered odds differ. The current 137 settled Suggested picks (November 12–December 2) return 6.70u on 155.01u risked, versus approximately 16.04u expected using the posted EV. The 12–14% band is 10–15, -4.79u; its rebound subset is 3–9, -6.81u. This is a reason to investigate calibration, not to reorder or suppress bands after seeing their results.

## Tests and decision

Fit on November 19–25; compare on November 27–December 2. The later dates have previously been inspected and are not untouched prospective evidence. Exact date/player/stat/line/side/book/odds agreement is required when joining public forecasts to grades. Each date/game/player/stat receives equal total weight across quotes. Whole-number OVER/UNDER lines are excluded because the public feed lacks push probabilities. Wins/losses only; voids and unmatched prices are excluded. No historical grades are altered.

Fit the log-odds gap from offered break-even probability using factors 0, .25, .5, .75, 1/1.22, and 1. Fit by weighted log loss. Compare all player quotes, positive-EV quotes, and non-longshot milestone quotes below 14% EV; audit rebounds separately in each cohort. The factor 1/1.22 tests undoing the optimism adjustment approximately on paired markets. This is NOT an exact replay of their consensus no-vig calibration: public exports omit that reference. On milestone quotes the reference is the offered price, so that replay is exact up to probability export rounding. Longshot and display-knee transformed milestone rows are excluded from the milestone cohort.

Require at least 200 player/stat games in each window, later log loss improvement greater than .001, and later Brier improvement greater than .0005. The loss thresholds match the prior probability audit; a retrospective pass would still need prospective confirmation.

| Cohort | Scope | Training-selected factor | Later log loss, baseline → candidate | Later Brier, baseline → candidate | Gate |
|---|---|---:|---|---|---|
| All quotes | All stats | .8197 | .458117 → .458498 | .152111 → .152198 | Fail |
| All quotes | Rebounds | .8197 | .416572 → .416491 | .135132 → .135136 | Fail |
| Positive EV | All stats | 0 | .624995 → .624949 | .218210 → .218199 | Fail |
| Positive EV | Rebounds | 0 | .607269 → .607662 | .209947 → .210273 | Fail |
| Milestones | All stats | .75 | .580002 → .580919 | .197532 → .197820 | Fail |
| Milestones | Rebounds | .75 | .565425 → .566053 | .191225 → .191402 | Fail |

No change to live weights or Suggested thresholds is justified by these candidates. No claims are made that blanket removal of the uplift or a rebound-only shrink has passed validation. The broader all-quote cohort has 4,187 training and 5,355 later player/stat games; its rebound subset has 506 and 640 respectively. They are not independent bet counts.

## Reproducible audit

`research/audit_ev_reliability.py` accepts an exact-price matched forecast JSON, original grades CSV, optional additional dated API slate JSON, and an output path. It rechecks prices, deduplicates rows, records input hashes, reports the three cohort fits, applies the gates, and includes actual versus expected returns by posted EV band. Raw research inputs and output JSON stay outside git.

Example:

```sh
python research/audit_ev_reliability.py --forecasts /private/matched_forecasts.json --results /private/results.csv --additional-slate /private/dec02-slate.json --out /private/reliability.json
```

## Evidence capture shipped

The daily pipeline now archives its input lines, full internal prediction CSV, calibration weights, source commit, and public snapshot identifier in PRIVATE Blob. Files have content-addressed names so distinct forecast/price/configuration revisions remain available. These archives do not enter public slates. This supplies the market reference and original model probabilities needed for future paired-market calibration replay, instead of approximating them from the posted price.

Historical coverage remains limited: 55 settled Suggested records before November 23 lack a snapshot identifier. New capture cannot retroactively certify their original inputs. Private forecast probabilities are rounded by the existing exporter, so replay should allow that numeric tolerance. Archived CSV does not include simulations or the over-cap file and is not a complete rerun of rejected markets.

Validation: chronological audit completed; archive identity/source evidence test; Suggested distinct-stat selection test; public publishing selection/15% exclusion test; Python syntax checks. Live forecast behavior and grading are unchanged.
