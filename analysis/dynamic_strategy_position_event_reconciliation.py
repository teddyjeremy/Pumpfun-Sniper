"""Pure accounting for ordered, pre-validated partial position events.

This module does not validate provider evidence, fetch chain data, or mutate the
portfolio reservation controller. Its input must already have passed an
independent event-evidence validator. It exists to specify cumulative exposure
accounting without prematurely wiring partial events into capacity release.
"""
from __future__ import annotations

U64_MAX = (1 << 64) - 1


def _uint(value, *, positive=False):
    return (isinstance(value, int) and not isinstance(value, bool)
            and (1 if positive else 0) <= value <= U64_MAX)


def _order_key(event):
    return (
        event["slot"],
        event["transaction_index"],
        event["instruction_index"],
        event["inner_instruction_index"],
        event["event_index"],
    )


def reconcile_position_event_stream(events, *, position_id):
    """Reconcile a complete event set using explicit chain execution coordinates.

    Event shape:
      position_id, event_id, event_type ('fill'|'close'), signature,
      slot, transaction_index, instruction_index,
      inner_instruction_index, event_index,
      token_amount_raw, quote_amount_raw.

    A fill adds token exposure and quote spend. A close removes token exposure
    and records quote proceeds. Events are sorted by execution coordinates,
    not receipt time or slot alone. Missing/ambiguous coordinates, duplicate
    identities/order keys, contradictory position IDs, or oversells abstain.
    """
    if not isinstance(position_id, str) or not position_id.strip():
        return {"status": "abstain", "reason": "position_id_invalid"}
    if not isinstance(events, list) or not events:
        return {"status": "abstain", "reason": "events_missing"}

    required_text = ("event_id", "signature", "position_id")
    required_uint = (
        "slot", "transaction_index", "instruction_index",
        "inner_instruction_index", "event_index",
        "token_amount_raw", "quote_amount_raw",
    )
    seen_ids = set()
    seen_order = set()
    normalized = []

    for event in events:
        if not isinstance(event, dict):
            return {"status": "abstain", "reason": "event_shape_invalid"}
        for key in required_text:
            if not isinstance(event.get(key), str) or not event[key].strip():
                return {"status": "abstain", "reason": "event_lineage_incomplete"}
        if event["position_id"] != position_id:
            return {"status": "abstain", "reason": "event_position_mismatch"}
        if event.get("event_type") not in {"fill", "close"}:
            return {"status": "abstain", "reason": "event_type_invalid"}
        for key in required_uint:
            if not _uint(event.get(key), positive=key in {
                "token_amount_raw", "quote_amount_raw"
            }):
                return {"status": "abstain", "reason": "event_coordinate_or_amount_invalid"}
        if event["event_id"] in seen_ids:
            return {"status": "abstain", "reason": "duplicate_event_id"}
        seen_ids.add(event["event_id"])
        order = _order_key(event)
        if order in seen_order:
            return {"status": "abstain", "reason": "ambiguous_execution_order"}
        seen_order.add(order)
        normalized.append((order, event))

    normalized.sort(key=lambda item: item[0])
    remaining = 0
    filled = 0
    closed = 0
    quote_spent = 0
    quote_received = 0
    for _, event in normalized:
        token_amount = event["token_amount_raw"]
        quote_amount = event["quote_amount_raw"]
        if event["event_type"] == "fill":
            if remaining + token_amount > U64_MAX or filled + token_amount > U64_MAX:
                return {"status": "abstain", "reason": "token_total_overflow"}
            if quote_spent + quote_amount > U64_MAX:
                return {"status": "abstain", "reason": "quote_spend_overflow"}
            remaining += token_amount
            filled += token_amount
            quote_spent += quote_amount
        else:
            if token_amount > remaining:
                return {"status": "abstain", "reason": "close_exceeds_confirmed_exposure"}
            if closed + token_amount > U64_MAX or quote_received + quote_amount > U64_MAX:
                return {"status": "abstain", "reason": "close_total_overflow"}
            remaining -= token_amount
            closed += token_amount
            quote_received += quote_amount

    return {
        "status": "pass",
        "reason": "position_event_stream_reconciled",
        "position_id": position_id,
        "event_count": len(normalized),
        "filled_token_amount_raw": filled,
        "closed_token_amount_raw": closed,
        "remaining_token_amount_raw": remaining,
        "quote_spent_raw": quote_spent,
        "quote_received_raw": quote_received,
        "position_status": "closed" if remaining == 0 else "open",
        "last_execution_order": list(normalized[-1][0]),
    }
