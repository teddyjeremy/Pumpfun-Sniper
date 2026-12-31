# Real-World Replay Acceptance Standard — 2026-12-31

Status: REQUIRED STANDARD. The current historical replay is **modelled execution**, not a fully realistic historical execution replay.

This document is the acceptance contract for every subsequent Pump.fun strategy replay. A replay must not be described as real-world/executable unless the required evidence below is present and validated. Missing evidence is unknown and must block qualification; it must not be filled with reserve proxies or assumed values.

## 1. Replay the complete trading pipeline

Every candidate must be processed in chronological order through:

1. Discovery and launch identification.
2. First-stage launch filter.
3. Market, age, liquidity, migration and security eligibility.
4. Candidate ranking and strategy signal.
5. Portfolio/capital admission (including the three-position limit).
6. Order construction and executable quote for the exact intended size.
7. Submission, inclusion, confirmation or failure/retry.
8. Position monitoring and exit decision.
9. Exit order quote, submission, inclusion, confirmation or failure/retry.
10. Net P&L and audit record.

A replay that starts from preselected strategy candidates is an entry/exit experiment, not a full discovery-to-exit strategy replay. It must say so.

## 2. Required point-in-time market and eligibility evidence

For each decision timestamp/slot, preserve:

- Mint, token program, decimals, raw supply and the supply basis used for market-cap calculation.
- Launch transaction signature, launch slot and chain block time. Local collector receipt time is not a substitute for launch time.
- Executable token price and contemporaneous quote-asset/USD conversion, including source and timestamp.
- Market cap in USD calculated from the documented supply basis and point-in-time executable price.
- Actual rolling 30-second volume and since-launch volume, with quote asset, units, event window and source.
- Exact bonding-curve state before migration, or actual migrated pool identity and reserves after migration.
- Migration status and the precise transition slot/time.
- Mint/freeze authorities, Token-2022 extensions, metadata/update authority, curve/pool ownership, liquidity/lock evidence and sellability evidence.
- Creator and wallet-flow evidence with identity source, coverage and point-in-time cut-off.
- First-stage launch-filter decision and all filter inputs/reasons.

No virtual-reserve ratio may be labelled USD market cap, USD volume, executable liquidity or a fill. A current market snapshot must not be backfilled into an earlier historical decision.

## 3. Required execution model

For each hypothetical or actual order, record:

- Requested SOL size and token amount.
- Quote source, quote timestamp/slot, pool/curve identity and quote expiry.
- Expected output, minimum output, price impact and route.
- Protocol fee, creator fee, platform fee, network/base fee and priority fee separately.
- Slippage tolerance and realised quote-to-fill slippage.
- Signal-to-submit, submit-to-inclusion and inclusion-to-confirmation latency.
- Transaction signature, inclusion slot, status, error, retries and fees charged on failed attempts.
- Actual input/output amounts and execution price when a confirmed fill exists.
- Exit quote and fill details using the actual token balance.
- Partial fills, unfilled orders, expired blockhashes, account contention, compute-budget failures and other observed failure modes where applicable.

For historical transactions that are not the strategy's own orders, the observed transaction fee is not the fee a hypothetical strategy order would have paid. Label it accordingly.

### Price impact and slippage must be separate

- **Price impact** is the size-dependent movement caused by trading against the curve/pool state.
- **Slippage** is the adverse difference between the quote used for the decision and the eventual execution.
- **Market movement during latency** is separate from both.
- **Fees** are separate from all three.

Do not add a flat haircut and call it measured slippage. A flat haircut is only a sensitivity scenario.

### Curve and migrated-pool handling

- Pre-migration: use the exact Pump bonding-curve state and the correct fee schedule at the assumed inclusion state.
- Post-migration: use the actual migrated pool and its AMM invariant, fee tiers, reserves and route. Do not continue applying the bonding-curve formula after migration.
- If the correct historical pool state, route or fee schedule is unavailable, classify that fill as unmodelled/unresolved.

## 4. Latency, transaction inclusion and failed execution

The preferred historical basis is actual slot/time and transaction ordering. Use observed bot telemetry for the bot's own latency when available.

