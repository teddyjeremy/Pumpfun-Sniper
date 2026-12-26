# Creator risk score and pre-entry selling incremental audit — sessions 4–5 (2026-12-26)

## Executive result

A deliberately simple, equal-weight creator-risk score did **not** show a stable relationship with executable replay returns across sessions 4 and 5. The sign changed between sessions for current creator selling and the observed-inventory proxy; the composite score was effectively uncorrelated with resolved v3 returns in session 4 and only weakly positive in session 5. No creator score, veto, or sizing adjustment is approved.

This is an important negative result: prior creator selling predicts repeat creator selling, but that behaviour prior does not yet translate into a robust PnL predictor. A creator sale before entry is not automatically adverse; it may mean some inventory has already been distributed. A creator with no observed pre-entry sale may still hold a large inventory that can be sold after entry.

## Reproducibility and inputs

This audit joins two already-produced ungated artifacts by mint:

- Point-in-time creator history artifact [17931775348](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998047473/artifacts/17931775348), from workflow [51998047473](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998047473).
- Creator inventory / sell-pressure artifact [17931218034](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998169098/artifacts/17931218034), from workflow [51998169098](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998169098).

No new chain data was collected and no Helius requests were made. Session 6 was not read or modified.

The history output provides prior launch count, prior creator-sold launch count, current pre-entry creator sell SOL and v3 outcome. The sell-pressure output provides creator pre-entry buy/sell SOL, net token position, launch-time creator-buy token amount, and the same v3 outcome. The two independent output sets were joined on the exact mint and session.

## Cohort coverage and outcome accounting

| Session | Entry attempts | Resolved | Unresolved | Capacity abstentions |
|---|---:|---:|---:|---:|
| 4 | 73 | 32 | 3 | 38 |
| 5 | 54 | 53 | 1 | 0 |
| Total | 127 | 85 | 4 | 38 |

Resolved-only return correlations below are therefore descriptive and subject to outcome-selection bias. Unresolved entries remain unresolved; capacity abstentions are not trades and are not assigned returns.

## Feature definitions

The exploratory score was frozen before inspecting its return correlations:

1. **Historical creator sell propensity:** Beta(1,1)-smoothed prior creator-sold-launch rate, calculated from strictly earlier launches only: (prior sold launches + 1) / (prior launches + 2). A creator with no observed history receives 0.5, which means uncertain, not safe.
2. **Current pre-entry sell share:** creator SOL sold before entry divided by creator SOL bought plus sold before entry. It is missing when no creator buy/sell volume is observed.
3. **Observed remaining-inventory proxy:** creator net tokens observed before entry divided by creator launch-buy tokens, clipped to [0,1]. This is not a wallet balance: token transfers, unobserved events and incomplete tape coverage can make it differ from true inventory.

The score is the unweighted mean of the available components. Missing components are omitted rather than treated as zero. No weights or cutoffs were fitted to outcomes. This is a diagnostic composite, not a calibrated probability.

## Resolved-return association

Spearman rank correlations against adaptive-combined-v3 resolved net returns:

| Feature | Session 4 rho (n) | Session 5 rho (n) | Interpretation |
|---|---:|---:|---|
| Prior creator sell propensity | -0.088 (32) | -0.079 (53) | Little rank association with return in either session |
| Current pre-entry creator sell share | -0.271 (30) | +0.138 (53) | Direction reverses |
| Observed remaining-inventory proxy | +0.233 (27) | -0.126 (52) | Direction reverses |
| Equal-weight composite | -0.035 (32) | +0.137 (53) | Weak and not replicated |

The composite correlation p-values were 0.850 in session 4 and 0.327 in session 5. These samples do not support a return-predictive score. The individual feature directions also fail to replicate.

## Why a pre-entry creator sale is not a hard veto

| Session | Creator sold before entry | Resolved | Wins / losses | Mean resolved v3 return |
|---|---:|---:|---:|---:|
| 4 | 11 attempts | 6 | 1 / 5 | -8.95% |
| 4 | 62 attempts without pre-entry sale | 26 | 1 / 25 | -8.47% |
| 5 | 17 attempts | 17 | 4 / 13 | -6.98% |
| 5 | 37 attempts without pre-entry sale | 36 | 3 / 33 | -12.11% |

Session 5's pre-entry-sell group performed less badly than the no-pre-entry-sell group, the opposite of a simplistic veto. But both groups were negative on average, and session 4 showed almost no separation. The reasonable interpretation is that timing and residual inventory may matter, not that pre-entry selling is beneficial.

Prior seller history remains a strong predictor of the creator selling again, but its entry-return evidence remains weak:
- Session 4 prior-seller creator entries: 8 attempts, only 1 resolved; 7 were capacity-abstained.
- Session 5 prior-seller creator entries: 12 resolved, 1 win / 11 losses, mean -12.42%.
- Session 5 first-time creator entries: 41 resolved, 6 wins / 35 losses, 1 unresolved, mean -9.89%.
- The prior-seller versus first-time resolved-return comparison was not statistically clear in the prior audit (one-sided Mann–Whitney p=0.232 for v3).

## Decision

- **Do not promote** the equal-weight score, its components, or any creator-sell hard veto.
- Preserve prior creator-sell history as a participant-behaviour prior, not as a PnL probability.
- Keep creator flow separate from external-wallet flow.
- Do not infer that a missing pre-entry sell means low creator risk; it can mean the creator still retains inventory.
- Keep unknown creator identity, incomplete creator event coverage and token-balance uncertainty explicit.

## Next experiment: creator-sell-aware executable exit

The next test should focus on post-entry creator selling, not another arbitrary entry score. On identical entry candidates and exact reserve chains:

1. Detect the first confirmed creator sell after entry using confirmed launch identity; preserve unknown identity separately.
2. Measure creator sell SOL and token amount, share of all sell-side SOL in the slot, acceleration across successive states, and the creator's remaining observed token inventory.
3. Measure the reserve-derived price/impact change caused by the creator sell, but do not assume the trigger mark is an executable fill.
4. Compare the next eligible later-slot executable exit after the creator sell against fixed baseline and adaptive-v3 exits on the same entry.
5. Report trigger-to-fill gap, net proceeds after event fees and slippage, winners sacrificed, losses avoided, unresolved exits, capacity reallocation and portfolio PnL.
6. Keep session 6 untouched for independent confirmation; do not tune the rule on sessions 4–5.

A creator sale can itself create the price shock before any reactive bot can exit. The experiment must therefore measure whether the proposed response improves actual later-slot proceeds, not merely whether the trigger predicts a subsequent mark decline.

No live signing or real-money execution is enabled.
