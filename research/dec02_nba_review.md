# NBA calibration and Suggested expansion, December 2, 2026

Public dated forecasts were joined to the graded export by date, player, stat, line and side, with exact book and price agreement. All 114,123 published rows matched. Selection takes place before excluding voids or ungraded rows. Individual lines on a player remain correlated and are not independent evidence.

Chronological research windows: November 19–25 for fitting; November 27–December 1 for later validation. The earlier longshot correction used November 12–18, which was excluded from this fit. The validation dates are later than training dates, but have already been inspected in previous results discussions; this is a retrospective check, not an untouched prospective trial.

## Suggested volume

Keep the existing 8% EV floor, or 6% with at least 65% hit probability, all backup checks, the 15% exclusion, player flags, game checks, and existing longshot reliability corrections. Change only the per-player selection from one stat to at most two different stats per game. Never add several rungs of the same stat as separate Suggested picks.

Earlier sample: 60 baseline selections, 27–33, -7.06u. Expanded: 76, 38–38, -0.64u. Increment: 16 picks, 11–5, +6.42u.

Later sample: 33 baseline selections, including one void; 20–12 settled, +8.48u. Expanded: 40 selections, including one void; 25–14 settled, +11.84u. Increment: seven picks, 5–2, +3.36u across only two dates. This supports a provisional selection change, not a reliable estimate of future profit or volume. Same-player picks remain correlated. No odds cap was introduced.

## Rebounds

One matched forecast per player/game: earlier 506 appearances, mean forecast-minus-actual -0.185 rebounds, MAE 2.010. Later 496, bias +0.182, MAE 1.918. The sign reverses; do not apply a uniform rebound mean shift. This does not assess minute errors because the public forecast export does not contain projected and actual minutes.

## Probability calibration

Tested a small predefined grid: logit slopes 0.85/1/1.15 and over-side intercepts -0.15/0/0.15, with the opposite intercept for unders. Select by earlier log loss. Each player/game/stat has equal total weight across available lines. Exclude whole-number OVER/UNDER markets because public exports lack their push probabilities. Require improvement in both later log loss and Brier score.

No candidate passed. Rebounds, points and threes selected the unchanged model. Assists and rebounds+assists selected an earlier positive over-side correction that worsened both later metrics. Current probabilities are retained.

## Release and follow-up

Output metadata version: `v2.2-dec02-two-stat-selection-v1`. Track the incremental second-stat picks separately in future reviews. The existing public player grouping should continue to show one best play before expansion. Current API results include selection changes without modifying old picks or historical results.

Run from repository root:

- `python research/audit_expansion.py`
- `python research/audit_probability.py`
- `python model/tests/test_suggested_selection.py`
- `python model/tests/test_publish_selection.py`

Private downloaded research JSON is excluded from git. Never commit live database, model pickle, credentials, or unfiltered internal outputs.
