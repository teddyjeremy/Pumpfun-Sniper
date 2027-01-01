# Creator Distribution Evidence Expansion — 2027-01-01

## Implemented

Expanded `analysis/build_creator_distribution_evidence.py` from a TradeEvent-only positive veto to three separately attributed positive observations:

1. Live Pump.fun TradeEvent sell where the trader `user` equals the immutable creator argument recorded by the create instruction.
2. Live Parsed Streams token transfer where `fromUserAccount` equals that immutable creator, the mint matches, the raw amount is positive, and the recipient is not the known bonding curve or associated bonding-curve account.
3. Recovered Parsed Events token outflow or TradeEvent sell from the immutable creator, but only where the recovered transaction's slot is strictly lower than the decision slot and its chain block time is no later than the decision timestamp.

Each observation retains signature, slot, observed time, recipient/amount where available, and evidence provenance. Recovered observations retain transaction index, instruction indices, recovery source and gap IDs.

## As-of and identity rules

- The immutable creator identity is sourced from the create instruction's `creator_arg` (falling back to the launch record's explicit creator field only where that field is already populated).
- Mutable `TradeEvent.creator` is not treated as beneficial ownership.
- Creator funding, shared funders, wallet correlation, and inferred clusters are not used as ownership proof.
- Live observations must have a local notification receipt timestamp no later than the decision and a slot no later than the decision slot.
- Recovered observations have no receipt timestamp. They are only used when slot is strictly lower than the decision slot and chain block time is no later than the decision timestamp. Same-slot recovered events are excluded as order-ambiguous.
- Transfers into the verified bonding curve or associated curve account are excluded from this direct external-distribution veto.

## Decision semantics

A direct creator sell or direct positive token outflow is a conservative exclusion signal. It is not a claim that the creator acted maliciously. It may exclude legitimate creator transfers, so it is intentionally a veto diagnostic, not a model of intent.

No observed transfer does not imply no distribution. The evidence remains `UNKNOWN` unless a positive veto is observed; it never becomes PASS from absence.

The collector still lacks complete historical token-account ownership and beneficial-ownership graph coverage. This update does not close that gap and does not promote any mint into the production-eligible universe.

## Collection workflow

The collection workflow now supplies:
- `raw_transactions.jsonl` for live transaction transfer evidence;
- `recovered_parsed_transactions.jsonl` for recovered historical transfer and instruction evidence.

The resulting `creator_evidence.jsonl` feeds the existing fail-closed production gate. No decision-critical field is backfilled with an invented notification receipt time.

## Tests

Added cases for:
- live direct creator token outflow veto;
- excluding transfer to the verified bonding curve;
- recovered outflow with strictly prior slot and causal block time;
- excluding recovered same-slot activity;
- excluding recovered activity after the decision timestamp.

Existing direct-sell, future-event, failed-transaction, identity-separation and absence-is-UNKNOWN tests remain.
