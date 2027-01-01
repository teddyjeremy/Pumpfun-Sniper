# Decision-time security capture and production gate expansion — 2027-01-01

## Scope

This batch makes the first security snapshot begin at launch detection, corrects launch-age evidence handling when Parsed Streams omits blockTime, and expands the full eligibility gate so that a token cannot be marked eligible without independent route, creator-distribution, and exact-size execution evidence.

No strategy thresholds or trading rules were changed.

## 1. Security capture begins before the decision

Previously, the parsed collector requested the account-state snapshot only after the two-second first-stage filter had passed. That made the security evidence inherently late for the decision it was supposed to validate.

The collector now starts `captureAccountStateSnapshot` immediately after detecting a normal-mode Pump.fun launch, before scheduling/evaluating the first-stage decision.

The request:
- Uses the launch slot as `minimumContextSlot`.
- Captures mint, bonding curve, associated curve token account, and metadata account.
- Is labelled `pre_decision_launch`.
- Records request time separately from actual RPC response time.
- Emits the actual RPC context slot and observation time.
- Emits a `launch_block_time_observation` event from the same RPC response.

Crucially, starting the request early does not guarantee it qualifies. The gate still requires both observation time and context slot to be no later than the strategy decision. A response that arrives late or has a later context slot is excluded.

The previous post-filter snapshot request was removed to avoid duplicating the same security read.

## 2. Launch age uses only point-in-time chain-time evidence

Parsed Streams currently reports null transaction blockTime in this collector path. The full eligibility gate now supports a separately captured `getBlockTime` observation, but only when:
- Its response timestamp is no later than the strategy decision timestamp.
- Its returned RPC context slot is no later than the decision slot.
- The launch block time itself is valid.

A later `getBlockTime` response cannot be backdated to the decision. Tests cover both valid as-of and late responses.

## 3. Full eligibility now requires additional independent evidence

The gate now accepts optional point-in-time route, creator-distribution, and execution evidence files. Missing files or missing rows are UNKNOWN and block eligibility.

### Required route record

- `mint`
- `observed_at`
- `observed_slot`
- `status: pass`
- `route_type: normal_pumpfun_bonding_curve`

A route is not inferred solely from a mint name or a reconstructed reserve path.

### Required creator-distribution record

- `mint`
- `observed_at`
- `observed_slot`
- `distribution_status: pass`

Only a source-validated no-veto result passes. Missing attribution remains UNKNOWN; a verified distribution veto fails.

### Required exact-size execution record

- `mint`, `observed_at`, `observed_slot`
- `buy_quote_status` and `sell_quote_status` both `pass`
- `quote_age_ms` no more than 1,000
- Buy impact no more than 300 bps
- Sell impact no more than 300 bps
- Round-trip impact no more than 600 bps
- Net reward/risk at least 1.30

The quote record must be observed at or before the decision boundary. Future quotes are excluded. Unknown fields remain UNKNOWN; measured violations are FAIL.

These are gate input contracts, not claims that the collector already generates those three evidence types. The current collector still needs verified route, creator-distribution, and actual SDK quote producers.

## 4. Explicit gate ledger

Every evaluated mint now receives per-gate `PASS`, `FAIL`, or `UNKNOWN` status for:
- Mayhem mode
- First-stage filter
- Decision boundary
- Launch age
- Market cap and rolling volume
- Security
- Normal Pump.fun bonding-curve route
- Creator distribution
- Fresh exact-size execution

A mint is eligible only if no gate has a blocking reason. The output retains detailed reason codes as well as the status ledger.

## 5. Validation

The collector, parsed collector, and real-world evidence workflows passed after the pre-decision capture change:
- [Collector validation](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53157931094)
- [Parsed collector validation](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53157931152)
- [Real-world replay evidence validation](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53157931110)

The full eligibility gate test suite passed after launch-time as-of handling:
- [Full eligibility gate validation](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53157921455)

The expanded gate tests are running against the latest commit at report creation; their terminal result must be checked before considering this batch fully validated.

## 6. What remains deliberately UNKNOWN

The collector currently measures gross native-SOL volume from observed Pump.fun TradeEvents, not verified USD rolling volume. It does not yet establish circulating supply and contemporaneous SOL/USD well enough to certify the requested USD market-cap band.

The newly required route, creator-distribution, and exact-size execution evidence contracts are not yet fully produced by the live collector. The gate therefore blocks candidates until those records are actually available.

No historical Run16 row is upgraded to production eligibility. No reserve proxy is relabelled as market cap, USD volume, executable liquidity, or a fill. No live trading is enabled.

## 7. Collection workflow now writes the gate ledger

The parsed collection workflow now invokes `analysis.full_eligibility_gate` for each launch cohort after raw account decoding and security policy evidence generation. It writes:
- `production_eligibility_gate.json` — per-mint reasons and PASS/FAIL/UNKNOWN status for each required gate.
- `production_eligible_mints.txt` — only mints that pass every configured gate.

The workflow supplies the collected curve snapshots and generated security evidence. Route, creator-distribution, and execution evidence paths are included as separate inputs; if those records are not produced, the gate records UNKNOWN and blocks the mint.

A policy file, `strategy/full-eligibility-policy-v1.json`, sets the requested $5,000–$10,000 market-cap band and 300-second age limit. The 30-second USD volume minimum is intentionally null pending evidence-based calibration, so the market gate cannot pass merely because a native-SOL volume figure exists.

The collection workflow is not automatically dispatched by this code change. A deliberate `workflow_dispatch` is required to collect fresh live evidence.

## 8. Final validation after expanded gate changes

- Expanded full eligibility gate tests, including missing route, missing execution quote, unknown creator distribution, future quote exclusion, and verified non-curve route rejection: [Run 53158202671](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53158202671) — successful.
- Collector validation after the final gate and route-classification changes: [Run 53158202689](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53158202689) — successful.

The full eligibility gate and collector syntax/test workflows are green. This does not mean a live collection has been performed with the new pipeline or that any mint currently qualifies.

## 9. Normal bonding-curve route evidence is now derived

Added `analysis/build_route_evidence.py` and integrated it into the parsed collection workflow after security evidence generation.

The adapter passes a normal Pump.fun bonding-curve route only when:
- The pinned security policy reports the bonding-curve check as PASS.
- The migration check is PASS.
- The migration evidence explicitly states `not_migrated`.
- The launch record contains both bonding-curve and associated curve token-account addresses.

A verified migrated state fails this normal-curve route gate; it is not silently treated as a normal curve. Missing, completed-but-unlinked, or ambiguous migration evidence remains UNKNOWN. The route record preserves the security observation timestamp and context slot, so the full gate still applies decision-time filtering.

Route evidence unit tests and the full eligibility gate suite passed in [Run 53158319902](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53158319902). Collector validation for the integrated route-evidence workflow is still being checked separately.
