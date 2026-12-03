# Lineup-aware NBA minutes model

The forecasting change adds a separately trained morning mode with `starter` and `start_change` absent, while retaining historical starting rate. Confirmed-lineup rows continue to use the original full-feature model. Training and inference now agree on which current-game lineup information is available.

The candidate is trained on the earlier 80% of dates. It is accepted only if later validation contains at least 500 appearances on three dates, training contains at least 1,000 appearances on seven dates, MAE improves by at least 0.03 minutes, and RMSE improves. It then refits on the full eligible history. Its spread scaling comes from later validation residuals. Mixed batches select the correct prediction mode per row. Legacy pickles retain their previous behavior until retrained.

A separate diagnostic trained through April 12 and evaluated October 20–November 12, 2026: 3,877 played appearances, missing-starter baseline MAE 4.787, candidate 4.713; RMSE 6.204 to 6.127; signed bias +0.680 to +0.374 minutes. This uses the supplied local database ending November 12, not the later live database.

The broader 80/20 split of that database had 65,680 training appearances through January 19 and 16,544 validation appearances January 20–November 12. Baseline morning MAE 4.682, candidate 4.649; RMSE 6.072 to 6.033. The final release retrains on the current production database and independently applies the validation gate there.

A separate feature correction removes cross-team forward filling of historical ratings. A new team's first observation now starts at zero rather than inheriting another team's later historical rating. A test perturbs future scores and checks that earlier minutes features are unchanged.

The feature modes still share limits of the source data: availability is not a fitted injury-history model, and training covers played appearances. Better minutes accuracy is not proof of better betting ROI. This change does not alter EV floors, inflate probabilities, or introduce an odds cap. Rebound and combination projections consume the revised minutes through the existing simulation; their rates are not arbitrarily shifted.

Model training revision: `2026-12-02-lineup-aware-v1`. Publication version: `v2.2-dec02-lineup-aware-minutes-v2`. Daily execution checks the training revision so a compatible but obsolete pickle cannot bypass retraining. Training logs include the acceptance decision and numerical validation metrics without exporting the database or pickle publicly.

## Production validation and publication

The corrected production run trained on 85,174 player-games. Morning-mode validation used 68,091 training appearances through February 3 and 17,083 later appearances February 4–December 1. MAE improved 4.67984 to 4.65930 minutes and RMSE improved 6.05522 to 6.03749, but the MAE change did not clear the preset 0.03-minute gate. The morning candidate was therefore rejected. The fresh full-feature retrain and cross-team rating-fill correction were published successfully; do not describe the new morning branch as active.

Production library compatibility required excluding all-missing and constant training columns and persisting the retained feature list. Tests cover this, mixed-mode row ordering, legacy pickle fallback, future-score invariance, and the full simulation pipeline.

Published December 2 at 18:36 ET: nine Suggested plays across eight players. More Suggested plays cannot be attributed solely to the feature fix: prices, availability, training data and time of day also changed. The usual eligibility checks and two-stat selection rule remained active.