When unavailable, run explicit scenarios for:
- signal-to-submit delay;
- submit-to-inclusion delay;
- inclusion/confirmation delay;
- priority-fee conditions;
- failed buy and sell attempts, retry timing and fees;
- price movement and reserve changes before inclusion;
- exit gaps and stops that cannot be filled at their trigger price.

Event-count delay is a proxy only. It must never be reported as milliseconds or actual inclusion latency. Same-slot ordering uncertainty must be reported and stressed, not silently resolved by mint sorting.

## 5. Portfolio and accounting

Replay chronological capital and concurrency, not independent isolated trades only:

- Initial available SOL and changing cash balance.
- Exact stake sizing and token amount received.
- Maximum three simultaneous positions.
- Reservations for pending orders and capital tied up in unresolved positions.
- Entries blocked by insufficient capital or concurrency.
- Overlapping positions and same-slot ordering uncertainty.
- All fees on successful and failed transactions.
- Mark-to-market using executable exit quotes, not reserve spot price.
- Realised net P&L in SOL and USD where a point-in-time USD conversion exists.

## 6. Evidence labels and result reporting

Every input and metric must be labelled as one of:

- `measured`: directly captured from the relevant chain, account, quote, bot telemetry or confirmed transaction.
- `reconstructed`: derived from historical chain state/transactions with a documented deterministic method.
- `simulated`: an explicit assumption or stress scenario.
- `unknown`: unavailable, ambiguous, stale or not point-in-time safe.

Every report must include candidate counts, eligibility exclusions, unresolved trades, wins/losses, win/loss count ratio, win rate, mean/median, P10, worst, CVaR10, +20/+30/+40/+50% counts, fees, price impact, slippage, latency, failure/retry outcomes, capacity blocks and coverage.

Do not turn unresolved trades into wins/losses. Report both gross and net results, with net results deducting all known/modelled costs.

## 7. Current repository replay limitations

The current `analysis/full_execution_replay.py` is useful as a modelled execution sensitivity tool. It already includes:
- size-dependent constant-product quotes against archived virtual-reserve states;
- per-fill fee_bps;
- explicit adverse output haircuts on buy and sell;
- event-count entry/exit delays;
- deterministic failed-attempt scenarios and additional network-fee charges;
- a maximum-three-position capacity pass;
- net-return and tail-risk summaries.

It does **not** yet establish a fully real-life historical execution replay because:
- the quote is reconstructed from reserve states, not an official historical SDK quote or signed strategy fill;
- its current curve formula does not switch to a verified migrated-pool AMM model;
- the additional slippage haircut is simulated, not measured quote-to-fill slippage;
- event-count delay is not measured wall-clock or transaction-inclusion latency;
- failed transactions are injected scenarios, not observed bot failures;
- priority fees are not independently reconstructed from a strategy transaction;
- same-slot cross-mint ordering is unknown;
- the current raw archive does not provide complete point-in-time USD market cap, true rolling USD volume, verified launch age, full security/liquidity snapshots or all eligibility evidence;
- the full discovery and eligibility pipeline is not yet enforced by this replay.

Therefore current replay outputs must be labelled **modelled reserve-state execution**, not actual executable P&L or a live-ready strategy result.

## 8. Acceptance gates before a replay can be called real-world representative

A replay is eligible for the stronger label only when all are true:

1. Every candidate is filtered using the complete point-in-time eligibility contract; missing evidence fails closed.
2. Market cap, volume, launch age, security, liquidity and migration evidence is present and correctly time-bound.
3. The exact curve or migrated-pool state and correct fee schedule are available at each assumed fill.
4. Trade-size-specific quotes and price impact are calculated from that state.
5. Quote-to-fill slippage and execution latency are measured from live bot telemetry, or clearly separated as calibrated scenarios where historical fills cannot exist.
6. Failed transactions, retries, network/priority fees and unfilled orders are represented.
7. Portfolio capital and three-position concurrency are replayed chronologically.
8. The output preserves per-trade evidence lineage and labels every metric measured/reconstructed/simulated/unknown.
9. Tests prove no future data leakage, no reserve proxy substitution for USD market metrics, no curve formula after migration, and no fabricated fill for missing execution evidence.

Until all gates pass, report the result as a research/modelled replay and identify the exact missing evidence. Never weaken the gates to improve the win/loss ratio.
