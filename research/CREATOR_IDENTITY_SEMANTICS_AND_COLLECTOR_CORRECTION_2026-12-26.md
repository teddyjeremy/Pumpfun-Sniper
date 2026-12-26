# Pump.fun Creator Identity Semantics and Collector Correction

Date: 2026-12-26

## Executive finding

The earlier cross-session audit found that the TradeEvent creator value did not equal the launch-record creator field for a substantial fraction of rows. This should not be interpreted as parser corruption or wallet-ownership evidence without checking field semantics.

Pump.fun's public documentation establishes three different identities:

1. **Create instruction signer / payer (user account):** transaction signer and payer for the create instruction.
2. **Declared creator argument (creator instruction argument):** address supplied as the coin creator. Pump.fun explicitly documents that it may differ from user; in a free-coin-creation flow, the first buyer can submit the transaction while the original coin creator is supplied separately.
3. **TradeEvent creator (creator event field):** creator value associated with the bonding curve at the time of that trade. Pump.fun supports setting/updating the bonding-curve creator after launch, so this field is time-varying rather than a permanent original-deployer key.

Sources:
- Official coin creation docs: https://github.com/pump-fun/pump-public-docs/blob/main/docs/instructions/COIN_CREATION.md
- Official creator-fee docs: https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_CREATOR_FEE_README.md
- Official program docs: https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_PROGRAM_README.md
- TradeEvent IDL field reference: https://rugsight.rugsight.workers.dev/idl/pump-fun/events/trade-event
- SetCreatorEvent IDL field reference: https://rugsight.rugsight.workers.dev/idl/pump-fun/events/set-creator-event
- Creator changes and CTOs: https://docs.bitquery.io/docs/blockchain/Solana/Pumpfun/pump-fun-creator-rewards-api/

## What the official docs say

The official create_v2 documentation lists user as the transaction signer and payer, and creator as a separate instruction argument. It explicitly says the two may differ. The program docs explain that creator can represent the original coin creator even when a different user submits the launch transaction.

The creator-fee documentation describes the bonding-curve creator field and says it can be populated from the create argument, Metaplex metadata, or backend/admin creator-setting operations. The program also exposes creator-setting instructions/events. Therefore, a TradeEvent creator field is the state observed for that trade, not a reliable immutable identifier for the person or wallet that originally deployed/submitted the launch.

## Prior empirical finding that triggered this investigation

Across five archived collection sessions, the TradeEvent creator field matched the launch-record creator field on approximately 55.5%–72.2% of rows per session (60.0% in the latest run). This compared fields with different temporal semantics. It is not a valid creator-integrity pass/fail test.

The earlier report also found differences between launch creator and create_user. That difference is not automatically suspicious: the instruction argument and signer/payer are explicitly allowed to differ.

The historical percentages remain useful as an alert that a single overloaded creator column is unsafe. They must not be used as evidence that a creator is fraudulent, that wallets share ownership, or that the parser is wrong.

## Collector changes committed

File: collector/parsed-stream.mjs

Initial collector changes: 79f5683c9ea18231e98f8a67bea40bd1b2293913

Follow-up fix: d1b22def50eb1c243651c725bcfadd015c8ae3dc (moves the observation block below slot initialization; avoids a temporal-dead-zone runtime error).

Changes:
- Preserve the legacy creator launch field for compatibility.
- Add creator_arg and creator_arg_field to launch records, explicitly identifying the instruction argument used.
- Add create_payer to launch records as the separate create instruction user account.
- Add a semantics note to launch records warning that the two fields can differ.
- Preserve TradeEvent creator for compatibility while adding trade_event_creator and a field-semantics note identifying it as the value observed on that trade.
- Expand the parsed-stream instruction filter to include creator-setting / creator-migration instruction names.
- Emit creator_update_instruction_observed records for relevant creator update instructions, retaining signature, slot, instruction name, mint if decoded, old/new creator arguments if present, and decoded args. These records are observations only; downstream code must verify transaction success and instruction/event semantics before applying state transitions.

## Important limitations

- This code correction does not retroactively repair older artifacts. Their launch creator, create_user, and TradeEvent creator fields remain separately available but the new explicit aliases are absent.
- The collector receives confirmed notifications and stores local receipt timestamps. Slot alone does not fully order multiple transactions in the same slot; use transaction index when supplied and do not infer same-slot order from receipt time.
- A creator-update instruction being observed is not proof that a creator transition succeeded. Downstream analysis must check transaction status and preferably confirm the corresponding event or subsequent TradeEvent state.
- A create instruction signer/payer is an on-chain transaction role, not proof of beneficial ownership or the person behind a launch.
- A creator argument is an address nominated in the launch instruction, not proof of identity, control, trustworthiness, or wallet ownership.
- Creator values can represent fee recipients / community takeover or fee-sharing state after later changes. Preserve the history rather than collapsing all values to one canonical address.

## Required downstream data model

Use distinct columns and never overwrite them:

| Field | Meaning | Allowed use |
|---|---|---|
| create_tx_signer / create_payer | Create instruction user account | Launch transaction actor; funding/transaction graph |
| creator_arg | Creator address supplied in create/create_v2 args | Declared launch creator cohort |
| trade_event_creator | Creator value emitted on a particular trade | Time-varying fee-recipient / creator-state observation |
| creator_update_instruction_observed | Update instruction evidence | Candidate state-transition event, pending success/semantics validation |

For each mint, construct an as-of creator-state timeline:
- initial declared creator argument;
- create signer/payer;
- every successful creator-setting / migration / CTO transition;
- creator value observed on each TradeEvent;
- source signature, slot, transaction index (if available), timestamp basis and confidence.

