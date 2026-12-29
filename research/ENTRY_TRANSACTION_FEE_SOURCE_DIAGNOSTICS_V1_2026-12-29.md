# Decision-event transaction-fee source diagnostics — 2026-12-29

## What this adds

The paired decision record carries the exact signature and instruction indexes of the observed trade event that caused that decision state. This adapter joins only that exact archived market-participant trade event and exposes its observed `transaction_fee_lamports` when mint, signature, instruction indexes, and slot all match.

## Critical interpretation

This fee belongs to the historical on-chain transaction that produced the decision-triggering market event. It is **not** a fee paid by the hypothetical strategy order, and it must never be used as the strategy's entry or exit transaction cost. It is source telemetry only. The hypothetical order's priority fee, base fee, route/program fees, and actual fill costs remain unknown until an order-specific execution model or authorized paper-execution trace supplies them.

## What it does not claim

It does not estimate the strategy's entry fee, exit fee, round-trip network fee, executable quote impact, slippage, delay adverse selection, or uncertainty calibration. It cannot satisfy the execution-cost evidence contract or authorize entry.

## Fail-closed rules

Missing fee, non-integer fee, identity mismatch, missing slot, and non-exact slot binding remain unknown or rejected. Future event evidence is rejected. No fee is coerced from a string and no missing fee is replaced with a cohort average.
