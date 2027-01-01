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
