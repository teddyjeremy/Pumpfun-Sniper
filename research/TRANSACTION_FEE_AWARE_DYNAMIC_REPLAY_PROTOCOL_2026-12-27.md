# Transaction-fee-aware dynamic replay protocol — 2026-12-27

## Scope

The dynamic portfolio replay now has two separate network-fee modes:

- `fixed` (default): preserves the historical fixed 65,000-lamport-per-side comparison.
- `transaction`: subtracts the entry transaction fee and the selected exit transaction fee independently.

Pump protocol/creator fees remain controlled by the existing `--fee-mode fixed|event` option. Network transaction fees are a separate cost and must not be conflated with Pump fee basis points.

## Transaction-fee mode

Run with `--network-fee-mode transaction`.

1. Build a signature-deduplicated fee index from the compact TradeEvent rows.
2. Reject conflicting fee or slot observations for a signature.
3. Price entry using the exact entry-signature transaction fee where available; otherwise use the nearest-rank p90 of unique signatures in the latest 32 distinct slots strictly before the entry slot.
4. Require at least five prior signature samples to estimate the expected exit fee at entry. If unavailable, abstain from the entry rather than substituting a fixed fee.
5. For each post-entry mark and exit fill, use the exact signature fee or the same strictly-prior-slot p90 fallback. If no estimate is available, skip that observation and count it as a missing-fee state.
6. Net return is calculated as proceeds less the entry transaction fee and the exit transaction fee, divided by stake. The entry mark uses the entry fee plus the prior-slot p90 expected exit fee.
7. Fee-share sizing uses the entry fee plus the expected exit fee. Session-risk sizing applies that per-entry fee floor.

The existing three-position cap, risk-budget allocation, session-loss accounting, entry rule, reserve-chain execution ordering, and Pump fee basis-point logic remain in place. The default fixed mode is retained unchanged as the comparison baseline.

## Historical-data limitation

The archived S1–S5 compact TradeEvents do not contain transaction-level fee fields. Their raw-transaction join covers only 33.33% of unique TradeEvent signatures. Therefore transaction-fee mode is not a valid historical performance comparison on those archives: it should abstain when fee evidence is insufficient. Do not infer profitability from an empty/partial transaction-fee replay.

Future Parsed Streams collection has an automatic metadata coverage audit (PR #19). A future dataset must first demonstrate sufficient signature-level fee coverage before transaction-fee replay results are interpreted. No collection or RPC calls are initiated by this code change.

## Safety

Research only. No transaction signing, live trading, wallet access, Helius/RPC calls, or Session 6 access. Session 6 remains sealed.
