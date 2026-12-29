# Checkpoint 12 — selective launch and market-state entry pipeline (2026-12-29)

## Point-in-time market snapshot contract

Added `analysis/dynamic_strategy_market_snapshot.py` and integrated its validation into decision-event schema v3.

Every market snapshot is bound to the mint, decision timestamp, observed slot, launch timestamp, quote asset mint/decimals and a source-manifest hash. USD market-cap/volume values require an explicit point-in-time conversion source and timestamp. Features have per-field `complete`, `partial`, or `unknown` coverage; partial/unknown values must be null, never silently zero.

The snapshot records:
- Market cap, volume since launch, and recent 30-second volume.
- Exact raw quote/token reserve amounts as canonical decimal strings (bounded to u64; no floating-point precision loss).
- External and recent-five-event net SOL flow, normalized flow ratios, and creator net-selling lamports.
- Recent-five buys/sells, unique external buyers, top-buyer share, curve progress, short-horizon price change and realized volatility.

Non-SOL quote pairs cannot populate SOL-denominated reserve/flow fields. Their quote-asset reserve amounts remain separately identified and are not treated as SOL.

## Selective candidate screen

Added `screen_candidate(...)`, a candidate eligibility layer that does not authorize entry:
- Launch age is computed from the snapshot timestamps; default maximum entry age is 300,000 ms (5 minutes).
- Default initial market-cap band is $5,000–$10,000.
- A minimum volume threshold must be explicitly supplied; no arbitrary volume floor was invented.
- Missing market-cap/volume coverage abstains.
- Outside-band market cap or insufficient volume returns monitor; launch older than the entry window rejects.

The screen intentionally returns `candidate`, not `enter`. It is followed by causal wallet snapshot validation, security, sellability, recognized market regime, execution-cost and portfolio-capacity gates, and the calibrated net-utility evidence gate.

## Integrated deterministic entry path

Added `evaluate_selective_entry(...)` to combine:
1. Launch-age, market-cap, volume and market-snapshot integrity screen.
2. Point-in-time wallet intelligence snapshot validation.
3. Existing security, sellability, regime, execution-cost and capacity gates.
4. Calibrated deterministic net-utility lower-bound evidence.

A positive utility number alone cannot bypass the screen. A candidate with unknown or invalid wallet context abstains. Wallet features are recorded and coverage-checked but are not assigned unvalidated predictive weights.

## Dynamic exit remains event/value driven

No minimum or maximum hold timer was added. Exit compares executable exit-now net value against a calibrated continuation-value lower bound. Emergency invalidation can bypass the continuation estimator but still requires an executable exit quote.

## Validation

- Full collector/source workflow run `52509039729`: **585 tests passed, 5 skipped**.
- Durable ledger workflow run `52509039871`: **78 tests passed**.
- Security evidence contract and bounded fixture workflows completed successfully.
- Collector archive replay steps were skipped by branch conditions. Bounded RPC capture, LP account enumeration and full-account capture steps were skipped; existing fixture decode-only paths passed.

## Research status and boundaries

The 2% normalized-flow entry threshold and recent-five-event non-positive-flow exit remain exploratory, not promoted. The gross-edge estimator remains rejected; the continuation estimator remains uncalibrated. No profitable policy is claimed. Five opportunities per hour is an acceptable example of low frequency, not a quota; zero trades is preferable to weakening the filters.

This checkpoint adds contracts and candidate eligibility only; it does not replay or analyze any archived market cohort. No new RPC, new market-data collection, archive replay, provider approval, Session6 access, signing, live execution or deployment occurred. Session6 remains sealed; Run13 and prior archives remain unchanged. PR #46 remains open, draft and unmerged.
