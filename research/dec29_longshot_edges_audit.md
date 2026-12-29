# Longshot edge audit, December 29, 2026

## Findings

The existing direction check requires the value side to be more likely than
its opposite side. In particular, one-sided +400 milestones with a model
probability below 50% cannot become Lean or Suggested, even though their
break-even probability can be 20% or less. This is a restriction in the
classification rule, not proof that the excluded prices are profitable.

The existing simulator already builds double- and triple-doubles from joint
draws of points, rebounds, assists, steals and blocks, with shared minutes,
role and game effects. The earlier suggestion that it did not model them
jointly was incorrect. Their joint-tail calibration still needs its own audit.

The Betstamp normalization previously looked for the best price only among
books offering both sides. A better active one-sided quote at a different book
was discarded even when paired quotes were available for consensus. The fix
uses all active offers for each best displayed side, while retaining only
same-book pairs in the no-vig consensus. It does not invent an opposite price
or a no-vig consensus when no paired quote exists.

## Retrospective replay

`audit_longshot_edges.py` consumes private archives and the local box-score
database. It takes the earliest archived pre-tip forecast for each final game,
settles +400-to-+599 player quotes at the archived prices, and uses one selected
quote per player-game, chosen by forecast EV before seeing outcomes. For the
stat-offset candidate, each day's fit uses earlier days only. It reconstructs
uncompressed probabilities from `ev_calibrated_raw`, not the display-knee EV.

Using Dec. 3–9 for the initial fit and Dec. 10–28 for the chronological
evaluation, 1,204 fit quotes and 2,564 evaluation quotes were available; the
evaluation represents 594 player-games. Later fits may include earlier
evaluation days. Repeated lines are weighted within each player-game for
probability metrics. The per-stat offset candidate's log loss was 0.44606 vs
0.44613 baseline, and Brier score was 0.137239 vs 0.137244. These tiny
differences do not establish an improvement.

Removing only the direction gate, while retaining the game check and selecting
the best positive-EV quote per player-game, would have produced 7–41, -4.85u
on 48 hypothetical picks. Restricting these to 8% to under 15% EV yields 1–8,
-2.75u on nine. Applying the rolling stat offsets to the direction-gate
counterfactual at 8% to under 15% yields 5–27, -3.14u on 32. These are
retrospective research selections, not actual published Suggested records;
other Suggested checks were not reconstructed. The record is too small to
establish profitability or rule out useful submarkets. No rule or probability
change is promoted on this evidence.

The descriptive stat splits suggest where to investigate next. For +400 to
+599 threes, 193 player-games averaged 14.8% predicted vs 19.2% observed;
for rebounds, 351 averaged 14.7% vs 14.0%; for double-doubles, 124 averaged
15.2% vs 17.7%. For +600 and longer triple-doubles, 462 averaged 1.43% vs
1.08%. Quotes are averaged within each player-game and stat, so these are
weighted quote outcomes, not a count of independent bets. These splits are
exploratory and do not establish a profitable market or support changing the
individual-stat probabilities on their own.

The archive excludes rows already withheld at or above 15% raw EV, so the
probability scores are conditional on the available exported population.
The database supplied 160 games with an archived pre-tip forecast; void and
missing-box quotes are excluded, and archived prices are not proof of an
accepted wager. Samples from the same game and across adjacent dates are
correlated. The retrospective windows have been inspected before and do not
constitute an untouched prospective test. Same-book later pre-tip snapshots
are collected primarily for published Suggested/Lean picks. An exact join on
date, snapshot, player, game, stat, line, side, odds and book found 11 of the
48 counterfactual selections in the public results, of which four have a
later same-book pre-tip quote. Their mean price CLV was -0.285 percentage
points in implied probability, much too little coverage to infer a closing-line
advantage. These are last observed snapshots, not guaranteed sportsbook
closing prices. Data and credentials must remain private.
