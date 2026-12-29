# Breadth and concentration audit — Run 52527353823

**Date:** 2026-12-29  
**Workflow:** [Run 52527353823](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52527353823)  
**Artifact:** [breadth-concentration-audit-52527353823](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52527353823/artifacts/18148225954)  
**Status:** completed successfully; research-only; not an executable strategy result.

## Dataset construction

- Session5 training archive: 97 unique mints, 10,363 decision examples, 10,234 resolved decisions, 129 unresolved, 10,234 exact reserve edges.
- Run13 evaluation archive: 321 unique mints, 41,966 decision examples, 41,588 resolved decisions, 378 unresolved, 41,588 exact reserve edges.
- Both datasets use earliest linear reserve component, chain position 1 per mint, and first observed successor in the same exact component.
- Outcome basis is a fee-adjusted constant-product reserve quote proxy with fixed 65,000 lamports network fee per side.
- Training produced 41 pressure candidates with concentration evidence (minimum support 20 satisfied); training median top-buyer share was 1.0.
- Flow pressure threshold was 0.02 (external net SOL flow / post-entry virtual SOL reserves).

## Run13 evaluation results

| Cohort | Selected | Resolved | Unresolved | Coverage | Mean net bps | Median | Positive | p10 | Worst | CVaR10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 321 | 282 | 39 | 100% | -155.33 | -309.70 | 29.1% | -523.99 | -3317.21 | -1048.78 |
| Pressure only | 103 | 103 | 0 | 32.09% | +170.85 | +145.58 | 68.0% | -425.92 | -1309.17 | -916.21 |
| Pressure + >=2 buyers + low concentration | 6 | 6 | 0 | 1.87% | -111.49 | -252.83 | 33.3% | -1036.52 | -1036.52 | -1036.52 |

### Additional cost stress

- Pressure-only: mean +120.85 bps at +50 bps extra cost; +70.85 bps at +100 bps extra cost. At +100 bps, positive rate 54.4%, median +45.58 bps, p10 -525.92 bps, worst -1409.17 bps, CVaR10 -1016.21 bps.
- Pressure + breadth + low concentration: mean -161.49 bps at +50 bps extra cost and -211.49 bps at +100 bps extra cost.

## Interpretation and strategy impact

1. **The breadth-plus-low-concentration overlay did not improve the pressure cohort.** It reduced selected coverage from 32.09% to 1.87% and the six selected marks had negative mean/median and only 33.3% positive.
2. Do not add a universal low-concentration or minimum-breadth threshold as a hard entry gate based on this audit. Retain buyer breadth and concentration as contextual/diagnostic features; test their incremental value only as part of a richer wallet-quality and price-response model.
3. The pressure-only cohort is an interesting lead, not proof. Its 103/103 resolved paths are unusually clean relative to the full 321-mint cohort; inspect selection/coverage mechanisms before trusting the apparent lift.
4. The Run13 archive has been examined in prior work, so it is not an untouched confirmation holdout even though the audit learns the concentration cutoff from Session5.
5. First-successor reserve quotes are not official SDK quotes or executable fills. Fixed network fees omit priority fees, slippage, price impact, latency, failed transactions and exit-route availability. This audit does not apply security, sellability, execution or portfolio authorization gates.

## Decision

- Keep the 2% reserve-normalized pressure rule as an EXPLORATORY candidate only.
- Reject the simple pressure + breadth + low-concentration overlay as a standalone promotion.
- Do not repeat simple buyer-count, HHI or concentration threshold sweeps. Next wallet research must test point-in-time wallet history, repeat behaviour and creator/funding context for incremental value over pressure and price response.
- No paper or live trade authorization is created by this result.
