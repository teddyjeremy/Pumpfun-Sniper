# Exact entry transaction-fee source diagnostics — 2026-12-29

## What this adds

The paired decision record already carries an exact entry signature and instruction indexes. This adapter joins only the corresponding archived trade event and exposes its observed `transaction_fee_lamports` when mint, signature, instruction indexes, and slot all match.

## What it does not claim

An observed entry transaction fee is not a round-trip cost estimate. The adapter does not infer the exit fee, priority-fee conditions, protocol/creator fees, executable quote impact, slippage, delay adverse selection, or uncertainty calibration. It does not satisfy the complete execution-cost evidence contract and cannot authorize entry.

## Fail-closed rules

Missing fee, non-integer fee, identity mismatch, missing slot, and non-exact slot binding remain unknown or rejected. Future event evidence is rejected. No fee is coerced from a string and no missing fee is replaced with a cohort average.
