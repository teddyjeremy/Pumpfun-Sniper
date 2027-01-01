# Creator Distribution Evidence Integration — 2027-01-01

## Scope

This change closes a pipeline integration defect: the full eligibility gate accepted a creator-evidence input, but the fresh collection workflow did not build that file.

## Implementation

Added `analysis/build_creator_distribution_evidence.py`.

The adapter:
- Uses the immutable creator argument captured from the Pump.fun create instruction as the creator-wallet identity candidate.
- Requires a successful TradeEvent, matching mint, matching `user` wallet, `is_buy == false`, and an observation no later than the recorded strategy decision timestamp and slot.
- Uses the direct creator-wallet sell only as positive veto evidence.
- Does not treat mutable TradeEvent.creator as the immutable original creator.
- Does not infer common ownership from funding, fee-payer coincidence, or wallet correlation.
- Does not issue PASS when no direct sell is found. Absence is UNKNOWN because the present stream does not prove complete transfer and beneficial-ownership coverage.

The collection workflow now creates `creator_evidence.jsonl` before running the production eligibility gate. Missing creator identity, missing decision boundary, or absent direct sell evidence stays UNKNOWN and blocks entry.

## Tests

Six tests cover:
1. Direct creator-wallet sell produces FAIL.
2. No observed sell remains UNKNOWN, never PASS.
3. Future sell evidence is excluded.
4. A sell by another wallet is not attributed to the creator merely because TradeEvent.creator matches.
5. Failed transactions do not trigger the veto.
6. Missing creator identity remains UNKNOWN.

## Validation

- Eligibility-gate workflow run 53159819203: success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53159819203
- Collector validation workflow run 53159818993: success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53159818993

Commits:
- Adapter: 5c1b90dea92edc67f02a81572c2d18e738d94cb2
- Tests: 93498acd7150b090b9bbb41929ec2d804a594790
- Collection integration: 0d2242ef903f9fa3865269748720e230e39aa6f1
- Validation workflow: cd0825e97bcb6a6f8f36c0383a8ed8b0b57bb38f

## Important remaining gaps

This does not make creator-distribution evidence production-complete. It only creates a conservative positive veto. A complete PASS requires a defensible coverage model for creator-controlled token accounts, transfers, linked wallets, and the observation boundary. The current collector does not establish that.

The official Pump SDK quote harness is also not yet integrated into per-launch collection. It is currently a manually dispatched read-only workflow. It can quote buy and sell amounts from one RPC bank context, but its own output explicitly says that the quote is not a transaction simulation or fill, the two sides are not a same-position round trip, and network/priority fees and realised execution are excluded. It must not be relabelled as complete execution evidence or allowed to pass the execution gate.

The market gate still lacks point-in-time USD market cap and properly sampled 30-second USD volume. Native SOL volume alone is insufficient. The policy's minimum USD volume threshold remains unset, so production eligibility remains fail-closed.

No fresh collection was run in this change. No new strategy replay or live trading was performed. The strategy remains unapproved.
