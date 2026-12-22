# First-10s failure analysis and next research boundary — 2026-12-22

## Executive conclusion

**No validated profitable strategy has been found.** The tested candidates either failed independent replication, lost after realistic latency, or had negative results under the fixed-$1 curve replay. This document freezes that conclusion and prevents old in-sample observations from being described as active candidates.

No new Helius collection or live trading was performed for this report. It synthesizes the existing committed audits.

## Failure register

| Candidate | Evidence | Decision |
|---|---|---|
| Strict Early Impulse v0.3 | Eight in-sample entries looked strong under the earlier proxy, but the frozen screen passed 0/323 normal-mode launches in the independent Dec 22 session. The fixed-$1 replay is still only eight in-sample entries. | Failed independent replication. Reject. |
| Atomic multi-wallet batch copying | The next-observed-state result is not an executable fill. At +100ms, mean net replay was -2.94% on Dec 21 and -7.62% on Dec 22. | Reject as entry/copy signal. Keep as context only. |
| Broad external-buy baseline | Fixed-$1 curve replay mean was -3.21% on Dec 21 and -3.93% on Dec 22 at next strictly later state; worse at +100ms. | Reject. |
| Breakout / external-flow confirmation | Strictly later entry correction produced negative means on both sessions. | Reject current definitions. |
| Quiet-start / second-wave | Positive zero-delay spot proxies were latency-sensitive and changed sign inconsistently across sessions. | Unvalidated; do not promote. |
| Wallet historical win-rate / cluster copying | Walk-forward wallet scoring and fixed-$1 proxy tests did not produce positive mean net returns; repeated synchrony does not establish ownership or future profitability. | Reject as standalone entry. |
| Atomic-batch pullback/reclaim | Dec 21 had 10 entries with -2.30% mean; Dec 22 had one entry at -7.50%. | Reject. |
| Large-sell recovery entry | Dec 21 mean -0.43%; Dec 22 mean -3.27% under the tested proxy. | Reject. |
| Fresh-buyer exit alarm | Only seven target sells and tiny matched controls; no reliable adverse response beyond ordinary sells of similar size/depth. | Reject seller-identity alarm. |
| Creator-sell veto or bullish creator-sell rule | Small, confounded creator-flow cohorts; neither direction is supported. | No creator-flow entry/veto rule. |

## What has actually been learned

1. **Observed demand is often too late.** Atomic batches and second-wave arrivals can coincide with price movement already reflected in the curve before a delayed entry.
2. **Wallet identity alone is weak.** Prior performance, repeated co-buying and observed wallet exits have not translated into robust next-entry expectancy.
3. **Curve depth matters mechanically.** SOL sold relative to pre-sell virtual SOL reserves explains immediate reserve-price impact. It has not produced a reliable forward-direction signal.
4. **Creator flow must be separated from external demand.** Creator purchases must not be counted as independent buyer demand. Existing creator-sell comparisons are too small and confounded to justify a veto.
5. **Execution assumptions dominate fragile signals.** Next-observed-state results can be attractive while 100ms delays erase them. Sparse receipt-time marks are not guaranteed fills.
6. **The two sessions are not enough to infer a stable regime.** A feature that looks different across Dec 21 and Dec 22 is not a reliable edge.

## Research boundary: avoid another threshold sweep

The next experiment must not be another variation of:
- count buyers in a short window;
- wait for a price breakout;
- follow an atomic batch;
- wait for a sell then buy the recovery;
- rank wallets by their past returns.

Those families have already been tested sufficiently to reject their current forms. They can remain explanatory features but cannot be relabelled as new strategies by changing thresholds.

## Distinct research question: pre-entry launch and participant quality

The remaining plausible information gap is **history that exists before the current launch**, rather than another measurement of the current launch's immediate price and flow.

Candidate data families for a later research-only study:

### A. Creator launch history
- Number and timing of earlier launches by the creator.
- Earlier launch outcomes, measured at fixed horizons and using the same first-10s boundary.
- Creator's historical buy/sell timing and reserve-relative sell size.
- Whether prior launches had rapid creator exits, repeated creator-linked wallet participation, or unusually poor post-launch liquidity.
- Separate observed facts from ownership attribution; shared infrastructure is not proof of a common controller.

### B. Wallet network history
- Pre-launch SOL funding ancestry for recurring atomic groups.
- Repeated fee-payer, signer, transaction-template and upstream-funder relationships.
- Full token-account balance deltas and exact transaction indexes where available.
- Distinguish exchange/service wallets, common infrastructure and direct material funding. A common exchange hot wallet is not a meaningful ownership link by itself.

### C. Launch-structure fingerprints
- Initial virtual and real reserves, creator allocation and initial curve configuration.
- Exact first transaction structure, instruction composition and fee settings.
- Compare launch cohorts before looking at their outcomes, then test whether these features add predictive information beyond launch age, buy volume and buyer breadth.

These are **research hypotheses, not discovered edges**. Existing Dec 21/22 event windows do not contain complete pre-launch wallet histories or enough creator-launch history to test them properly. Do not manufacture those fields from the first-10-second tape.

## Data and validation requirements

Before calculating a new model:
1. Recover the existing raw/replay artifacts and verify checksums and session identities.
2. Establish exact transaction indexes and full account balance changes where possible.
3. Build pre-launch creator and wallet histories without using current-launch or future information.
4. Freeze feature definitions and missing-data rules before outcomes are inspected.
5. Keep Mayhem excluded and unknown launch mode excluded.
6. Use first-10s-only outcomes, fixed-$1 curve quotes, actual per-event fees, priority-fee scenarios, latency, failed submissions and sellability assumptions.
7. Split by launch/session chronologically. Never randomly split wallets or events from the same mint across train and test.
8. Report unique launches, coverage, no-entry count, mean/median, positive rate, worst outcomes and sensitivity to latency.
9. Require replication on more than one untouched session before promotion.

## Final status

**Zero approved strategies.** The current project is in hypothesis-discovery, not strategy-combination, mode. No candidate should be called a winner until it demonstrates positive net expectancy across independent sessions under realistic fixed-$1 execution assumptions.