Never backfill a later creator value onto earlier trades. Never treat co-trading or co-funding as proof of common ownership.

## Next experiments

1. Add decoder coverage for all creator transition instructions/events and confirm exact decoded argument names against the current Pump IDL.
2. Run a fresh short collection with the new collector and verify creator update instruction observations are captured without changing the existing launch/trade schemas.
3. On archived data, compare launch payer vs declared creator argument vs trade-event creator separately. Report per-mint transitions only where evidence exists.
4. Build wallet and creator profiles with point-in-time joins. Creator profiles must distinguish declared creator cohorts from later fee-recipient / CTO identities.
5. Evaluate whether creator/payer separation adds out-of-sample predictive value after controlling for launch age, transaction flow, liquidity/reserve path and data coverage.

## Status

- Official field semantics: documented.
- Collector field separation: implemented.
- Creator update instruction capture: implemented, awaiting fresh-run validation.
- Historical creator transition reconstruction: not yet complete.
- Creator intelligence model: not yet validated.


## Follow-up IDL audit and creator-update parser correction — 2026-12-26

### Current instruction and event semantics checked

The current public Pump creator-fee documentation and a published Pump bonding-curve IDL snapshot (snapshot date 2026-11-17) distinguish the following:

| Instruction / event | IDL evidence | Correct interpretation |
|---|---|---|
| set_creator | Instruction has a creator pubkey argument; named mint account | Explicit proposed creator is in instruction args. Confirm transaction success and subsequent state observation. |
| set_metaplex_creator | No instruction args; named mint, metadata, and bonding_curve accounts | The new creator is not present in instruction args. It is derived from Metaplex metadata; do not invent it from the instruction. |
| migrate_bonding_curve_creator | No instruction args; mint and sharing_config accounts | Treat as a migration observation; the instruction itself does not disclose the new creator. Confirm from subsequent TradeEvent or decoded state/event evidence. |
| admin_set_creator | Legacy instruction has a creator argument, but the published program-stream reference marks it no longer used by the program | Keep legacy decoding for historical observations; do not assume it is the current normal update path. |
| SetCreatorEvent | Event fields: timestamp, mint, bonding_curve, creator | Stronger state-transition evidence when decoded from a successful transaction. |
| SetMetaplexCreatorEvent | Event fields: timestamp, mint, bonding_curve, metadata, creator | Stronger state-transition evidence for metadata-derived creator updates. |
| AdminSetCreatorEvent | Event fields include mint, old_creator, new_creator | Historical admin transition evidence. |

The public Pump creator-fee documentation states that the bonding-curve creator may originate from the create instruction argument, Metaplex creator metadata, or a backend/admin set_creator operation. It also explicitly treats BondingCurve::creator as mutable state. See:
- https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_CREATOR_FEE_README.md
- https://rugsight.rugsight.workers.dev/instructions/pump-fun/set-creator
- https://rugsight.rugsight.workers.dev/idl/pump-fun/events/set-creator-event
- https://rugsight.rugsight.workers.dev/idl/pump-fun/events/set-metaplex-creator-event
- https://rugsight.rugsight.workers.dev/idl/pump-fun/events/admin-set-creator-event
- https://radon.sh/products/program-streams/pump-fun

The IDL snapshot is not the deployed program itself and may lag a program upgrade. Re-check the live Helius IDL catalog and decoded names in the next collection before treating this list as exhaustive.

### Collector bug found and fixed

The previous observation code looked for mint only in instruction arguments. For these creator-update instructions, mint is a named account, not an argument. That could leave the observation's mint null even when the decoded instruction included it.

The previous filter also included admin_cto and admin_cto_pool, which are not present in the checked Pump bonding-curve IDL instruction snapshot. They have been removed from the Pump creator-update filter rather than being treated as confirmed Pump instruction names.

New code:
- collector/creator-updates.mjs extracts mint from the named decoded account role.
- It records the instruction's transaction status and distinguishes explicit creator arguments from instructions whose creator must be learned from subsequent state.
- set_metaplex_creator and migrate_bonding_curve_creator are marked as requiring follow-up TradeEvent/state confirmation; no new creator is fabricated.
- admin_set_creator is retained as a legacy observation only.
- The collector now writes these observations after transaction status is known.
- Added analysis/test-creator-update-parser.mjs with fixtures for set_creator, set_metaplex_creator, legacy admin_set_creator, and rejection of unsupported admin_cto.

### Parsed Streams event-data limitation

The archived session-5 raw transaction shape contains decoded instructions, transaction metadata, transfers and matched indexes, but no separate decoded Anchor events object or transaction log messages. The collector therefore cannot claim it captured SetCreatorEvent / SetMetaplexCreatorEvent payloads from those archives. For now:
- explicit set_creator arguments are recorded as instruction evidence;
- metadata/migration updates are pending until a subsequent TradeEvent creator value or another state source confirms the new creator;
- same-slot ordering remains unresolved when no transaction index is supplied.

A later collector enhancement can decode event discriminators from raw transaction logs or inner-instruction data only if Helius exposes those fields in Parsed Streams. Otherwise, use a targeted Parsed Events/RPC backfill for signatures already identified as creator-update candidates; do not pay for broad history scans without a measured need.

### Validation status

- Parser unit fixtures added.
- validate.yml now runs the parser test and syntax check.
- collect-data.yml now syntax-checks the new helper.
- Fresh collection validation is still required to confirm real Parsed Streams payload shapes and decoded account-role names.
