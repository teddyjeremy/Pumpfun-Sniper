# Checkpoint 13 — independent utility-estimator approval boundary (2026-12-29)

## Closed the self-declared-calibration loophole

The net-utility evidence gate now requires an exact match in `APPROVED_NET_UTILITY_ESTIMATORS`. The registry is **empty by default**. An evidence record cannot authorize an entry or continuation decision merely by setting `calibration_status="calibrated"`.

An approval binds:
- Exact estimator ID and version.
- Approval ID and independent reviewer ID.
- Deterministic decision mode and allowed deterministic estimator family.
- Exact calibration-report SHA-256.
- Exact dataset-manifest SHA-256.
- Exact frozen-policy SHA-256.
- Minimum holdout and resolved-mint sample count.
- Approval effective time relative to the decision timestamp.

Revoking/removing an approval prevents that estimator from passing the evidence gate. Fixture approval is installed only inside unit tests and does not modify the production registry.

## Current production decision state

No estimator is independently approved. Therefore the selective entry path must abstain on real decision evidence today, even if a caller supplies a positive numeric lower bound. The only approved examples are test fixtures used to exercise deterministic contracts.

The selective entry sequence is now:
1. Point-in-time market/launch snapshot integrity.
2. Default launch age <= 5 minutes.
3. Default market-cap band $5,000–$10,000 and explicit minimum-volume configuration.
4. Point-in-time wallet intelligence snapshot, with unknown/partial values represented as null.
5. Security, sellability, recognized regime, complete execution-cost and portfolio-capacity gates.
6. Independently approved deterministic net-utility lower bound, net of protocol/network/priority fees, slippage, price impact, failed/unfilled orders and latency/adverse selection.

The candidate screen returns `candidate`, not `enter`. The integrated entry wrapper is the only intended research path for candidate authorization. Wallet features remain diagnostic only until their predictive value is independently established.

## Validation

- Full collector/source workflow run `52509351454`: **587 tests passed, 5 skipped**.
- Durable portfolio ledger workflow run `52509351453`: **78 tests passed**.
- Security evidence contract and bounded fixture workflows completed successfully.
- RPC capture, LP account enumeration, full account capture and new pool-history fetch steps were skipped; existing decode-only fixtures passed.
- Collector archive replay steps were skipped by branch conditions.

## Strategy research boundaries

No profitability or validated edge is claimed. The 2% normalized-flow entry and recent-five-event flow-exhaustion exit remain exploratory hypotheses; the threshold was not selected independently of Run13 inspection. The gross-edge forecast remains rejected, and the continuation estimator remains uncalibrated and unapproved. Dynamic exits have no minimum or maximum hold timer; emergency invalidation still requires an executable exit quote.

No new RPC, new market-data collection, archive replay, provider approval, Session6 access, signing, live execution or deployment occurred. Session6 remains sealed; Run13 and earlier archives remain unchanged. PR #46 remains open, draft and unmerged.
