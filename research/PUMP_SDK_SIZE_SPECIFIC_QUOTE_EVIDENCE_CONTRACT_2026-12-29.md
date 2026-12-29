# Pump SDK Size-Specific Quote Evidence Contract — 2026-12-29

## Decision

The current Python replay quote is a constant-product approximation, not an exact Pump SDK quote. Keep it labelled as a research proxy. Do not use it as executable quote evidence or entry authorization.

The repository pins a Pump bonding-curve account layout, but an IDL account layout does not encode the complete live fee schedule or all instruction rounding and migration behaviour. The official SDK must be the quote authority.

## Verified official source requirements

- Pump's published fee page (last updated 7 December 2026) says SOL/USDC bonding-curve trades have a 0.95% protocol fee and 0.30% creator fee under the published base schedule, and documents a Block0 fee of 1% as at that date for eligible same-block trades. Block0 is added to protocol fee; it must not be blindly applied to every trade. Rates can change.
- Fee calculation is venue-, quote-mint-, market-cap-, creator-, holder-reward-, and potentially block-sensitive. Never hardcode a universal 125 bps assumption as a production fee schedule.
- Official Pump synthetic-migration documentation states v3 buys can cross curve completion and price a second leg against synthetic PumpSwap reserves; the bonding-curve fee schedule applies separately to both legs. v2 buys do not use that crossing behaviour and can fail or partial-fill at remaining reserves.
- Official `@pump-fun/pump-sdk` provides quote functions and v3 state helpers. Pin the SDK version and its fee-config/global inputs. The repository must not infer SDK behaviour from the old constant-product helper.

## Scope of the new validator

`analysis/dynamic_strategy_sdk_quote_evidence.py` validates a quote envelope produced elsewhere by the official SDK. It requires:
- exact mint and native-SOL quote mint;
- Pump bonding-curve venue and supported v2 quote instruction;
- exact slot, blockhash and SHA-256 of the raw curve state;
- SDK provider identity and version;
- exact input/output/minimum-output units and slippage;
- explicit protocol, creator, LP and Block0 fee components whose sum reconciles;
- active curve and no completion-crossing/synthetic migration.

A structural pass is not an execution-cost pass. It deliberately returns:
- `execution_cost_evidence_complete=false`
- `strategy_authorization=false`

## Still required before a round-trip execution-cost provider can be approved

1. Pin and execute a specific official `@pump-fun/pump-sdk` release in a controlled quote harness.
2. Fetch and hash the exact bonding-curve, global and fee-config accounts at one coherent context; reject mismatched slots/context.
3. Quote the exact intended stake, not a generic unit amount. Preserve lamports and raw token units throughout.
4. Include account creation/rent, base network fee, priority fee, compute-unit budget, and route costs separately from pool fees.
5. Produce a size-specific sell quote from the actual post-buy state or a separately specified future-state scenario. A same-state sell quote is only an immediate mark, not a forecast of the eventual exit.
6. Simulate the exact transaction and compare min-out/max-cost with the quote. Simulation still does not guarantee inclusion or fill.
7. Validate Block0 eligibility against creation block/slot and creator identity; validate quote mint, holder-reward mode, creator address and any custom-pair restrictions.
8. Add golden tests against SDK outputs for buy and sell, fee tiers, creator absent/present, Block0 eligible/ineligible, dust, reserve caps, rounding boundaries and curve completion.
9. Keep migrated PumpSwap and multi-hop routes out of this adapter until their independent venue math and fee legs are implemented.

## Safety / strategy consequence

The execution-cost evidence gate remains closed until a complete, current, independently approved provider supplies all required fields. A quote envelope alone cannot create positive net utility. Do not use participant transaction fees as bot-order fees; the historical event-fee proxy remains a separate network-fee sensitivity input.

## Official references

- Pump fees page: https://pump.fun/docs/fees (last updated 7 December 2026).
- Pump public docs, synthetic migration: https://github.com/pump-fun/pump-public-docs/blob/main/docs/SYNTHETIC_MIGRATION.md
- Official SDK: https://www.npmjs.com/package/@pump-fun/pump-sdk
- Repository IDL lock: `strategy/idl/pump-public-docs.lock.json`
