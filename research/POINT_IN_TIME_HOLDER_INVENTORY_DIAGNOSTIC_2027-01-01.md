# Point-in-Time Holder Inventory Diagnostic — 2027-01-01

## Purpose

Add a raw token-account inventory observation to the Parsed Streams collector so that future cohorts can inspect token-account authorities and balances at launch. This is a diagnostic input to later creator/holder distribution research. It is not a circulating-supply calculator and does not relax the fail-closed production eligibility gate.

## Implementation

- Added `collector/token-holder-inventory.mjs`.
- On normal-mode Pump.fun launch detection, the collector requests `getProgramAccounts` for both the legacy SPL Token and Token-2022 programs, filtered by the mint at token-account data offset 0.
- Requests use `confirmed` commitment and `minContextSlot=launchSlot`.
- The collector records the returned context slot for each token program, each token-account address, account program owner, lamports, raw base64 account bytes, byte length and SHA-256.
- The two program scans run concurrently. Their context slots must match before the snapshot can be considered comparable. If they differ, the diagnostic is retained but not decoded as one coherent inventory.
- Added `holder_snapshots.jsonl` to the Parsed Streams output.
- The collector also subscribes to each token account discovered in the launch-time inventory and writes subsequent account notifications to the existing `account_updates.jsonl` stream.
- The diagnostic builder applies the latest unambiguous account notification received before the strategy decision, requiring its context slot to be between the inventory context slot and the decision slot. Updates received after the decision, from future slots, or with conflicting data at the same slot are excluded.
- On account WebSocket disconnect, the subscription manager now records per-account coverage-gap events with the last observed context slot and receipt time. Tracked accounts are resubscribed after reconnect, but the gap remains explicitly visible and is not treated as repaired.
- Added `analysis/build_holder_inventory_diagnostics.py`, which decodes token-account authority and raw amount, deduplicates account addresses, aggregates balances by token-account authority and preserves per-account evidence.
- It also reports lower-bound observed top-1/top-5 authority concentration and an exact match against the immutable launch creator authority. Curve authority/reserve balances are separately labelled where the launch metadata identifies the curve. These are diagnostics over returned rows only, never proof of complete holder distribution.
- Added JavaScript and Python tests and integrated them into collection and repository validation workflows.

## Critical interpretation limits

1. **No completeness proof.** A successful `getProgramAccounts` response is not accompanied here by an independent proof that the provider did not truncate or omit results. The output therefore remains `inventory_completeness=unknown`.
2. **Not a decision-time snapshot by default.** Capture begins at launch detection. The downstream adapter excludes an observation that arrives after the strategy decision or whose context slot is after/uncomparable to the decision slot. Even an accepted earlier snapshot is only a launch-time inventory; token accounts created or changed before the decision must be reconstructed from a complete account-update/transaction history.
3. **No beneficial-ownership inference.** The SPL token-account owner field is the authority controlling that token account, not necessarily the ultimate beneficial owner. No wallet funding or correlation heuristics are used.
4. **Subscription coverage remains partial.** Subscribing to accounts found in the launch-time inventory cannot see accounts created later unless another discovery path adds them. Reconnects, subscription acknowledgements and provider delivery gaps still prevent treating the update tape as a complete balance ledger.
5. **No classification of non-circulating balances.** Treasury, locked, vesting, creator, fee-recipient, protocol and other allocations are not classified.
6. **No market cap.** This adapter does not claim circulating supply, token/USD price, USD market cap, or a creator-distribution PASS.

Consequently, this work cannot turn the current 0 fully eligible Run16 mints into eligible candidates. It supplies an additional evidence stream for a future fresh collection; current production eligibility remains fail-closed.

## Validation

The collector validation workflows now check:
- both token-program inventory requests and context-slot mismatch handling;
- missing RPC/error handling;
- decoding and authority-level balance aggregation;
- applying pre-decision account notifications to known holder accounts, excluding future updates and rejecting conflicting same-slot observations;
- recording account subscription disconnect gaps and verifying reconnect behaviour;
- exclusion of future observations, future/uncomparable context slots and mismatched program snapshots;
- explicit UNKNOWN status for completeness, beneficial ownership, creator distribution and circulating supply.

No live Helius collection was performed as part of this code change. Actual response sizes, latency, provider completeness, token-account count distribution and as-of-decision acceptance rates remain unmeasured until a fresh workflow collection is run with configured Helius credentials.


## Follow-on holder-ledger reconstruction

The first version only reported launch-time balances. The follow-on now reconstructs a *known-account diagnostic* at the launch-filter decision boundary:

- Account notifications are filtered by mint and `holder_token_account` role.
- Receipt time must be no later than `decision_at`.
- Notification context slot must be at or before `decision_slot`, and no earlier than the inventory's RPC context slot.
- The latest unambiguous notification per known account replaces its launch-time state.
- Conflicting account data at the same context slot is not resolved by arbitrary file order; that account update is rejected.
- Updates with missing/closed values are not converted into zero balances.
- Token accounts created after the initial inventory remain undiscovered by this subscription set.

The subscription manager also emits an `account_subscription_coverage_gap` event for each active or pending account subscription when the account WebSocket closes. It records the last observed context slot and receipt time. Reconnect resubscription does not erase the gap.

This is an improvement in the ledger's observable state, not a completeness proof. The holder inventory and creator concentration statuses remain UNKNOWN. A successful unit test of update ordering does not establish provider delivery continuity in a real session.

### Additional validation runs

- `53183721333`: holder update replay and decision-time exclusions passed.
- `53183730467`: holder update context-slot checks passed.
- `53183761110`: account subscription reconnect-gap telemetry passed.
- `53183761074`: repository validation passed.
- `53183775894`: final documentation/repository validation passed.

