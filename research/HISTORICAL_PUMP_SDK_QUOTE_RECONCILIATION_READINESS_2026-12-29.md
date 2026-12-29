# Historical Pump SDK Quote-Reconciliation Readiness Audit — 2026-12-29

## Source archive

- Repository workflow run: `52148521337`
- Artifact: `17992577467` (`pumpfun-raw-52148521337-1`)
- Artifact SHA-256: `c925121efe001caaf9f74d03b8329ff39f2b2801cc4be66fe6638eccd8f17040`
- Files: `trade_events.jsonl` (43,157 rows), `raw_transactions.jsonl` (11,674 rows), plus launches, collector status, stream events and parsed-metadata coverage.

## What the archive proves

- 43,157 TradeEvent rows represent 42,960 unique signatures.
- 41,966/43,157 TradeEvent rows (97.24%) use the System Program address `11111111111111111111111111111111` as the curve quote mint. The remaining 1,191 rows use other quote mints and must not be treated as SOL-denominated observations.
- The quote reader therefore must accept Pump's native-SOL System Program quote-mint representation as well as wrapped SOL. This compatibility correction is implemented in the official SDK harness.
- 11,674 raw transaction signatures are archived.
- 11,557/42,960 TradeEvent signatures join to a raw transaction (26.90%). 31,403 TradeEvent signatures have no corresponding raw transaction in this artifact.
- Within the raw-covered subset, 11,613 TradeEvent rows can be matched to a decoded `TradeEvent` instruction using exact signature, outer instruction index and inner instruction index. All 11,613 matched payloads agree on mint, SOL amount, token amount, buy/sell flag, protocol fee and creator fee.
- The most common observed fee pair is 95 protocol bps + 30 creator bps (41,581 rows). Other fee pairs exist; a universal hardcoded fee rate is invalid.

## What the archive does not prove

This is not a historical official-SDK quote archive. The six artifact files contain no historical raw account snapshots for mint, bonding curve, Global and FeeConfig at one shared context. The raw transaction subset also has no populated block time, transaction index, compute-unit consumption, pre-balances or post-balances.

Consequences:
- We cannot reproduce an exact historical SDK quote from this artifact alone.
- We cannot claim that an event amount equals a strategy wallet's full debit/credit without reconciling the instruction's budget/minimum constraints, transfer effects and wallet balance deltas.
- The observed transaction fee belongs to the transaction's fee payer; it is not automatically the priority fee a future bot order would require.
- A same-slot sequence reconstructed from reserve continuity does not create a historical account snapshot or prove a hypothetical quote/fill.

## Correct next collection contract

Do not run another broad threshold sweep. Collect the missing evidence only for selected candidate observations and their corresponding actual public transactions:

1. At the decision context, save raw account bytes, owner and address for mint, bonding curve, Global and FeeConfig, all read from one confirmed bank context. Store the context slot and blockhash plus SHA-256 for every account.
2. Save the exact Pump instruction name, outer/inner instruction indexes and decoded arguments.
3. For observed transactions, save transaction fee, compute units, compute-budget instructions, fee payer, pre/post wallet lamports and pre/post token balances, plus token transfer fee data where relevant.
4. Bind each row to exact mint, signature, slot and instruction identity. Keep native-SOL and non-SOL quote-mint cohorts separate.
5. Re-run the official SDK quote from the saved account state and compare quote bounds with instruction constraints and observed transaction deltas. Report matched, mismatched and unavailable cases separately.
6. Keep quote reconciliation separate from strategy returns. Only after the execution-cost provider is complete can the integrated net-utility gate evaluate whether a candidate's projected return clears fees, slippage and risk.

## Reproducibility

Run:

```bash
python analysis/pump_sdk_quote_reconciliation_readiness_audit.py trade_events.jsonl raw_transactions.jsonl --out quote_readiness.json
```

The tool is a coverage and lineage audit. It does not calculate quotes, infer missing account state, fit thresholds, authorize entries or submit transactions.
