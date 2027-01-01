# Recovered/live TradeEvent replay tape merge — 2027-01-01

## Purpose

This creates a deterministic historical replay-only merge of live Parsed Streams and Parsed Events gap-recovered Pump.fun TradeEvents. Recovered history is never promoted to live decision-time evidence.

## Ordering contract

Rows are ordered by mint, slot, transaction index, instruction index, and inner-instruction index. Chain timestamps remain metadata and never decide ordering between transactions in the same slot. Signature strings are not used to infer transaction order.

If multiple transactions share a slot and any transaction index is missing, the entire affected mint/slot group is excluded. Top-level instructions use their outer instruction index; repeated outer indexes require inner-instruction order. Ambiguous groups are excluded, not guessed.

Deduplication key: mint + signature + instruction index + inner-instruction index. A duplicate observed in both sources retains the live row because it carries the actual local notification receipt time.

## Separation from eligibility

- Recovered rows have no genuine local notification receipt time.
- Recovered rows are never marked live-decision-time usable.
- The merged tape is for retrospective chain-history reconstruction only.
- Production eligibility continues to use its separate point-in-time evidence ledger.

## Validation

Tests cover ordering independent of timestamps, exact deduplication, ambiguous same-slot transaction order, top-level instruction ordering, missing inner-instruction order, recovered receipt-time absence, and the historical-only boundary.

## Limits

The adapter does not prove provider stream completeness or complete historical token coverage. An ordered output only means retained observed rows have sufficient order metadata; it does not certify that no events are missing. It is not an execution or fill model.

## CI verification

- Dedicated replay evidence validation: run [53180459241](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53180459241) — successful. Syntax checks and evidence contract tests passed, including the new merge tests.
- Collection/collector validation: run [53180459286](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53180459286) — successful. The source syntax and reconstruction-test step passed. Its historical Run 13 replay stages were skipped because this was a push validation, not a manually dispatched replay.
- Collection workflow now writes `ordered_replay_trade_events.jsonl` and `ordered_replay_trade_event_audit.json` for each collection directory after live/recovered normalization.

No live collection was started in this batch, so no real gap-recovered tape or new strategy replay result is being claimed.

## Same-slot transaction-index recovery

The gap-recovery adapter now detects when parsed transaction results omit `transactionIndex` while multiple matched transactions share a slot. Only in that case, it performs a second bounded Parsed Events scan using `returnShape: "signatures"`, joins indexes by exact signature + slot, and attaches the index to the parsed transaction. Missing or conflicting indexes leave the affected slot ambiguous and make the recovery scan incomplete. This avoids paying for the extra scan when all observed slots already have sufficient ordering information.

- Validation after the enrichment test fix: [run 53180601131](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53180601131) — successful. Syntax checks and all evidence contract tests passed.
- The first attempt at the new test had a literal newline syntax error; it was corrected and the successful run above includes the corrected test.

No fresh Helius collection was performed; this verifies the code path with mocked responses, not provider behavior or recovered real transactions.
