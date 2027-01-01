# Recovered TradeEvent Normalization — 2027-01-01

## Implemented

Added `analysis/normalize_recovered_trade_events.py` to extract Pump.fun `TradeEvent` CPI records from the decoded Parsed Events recovery artifact and normalize them into a separate chain-time tape.

The output preserves:
- mint, signature, slot, transaction index, outer instruction index and inner instruction index;
- exact decoded TradeEvent args used by the live collector;
- chain block time and launch-relative time only when both chain block-time anchors exist;
- launch identity from the live launch ledger;
- recovery gap IDs and matched program provenance;
- transaction fee payer, fee and status.

## No fabricated receipt times

Recovered transactions did not arrive as live WebSocket notifications. The adapter therefore writes `received_at=null`, uses a distinct recovered timestamp basis, and marks every row `decision_time_usable=false`.

If a trade shares a slot with the launch and the launch transaction index is unavailable, ordering remains UNKNOWN. A recovered trade without a corresponding live launch record is preserved diagnostically but is not assigned an invented launch.

## Outputs

- `recovered_trade_events.jsonl`
- `recovered_trade_event_audit.json`

These rows are not automatically merged into the live decision-time gate or original replay tape. The current purpose is to retain the historical chain evidence safely so a subsequent replay adapter can combine it with live records under explicit timestamp/order rules.

## Tests

Tests cover chain ordering, launch-relative timing, missing launch identity, same-slot ambiguity, non-TradeEvent exclusion and missing block-time anchors.
