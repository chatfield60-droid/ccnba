# Rebound-chance rate diagnostic

This tests whether the advanced rebound-chance fields add useful rate information before committing to a full simulation change. It uses the supplied local database through November 12. It conditions both candidates on observed on-floor possessions to isolate rates; it is not a pregame betting backtest and does not evaluate minutes, opponent adjustment, team reconciliation, or market pricing.

For each evaluation date, only earlier player-games enter the estimates. Chance frequency uses a ten-appearance half-life. Conversion uses a forty-appearance half-life and a fifty-chance league prior. Require ten prior player appearances with usable chance data. The candidate mixes the resulting rebound rate with the model's existing rate.

Earlier evaluation dates: weekly February 1–April 1, 2026. Among weights 0%, 25%, 50%, and 100%, earlier MAE selected 25%. Training sample: 1,463 appearances, baseline MAE 1.5562 rebounds.

Later evaluation dates: every two days October 20–November 12, 2026. On 1,506 appearances, baseline MAE was 1.58962 and candidate MAE 1.59021. RMSE changed 2.11408 to 2.11289; mean bias changed +0.0665 to +0.0795. The candidate did not improve MAE and is not activated. This small difference supplies no reason to change live rebound forecasts.

Reproduce with `BDL_AUDIT_DB=/path/to/database.sqlite python research/audit_rebound_chances.py`. The SQLite file is opened read-only. The script emits aggregate metrics only.
