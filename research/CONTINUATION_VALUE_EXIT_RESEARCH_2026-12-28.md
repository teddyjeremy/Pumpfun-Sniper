# Prior-only continuation-value exit research — 2026-12-28

## Question

At each observed post-entry reserve state, should the position be liquidated at the current fee-adjusted reserve mark, or should it remain open for the next observed market event?

This experiment adds a deterministic one-step continuation-value estimator. It does not add a maximum holding time, and it does not change the frozen selective entry hypothesis.

## Training and evaluation separation

- Training archive: existing Session5, which chronologically predates Run13.
- Evaluation archive: existing Run13.
- No new RPC, backfill, archive mutation, or Session6 access.
- The >2% entry screen was previously explored after inspecting Run13. Therefore this is a chronological train/test experiment for the continuation estimator, but **not an untouched independent confirmation of the full entry-plus-exit strategy**.
- The current test data have already been inspected in prior research. Results are exploratory and cannot be described as out-of-sample confirmation.

## Label and decision

For each eligible candidate mint, retain the fee-adjusted token quantity acquired at the candidate entry state. At every later exact reserve-chain state with an observed successor:

1. Calculate the current fee-adjusted constant-product reserve liquidation mark.
2. Calculate the same inventory's fee-adjusted reserve liquidation mark at the next observed chain state.
3. Label the transition as the difference, in stake-relative basis points:

   `next_event_exit_mark_bps - current_exit_mark_bps`

The one-step label includes the event-observed exit fee schedule. A single exit transaction is assumed under either choice, so the fixed exit network fee cancels in the *incremental* comparison. This does not mean the absolute exit mark is executable or that network fees are irrelevant to final P&L.

## Deterministic estimator

- Robust feature scaling is computed from the older training archive only.
- The model uses a fixed set of causal market-state features: reserve-normalized cumulative external flow, reserve-normalized recent-five flow, recent buy/sell counts, buyer breadth, top-buyer concentration, creator net selling, and reserve spot-price change.
- The estimator retrieves the nearest historical states by standardized Euclidean distance.
- Each historical mint contributes at most one neighbor, preventing a long chain from counting as dozens of independent launches.
- The model requires at least 30 distinct prior training mints and uses up to 40 neighbors.
- The continuation statistic is the empirical lower quartile of next-event incremental returns. It is **not** a calibrated confidence interval or probability.
- Continue only when the market-only lower quartile is strictly positive. Exit at the current observed state when it is non-positive. Insufficient neighbor support also exits conservatively rather than justifying an unsupported hold.
- There is no elapsed-time or maximum-hold rule. If the archive ends before an exit decision is observed, the position remains unresolved.

## Wallet-intelligence comparison

A second model adds strict-slot, prior-only wallet context:
- external-wallet cross-mint history coverage;
- mean prior other-mint event count;
- share of prior cross-mint-history wallets with more sells than buys;
- launch creator's prior launch count on other mints.

This model is a diagnostic only. The primary exit policy remains market-only so wallet features cannot silently control exits. The workflow reports next-event prediction error, sign accuracy, exit/continue cohorts, and wallet-feature coverage for both variants. Any apparent improvement must be checked against support coverage and independent launches; it is not evidence that a wallet is skilled, an insider, or a bot.

## Limitations

- Reserve marks are constant-product approximations, not official Pump.fun SDK quotes or signed fills.
- No transaction signing, actual sellability proof, priority-fee quote, slippage execution, failed-transaction model, or quote-to-fill delay model is present.
- The next observed chain event is not a fixed time interval; event spacing varies and the archive does not establish a global cross-signature order.
- The model predicts only the next observed event's incremental reserve mark, not the entire future path or an optimal long-horizon value function.
- Empirical lower quartiles from small, correlated, single-session training data are noisy and not calibrated.
- The 30-mint support gate is a research safeguard, not a validated optimal hyperparameter.
- Security, sellability, five-minute launch-age, full execution-cost, and portfolio-capacity gates remain mandatory but are not represented in these historical archives; unknown evidence must abstain in any future strategy contract.
- This replay is not a profitability claim and must not be used for live trading.

## Decision status

The continuation estimator is a new research component only. Keep the frozen recent-five flow-exhaustion exit as the comparison baseline. Do not promote either policy until the continuation replay, fee/impact sensitivity, whole-portfolio concurrency replay, and a genuinely untouched later archive all support it.
