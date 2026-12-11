# NBA longshot replay and spread closing lines

The +400 to +599 replay used one-sided milestones whose dated public forecast matched the graded snapshot, price, book, market, line and side. The archive timestamp had to precede the ESPN tip time. Fitting began Nov. 21 after the existing longshot adjustment first shipped. For each Dec. 1–8 test date, the calibration fit used only earlier dates. Each player-game had equal weight in log loss. The trading comparison took the highest EV from 8% to under 15% per player-game before examining outcomes. This replay tests price and probability, independently of the site's other Suggested checks.

| Variant | Player-weighted log loss | W–L | Units |
| --- | ---: | ---: | ---: |
| Published probability | 0.40470 | 3–1 | +12.94 |
| Regularized stat offsets | 0.40562 | 0–13 | −13.00 |
| Half weight on the existing edge in log odds, with a pooled fitted offset | 0.40483 | 0–0 | 0.00 |

The test contains 1,931 quotes and 447 settled player-games on eight dates. It excludes 1,079 post-tip quotes across fit and test dates. The comparison is retrospective. Both variants had higher log loss, and the published strategy's four picks give a very imprecise ROI estimate. The market-blend candidate can be priced in the private calibration trial with a frozen offset of −0.101217. Live recommendations require further validation. The test band is a calibration scope. Prices above +599 continue through the existing pricing path.

## Spread closing line value

Of 34 published spread leans, 31 had an exact matching pre-tip forecast and an explicit DraftKings closing quote in ESPN's historical odds response. Three were excluded because the archived forecast timestamp was after tip. The 31 covered distinct games. The comparison uses each pick's side and converts the model's signed home handicap for away picks.

Nine picks received more points than the DraftKings close, 20 received the same points, and two received fewer. The average advantage was 0.45 points. All 20 same-line picks had a better price, with a mean 3.07 percentage point reduction in break-even probability. DraftKings is a cross-book benchmark. It does not identify movement at the original venue, and price and line differences are reported separately.

`audit_longshots_and_spreads.py` reproduces the comparisons from the public export, dated model slates, ESPN scoreboards, and ESPN core closing responses. ESPN's provider ID 100 is DraftKings.
